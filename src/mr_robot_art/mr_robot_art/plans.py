"""ART-01E: validated intent records from explicitly approved source bytes."""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import re

from mr_robot_interfaces import ContractError, Validator, bundle_path, canonical_bytes
from mr_robot_interfaces.validation import GEOMETRY_PATH

from .contours import CONTOUR_VERSION, MAX_RASTER_PIXELS, plan_binary_contours
from .lettering import LETTERING_VERSION, MAX_TEXT_CHARACTERS, plan_lettering
from .mapping import PixelCenterMapping, _positive_dimension

ASSEMBLY_VERSION = "art-plan-0.1.0"
APPROVED_GEOMETRY_HASH = "700c29e31b9155336e60f7488ddb282e731ce1b4c75c16df829ffdab7050ddef"
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}")


@dataclass(frozen=True)
class SourceApproval:
    """Trusted caller approval of exact bytes and source kind, not a rights audit."""

    path: str
    sha256: str
    bytes: int
    source_kind: str
    approved: bool

    def artifact(self) -> dict:
        return {"path": self.path, "sha256": self.sha256, "bytes": self.bytes}


def _id(value: str, name: str) -> None:
    if type(value) is not str or not _ID.fullmatch(value):
        raise ContractError("INVALID_INPUT", f"invalid {name}")


def _canvas(validator: Validator, expected_hash: str, preset: str, orientation: str) -> tuple:
    # Only extract the flat preset block of the exact reviewed YAML revision.
    # Not a general YAML parser; no duplicated geometry dimensions.
    if expected_hash != APPROVED_GEOMETRY_HASH:
        raise ContractError("STALE_REVISION", "geometry revision not approved for this planner")
    try:
        data = (validator.repo_root / GEOMETRY_PATH).read_bytes()
    except OSError as exc:
        raise ContractError("IO_ERROR", "cannot read geometry authority") from exc
    if sha256(data).hexdigest() != expected_hash:
        raise ContractError("STALE_REVISION", "geometry authority bytes changed")
    block = re.search(r"(?m)^canvas_presets:\n((?:^  [^\n]+\n)+)", data.decode("utf-8"))
    pattern = r"  ([a-z]+):\n  - ([0-9.]+)\n  - ([0-9.]+)\n"
    if not block or not re.fullmatch(f"(?:{pattern})+", block[1]):
        raise ContractError("INTERNAL", "unrecognized approved canvas preset format")
    presets = {name: (float(w), float(h)) for name, w, h in re.findall(pattern, block[1])}
    if type(preset) is not str or preset not in presets:
        raise ContractError("INVALID_INPUT", "unknown canvas preset")
    if orientation not in ("landscape", "portrait"):
        raise ContractError("INVALID_INPUT", "unknown canvas orientation")
    w, h = presets[preset]
    return (w, h) if orientation == "landscape" else (h, w)


def _source_bytes(root: Path, approval: SourceApproval) -> bytes:
    limit = (2 * MAX_RASTER_PIXELS if approval.source_kind == "raster"
             else MAX_TEXT_CHARACTERS)
    if type(approval.bytes) is not int or not 1 <= approval.bytes <= limit:
        raise ContractError("INVALID_INPUT", "invalid source byte count or local size limit")
    if type(approval.sha256) is not str or not re.fullmatch(r"[0-9a-f]{64}", approval.sha256):
        raise ContractError("INVALID_INPUT", "invalid source hash")
    path = bundle_path(root, approval.path)
    if not path.is_file():
        raise ContractError("NOT_FOUND", "source artifact missing")
    try:
        with path.open("rb") as stream:
            data = stream.read(approval.bytes + 1)
    except OSError as exc:
        raise ContractError("IO_ERROR", "cannot read source artifact") from exc
    if len(data) != approval.bytes or sha256(data).hexdigest() != approval.sha256:
        raise ContractError("CONFLICT", "source artifact size or hash mismatch")
    return data


