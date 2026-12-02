"""Independent offline nib-contact arithmetic and complete historical replay.

Public scene placement is the represented input; Cramer's rule, source
arithmetic and inventory comparisons are independent of nib-policy helpers.
No proof of rounded continuous FK, no policy or execution authority.
"""
from collections import Counter
from dataclasses import asdict
from fractions import Fraction as F
from hashlib import sha256
from itertools import combinations
import json
from zipfile import ZipFile


PAIR = ('panel_backing', 'pen_nib')
MANDATORY = {('pedestal_transition', 'upper_arm'), ('pedestal', 'upper_arm'),
             ('forearm', 'upper_arm'), ('forearm', 'wig'), ('forearm', 'panel_backing')}


def check(test, reason):
    if not test:
        raise ValueError(reason)


def vec(xs):
    return tuple(F(x) for x in xs)


def sub(a, b):
    return tuple(x-y for x, y in zip(a, b))


def dot(a, b):
    return sum(x*y for x, y in zip(a, b))


def det(m):
    a, b, c = m
    return a[0]*b[1]*c[2]+a[1]*b[2]*c[0]+a[2]*b[0]*c[1]-a[2]*b[1]*c[0]-a[1]*b[0]*c[2]-a[0]*b[2]*c[1]


def local(pose, world):
    m = tuple(vec(row) for row in pose.r)
    d = det(m)
    check(d > 0, 'invalid represented frame')
    v = sub(world, vec(pose.p))
    return tuple(det(tuple(tuple(v[i] if k == j else m[i][k] for k in range(3))
                           for i in range(3)))/d for j in range(3))


def axial(pose, x):
    return tuple(F(p)+F(row[0])*x for p, row in zip(pose.p, pose.r))


def digest(data):
    return sha256(data).hexdigest()


def canonical(obj):
    return json.loads(json.dumps(obj, default=encode, allow_nan=False))


def encode(value):
    if isinstance(value, F):
        return str(value)
    raise TypeError(type(value).__name__)


def verify_result(actual, expected):
    check(canonical(actual) == expected, 'nib diagnostic mismatch')


def verify_population(rows, expected_count, key):
    keys = [key(row) for row in rows]
    check(len(keys) == len(set(keys)) == expected_count, 'nib population mismatch')


def check_inventory(raw, keys, other, segment):
    pairs = [tuple(p['pair']) for p in raw['pairs']]
    expected = {tuple(sorted(pair)) for pair in combinations(keys, 2)}
    check(len(pairs) == len(set(pairs)) and set(pairs) == expected, 'incomplete pair inventory')
    check(PAIR in expected and MANDATORY <= expected, 'required pair omitted')
    clear = 'PROXY_SWEEP_ESTABLISHED' if segment else 'PROXY_CLEARANCE_ESTABLISHED'
    reject = [p for p in raw['pairs'] if p['status'] != clear]
    check(bool(reject), 'aggregate rejection lost')
    check([p['pair'] for p in reject if tuple(p['pair']) != PAIR] == other,
          'other rejection inventory changed')
    return len(pairs)


