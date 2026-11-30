"""ROB-DEC-008 offline tool geometry, no contact or assembly allowances.

Exact private TOOL-01B artifact bytes are external inputs; do not install Role 05
source in the robotics branch. All poses and sweeps are modeled, not measured.
"""
from dataclasses import dataclass
from hashlib import sha256
from itertools import combinations
import json
from math import hypot
from pathlib import Path

from .collision import (CLEARANCE_M, GUARD_M, MAX_DEPTH, Placed, Proxy,
                        Scene, load_scene, motion_coefficients, screen_pair)
from .geometry import GEOMETRY_HASH
from .inverse_kinematics import IKResult, inverse
from .kinematics import forward
from .transforms import Pose, Vec, add, cross, dot, mv, real, scale, sub, transpose

TOOL_HASH = '2ffe0fb864a5fae4384c415707cb00bdc5918dbd52cc6e23d1cd9129dfd13fce'
DEFINITION_HASH = '79f3dada0f117402835d00b0f83a7722e84111aaf4c21e7c043e276e9de3237a'
TOOL_IDS = ('holder_core', 'holder_guide', 'pen_body', 'pen_nib')
CLEAR = 'PROXY_CLEARANCE_ESTABLISHED'
UNKNOWN = 'CLEARANCE_UNCERTIFIED'
INTERSECTION = 'INTERSECTION_WITNESS'
SWEEP_CLEAR = 'PROXY_SWEEP_ESTABLISHED'
PHASES = ('park', 'transit', 'approach', 'contact', 'retract')


@dataclass(frozen=True)
class Component:
    id: str
    frame: str
    shape: str
    x0: float
    x1: float
    radius: float
    bore: float = 0.

    @property
    def moving(self):
        return self.frame == 'pen_slider'


@dataclass(frozen=True)
class ToolPlaced:
    """Pose origin is the component's source frame, not its centroid."""
    part: Component
    pose: Pose

    @property
    def id(self):
        return self.part.id

    @property
    def center(self):
        return (self.pose @ Pose(((self.part.x0+self.part.x1)/2, 0., 0.))).p

    def support(self, direction):
        """Exact directional support relative to frame origin, including cone.

        The annulus and its filled convex hull have the same external support;
        the bore is preserved in containment and the coaxial guide fit below.
        """
        x, y, z = mv(transpose(self.pose.r), direction)
        p = self.part
        radial = p.radius*hypot(y, z)
        if p.shape == 'cone_x':
            return max(p.x0*x+radial, p.x1*x)
        return max(p.x0*x, p.x1*x)+radial

    def contains(self, point):
        x, y, z = mv(transpose(self.pose.r), sub(point, self.pose.p))
        p = self.part
        radial = hypot(y, z)
        if not p.x0+GUARD_M < x < p.x1-GUARD_M:
            return False
        if p.shape == 'annulus_x':
            return p.bore+GUARD_M < radial < p.radius-GUARD_M
        if p.shape == 'cone_x':
            # Signed distance to the conical side in its axial/radial section.
            length = p.x1-p.x0
            return (p.radius*(p.x1-x)-length*radial)/hypot(length, p.radius) > GUARD_M
        return radial < p.radius-GUARD_M

    def witness_candidates(self):
        p = self.part
        x = (p.x0+p.x1)/2
        if p.shape == 'annulus_x':
            r = (p.bore+p.radius)/2
            local = ((x, r, 0.), (x, -r, 0.), (x, 0., r), (x, 0., -r))
        else:
            local = ((x, 0., 0.),)
        return tuple((self.pose @ Pose(v)).p for v in local)


