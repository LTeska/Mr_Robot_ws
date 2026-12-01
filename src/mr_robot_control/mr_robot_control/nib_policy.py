"""Consolidated COL-DEC-002/003 review-only predicates, no allowances.

Historical nib_contact diagnostics deliberately remain unchanged. This API
separates source geometry, represented placement, complete path obligations,
and independent original clearance. No synthetic/physical observations are
created. Only exact represented proofs can establish candidate eligibility.
"""
from dataclasses import dataclass
from fractions import Fraction as F
from hashlib import sha256
import json

from .nib_contact import (PAIR, _box, _compression_nondecreasing, _evidence, _inputs,
                          _load, _others, _project, _rows)
from .nib_interval import Interval, project_reference, reference_frames, trig_bounds
from .path_feasibility import ART_MANIFEST_HASH, load_review_stroke
from .tool_geometry import (CLEAR, INTERSECTION, SWEEP_CLEAR, TOOL_HASH,
                            review_tool_configuration, review_tool_segment)
from .transforms import Pose, dot, transpose

STAGING = F(1, 20)
# Strictly bracket pi; Taylor bounds for sine and cosine give a certified
# comparison interval for tan(2 degrees), not an altered angle limit.
_PI_LO = F(314159265358979323846, 10**20)
_PI_HI = F(314159265358979323847, 10**20)
_sine, _cosine = trig_bounds(Interval(_PI_LO/90, _PI_HI/90))
_TAN_LO = _sine.lo/_cosine.hi
_TAN_HI = _sine.hi/_cosine.lo


def _exact(v):
    return tuple(F(x) for x in v)


def _affine(pose, v):
    return tuple(F(x)+dot(_exact(row), _exact(v)) for x, row in zip(pose.p, pose.r))


def _local(pose, point):
    d = tuple(F(x)-F(y) for x, y in zip(point, pose.p))
    return tuple(dot(row, d) for row in _rows(pose))


def _angle(normal, axis):
    inward = -dot(normal, axis)
    transverse = dot(normal, normal)*dot(axis, axis)-inward**2
    if inward <= 0 or transverse > _TAN_HI**2*inward**2:
        return 'OUTSIDE_LIMIT'
    if transverse <= _TAN_LO**2*inward**2:
        return 'WITHIN_LIMIT'
    return 'ANGLE_BOUNDARY_UNRESOLVED'


def _rectangle(uv, wh, *, closed):
    return all(abs(x) <= F(w)/2 if closed else abs(x) < F(w)/2 for x, w in zip(uv, wh))


@dataclass(frozen=True)
class PointGeometry:
    apex_world: tuple
    tcp_world: tuple
    active_apex: tuple
    active_tcp: tuple
    backing_apex: tuple
    backing_tcp: tuple
    nominal_rectangle_m: tuple
    stored_rectangle_m: tuple
    nominal_active_member: bool
    stored_active_member: bool
    exact_boundary_source_correspondence: bool
    active_face_member: bool
    physical_front_interior: bool
    alignment: tuple
    base_rise: F
    base_radial_squared: F
    whole_nib_nonpenetration: bool
    unique_apex_minimum: bool
    exact_front_contact: bool


