"""TOOL-01A: measured-input-only contact classification (offline trial profile)."""
from copy import deepcopy
from dataclasses import dataclass
from math import cos, dist, hypot, isfinite, radians
from typing import Any

from mr_robot_interfaces import ContractError, Validator

Record = dict[str, Any]
GEOMETRY_HASH = "700c29e31b9155336e60f7488ddb282e731ce1b4c75c16df829ffdab7050ddef"


def require(ok: bool, message: str, code: str = "INVALID_INPUT") -> None:
    if not ok:
        raise ContractError(code, message)


def vector(v: Any, size: int) -> bool:
    return (isinstance(v, list) and len(v) == size and
            all(type(x) in (int, float) and isfinite(x) for x in v))


def pose(p: Record, parent: str, child: str) -> None:
    require(isinstance(p, dict) and set(p) == {
        "frame_id", "child_frame_id", "translation_m", "rotation_xyzw"}, "pose shape")
    require(p["frame_id"] == parent and p["child_frame_id"] == child, "pose frames")
    require(vector(p["translation_m"], 3) and vector(p["rotation_xyzw"], 4), "pose values")
    require(all(abs(x) <= 1 for x in p["rotation_xyzw"]) and
            abs(hypot(*p["rotation_xyzw"]) - 1) <= 1e-6, "quaternion norm")


def unit(q: list[float]) -> list[float]:
    n = hypot(*q)
    return [x / n for x in q]


def dot(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


def cross(a: list[float], b: list[float]) -> list[float]:
    return [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]]


def rotate(q: list[float], v: list[float]) -> list[float]:
    q = unit(q)
    t = [2*x for x in cross(q[:3], v)]
    return [x + q[3]*y + z for x, y, z in zip(v, t, cross(q[:3], t))]


def inverse_rotate(q: list[float], v: list[float]) -> list[float]:
    return rotate([-q[0], -q[1], -q[2], q[3]], v)


def add(a: list[float], b: list[float]) -> list[float]:
    return [x+y for x, y in zip(a, b)]


def subtract(a: list[float], b: list[float]) -> list[float]:
    return [x-y for x, y in zip(a, b)]


@dataclass(frozen=True)
class TrialProfile:
    """Controlled seeds plus deliberately offline-only comparison tolerance."""
    max_travel_m: float = 0.006
    force_min_N: float = 0.2
    force_max_N: float = 1.0
    max_angle_deg: float = 2.0
    comparison_m: float = 1e-9


@dataclass(frozen=True)
class PenCalibration:
    """Trusted offline binding supplied by caller, not a runtime calibration procedure."""
    tool_id: str
    tool_revision: str
    mount_id: str
    calibration_revision: str
    unloaded_mount_tcp: Record


def actual_mount_tcp(calibration: PenCalibration, deflection_m: float) -> Record:
    """Retract along calibrated nib +X by independently measured deflection."""
    p = calibration.unloaded_mount_tcp
    pose(p, "tool_mount", "tool_tip")
    require(type(deflection_m) in (int, float) and isfinite(deflection_m) and
            0 <= deflection_m <= TrialProfile().max_travel_m, "compliance range", "LIMIT")
    q = unit(p["rotation_xyzw"])
    return {"frame_id": "tool_mount", "child_frame_id": "tool_tip",
            "translation_m": add(p["translation_m"], rotate(q, [-deflection_m, 0, 0])),
            "rotation_xyzw": q}


def validate_definition(validator: Validator, definition: Record) -> None:
    """Validate the wire shape and symmetric, physically realizable COM tensor."""
    validator.validate(definition)
    require(definition["kind"] == "tool_definition", "tool definition required")
    a, b, c, d, e, f, g, h, i = definition["inertia_kg_m2"]
    require(b == d and c == g and f == h, "asymmetric inertia")
    # Scale before evaluating principal minors to avoid overflow/underflow.
    scale = max(abs(x) for x in (a, b, c, e, f, i))
    require(scale > 0, "zero inertia")
    a, b, c, e, f, i = (x/scale for x in (a, b, c, e, f, i))
    def minors(a: float, b: float, c: float, e: float, f: float, i: float) -> list[float]:
        return [a, e, i, a*e-b*b, a*i-c*c, e*i-f*f,
                a*e*i+2*b*c*f-a*f*f-e*c*c-i*b*b]
    require(all(x > 0 for x in minors(a, b, c, e, f, i)), "nonpositive inertia")
    # Eigenvalues of half-trace*I - inertia must be nonnegative (triangle inequalities).
    t = (a+e+i)/2
    require(all(x >= 0 for x in minors(t-a, -b, -c, t-e, -f, t-i)),
            "inertia triangle inequality")


