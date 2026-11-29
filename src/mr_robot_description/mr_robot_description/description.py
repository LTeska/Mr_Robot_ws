"""Deterministic offline model intermediate; not a simulator or interchange record."""
import argparse
import json
from hashlib import sha256
from pathlib import Path
from typing import Any

from .kinematics import GEOMETRY_PATH, arm_edges, canvas, load_geometry

FORMAT = "mr01-offline-kinematics/1"
# Package-private joint IDs; no ROS/control naming authority is implied.
MOVING_CHILDREN = ("rail_carriage", "shoulder_yaw", "upper_arm", "forearm",
                   "wrist_roll", "wrist_pitch", "wrist_center")


def build_description(source: Path, preset: str, orientation: str,
                      tilt_rad: float) -> dict[str, Any]:
    """Generate zero-coordinate joint origins and local motion from approved geometry."""
    g = load_geometry(source)
    c = canvas(g, preset, orientation, tilt_rad)
    edges = (*arm_edges(g, 0., [0.]*6), c.edge)
    motions = dict(zip(MOVING_CHILDREN, (
        ("s", "prismatic", (0., 1., 0.), g.carriage_limits, "m"),
        *((f"J{i+1}", "revolute", axis, bounds, "rad")
          for i, (axis, bounds) in enumerate(zip(g.axes, g.joint_limits))),
    )))
    joints = []
    for e in edges:
        joint = {"parent": e.parent, "child": e.child, "kind": "fixed",
                 "origin": {"translation_m": e.transform.translation,
                            "rotation_row_major": e.transform.rotation}}
        if e.child in motions:
            name, kind, axis, bounds, unit = motions[e.child]
            joint.update(id=name, kind=kind, axis_child_zero=axis,
                         position_limits=bounds, position_unit=unit)
        joints.append(joint)
    return {"format": FORMAT, "geometry_revision": g.revision,
            "geometry_sha256": g.sha256, "interchange_target": "1.0.0",
            "runtime_ready": False, "root": "world",
            "canvas_configuration": {"preset": preset, "orientation": orientation,
                                     "tilt_rad": float(tilt_rad), "width_m": c.width,
                                     "height_m": c.height},
            "joints": joints,
            "omitted": ["collision", "inertia", "effort", "actual_tool_tip", "runtime_state"]}


def description_bytes(source: Path, preset: str, orientation: str, tilt_rad: float) -> bytes:
    """Stable UTF-8 serialization; digest is over these exact stored bytes."""
    value = build_description(source, preset, orientation, tilt_rad)
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode("utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--geometry", type=Path, default=GEOMETRY_PATH)
    parser.add_argument("--preset", required=True)
    parser.add_argument("--orientation", choices=("portrait", "landscape"), required=True)
    parser.add_argument("--tilt-rad", type=float, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        data = description_bytes(args.geometry, args.preset, args.orientation, args.tilt_rad)
        # Exclusive creation: never accidentally overwrite the canonical geometry or another file.
        with args.output.open("xb") as stream:
            stream.write(data)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(f"{sha256(data).hexdigest()}  {args.output}")


if __name__ == "__main__":
    main()