def _point_geometry(canvas, nominal_wh, backing, half, nib, tcp):
    """Exact represented point/solid proof; synthetic calls are not authority."""
    apex = _affine(nib.pose, (nib.part.x1, 0, 0))
    tcp_world = _exact(tcp.p)
    aa, at = _local(canvas.pose, apex), _local(canvas.pose, tcp_world)
    ba, bt = _local(backing, apex), _local(backing, tcp_world)
    ba = (*ba[:2], ba[2]-F(half[2]))
    bt = (*bt[:2], bt[2]-F(half[2]))
    stored_wh = (F(canvas.width_m), F(canvas.height_m))
    nominal = all(_rectangle(p[:2], nominal_wh, closed=True) for p in (aa, at))
    stored = all(_rectangle(p[:2], stored_wh, closed=True) for p in (aa, at))
    # Exact stored artwork boundaries can be matched to their exact decimal
    # source boundaries by the checked width encoding. No neighbourhood of
    # an edge is accepted by this relation.
    def logical_member(p):
        return all(abs(x) <= w/2 or (abs(x) == sw/2 and F(float(w)) == sw)
                   for x, w, sw in zip(p[:2], nominal_wh, stored_wh))

    boundary = stored and not nominal and all(logical_member(p) for p in (aa, at))
    active_member = stored and (nominal or boundary)
    physical = all(_rectangle(p[:2], tuple(2*F(x) for x in half[:2]), closed=False)
                   for p in (ba, bt))
    axis, by, bz = map(_exact, transpose(nib.pose.r))
    n = _rows(backing)[2]
    rise = (F(nib.part.x0)-F(nib.part.x1))*dot(n, axis)
    radial2 = F(nib.part.radius)**2*(dot(n, by)**2+dot(n, bz)**2)
    g = ba[2]
    unique = rise > 0 and rise**2 > radial2
    nonpenetration = g >= 0 and g+rise >= 0 and (g+rise)**2 >= radial2
    alignment = (_angle(_rows(canvas.pose)[2], axis), _angle(n, axis))
    contact = (active_member and physical and unique and nonpenetration
               and alignment == ('WITHIN_LIMIT',)*2 and apex == tcp_world
               and aa[2] == at[2] == ba[2] == bt[2] == 0)
    return PointGeometry(apex, tcp_world, aa, at, ba, bt, nominal_wh, stored_wh,
                         nominal, stored, boundary, active_member, physical, alignment, rise, radial2,
                         nonpenetration, unique, contact)


@dataclass(frozen=True)
class SourceEvidence:
    # Exact decimal source reference vs the stored binary64 source and
    # subsequently constructed slider. World references use stored attachment.
    attachment: Pose
    canvas: Pose
    backing: Pose
    slider: Pose
    tcp: Pose
    decimal_apex_attachment: F
    stored_apex_attachment: F
    constructed_slider_attachment: F
    decimal_reference_world: tuple
    stored_reference_world: tuple
    constructed_reference_world: tuple
    represented_minus_stored_world: tuple
    tcp_minus_represented_world: tuple
    exact_stored_construction_consistency: bool


def _source(fixtures, name, artifacts, scene, canvas, q):
    raw = (artifacts/'pen-v1.json').read_bytes()
    if sha256(raw).hexdigest() != TOOL_HASH:
        raise ValueError('STALE_REVISION: tool contact source')
    tool = json.loads(raw, parse_float=F)
    edge = scene.mechanical.model.edge('attachment_face')
    if edge.parent != 'tool_mount' or edge.kind != 'fixed' or edge.origin != Pose(tuple(
            float(x) for x in tool['attachment_face_in_mount_m'])):
        raise ValueError('unsupported attachment source binding')
    raw_fixture = (fixtures/name).read_bytes()
    if sha256(raw_fixture).hexdigest() != scene.mechanical.model.description_sha256:
        raise ValueError('STALE_REVISION: canvas source')
    config = json.loads(raw_fixture, parse_float=F)['canvas_configuration']
    wh = (F(config['width_m']), F(config['height_m']))
    backing, nib, tcp = _inputs(scene, q)
    g = _point_geometry(canvas, wh, backing.pose, backing.proxy.dimensions, nib, tcp)
    frames = scene.frames(q)
    attach = frames['attachment_face']
    decimal = F(tool['unloaded_slider_in_attachment_m'][0])+F(tool['nib_apex_in_slider_m'][0])-F(str(q[7]))
    stored = F(scene.unloaded_slider[0])+F(scene.apex_in_slider[0])-F(q[7])
    constructed = F(scene.unloaded_slider[0]-q[7])
    refs = tuple(_affine(attach, (x, 0, 0)) for x in
                 (decimal, stored, constructed+F(scene.apex_in_slider[0])))
    source = SourceEvidence(attach, canvas.pose, backing.pose, nib.pose, tcp, decimal, stored,
                            constructed, *refs,
                            tuple(a-b for a, b in zip(g.apex_world, refs[1])),
                            tuple(a-b for a, b in zip(g.tcp_world, g.apex_world)),
                            refs[1] == refs[2] == g.apex_world == g.tcp_world)
    return g, source


@dataclass(frozen=True)
class Endpoint:
    manifest_sha256: str
    plan_sha256: str
    plan_id: str
    stroke_id: str
    case: str
    endpoint_kind: str
    decimal_uv: tuple
    stored_uv: tuple


