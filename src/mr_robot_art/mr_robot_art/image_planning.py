"""ART-02B: deterministic threshold masks and encoded-image intent records."""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

from mr_robot_interfaces import ContractError, Validator, canonical_bytes

from .contours import CONTOUR_VERSION, plan_binary_contours
from .image_ingestion import MAX_DIMENSION, MAX_PIXELS, DecodedImage, decode_approved_image
from .mapping import PixelCenterMapping, _positive_dimension
from .plans import SourceApproval, _canvas, _id
from .simplification import Simplification, _simplify

IMAGE_PLANNER_VERSION = "encoded-image-contour-0.1.0"
SIMPLIFIED_IMAGE_PLANNER_VERSION = "encoded-image-contour-0.2.0"
THRESHOLD_POLICY = "rgb-integer-luma-dark-inclusive-0.1.0"
DEFAULT_THRESHOLD = 128


@dataclass(frozen=True)
class ThresholdMask:
    """Immutable grayscale samples and binary rows in normalized pixel order."""

    width: int
    height: int
    threshold: int
    grayscale: bytes
    rows: tuple[str, ...]

    def processing_record(self) -> dict:
        return {
            "policy": THRESHOLD_POLICY, "threshold": self.threshold,
            "grayscale_sha256": sha256(self.grayscale).hexdigest(),
            "mask_sha256": sha256("".join(self.rows).encode("ascii")).hexdigest(),
            "mask_encoding": "row-major-ascii-01-no-delimiters",
        }


def _threshold(value: int) -> None:
    if type(value) is not int or not 0 <= value <= 255:
        raise ContractError("INVALID_INPUT", "threshold must be an integer in 0..255")


def threshold_image(image: DecodedImage, threshold: int = DEFAULT_THRESHOLD) -> ThresholdMask:
    """Unmanaged sample-space luma; dark pixels at or below threshold are foreground."""
    _threshold(threshold)
    if not isinstance(image, DecodedImage):
        raise ContractError("INVALID_INPUT", "decoded image required")
    if (type(image.width) is not int or type(image.height) is not int
            or not 1 <= image.width <= MAX_DIMENSION or not 1 <= image.height <= MAX_DIMENSION
            or image.width * image.height > MAX_PIXELS or type(image.rgb) is not bytes
            or len(image.rgb) != 3 * image.width * image.height):
        raise ContractError("INVALID_INPUT", "invalid decoded image buffer or dimensions")
    gray = bytes((299*r + 587*g + 114*b + 500) // 1000
                 for r, g, b in zip(image.rgb[::3], image.rgb[1::3], image.rgb[2::3]))
    binary = bytes(49 if value <= threshold else 48 for value in gray)
    rows = tuple(binary[i:i + image.width].decode("ascii")
                 for i in range(0, len(binary), image.width))
    return ThresholdMask(image.width, image.height, threshold, gray, rows)


def _source_mapping(image: DecodedImage, mapping: PixelCenterMapping) -> dict:
    # Compose normalized-to-canvas @ encoded-to-normalized. The wire mapping
    # describes ORIGINAL encoded pixel centers, not the oriented intermediate.
    a, b, c, d, e, f = image.encoded_to_normalized
    A, B, C, D, E, F = mapping.coefficients
    coefficients = (A*a + B*d, A*b + B*e, A*c + B*f + C,
                    D*a + E*d, D*b + E*e, D*c + E*f + F)
    return {"pixel_width": image.encoded_width, "pixel_height": image.encoded_height,
            "pixel_center_to_uv": [v or 0.0 for v in coefficients]}


@dataclass(frozen=True)
class ImagePlan:
    """Fresh wire record and local provenance sidecar; persist both together.

    The contained dictionaries are caller-owned, not immutable. Only the art_plan
    dictionary is an interchange record. The sidecar is bound by plan identity.
    """

    art_plan: dict
    processing: dict


