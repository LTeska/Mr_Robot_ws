"""Independent offline interface checks; no contact or motion authorization."""
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import combinations
import json
from math import dist, hypot
import os
from pathlib import Path

from mr_robot_control.collision import (
    Proxy, Scene, load_scene, screen_configuration, screen_interval, screen_segment,
)
from mr_robot_control.collision_policy import check_world_witness, review_configuration, review_segment
from check_representation_reference import verify_row
from check_tool_mating_reference import check_tool_mating
from check_mass_reference import check_mass_reference
from check_nib_reference import check_nib_reference
from mr_robot_control.interface_representation import review_representation_configuration, review_representation_segment
from mr_robot_control.kinematics import forward
from mr_robot_control.mechanical_interfaces import review_mechanical_configuration, review_mechanical_segment
from mr_robot_control.tool_geometry import (
    load_tool_scene, inverse_actual_tcp, review_tool_configuration, review_tool_segment,
)
from mr_robot_control.transforms import Pose, add, mv, scale
from mr_robot_control.path_feasibility import assess, load_canvas, load_review_stroke, targets

ROOT = Path(__file__).resolve().parents[1]
ZERO = (0.,) * 7
CLEAR = 'PROXY_CLEARANCE_ESTABLISHED'
UNKNOWN = 'CLEARANCE_UNCERTIFIED'
OVERLAP = 'INTERSECTION_WITNESS'
SWEEP = 'PROXY_SWEEP_ESTABLISHED'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_inventory(mech, artifacts):
    total = 0
    replacement_total = 0
    configs = sorted(mech.glob('*.properties.json'))
    require(len(configs) == 50, 'expected all 50 configurations')
    for file in configs:
        raw = file.read_bytes()
        data = json.loads(raw)
        name = file.name.removesuffix('.properties.json')
        scene = load_scene(ROOT, mech, name + '.kinematics.json')
        ids = [p['id'] for p in data['collision_proxies']]
        expected_count = 24 if name.startswith('miniature-') else 26
        require(len(ids) == len(set(ids)) == expected_count, f'{name}: proxy inventory')
        require(scene.properties_sha256 == sha256(raw).hexdigest(), f'{name}: properties binding')
        require(scene.model.description_sha256 == data['kinematics_sha256'],
                f'{name}: kinematics binding')
        expected = set(combinations(sorted(ids), 2))
        results = screen_configuration(scene, ZERO)
        require(len(results) == len(expected) and {r.pair for r in results} == expected,
                f'{name}: incomplete pair inventory')
        policy = review_configuration(ROOT, mech, name + '.kinematics.json', ZERO, phase='park')
        require(policy.pairs == results and not policy.synthetic_matches
                and policy.status == 'CONFIGURATION_REJECTED', f'{name}: canonical policy changed raw evidence')
        if name.endswith('-30'):
            backing = check_world_witness(scene, ZERO, ('forearm', 'panel_backing'),
                                          (5.6, 2.63, 1.1903589838486226))
            require(backing.strict_common_interior and backing.original.status == OVERLAP,
                    f'{name}: forearm/backing rejection lost')
        replacement = review_tool_configuration(ROOT, mech, name + '.kinematics.json',
                                                artifacts, (*ZERO, .003), phase='park')
        new_ids = set(ids) - {'holder', 'pen'} | {'holder_core', 'holder_guide', 'pen_body', 'pen_nib'}
        new_pairs = set(combinations(sorted(new_ids), 2))
        require(len(replacement.pairs) == len(new_pairs) and {r.pair for r in replacement.pairs} == new_pairs,
                f'{name}: incomplete replacement inventory')
        require(replacement.status == 'CONFIGURATION_REJECTED', f'{name}: replacement clearance granted')
        require(replacement.description_sha256 == data['kinematics_sha256']
                and replacement.properties_sha256 == scene.properties_sha256,
                f'{name}: replacement authority binding')
        original = {r.pair: r for r in results if not set(r.pair) & {'holder', 'pen'}}
        for r in replacement.pairs:
            if r.pair in original:
                require((r.status, r.lower_bound_m, r.method) ==
                        (original[r.pair].status, original[r.pair].lower_bound_m, 'UNCHANGED_B2'),
                        f'{name}: retained pair changed: {r.pair}')
        replacement_total += len(replacement.pairs)
        print(f'REPLACEMENT INVENTORY {name}: {len(new_ids)} logical proxies / {len(new_pairs)} pairs; rejected')
        counts = Counter(r.status for r in results)
        require(set(counts) <= {CLEAR, UNKNOWN, OVERLAP} and counts[CLEAR] < len(expected),
                f'{name}: invalid or unexpectedly clear zero configuration')
        print(f'PAIR INVENTORY {name}: {len(ids)} proxies / {len(results)} pairs; {dict(counts)}')
        total += len(results)
    require(total == 15760, 'aggregate pair inventory mismatch')
    print(f'INVENTORY PASS: {len(configs)} configurations / {total} unordered assessments')
    require(replacement_total == 18370, 'replacement pair inventory mismatch')
    print(f'REPLACEMENT PASS: {replacement_total} logical assessments; retained B2 pairs unchanged; 10 backing witnesses')