def _endpoint(repo, art, canvas, case, stroke_id, phase):
    if phase not in ('approach', 'retract'):
        raise ValueError('endpoint only for transition')
    intent = load_review_stroke(repo, art, canvas, case, stroke_id)
    manifest_bytes = (art/'manifest.json').read_bytes()
    if sha256(manifest_bytes).hexdigest() != ART_MANIFEST_HASH:
        raise ValueError('STALE_REVISION: plan manifest')
    entry = next(x for x in json.loads(manifest_bytes)['cases'] if x['case'] == case)
    raw = (art/entry['plan']['path']).read_bytes()
    if sha256(raw).hexdigest() != entry['plan']['sha256']:
        raise ValueError('STALE_REVISION: plan bytes')
    plan = json.loads(raw, parse_float=F)
    stroke = next(x for x in plan['strokes'] if x['stroke_id'] == stroke_id)
    idx = 0 if phase == 'approach' else -1
    uv = tuple(F(stroke['points'][idx][k]) for k in ('u_m', 'v_m'))
    stored = _exact(intent.points[idx])
    if tuple(float(x) for x in uv) != intent.points[idx]:
        raise ValueError('inconsistent endpoint representation')
    return Endpoint(ART_MANIFEST_HASH, entry['plan']['sha256'], intent.plan_id, stroke_id, case,
                    'first' if idx == 0 else 'last', uv, stored)


def _on_line(g, endpoint):
    # The planned decimal -> stored encoding is independently checked by
    # _endpoint. Actual projections must equal that exact stored coordinate,
    # not an approximate neighbourhood of the planned line.
    return g.active_apex[:2] == g.active_tcp[:2] == endpoint.stored_uv


@dataclass(frozen=True)
class PolicyPoint:
    original: object
    geometry: PointGeometry
    source: SourceEvidence
    phase: str
    event: str | None
    candidate_geometry: str
    review_result: str
    other_rejected_pairs: tuple
    synthetic_observation_eligibility: str = 'NOT_ESTABLISHED_NO_OBSERVATIONS'
    material_deposition_eligibility: str = 'NOT_ESTABLISHED'
    runtime_authorized: bool = False

    @property
    def status(self):
        return self.original.status


def review_contact_policy_configuration(repo, fixtures, name, artifacts, coordinates, *,
                                        phase, event=None):
    if phase not in ('park', 'transit', 'approach', 'contact', 'retract'):
        raise ValueError('unsupported phase')
    if (phase == 'contact' and event not in ('begin', 'sample')) or (phase != 'contact' and event is not None):
        raise ValueError('missing or incompatible modeled contact event')
    scene, canvas = _load(repo, fixtures, name, artifacts)
    q = scene.validate(coordinates)
    original = review_tool_configuration(repo, fixtures, name, artifacts, q, phase=phase)
    g, source = _source(fixtures, name, artifacts, scene, canvas, q)
    other = _others(original, CLEAR)
    candidate = 'UNRESOLVED_OR_INELIGIBLE'
    designated = next(p for p in original.pairs if p.pair == PAIR)
    if (phase == 'contact' and g.exact_front_contact and source.exact_stored_construction_consistency
            and designated.status != INTERSECTION):
        candidate = 'DESIGNATED_APEX_GEOMETRY_ESTABLISHED_REVIEW_ONLY'
    # Even an established candidate never alters the raw pair or aggregate.
    result = 'REJECTED_OTHER_PAIRS' if other else candidate
    if phase != 'contact' and not other:
        result = 'ORDINARY_CLEARANCE_ONLY' if original.status == 'ALL_PROXY_CLEARANCES_ESTABLISHED' else 'UNRESOLVED_OR_INELIGIBLE'
    return PolicyPoint(original, g, source, phase, event, candidate, result, other)


@dataclass(frozen=True)
class ReferenceCell:
    interval: tuple
    active_projection: tuple
    backing_projection: tuple
    active_normal_rate: tuple
    backing_normal_rate: tuple
    active_rectangle_enclosed: bool
    physical_front_interior: bool
    inward_alignment_enclosed: bool
    unique_apex_enclosed: bool
    positive_gap_enclosed: bool
    nonnegative_gap_enclosed: bool
    normal_line_enclosed: bool