def build_image_art_plan(
    *, validator: Validator, bundle_root: Path, approval: SourceApproval,
    episode_id: str, canvas_id: str, canvas_preset: str, orientation: str,
    geometry_hash: str, tool_definition: dict, medium_id: str, speed_m_s: float,
    threshold: int = DEFAULT_THRESHOLD, autonomy_level: int = 1,
    simplification: Simplification | None = None,
) -> ImagePlan:
    """Plan a trusted local PNG/JPEG, not an ASCII raster or actual tool action."""
    _threshold(threshold)
    if simplification is not None and type(simplification) is not Simplification:
        raise ContractError("INVALID_INPUT", "invalid simplification policy")
    if type(autonomy_level) is not int or not 1 <= autonomy_level <= 4:
        raise ContractError("INVALID_INPUT", "invalid autonomy level")
    if autonomy_level != 1:
        raise ContractError("UNSUPPORTED", "only Level 1 planning is implemented")
    _id(episode_id, "episode_id")
    _id(canvas_id, "canvas_id")
    _id(medium_id, "medium_id")
    speed = _positive_dimension(speed_m_s, "speed_m_s")
    if not isinstance(tool_definition, dict) or tool_definition.get("kind") != "tool_definition":
        raise ContractError("INVALID_INPUT", "tool definition required")
    validator.validate(tool_definition)
    if (medium_id != "black_ink" or medium_id not in tool_definition["medium_ids"]
            or "draw" not in tool_definition["supported_operations"]):
        raise ContractError("UNSUPPORTED", "incompatible V1 drawing tool or medium")
    w, h = _canvas(validator, geometry_hash, canvas_preset, orientation)
    image = decode_approved_image(bundle_root=bundle_root, approval=approval)
    mask = threshold_image(image, threshold)
    try:
        result = plan_binary_contours(mask.rows, w, h)
    except ContractError:
        raise
    except Exception as exc:
        raise ContractError("INTERNAL", "unexpected image contour planner failure") from exc
    try:
        expected = PixelCenterMapping(mask.width, mask.height, w, h)
        if result.mapping != expected or result.planner_version != CONTOUR_VERSION:
            raise ContractError("INTERNAL", "unexpected contour mapping or version")
        paths = result.strokes
        if not paths or any(len(path) < 4 or path[0] != path[-1]
                            or len(set(path[:-1])) != len(path)-1 for path in paths):
            raise ContractError("INTERNAL", "invalid input contour for image plan")
        version = IMAGE_PLANNER_VERSION
        evidence = None
        if simplification is not None:
            try:
                paths, evidence = _simplify(result, simplification)
            except ContractError:
                raise
            except Exception as exc:
                raise ContractError("INTERNAL", "unexpected simplification failure") from exc
            version = SIMPLIFIED_IMAGE_PLANNER_VERSION
        strokes = []
        for index, stroke in enumerate(paths, 1):
            if len(stroke) < 4 or stroke[0] != stroke[-1] or any(
                a == b for a, b in zip(stroke, stroke[1:])
            ):
                raise ContractError("INTERNAL", "invalid generated contour")
            strokes.append({
                "stroke_id": f"stroke-{index:06d}", "tool_id": tool_definition["tool_id"],
                "points": [{"u_m": u, "v_m": v} for u, v in stroke],
                "speed_m_s": speed, "orientation_policy": "surface_normal",
            })
        processing = {
            "planner_version": version,
            "contour_version": CONTOUR_VERSION, "geometry_hash": geometry_hash,
            "canvas_preset": canvas_preset, "canvas_orientation": orientation,
            "ingestion": image.processing_record(), "thresholding": mask.processing_record(),
            "normalized_image_mapping": expected.to_record(),
        }
        if evidence is not None:
            processing["simplification"] = evidence
        record = {
            "schema_version": "1.0.0", "kind": "art_plan", "episode_id": episode_id,
            "source": image.source.artifact(), "source_kind": "raster",
            "planner_version": version, "autonomy_level": 1,
            "canvas": {"canvas_id": canvas_id, "width_m": w, "height_m": h},
            "medium_id": medium_id, "strokes": strokes,
            "image_mapping": _source_mapping(image, expected),
        }
        identity = {"processing": processing, "tool_definition": tool_definition, "record": record}
        record["plan_id"] = "plan-" + sha256(canonical_bytes(identity)).hexdigest()
        validator.validate_v1_request(record)
        processing["plan_id"] = record["plan_id"]
    except ContractError as exc:
        raise ContractError("INTERNAL", f"generated image plan failed validation: {exc}") from exc
    except (AttributeError, TypeError, ValueError) as exc:
        raise ContractError("INTERNAL", "malformed image planner output") from exc
    return ImagePlan(record, processing)