def check_art_and_collision(mech, art):
    name = 'small-landscape-90.kinematics.json'
    scene = load_scene(ROOT, mech, name)
    canvas = load_canvas(ROOT, mech, name)
    manifest = json.loads((art / 'manifest.json').read_bytes())
    entry = next(c for c in manifest['cases'] if c['case'] == 'small-landscape-raster')
    plan = json.loads((art / entry['plan']['path']).read_bytes())
    stroke = next(s for s in plan['strokes'] if s['stroke_id'] == 'stroke-000001')
    expected = tuple((p['u_m'], p['v_m']) for p in stroke['points'])
    intent = load_review_stroke(ROOT, art, canvas, entry['case'], stroke['stroke_id'])
    require(intent.plan_id == plan['plan_id'] and intent.points == expected, 'ordered stroke binding')
    path = targets(canvas, intent.points)
    positions = [(canvas.pose.inverse() @ t.pose).p for t in path if t.phase == 'contact']
    cursor = 0
    for u, v in expected:
        while cursor < len(positions) and dist(positions[cursor], (u, v, 0.)) > 1e-12:
            cursor += 1
        require(cursor < len(positions), 'missing or reordered vertex')
        cursor += 1
    require(cursor == len(positions), 'unexpected terminal contact vertex')
    result = assess(canvas, path, (0., -.65, .65), reference=ZERO)
    require(result.status == 'OFFLINE_SAMPLED_ONLY' and result.selected is not None,
            'sampled ART-01 evidence boundary')
    for sample in result.selected.samples:
        frames = forward(scene.model, sample.coordinates)
        require('tool_tip' not in frames and 'nominal_tool_tip' in frames, 'nominal frame boundary')
        require(dist(frames['nominal_tool_tip'].p, sample.target.pose.p) <= 3e-9,
                'nominal target mismatch')
    print(f'ART BINDING PASS: {len(expected)} ordered vertices; OFFLINE_SAMPLED_ONLY')
    # Separate, documented small nominal stroke; never a measured contact observation.
    nominal = assess(canvas, targets(canvas, ((-.05, 0.), (.05, 0.))), (0.,), reference=ZERO)
    require(nominal.selected is not None, 'expected nominal diagnostic sample')
    q = [s.coordinates for s in nominal.selected.samples if s.target.phase == 'contact']
    require(len(q) == 11, 'nominal diagnostic contact target count')
    pairs = screen_segment(scene, q[0], q[1])
    expected_pairs = set(combinations(sorted(p.id for p in scene.proxies), 2))
    require(len(pairs) == len(expected_pairs) and {r.pair for r in pairs} == expected_pairs,
            'incomplete segment pair inventory')
    counts = Counter(r.status for r in pairs)
    require(counts == {SWEEP: 294, 'SAMPLE_REJECTED': 31}, 'accepted segment classification')
    index = {r.pair: r for r in pairs}
    require(index['pedestal_transition', 'upper_arm'].sample.status == OVERLAP,
            'positive intersection witness lost')
    for pair in (('forearm', 'wig'), ('panel_backing', 'pen')):
        require(index[pair].status == 'SAMPLE_REJECTED', f'{pair}: clearance incorrectly granted')
    print(f'SEGMENT PASS: {dict(counts)}; NO CLEARANCE APPROVAL')
    policy = review_segment(ROOT, mech, name, q[0], q[1])
    require(policy.pairs == pairs and policy.status == 'SEGMENT_REJECTED', 'policy sweep evidence changed')
    minima = [float('inf')] * 4
    require(len(nominal.selected.samples) == 21, 'original stroke sample count')
    for sample in nominal.selected.samples:
        coordinates = sample.coordinates
        frames = forward(scene.model, coordinates)
        direction = add(mv(frames['upper_arm'].r, (-1., 0., 0.)), mv(frames['forearm'].r, (1., 0., 0.)))
        points = (scene.placed(coordinates)['pedestal_transition'].pose.p,
                  (frames['upper_arm'] @ Pose((.3, 0., 0.))).p,
                  (frames['forearm'] @ Pose((.25, 0., 0.))).p,
                  add(frames['forearm'].p, scale(direction, .15/hypot(*direction))))
        for i, (pair, point) in enumerate(zip((('pedestal_transition', 'upper_arm'), ('pedestal', 'upper_arm'),
                                             ('forearm', 'wig'), ('forearm', 'upper_arm')), points)):
            witness = check_world_witness(scene, coordinates, pair, point)
            expected = OVERLAP if i == 0 else UNKNOWN
            require(witness.strict_common_interior and witness.original.status == expected,
                    f'original stroke witness or B2 classification lost: {pair}')
            minima[i] = min(minima[i], *witness.interior_margins_m)
    require(all(abs(a-b) <= 1e-9 for a, b in zip(minima, (.06077832245653747, .04320006578014263,
                                                          .03410300925925913, .019024652167108178))),
            'original witness minimum changed')
    print(f'WITNESS PASS: 84 strict interior witnesses, original B2 statuses preserved; minima m: {minima}')
    return scene.model