def _closed_box(bounds, wh, *, closed=True):
    return all((-F(w)/2 <= lo <= hi <= F(w)/2) if closed else
               (-F(w)/2 < lo <= hi < F(w)/2) for (lo, hi), w in zip(bounds, wh))


def _active_box(bounds, nominal, stored):
    if not _closed_box(bounds, stored):
        return False
    return all(-w/2 <= lo <= hi <= w/2 or
               (lo == hi and abs(lo) == F(sw)/2 and F(float(w)) == F(sw))
               for (lo, hi), w, sw in zip(bounds, nominal, stored))


def _interval_alignment(normal, axis):
    # Exact cross-product enclosure avoids subtractive cancellation in the
    # transverse-norm test. A loose bound can only withhold proof.
    n = tuple(Interval.point(x) for x in normal)
    inward = -sum((a*b for a, b in zip(n, axis)), Interval.point(0))
    nx, ny, nz = n
    ax, ay, az = axis
    transverse = sum((x.square() for x in (ny*az-nz*ay, nz*ax-nx*az, nx*ay-ny*ax)),
                     Interval.point(0))
    return inward.lo > 0 and transverse.hi <= _TAN_LO**2*inward.lo**2


def _reference_projection(frames, canvas, backing, half):
    tcp, _ = frames['actual_tcp']
    ar, br = _rows(canvas.pose), _rows(backing)
    active = tuple(project_reference(row, canvas.pose.p, tcp) for row in ar)
    back = tuple(project_reference(row, backing.p, tcp, -F(half[2]) if i == 2 else F(0))
                 for i, row in enumerate(br))
    return active, back


def _reference_cell(scene, canvas, nominal_wh, backing, half, part, start, end, lo, hi, endpoint):
    frames = reference_frames(scene, start, end, lo, hi)
    active, back = _reference_projection(frames, canvas, backing, half)
    active_bounds = tuple(x.value.bounds for x in active)
    back_bounds = tuple(x.value.bounds for x in back)
    _, matrix = frames['pen_slider']
    axis, by, bz = (tuple(x.value for x in col) for col in zip(*matrix))
    ar, br = _rows(canvas.pose), _rows(backing)
    n = tuple(Interval.point(x) for x in br[2])
    def projection(col):
        return sum((a*b for a, b in zip(n, col)), Interval.point(0))
    rise = Interval.point(F(part.x0)-F(part.x1))*projection(axis)
    radial = Interval.point(F(part.radius)**2)*(projection(by).square()+projection(bz).square())
    unique = rise.lo > 0 and rise.lo**2 > radial.hi
    return ReferenceCell((lo, hi), active_bounds, back_bounds, active[2].rate.bounds,
                         back[2].rate.bounds,
                         _active_box(active_bounds[:2], nominal_wh, (canvas.width_m, canvas.height_m)),
                         _closed_box(back_bounds[:2], tuple(2*F(x) for x in half[:2]), closed=False),
                         _interval_alignment(ar[2], axis) and _interval_alignment(br[2], axis),
                         unique, active_bounds[2][0] > 0 and back_bounds[2][0] > 0,
                         active_bounds[2][0] >= 0 and back_bounds[2][0] >= 0,
                         endpoint is not None and active_bounds[:2] == tuple((u, u) for u in endpoint.stored_uv))


@dataclass(frozen=True)
class ReferencePath:
    # These are exact-real reference enclosures, not certified rounded FK
    # bounds. Individual failed sufficient predicates are NOT collision proof.
    cells: tuple
    start_projection: tuple
    end_projection: tuple
    start_reference_minus_represented: tuple
    end_reference_minus_represented: tuple
    active_region_established: bool
    alignment_established: bool
    unique_apex_established: bool
    whole_nib_nonpenetration_established: bool
    exact_contact_established: bool
    normal_line_established: bool
    direction_established: bool
    open_interval_positive_established: bool
    corridor_height_established: bool
    representation_scope: str = 'EXACT_REAL_STORED_FIXED_TRANSFORM_REFERENCE_ONLY'