@dataclass(frozen=True)
class ToolScene:
    mechanical: Scene
    components: tuple[Component, ...]
    unloaded_slider: Vec
    slider_axis: Vec
    apex_in_slider: Vec
    travel: tuple[float, float]
    tool_sha256: str
    definition_sha256: str

    def validate(self, coordinates):
        if len(coordinates) != 8:
            raise ValueError('expected s,J1..J6,compression')
        q = self.mechanical.model.validate(coordinates[:7])
        delta = real(coordinates[7])
        if not self.travel[0] <= delta <= self.travel[1]:
            raise ValueError('LIMIT: compression')
        return (*q, delta)

    def frames(self, coordinates):
        q = self.validate(coordinates)
        f = forward(self.mechanical.model, q[:7])
        f['pen_slider'] = f['attachment_face'] @ Pose(
            add(self.unloaded_slider, scale(self.slider_axis, q[7])))
        f['actual_tcp'] = f['pen_slider'] @ Pose(self.apex_in_slider)
        return f

    def placed(self, coordinates):
        f = self.frames(coordinates)
        out = {p.id: Placed(p, f[p.frame] @ Pose(p.center))
               for p in self.mechanical.proxies if p.id not in ('holder', 'pen')}
        out.update((p.id, ToolPlaced(p, f[p.frame])) for p in self.components)
        return out

    def coefficients(self, proxy_id):
        for p in self.mechanical.proxies:
            if p.id == proxy_id and p.id not in ('holder', 'pen'):
                return (*motion_coefficients(self.mechanical.model, p), 0.)
        p = next(p for p in self.components if p.id == proxy_id)
        # Bound all possible component points by a sphere in attachment_face.
        # Maximum unloaded/deflected axial reach, including the entire travel.
        shift = hypot(*self.unloaded_slider)+max(abs(x) for x in self.travel) if p.moving else 0.
        radius = hypot(shift+max(abs(p.x0), abs(p.x1)), p.radius)
        envelope = Proxy(p.id, 'attachment_face', (0.,)*3, 'sphere', (radius,))
        return (*motion_coefficients(self.mechanical.model, envelope), float(p.moving))


def load_tool_scene(repo: Path, fixtures: Path, name: str, artifacts: Path) -> ToolScene:
    """Exact accepted geometry and definition, loaded separately from Role 03 source."""
    sc = load_scene(repo, fixtures, name)
    raw = (artifacts/'pen-v1.json').read_bytes()
    definition = (artifacts/'pen-v1-definition.json').read_bytes()
    if sha256(raw).hexdigest() != TOOL_HASH or sha256(definition).hexdigest() != DEFINITION_HASH:
        raise ValueError('STALE_REVISION: TOOL-01B artifact bytes')
    d, td = json.loads(raw), json.loads(definition)
    if (d['format'] != 'mr01-offline-pen-candidate/1' or d['runtime_ready'] is not False
            or d['geometry_sha256'] != GEOMETRY_HASH
            or td['geometry']['sha256'] != TOOL_HASH or td['geometry']['bytes'] != len(raw)
            or d['replace_temporary_ids'] != ['holder', 'pen']
            or d['retain_robot_side_id'] != 'coupling'):
        raise ValueError('unsupported TOOL-01B geometry binding')
    components = tuple(Component(p['id'], p['frame'], p['shape'], p['x0_m'], p['x1_m'],
                                 p['radius_m'], p.get('bore_radius_m', 0.)) for p in d['components'])
    ids = {p.id for p in sc.proxies}
    if (tuple(p.id for p in components) != TOOL_IDS or not {'holder', 'pen', 'coupling'} <= ids
            or set(TOOL_IDS) & ids):
        raise ValueError('unexpected replacement inventory')
    return ToolScene(sc, components, tuple(d['unloaded_slider_in_attachment_m']),
                     tuple(d['slider_axis_in_attachment']), tuple(d['nib_apex_in_slider_m']),
                     tuple(d['compliance']['travel_m']), TOOL_HASH, DEFINITION_HASH)


def inverse_actual_tcp(scene: ToolScene, target_world: Pose, s: float, compression: float,
                       reference: tuple[float, ...] | None = None) -> IKResult:
    """Translate the actual apex target into the unloaded nominal IK target.

    Returns seven-coordinate robot candidates, with compression supplied separately.
    No collision selection, actual measurement or contact authorization.
    """
    delta = real(compression)
    if not scene.travel[0] <= delta <= scene.travel[1]:
        raise ValueError('LIMIT: compression')
    return inverse(scene.mechanical.model, target_world @ Pose(scale(scene.slider_axis, -delta)),
                   s, reference)


