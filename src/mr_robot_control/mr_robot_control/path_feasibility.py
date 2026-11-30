"""ROB-01B1: nominal, sampled fixed-index feasibility; never executable motion."""
from dataclasses import dataclass
from hashlib import sha256
import json
from math import ceil, dist
from pathlib import Path

from .geometry import Model, load_model, GEOMETRY_HASH
from .inverse_kinematics import inverse
from .kinematics import forward
from .transforms import Pose, real

MAX_SAMPLES = 4096
MAX_INDICES = 32
# Tool +X toward surface (-canvas Z), +Y along canvas X, +Z along -canvas Y.
TOOL_IN_CANVAS = ((0., 1., 0.), (0., 0., -1.), (-1., 0., 0.))
ART_MANIFEST_HASH = '81dd44b452949b9f6e9c53e188c24d61e8a833d191ca3221e6f66dea106ce35a'


@dataclass(frozen=True)
class Canvas:
    model: Model
    preset: str
    orientation: str
    width_m: float
    height_m: float
    pose: Pose


def load_canvas(repo: Path, fixtures: Path, name: str) -> Canvas:
    model = load_model(repo, fixtures, name)
    raw = (fixtures / name).read_bytes()
    if sha256(raw).hexdigest() != model.description_sha256:
        raise ValueError('STALE_REVISION: canvas description')
    config = json.loads(raw)['canvas_configuration']
    return Canvas(model, config['preset'], config['orientation'], config['width_m'],
                  config['height_m'], forward(model, (0.,)*7)['canvas'])


@dataclass(frozen=True)
class Intent:
    plan_id: str
    stroke_id: str
    points: tuple[tuple[float, float], ...]


def load_review_stroke(repo: Path, bundle: Path, canvas: Canvas, case: str,
                       stroke_id: str) -> Intent:
    """Only accepted ART-01 synthetic review bundle, not an actual tool binding."""
    from mr_robot_interfaces import Validator, strict_loads, verify_artifact

    raw = (bundle / 'manifest.json').read_bytes()
    if sha256(raw).hexdigest() != ART_MANIFEST_HASH:
        raise ValueError('STALE_REVISION: ART-01 manifest')
    manifest = strict_loads(raw)
    if manifest['geometry_sha256'] != GEOMETRY_HASH or manifest['interchange_version'] != '1.0.0':
        raise ValueError('STALE_REVISION: art authority')
    entry = next((x for x in manifest['cases'] if x['case'] == case), None)
    if entry is None or (entry['preset'], entry['orientation']) != (
            canvas.preset, canvas.orientation):
        raise ValueError('canvas binding mismatch')
    plan_path = verify_artifact(bundle, entry['plan'])
    data = plan_path.read_bytes()
    if sha256(data).hexdigest() != entry['plan']['sha256']:
        raise ValueError('STALE_REVISION: plan bytes')
    plan = strict_loads(data)
    Validator(repo).validate_v1_request(plan)
    if (plan['plan_id'] != entry['plan_id'] or plan['canvas'] != entry['canvas']
            or plan['source'] != entry['source'] or
            (plan['canvas']['width_m'], plan['canvas']['height_m']) !=
            (canvas.width_m, canvas.height_m)):
        raise ValueError('plan binding mismatch')
    verify_artifact(bundle, plan['source'])
    stroke = next((x for x in plan['strokes'] if x['stroke_id'] == stroke_id), None)
    if stroke is None or stroke['orientation_policy'] != 'surface_normal':
        raise ValueError('unknown or unsupported stroke')
    return Intent(plan['plan_id'], stroke_id,
                  tuple((p['u_m'], p['v_m']) for p in stroke['points']))


@dataclass(frozen=True)
class Target:
    phase: str
    pose: Pose


@dataclass(frozen=True)
class Sample:
    target: Target
    coordinates: tuple[float, ...]


@dataclass(frozen=True)
class Attempt:
    carriage_m: float
    samples: tuple[Sample, ...]
    failure: str | None
    failed_index: int | None


@dataclass(frozen=True)
class Assessment:
    attempts: tuple[Attempt, ...]
    selected: Attempt | None
    # This result never authorizes execution, even with every sample solved.
    status: str = 'OFFLINE_SAMPLED_ONLY'


