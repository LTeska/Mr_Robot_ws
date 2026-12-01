"""COL-DEC-002/003 conservative offline geometric diagnostics, never permission.

Exact rational operations on stored affine placements, not ideal rigid transforms.
No observed contact, deposition, or full phase/corridor authorization is inferred.
"""
from dataclasses import dataclass
from fractions import Fraction as F
from hashlib import sha256
import json

from .path_feasibility import load_canvas
from .tool_geometry import (CLEAR, SWEEP_CLEAR, TOOL_HASH, load_tool_scene,
                            review_tool_configuration, review_tool_segment)
from .transforms import cross, dot, scale, transpose

PAIR = ('panel_backing', 'pen_nib')
# tan(2 degrees) > 2*pi/180 > 349/10000. Conservative sufficient test,
# not an amended policy angle or a numerical tolerance.
SLOPE = F(349, 10000)
CORRIDOR = F(1, 100)


def _v(v):
    return tuple(F(x) for x in v)


def _rows(pose):
    """Exact dual basis of represented columns (not rounded transpose)."""
    a, b, c = map(_v, transpose(pose.r))
    d = dot(a, cross(b, c))
    if d <= 0:
        raise ValueError('invalid represented frame')
    return tuple(scale(r, 1/d) for r in (cross(b, c), cross(c, a), cross(a, b)))


def _box(a, b):
    return tuple((min(x, y), max(x, y)) for x, y in zip(_v(a), _v(b)))


def _project(row, bounds, origin, offset=F(0)):
    lo = hi = offset-dot(row, _v(origin))
    for k, (a, b) in zip(row, bounds):
        lo += min(k*a, k*b)
        hi += max(k*a, k*b)
    return lo, hi


def _front(row, axis):
    # Axis points toward the face; compare physical angle using the exact
    # outward normal covector of the represented affine face.
    d = -dot(row, axis)
    nn = dot(row, row)*dot(axis, axis)
    return d > 0 and nn-d*d <= SLOPE**2*d*d


@dataclass(frozen=True)
class FrontEvidence:
    active_apex_bounds: tuple
    active_tcp_bounds: tuple
    backing_apex_gap: tuple
    backing_tcp_gap: tuple
    base_rise: F
    base_radial_support_squared: F
    backing_normal_squared: F
    alignment_established: bool
    active_interior_established: bool
    whole_nib_nonpenetration: bool
    apex_is_unique_minimum: bool
    contact_geometry: bool
    positive_subthreshold_geometry: bool
    compression_gap_nondecreasing: bool


def _compression_nondecreasing(normal, axis):
    # Each stored translation component is monotone in compression with
    # direction -axis[i]. All nonnegative projected contributions suffice
    # even when individual rounded translation components plateau.
    terms = tuple(-a*b for a, b in zip(normal, axis))
    return all(x >= 0 for x in terms) and any(x > 0 for x in terms)