@dataclass(frozen=True)
class ToolPairResult:
    pair: tuple[str, str]
    status: str
    lower_bound_m: float
    witness_world_m: Vec | None
    method: str


def _id(p):
    return p.id if isinstance(p, ToolPlaced) else p.proxy.id


def _center(p):
    return p.center if isinstance(p, ToolPlaced) else p.pose.p


def _support(p, direction):
    return p.support(direction) if isinstance(p, ToolPlaced) else p.support_radius(direction)


def _contains(p, point):
    return p.contains(point) if isinstance(p, ToolPlaced) else p.strictly_contains(point)


def _witnesses(p):
    return p.witness_candidates() if isinstance(p, ToolPlaced) else (p.pose.p,)


def _projection_gap(a, b, axis):
    delta = sub(b.pose.p, a.pose.p)
    return max(dot(delta, axis)-_support(b, scale(axis, -1.))-_support(a, axis),
               -dot(delta, axis)-_support(a, scale(axis, -1.))-_support(b, axis))


def _screen(a, b, compression):
    pair = tuple(sorted((_id(a), _id(b))))
    if not isinstance(a, ToolPlaced) and not isinstance(b, ToolPlaced):
        original = screen_pair(a, b)
        witness = next((p for p in (a.pose.p, b.pose.p) if _contains(a, p) and _contains(b, p)), None)
        # B2 sphere overlap may be established without either centre inside.
        if original.status == INTERSECTION and witness is None and a.proxy.shape == b.proxy.shape == 'sphere':
            direction = sub(b.pose.p, a.pose.p)
            point = add(a.pose.p, scale(direction, a.proxy.radius/(a.proxy.radius+b.proxy.radius)))
            if _contains(a, point) and _contains(b, point):
                witness = point
        return ToolPairResult(pair, original.status, original.lower_bound_m, witness, 'UNCHANGED_B2')
    aa, bb = transpose(a.pose.r), transpose(b.pose.r)
    axes = (sub(_center(b), _center(a)), *aa, *bb, *(cross(x, y) for x in aa for y in bb))
    lower = 0.
    for axis in axes:
        n = hypot(*axis)
        if n > 1e-12:
            lower = max(lower, _projection_gap(a, b, scale(axis, 1/n))-GUARD_M)
    method = 'ANALYTIC_SUPPORT'
    if pair == ('holder_guide', 'pen_body'):
        # Only called with the exact loaded tool's coaxial frames. Radial bore
        # clearance is a lower bound irrespective of axial overlap. Do not
        # treat it as permission, or use a filled cylinder as occupied volume.
        guide, body = (a, b) if _id(a) == 'holder_guide' else (b, a)
        expected = guide.pose @ Pose((.130-compression, 0., 0.))
        if expected == body.pose:
            radial_gap = guide.part.bore-body.part.radius
            lower = max(lower, radial_gap-GUARD_M)
            method = 'COAXIAL_GUIDE_RADIAL_BOUND'
    witness = next((p for p in (*_witnesses(a), *_witnesses(b))
                    if _contains(a, p) and _contains(b, p)), None)
    status = INTERSECTION if witness is not None else CLEAR if lower >= CLEARANCE_M else UNKNOWN
    return ToolPairResult(pair, status, lower, witness, method)


@dataclass(frozen=True)
class ToolConfigurationReview:
    coordinates: tuple[float, ...]
    phase: str
    description_sha256: str
    properties_sha256: str
    tool_sha256: str
    definition_sha256: str
    actual_tcp: Pose
    pairs: tuple[ToolPairResult, ...]

    @property
    def status(self):
        return ('ALL_PROXY_CLEARANCES_ESTABLISHED' if self.pairs and all(p.status == CLEAR for p in self.pairs)
                else 'CONFIGURATION_REJECTED')


