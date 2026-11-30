"""Hash-bound ideal FK and canvas geometry, using SI and active transforms.

Not an execution interface. In particular nominal_tool_tip is not tool_tip.
"""
from dataclasses import dataclass
from hashlib import sha256
from math import cos, isfinite, radians, sin
from pathlib import Path
from typing import Sequence

import yaml

GEOMETRY_HASH = "700c29e31b9155336e60f7488ddb282e731ce1b4c75c16df829ffdab7050ddef"
GEOMETRY_REVISION = "0.6.0"
GEOMETRY_PATH = Path("docs/mechanical/specifications/MR-01-mechanical-candidate.yaml")
Vec = tuple[float, float, float]
Mat = tuple[Vec, Vec, Vec]
ZERO: Vec = (0., 0., 0.)
IDENTITY_ROTATION: Mat = ((1., 0., 0.), (0., 1., 0.), (0., 0., 1.))
AXES: dict[str, Vec] = {"+X": (1., 0., 0.), "+Y": (0., 1., 0.),
                        "-Y": (0., -1., 0.), "+Z": (0., 0., 1.)}


def _number(value: float, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value):
        raise ValueError(f"{name} must be a finite real number")
    return float(value)


def _mv(m: Mat, v: Vec) -> Vec:
    return tuple(sum(a*b for a, b in zip(row, v)) for row in m)


def _mm(a: Mat, b: Mat) -> Mat:
    return tuple(tuple(sum(a[i][k]*b[k][j] for k in range(3)) for j in range(3))
                 for i in range(3))


def _add(a: Vec, b: Vec) -> Vec:
    return tuple(x+y for x, y in zip(a, b))


def _rotation(axis: Vec, angle: float) -> Mat:
    """Rodrigues formula; callers supply unit axes from the approved model."""
    x, y, z = axis
    c, s = cos(angle), sin(angle)
    k = 1-c
    return ((c+x*x*k, x*y*k-z*s, x*z*k+y*s),
            (y*x*k+z*s, c+y*y*k, y*z*k-x*s),
            (z*x*k-y*s, z*y*k+x*s, c+z*z*k))


@dataclass(frozen=True)
class Transform:
    """T_parent_child: active rotation and translation in parent coordinates."""
    translation: Vec = ZERO
    rotation: Mat = IDENTITY_ROTATION

    def apply(self, point: Vec) -> Vec:
        return _add(self.translation, _mv(self.rotation, point))

    def __matmul__(self, child: 'Transform') -> 'Transform':
        return Transform(self.apply(child.translation), _mm(self.rotation, child.rotation))


@dataclass(frozen=True)
class Edge:
    parent: str
    child: str
    transform: Transform


@dataclass(frozen=True)
class Geometry:
    revision: str
    sha256: str
    world_from_study: Transform
    carriage_limits: tuple[float, float]
    carriage_bottom: float
    carriage_top: float
    shoulder_height: float
    upper: float
    fore: float
    axes: tuple[Vec, ...]
    joint_limits: tuple[tuple[float, float], ...]
    flange: float
    coupling: float
    holder: float
    pen: float
    wig_offset: Vec
    wig_size: Vec
    canvas_xy: tuple[float, float]
    canvas_height_base: float
    canvas_height_amplitude: float
    tilt_limits: tuple[float, float]
    presets: tuple[tuple[str, tuple[float, float]], ...]


def load_geometry(path: Path) -> Geometry:
    """Load exactly the authorized MR-01 bytes; fail closed on other revisions."""
    raw = path.read_bytes()
    digest = sha256(raw).hexdigest()
    if digest != GEOMETRY_HASH:
        raise ValueError(f"STALE_REVISION: expected {GEOMETRY_HASH}, got {digest}")
    d = yaml.safe_load(raw)
    if d["revision"] != GEOMETRY_REVISION:
        raise ValueError("UNSUPPORTED geometry revision")
    arm, rail, track, wrist, cradle = (d[k] for k in
        ("arm", "rail_assembly", "v1_track", "wrist", "cradle"))
    # Derive the study origin from the physical rail, not historical plan axes.
    x0 = sum(track["physical_x"])/2
    y0 = d["room"]["depth"]-track["centerline_plan_d"]
    # ICD-001's rotation and the two coefficients of its explicit height law.
    if cradle["center_z"] != "1.00 + 0.45*sin(tilt_rad)":
        raise ValueError("UNSUPPORTED canvas height law")
    return Geometry(d["revision"], digest,
                    Transform((x0, y0, 0.), ((0., 1., 0.), (-1., 0., 0.), (0., 0., 1.))),
                    (-rail["v1_usable_travel"]/2, rail["v1_usable_travel"]/2),
                    rail["mount_top_z"], rail["carriage_top_z"], arm["shoulder_height_m"],
                    arm["upper_arm_m"], arm["forearm_m"],
                    tuple(AXES[a] for a in arm["axes_in_successive_parent_frames"]),
                    tuple(tuple(radians(a) for a in pair) for pair in arm["joint_limits_deg"]),
                    wrist["wrist_center_to_flange"], wrist["coupling_length"],
                    wrist["holder_length"], wrist["exposed_pen_length"],
                    tuple(d["wig"]["center_offset_from_elbow_upper_arm_local_m"]),
                    tuple(d["wig"]["proxy_box_m"]), tuple(cradle["center_xy"]), 1., .45,
                    tuple(radians(a) for a in cradle["tilt_deg"]),
                    tuple((k, tuple(v)) for k, v in d["canvas_presets"].items()))


