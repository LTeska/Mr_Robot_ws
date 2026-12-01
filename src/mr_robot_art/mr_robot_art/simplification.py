"""ART-02C: conservative simplification of trusted raster planner contours."""
from dataclasses import dataclass
from fractions import Fraction
import math

from mr_robot_interfaces import ContractError

from .contours import RasterContours, UVPoint

SIMPLIFICATION_VERSION = "represented-swept-triangle-0.1.0"
MAX_APPROX_EDGES = 2048
MAX_EDGE_CHECKS = 250_000
Point = tuple[int, int]


@dataclass(frozen=True)
class Simplification:
    """Opt-in policy; tolerance is metres in represented canvas coordinates."""

    mode: str = "exact"
    tolerance_m: float = 0.0

    def __post_init__(self) -> None:
        if self.mode not in ("exact", "bounded") or type(self.mode) is not str:
            raise ContractError("INVALID_INPUT", "invalid simplification mode")
        value = self.tolerance_m
        if (type(value) not in (int, float) or not 0 <= value <= 2
                or (self.mode == "exact" and value != 0)):
            raise ContractError("INVALID_INPUT", "invalid simplification tolerance (0..2 m)")
        object.__setattr__(self, "tolerance_m", float(value) or 0.0)


def _cross(a: Point, b: Point, c: Point) -> int:
    return (b[0]-a[0])*(c[1]-a[1]) - (b[1]-a[1])*(c[0]-a[0])


def _between(a: Point, b: Point, c: Point) -> bool:
    return (min(a[0], c[0]) <= b[0] <= max(a[0], c[0])
            and min(a[1], c[1]) <= b[1] <= max(a[1], c[1]))


def _distance2(a: Point, b: Point, c: Point) -> Fraction:
    """Squared distance from b to closed segment a-c, in integer units."""
    dx, dy = c[0]-a[0], c[1]-a[1]
    bx, by = b[0]-a[0], b[1]-a[1]
    length2 = dx*dx + dy*dy
    dot = bx*dx + by*dy
    if dot <= 0:
        return Fraction(bx*bx + by*by)
    if dot >= length2:
        return Fraction((b[0]-c[0])**2 + (b[1]-c[1])**2)
    return Fraction(_cross(a, c, b)**2, length2)


def _intersects(a: Point, b: Point, c: Point, d: Point) -> bool:
    p, q = _cross(a, b, c), _cross(a, b, d)
    r, s = _cross(c, d, a), _cross(c, d, b)
    return ((p*q < 0 and r*s < 0)
            or (p == 0 and _between(a, c, b))
            or (q == 0 and _between(a, d, b))
            or (r == 0 and _between(c, a, d))
            or (s == 0 and _between(c, b, d)))


def _blocks(a: Point, b: Point, c: Point, p: Point, q: Point) -> bool:
    """Does a retained edge meet the swept closed triangle except at a/c?"""
    sides = ((a, b), (b, c), (c, a))
    sign = 1 if _cross(a, b, c) > 0 else -1
    if p in (a, c) or q in (a, c):
        shared, other = (p, q) if p in (a, c) else (q, p)
        # A ray strictly outside an incident half-plane meets the triangle
        # only at its shared endpoint. Tangencies are conservatively rejected.
        return not any(shared in (x, y) and sign*_cross(x, y, other) < 0
                       for x, y in sides)
    if any(max(p[k], q[k]) < min(a[k], b[k], c[k])
           or min(p[k], q[k]) > max(a[k], b[k], c[k]) for k in (0, 1)):
        return False
    return (any(all(sign*_cross(x, y, z) >= 0 for x, y in sides) for z in (p, q))
            or any(_intersects(x, y, p, q) for x, y in sides))


def _exact(loop: list[Point]) -> list[Point]:
    # Pin the accepted first point, including the closing copy. Removing a
    # strictly intermediate collinear vertex preserves the represented path.
    stack: list[Point] = []
    for p in (*loop, loop[0]):
        while (len(stack) >= 2 and _cross(stack[-2], stack[-1], p) == 0
               and _between(stack[-2], stack[-1], p)):
            stack.pop()
        stack.append(p)
    if len(stack) < 4:
        raise ContractError("INTERNAL", "degenerate simplified contour")
    return stack[:-1]


