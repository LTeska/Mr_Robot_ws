"""COL-DEC-005/006 review diagnostics; never an executable allowance.

Independent face recipes transcribed from bound MR-01 mechanical source and
Role 02's permitted interface definitions. Reconstruct stored parameters before
examining the intersection. Exact rational arithmetic; no tolerance or snapping.
"""
from dataclasses import dataclass, replace
from fractions import Fraction as F
from math import cos, sin

from .mechanical_interfaces import PAIR_IDS, PAIRS, _bound, _clip, _nominal_containment
from .mechanical_interfaces import review_mechanical_configuration, review_mechanical_segment


def _recipe(cfg, height, number):
    """Independent primitive recipe, either binary64 construction or ideal decimal.

    Height is the accepted fixed canvas origin, not a new transcendental model.
    Return (frame, shape, center, dimensions), including all candidate proxies.
    """
    def n(x):
        return number(str(x))
    zero = n(0)
    w, h = n(cfg['width_m']), n(cfg['height_m'])
    out = {}

    def box(name, frame, center, size):
        out[name] = (frame, 'box', tuple(center), tuple(size))

    def bounds(name, frame, lo, hi):
        box(name, frame, ((a+b)/2 for a, b in zip(lo, hi)), (b-a for a, b in zip(lo, hi)))

    def cylinder(name, frame, length, radius):
        out[name] = (frame, 'cylinder_x', (length/2, zero, zero), (length, radius))

    def sphere(name, frame, center, radius):
        out[name] = (frame, 'sphere', center, (radius,))

    box('rail_bed', 'rail_base', (zero, zero, n(.15)/2), (n(.48), n(3.4), n(.15)))
    box('carriage', 'rail_carriage', (zero, zero, n(.25)/2), (n(.65), n(.65), n(.25)))
    for name, lo, hi in (('pedestal', .4, 1.), ('pedestal_transition', 1., 1.15)):
        bounds(name, 'base_link', (n(-.2), n(-.2), n(lo)-n(.4)),
               (n(.2), n(.2), n(hi)-n(.4)))
    sphere('shoulder_housing', 'shoulder_yaw', (zero,)*3, n(.14))
    cylinder('upper_arm', 'upper_arm', n(1.35), n(.1))
    sphere('elbow_housing', 'upper_arm', (n(1.35), zero, zero), n(.13))
    cylinder('forearm', 'forearm', n(1.6), n(.09))
    sphere('wrist_housing', 'wrist_center', (zero,)*3, n(.11))
    cylinder('coupling', 'tool_mount', n(.035), n(.11)/2)
    box('panel_backing', 'canvas', (zero, zero, -n(.08)/2),
        (w+2*n(.05), h+2*n(.05), n(.08)))
    for side, sign in (('left', -1), ('right', 1)):
        x, y = n(1.7), sign*n(1.2)
        box('post_'+side, 'rail_base', (x, y, (height+n(.12))/2),
            (n(.2), n(.14), height-n(.12)))
        box('foot_'+side, 'rail_base', (x, y, n(.12)/2), (n(.5), n(.26), n(.12)))
        lo, hi = sorted((y, sign*(w/2+n(.05))))
        bounds('trunnion_'+side, 'rail_base', (x-n(.06), lo, height-n(.06)),
               (x+n(.06), hi, height+n(.06)))
        u = sign*(w/2+n(.025))
        iv = sorted((v-n(.04), v+n(.04)) for v in (h/2-n(.08), -(h/2-n(.08))))
        groups = ((0, 1),) if iv[1][0] <= iv[0][1] else ((0,), (1,))
        for group in groups:
            suffix = 'union' if len(group) == 2 else str(group[0])
            bounds('clip_'+side+'_'+suffix, 'canvas', (u-n(.02), iv[group[0]][0], -n(.08)),
                   (u+n(.02), iv[group[-1]][1], n(.015)))
    return out


def _record(p):
    dims = {'box': lambda: tuple(p['size_m']), 'sphere': lambda: (p['radius_m'],),
            'cylinder_x': lambda: (p['length_m'], p['radius_m'])}
    return p['frame'], p['shape'], tuple(p['center_m']), dims[p['shape']]()


