"""COL-DEC-007: local analytical internal mating review, never allowances.

The proof is for the accepted local primitives and relative frame construction,
not exact world-frame orthogonality or directed-rounded world FK. Original
screening results remain authoritative, including at the geometric travel limit.
"""
from dataclasses import dataclass
from fractions import Fraction as F
from itertools import combinations
from math import ulp

from .collision import Proxy
from .geometry import Edge
from .tool_geometry import (Component, DEFINITION_HASH, TOOL_HASH, ToolPlaced,
                            load_tool_scene, review_tool_configuration, review_tool_segment)
from .transforms import Pose

PAIRS = tuple(tuple(sorted(p)) for p in (
    ('coupling', 'holder_core'), ('holder_core', 'holder_guide'),
    ('pen_body', 'pen_nib'), ('holder_guide', 'pen_body'), ('holder_core', 'pen_body')))
IDS = ('coupling', 'holder_core', 'holder_guide', 'pen_body', 'pen_nib')
BOUNDARY = 'BOUNDARY_CONTACT'
SEPARATED = 'POSITIVE_SEPARATION'
REVIEW = 'LOCAL_RELATION_ESTABLISHED_REVIEW_ONLY'


def _bind(scene):
    """Independent approved recipe; no observed pair result defines a region."""
    expected = (Component('holder_core', 'attachment_face', 'cylinder_x', 0., .12, .035),
                Component('holder_guide', 'attachment_face', 'annulus_x', .12, .13, .035, .0095),
                Component('pen_body', 'pen_slider', 'cylinder_x', -.003, .04, .009),
                Component('pen_nib', 'pen_slider', 'cone_x', .04, .055, .003))
    coupling = Proxy('coupling', 'tool_mount', (.0175, 0., 0.), 'cylinder_x', (.035/2, .055))
    model = scene.mechanical.model
    if (scene.components != expected or scene.tool_sha256 != TOOL_HASH or
            scene.definition_sha256 != DEFINITION_HASH or scene.unloaded_slider != (.13, 0., 0.) or
            scene.slider_axis != (-1., 0., 0.) or scene.apex_in_slider != (.055, 0., 0.) or
            scene.travel != (0., .006) or
            tuple(p for p in scene.mechanical.proxies if p.id == 'coupling') != (coupling,) or
            model.edge('attachment_face') != Edge('tool_mount', 'attachment_face', Pose((.035, 0., 0.)), 'fixed') or
            model.edge('tool_mount') != Edge('wrist_center', 'tool_mount', Pose((.1, 0., 0.)), 'fixed')):
        raise ValueError('internal tool source representation mismatch')
    return coupling


@dataclass(frozen=True)
class MatingCandidate:
    pair: tuple[str, str]
    nominal_topology: str
    local_represented_topology: str
    reference_frame: str
    # Exact rational strings; signed gap is positive for separation. For radial
    # sliding fit the gap is radial, not an axial signed-gap classification.
    gap_axis: str
    nominal_gap_range_m: tuple[str, str]
    source_gap_range_m: tuple[str, str]
    constructed_local_gap_range_m: tuple[str, str]
    construction_error_bound_m: str
    nominal_face_residuals_m: tuple[str, ...]
    nominal_gap_residual_bound_m: str | None
    nominal_region: tuple[str, ...]
    source_region: tuple[str, ...]
    constructed_region: tuple[str, ...]
    source_engagement_range_m: tuple[str, str] | None
    constructed_engagement_range_m: tuple[str, str] | None
    disposition: str


def _strings(*values):
    return tuple(map(str, values))


