"""Independent offline interface checks; no contact or motion authorization."""
from collections import Counter
from hashlib import sha256
from itertools import combinations
import json
from math import dist
import os
from pathlib import Path

from mr_robot_control.collision import (
    Proxy, Scene, load_scene, screen_configuration, screen_interval, screen_segment,
)
from mr_robot_control.kinematics import forward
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


def check_inventory(mech):
    total = 0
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
        counts = Counter(r.status for r in results)
        require(set(counts) <= {CLEAR, UNKNOWN, OVERLAP} and counts[CLEAR] < len(expected),
                f'{name}: invalid or unexpectedly clear zero configuration')
        print(f'PAIR INVENTORY {name}: {len(ids)} proxies / {len(results)} pairs; {dict(counts)}')
        total += len(results)
    require(total == 15760, 'aggregate pair inventory mismatch')
    print(f'INVENTORY PASS: {len(configs)} configurations / {total} unordered assessments')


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


def main():
    mech = Path(os.environ['ROB_MECH_FIXTURES'])
    art = Path(os.environ['ROB_ART_FIXTURES'])
    check_inventory(mech)
    check_synthetic_sweeps(check_art_and_collision(mech, art))
    print('ROBOTICS COMPATIBILITY PASS: offline only; no collision exemptions or motion authority')


if __name__ == '__main__':
    main()
