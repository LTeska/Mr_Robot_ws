"""Independent exact local region oracle for review-only R1 results.

Source faces come directly from the verified sidecars; nominal regions are
transcribed from the Role 02 recommendation. No domain-private helpers.
"""
from fractions import Fraction as F
from itertools import combinations


def box(p, offset=(0, 0, 0)):
    return tuple((F(c)+F(o)-F(d)/2, F(c)+F(o)+F(d)/2)
                 for c, d, o in zip(p['center_m'], p['size_m'], offset))


def meet(a, b):
    return tuple((max(x, u), min(y, v)) for (x, y), (u, v) in zip(a, b))


def vertices(constraints):
    """Enumerate feasible intersections of every two exact half-plane boundaries."""
    result = set()
    for (a, b, c), (d, e, f) in combinations(constraints, 2):
        det = a*e-b*d
        if det:
            x, y = (c*e-b*f)/det, (a*f-c*d)/det
            if all(u*x+v*y <= w for u, v, w in constraints):
                result.add((x, y))
    return result


def patch(v, n, matrix, x, z, origin):
    constraints = [(F(1), F(0), v[1]), (-F(1), F(0), -v[0]),
                   (F(0), F(1), n[1]), (F(0), -F(1), -n[0])]
    for row, bounds, o in ((matrix[0], x, origin[0]), (matrix[2], z, origin[2])):
        a, b = map(F, row[1:])
        constraints.extend(((a, b, bounds[1]-o), (-a, -b, o-bounds[0])))
    return vertices(constraints)


def ordered(a, b):
    return tuple(sorted((a, b)))


def region(fixture, pair, s=0, nominal=False):
    """Return axes, ball, radial, polygon vertices and ordered normal faces."""
    p = fixture['proxy_definitions']
    edges = {e['child']: e['origin'] for e in fixture['frame_edges']}
    matrix = edges['canvas']['rotation_row_major']
    origin = tuple(map(F, edges['canvas']['translation_m']))
    h = origin[2]
    w, d = (F(str(fixture['configuration'][k]))/2 for k in ('width_m', 'height_m'))
    B, D = w+F('.05'), d+F('.05')
    keys = set(pair)
    ball = radial = None
    polygon = set()
    normal = ()
    if keys == {'pedestal_transition', 'shoulder_housing'}:
        center = F('.75') if nominal else F(edges['shoulder_yaw']['translation_m'][2])
        r = F('.14') if nominal else F(p['shoulder_housing']['radius_m'])
        ball = (F(0), F(0), center, r)
        axes = ((-r, r), (-r, r), (F('.61'), F('.75'))) if nominal else meet(
            box(p['pedestal_transition']), ((-r, r), (-r, r), (center-r, center+r)))
    elif any(p[k]['shape'] == 'sphere' for k in pair):
        sphere = next(k for k in pair if p[k]['shape'] == 'sphere')
        cyl = next(k for k in pair if p[k]['shape'] == 'cylinder_x')
        # Literal nominal limits from recommendation sections 02–06.
        specs = {('shoulder_housing', 'upper_arm'): ('0', '.14', '.10', '0', '.14'),
                 ('elbow_housing', 'upper_arm'): ('1.22', '1.35', '.10', '1.35', '.13'),
                 ('elbow_housing', 'forearm'): ('0', '.13', '.09', '0', '.13'),
                 ('wrist_housing', 'forearm'): ('1.49', '1.60', '.09', '1.60', '.11'),
                 ('wrist_housing', 'coupling'): ('.10', '.11', '.055', '0', '.11')}
        if nominal:
            lo, hi, radial, center, r = map(F, specs[sphere, cyl])
        else:
            center = F(p[sphere]['center_m'][0]) if (sphere, cyl) == ('elbow_housing', 'upper_arm') else (
                F(edges['wrist_roll']['translation_m'][0]) if (sphere, cyl) == ('wrist_housing', 'forearm') else F(0))
            r, radial = F(p[sphere]['radius_m']), F(p[cyl]['radius_m'])
            c = F(p[cyl]['center_m'][0])
            if cyl == 'coupling':
                c += F(edges['tool_mount']['translation_m'][0])
            half = F(p[cyl]['length_m'])/2
            lo, hi = max(c-half, center-r), min(c+half, center+r)
        axes, ball = ((lo, hi),), (center, F(0), F(0), r)
    elif 'panel_backing' in keys and any(k.startswith('trunnion_') for k in pair):
        t = next(k for k in pair if k != 'panel_backing')
        left = t.endswith('left')
        if nominal:
            u = -B if left else B
            axes, normal = ((u, u),), (u, u)
            polygon = patch((-D, D), (F('-.08'), F(0)), matrix,
                            (F('1.64'), F('1.76')), (h-F('.06'), h+F('.06')),
                            (F('1.7'), F(0), h))
        else:
            u, v, n = box(p['panel_backing'])
            x, y, z = box(p[t])
            axes = meet((u,), (y,))
            normal = (y[1], u[0]) if left else (u[1], y[0])
            polygon = patch(v, n, matrix, x, z, origin)
    elif any(k.startswith('clip_') for k in pair):
        clip = next(k for k in pair if k.startswith('clip_'))
        if nominal:
            side = -1 if 'left' in clip else 1
            centers = sorted((d-F('.08'), -d+F('.08')))
            lo, hi = ((centers[0]-F('.04'), centers[1]+F('.04')) if clip.endswith('union') else
                      (centers[int(clip[-1])]-F('.04'), centers[int(clip[-1])]+F('.04')))
            axes = (ordered(side*(w+F('.005')), side*(w+F('.045'))),
                    (max(lo, -D), min(hi, D)), (F('-.08'), F(0)))
        else:
            axes = meet(box(p['panel_backing']), box(p[clip]))
    elif any(k.startswith('trunnion_') for k in pair):
        side = -1 if any(k.endswith('left') for k in pair) else 1
        axes = ((F('1.64'), F('1.76')), ordered(side*F('1.13'), side*F('1.20')),
                (h-F('.06'), h)) if nominal else meet(*(box(p[k]) for k in pair))
    else:
        if keys == {'carriage', 'rail_bed'}:
            lower, upper = 'rail_bed', 'carriage'
            shift = (0, s, edges['rail_carriage']['translation_m'][2])
            xy = ((F('-.24'), F('.24')), (F(s)-F('.325'), F(s)+F('.325')))
            plane = F('.15')
        elif keys == {'carriage', 'pedestal'}:
            lower, upper = 'carriage', 'pedestal'
            shift = edges['base_link']['translation_m']
            xy, plane = ((F('-.20'), F('.20')),)*2, F('.25')
        elif keys == {'pedestal', 'pedestal_transition'}:
            lower, upper = 'pedestal', 'pedestal_transition'
            shift = (0, 0, 0)
            xy, plane = ((F('-.20'), F('.20')),)*2, F('.60')
        else:
            lower = next(k for k in pair if k.startswith('foot_'))
            upper = next(k for k in pair if k.startswith('post_'))
            shift = (0, 0, 0)
            y = F('-1.2') if lower.endswith('left') else F('1.2')
            xy, plane = ((F('1.60'), F('1.80')), (y-F('.07'), y+F('.07'))), F('.12')
        if nominal:
            normal, axes = (plane, plane), (*xy, (plane, plane))
        else:
            a, b = box(p[lower]), box(p[upper], shift)
            axes, normal = meet(a, b), (a[2][1], b[2][0])
    return axes, ball, radial, polygon, normal