def _front_evidence(canvas, width, height, backing, half, nib, p, tcp):
    """Bound all affine cone points over an enclosing slider-origin box.

    The base disk and apex are the extreme sets of a solid cone. Squared
    support comparison avoids approximate square roots. p and tcp enclose
    represented slider origins and separately rounded actual TCP positions.
    """
    rows = _rows(backing)
    canvas_rows = _rows(canvas)
    axis, by, bz = map(_v, transpose(nib.pose.r))
    offsets = tuple(F(nib.part.x1)*x for x in axis)
    apex = tuple((lo+x, hi+x) for (lo, hi), x in zip(p, offsets))
    active = tuple(_project(row, apex, canvas.p) for row in canvas_rows)
    active_tcp = tuple(_project(row, tcp, canvas.p) for row in canvas_rows)
    gap = _project(rows[2], apex, backing.p, -F(half[2]))
    tcp_gap = _project(rows[2], tcp, backing.p, -F(half[2]))
    tangential = tuple(_project(row, apex, backing.p) for row in rows[:2])
    tcp_tangent = tuple(_project(row, tcp, backing.p) for row in rows[:2])

    def inside(bounds, limits):
        return all(-F(limit) < lo <= hi < F(limit) for (lo, hi), limit in zip(bounds, limits))

    interior = (inside(active[:2], (F(width)/2, F(height)/2))
                and inside(active_tcp[:2], (F(width)/2, F(height)/2))
                and inside(tangential, half[:2]) and inside(tcp_tangent, half[:2]))
    rise = (F(nib.part.x0)-F(nib.part.x1))*dot(rows[2], axis)
    radial2 = F(nib.part.radius)**2*(dot(rows[2], by)**2+dot(rows[2], bz)**2)
    unique = rise > 0 and rise**2 > radial2
    nonpenetration = gap[0] >= 0 and gap[0]+rise >= 0 and (gap[0]+rise)**2 >= radial2
    aligned = _front(rows[2], axis) and _front(canvas_rows[2], axis)
    normal2 = dot(rows[2], rows[2])
    # Require both designated plane and actually represented backing face.
    # A signed residual is not snapped to zero; no contact comparison tolerance.
    contact = (interior and aligned and unique and nonpenetration
               and gap == tcp_gap == active[2] == active_tcp[2] == (0, 0)
               and apex == tcp and all(lo == hi for lo, hi in apex))
    corridor = (interior and aligned and unique and nonpenetration and gap[0] > 0
                and tcp_gap[0] > 0 and active[2][0] > 0 and active_tcp[2][0] > 0
                and max(gap[1], tcp_gap[1])**2 < CORRIDOR**2*normal2
                and max(active[2][1], active_tcp[2][1])**2
                < CORRIDOR**2*dot(canvas_rows[2], canvas_rows[2]))
    return FrontEvidence(active, active_tcp, gap, tcp_gap, rise, radial2, normal2,
                         aligned, interior, nonpenetration, unique, contact, corridor,
                         _compression_nondecreasing(rows[2], axis)
                         and _compression_nondecreasing(canvas_rows[2], axis))


def _load(repo, fixtures, name, artifacts):
    scene = load_tool_scene(repo, fixtures, name, artifacts)
    canvas = load_canvas(repo, fixtures, name)
    raw = (artifacts/'pen-v1.json').read_bytes()
    if sha256(raw).hexdigest() != TOOL_HASH:
        raise ValueError('STALE_REVISION: contact metadata')
    policy = json.loads(raw)['contact_policy']
    if (policy['nib_id'], policy['surface_collision_id'], policy['active_plane_z_m'],
            policy['max_alignment_deg'], policy['proposed_noncontact_clearance_m'],
            policy['permitted_phases']) != ('pen_nib', 'panel_backing', 0., 2., .01,
                                          ['begin', 'sample']):
        raise ValueError('unsupported contact source metadata')
    nib = next(p for p in scene.components if p.id == 'pen_nib')
    backing = next(p for p in scene.mechanical.proxies if p.id == 'panel_backing')
    if (canvas.model != scene.mechanical.model or nib.frame != 'pen_slider'
            or nib.shape != 'cone_x' or scene.apex_in_slider != (nib.x1, 0., 0.)
            or scene.slider_axis != (-1., 0., 0.) or backing.frame != 'canvas'
            or backing.shape != 'box' or backing.center != (0., 0., -.04)
            or backing.dimensions != ((canvas.width_m+.1)/2, (canvas.height_m+.1)/2, .04)):
        raise ValueError('unsupported designated nib/backing binding')
    return scene, canvas


def _inputs(scene, q):
    placed = scene.placed(q)
    return placed['panel_backing'], placed['pen_nib'], scene.frames(q)['actual_tcp']


def _evidence(canvas, a, b):
    backing, nib, tcp = a
    other_backing, other_nib, other_tcp = b
    if (backing != other_backing or nib.part != other_nib.part
            or nib.pose.r != other_nib.pose.r or tcp.r != other_tcp.r):
        raise ValueError('unsupported fixed-robot representation')
    return _front_evidence(canvas.pose, canvas.width_m, canvas.height_m,
                           backing.pose, backing.proxy.dimensions, nib,
                           _box(nib.pose.p, other_nib.pose.p), _box(tcp.p, other_tcp.p))