def _simplify(result: RasterContours, policy: Simplification) -> tuple[
    tuple[tuple[UVPoint, ...], ...], dict
]:
    """Only for the accepted contour planner output, not arbitrary polygons.

    Integer predicates are exact for the *represented* binary64 coordinates.
    Approximate edits use disjoint original edge pairs, with a swept triangle
    disjoint from all other current edges (except permitted shared endpoints).
    """
    # Float coordinates are dyadic. Common power-of-two denominator gives
    # exact integer predicates and exact squared-distance comparisons.
    ratios = {}
    for loop in result.strokes:
        for p in loop:
            for x in p:
                if not math.isfinite(x):
                    raise ContractError("INTERNAL", "nonfinite contour coordinate")
                if x not in ratios:
                    ratios[x] = x.as_integer_ratio()
    unit = max(d for _, d in ratios.values())
    ints = {x: n*(unit//d) for x, (n, d) in ratios.items()}
    floats = {i: x for x, i in ints.items()}
    loops = [_exact([(ints[x], ints[y]) for x, y in loop[:-1]])
             for loop in result.strokes]
    original_count = sum(len(loop) for loop in result.strokes)
    exact_count = sum(len(loop)+1 for loop in loops)
    checks = removed = 0
    peak = Fraction(0)
    stop = "not_requested"
    rejected_distance = rejected_topology = 0
    if policy.mode == "bounded":
        stop = "complete"
        limit2 = (Fraction(policy.tolerance_m)*unit)**2
        if sum(map(len, loops)) > MAX_APPROX_EDGES:
            stop = "edge_limit"
        else:
            for loop in loops:
                protected = {loop[0]}
                i = 1
                while i < len(loop) and len(loop) > 3:
                    a, b, c = loop[i-1], loop[i], loop[(i+1)%len(loop)]
                    if b in protected or _cross(a, b, c) == 0:
                        i += 1
                        continue
                    distance = _distance2(a, b, c)
                    if distance > limit2:
                        rejected_distance += 1
                        i += 1
                        continue
                    blocked = False
                    for other in loops:
                        for j, p in enumerate(other):
                            q = other[(j+1)%len(other)]
                            if other is loop and j in (i-1, i):
                                continue
                            if checks >= MAX_EDGE_CHECKS:
                                stop = "check_limit"
                                break
                            checks += 1
                            if _blocks(a, b, c, p, q):
                                blocked = True
                                break
                        if blocked or stop == "check_limit":
                            break
                    if stop == "check_limit":
                        break
                    if blocked:
                        rejected_topology += 1
                        i += 1
                        continue
                    protected.update((a, c))
                    del loop[i]
                    removed += 1
                    peak = max(peak, distance)
                if stop == "check_limit":
                    break
    strokes = tuple(tuple((floats[x], floats[y]) for x, y in (*loop, loop[0]))
                    for loop in loops)
    peak_m2 = peak / unit**2
    evidence = {
        "policy": SIMPLIFICATION_VERSION, "mode": policy.mode,
        "tolerance_m": policy.tolerance_m, "max_approx_edges": MAX_APPROX_EDGES,
        "max_edge_checks": MAX_EDGE_CHECKS, "edge_checks": checks,
        "approximation_status": stop, "original_point_count": original_count,
        "exact_point_count": exact_count, "output_point_count": exact_count-removed,
        "approximate_vertices_removed": removed,
        "distance_rejections": rejected_distance, "topology_rejections": rejected_topology,
        "max_deviation_squared_m2": {"numerator": str(peak_m2.numerator),
                                    "denominator": str(peak_m2.denominator)},
        "max_deviation_upper_bound_m": policy.tolerance_m if peak else 0.0,
    }
    return strokes, evidence