def _rational(p):
    return p[0], p[1], tuple(map(F, p[2])), tuple(map(F, p[3]))


def _parameters(f):
    cfg = f['configuration']
    edges = {e['child']: e for e in f['frame_edges']}
    canvas = edges['canvas']['origin']
    height = canvas['translation_m'][2]
    t = cfg['tilt_rad']
    # Source frame chain and exact axes are already hash-bound by _bound.
    # Independently check the local offsets and fixed canvas coefficients used
    # in the analytical proof, including the zero joint-center translations.
    expected = {'rail_carriage': (0., 0., .15), 'base_link': (0., 0., .4-.15),
                'shoulder_yaw': (0., 0., 1.15-.4), 'upper_arm': (0.,)*3,
                'forearm': (1.35, 0., 0.), 'wrist_roll': (1.6, 0., 0.),
                'wrist_pitch': (0.,)*3, 'wrist_center': (0.,)*3,
                'tool_mount': (.1, 0., 0.), 'canvas': (1.7, 0., 1.+.45*sin(t))}
    if any(tuple(edges[k]['origin']['translation_m']) != v for k, v in expected.items()):
        raise ValueError('source parameter mismatch: frame origin')
    chain = (
        ('rail_carriage', 'rail_base', 'prismatic', (0, 1, 0)),
        ('base_link', 'rail_carriage', 'fixed', None),
        ('shoulder_yaw', 'base_link', 'revolute', (0, 0, 1)),
        ('upper_arm', 'shoulder_yaw', 'revolute', (0, -1, 0)),
        ('forearm', 'upper_arm', 'revolute', (0, -1, 0)),
        ('wrist_roll', 'forearm', 'revolute', (1, 0, 0)),
        ('wrist_pitch', 'wrist_roll', 'revolute', (0, 1, 0)),
        ('wrist_center', 'wrist_pitch', 'revolute', (1, 0, 0)),
        ('tool_mount', 'wrist_center', 'fixed', None),
    )
    identity = ((1, 0, 0), (0, 1, 0), (0, 0, 1))
    for child, parent, kind, axis in chain:
        e = edges[child]
        if (e['parent'] != parent or e['kind'] != kind or
                tuple(map(tuple, e['origin']['rotation_row_major'])) != identity or
                (axis is not None and tuple(e['axis_child_zero']) != axis)):
            raise ValueError('source parameter mismatch: frame relationship')
    if edges['canvas']['parent'] != 'rail_base' or edges['canvas']['kind'] != 'fixed':
        raise ValueError('source parameter mismatch: fixed canvas')
    matrix = ((0., -cos(t), -sin(t)), (1., 0., 0.), (0., -sin(t), cos(t)))
    if tuple(map(tuple, canvas['rotation_row_major'])) != matrix:
        raise ValueError('source parameter mismatch: canvas rotation')
    raw = _recipe(cfg, height, float)
    actual = f['proxy_definitions']
    if set(raw) != set(actual) or any(raw[k] != _record(actual[k]) for k in raw):
        raise ValueError('source parameter mismatch: primitive recipe')
    return {k: _rational(v) for k, v in raw.items()}, _recipe(cfg, F(height), F), tuple(tuple(map(F, r)) for r in matrix), F(height)


def _faces(p, shift=(0, 0, 0)):
    return tuple((c+d-w/2, c+d+w/2) for c, w, d in zip(p[2], p[3], shift))


def _meet(a, b):
    return tuple((max(x, u), min(y, v)) for (x, y), (u, v) in zip(a, b))