def check_synthetic_sweeps(model):
    def scenario(offset):
        return Scene(model, (Proxy('moving', 'rail_carriage', ZERO[:3], 'sphere', (.1,)),
                             Proxy('fixed', 'rail_base', offset, 'sphere', (.1,))), 'synthetic')

    start, end = (-1., *ZERO[1:]), (1., *ZERO[1:])
    pair = ('fixed', 'moving')
    crossing = scenario((0., 0., .15))
    require(all(screen_configuration(crossing, q)[0].status == CLEAR for q in (start, end)),
            'synthetic endpoints should be clear')
    witness = screen_interval(crossing, pair, start, end)
    require(witness.status == 'SAMPLE_REJECTED' and witness.sample.status == OVERLAP,
            'interior positive intersection must reject sweep')
    uncertain = scenario((.25, 0., .15))
    exhausted = screen_interval(uncertain, pair, start, end, max_depth=0)
    require(exhausted.status == 'SWEEP_UNCERTIFIED' and exhausted.sample.status == CLEAR,
            'exhausted bound must not grant sweep clearance')
    print('SYNTHETIC SWEEP PASS: interior intersection and unresolved bound rejected')



def check_tool_transforms(mech, artifacts):
    name = 'small-landscape-90.kinematics.json'
    scene = load_tool_scene(ROOT, mech, name, artifacts)
    canvas = load_canvas(ROOT, mech, name)
    nominal = assess(canvas, targets(canvas, ((-.05, 0.), (.05, 0.))), (0.,), reference=ZERO)
    require(nominal.selected is not None, 'nominal diagnostic unavailable')
    sample = next(s for s in nominal.selected.samples if s.target.phase == 'contact')
    original = scene.placed((*sample.coordinates, 0.))
    for delta in (0., .003, .006):
        q = (*sample.coordinates, delta)
        frames = scene.frames(q)
        require('tool_tip' not in frames, 'modeled TCP must not be measured tool_tip')
        require(dist((frames['nominal_tool_tip'].inverse() @ frames['actual_tcp']).p, (-delta, 0., 0.)) < 1e-12,
                'compression TCP offset')
        placed = scene.placed(q)
        for name_ in ('holder_core', 'holder_guide', 'coupling'):
            require(original[name_].pose == placed[name_].pose, 'stationary component moved')
        for name_ in ('pen_body', 'pen_nib'):
            require(dist((original[name_].pose.inverse() @ placed[name_].pose).p, (-delta, 0., 0.)) < 1e-12,
                    'slider displacement')
        guide, nib = placed['holder_guide'], placed['pen_nib']
        require(not guide.contains((guide.pose @ Pose((.125, 0., 0.))).p)
                and guide.contains((guide.pose @ Pose((.125, .02, 0.))).p), 'annular bore lost')
        require(nib.contains((nib.pose @ Pose((.0475, .001, 0.))).p)
                and not nib.contains((nib.pose @ Pose((.0475, .002, 0.))).p), 'cone taper lost')
        solution = inverse_actual_tcp(scene, sample.target.pose, 0., delta, sample.coordinates)
        require(bool(solution.solutions), 'compensated IK unavailable')
        report = review_tool_configuration(ROOT, mech, name, artifacts,
                                           (*solution.solutions[0].coordinates, delta), phase='contact')
        require(dist(report.actual_tcp.p, sample.target.pose.p) < 1e-9
                and report.status == 'CONFIGURATION_REJECTED', 'compensation or rejection mismatch')
    sweep = review_tool_segment(ROOT, mech, name, artifacts, (*ZERO, 0.), (*ZERO, .006))
    expected = set(combinations(sorted(scene.placed((*ZERO, 0.))), 2))
    require(len(sweep.pairs) == len(expected) and {r.pair for r in sweep.pairs} == expected
            and sweep.status == 'SEGMENT_REJECTED', 'eight-coordinate sweep inventory or rejection')
    indexed = {r.pair: r for r in sweep.pairs}
    require(indexed['holder_guide', 'pen_body'].status == 'SAMPLE_REJECTED'
            and indexed['holder_guide', 'pen_body'].travel_bound_m == .006
            and indexed['pen_body', 'pen_nib'].travel_bound_m == .012
            and indexed['coupling', 'holder_core'].travel_bound_m == 0., 'compression travel bound')
    print('TOOL GEOMETRY PASS: annular bore, tapered nib, modeled TCP, compensated IK, 378-pair rejected sweep')