def _derive(scene, start, end):
    """Full fixed-fixture affine interval, including singleton configurations.

    Source model uses exact rational arithmetic on stored values. The actual
    local slider construction rounds .13-delta once; monotonic correctly rounded
    subtraction bounds the whole interval by its rounded extrema. The separate
    ulp bound describes this operation, not an allowed geometric tolerance.
    """
    coupling = _bind(scene)
    start, end = scene.validate(start), scene.validate(end)
    lo, hi = sorted((F(start[7]), F(end[7])))
    core, guide, body, nib = scene.components
    offset = F(scene.mechanical.model.edge('attachment_face').origin.p[0])
    # Actual B2 coupling is centre/half-length, not source endpoint proxy.
    center, half, radius = F(coupling.center[0]), *map(F, coupling.dimensions)
    local_center = F((Pose((-float(offset), 0., 0.)) @ Pose(coupling.center)).p[0])
    cmin, cmax = center-half-offset, center+half-offset
    lcmin, lcmax = local_center-half, local_center+half
    slider = F(scene.unloaded_slider[0])
    smin, smax = slider-hi, slider-lo
    rmin, rmax = F(float(slider)-float(hi)), F(float(slider)-float(lo))
    error = F(ulp(float(slider)))/2
    if not (abs(rmin-smin) <= error and abs(rmax-smax) <= error):
        raise ValueError('slider construction rounding bound not established')
    # Independent nominal definitions use decimal constants, never observed intersections.
    n = F
    nominal = ((n('0'), n('0'), n('.035')), (n('.12'), n('.0095'), n('.035')),
               (n('.04'), n('0'), n('.003')))
    source = ((F(core.x0), cmax, F(core.radius), F(0), radius),
              (F(guide.x0), F(core.x1), F(guide.radius), F(guide.bore), F(core.radius)),
              (F(nib.x0), F(body.x1), F(nib.radius), F(0), F(body.radius)))
    rows = []
    for i, (a, b, outer, inner, other_radius) in enumerate(source):
        # Proof of complete 3D intersection: shared axis, nonzero common radial
        # set and opposite axial half-spaces. A negative gap is not tangency.
        local_b = lcmax if i == 0 else b
        nominal_plane, nominal_inner, nominal_outer = nominal[i]
        if (not 0 <= inner < outer <= other_radius or
                not (cmin < cmax and lcmin < lcmax) or a != b or a != local_b):
            raise ValueError('boundary occupied-set proof not established')
        gap = a-b
        residual = abs(a-nominal_plane)+abs(b-nominal_plane)
        rows.append(MatingCandidate(
            PAIRS[i], BOUNDARY, BOUNDARY, 'pen_slider' if i == 2 else 'attachment_face',
            'axial', ('0', '0'), _strings(gap, gap), _strings(a-local_b, a-local_b),
            '0', _strings(b-nominal_plane, a-nominal_plane), str(residual),
            _strings(nominal_plane, nominal_inner, nominal_outer), _strings(a, inner, outer),
            _strings(a, inner, outer), None, None, REVIEW))
    # Entire guide/body engagement lies in guide extent and body continues past
    # guide. The rounded construction is separately bounded across all delta.
    g0, g1, bore = F(guide.x0), F(guide.x1), F(guide.bore)
    b0, b1, br = F(body.x0), F(body.x1), F(body.radius)
    radial = bore-br
    if not (radial > 0 and g0 < min(smin, rmin)+b0 <= max(smax, rmax)+b0 < g1
            and min(smin, rmin)+b1 > g1):
        raise ValueError('positive radial separation or engagement not established')
    # Nominal delta uses the same exact coordinate range; geometry endpoint is
    # stored .006, not an operational deposition authorization.
    rows.append(MatingCandidate(
        PAIRS[3], SEPARATED, SEPARATED, 'attachment_face', 'radial',
        _strings(n('.0005'), n('.0005')), _strings(radial, radial), _strings(radial, radial), str(error), (), None,
        _strings(n('.127')-hi, n('.127')-lo, n('.130'), n('.009'), n('.0095')),
        _strings(smin+b0, smax+b0, g1, br, bore), _strings(rmin+b0, rmax+b0, g1, br, bore),
        _strings(g1-smax-b0, g1-smin-b0), _strings(g1-rmax-b0, g1-rmin-b0), REVIEW))
    source_gap = (smin+b0-F(core.x1), smax+b0-F(core.x1))
    constructed_gap = (rmin+b0-F(core.x1), rmax+b0-F(core.x1))
    if min(*source_gap, *constructed_gap) <= 0:
        raise ValueError('positive axial separation not established')
    rows.append(MatingCandidate(
        PAIRS[4], SEPARATED, SEPARATED, 'attachment_face', 'axial',
        _strings(n('.007')-hi, n('.007')-lo), _strings(*source_gap), _strings(*constructed_gap), str(error), (), None,
        _strings(n('.120'), n('.127')-hi, n('.127')-lo),
        _strings(F(core.x1), smin+b0, smax+b0), _strings(F(core.x1), rmin+b0, rmax+b0), None, None, REVIEW))
    # The other five internal pairs have positive axial lower bounds over the
    # whole interval. Report only; do not override ordinary raw screening.
    ordinary = ((('coupling', 'holder_guide'), g0-max(cmax, lcmax)),
                (('coupling', 'pen_body'), min(smin, rmin)+b0-max(cmax, lcmax)),
                (('coupling', 'pen_nib'), min(smin, rmin)+F(nib.x0)-max(cmax, lcmax)),
                (('holder_core', 'pen_nib'), min(smin, rmin)+F(nib.x0)-F(core.x1)),
                (('holder_guide', 'pen_nib'), min(smin, rmin)+F(nib.x0)-g1))
    if any(gap < F('.01') for _, gap in ordinary):
        raise ValueError('ordinary local internal separation not established')
    return tuple(rows), tuple((pair, str(gap)) for pair, gap in ordinary)


