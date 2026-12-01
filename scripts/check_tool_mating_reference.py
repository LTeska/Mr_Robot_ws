"""Independent local mating diagnostics; no world topology or motion authority."""
from collections import Counter
from dataclasses import asdict
from fractions import Fraction as F
from hashlib import sha256
from itertools import combinations
import json
from math import ulp


REFERENCE_SHA256 = "c778fb883bd7ed839b4a1751b46317c7257c18d15c0146ef1f17d250882bb1c8"

def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify_records(actual, reference):
    """Compare all stored case coordinates and full review-object digests."""
    def canonical(value):
        return json.dumps(value, sort_keys=True, separators=(',', ':'))

    keys = [(row['fixture'], row['label']) for row in actual['records']]
    require(len(keys) == len(set(keys)), 'duplicate mating record')
    require(actual['counts'] == reference['counts'], 'mating counts changed')
    require(canonical(actual['records']) == canonical(reference['records']), 'mating evidence changed')


def check_tool_mating(repo, fixtures, tool):
    from mr_robot_control.tool_geometry import load_tool_scene, review_tool_configuration, review_tool_segment
    from mr_robot_control.tool_interfaces import review_tool_mating_configuration, review_tool_mating_segment
    from mr_robot_control.path_feasibility import assess, load_canvas, targets
    raw = json.loads((tool / 'pen-v1.json').read_bytes())
    parts = {p['id']: p for p in raw['components']}
    core, guide, body, nib = (parts[k] for k in ('holder_core', 'holder_guide', 'pen_body', 'pen_nib'))
    ids = ('coupling', 'holder_core', 'holder_guide', 'pen_body', 'pen_nib')

    def key(a, b):
        return tuple(sorted((a, b)))
    pairs = [key(*p) for p in [('coupling', 'holder_core'), ('holder_core', 'holder_guide'), ('pen_body', 'pen_nib'), ('holder_guide', 'pen_body'), ('holder_core', 'pen_body')]]
    forbidden = {key(*p) for p in [('pedestal_transition', 'upper_arm'), ('pedestal', 'upper_arm'), ('upper_arm', 'forearm'), ('forearm', 'wig'), ('forearm', 'panel_backing')]}
    summary = Counter()
    records = []

    def exact(row, attr, values):
        require(tuple(map(F, getattr(row, attr))) == tuple(values), (row.pair, attr))

    def check(name, label, a, b=None, phase='park'):
        scene = load_tool_scene(repo, fixtures, name, tool)
        k = json.loads((fixtures / name).read_bytes())
        p = json.loads((fixtures / name.replace('.kinematics.', '.properties.')).read_bytes())
        coupling = next((x for x in p['collision_proxies'] if x['id'] == 'coupling'))
        offset = F(next((x for x in k['joints'] if x['child'] == 'attachment_face'))['origin']['translation_m'][0])
        c = F(coupling['center_m'][0])
        h = F(coupling['length_m']) / 2
        s = F(raw['unloaded_slider_in_attachment_m'][0])
        lo, hi = sorted((F(a[7]), F((b or a)[7])))
        src = (s - hi, s - lo)
        local = tuple((F(float(s) - float(q)) for q in (hi, lo)))
        err = F(ulp(float(s))) / 2
        require(all(abs(x-y) <= err for x, y in zip(src, local)),
                "slider construction endpoint bound")
        if b is None:
            result = review_tool_mating_configuration(repo, fixtures, name, tool, a, phase=phase)
            original = review_tool_configuration(repo, fixtures, name, tool, a, phase=phase)
        else:
            result = review_tool_mating_segment(repo, fixtures, name, tool, a, b, max_depth=0)
            original = review_tool_segment(repo, fixtures, name, tool, a, b, max_depth=0)
        require(result.original == original and result.status == original.status and ('REJECTED' in result.status), "result.original == original and result.status == original.status and ('REJECTED' in result.status)")
        require(result.applicability == ('FIXED_FIXTURE_LOCAL_ANALYTICAL_ONLY' if b is None
                                       else 'FIXED_FIXTURE_AFFINE_LOCAL_ANALYTICAL_ONLY'),
                'local mating applicability changed')
        inventory = {key(*x) for x in combinations((x['id'] for x in p['collision_proxies'] if x['id'] not in ('holder', 'pen')), 2)}
        allids = {x['id'] for x in p['collision_proxies']} - {'holder', 'pen'} | set(parts)
        expected = {key(*x) for x in combinations(allids, 2)}
        require(len(original.pairs) == len(expected) and {x.pair for x in original.pairs} == expected and (inventory <= expected), 'len(original.pairs) == len(expected) and {x.pair for x in original.pairs} == expected and (inventory <= expected)')
        require(forbidden <= expected and (not forbidden & set(pairs)), 'forbidden <= expected and (not forbidden & set(pairs))')
        require([r.pair for r in result.candidates] == pairs, '[r.pair for r in result.candidates] == pairs')
        n = F
        nominal = [(n(0), n(0), n('.035')), (n('.12'), n('.0095'), n('.035')), (n('.04'), n(0), n('.003'))]
        represented = [(F(core['x0_m']), F(0), F(core['radius_m'])), (F(guide['x0_m']), F(guide['bore_radius_m']), F(guide['radius_m'])), (F(nib['x0_m']), F(0), F(nib['radius_m']))]
        other = [c + h - offset, F(core['x1_m']), F(body['x1_m'])]
        outer_limits = [F(coupling['radius_m']), F(core['radius_m']), F(body['radius_m'])]
        require(all(0 <= inner < outer <= limit for (_, inner, outer), limit
                    in zip(represented, outer_limits)), 'boundary radial containment')
        require(F(float(c) - float(offset)) + h == 0 and c + h - offset == 0, 'F(float(c) - float(offset)) + h == 0 and c + h - offset == 0')
        for i, row in enumerate(result.candidates[:3]):
            require(row.nominal_topology == row.local_represented_topology == 'BOUNDARY_CONTACT', "row.nominal_topology == row.local_represented_topology == 'BOUNDARY_CONTACT'")
            require(represented[i][0] == other[i], 'represented[i][0] == other[i]')
            exact(row, 'nominal_region', nominal[i])
            exact(row, 'source_region', represented[i])
            exact(row, 'constructed_region', represented[i])
            for attr in ('nominal_gap_range_m', 'source_gap_range_m', 'constructed_local_gap_range_m'):
                exact(row, attr, (0, 0))
            residual = (other[i] - nominal[i][0], represented[i][0] - nominal[i][0])
            exact(row, 'nominal_face_residuals_m', residual)
            require(F(row.nominal_gap_residual_bound_m) == sum(map(abs, residual)), 'F(row.nominal_gap_residual_bound_m) == sum(map(abs, residual))')
        g0, g1, b0, b1, br, bore, ce = map(F, (guide['x0_m'], guide['x1_m'], body['x0_m'], body['x1_m'], body['radius_m'], guide['bore_radius_m'], core['x1_m']))
        starts = tuple((q + b0 for q in src))
        constructed = tuple((q + b0 for q in local))
        require(g0 < min(*starts, *constructed) <= max(*starts, *constructed) < g1 and min(*src, *local) + b1 > g1 and (bore > br), 'g0 < min(*starts, *constructed) <= max(*starts, *constructed) < g1 and min(*src, *local) + b1 > g1 and (bore > br)')
        radial = result.candidates[3]
        axial = result.candidates[4]
        for row in (radial, axial):
            require(row.nominal_topology == row.local_represented_topology == 'POSITIVE_SEPARATION', "row.nominal_topology == row.local_represented_topology == 'POSITIVE_SEPARATION'")
            require(F(row.construction_error_bound_m) == err, 'F(row.construction_error_bound_m) == err')
        exact(radial, 'nominal_region', (F('.127') - hi, F('.127') - lo, F('.130'), F('.009'), F('.0095')))
        exact(radial, 'source_region', (*starts, g1, br, bore))
        exact(radial, 'constructed_region', (*constructed, g1, br, bore))
        exact(radial, 'nominal_gap_range_m', (F('.0005'),) * 2)
        for attr in ('source_gap_range_m', 'constructed_local_gap_range_m'):
            exact(radial, attr, (bore - br,) * 2)
        exact(radial, 'source_engagement_range_m', (g1 - starts[1], g1 - starts[0]))
        exact(radial, 'constructed_engagement_range_m', (g1 - constructed[1], g1 - constructed[0]))
        exact(axial, 'nominal_region', (F('.120'), F('.127') - hi, F('.127') - lo))
        exact(axial, 'source_region', (ce, *starts))
        exact(axial, 'constructed_region', (ce, *constructed))
        exact(axial, 'nominal_gap_range_m', (F('.007') - hi, F('.007') - lo))
        exact(axial, 'source_gap_range_m', tuple((x - ce for x in starts)))
        exact(axial, 'constructed_local_gap_range_m', tuple((x - ce for x in constructed)))
        require(min(*starts, *constructed) > ce, 'min(*starts, *constructed) > ce')
        require(all((r.disposition == 'LOCAL_RELATION_ESTABLISHED_REVIEW_ONLY' for r in result.candidates)), "all((r.disposition == 'LOCAL_RELATION_ESTABLISHED_REVIEW_ONLY' for r in result.candidates))")
        ordinary = {key('coupling', 'holder_guide'): g0, key('coupling', 'pen_body'): min(*starts, *constructed), key('coupling', 'pen_nib'): min(*src, *local) + F(nib['x0_m']), key('holder_core', 'pen_nib'): min(*src, *local) + F(nib['x0_m']) - ce, key('holder_guide', 'pen_nib'): min(*src, *local) + F(nib['x0_m']) - g1}
        require({p: F(v) for p, v in result.ordinary_local_lower_bounds_m} == ordinary and min(ordinary.values()) > F('.01'), "{p: F(v) for p, v in result.ordinary_local_lower_bounds_m} == ordinary and min(ordinary.values()) > F('.01')")
        for q, rows in [(a, result.start_embedding_residuals_m)] + ([] if b is None else [(b, result.end_embedding_residuals_m)]):
            f, placed = (scene.frames(q), scene.placed(q))
            origin = f['attachment_face']
            shift = F(float(s) - q[7])
            offsets = dict(zip(ids, (c - offset, F(0), F(0), shift, shift)))
            expected_res = {i: tuple((F(placed[i].pose.p[j]) - F(origin.p[j]) - F(origin.r[j][0]) * offsets[i] for j in range(3))) for i in ids}
            require({i: tuple(map(F, v)) for i, v in rows} == expected_res, '{i: tuple(map(F, v)) for i, v in rows} == expected_res')
            summary['world_endpoint_vectors'] += len(rows)
        if label.startswith('stroke'):
            require(all((x.status != 'PROXY_CLEARANCE_ESTABLISHED' for x in original.pairs if x.pair in forbidden - {key('forearm', 'panel_backing')})), "all((x.status != 'PROXY_CLEARANCE_ESTABLISHED' for x in original.pairs if x.pair in forbidden - {key('forearm', 'panel_backing')}))")
        if name == 'small-landscape-30.kinematics.json' and label == 'zero':
            require(next((x.status for x in original.pairs if x.pair == key('forearm', 'panel_backing'))) == 'INTERSECTION_WITNESS', "next((x.status for x in original.pairs if x.pair == key('forearm', 'panel_backing'))) == 'INTERSECTION_WITNESS'")
        summary.update(records=1, original_assessments=len(original.pairs), mating_diagnostics=5, boundary_diagnostics=3, positive_clearance_diagnostics=2, rejected=1)
        raw_bytes = json.dumps(asdict(original), sort_keys=True, separators=(',', ':')).encode()
        diag_bytes = json.dumps(asdict(result), sort_keys=True, separators=(',', ':')).encode()
        records.append(dict(label=label, fixture=name, start=a, end=b, phase=phase, max_depth=0 if b else None, assessments=len(original.pairs), original_sha256=sha256(raw_bytes).hexdigest(), review_sha256=sha256(diag_bytes).hexdigest()))
    for path in sorted(fixtures.glob('*.kinematics.json')):
        check(path.name, 'zero', (0.0,) * 7 + (0.003,))
    name = 'small-landscape-90.kinematics.json'
    canvas = load_canvas(repo, fixtures, name)
    stroke = assess(canvas, targets(canvas, ((-0.05, 0.0), (0.05, 0.0))), (0.0,), reference=(0.0,) * 7)
    require(stroke.selected is not None, 'stroke.selected is not None')
    for i, sample in enumerate(stroke.selected.samples):
        check(name, f'stroke-{i}', (*sample.coordinates, 0.003), phase=sample.target.phase)
    for name in ('miniature-landscape-90.kinematics.json', 'small-landscape-90.kinematics.json'):
        scene = load_tool_scene(repo, fixtures, name, tool)
        a = tuple((e.limits[0] for e in scene.mechanical.model.moving)) + (0.0,)
        b = tuple((e.limits[1] for e in scene.mechanical.model.moving)) + (0.006,)
        check(name, 'prepared-affine-limits', a, b)
    require((summary['records'], summary['original_assessments'], summary['mating_diagnostics']) == (73, 27011, 365), summary)
    name = 'miniature-landscape-00.kinematics.json'
    scene = load_tool_scene(repo, fixtures, name, tool)
    a = tuple((e.limits[0] for e in scene.mechanical.model.moving)) + (0.0,)
    b = tuple((e.limits[1] for e in scene.mechanical.model.moving)) + (0.006,)
    check(name, 'historical-affine-limits-00', a, b)
    require(dict(summary) == {'records': 74, 'original_assessments': 27336, 'mating_diagnostics': 370, 'boundary_diagnostics': 222, 'positive_clearance_diagnostics': 148, 'rejected': 74, 'world_endpoint_vectors': 385}, 'mating population changed')
    reference = repo / 'config/regression-tool-mating-reference.json'
    raw_ref = reference.read_bytes()
    require(sha256(raw_ref).hexdigest() == REFERENCE_SHA256, 'mating reference hash mismatch')
    verify_records({'counts': dict(summary), 'records': records}, json.loads(raw_ref))
    print('TOOL MATING PASS: 73 historical-shaped cases / 27011 assessments / 365 diagnostics; 1 supplementary 90-degree sweep / 325 assessments / 5 diagnostics; 385 endpoint vectors total; all review only')
