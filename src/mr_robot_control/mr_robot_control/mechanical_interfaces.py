"""COL-DEC-004 candidate review only; original clearance never overridden.

Derive complete intersection sets in invariant local frames from exact bound
binary64 source values (Fraction), not from world-frame sample witnesses.
Nominal decimal descriptions remain review metadata. No residual is an
allowed penetration, and no candidate result grants an executable allowance.
"""
from dataclasses import dataclass, replace
from fractions import Fraction
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path

from .collision import load_scene
from .collision_policy import review_configuration, review_segment
from .tool_geometry import review_tool_configuration, review_tool_segment

BINDINGS_HASH = '27017e173ff77d1941a225fc0a14784b23b7941c1a4c4f619c949324010b7ca3'
RECOMMENDATION_HASH = '68b1817a2f565f1e929763d10c5dde64be3dc884bcfcdf94aeded856e4c210c1'
PAIR_IDS = (
    ('pedestal_transition', 'shoulder_housing'), ('shoulder_housing', 'upper_arm'),
    ('upper_arm', 'elbow_housing'), ('elbow_housing', 'forearm'),
    ('forearm', 'wrist_housing'), ('wrist_housing', 'coupling'),
    ('post_left', 'trunnion_left'), ('post_right', 'trunnion_right'),
    ('panel_backing', 'clip_left_0'), ('panel_backing', 'clip_left_1'),
    ('panel_backing', 'clip_left_union'), ('panel_backing', 'clip_right_0'),
    ('panel_backing', 'clip_right_1'), ('panel_backing', 'clip_right_union'),
    ('rail_bed', 'carriage'), ('carriage', 'pedestal'),
    ('pedestal', 'pedestal_transition'), ('post_left', 'foot_left'),
    ('post_right', 'foot_right'), ('panel_backing', 'trunnion_left'),
    ('panel_backing', 'trunnion_right'),
)
PAIRS = tuple(tuple(sorted(p)) for p in PAIR_IDS)


def _read(path, digest):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise ValueError('STALE_REVISION: mechanical predicate input')
    return raw


def _pair(pair):
    if (not isinstance(pair, (tuple, list)) or len(pair) != 2 or
            any(not isinstance(p, str) or not p for p in pair) or pair[0] == pair[1]):
        raise ValueError('invalid exact pair')
    return tuple(sorted(pair))


def _bound(repo, fixtures, name, inputs):
    """No caller-supplied model, transforms, policy rules or result inventory."""
    _read(inputs/'COL-DEC-004-mechanical-recommendation.md', RECOMMENDATION_HASH)
    data = json.loads(_read(inputs/'COL-DEC-004-mechanical-bindings.json', BINDINGS_HASH))
    if tuple(_pair(c['pair']) for c in data['candidates']) != PAIRS:
        raise ValueError('unexpected candidate identities')
    matches = [f for f in data['fixtures'] if f['kinematics_file'] == name]
    if len(data['fixtures']) != 50 or len(matches) != 1:
        raise ValueError('unsupported fixture binding')
    f = matches[0]
    scene = load_scene(repo, fixtures, name)
    kin = json.loads(_read(fixtures/name, f['kinematics_sha256']))
    props = json.loads(_read(fixtures/f['properties_file'], f['properties_sha256']))
    definitions = {p['id']: p for p in props['collision_proxies']}
    present = {p.id for p in scene.proxies}
    expected = tuple(p for p in PAIRS if set(p) <= present)
    if (kin['joints'] != f['frame_edges'] or kin['canvas_configuration'] != f['configuration']
            or props['canvas_configuration'] != f['configuration']
            or len(definitions) != len(scene.proxies)
            or len(scene.proxies) != f['proxy_count']
            or len(present)*(len(present)-1)//2 != f['pair_count']
            or tuple(_pair(p) for p in f['applicable_candidate_pairs']) != expected
            or set(f['proxy_definitions']) != {i for p in expected for i in p}
            or any(definitions.get(k) != v for k, v in f['proxy_definitions'].items())):
        raise ValueError('mechanical representation binding mismatch')
    return scene, f, data['candidates'], expected


def _f(x):
    # Exact rational value of the number consumed by the existing float loader.
    return Fraction(float(x))


def _box(p, shift=(0, 0, 0)):
    return tuple((_f(c)+d-_f(w)/2, _f(c)+d+_f(w)/2)
                 for c, w, d in zip(p['center_m'], p['size_m'], shift))