@dataclass(frozen=True)
class NibReview:
    original: object
    evidence: FrontEvidence | None
    geometric_result: str
    other_rejected_pairs: tuple
    phase: str
    contact_event: str | None
    sweep_scope: str
    # Complete phase-chain authority and material/runtime observations are absent.
    policy_status: str = 'PHASE_POLICY_UNRESOLVED_REVIEW_ONLY'
    deposition_status: str = 'NOT_ESTABLISHED'
    runtime_authorized: bool = False

    @property
    def status(self):
        return self.original.status


def _phase(phase, event):
    if phase not in ('park', 'transit', 'approach', 'contact', 'retract'):
        raise ValueError('unsupported phase')
    if (phase == 'contact' and event not in ('begin', 'sample')) or (
            phase != 'contact' and event is not None):
        raise ValueError('missing or incompatible modeled contact event')


def _others(original, clear):
    if sum(p.pair == PAIR for p in original.pairs) != 1:
        raise ValueError('missing designated pair evidence')
    return tuple(p.pair for p in original.pairs if p.pair != PAIR and p.status != clear)


def review_nib_configuration(repo, fixtures, name, artifacts, coordinates, *, phase, contact_event=None):
    _phase(phase, contact_event)
    scene, canvas = _load(repo, fixtures, name, artifacts)
    q = scene.validate(coordinates)
    original = review_tool_configuration(repo, fixtures, name, artifacts, q, phase=phase)
    a = _inputs(scene, q)
    evidence = _evidence(canvas, a, a)
    result = 'GEOMETRY_UNRESOLVED_OR_REJECTED'
    if phase == 'contact' and evidence.contact_geometry:
        result = 'EXACT_FRONT_CONTACT_GEOMETRY_REVIEW_ONLY'
    elif phase in ('approach', 'retract') and evidence.positive_subthreshold_geometry:
        result = 'POSITIVE_FRONT_GAP_POINT_REVIEW_ONLY'
    return NibReview(original, evidence, result, _others(original, CLEAR), phase,
                     contact_event, 'POINT_ONLY')


def review_nib_segment(repo, fixtures, name, artifacts, start, end, *, phase,
                       contact_event=None, max_depth=6):
    _phase(phase, contact_event)
    scene, canvas = _load(repo, fixtures, name, artifacts)
    start, end = scene.validate(start), scene.validate(end)
    original = review_tool_segment(repo, fixtures, name, artifacts, start, end, max_depth=max_depth)
    others = _others(original, SWEEP_CLEAR)
    if start[:7] != end[:7]:
        return NibReview(original, None, 'ARTICULATED_SWEEP_UNRESOLVED', others, phase,
                         contact_event, 'UNSUPPORTED_ARTICULATED_PROOF')
    # For fixed robot coordinates, each slider origin component is a monotone
    # rounded affine function of compression (one varying term). The actual
    # TCP adds a fixed rounded offset componentwise. Thus endpoint boxes
    # enclose every represented placement in the closed compression interval.
    # Enclose intermediate rounded affine evaluations as well as endpoints.
    rounded_end = start[7]+(end[7]-start[7])
    lo, hi = min(start[7], end[7], rounded_end), max(start[7], end[7], rounded_end)
    if lo < scene.travel[0] or hi > scene.travel[1]:
        return NibReview(original, None, 'COMPRESSION_INTERVAL_UNRESOLVED', others,
                         phase, contact_event, 'UNSUPPORTED_ROUNDED_INTERVAL')
    # No complete approach/retract chain is proved.
    evidence = _evidence(canvas, _inputs(scene, (*start[:7], lo)),
                         _inputs(scene, (*start[:7], hi)))
    result = 'GEOMETRY_UNRESOLVED_OR_REJECTED'
    if phase == 'contact' and evidence.contact_geometry:
        result = 'EXACT_FRONT_CONTACT_GEOMETRY_REVIEW_ONLY'
    elif (evidence.positive_subthreshold_geometry and evidence.compression_gap_nondecreasing
          and ((phase == 'approach' and end[7] < start[7]) or
               (phase == 'retract' and end[7] > start[7]))):
        result = 'POSITIVE_FRONT_GAP_SUBSEGMENT_REVIEW_ONLY'
    return NibReview(original, evidence, result, others, phase, contact_event,
                     'FIXED_ROBOT_COMPRESSION_INTERVAL_ONLY')