def _reference_path(scene, canvas, nominal_wh, backing, half, part, start, end,
                    first, last, phase, endpoint, partitions):
    cells = tuple(_reference_cell(scene, canvas, nominal_wh, backing, half, part, start, end,
                                  F(i, partitions), F(i+1, partitions), endpoint)
                  for i in range(partitions))
    endpoint_projections = []
    residuals = []
    for t, point in ((F(0), first), (F(1), last)):
        f = reference_frames(scene, start, end, t, t)
        active, back = _reference_projection(f, canvas, backing, half)
        endpoint_projections.append(tuple(x.value.bounds for x in (*active, *back)))
        residuals.append(tuple((x.value.lo-y, x.value.hi-y) for x, y in
                               zip(f['actual_tcp'][0], point.geometry.tcp_world)))
    a, b = endpoint_projections
    active_region = all(c.active_rectangle_enclosed and c.physical_front_interior for c in cells)
    alignment = all(c.inward_alignment_enclosed for c in cells)
    unique = all(c.unique_apex_enclosed for c in cells)
    contact = all(c.active_projection[2] == c.backing_projection[2] == (0, 0) for c in cells)
    line = all(c.normal_line_enclosed for c in cells)
    direction = False
    open_positive = False
    if phase == 'approach':
        direction = all(max(c.active_normal_rate[1], c.backing_normal_rate[1]) <= 0 for c in cells)
        open_positive = (direction and b[2] == b[5] == (0, 0) and
                         max(cells[-1].active_normal_rate[1], cells[-1].backing_normal_rate[1]) < 0)
    elif phase == 'retract':
        direction = all(min(c.active_normal_rate[0], c.backing_normal_rate[0]) >= 0 for c in cells)
        open_positive = (direction and a[2] == a[5] == (0, 0) and
                         min(cells[0].active_normal_rate[0], cells[0].backing_normal_rate[0]) > 0)
    # A unique outward apex plus a nonnegative apex gap proves whole-cone
    # nonpenetration. Monotonicity from an exact endpoint can prove the gap
    # even if a dependency-expanded interval alone straddles zero.
    nonpenetration = unique and (open_positive or all(c.nonnegative_gap_enclosed for c in cells))
    height = F(float(STAGING))
    stage_reference = a if phase == 'approach' else b
    height_bounded = (phase in ('approach', 'retract') and
                      (all(0 <= c.active_projection[2][0] <= c.active_projection[2][1] <= height
                           for c in cells) or
                       (open_positive and stage_reference[2] == (height, height))))
    return ReferencePath(cells, a, b, *residuals, active_region, alignment, unique,
                         nonpenetration, contact and active_region and alignment and unique,
                         line, direction, open_positive, height_bounded)


@dataclass(frozen=True)
class RepresentedPath:
    scope: str
    active_apex_bounds: tuple | None
    active_tcp_bounds: tuple | None
    backing_apex_bounds: tuple | None
    backing_tcp_bounds: tuple | None
    active_region_established: bool
    alignment_established: bool
    whole_nib_nonpenetration_established: bool
    exact_contact_established: bool
    normal_line_established: bool
    direction_established: bool
    open_interval_positive_established: bool
    representation_consistency_established: bool


