"""Conservative offline proxy screening, without pair exemptions or execution authority."""
from dataclasses import dataclass
from hashlib import sha256
from itertools import combinations
import json
from math import hypot
from pathlib import Path

from .geometry import GEOMETRY_HASH, MANIFEST_HASH, Model, load_model
from .kinematics import forward
from .transforms import Pose, Vec, cross, dot, mv, real, scale, sub, transpose, vec

SEED_HASH = '85bb63ed8e9a8cb2979558b739ac950926fef056178a11ad34ca7cf586ac74ad'
SEED_PATH = 'docs/mechanical/specifications/MR-01-dynamics-seed.yaml'
CLEARANCE_M = .01
# Local floating-point screening guard; not a directed-rounding proof.
GUARD_M = 1e-10
MAX_DEPTH = 10


@dataclass(frozen=True)
class Proxy:
    id: str
    frame: str
    center: Vec
    shape: str
    # Box half extents, sphere radius, or cylinder (half length, radius).
    dimensions: tuple[float, ...]

    def __post_init__(self):
        n = {'box': 3, 'sphere': 1, 'cylinder_x': 2}.get(self.shape)
        dims = tuple(real(x) for x in self.dimensions)
        if not self.id or not self.frame or n != len(dims) or any(x <= 0 for x in dims):
            raise ValueError('invalid collision proxy')
        object.__setattr__(self, 'dimensions', dims)
        object.__setattr__(self, 'center', vec(self.center))

    @property
    def radius(self) -> float:
        return hypot(*self.dimensions)


@dataclass(frozen=True)
class Scene:
    model: Model
    proxies: tuple[Proxy, ...]
    properties_sha256: str

    def __post_init__(self):
        frames = {'world', *(e.child for e in self.model.edges)}
        if (not self.proxies or len({p.id for p in self.proxies}) != len(self.proxies)
                or any(p.frame not in frames for p in self.proxies)):
            raise ValueError('invalid proxy inventory')

    def placed(self, coordinates: tuple[float, ...]) -> dict[str, 'Placed']:
        frames = forward(self.model, coordinates)
        return {p.id: Placed(p, frames[p.frame] @ Pose(p.center)) for p in self.proxies}


def load_scene(repo: Path, fixtures: Path, name: str) -> Scene:
    """Load exactly one accepted, configuration-bound pair of private sidecars."""
    model = load_model(repo, fixtures, name)
    if sha256((repo / SEED_PATH).read_bytes()).hexdigest() != SEED_HASH:
        raise ValueError('STALE_REVISION: dynamics seed')
    manifest = (fixtures / 'SHA256SUMS').read_bytes()
    if sha256(manifest).hexdigest() != MANIFEST_HASH:
        raise ValueError('STALE_REVISION: mechanical manifest')
    entries = {n: h for h, n in (line.split('  ') for line in manifest.decode().splitlines())}
    prop_name = name.removesuffix('.kinematics.json') + '.properties.json'
    raw = (fixtures / prop_name).read_bytes()
    digest = sha256(raw).hexdigest()
    if digest != entries.get(prop_name):
        raise ValueError('STALE_REVISION: properties bytes')
    data = json.loads(raw)
    if (data['format'], data['geometry_revision'], data['geometry_sha256'],
        data['dynamics_seed_sha256'], data['kinematics_sha256'], data['runtime_ready']) != (
            'mr01-offline-mechanical-properties/1', '0.6.0', GEOMETRY_HASH, SEED_HASH,
            model.description_sha256, False):
        raise ValueError('unsupported or mismatched mechanical properties')
    proxies = []
    for item in data['collision_proxies']:
        shape = item['shape']
        if shape == 'box':
            dims = tuple(real(x)/2 for x in item['size_m'])
        elif shape == 'sphere':
            dims = (item['radius_m'],)
        elif shape == 'cylinder_x':
            dims = (real(item['length_m'])/2, item['radius_m'])
        else:
            raise ValueError('unsupported proxy shape')
        proxies.append(Proxy(item['id'], item['frame'], item['center_m'], shape, dims))
    return Scene(model, tuple(proxies), digest)


@dataclass(frozen=True)
class Placed:
    proxy: Proxy
    pose: Pose

    def support_radius(self, direction: Vec) -> float:
        """Half-width along a unit world direction (exact primitive formula)."""
        x, y, z = mv(transpose(self.pose.r), direction)
        d = self.proxy.dimensions
        if self.proxy.shape == 'box':
            return sum(a*abs(b) for a, b in zip(d, (x, y, z)))
        if self.proxy.shape == 'sphere':
            return d[0]
        return d[0]*abs(x) + d[1]*hypot(y, z)

    def strictly_contains(self, point: Vec) -> bool:
        x, y, z = mv(transpose(self.pose.r), sub(point, self.pose.p))
        d = self.proxy.dimensions
        if self.proxy.shape == 'box':
            return all(abs(v) < a-GUARD_M for v, a in zip((x, y, z), d))
        if self.proxy.shape == 'sphere':
            return hypot(x, y, z) < d[0]-GUARD_M
        return abs(x) < d[0]-GUARD_M and hypot(y, z) < d[1]-GUARD_M


@dataclass(frozen=True)
class PairResult:
    pair: tuple[str, str]
    status: str
    lower_bound_m: float


