"""Analytical MR-01 fixed-carriage nominal IK; no collision or motion claims."""
from dataclasses import dataclass
from itertools import product
from math import atan2, cos, hypot, pi, sin, sqrt, tau

from .geometry import Model
from .kinematics import forward
from .transforms import Pose, rotation, mm, transpose, mv, sub, real

# Proposed offline numerical settings, not runtime tracking tolerances.
SINGULAR = 1e-10
ROUNDING = 1e-12
RESIDUAL = 1e-9
X, Y, Z = (1., 0., 0.), (0., 1., 0.), (0., 0., 1.)


@dataclass(frozen=True)
class Solution:
    coordinates: tuple[float, ...]
    singularities: tuple[str, ...]


@dataclass(frozen=True)
class IKResult:
    solutions: tuple[Solution, ...]
    reason: str
    # True means a singular continuum was sampled, not exhaustively enumerated.
    sampled_continuum: bool = False


def _equivalents(angle: float, bounds: tuple[float, float]) -> tuple[float, ...]:
    lo, hi = bounds
    return tuple(min(hi, max(lo, angle+k*tau)) for k in range(-2, 3)
                 if lo-ROUNDING <= angle+k*tau <= hi+ROUNDING)


def _wrist(r: tuple, limits: tuple, ref: tuple) -> list[tuple[float, float, float]]:
    # R = Rx(a) Ry(b) Rx(c). The first column isolates a,b.
    sb = hypot(r[1][0], r[2][0])
    if sb > SINGULAR:
        b = atan2(sb, r[0][0])
        a = atan2(r[1][0], -r[2][0])
        c = atan2(r[0][1], r[0][2])
        return [v for angles in ((a, b, c), (a+pi, -b, c+pi))
                for v in product(*(_equivalents(x, lim) for x, lim in zip(angles, limits)))]
    if r[0][0] < 0:
        return []  # q5 = +/- pi is outside the accepted limits.
    # At b=0 only a+c is observable. Project the reference onto each feasible line.
    total = atan2(r[2][1], r[1][1])
    out = []
    for k in range(-2, 3):
        t = total+k*tau
        lo = max(limits[0][0], t-limits[2][1])
        hi = min(limits[0][1], t-limits[2][0])
        if lo <= hi:
            a = min(hi, max(lo, (t+ref[0]-ref[2])/2))
            out.append((a, 0., t-a))
    return out


def inverse(model: Model, target_world: Pose, s: float,
            reference: tuple[float, ...] | None = None) -> IKResult:
    """Solve world nominal TCP at fixed rail s; sort by direct joint travel.

    Singular shoulder families are sampled at reference and cardinal yaw angles;
    absence of a representative is explicitly not proof of infeasibility.
    """
    if not isinstance(target_world, Pose):
        raise ValueError('expected validated world Pose')
    s = real(s)
    ref = model.validate(reference if reference is not None else (s, 0., 0., 0., 0., 0., 0.))
    model.validate((s, 0., 0., 0., 0., 0., 0.))
    limits = tuple(e.limits for e in model.moving[1:])
    study = model.edge('rail_base').origin
    target = study.inverse() @ target_world
    zero = forward(model, (s, 0., 0., 0., 0., 0., 0.))
    shoulder = (study.inverse() @ zero['shoulder_yaw']).p
    l1 = model.edge('forearm').origin.p[0]
    l2 = model.edge('wrist_roll').origin.p[0]
    offset = model.edge('tool_mount').origin.p[0]+model.edge('nominal_tool_tip').origin.p[0]
    x, y, z = sub(sub(target.p, mv(target.r, (offset, 0., 0.))), shoulder)
    rho = hypot(x, y)
    d = (rho*rho+z*z-l1*l1-l2*l2)/(2*l1*l2)
    if not -1-ROUNDING <= d <= 1+ROUNDING:
        return IKResult((), 'OUTSIDE_REACH')
    d = min(1., max(-1., d))
    if abs(d-1.) <= 2e-15:
        d = 1.
    elif abs(d+1.) <= 2e-15:
        d = -1.
    # atan2 form avoids an unnecessary loss near the straight elbow.
    elbow = atan2(sqrt(max(0., (1-d)*(1+d))), d)
    shoulder_singular = rho <= SINGULAR
    if shoulder_singular:
        yaw_radial = [(a, 0.) for a in (ref[1], 0., pi/2, -pi/2, pi)]
    else:
        yaw = atan2(y, x)
        yaw_radial = [(yaw, rho), (yaw+pi, -rho)]
    found = {}
    continuum = shoulder_singular
    for yaw, radial in yaw_radial:
        for q3 in (elbow, -elbow):
            q2 = atan2(z, radial)-atan2(l2*sin(q3), l1+l2*cos(q3))
            for a, b, c in product(_equivalents(yaw, limits[0]),
                                   _equivalents(q2, limits[1]), _equivalents(q3, limits[2])):
                arm = mm(rotation(Z, a), rotation(Y, -b-c))
                wrist = mm(transpose(arm), target.r)
                wrist_singular = hypot(wrist[1][0], wrist[2][0]) <= SINGULAR
                continuum |= wrist_singular and wrist[0][0] > 0
                for w in _wrist(wrist, limits[3:], ref[4:]):
                    q = (s, a, b, c, *w)
                    try:
                        q = model.validate(q)
                    except ValueError:
                        continue
                    actual = forward(model, q)['nominal_tool_tip']
                    if (max(abs(u-v) for u, v in zip(actual.p, target_world.p)) > RESIDUAL
                            or max(abs(u-v) for row, goal in zip(actual.r, target_world.r)
                                   for u, v in zip(row, goal)) > RESIDUAL):
                        continue
                    flags = tuple(name for name, test in (
                        ('shoulder', shoulder_singular), ('elbow', abs(sin(c)) <= SINGULAR),
                        ('wrist', wrist_singular)) if test)
                    found[q] = Solution(q, flags)
    solutions = tuple(sorted(found.values(), key=lambda item: (
        sum((a-b)**2 for a, b in zip(item.coordinates[1:], ref[1:])), item.coordinates)))
    reason = ('SOLVED' if solutions else 'SINGULAR_SEARCH_INCOMPLETE' if shoulder_singular
              else 'NO_LIMIT_VALID_RESIDUAL_SOLUTION')
    return IKResult(solutions, reason, continuum)