def _intersection(a, b):
    return tuple((max(x, u), min(y, v)) for (x, y), (u, v) in zip(a, b))


def _strings(bounds):
    return tuple((str(a), str(b)) for a, b in bounds)


def _edge(f, child):
    return next(e for e in f['frame_edges'] if e['child'] == child)


def _origin(f, child):
    return tuple(_f(x) for x in _edge(f, child)['origin']['translation_m'])


def _clip(poly, a, b, c):
    """Exact rational clipping of a convex polygon by a*v+b*n <= c."""
    out = []
    for p, q in zip(poly, poly[1:]+poly[:1]):
        dp, dq = a*p[0]+b*p[1]-c, a*q[0]+b*q[1]-c
        if dp <= 0:
            out.append(p)
        if (dp < 0 < dq) or (dq < 0 < dp):
            t = dp/(dp-dq)
            out.append(tuple(x+t*(y-x) for x, y in zip(p, q)))
    return out


def _patch(f, backing, trunnion, side):
    # canvas X is exactly signed rail Y; the other two axes lie in rail X/Z.
    # Use the stored affine coefficients for the exact local patch derivation;
    # this is not a claim of directed-rounded world FK or runtime realization.
    u, v, n = _box(backing)
    x, y, z = _box(trunnion)
    edge = _edge(f, 'canvas')['origin']
    matrix = tuple(tuple(_f(x) for x in row) for row in edge['rotation_row_major'])
    tx, ty, tz = map(_f, edge['translation_m'])
    if matrix[1] != (1, 0, 0) or matrix[0][0] or matrix[2][0] or ty:
        raise ValueError('unproved canvas interface relation')
    if not matrix[0][1]*matrix[2][2]-matrix[0][2]*matrix[2][1]:
        raise ValueError('degenerate canvas interface relation')
    lateral = _intersection((u,), (y,))[0]
    gap = y[0]-u[1] if side == 1 else u[0]-y[1]
    poly = [(v[0], n[0]), (v[1], n[0]), (v[1], n[1]), (v[0], n[1])]
    for (a, b), (lo, hi), origin in ((matrix[0][1:], x, tx), (matrix[2][1:], z, tz)):
        poly = _clip(poly, a, b, hi-origin)
        poly = _clip(poly, -a, -b, origin-lo)
    twice_area = abs(sum(p[0]*q[1]-p[1]*q[0] for p, q in zip(poly, poly[1:]+poly[:1])))
    return gap, lateral, tuple(tuple(str(x) for x in p) for p in poly), twice_area > 0


@dataclass(frozen=True)
class InterfaceCandidate:
    pair: tuple[str, str]
    kind: str
    reference_frame: str
    nominal_set: str
    relationship: str
    proof_method: str
    topology: str
    # Exact rational endpoints; for sphere/cylinder also retain sphere/radial
    # inequalities. These are source-derived, not rounded nominal dimensions.
    axis_bounds: tuple[tuple[str, str], ...]
    sphere_center: tuple[str, ...] = ()
    sphere_radius: str | None = None
    cylinder_radius: str | None = None
    boundary_gap_m: str | None = None
    patch_vn: tuple[tuple[str, ...], ...] = ()
    nominal_contained: bool = False

    @property
    def candidate_disposition(self):
        if self.status != 'CANDIDATE_UNRESOLVED' and self.nominal_contained:
            return 'CANDIDATE_CONDITIONS_ESTABLISHED_REVIEW_ONLY'
        return 'CANDIDATE_UNRESOLVED'

    @property
    def status(self):
        if self.topology == 'VOLUMETRIC_OVERLAP' and self.kind == 'assembly_overlap_candidate':
            return 'SOURCE_OVERLAP_SET_DERIVED_REVIEW_ONLY'
        if self.topology == 'BOUNDARY_CONTACT' and self.kind == 'bounded_interface_contact_candidate':
            return 'SOURCE_BOUNDARY_SET_DERIVED_REVIEW_ONLY'
        return 'CANDIDATE_UNRESOLVED'


def _topology(bounds):
    widths = tuple(b-a for a, b in bounds)
    if any(w < 0 for w in widths):
        return 'DISJOINT'
    if all(w > 0 for w in widths):
        return 'VOLUMETRIC_OVERLAP'
    return 'BOUNDARY_CONTACT' if widths.count(0) == 1 else 'DEGENERATE_CONTACT'