# Independent review register; no imports of domain-private candidate derivation.
ASSEMBLY_PAIRS = {
    tuple(sorted(pair)) for pair in (
        ('pedestal_transition', 'shoulder_housing'), ('shoulder_housing', 'upper_arm'),
        ('upper_arm', 'elbow_housing'), ('elbow_housing', 'forearm'),
        ('forearm', 'wrist_housing'), ('wrist_housing', 'coupling'),
        ('post_left', 'trunnion_left'), ('post_right', 'trunnion_right'),
        ('panel_backing', 'clip_left_0'), ('panel_backing', 'clip_left_1'),
        ('panel_backing', 'clip_left_union'), ('panel_backing', 'clip_right_0'),
        ('panel_backing', 'clip_right_1'), ('panel_backing', 'clip_right_union'),
    )
}
BOUNDARY_PAIRS = {
    tuple(sorted(pair)) for pair in (
        ('rail_bed', 'carriage'), ('carriage', 'pedestal'),
        ('pedestal', 'pedestal_transition'), ('post_left', 'foot_left'),
        ('post_right', 'foot_right'), ('panel_backing', 'trunnion_left'),
        ('panel_backing', 'trunnion_right'),
    )
}
INTERFERENCE_PAIRS = {
    ('pedestal_transition', 'upper_arm'), ('pedestal', 'upper_arm'),
    ('forearm', 'upper_arm'), ('forearm', 'wig'), ('forearm', 'panel_backing'),
}