def _region(p, matrix, height, idx, s, ideal):
    """Permitted source region from the independent mechanical recipe.

    Returns exact axis bounds, optional ball/radial constraints, optional
    fixed cross-section polygon and the two designated normal face locations.
    These are derived BEFORE reading any observed intersection result.
    """
    a, b = (p[k] for k in PAIR_IDS[idx])
    normal = ()
    ball = radial = None
    poly = ()
    if idx == 0:
        center = (F(0), F(0), F('.75') if ideal else F(1.15-.4))
        r = b[3][0]
        ball = (*center, r)
        bounds = _meet(_faces(a), tuple((x-r, x+r) for x in center))
    elif idx <= 5:
        sphere, cylinder = (a, b) if a[1] == 'sphere' else (b, a)
        center = sphere[2][0] if idx == 2 else F('1.6') if ideal and idx == 4 else F(1.6) if idx == 4 else F(0)
        offset = (F('.1') if ideal else F(.1)) if idx == 5 else F(0)
        r = sphere[3][0]
        radial = cylinder[3][1]
        ball = (center, F(0), F(0), r)
        lo = cylinder[2][0]+offset-cylinder[3][0]/2
        hi = cylinder[2][0]+offset+cylinder[3][0]/2
        bounds = ((max(lo, center-r), min(hi, center+r)),)
    elif idx >= 19:
        u, v, n = _faces(a)
        x, y, z = _faces(b)
        # The signed rail-Y axis is canvas U, so the normal face pair is exact.
        normal = (y[1], u[0]) if idx == 19 else (u[1], y[0])
        bounds = _meet((u,), (y,))
        poly = [(v[0], n[0]), (v[1], n[0]), (v[1], n[1]), (v[0], n[1])]
        origin_x = F('1.7') if ideal else F(1.7)
        for (aa, bb), (lo, hi), o in ((matrix[0][1:], x, origin_x), (matrix[2][1:], z, height)):
            poly = _clip(poly, aa, bb, hi-o)
            poly = _clip(poly, -aa, -bb, o-lo)
        poly = tuple(poly)
    else:
        shift = (0, 0, 0)
        if idx == 14:
            shift = (0, F(s), F('.15') if ideal else F(.15))
        elif idx == 15:
            shift = (0, 0, F('.25') if ideal else F(.4-.15))
        aa, bb = _faces(a), _faces(b, shift)
        bounds = _meet(aa, bb)
        if idx >= 14:
            normal = (bb[2][1], aa[2][0]) if idx in (17, 18) else (aa[2][1], bb[2][0])
    return bounds, ball, radial, poly, normal


@dataclass(frozen=True)
class RepresentationCandidate:
    pair: tuple[str, str]
    original_topology: str
    nominal_topology: str
    source_region: tuple
    nominal_region: tuple
    signed_gap_m: str | None
    face_residuals_m: tuple[str, ...]
    gap_residual_bound_m: str | None
    disposition: str


def _serialize(region):
    bounds, ball, radial, poly, normal = region
    return (tuple(tuple(map(str, x)) for x in bounds), None if ball is None else tuple(map(str, ball)),
            None if radial is None else str(radial), tuple(tuple(map(str, x)) for x in poly), tuple(map(str, normal)))