def _source_set(f, c, s):
    """The exact bound primitives and frame edges are prerequisites, not an
    exemption. Each case derives the entire intersection in a common frame.
    Ancestor motion cancels; the listed sphere symmetries remove the specified
    joint rotations. Fixed cradle and affine rail motion are required.
    """
    pair = _pair(c['pair'])
    idx = PAIRS.index(pair)
    p = f['proxy_definitions']
    a, b = (p[k] for k in PAIR_IDS[idx])
    base = (pair, c['classification'], c['reference_frame'], c['permitted_set'],
            c['relative_relationship'])
    if idx == 0:
        box = _box(a)
        center = _origin(f, 'shoulder_yaw')
        r = _f(b['radius_m'])
        bounds = _intersection(box, tuple((x-r, x+r) for x in center))
        # Sphere projection contained in box in X/Y; entire set is box ∩ ball.
        if not all(lo <= x-r < x+r <= hi for (lo, hi), x in zip(box[:2], center[:2])):
            raise ValueError('unproved shoulder cap')
        topology = ('VOLUMETRIC_OVERLAP' if bounds[2][0] < bounds[2][1]
                    else 'CANDIDATE_UNRESOLVED')
        return InterfaceCandidate(*base, 'BOX_SPHERE_CAP_INVARIANT', topology,
                                  _strings(bounds), tuple(map(str, center)), str(r))
    if 1 <= idx <= 5:
        sphere, cylinder = (a, b) if a['shape'] == 'sphere' else (b, a)
        # In the reference frame, the cylinder axis and sphere center are
        # coincident. J2/J3 rotate about the sphere center; J4-6 do likewise.
        if idx in (1, 3):
            center, offset = Fraction(0), Fraction(0)
        elif idx == 2:
            center, offset = _f(sphere['center_m'][0]), Fraction(0)
        elif idx == 4:
            center, offset = _origin(f, 'wrist_roll')[0], Fraction(0)
        else:
            center, offset = Fraction(0), _origin(f, 'tool_mount')[0]
        r, cr = _f(sphere['radius_m']), _f(cylinder['radius_m'])
        cx = _f(cylinder['center_m'][0])+offset
        half = _f(cylinder['length_m'])/2
        bounds = ((max(cx-half, center-r), min(cx+half, center+r)),)
        topology = 'VOLUMETRIC_OVERLAP' if bounds[0][0] < bounds[0][1] else 'CANDIDATE_UNRESOLVED'
        return InterfaceCandidate(*base, 'COAXIAL_CYLINDER_SPHERE_INVARIANT', topology,
                                  _strings(bounds), (str(center), '0', '0'), str(r), str(cr))
    if idx in (19, 20):
        gap, lateral, poly, area = _patch(f, a, b, -1 if idx == 19 else 1)
        topology = ('DISJOINT' if gap > 0 else 'DEGENERATE_CONTACT' if not area else
                    'VOLUMETRIC_OVERLAP' if gap < 0 else 'BOUNDARY_CONTACT')
        return InterfaceCandidate(*base, 'FIXED_CANVAS_EDGE_PATCH', topology,
                                  _strings((lateral,)), boundary_gap_m=str(gap), patch_vn=poly)
    shift_a = shift_b = (0, 0, 0)
    if idx == 14:
        shift_b = (0, _f(s), _origin(f, 'rail_carriage')[2])
    elif idx == 15:
        shift_b = _origin(f, 'base_link')
    aa, bb = _box(a, shift_a), _box(b, shift_b)
    bounds = _intersection(aa, bb)
    gap = None
    if idx >= 14:
        gap = max(aa[2][0], bb[2][0])-min(aa[2][1], bb[2][1])
    return InterfaceCandidate(*base, 'AFFINE_RAIL_PATCH' if idx == 14 else 'FIXED_BOX_INTERSECTION',
                              _topology(bounds), _strings(bounds),
                              boundary_gap_m=None if gap is None else str(gap))


def _inside(bounds, permitted):
    return len(bounds) == len(permitted) and all(
        lo <= a <= b <= hi for (a, b), (lo, hi) in zip(bounds, permitted))


def _ball_inside(center, radius, nominal_center, nominal_radius):
    # Sufficient inclusion of the entire source ball, not only a sample point.
    margin = nominal_radius-radius
    return margin >= 0 and sum((a-b)**2 for a, b in zip(center, nominal_center)) <= margin**2