def point(scene, canvas, tool_decimal, fixture_decimal, record):
    raw, g, s = (record[k] for k in ('original', 'geometry', 'source'))
    q = raw['coordinates']
    frames = scene.frames(q)
    placed = scene.placed(q)
    b, n = placed['panel_backing'], placed['pen_nib']
    tcp, attach = frames['actual_tcp'], frames['attachment_face']
    for key, pose in [('attachment', attach), ('canvas', canvas.pose), ('backing', b.pose),
                      ('slider', n.pose), ('tcp', tcp)]:
        check(canonical(asdict(pose)) == s[key], 'source pose mismatch '+key)
    check(canonical(asdict(tcp)) == raw['actual_tcp'], 'raw TCP mismatch')
    apex = axial(n.pose, F(n.part.x1))
    actual = vec(tcp.p)
    aa, at = local(canvas.pose, apex), local(canvas.pose, actual)
    ba, bt = local(b.pose, apex), local(b.pose, actual)
    half = vec(b.proxy.dimensions)
    ba, bt = (*ba[:2], ba[2]-half[2]), (*bt[:2], bt[2]-half[2])
    for key, expected in [('apex_world', apex), ('tcp_world', actual), ('active_apex', aa),
                          ('active_tcp', at), ('backing_apex', ba), ('backing_tcp', bt)]:
        check(vec(g[key]) == expected, 'exact geometry mismatch '+key)
    delta = F(q[7])
    u = tool_decimal['unloaded_slider_in_attachment_m'][0]
    a = tool_decimal['nib_apex_in_slider_m'][0]
    decimal = u+a-F(str(q[7]))
    stored = F(float(u))+F(float(a))-delta
    constructed = F(float(u)-q[7])
    for key, expected in [('decimal_apex_attachment', decimal), ('stored_apex_attachment', stored),
                          ('constructed_slider_attachment', constructed)]:
        check(F(s[key]) == expected, 'source scalar mismatch '+key)
    refs = (axial(attach, decimal), axial(attach, stored), axial(attach, constructed+F(float(a))))
    for key, expected in zip(('decimal_reference_world', 'stored_reference_world',
                              'constructed_reference_world'), refs):
        check(vec(s[key]) == expected, 'source vector mismatch '+key)
    check(vec(s['represented_minus_stored_world']) == sub(apex, refs[1]), 'stored residual mismatch')
    check(vec(s['tcp_minus_represented_world']) == sub(actual, apex), 'tcp residual mismatch')
    check(s['exact_stored_construction_consistency'] == (refs[1] == refs[2] == apex == actual),
          'source consistency mismatch')
    wh = (F(fixture_decimal['width_m']), F(fixture_decimal['height_m']))
    check(vec(g['nominal_rectangle_m']) == wh, 'nominal rectangle mismatch')
    sw = (F(canvas.width_m), F(canvas.height_m))
    check(vec(g['stored_rectangle_m']) == sw, 'stored rectangle mismatch')
    # Compute the cone base rise and squared radial support by projecting
    # independent world offsets, rather than constructing a dual covector.
    base = axial(n.pose, F(n.part.x0))
    rise = local(b.pose, base)[2]-local(b.pose, apex)[2]
    radial2 = sum((local(b.pose, tuple(p+F(n.part.radius)*F(r[j])
                                      for p, r in zip(base, n.pose.r)))[2]
                   -local(b.pose, base)[2])**2 for j in (1, 2))
    check(F(g['base_rise']) == rise and F(g['base_radial_squared']) == radial2,
          'cone extremum mismatch')
    check(g['unique_apex_minimum'] == (rise > 0 and rise**2 > radial2), 'unique apex mismatch')
    gap = ba[2]
    check(g['whole_nib_nonpenetration'] == (gap >= 0 and gap+rise >= 0 and (gap+rise)**2 >= radial2),
          'cone nonpenetration mismatch')
    check(record['runtime_authorized'] is False and record['material_deposition_eligibility'] == 'NOT_ESTABLISHED'
          and record['synthetic_observation_eligibility'] == 'NOT_ESTABLISHED_NO_OBSERVATIONS', 'authority changed')
    return check_inventory(raw, placed, record['other_rejected_pairs'], False), gap