def screen_pair(a: Placed, b: Placed) -> PairResult:
    """Finite separating-axis lower bound, not an exact distance/penetration solver.

    Each positive projection gap lower-bounds Euclidean separation. Failure to
    find a separating axis is NOT proof of intersection for general primitives.
    """
    pair = tuple(sorted((a.proxy.id, b.proxy.id)))
    if pair[0] == pair[1]:
        raise ValueError('pair requires distinct proxies')
    delta = sub(b.pose.p, a.pose.p)
    aa, bb = transpose(a.pose.r), transpose(b.pose.r)
    axes = (delta, *aa, *bb, *(cross(x, y) for x in aa for y in bb))
    lower = 0.
    for axis in axes:
        norm = hypot(*axis)
        if norm <= 1e-12:
            continue
        u = scale(axis, 1/norm)
        lower = max(lower, abs(dot(delta, u))-a.support_radius(u)-b.support_radius(u)-GUARD_M)
    spheres_overlap = (a.proxy.shape == b.proxy.shape == 'sphere' and
                       hypot(*delta) < a.proxy.radius+b.proxy.radius-GUARD_M)
    if spheres_overlap or a.strictly_contains(b.pose.p) or b.strictly_contains(a.pose.p):
        status = 'INTERSECTION_WITNESS'
    elif lower >= CLEARANCE_M:
        status = 'PROXY_CLEARANCE_ESTABLISHED'
    else:
        status = 'CLEARANCE_UNCERTIFIED'
    return PairResult(pair, status, lower)


def screen_configuration(scene: Scene, coordinates: tuple[float, ...]) -> tuple[PairResult, ...]:
    """Every unordered pair, including fixed structural pairs; no exemptions."""
    placed = scene.placed(coordinates)
    return tuple(screen_pair(a, b) for a, b in combinations(placed.values(), 2))


def motion_coefficients(model: Model, proxy: Proxy) -> tuple[float, ...]:
    """Global upper bounds on point displacement per unit coordinate change.

    For a revolute ancestor, use the sum of downstream offsets and the proxy
    radius. For prismatic ancestors use one metre per metre. Include maximum
    downstream prismatic extension in ancestor lever-arm bounds.
    """
    radius = hypot(*proxy.center) + proxy.radius
    result = {}
    frame = proxy.frame
    while frame != 'world':
        edge = model.edge(frame)
        if edge.kind == 'revolute':
            result[edge.coordinate] = radius
        elif edge.kind == 'prismatic':
            result[edge.coordinate] = 1.
            radius += max(abs(x) for x in edge.limits)
        elif edge.kind != 'fixed':
            raise ValueError('unsupported edge kind')
        radius += hypot(*edge.origin.p)
        frame = edge.parent
    return tuple(result.get(e.coordinate, 0.) for e in model.moving)


@dataclass(frozen=True)
class IntervalResult:
    pair: tuple[str, str]
    status: str
    evaluations: int
    interval: tuple[float, float]
    sample: PairResult | None


def screen_interval(scene: Scene, pair: tuple[str, str], start: tuple[float, ...],
                    end: tuple[float, ...], *, max_depth: int = 6) -> IntervalResult:
    """Bound ONE named pair on a linear joint-coordinate interpolation.

    If midpoint clearance minus maximum possible point travel on both bodies
    exceeds the trial threshold, the interval is certified for these proxies.
    Otherwise subdivide or reject. This is not a Cartesian, timed, or runtime
    trajectory validation and cannot authorize motion.
    """
    if type(max_depth) is not int or not 0 <= max_depth <= MAX_DEPTH:
        raise ValueError('invalid subdivision depth')
    start, end = scene.model.validate(start), scene.model.validate(end)
    proxies = {p.id: p for p in scene.proxies}
    if len(pair) != 2 or pair[0] == pair[1] or any(p not in proxies for p in pair):
        raise ValueError('unknown or invalid pair')
    pair = tuple(sorted(pair))
    ca, cb = (motion_coefficients(scene.model, proxies[p]) for p in pair)
    travel = sum((a+b)*abs(x-y) for a, b, x, y in zip(ca, cb, start, end))
    cache = {}

    def evaluate(t):
        if t not in cache:
            q = tuple(x+(y-x)*t for x, y in zip(start, end)) if 0 < t < 1 else (
                start if t == 0 else end)
            placed = scene.placed(q)
            cache[t] = screen_pair(*(placed[p] for p in pair))
        return cache[t]

    for t in (0., 1.):
        sample = evaluate(t)
        if sample.status != 'PROXY_CLEARANCE_ESTABLISHED':
            return IntervalResult(pair, 'SAMPLE_REJECTED', len(cache), (t, t), sample)

    def visit(lo, hi, depth):
        mid = (lo+hi)/2
        sample = evaluate(mid)
        if sample.status != 'PROXY_CLEARANCE_ESTABLISHED':
            return IntervalResult(pair, 'SAMPLE_REJECTED', len(cache), (mid, mid), sample)
        if sample.lower_bound_m - travel*(hi-lo)/2 - GUARD_M >= CLEARANCE_M:
            return None
        if depth == max_depth:
            return IntervalResult(pair, 'SWEEP_UNCERTIFIED', len(cache), (lo, hi), sample)
        return visit(lo, mid, depth+1) or visit(mid, hi, depth+1)

    failure = visit(0., 1., 0)
    return failure or IntervalResult(pair, 'PROXY_SWEEP_ESTABLISHED', len(cache), (0., 1.), None)


def screen_segment(scene: Scene, start: tuple[float, ...], end: tuple[float, ...], *,
                   max_depth: int = 6) -> tuple[IntervalResult, ...]:
    """Report each unordered pair on one joint-linear segment; no policy exemptions.

    A caller must retain every result; no single successful pair is a scene pass.
    Even all-pair proxy success is not runtime clearance or execution authority.
    """
    return tuple(screen_interval(scene, (a.id, b.id), start, end, max_depth=max_depth)
                 for a, b in combinations(scene.proxies, 2))