def _embedding(scene, q):
    """Audit actual B3.2T world placement construction at an endpoint.

    Record exact rational translation residuals against the common attachment
    frame. These are diagnostics, not a world-frame topology proof. No tiny
    residual is snapped or used as a tolerance for policy acceptance.
    """
    coupling = _bind(scene)
    f, placed = scene.frames(q), scene.placed(q)
    attachment = f['attachment_face']
    slider_x = scene.unloaded_slider[0]-q[7]
    offsets = {'coupling': F(coupling.center[0])-F(.035), 'holder_core': F(0),
               'holder_guide': F(0), 'pen_body': F(slider_x), 'pen_nib': F(slider_x)}
    expected = {'coupling': f['tool_mount'] @ Pose(coupling.center),
                'holder_core': attachment, 'holder_guide': attachment,
                'pen_body': attachment @ Pose((slider_x, 0., 0.)),
                'pen_nib': attachment @ Pose((slider_x, 0., 0.))}
    rows = []
    for name in IDS:
        actual = placed[name]
        if actual.pose != expected[name] or actual.pose.r != attachment.r:
            raise ValueError('unexpected actual proxy embedding')
        if name != 'coupling' and (not isinstance(actual, ToolPlaced) or
                                   actual.part != next(p for p in scene.components if p.id == name)):
            raise ValueError('unexpected actual component representation')
        residual = tuple(F(actual.pose.p[i])-F(attachment.p[i])-F(attachment.r[i][0])*offsets[name]
                         for i in range(3))
        rows.append((name, _strings(*residual)))
    return tuple(rows)


@dataclass(frozen=True)
class ToolMatingReview:
    original: object
    candidates: tuple[MatingCandidate, ...]
    ordinary_local_lower_bounds_m: tuple
    start_embedding_residuals_m: tuple
    end_embedding_residuals_m: tuple = ()
    applicability: str = 'FIXED_FIXTURE_LOCAL_ANALYTICAL_ONLY'

    @property
    def status(self):
        return self.original.status

    def candidate(self, pair):
        key = tuple(sorted(pair))
        return next((row for row in self.candidates if row.pair == key), None)


def _review(scene, original, start, end, swept):
    rows, ordinary = _derive(scene, start, end)
    expected = {tuple(sorted(p)) for p in combinations(scene.placed(start), 2)}
    actual = {p.pair for p in original.pairs}
    if actual != expected or len(actual) != len(original.pairs):
        raise ValueError('incomplete original pair inventory')
    if set(PAIRS) | {p for p, _ in ordinary} != {tuple(sorted(p)) for p in combinations(IDS, 2)}:
        raise ValueError('incomplete internal pair inventory')
    return ToolMatingReview(original, rows, ordinary, _embedding(scene, start),
                            _embedding(scene, end) if swept else (),
                            'FIXED_FIXTURE_AFFINE_LOCAL_ANALYTICAL_ONLY' if swept else
                            'FIXED_FIXTURE_LOCAL_ANALYTICAL_ONLY')


def review_tool_mating_configuration(repo, fixtures, name, artifacts, coordinates, *, phase):
    scene = load_tool_scene(repo, fixtures, name, artifacts)
    original = review_tool_configuration(repo, fixtures, name, artifacts, coordinates, phase=phase)
    return _review(scene, original, original.coordinates, original.coordinates, False)


def review_tool_mating_segment(repo, fixtures, name, artifacts, start, end, *, max_depth=6):
    scene = load_tool_scene(repo, fixtures, name, artifacts)
    original = review_tool_segment(repo, fixtures, name, artifacts, start, end, max_depth=max_depth)
    return _review(scene, original, original.start, original.end, True)