def decoded(value):
    axes, ball, radial, poly, normal = value
    return (tuple(tuple(map(F, a)) for a in axes), None if ball is None else tuple(map(F, ball)),
            None if radial is None else F(radial), {tuple(map(F, v)) for v in poly}, tuple(map(F, normal)))


def verify_row(fixture, row, s=0):
    source, nominal = region(fixture, row.pair, s), region(fixture, row.pair, s, nominal=True)
    if decoded(row.source_region) != source or decoded(row.nominal_region) != nominal:
        raise ValueError(f'{row.pair}: independent source/nominal region mismatch')
    faces = source[-1]
    if not faces:
        if (row.signed_gap_m is not None or row.face_residuals_m or row.gap_residual_bound_m is not None
                or row.original_topology != 'VOLUMETRIC_OVERLAP' or row.nominal_topology != 'VOLUMETRIC_OVERLAP'
                or row.disposition != 'SOURCE_REGION_ESTABLISHED_REVIEW_ONLY'):
            raise ValueError(f'{row.pair}: invalid assembly representation')
        return 'assembly'
    gap = faces[1]-faces[0]
    errors = tuple(a-b for a, b in zip(faces, nominal[-1]))
    bound = sum(map(abs, errors))
    topology = 'DISJOINT' if gap > 0 else 'VOLUMETRIC_OVERLAP' if gap < 0 else 'BOUNDARY_CONTACT'
    disposition = 'SIGNED_RESIDUAL_CONFINED_REVIEW_ONLY' if gap else 'SOURCE_REGION_ESTABLISHED_REVIEW_ONLY'
    if (F(row.signed_gap_m) != gap or tuple(map(F, row.face_residuals_m)) != errors
            or F(row.gap_residual_bound_m) != bound or abs(gap) > bound
            or row.original_topology != topology or row.nominal_topology != 'BOUNDARY_CONTACT'
            or row.disposition != disposition):
        raise ValueError(f'{row.pair}: signed residual mismatch')
    return 'positive' if gap > 0 else 'negative' if gap < 0 else 'coincident'