class ContactEvaluator:
    """Stateless classification of synchronized offline observations.

    `actual_tcp_world` is independently observed, even when lock/calibration fails.
    Missing pose cannot be encoded as a contact_sample; caller reports discontinuity.
    `measured_surface_id` identifies observed collision partner, not planned surface.
    """

    def __init__(self, validator: Validator, calibration: PenCalibration,
                 definition: Record, *, surface_id: str, width_m: float, height_m: float):
        validator.verify_geometry(GEOMETRY_HASH)
        validate_definition(validator, definition)
        require((definition["tool_id"], definition["revision"], definition["compatible_mount_id"]) ==
                (calibration.tool_id, calibration.tool_revision, calibration.mount_id),
                "tool binding mismatch", "STALE_REVISION")
        require(all(j["name"] == "pen_compliance" and j["kind"] == "prismatic"
                    for j in definition["active_joint_defs"]),
                "future articulated tool not supported by pen evaluator", "UNSUPPORTED")
        require("draw" in definition["supported_operations"] and
                "black_ink" in definition["medium_ids"], "unsupported tool", "UNSUPPORTED")
        require(all(type(x) in (float, int) and isfinite(x) and x > 0
                    for x in (width_m, height_m)), "surface dimensions")
        pose(calibration.unloaded_mount_tcp, "tool_mount", "tool_tip")
        pose(definition["nominal_mount_tcp"], "tool_mount", "tool_tip")
        require(dist(definition["nominal_mount_tcp"]["translation_m"], [0.22, 0, 0]) <= 1e-12,
                "nominal mount TCP mismatch", "STALE_REVISION")
        require(dist(rotate(definition["nominal_mount_tcp"]["rotation_xyzw"], [1, 0, 0]),
                     [1, 0, 0]) <= 1e-9, "nominal tool axis mismatch", "STALE_REVISION")
        joints = definition["active_joint_defs"]
        self._joint = deepcopy(joints[0]) if joints else None
        self._force_band = tuple(definition.get("force_band_N", (0.2, 1.0)))
        # Copy the mutable pose so external edits cannot change the trusted binding.
        self._calibration = deepcopy(calibration)
        self.validator = validator
        self.surface_id, self.width_m, self.height_m = surface_id, width_m, height_m
        self.profile = TrialProfile()

    def classify(self, *, episode_id: str, sequence: int, timestamp_ns: int,
                 contact_id: str, phase: str, intended_contact: bool,
                 tool_state: Record, mount_id: str, measured_surface_id: str | None,
                 nib_contact: bool, actual_tcp_world: Record, mount_world: Record,
                 canvas_world: Record, force_N: float | None,
                 normal_world: list[float] | None) -> Record:
        """Return schema-valid contact evidence, including faults, without editing input."""
        self.validator.validate(tool_state)
        require(tool_state["kind"] == "tool_state", "tool state required")
        require(type(sequence) is int and type(timestamp_ns) is int and
                type(tool_state["timestamp_ns"]) is int and type(tool_state["sequence"]) is int,
                "integer stream clock and sequence required")
        require(type(nib_contact) is bool and type(intended_contact) is bool, "contact flags")
        require(measured_surface_id is None or isinstance(measured_surface_id, str), "surface ID")
        require(nib_contact is False or measured_surface_id is not None, "missing collision partner")
        require(measured_surface_id is None or bool(measured_surface_id), "empty collision partner")
        require(tool_state["tool_id"] is not None,
                "unattached observation cannot encode contact tool identity; retain raw evidence",
                "CONTACT_FAULT")
        pose(actual_tcp_world, "world", "tool_tip")
        pose(mount_world, "world", "tool_mount")
        pose(canvas_world, "world", "canvas")
        c = self._calibration
        p = self.profile
        stop = min(p.max_travel_m, self._joint["upper"]) if self._joint else p.max_travel_m
        local = inverse_rotate(canvas_world["rotation_xyzw"], subtract(
            actual_tcp_world["translation_m"], canvas_world["translation_m"]))
        measured = measured_surface_id is not None
        record = dict(schema_version="1.0.0", kind="contact_sample", episode_id=episode_id,
                      sequence=sequence, timestamp_ns=timestamp_ns, contact_id=contact_id,
                      phase=phase, intended_contact=intended_contact, measured_contact=measured,
                      contact_valid=False, surface_id=measured_surface_id or self.surface_id,
                      tool_id=tool_state["tool_id"],
                      actual_tcp_pose=deepcopy(actual_tcp_world), contact_uv_m=local[:2])
        if force_N is not None:
            record["force_N"] = force_N
        if normal_world is not None:
            record["normal_world"] = list(normal_world)
        self.validator.validate(record)
        fault = None
        if (tool_state["episode_id"], tool_state["timestamp_ns"]) != (episode_id, timestamp_ns):
            fault = ("DATA_GAP", "unsynchronized tool state")
        elif measured and (not intended_contact or phase == "end" or not nib_contact or
                           measured_surface_id != self.surface_id):
            fault = ("CONTACT_FAULT", "unexpected collision or contact phase")
        elif intended_contact and phase == "end":
            fault = ("CONTACT_FAULT", "end requires released contact intent")
        elif intended_contact and phase != "end" and not measured:
            fault = ("CONTACT_FAULT", "intended contact missing")
        elif measured:
            if (mount_id != c.mount_id or tool_state["tool_id"] != c.tool_id or
                    tool_state.get("tool_revision") != c.tool_revision or
                    tool_state.get("calibration_revision") != c.calibration_revision or
                    not tool_state["calibration_valid"] or tool_state["lock_state"] != "locked"):
                fault = ("CONTACT_FAULT", "unverified attachment or calibration")
            elif self._joint is not None and not tool_state["joints"]:
                fault = ("DATA_GAP", "missing declared compliance joint measurement")
            elif len(tool_state["joints"]) != int(self._joint is not None):
                fault = ("CONTACT_FAULT", "unexpected joint measurements")
            elif self._joint is not None and (
                    tool_state["joints"][0]["name"] != self._joint["name"] or
                    tool_state["joints"][0]["kind"] != self._joint["kind"]):
                fault = ("CONTACT_FAULT", "unexpected compliance joint identity")
            elif "axial_deflection_m" not in tool_state:
                fault = ("DATA_GAP", "missing deflection")
            elif not 0 <= tool_state["axial_deflection_m"] < stop:
                fault = ("LIMIT", "compliance limit or bottom-out")
            elif self._joint is not None and (
                    tool_state["joints"][0]["position"] != tool_state["axial_deflection_m"]):
                fault = ("CONTACT_FAULT", "inconsistent compliance measurement")
            elif self._joint is not None and not (
                    self._joint["lower"] <= tool_state["joints"][0]["position"] <= self._joint["upper"]
                    and abs(tool_state["joints"][0]["velocity"]) <= self._joint["velocity_limit"]):
                fault = ("LIMIT", "declared compliance joint limit")
            else:
                expected = actual_mount_tcp(c, tool_state["axial_deflection_m"])
                reported = tool_state["actual_mount_tcp"]
                pose(reported, "tool_mount", "tool_tip")
                expected_world = add(mount_world["translation_m"], rotate(
                    mount_world["rotation_xyzw"], expected["translation_m"]))
                axis = rotate(actual_tcp_world["rotation_xyzw"], [1, 0, 0])
                outward = rotate(canvas_world["rotation_xyzw"], [0, 0, 1])
                expected_axes = [rotate(mount_world["rotation_xyzw"], rotate(
                    expected["rotation_xyzw"], basis)) for basis in ([1, 0, 0], [0, 1, 0])]
                if (dist(reported["translation_m"], expected["translation_m"]) > p.comparison_m or
                    abs(dot(unit(reported["rotation_xyzw"]), expected["rotation_xyzw"])) < 1-1e-12 or
                    dist(expected_world, actual_tcp_world["translation_m"]) > p.comparison_m or
                    any(dist(a, rotate(actual_tcp_world["rotation_xyzw"], b)) > 1e-9
                        for a, b in zip(expected_axes, ([1, 0, 0], [0, 1, 0])))):
                    fault = ("CONTACT_FAULT", "measured TCP inconsistent with calibration")
                elif (abs(local[2]) > p.comparison_m or abs(local[0]) > self.width_m/2 or
                      abs(local[1]) > self.height_m/2):
                    fault = ("CONTACT_FAULT", "nib outside active face")
                elif (normal_world is None or not vector(normal_world, 3) or
                      abs(hypot(*normal_world)-1) > 1e-6 or
                      dot(unit(normal_world), outward) < cos(radians(p.max_angle_deg)) or
                      dot(axis, outward) > -cos(radians(p.max_angle_deg))):
                    fault = ("CONTACT_FAULT", "invalid normal or nib alignment")
                elif force_N is None or not p.force_min_N <= force_N <= p.force_max_N:
                    fault = ("CONTACT_FAULT", "missing or out-of-band force")
                elif not self._force_band[0] <= force_N <= self._force_band[1]:
                    fault = ("LIMIT", "declared force band exceeded")
                else:
                    record["contact_valid"] = True
        if fault:
            record["fault"] = {"code": fault[0], "message": fault[1]}
        self.validator.validate(record)
        return record
