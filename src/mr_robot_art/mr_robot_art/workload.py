"""ART-02D: replay-bound, planning-only workload evidence for encoded images."""
from hashlib import sha256
import math
from pathlib import Path

from mr_robot_interfaces import ContractError, Validator, canonical_bytes

from .image_ingestion import decode_approved_image
from .image_planning import ImagePlan, build_image_art_plan, threshold_image
from .plans import SourceApproval
from .simplification import Simplification

WORKLOAD_VERSION = "encoded-image-workload-0.1.0"


def _digest(record: dict) -> str:
    return sha256(canonical_bytes(record)).hexdigest()


def measure_image_plan(
    *, validator: Validator, bundle_root: Path, approval: SourceApproval,
    result: ImagePlan, tool_definition: dict,
) -> dict:
    """Return local evidence, not an interchange record or feasibility estimate.

    Replay with the supplied trusted approval and selected tool. Reject stale or
    altered plan/processing records; never infer approval from a source hash.
    Replay intentionally costs an additional planning pass and bounded decode.
    """
    if (type(result) is not ImagePlan or type(result.art_plan) is not dict
            or type(result.processing) is not dict):
        raise ContractError("INVALID_INPUT", "encoded image plan and processing required")
    plan, processing = result.art_plan, result.processing
    validator.validate_v1_request(plan)
    if plan.get("kind") != "art_plan" or plan.get("source_kind") != "raster":
        raise ContractError("INVALID_INPUT", "encoded raster plan required")
    if (type(approval) is not SourceApproval or approval.approved is not True
            or approval.source_kind != "raster"):
        raise ContractError("INVALID_INPUT", "explicit raster source approval required")
    if approval.artifact() != plan["source"]:
        raise ContractError("CONFLICT", "plan source does not match approval")
    try:
        threshold = processing["thresholding"]["threshold"]
        simplification = None
        if "simplification" in processing:
            evidence = processing["simplification"]
            simplification = Simplification(evidence["mode"], evidence["tolerance_m"])
        replay_args = dict(
            validator=validator, bundle_root=bundle_root, approval=approval,
            episode_id=plan["episode_id"], canvas_id=plan["canvas"]["canvas_id"],
            canvas_preset=processing["canvas_preset"],
            orientation=processing["canvas_orientation"],
            geometry_hash=processing["geometry_hash"], tool_definition=tool_definition,
            medium_id=plan["medium_id"], speed_m_s=plan["strokes"][0]["speed_m_s"],
            threshold=threshold, simplification=simplification,
            autonomy_level=plan["autonomy_level"],
        )
    except (KeyError, TypeError, IndexError) as exc:
        raise ContractError("INVALID_INPUT", "malformed image workload inputs") from exc
    replay = build_image_art_plan(**replay_args)
    if (canonical_bytes(replay.art_plan) != canonical_bytes(plan)
            or canonical_bytes(replay.processing) != canonical_bytes(processing)):
        raise ContractError("CONFLICT", "image plan or processing differs from replay")
    image = decode_approved_image(bundle_root=bundle_root, approval=approval)
    mask = threshold_image(image, threshold)
    if (image.processing_record() != processing["ingestion"]
            or mask.processing_record() != processing["thresholding"]):
        raise ContractError("CONFLICT", "source processing differs from verified plan")

    def xy(point):
        return point["u_m"], point["v_m"]

    strokes = plan["strokes"]
    count = sum(len(stroke["points"]) for stroke in strokes)
    distances = [math.fsum(math.dist(xy(a), xy(b))
                          for a, b in zip(stroke["points"], stroke["points"][1:]))
                 for stroke in strokes]
    try:
        contact = math.fsum(distances)
        duration = math.fsum(distance / stroke["speed_m_s"]
                             for distance, stroke in zip(distances, strokes))
        transfer = math.fsum(math.dist(xy(a["points"][-1]), xy(b["points"][0]))
                             for a, b in zip(strokes, strokes[1:]))
    except (OverflowError, ValueError) as exc:
        raise ContractError("INVALID_INPUT", "workload is not representable") from exc
    if not all(math.isfinite(v) for v in (contact, duration, transfer)):
        raise ContractError("INVALID_INPUT", "workload is not finite")
    simplification_evidence = processing.get("simplification", {})
    original = simplification_evidence.get("original_point_count", count)
    exact = simplification_evidence.get("exact_point_count", count)
    foreground = sum(row.count("1") for row in mask.rows)
    pixels = mask.width * mask.height
    metrics = {
        "policy": WORKLOAD_VERSION, "scope": "planning only; not execution or feasibility",
        "plan_id": plan["plan_id"], "plan_sha256": _digest(plan),
        "processing_sha256": _digest(processing), "tool_definition_sha256": _digest(tool_definition),
        "source": plan["source"].copy(), "format": image.format,
        "encoded_dimensions": [image.encoded_width, image.encoded_height],
        "normalized_dimensions": [mask.width, mask.height], "pixel_count": pixels,
        "foreground_pixel_count": foreground, "foreground_fraction": foreground / pixels,
        "contour_count": len(strokes), "stroke_count": len(strokes),
        "original_point_count": original, "exact_point_count": exact,
        "output_point_count": count, "points_removed": original - count,
        "point_reduction_percent": 100 * (original - count) / original,
        "contact_segment_count": count - len(strokes), "inter_stroke_transfer_count": len(strokes)-1,
        "planned_contact_distance_m": contact, "straight_line_transfer_estimate_m": transfer,
        "nominal_contact_only_duration_s": duration,
        "simplification_mode": simplification_evidence.get("mode", "disabled"),
        "max_deviation_upper_bound_m": simplification_evidence.get("max_deviation_upper_bound_m", 0.0),
        "max_deviation_squared_m2": dict(simplification_evidence.get(
            "max_deviation_squared_m2", {"numerator": "0", "denominator": "1"})),
        "approximate_vertices_removed": simplification_evidence.get("approximate_vertices_removed", 0),
        "edge_checks": simplification_evidence.get("edge_checks", 0),
        "approximation_status": simplification_evidence.get("approximation_status", "disabled"),
    }
    canonical_bytes(metrics)
    return metrics