def check_nib_reference(repo, fixtures, tool, art, inputs):
    from mr_robot_control.path_feasibility import load_canvas
    from mr_robot_control.tool_geometry import load_tool_scene
    from mr_robot_control.nib_contact import review_nib_configuration, review_nib_segment
    from mr_robot_control.nib_policy import review_contact_policy_configuration, review_contact_policy_segment

    review = inputs / 'ROB-01B3.5-consolidated-review.zip'
    partial = inputs / 'ROB-01B3.5-partial-review.zip'
    check(digest(review.read_bytes()) == '62ea5e6491afcba129f6681b7bab06c171c56f753c546034103dbc6557cd0311', 'wrong consolidated review archive')
    check(digest(partial.read_bytes()) == 'bd12b7ecc4e097bacf3bad954e711349ff1e93f6e53bab8f9537a29eb41e5dfa', 'wrong partial review archive')
    tool_decimal = json.loads((tool/'pen-v1.json').read_bytes(), parse_float=F)
    manifest = json.loads((art/'manifest.json').read_bytes())
    counts, signs = Counter(), Counter()
    records = []
    cache = {}
    def source(name):
        if name not in cache:
            cache[name] = (load_tool_scene(repo,fixtures,name,tool),
                           load_canvas(repo,fixtures,name),
                           json.loads((fixtures/name).read_bytes(), parse_float=F)['canvas_configuration'])
        return cache[name]
    with ZipFile(review) as z:
        historical = [json.loads(line) for line in z.read('historical-replay.jsonl').splitlines()]
        planned = [json.loads(line) for line in z.read('planned-transitions.jsonl').splitlines()]
    with ZipFile(partial) as z:
        originals = [json.loads(line) for line in z.read('nib_evidence.jsonl').splitlines()]
    verify_population(historical, 192, lambda row: row['index'])
    verify_population(planned, 6, lambda row: (row['phase'], row['compression']))
    check(len(originals) == 192, 'partial population mismatch')
    for index, (row, old) in enumerate(zip(historical, originals, strict=True)):
        check(row['index'] == index and all(row[k] == old[k] for k in ('fixture', 'group', 'original_status')),
              'historical identity mismatch')
        name = row['fixture']
        scene, canvas, cfg = source(name)
        record = row['result']
        historical_record = old['result']
        raw_old = historical_record['original']
        b = repo, fixtures, name, tool
        check(row['original_identical'] is True, 'historical source mismatch flag')
        if 'historical_diagnostic' in record:
            r = record['historical_diagnostic']
            raw = r['original']
            live = review_nib_segment(*b, raw['start'], raw['end'], phase=r['phase'])
            verify_result(asdict(live), r)
            verify_result(asdict(live), historical_record)
            check(record['consolidated_transition_status'] == 'MISSING_EXACT_PLANNED_ENDPOINT_UNRESOLVED', 'invented endpoint')
            check(r['runtime_authorized'] is False and r['deposition_status'] == 'NOT_ESTABLISHED', 'sweep authority changed')
            n = check_inventory(raw, scene.placed(raw['start']), r['other_rejected_pairs'], True)
            check(row['original_status'] == 'SEGMENT_REJECTED', 'historical sweep rejection changed')
            counts['historical_sweeps'] += 1
        else:
            raw = record['original']
            legacy = review_nib_configuration(*b, raw_old['coordinates'], phase=historical_record['phase'],
                                              contact_event=historical_record['contact_event'])
            verify_result(asdict(legacy), historical_record)
            live = review_contact_policy_configuration(*b, raw['coordinates'], phase=record['phase'],
                                                       event=record['event'])
            verify_result(asdict(live), record)
            check(raw_old == raw and historical_record['other_rejected_pairs'] == record['other_rejected_pairs'],
                  'original point assessment changed')
            n, gap = point(scene, canvas, tool_decimal, cfg, record)
            check(record['candidate_geometry'] == 'UNRESOLVED_OR_INELIGIBLE' and not record['source']['exact_stored_construction_consistency'], 'historical candidate disposition changed')
            check(row['original_status'] == 'CONFIGURATION_REJECTED', 'historical point rejection changed')
            if record['phase'] == 'contact' and row['group'] in ('all_fixtures_center_contact_attempt', 'compensated_stroke'):
                signs['positive' if gap > 0 else 'negative' if gap < 0 else 'zero'] += 1
            counts['historical_points'] += 1
        counts['historical_pairs'] += n
        records.append({'population':'historical', 'index':row['index'], 'fixture':name, 'pairs':n, 'status':row['original_status']})
    name = 'small-landscape-90.kinematics.json'
    scene, canvas, cfg = source(name)
    for row in planned:
        r = row['result']
        raw = r['original']
        endpoint = r['endpoint']
        phase = row['phase']
        idx = 0 if phase == 'approach' else -1
        live = review_contact_policy_segment(repo, fixtures, name, tool, raw['start'], raw['end'],
                                            phase=phase, art=art, case=endpoint['case'],
                                            stroke_id=endpoint['stroke_id'], partitions=4)
        verify_result(asdict(live), r)
        entry = next(e for e in manifest['cases'] if e['case'] == endpoint['case'])
        plan_bytes = (art/entry['plan']['path']).read_bytes()
        check(digest(plan_bytes) == entry['plan']['sha256'] == endpoint['plan_sha256'], 'plan binding mismatch')
        check(digest((art/'manifest.json').read_bytes()) == endpoint['manifest_sha256'], 'manifest binding mismatch')
        plan = json.loads(plan_bytes, parse_float=F)
        stroke = next(s for s in plan['strokes'] if s['stroke_id'] == endpoint['stroke_id'])
        uv = tuple(F(stroke['points'][idx][k]) for k in ('u_m','v_m'))
        check(vec(endpoint['decimal_uv']) == uv and vec(endpoint['stored_uv']) == tuple(F(float(x)) for x in uv), 'planned endpoint mismatch')
        for key, qkey in [('first','start'), ('last','end')]:
            p = r[key]
            check(p['original']['coordinates'] == raw[qkey], 'endpoint coordinate mismatch')
            point(scene,canvas,tool_decimal,cfg,p)
            counts['planned_points'] += 1
        n = check_inventory(raw, scene.placed(raw['start']), r['other_rejected_pairs'], True)
        check(row['original_status'] == 'SEGMENT_REJECTED' and len(r['other_rejected_pairs']) == 34, 'planned rejection changed')
        check(not any(r[k] for k in ('runtime_authorized','continuous_candidate_geometry','designated_contact_endpoint_established','staging_ordinary_clearance')), 'planned authority changed')
        check(not r['reference']['normal_line_established'] and not r['represented']['normal_line_established'], 'normal-line proof changed')
        check(r['material_deposition_eligibility'] == 'NOT_ESTABLISHED' and r['synthetic_observation_eligibility'] == 'NOT_ESTABLISHED_NO_OBSERVATIONS', 'planned observations invented')
        counts['planned_sweeps'] += 1
        counts['planned_pairs'] += n
        records.append({'population':'planned','phase':phase,'compression':row['compression'],'fixture':name,'pairs':n,'status':row['original_status']})
    check(counts == {'historical_points':188,'historical_sweeps':4,'historical_pairs':71516,'planned_points':12,'planned_sweeps':6,'planned_pairs':2268}, 'unexpected population')
    check(signs == {'positive':30,'negative':53}, 'signed gap population changed')
    check(len(cache)==50, 'fixture population mismatch')
    result = {'counts':dict(counts),'signed_contact_gap_counts':dict(signs),'fixture_count':len(cache),'records':records,
              'scope':'INDEPENDENT_EXACT_POINT_ARITHMETIC_AND_ARCHIVED_INVENTORY_CHECK; NO_CONTINUOUS_PROOF_OR_PERMISSION'}
    check(digest((json.dumps(result, sort_keys=True, indent=2)+'\n').encode()) ==
          '9b7511048afc1c93130e1d90939c873c8a527bd7b89a5e2b4c58e66f1efe04d4', 'independent preparation digest mismatch')
    print('NIB CONTACT PASS: 188 historical points / 4 sweeps / 71516 historical assessments; '
          '6 planned transitions / 12 endpoints / 2268 planned assessments; '
          '198 aggregate rejections; 53 negative / 30 positive / 0 zero gaps; review only', flush=True)