def _represented_path(scene, canvas, first, last, start, end, phase, endpoint):
    a, b = first.geometry, last.geometry
    if start == end:
        active = a.active_face_member and a.physical_front_interior
        alignment = a.alignment == ('WITHIN_LIMIT',)*2
        exact = a.exact_front_contact and first.source.exact_stored_construction_consistency
        # Constant path is represented exactly at every t; it cannot be a
        # complete strictly-positive approach/retraction with a contact endpoint.
        boxes = tuple(tuple((x, x) for x in p) for p in
                      (a.active_apex, a.active_tcp, a.backing_apex, a.backing_tcp))
        return RepresentedPath('EXACT_STATIONARY_REPRESENTED', *boxes, active, alignment,
                               a.whole_nib_nonpenetration, exact,
                               endpoint is not None and _on_line(a, endpoint),
                               phase in ('approach', 'retract'), False,
                               first.source.exact_stored_construction_consistency)
    if start[:7] != end[:7]:
        return RepresentedPath('ARTICULATED_OR_RAIL_REPRESENTATION_UNRESOLVED',
                               None, None, None, None, False, False, False, False,
                               False, False, False, False)
    # Reuse the accepted closed fixed-robot compression enclosure, including
    # intermediate rounded affine-coordinate endpoint overshoot. It proves
    # closed positive gap or nonpenetration, not strict open-interval contact
    # transitions. A rounded path may plateau near the shared zero endpoint.
    rounded_end = start[7]+(end[7]-start[7])
    lo, hi = min(start[7], end[7], rounded_end), max(start[7], end[7], rounded_end)
    if lo < scene.travel[0] or hi > scene.travel[1]:
        return RepresentedPath('ROUNDED_COORDINATE_DOMAIN_UNRESOLVED',
                               None, None, None, None, False, False, False, False,
                               False, False, False, False)
    aa, bb = _inputs(scene, (*start[:7], lo)), _inputs(scene, (*start[:7], hi))
    e = _evidence(canvas, aa, bb)
    # Physical tangential membership is enclosed with exact dual projections.
    backing, nib, tcp = aa
    _, end_nib, end_tcp = bb
    origins, tcps = _box(nib.pose.p, end_nib.pose.p), _box(tcp.p, end_tcp.p)
    offset = tuple(F(nib.part.x1)*F(x) for x in transpose(nib.pose.r)[0])
    apices = tuple((x+v, y+v) for (x, y), v in zip(origins, offset))
    rows = _rows(backing.pose)
    back_a = tuple(_project(row, apices, backing.pose.p, -F(backing.proxy.dimensions[2]) if i == 2 else F(0))
                   for i, row in enumerate(rows))
    back_t = tuple(_project(row, tcps, backing.pose.p, -F(backing.proxy.dimensions[2]) if i == 2 else F(0))
                   for i, row in enumerate(rows))
    active = all(_active_box(p[:2], a.nominal_rectangle_m, a.stored_rectangle_m)
                 for p in (e.active_apex_bounds, e.active_tcp_bounds))
    active = active and all(_closed_box(p[:2], tuple(2*F(x) for x in backing.proxy.dimensions[:2]),
                                        closed=False) for p in (back_a, back_t))
    line = (endpoint is not None and
            e.active_apex_bounds[:2] == e.active_tcp_bounds[:2] == tuple((u, u) for u in endpoint.stored_uv))
    axis = _exact(transpose(nib.pose.r)[0])
    increasing = (_compression_nondecreasing(rows[2], axis) and
                  _compression_nondecreasing(_rows(canvas.pose)[2], axis))
    direction = increasing and ((phase == 'approach' and end[7] < start[7]) or
                                (phase == 'retract' and end[7] > start[7]))
    return RepresentedPath('FIXED_ROBOT_CLOSED_COMPRESSION_ENCLOSURE',
                           e.active_apex_bounds, e.active_tcp_bounds, back_a, back_t, active,
                           a.alignment == b.alignment == ('WITHIN_LIMIT',)*2,
                           e.whole_nib_nonpenetration, False, line, direction,
                           False, False)


@dataclass(frozen=True)
class PolicySegment:
    original: object
    first: PolicyPoint
    last: PolicyPoint
    phase: str
    endpoint: Endpoint | None
    reference: ReferencePath
    represented: RepresentedPath
    affine_coordinate_bounds: tuple
    rounded_affine_coordinate_bounds: tuple
    rounded_coordinate_limits_established: bool
    staging_height_nominal: F
    staging_height_stored: F
    staging_on_normal_line: bool
    staging_ordinary_clearance: bool
    designated_contact_endpoint_established: bool
    continuous_candidate_geometry: bool
    review_result: str
    other_rejected_pairs: tuple
    synthetic_observation_eligibility: str = 'NOT_ESTABLISHED_NO_OBSERVATIONS'
    material_deposition_eligibility: str = 'NOT_ESTABLISHED'
    runtime_authorized: bool = False

    @property
    def status(self):
        return self.original.status