def _refine(f, candidate, s, parameters):
    idx = PAIRS.index(candidate.pair)
    source, ideal, matrix, height = parameters
    # Independently derived permitted regions, never enlarged using observation.
    predicted = _region(source, matrix, height, idx, s, False)
    nominal = _region(ideal, matrix, height, idx, s, True)
    axes, ball, radial, poly, _ = _serialize(predicted)
    nominal_axes, nominal_ball, nominal_radial, nominal_poly, _ = _serialize(nominal)
    # Independent nominal recipe must also satisfy Role 02's literal
    # mechanical permitted-set definition, not merely agree with the source
    # solver. No stored value is used to enlarge the ideal decimal bounds.
    nominal_candidate = replace(
        candidate, axis_bounds=nominal_axes,
        sphere_center=() if nominal_ball is None else nominal_ball[:3],
        sphere_radius=None if nominal_ball is None else nominal_ball[3],
        cylinder_radius=nominal_radial, patch_vn=nominal_poly,
        topology='BOUNDARY_CONTACT' if idx >= 14 else 'VOLUMETRIC_OVERLAP',
    )
    if not _nominal_containment(f, nominal_candidate, s):
        raise ValueError('independent recipe violates nominal permitted set')
    actual_ball = (*candidate.sphere_center, candidate.sphere_radius) if candidate.sphere_radius else None
    match = (axes == candidate.axis_bounds and ball == actual_ball and radial == candidate.cylinder_radius
             and poly == candidate.patch_vn)
    gap = None
    residuals = ()
    bound = None
    if idx >= 14:
        if nominal[4][0] != nominal[4][1]:
            raise ValueError('invalid nominal boundary relationship')
        a, b = predicted[4]
        gap = b-a
        errors = tuple(x-y for x, y in zip(predicted[4], nominal[4]))
        residuals = tuple(map(str, errors))
        bound = sum(map(abs, errors))
        # Both independent face residuals bound the complete normal slab;
        # tangential confinement is the exact source face intersection or
        # clipped polygon, checked above, not a tolerance around a witness.
        plane = nominal[4][0]
        slab = (plane+min(errors), plane+max(errors))
        observed_normal = tuple(map(F, candidate.axis_bounds[0 if idx >= 19 else 2]))
        # Even disjoint intervals retain the two facing endpoints. They are
        # never turned into a fictitious occupied slab or a contact surface.
        match = (match and gap == F(candidate.boundary_gap_m) and abs(gap) <= bound
                 and all(slab[0] <= x <= slab[1] for x in observed_normal))
        topology = 'DISJOINT' if gap > 0 else 'VOLUMETRIC_OVERLAP' if gap < 0 else 'BOUNDARY_CONTACT'
        match = match and topology == candidate.topology
        if idx >= 19:
            match = match and len(predicted[3]) >= 3
    else:
        match = match and candidate.topology == 'VOLUMETRIC_OVERLAP'
    if not match:
        disposition = 'REPRESENTATION_UNRESOLVED'
    elif gap:
        disposition = 'SIGNED_RESIDUAL_CONFINED_REVIEW_ONLY'
    else:
        disposition = 'SOURCE_REGION_ESTABLISHED_REVIEW_ONLY'
    return RepresentationCandidate(candidate.pair, candidate.topology,
                                   'BOUNDARY_CONTACT' if idx >= 14 else 'VOLUMETRIC_OVERLAP',
                                   _serialize(predicted), _serialize(nominal), None if gap is None else str(gap),
                                   residuals, None if bound is None else str(bound), disposition)


@dataclass(frozen=True)
class RepresentationReview:
    original_review: object
    start: tuple[RepresentationCandidate, ...]
    end: tuple[RepresentationCandidate, ...] = ()

    @property
    def status(self):
        return self.original_review.status

    @property
    def swept_representation(self):
        if not self.end:
            return ()
        # Existing B3.2M validates full affine rail limits and fixed fixture;
        # only rail tangential bounds vary affinely. Normal residuals constant.
        if len(self.start) != len(self.end) or self.original_review.interpolation != 'FIXED_FIXTURE_AFFINE_COORDINATES':
            raise ValueError('unproved representation interval')
        return tuple((a.pair, a.disposition if a.pair == b.pair and a.disposition == b.disposition and
                      a.signed_gap_m == b.signed_gap_m and a.face_residuals_m == b.face_residuals_m and
                      (a.pair == ('carriage', 'rail_bed') or
                       (a.source_region == b.source_region and a.nominal_region == b.nominal_region))
                      else 'REPRESENTATION_UNRESOLVED') for a, b in zip(self.start, self.end))


def _result(repo, fixtures, name, inputs, original):
    _, f, _, _ = _bound(repo, fixtures, name, inputs)
    params = _parameters(f)
    start = original.original.coordinates if not original.candidates_end else original.original.start
    c0 = tuple(_refine(f, c, start[0], params) for c in original.candidates_start)
    c1 = tuple(_refine(f, c, original.original.end[0], params) for c in original.candidates_end)
    return RepresentationReview(original, c0, c1)


def review_representation_configuration(repo, fixtures, name, inputs, coordinates, *, phase, tool_artifacts=None):
    original = review_mechanical_configuration(repo, fixtures, name, inputs, coordinates,
                                               phase=phase, tool_artifacts=tool_artifacts)
    return _result(repo, fixtures, name, inputs, original)


def review_representation_segment(repo, fixtures, name, inputs, start, end, *, max_depth=6, tool_artifacts=None):
    original = review_mechanical_segment(repo, fixtures, name, inputs, start, end,
                                        max_depth=max_depth, tool_artifacts=tool_artifacts)
    return _result(repo, fixtures, name, inputs, original)