def review_tool_configuration(repo, fixtures, name, artifacts, coordinates, *, phase):
    scene = load_tool_scene(repo, fixtures, name, artifacts)
    if phase not in PHASES:
        raise ValueError('unsupported offline phase')
    q = scene.validate(coordinates)
    placed = scene.placed(q)
    pairs = tuple(_screen(a, b, q[7]) for a, b in combinations(placed.values(), 2))
    count = len(scene.mechanical.proxies)+2
    if len(placed) != count or len(pairs) != count*(count-1)//2 or len({p.pair for p in pairs}) != len(pairs):
        raise ValueError('incomplete replacement inventory')
    return ToolConfigurationReview(q, phase, scene.mechanical.model.description_sha256,
                                   scene.mechanical.properties_sha256, scene.tool_sha256,
                                   scene.definition_sha256, scene.frames(q)['actual_tcp'], pairs)


@dataclass(frozen=True)
class ToolIntervalResult:
    pair: tuple[str, str]
    status: str
    evaluations: int
    interval: tuple[float, float]
    travel_bound_m: float
    sample: ToolPairResult | None


@dataclass(frozen=True)
class ToolSegmentReview:
    start: tuple[float, ...]
    end: tuple[float, ...]
    description_sha256: str
    properties_sha256: str
    tool_sha256: str
    definition_sha256: str
    pairs: tuple[ToolIntervalResult, ...]

    @property
    def status(self):
        return ('ALL_PROXY_SWEEPS_ESTABLISHED' if self.pairs and all(p.status == SWEEP_CLEAR for p in self.pairs)
                else 'SEGMENT_REJECTED')


def review_tool_segment(repo, fixtures, name, artifacts, start, end, *, max_depth=6):
    """Eight-coordinate linear interpolation, complete pair review, no allowances."""
    scene = load_tool_scene(repo, fixtures, name, artifacts)
    if type(max_depth) is not int or not 0 <= max_depth <= MAX_DEPTH:
        raise ValueError('invalid subdivision depth')
    start, end = scene.validate(start), scene.validate(end)
    keys = tuple(scene.placed(start))
    coeffs = {p: scene.coefficients(p) for p in keys}
    # Reuse placed geometry across pairs, while tracking pair-specific evaluation counts.
    cache = {}

    def pose_at(t):
        if t not in cache:
            q = start if t == 0. else end if t == 1. else tuple(x+(y-x)*t for x, y in zip(start, end))
            cache[t] = (scene.placed(q), q[7])
        return cache[t]

    def interval(a, b):
        pair = tuple(sorted((a, b)))
        travel = sum((x+y)*abs(u-v) for x, y, u, v in zip(coeffs[a], coeffs[b], start, end))
        samples = {}

        def evaluate(t):
            if t not in samples:
                placed, delta = pose_at(t)
                samples[t] = _screen(placed[a], placed[b], delta)
            return samples[t]

        def reject(t, sample):
            return ToolIntervalResult(pair, 'SAMPLE_REJECTED', len(samples), (t, t), travel, sample)

        for t in (0., 1.):
            result = evaluate(t)
            if result.status != CLEAR:
                return reject(t, result)

        def visit(lo, hi, depth):
            mid = (lo+hi)/2
            result = evaluate(mid)
            if result.status != CLEAR:
                return reject(mid, result)
            if result.lower_bound_m-travel*(hi-lo)/2-GUARD_M >= CLEARANCE_M:
                return None
            if depth == max_depth:
                return ToolIntervalResult(pair, 'SWEEP_UNCERTIFIED', len(samples), (lo, hi), travel, result)
            return visit(lo, mid, depth+1) or visit(mid, hi, depth+1)

        return visit(0., 1., 0) or ToolIntervalResult(pair, SWEEP_CLEAR, len(samples), (0., 1.), travel, None)

    results = tuple(interval(a, b) for a, b in combinations(keys, 2))
    if len(results) != len(keys)*(len(keys)-1)//2 or len({p.pair for p in results}) != len(results):
        raise ValueError('incomplete replacement sweep inventory')
    return ToolSegmentReview(start, end, scene.mechanical.model.description_sha256,
                             scene.mechanical.properties_sha256, scene.tool_sha256,
                             scene.definition_sha256, results)