def targets(canvas: Canvas, points: tuple[tuple[float, float], ...], *,
            spacing_m: float = .01, lift_m: float = .05) -> tuple[Target, ...]:
    """Preserve ordered vertices; sample approach, contact and retract separately."""
    spacing_m, lift_m = real(spacing_m), real(lift_m)
    if spacing_m <= 0 or lift_m <= 0:
        raise ValueError('positive spacing and lift required')
    if not 2 <= len(points) <= MAX_SAMPLES:
        raise ValueError('stroke point count outside local bounds')
    uv = []
    for point in points:
        if len(point) != 2:
            raise ValueError('expected centered canvas u,v')
        u, v = map(real, point)
        if abs(u) > canvas.width_m/2 or abs(v) > canvas.height_m/2:
            raise ValueError('point outside canvas')
        uv.append((u, v, 0.))
    if any(a == b for a, b in zip(uv, uv[1:])):
        raise ValueError('duplicate consecutive point')
    start = (*uv[0][:2], lift_m)
    end = (*uv[-1][:2], lift_m)
    out = [Target('approach', canvas.pose @ Pose(start, TOOL_IN_CANVAS))]
    segments = [('approach', start, uv[0]),
                *(('contact', a, b) for a, b in zip(uv, uv[1:])),
                ('retract', uv[-1], end)]
    for phase, a, b in segments:
        ratio = dist(a, b)/spacing_m
        if not 0 < ratio <= MAX_SAMPLES:
            raise ValueError('sample budget exceeded')
        n = ceil(ratio)
        if len(out)+n > MAX_SAMPLES:
            raise ValueError('sample budget exceeded')
        for i in range(1, n+1):
            p = b if i == n else tuple(x+(y-x)*i/n for x, y in zip(a, b))
            # First surface endpoint belongs to contact, not free approach.
            label = 'contact' if phase == 'approach' and i == n else phase
            out.append(Target(label, canvas.pose @ Pose(p, TOOL_IN_CANVAS)))
    return tuple(out)


def assess(canvas: Canvas, path: tuple[Target, ...], indices: tuple[float, ...], *,
           reference: tuple[float, ...], max_joint_step_rad: float = .15) -> Assessment:
    """Greedy reference-nearest search per index. Failure is not global infeasibility.

    Reject singular samples and over-limit direct angular steps, without modulo
    wrapping. First sample is an independent IK seed, not a validated entry move.
    No inter-sample collision, timing, actual attachment or motion authorization.
    """
    model = canvas.model
    ref = model.validate(reference)
    max_step = real(max_joint_step_rad)
    if not 0 < max_step <= 3.141592653589793:
        raise ValueError('invalid local angular step bound')
    if not 2 <= len(path) <= MAX_SAMPLES or not all(isinstance(t, Target) for t in path):
        raise ValueError('invalid sampled path')
    if not 1 <= len(indices) <= MAX_INDICES:
        raise ValueError('invalid index count')
    rail = tuple(real(s) for s in indices)
    if len(set(rail)) != len(rail):
        raise ValueError('duplicate carriage index')
    for s in rail:
        model.validate((s, *ref[1:]))
    attempts = []
    for s in sorted(rail, key=lambda v: (abs(v-ref[0]), v)):
        previous = (s, *ref[1:])
        samples = []
        failure = None
        failed_index = None
        for i, target in enumerate(path):
            result = inverse(model, target.pose, s, previous)
            regular = tuple(sol for sol in result.solutions if not sol.singularities)
            eligible = tuple(sol for sol in regular if i == 0 or all(
                abs(a-b) <= max_step for a, b in zip(sol.coordinates[1:], previous[1:])))
            if not eligible:
                failure = ('SAMPLED_CONTINUUM_UNRESOLVED' if result.sampled_continuum else
                           result.reason if not result.solutions else
                           'SINGULAR_SAMPLE' if not regular else 'JOINT_STEP_EXCEEDED')
                failed_index = i
                break
            previous = eligible[0].coordinates
            samples.append(Sample(target, previous))
        attempts.append(Attempt(s, tuple(samples), failure, failed_index))
    selected = next((a for a in attempts if a.failure is None), None)
    return Assessment(tuple(attempts), selected)