def review_contact_policy_segment(repo, fixtures, name, artifacts, start, end, *, phase,
                                  art=None, case=None, stroke_id=None, max_depth=6, partitions=8):
    """Review one complete contact path or staging/contact transition.

    The actual path is the original eight-coordinate affine interpolation;
    reference interval jets prove conservative real-arithmetic properties.
    Missing rounded articulated representation consistency stays unresolved.
    No subdivision count or sample agreement promotes eligibility.
    """
    if phase not in ('contact', 'approach', 'retract'):
        raise ValueError('unsupported contact-policy segment phase')
    if type(partitions) is not int or not 1 <= partitions <= 32:
        raise ValueError('invalid reference interval budget')
    scene, canvas = _load(repo, fixtures, name, artifacts)
    start, end = scene.validate(start), scene.validate(end)
    endpoint = None
    if phase != 'contact':
        if art is None or not isinstance(case, str) or not isinstance(stroke_id, str):
            raise ValueError('missing exact planned transition endpoint')
        endpoint = _endpoint(repo, art, canvas, case, stroke_id, phase)
    elif any(x is not None for x in (art, case, stroke_id)):
        raise ValueError('transition endpoint supplied to contact segment')
    original = review_tool_segment(repo, fixtures, name, artifacts, start, end, max_depth=max_depth)
    first_phase, last_phase = (('approach', 'contact') if phase == 'approach' else
                               ('contact', 'retract') if phase == 'retract' else ('contact', 'contact'))
    first = review_contact_policy_configuration(repo, fixtures, name, artifacts, start,
                                               phase=first_phase, event='sample' if first_phase == 'contact' else None)
    last = review_contact_policy_configuration(repo, fixtures, name, artifacts, end,
                                              phase=last_phase, event='begin' if phase == 'approach' else
                                              'sample' if last_phase == 'contact' else None)
    backing, nib, _ = _inputs(scene, start)
    reference = _reference_path(scene, canvas, first.geometry.nominal_rectangle_m,
                                backing.pose, backing.proxy.dimensions, nib.part,
                                start, end, first, last, phase, endpoint, partitions)
    represented = _represented_path(scene, canvas, first, last, start, end, phase, endpoint)
    staging_line = staging_clear = contact_endpoint = False
    if phase != 'contact':
        staging, contact = (first, last) if phase == 'approach' else (last, first)
        # 50 mm is the nominal target. Compare to its exact stored encoding;
        # keep decimal and binary64 identities separate, never a radius.
        staging_line = (_on_line(staging.geometry, endpoint) and
                        staging.geometry.active_apex[2] == staging.geometry.active_tcp[2] == F(float(STAGING)))
        staging_clear = staging.original.status == 'ALL_PROXY_CLEARANCES_ESTABLISHED'
        contact_endpoint = (_on_line(contact.geometry, endpoint) and
                            contact.candidate_geometry == 'DESIGNATED_APEX_GEOMETRY_ESTABLISHED_REVIEW_ONLY')
    exact_bounds = tuple(Interval.hull(a, b).bounds for a, b in zip(start, end))
    rounded_bounds = tuple((min(F(a), F(b), F(a+(b-a))), max(F(a), F(b), F(a+(b-a))))
                           for a, b in zip(start, end))
    limits = (*tuple(e.limits for e in scene.mechanical.model.moving), scene.travel)
    coordinate_domain = all(F(a) <= lo <= hi <= F(b) for (a, b), (lo, hi) in zip(limits, rounded_bounds))
    if phase == 'contact':
        continuous = (represented.exact_contact_established and represented.active_region_established
                      and represented.alignment_established and represented.whole_nib_nonpenetration_established
                      and represented.representation_consistency_established)
    else:
        continuous = (staging_line and staging_clear and contact_endpoint and
                      represented.active_region_established and represented.alignment_established and
                      represented.whole_nib_nonpenetration_established and represented.normal_line_established and
                      represented.direction_established and represented.open_interval_positive_established and
                      represented.representation_consistency_established)
    # Any inconsistent original strict witness in the designated pair also
    # withholds candidate applicability. No raw rejection is ever removed.
    pair = next(p for p in original.pairs if p.pair == PAIR)
    continuous = (continuous and coordinate_domain and
                  (pair.sample is None or pair.sample.status != INTERSECTION))
    other = _others(original, SWEEP_CLEAR)
    result = ('REJECTED_OTHER_PAIRS' if other else 'CONTINUOUS_CANDIDATE_GEOMETRY_REVIEW_ONLY'
              if continuous else 'CONTINUOUS_POLICY_UNRESOLVED_OR_INELIGIBLE')
    return PolicySegment(original, first, last, phase, endpoint, reference, represented,
                         exact_bounds, rounded_bounds, coordinate_domain,
                         STAGING, F(float(STAGING)), staging_line, staging_clear, contact_endpoint,
                         continuous, result, other)
