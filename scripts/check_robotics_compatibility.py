"""Independent offline interface checks; no contact or motion authorization."""
from collections import Counter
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
from mr_robot_control.kinematics import forward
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


def main():
    mech = Path(os.environ['ROB_MECH_FIXTURES'])
    art = Path(os.environ['ROB_ART_FIXTURES'])
    artifacts = Path(os.environ['ROB_TOOL_ARTIFACTS'])
    check_inventory(mech, artifacts)
    check_synthetic_sweeps(check_art_and_collision(mech, art))
    check_tool_transforms(mech, artifacts)
    print('ROBOTICS COMPATIBILITY PASS: offline only; no collision exemptions or motion authority')


if __name__ == '__main__':
    main()