def _nominal_containment(f, result, s):
    """Conservative literal-decimal nominal set containment check.

    Configuration variables H and canvas coefficients refer to the exact
    bound sidecar, not a newly evaluated transcendental expression. A source
    set can be analytically derived yet fail this stricter comparison. This
    uncertainty is NOT an allowed residual or a change to ordinary clearance.
    """
    idx = PAIRS.index(result.pair)
    bounds = tuple(tuple(map(Fraction, pair)) for pair in result.axis_bounds)
    dec = Fraction
    if idx <= 5:
        centers = (('0', '0', '.75'), ('0', '0', '0'), ('1.35', '0', '0'),
                   ('0', '0', '0'), ('1.60', '0', '0'), ('0', '0', '0'))
        radii = ('.14', '.14', '.13', '.13', '.11', '.11')
        axial = (('.61', '.75'), ('0', '.14'), ('1.22', '1.35'),
                 ('0', '.13'), ('1.49', '1.60'), ('.10', '.11'))
        cylinder = (None, '.10', '.10', '.09', '.09', '.055')
        if not _ball_inside(tuple(map(dec, result.sphere_center)), dec(result.sphere_radius),
                            tuple(map(dec, centers[idx])), dec(radii[idx])):
            return False
        interval = bounds[2:] if idx == 0 else bounds
        return _inside(interval, (tuple(map(dec, axial[idx])),)) and (
            idx == 0 or dec(result.cylinder_radius) <= dec(cylinder[idx]))
    cfg = f['configuration']
    width, height = dec(str(cfg['width_m'])), dec(str(cfg['height_m']))
    half_w, half_h = width/2, height/2
    big_b, big_d = half_w+dec('.05'), half_h+dec('.05')
    h = _origin(f, 'canvas')[2]
    if idx in (6, 7):
        side = -1 if idx == 6 else 1
        lateral = tuple(sorted((side*dec('1.13'), side*dec('1.20'))))
        return _inside(bounds, ((dec('1.64'), dec('1.76')), lateral, (h-dec('.06'), h)))
    if 8 <= idx <= 13:
        clip = PAIR_IDS[idx][1]
        side = -1 if 'left' in clip else 1
        lateral = tuple(sorted((side*(half_w+dec('.005')), side*(half_w+dec('.045')))))
        centers = sorted((half_h-dec('.08'), -(half_h-dec('.08'))))
        intervals = tuple((x-dec('.04'), x+dec('.04')) for x in centers)
        if clip.endswith('union'):
            if intervals[0][1] < intervals[1][0]:
                return False
            lo, hi = intervals[0][0], intervals[1][1]
        else:
            lo, hi = intervals[int(clip[-1])]
        return _inside(bounds, (lateral, (max(lo, -big_d), min(hi, big_d)), (dec('-.08'), 0)))
    if result.topology != 'BOUNDARY_CONTACT':
        return False
    if idx == 14:
        rail_s = _f(s)
        return _inside(bounds, ((dec('-.24'), dec('.24')),
                               (rail_s-dec('.325'), rail_s+dec('.325')), (dec('.15'),)*2))
    if idx in (15, 16):
        z = dec('.25' if idx == 15 else '.60')
        return _inside(bounds, ((dec('-.20'), dec('.20')), (dec('-.20'), dec('.20')), (z, z)))
    if idx in (17, 18):
        y = dec('-1.2' if idx == 17 else '1.2')
        return _inside(bounds, ((dec('1.60'), dec('1.80')), (y-dec('.07'), y+dec('.07')),
                               (dec('.12'),)*2))
    side = -1 if idx == 19 else 1
    if not _inside(bounds, ((side*big_b, side*big_b),)) or not result.patch_vn:
        return False
    matrix = _edge(f, 'canvas')['origin']['rotation_row_major']
    a, b = map(_f, matrix[0][1:])
    c, d = map(_f, matrix[2][1:])
    # Convex patch: every affine inequality is maximized at a vertex.
    return all(-big_d <= v <= big_d and dec('-.08') <= n <= 0 and
               abs(a*v+b*n) <= dec('.06') and abs(c*v+d*n) <= dec('.06')
               for v, n in (tuple(map(dec, p)) for p in result.patch_vn))


def _derive(f, c, s):
    result = _source_set(f, c, s)
    return replace(result, nominal_contained=_nominal_containment(f, result, s))