def _bounded(value: float, bounds: tuple[float, float], name: str) -> float:
    value = _number(value, name)
    if not bounds[0] <= value <= bounds[1]:
        raise ValueError(f"LIMIT: {name}={value} outside {bounds}")
    return value


def arm_edges(g: Geometry, s: float, q: Sequence[float]) -> tuple[Edge, ...]:
    """Return the proposed link tree for an ideal, unloaded pose (m, rad)."""
    s = _bounded(s, g.carriage_limits, "carriage")
    if len(q) != 6:
        raise ValueError("expected six rotary angles J1..J6")
    q = tuple(_bounded(a, b, f"J{i+1}") for i, (a, b) in enumerate(zip(q, g.joint_limits)))
    rotations = tuple(_rotation(a, t) for a, t in zip(g.axes, q))
    def edge(p: str, c: str, t: Vec = ZERO, r: Mat = IDENTITY_ROTATION) -> Edge:
        return Edge(p, c, Transform(t, r))
    return (
        Edge("world", "rail_base", g.world_from_study),
        edge("rail_base", "rail_carriage", (0., s, g.carriage_bottom)),
        edge("rail_carriage", "base_link", (0., 0., g.carriage_top-g.carriage_bottom)),
        edge("base_link", "shoulder_yaw", (0., 0., g.shoulder_height-g.carriage_top), rotations[0]),
        edge("shoulder_yaw", "upper_arm", ZERO, rotations[1]),
        edge("upper_arm", "forearm", (g.upper, 0., 0.), rotations[2]),
        edge("forearm", "wrist_roll", (g.fore, 0., 0.), rotations[3]),
        edge("wrist_roll", "wrist_pitch", ZERO, rotations[4]),
        edge("wrist_pitch", "wrist_center", ZERO, rotations[5]),
        edge("wrist_center", "tool_mount", (g.flange, 0., 0.)),
        edge("tool_mount", "attachment_face", (g.coupling, 0., 0.)),
        edge("attachment_face", "holder_end", (g.holder, 0., 0.)),
        edge("tool_mount", "nominal_tool_tip", (g.coupling+g.holder+g.pen, 0., 0.)),
        edge("upper_arm", "wig_reference", _add((g.upper, 0., 0.), g.wig_offset)),
    )


def world_poses(edges: Sequence[Edge]) -> dict[str, Transform]:
    """Compose ordered edges; reject duplicate children or missing parents."""
    result = {"world": Transform()}
    for e in edges:
        if e.child in result or e.parent not in result:
            raise ValueError(f"invalid frame tree edge {e.parent} -> {e.child}")
        result[e.child] = result[e.parent] @ e.transform
    return result


@dataclass(frozen=True)
class Canvas:
    width: float
    height: float
    edge: Edge


def canvas(g: Geometry, preset: str, orientation: str, tilt_rad: float) -> Canvas:
    """Configured pre-episode canvas: +X U, +Y -V, +Z outward normal."""
    presets = dict(g.presets)
    if preset not in presets or orientation not in ("portrait", "landscape"):
        raise ValueError("unknown canvas preset or orientation")
    t = _bounded(tilt_rad, g.tilt_limits, "canvas tilt")
    w, h = presets[preset]
    if orientation == "portrait":
        w, h = h, w
    x, y = g.canvas_xy
    c, s = cos(t), sin(t)
    study_canvas = Transform((x, y, g.canvas_height_base+g.canvas_height_amplitude*s),
                             ((0., -c, -s), (1., 0., 0.), (0., -s, c)))
    return Canvas(w, h, Edge("rail_base", "canvas", study_canvas))