def check_mechanical_candidates(mech, artifacts, inputs):
    """Review-only: check authority separately from candidate output and raw pairs."""
    data = json.loads((inputs / 'COL-DEC-004-mechanical-bindings.json').read_bytes())
    ref = json.loads((inputs / 'INT-01C-COL-I02-signed-gap-reference.json').read_bytes())
    reference = {(r['configuration'], tuple(r['pair'])): r for r in ref['records']}
    require(len(reference) == len(ref['records']) == 350, 'boundary reference inventory')
    authority = {tuple(sorted(c['pair'])): c for c in data['candidates']}
    families = ASSEMBLY_PAIRS | BOUNDARY_PAIRS
    require(set(authority) == families and len(data['candidates']) == 21
            and not families & INTERFERENCE_PAIRS, 'candidate authority inventory')
    bound = {f['kinematics_file']: f for f in data['fixtures']}
    require(len(bound) == len(data['fixtures']) == 50
            and set(bound) == {p.name for p in mech.glob('*.kinematics.json')}, 'fixture binding inventory')
    counts = Counter()
    representation_counts = Counter()
    seen = set()
    seen_families = set()
    for name, f in sorted(bound.items()):
        cfg = name.removesuffix('.kinematics.json')
        kin_bytes = (mech / name).read_bytes()
        prop_name = name.replace('.kinematics.json', '.properties.json')
        prop_bytes = (mech / prop_name).read_bytes()
        kin, props = json.loads(kin_bytes), json.loads(prop_bytes)
        ids = {p['id']: p for p in props['collision_proxies']}
        expected = {pair for pair in families if set(pair) <= set(ids)}
        require(f['properties_file'] == prop_name
                and f['kinematics_sha256'] == sha256(kin_bytes).hexdigest()
                and f['properties_sha256'] == sha256(prop_bytes).hexdigest()
                and f['frame_edges'] == kin['joints']
                and f['configuration'] == kin['canvas_configuration'] == props['canvas_configuration']
                and f['proxy_count'] == len(ids) and f['pair_count'] == len(ids)*(len(ids)-1)//2
                and {tuple(sorted(p)) for p in f['applicable_candidate_pairs']} == expected
                and len(f['applicable_candidate_pairs']) == len(expected)
                and f['proxy_definitions'] == {i: ids[i] for pair in expected for i in pair},
                f'{cfg}: immutable mechanical binding mismatch')
        original = review_mechanical_configuration(ROOT, mech, name, inputs, ZERO, phase='park')
        replacement = review_mechanical_configuration(ROOT, mech, name, inputs, (*ZERO, .003),
                                                      phase='park', tool_artifacts=artifacts)
        require(original.original == review_configuration(ROOT, mech, name, ZERO, phase='park')
                and replacement.original == review_tool_configuration(ROOT, mech, name, artifacts,
                                                                      (*ZERO, .003), phase='park')
                and original.status == replacement.status == 'CONFIGURATION_REJECTED',
                f'{cfg}: original result changed')
        require(original.candidates_start == replacement.candidates_start
                and not original.candidates_end and original.interpolation is None,
                f'{cfg}: mechanical candidates changed under replacement')
        represented = review_representation_configuration(ROOT, mech, name, inputs, ZERO, phase='park')
        represented_tool = review_representation_configuration(ROOT, mech, name, inputs, (*ZERO, .003),
                                                               phase='park', tool_artifacts=artifacts)
        require(represented.original_review == original and represented_tool.original_review == replacement
                and represented.start == represented_tool.start and represented.status == represented_tool.status
                == 'CONFIGURATION_REJECTED' and not represented.end and not represented_tool.end,
                f'{cfg}: representation changed original review')
        require({r.pair for r in represented.start} == expected and len(represented.start) == len(expected),
                f'{cfg}: representation inventory mismatch')
        for row in represented.start:
            representation_counts[verify_row(f, row)] += 1
        indexed = {c.pair: c for c in original.candidates_start}
        require(set(indexed) == expected and len(indexed) == len(original.candidates_start),
                f'{cfg}: candidate inventory')
        seen_families.update(indexed)
        for pair, c in indexed.items():
            a = authority[pair]
            require(c.kind == a['classification'] and c.reference_frame == a['reference_frame']
                    and c.nominal_set == a['permitted_set'] and c.relationship == a['relative_relationship']
                    and c.candidate_disposition == 'CANDIDATE_UNRESOLVED'
                    and not c.nominal_contained and original.candidate(pair[::-1]) == c,
                    f'{cfg}/{pair}: review authority or disposition')
            if pair in ASSEMBLY_PAIRS:
                require(c.kind == 'assembly_overlap_candidate' and c.topology == 'VOLUMETRIC_OVERLAP'
                        and c.boundary_gap_m is None and c.status == 'SOURCE_OVERLAP_SET_DERIVED_REVIEW_ONLY',
                        f'{cfg}/{pair}: overlap diagnostic')
                counts['assembly'] += 1
            else:
                key = (cfg, pair)
                r = reference[key]
                seen.add(key)
                gap = Fraction(c.boundary_gap_m)
                sign = 'positive_gap' if gap > 0 else 'negative_gap' if gap < 0 else 'coincident'
                topology = 'DISJOINT' if gap > 0 else 'VOLUMETRIC_OVERLAP' if gap < 0 else 'BOUNDARY_CONTACT'
                require(c.kind == 'bounded_interface_contact_candidate'
                        and gap == Fraction(r['signed_gap_m_exact']) and c.topology == topology
                        and sign == r['represented_axial_relation']
                        and r['kinematics_sha256'] == f['kinematics_sha256']
                        and r['properties_sha256'] == f['properties_sha256']
                        and r['policy_disposition'] == 'REVIEW_ONLY_UNRESOLVED',
                        f'{cfg}/{pair}: exact boundary representation mismatch')
                counts[sign] += 1
        counts['original_pairs'] += len(original.original.pairs)
        counts['replacement_pairs'] += len(replacement.original.pairs)
    require(seen == set(reference) and seen_families == families
            and counts == {'assembly': 580, 'coincident': 210, 'positive_gap': 70, 'negative_gap': 70,
                           'original_pairs': 15760, 'replacement_pairs': 18370}, 'candidate population mismatch')
    require(representation_counts == {'assembly': 580, 'coincident': 210, 'positive': 70, 'negative': 70},
            'R1 representation counts')
    print(f'REPRESENTATION PASS: {dict(representation_counts)}; all review only')
    print(f'MECHANICAL CANDIDATE PASS: 21 families / 930 unresolved instances; {dict(counts)}')
    # Independent endpoint/interior comparison for representative miniature and full inventories.
    for name in ('miniature-landscape-30.kinematics.json', 'small-landscape-90.kinematics.json'):
        scene = load_scene(ROOT, mech, name)
        lo = tuple(e.limits[0] for e in scene.model.moving)
        hi = tuple(e.limits[1] for e in scene.model.moving)
        mid = tuple((a+b)/2 for a, b in zip(lo, hi))
        sweep = review_mechanical_segment(ROOT, mech, name, inputs, lo, hi, max_depth=0)
        middle = review_mechanical_configuration(ROOT, mech, name, inputs, mid, phase='transit')
        require(sweep.original == review_segment(ROOT, mech, name, lo, hi, max_depth=0)
                and sweep.status == 'SEGMENT_REJECTED'
                and sweep.interpolation == 'FIXED_FIXTURE_AFFINE_COORDINATES', 'fixed-fixture sweep changed')
        rep = review_representation_segment(ROOT, mech, name, inputs, lo, hi, max_depth=0)
        require(rep.original_review == sweep and rep.status == 'SEGMENT_REJECTED'
                and len(rep.swept_representation) == len(sweep.candidates_start)
                and all(v in {'SOURCE_REGION_ESTABLISHED_REVIEW_ONLY', 'SIGNED_RESIDUAL_CONFINED_REVIEW_ONLY'}
                        for _, v in rep.swept_representation), 'R1 affine representation')
        for rows, q in ((rep.start, lo), (rep.end, hi)):
            for row in rows:
                verify_row(bound[name], row, q[0])
        first = {c.pair: c for c in sweep.candidates_start}
        last = {c.pair: c for c in sweep.candidates_end}
        centre = {c.pair: c for c in middle.candidates_start}
        dispositions = dict(sweep.swept_candidate_dispositions)
        require(set(first) == set(last) == set(centre) == set(dispositions)
                and all(v == 'CANDIDATE_UNRESOLVED' for v in dispositions.values()), 'swept candidate disposition')
        rail = ('carriage', 'rail_bed')
        for pair in first:
            if pair != rail:
                require(first[pair] == last[pair] == centre[pair], 'fixed interface invariance')
            else:
                require(first[pair].boundary_gap_m == last[pair].boundary_gap_m == centre[pair].boundary_gap_m == '0',
                        'rail boundary residual changed')
                for axis0, axis1, axism in zip(first[pair].axis_bounds, last[pair].axis_bounds,
                                               centre[pair].axis_bounds):
                    require(all((Fraction(a)+Fraction(b))/2 == Fraction(m)
                                for a, b, m in zip(axis0, axis1, axism)), 'rail affine midpoint')
    name = 'small-landscape-90.kinematics.json'
    compression = review_mechanical_segment(ROOT, mech, name, inputs, (*ZERO, 0.), (*ZERO, .006),
                                            max_depth=0, tool_artifacts=artifacts)
    require(compression.original == review_tool_segment(ROOT, mech, name, artifacts, (*ZERO, 0.), (*ZERO, .006),
                                                       max_depth=0)
            and compression.status == 'SEGMENT_REJECTED'
            and compression.candidates_start == compression.candidates_end
            and all(status == 'CANDIDATE_UNRESOLVED' for _, status in compression.swept_candidate_dispositions),
            'compression changed candidate applicability')
    canvas = load_canvas(ROOT, mech, name)
    stroke = assess(canvas, targets(canvas, ((-.05, 0.), (.05, 0.))), (0.,), reference=ZERO)
    require(stroke.selected is not None and len(stroke.selected.samples) == 21, 'stroke witness inventory')
    for sample in stroke.selected.samples:
        reviewed = review_mechanical_configuration(ROOT, mech, name, inputs, sample.coordinates,
                                                   phase=sample.target.phase)
        raw = {p.pair: p for p in reviewed.original.pairs}
        require(reviewed.original == review_configuration(ROOT, mech, name, sample.coordinates,
                                                           phase=sample.target.phase)
                and reviewed.status == 'CONFIGURATION_REJECTED'
                and not {c.pair for c in reviewed.candidates_start} & INTERFERENCE_PAIRS
                and all(raw[p].status != CLEAR for p in INTERFERENCE_PAIRS- {('forearm', 'panel_backing')}),
                'original interference rejection changed')
    print('MECHANICAL AFFINE PASS: miniature/full endpoints and midpoint, compression and stroke rejection; review only')


def main():
    mech = Path(os.environ['ROB_MECH_FIXTURES'])
    art = Path(os.environ['ROB_ART_FIXTURES'])
    artifacts = Path(os.environ['ROB_TOOL_ARTIFACTS'])
    check_inventory(mech, artifacts)
    check_synthetic_sweeps(check_art_and_collision(mech, art))
    check_tool_transforms(mech, artifacts)
    check_mechanical_candidates(mech, artifacts, Path(os.environ['ROB_MECH_POLICY_INPUTS']))
    check_tool_mating(ROOT, mech, artifacts)
    check_mass_reference(ROOT, mech, artifacts)
    check_nib_reference(ROOT, mech, artifacts, art, Path(os.environ['ROB_MECH_POLICY_INPUTS']))
    print('ROBOTICS COMPATIBILITY PASS: offline only; no collision exemptions or motion authority')


if __name__ == '__main__':
    main()