@dataclass(frozen=True)
class MechanicalInterfaceReview:
    fixture: str
    bindings_sha256: str
    recommendation_sha256: str
    original: object
    candidates_start: tuple[InterfaceCandidate, ...]
    candidates_end: tuple[InterfaceCandidate, ...] = ()
    interpolation: str | None = None

    @property
    def swept_candidate_dispositions(self):
        """Analytic invariant over the represented affine interval only.

        The rail bounds are affine in s, so endpoint containment implies
        containment throughout; all other candidate sets are invariant.
        No returned disposition changes the original sweep status.
        """
        if self.interpolation is None:
            return ()
        end = {c.pair: c for c in self.candidates_end}
        return tuple((c.pair, 'CANDIDATE_CONDITIONS_ESTABLISHED_REVIEW_ONLY' if
                      c.candidate_disposition == end[c.pair].candidate_disposition ==
                      'CANDIDATE_CONDITIONS_ESTABLISHED_REVIEW_ONLY' else 'CANDIDATE_UNRESOLVED')
                     for c in self.candidates_start)

    def candidate(self, pair):
        key = _pair(pair)
        found = [c for c in self.candidates_start if c.pair == key]
        if len(found) != 1:
            raise ValueError('pair is not an applicable candidate')
        return found[0]

    @property
    def status(self):
        # No candidate outcome may change the accepted ordinary assessment.
        return self.original.status


def _finish(name, original, f, candidates, expected, ids, start, end=None):
    inventory = {_pair(p) for p in combinations(ids, 2)}
    if len(original.pairs) != len(inventory) or {p.pair for p in original.pairs} != inventory:
        raise ValueError('incomplete or duplicate original pair results')
    c0 = tuple(_derive(f, c, start[0]) for c in candidates if _pair(c['pair']) in expected)
    c1 = () if end is None else tuple(_derive(f, c, end[0]) for c in candidates
                                      if _pair(c['pair']) in expected)
    # The rail patch stays inside the bed for the entire affine s interval:
    # its extremal extent is at an endpoint. All other derivations are fixed
    # in their reference frame by rigid attachment or sphere symmetry.
    if end is not None:
        rail = f['proxy_definitions']['rail_bed']
        bed_y = _box(rail)[1]
        carriage_y = _box(f['proxy_definitions']['carriage'])[1]
        if min(_f(start[0]), _f(end[0]))+carriage_y[0] < bed_y[0] or (
                max(_f(start[0]), _f(end[0]))+carriage_y[1] > bed_y[1]):
            raise ValueError('unproved rail interface interval')
    return MechanicalInterfaceReview(name, BINDINGS_HASH, RECOMMENDATION_HASH, original, c0, c1,
                                     None if end is None else 'FIXED_FIXTURE_AFFINE_COORDINATES')


def review_mechanical_configuration(repo: Path, fixtures: Path, name: str, inputs: Path,
                                    coordinates, *, phase: str, tool_artifacts: Path | None = None):
    """Return original all-pair result plus separate analytical candidates."""
    scene, f, c, expected = _bound(repo, fixtures, name, inputs)
    ids = {p.id for p in scene.proxies}
    if tool_artifacts is None:
        original = review_configuration(repo, fixtures, name, coordinates, phase=phase)
    else:
        original = review_tool_configuration(repo, fixtures, name, tool_artifacts, coordinates, phase=phase)
        ids = ids-{'holder', 'pen'} | {'holder_core', 'holder_guide', 'pen_body', 'pen_nib'}
    return _finish(name, original, f, c, expected, ids, original.coordinates)


def review_mechanical_segment(repo: Path, fixtures: Path, name: str, inputs: Path, start, end,
                              *, max_depth=6, tool_artifacts: Path | None = None):
    """Only the solver's fixed-fixture affine interpolation is represented."""
    scene, f, c, expected = _bound(repo, fixtures, name, inputs)
    ids = {p.id for p in scene.proxies}
    if tool_artifacts is None:
        original = review_segment(repo, fixtures, name, start, end, max_depth=max_depth)
    else:
        original = review_tool_segment(repo, fixtures, name, tool_artifacts, start, end, max_depth=max_depth)
        ids = ids-{'holder', 'pen'} | {'holder_core', 'holder_guide', 'pen_body', 'pen_nib'}
    return _finish(name, original, f, c, expected, ids, original.start, original.end)