def build_art_plan(
    *, validator: Validator, bundle_root: Path, approval: SourceApproval,
    episode_id: str, canvas_id: str, canvas_preset: str, orientation: str,
    geometry_hash: str, tool_definition: dict, medium_id: str, speed_m_s: float,
    autonomy_level: int = 1,
) -> dict:
    """Return a fresh validated V1 art_plan without writing files or commanding motion.

    Caller supplies trusted approval and selected/preinstalled tool definition.
    Runtime identity, calibration, reachability and speed feasibility remain
    downstream obligations. Preserve geometry hash and approval evidence in
    episode context and persist source bytes unchanged.
    """
    if type(autonomy_level) is not int or not 1 <= autonomy_level <= 4:
        raise ContractError("INVALID_INPUT", "invalid autonomy level")
    if autonomy_level != 1:
        raise ContractError("UNSUPPORTED", "only Level 1 planning is implemented")
    if not isinstance(approval, SourceApproval) or approval.approved is not True:
        raise ContractError("INVALID_INPUT", "explicit source approval required")
    if approval.source_kind == "composition":
        raise ContractError("UNSUPPORTED", "composition is reserved for later levels")
    if approval.source_kind not in ("raster", "lettering"):
        raise ContractError("INVALID_INPUT", "unknown source kind")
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
    data = _source_bytes(bundle_root, approval)
    try:
        text = data.decode("ascii")
    except UnicodeError as exc:
        raise ContractError("INVALID_INPUT", "source must be ASCII in this planner version") from exc
    raster = approval.source_kind == "raster"
    try:
        if raster:
            # Optional single terminal LF is a delimiter, not another raster row.
            rows = text.removesuffix("\n").split("\n")
            result = plan_binary_contours(rows, w, h)
            expected_version = CONTOUR_VERSION
        else:
            result = plan_lettering(text, w, h)
            expected_version = LETTERING_VERSION
    except ContractError:
        raise
    except Exception as exc:
        raise ContractError("INTERNAL", "unexpected planner failure") from exc
    try:
        if result.planner_version != expected_version:
            raise ContractError("INTERNAL", "unexpected planner version")
        strokes = []
        for index, stroke in enumerate(result.strokes, 1):
            if len(stroke) < 2 or any(a == b for a, b in zip(stroke, stroke[1:])):
                raise ContractError("INTERNAL", "invalid generated stroke segment")
            strokes.append({
                "stroke_id": f"stroke-{index:06d}", "tool_id": tool_definition["tool_id"],
                "points": [{"u_m": u, "v_m": v} for u, v in stroke],
                "speed_m_s": speed, "orientation_policy": "surface_normal",
            })
        record = {
            "schema_version": "1.0.0", "kind": "art_plan", "episode_id": episode_id,
            "source": approval.artifact(), "source_kind": approval.source_kind,
            "planner_version": result.planner_version, "autonomy_level": 1,
            "canvas": {"canvas_id": canvas_id, "width_m": w, "height_m": h},
            "medium_id": medium_id, "strokes": strokes,
        }
        if raster:
            expected = PixelCenterMapping(len(rows[0]), len(rows), w, h)
            if result.mapping != expected:
                raise ContractError("INTERNAL", "generated affine differs from request")
            record["image_mapping"] = result.mapping.to_record()
        elif (result.canvas_width_m, result.canvas_height_m) != (w, h):
            raise ContractError("INTERNAL", "generated lettering canvas differs from request")
        identity = {"assembly_version": ASSEMBLY_VERSION, "geometry_hash": geometry_hash,
                    "tool_definition": tool_definition, "record": record}
        record["plan_id"] = "plan-" + sha256(canonical_bytes(identity)).hexdigest()
        validator.validate_v1_request(record)
    except ContractError as exc:
        raise ContractError("INTERNAL", f"generated plan failed validation: {exc}") from exc
    except (AttributeError, TypeError, ValueError) as exc:
        raise ContractError("INTERNAL", "malformed planner output") from exc
    return record
