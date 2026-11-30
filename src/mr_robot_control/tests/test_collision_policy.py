"""Policy diagnostics cannot authorize exclusions; independently supplied witnesses persist."""
from collections import Counter
from itertools import combinations
from math import hypot, pi, radians
import os
from pathlib import Path

import pytest

from mr_robot_control.collision import Proxy, Scene, load_scene, screen_configuration, screen_segment
from mr_robot_control.collision_policy import (
    CANONICAL, SYNTHETIC, SyntheticRule, check_world_witness, review_configuration,
    review_segment, review_synthetic_configuration, review_synthetic_segment,
)
from mr_robot_control.kinematics import forward
from mr_robot_control.path_feasibility import assess, load_canvas, targets
from mr_robot_control.transforms import Pose, add, mv, scale, sub

ROOT = Path(__file__).resolve().parents[3]
NAME = 'small-landscape-90.kinematics.json'
ZERO = (0.,)*7


@pytest.fixture(scope='session')
def fixtures():
    return Path(os.environ['ROB_MECH_FIXTURES'])


@pytest.fixture(scope='session')
def scene(fixtures):
    return load_scene(ROOT, fixtures, NAME)


@pytest.fixture(scope='session')
def stroke(fixtures):
    canvas = load_canvas(ROOT, fixtures, NAME)
    attempt = assess(canvas, targets(canvas, ((-.05, 0.), (.05, 0.))),
                     (0.,), reference=ZERO).selected
    assert attempt is not None and len(attempt.samples) == 21
    return attempt.samples


def synthetic(scene, gap):
    return Scene(scene.model, (
        Proxy('fixture_a', 'world', (0.,)*3, 'box', (.1,)*3),
        Proxy('fixture_b', 'world', (.2+gap, 0., 0.), 'box', (.1,)*3),
        Proxy('fixture_obstacle', 'world', (2., 0., 0.), 'sphere', (.1,)),
    ), 'synthetic')


@pytest.mark.parametrize('preset', ['miniature', 'small', 'standard', 'large', 'masterwork'])
@pytest.mark.parametrize('orientation', ['landscape', 'portrait'])
@pytest.mark.parametrize('tilt', [0, 30, 45, 60, 90])
def test_canonical_complete_policy(fixtures, preset, orientation, tilt):
    name = f'{preset}-{orientation}-{tilt:02d}.kinematics.json'
    sc = load_scene(ROOT, fixtures, name)
    report = review_configuration(ROOT, fixtures, name, ZERO, phase='park')
    assert report.provenance == CANONICAL
    assert report.description_sha256 == sc.model.description_sha256
    assert report.properties_sha256 == sc.properties_sha256
    assert report.pairs == screen_configuration(sc, ZERO)
    assert len(report.pairs) == (276 if preset == 'miniature' else 325)
    assert not report.synthetic_matches
    assert report.status == 'CONFIGURATION_REJECTED'
    assert ('pedestal', 'pedestal_transition') in report.same_frame_blockers


@pytest.mark.parametrize('gap,phase,expected,aggregate', [
    (0., 'contact', 'SYNTHETIC_MATCH_ONLY', 'CONFIGURATION_REJECTED'),
    (.005, 'contact', 'SYNTHETIC_MATCH_ONLY', 'CONFIGURATION_REJECTED'),
    (0., 'approach', 'PHASE_MISMATCH', 'CONFIGURATION_REJECTED'),
    (0., 'retract', 'PHASE_MISMATCH', 'CONFIGURATION_REJECTED'),
    (-.15, 'contact', 'INTERSECTION_RETAINED', 'CONFIGURATION_REJECTED'),
    (.02, 'contact', 'NO_CLEARANCE_FAILURE', 'ALL_PROXY_CLEARANCES_ESTABLISHED'),
])
def test_synthetic_rules_never_override(scene, gap, phase, expected, aggregate):
    sc = synthetic(scene, gap)
    rule = SyntheticRule('fixture-rule', ('fixture_b', 'fixture_a'), 'contact')
    r = review_synthetic_configuration(sc, ZERO, phase=phase, rules=(rule,))
    assert r.provenance == SYNTHETIC and r.status == aggregate
    assert r.pairs == screen_configuration(sc, ZERO) and len(r.pairs) == 3
    assert r.synthetic_matches[0].status == expected


@pytest.mark.parametrize('rules', [
    (SyntheticRule('r', ('fixture_a', 'absent'), 'contact'),),
    (SyntheticRule('r', ('fixture_a', 'fixture_b'), 'contact'),)*2,
    (SyntheticRule('r', ('fixture_a', 'fixture_b'), 'contact'),
     SyntheticRule('s', ('fixture_b', 'fixture_a'), 'contact')),
    (SyntheticRule('r', ('fixture_a', 'fixture_b'), 'contact'),
     SyntheticRule('r', ('fixture_a', 'fixture_b'), 'approach')),
    ('not a rule',),
])
def test_reject_bad_synthetic_rules(scene, rules):
    with pytest.raises(ValueError):
        review_synthetic_configuration(synthetic(scene, 0.), ZERO, phase='contact', rules=rules)


@pytest.mark.parametrize('rule_id,pair,phase', [('', ('a', 'b'), 'contact'),
    ('r', ('a', 'a'), 'contact'), ('r', ('a',), 'contact'),
    ('r', ('a', 'b'), 'runtime'), ('r', ('', 'b'), 'contact'),
    ('r', ('a', 2), 'contact'), ('r', ['a', 'b'], 'contact')])
def test_bad_rule(rule_id, pair, phase):
    with pytest.raises(ValueError):
        SyntheticRule(rule_id, pair, phase)


def test_canonical_no_rule_input(fixtures):
    with pytest.raises(TypeError):
        review_configuration(ROOT, fixtures, NAME, ZERO, phase='contact', rules=())


def test_bad_phase_and_empty_inventory(scene):
    with pytest.raises(ValueError):
        review_synthetic_configuration(scene, ZERO, phase='invalid')
    one = Scene(scene.model, (scene.proxies[0],), 'synthetic')
    with pytest.raises(ValueError):
        review_synthetic_configuration(one, ZERO, phase='park')
    with pytest.raises(ValueError):
        review_synthetic_segment(one, ZERO, ZERO)


def test_incomplete_inventory_rejected(scene, monkeypatch):
    from mr_robot_control import collision_policy as policy
    monkeypatch.setattr(policy, 'screen_configuration', lambda *_: ())
    with pytest.raises(ValueError, match='incomplete'):
        review_synthetic_configuration(scene, ZERO, phase='park')
    monkeypatch.setattr(policy, 'screen_segment', lambda *_, **__: ())
    with pytest.raises(ValueError, match='incomplete'):
        review_synthetic_segment(scene, ZERO, ZERO)


def test_segment_complete(fixtures, scene, stroke):
    start, end = stroke[5].coordinates, stroke[6].coordinates
    r = review_segment(ROOT, fixtures, NAME, start, end)
    assert r.provenance == CANONICAL and r.status == 'SEGMENT_REJECTED'
    assert r.pairs == screen_segment(scene, start, end)
    assert Counter(p.status for p in r.pairs) == {
        'PROXY_SWEEP_ESTABLISHED': 294, 'SAMPLE_REJECTED': 31}


def test_synthetic_segment(scene):
    clear = synthetic(scene, .02)
    assert review_synthetic_segment(clear, ZERO, ZERO).status == 'ALL_PROXY_SWEEPS_ESTABLISHED'
    sc = Scene(scene.model, (
        Proxy('moving', 'rail_carriage', (0.,)*3, 'sphere', (.1,)),
        Proxy('fixed', 'rail_base', (0., 0., .15), 'sphere', (.1,)),
    ), 'synthetic')
    r = review_synthetic_segment(sc, (-1., *ZERO[1:]), (1., *ZERO[1:]))
    assert r.status == 'SEGMENT_REJECTED'
    assert r.pairs[0].interval == (.5, .5)


@pytest.mark.parametrize('q,pair,witness,min_margin', [
    ((0., 0., -pi/6, 0., 0., 0., 0.), ('pedestal_transition', 'upper_arm'),
     (5.6, 4.194115427318801, 1.06), .044),
    ((0., 0., 0., pi/2, 0., 0., 0.), ('forearm', 'wig'),
     (5.6, 3., 1.415), .089),
    ((0., 0., 0., radians(165), 0., 0., 0.), ('upper_arm', 'forearm'),
     (5.6, 3.2, 1.15), .038),
])
def test_role02_independent_witnesses(scene, q, pair, witness, min_margin):
    r = check_world_witness(scene, q, pair, witness)
    assert r.strict_common_interior and min(r.interior_margins_m) > min_margin
    assert r.original.status != 'PROXY_CLEARANCE_ESTABLISHED'
    placed = scene.placed(q)
    assert all(placed[p].strictly_contains(witness) for p in pair)
    if 'pedestal_transition' in pair:
        housing = placed['shoulder_housing']
        assert hypot(*sub(witness, housing.pose.p)) > housing.proxy.dimensions[0] + 1e-10
    if set(pair) == {'upper_arm', 'forearm'}:
        housing = placed['elbow_housing']
        assert hypot(*sub(witness, housing.pose.p)) > housing.proxy.dimensions[0] + 1e-10


@pytest.mark.parametrize('sample_index', range(21))
def test_role02_stroke_witnesses(scene, stroke, sample_index):
    q = stroke[sample_index].coordinates
    frames = forward(scene.model, q)
    # Elbow-centered interior bisector of the two cylinder centerline rays.
    elbow = frames['forearm'].p
    u = mv(frames['upper_arm'].r, (-1., 0., 0.))
    v = mv(frames['forearm'].r, (1., 0., 0.))
    direction = add(u, v)
    bisector = add(elbow, scale(direction, .15/hypot(*direction)))
    evidence = (
        (('pedestal', 'upper_arm'), (frames['upper_arm'] @ Pose((.3, 0., 0.))).p, .0432),
        (('forearm', 'wig'), (frames['forearm'] @ Pose((.25, 0., 0.))).p, .034103),
        (('upper_arm', 'forearm'), bisector, .019024),
    )
    for pair, point, lower in evidence:
        r = check_world_witness(scene, q, pair, point)
        assert r.strict_common_interior and min(r.interior_margins_m) >= lower
        assert r.original.status != 'PROXY_CLEARANCE_ESTABLISHED'
    housing = scene.placed(q)['elbow_housing']
    assert hypot(*sub(bisector, housing.pose.p)) > housing.proxy.dimensions[0] + 1e-10


@pytest.mark.parametrize('preset', ['miniature', 'small', 'standard', 'large', 'masterwork'])
@pytest.mark.parametrize('orientation', ['portrait', 'landscape'])
def test_backing_zero_witness(fixtures, preset, orientation):
    sc = load_scene(ROOT, fixtures, f'{preset}-{orientation}-30.kinematics.json')
    r = check_world_witness(sc, ZERO, ('forearm', 'panel_backing'),
                            (5.6, 2.63, 1.1903589838486226))
    assert r.strict_common_interior and min(r.interior_margins_m) >= .0399999999
    assert r.original.status == 'INTERSECTION_WITNESS'


def test_invariant_pedestal_boundary(scene):
    # Same-frame box faces coincide at base-local Z=.6. This point lies on
    # both boundaries independently of the seven generalized coordinates.
    pair = ('pedestal', 'pedestal_transition')
    for q in (ZERO, (.65, .4, -.5, .6, -.7, .8, -.9)):
        frames = forward(scene.model, q)
        point = (frames['base_link'] @ Pose((0., 0., .6))).p
        r = check_world_witness(scene, q, pair, point)
        assert not r.strict_common_interior
        assert r.interior_margins_m == pytest.approx((0., 0.), abs=1e-12)
        assert r.original.status == 'CLEARANCE_UNCERTIFIED'


def test_witness_rejects_bad_input(scene):
    with pytest.raises(ValueError):
        check_world_witness(scene, ZERO, ('absent', 'wig'), (0.,)*3)
    with pytest.raises(ValueError):
        check_world_witness(scene, ZERO, ('forearm', 'wig'), (float('nan'), 0., 0.))


def test_synthetic_canonical_ids_do_not_authorize(scene):
    rule = SyntheticRule('fixture', ('pedestal', 'pedestal_transition'), 'park')
    r = review_synthetic_configuration(scene, ZERO, phase='park', rules=(rule,))
    assert r.provenance == SYNTHETIC and r.status == 'CONFIGURATION_REJECTED'
    assert r.synthetic_matches[0].status == 'SYNTHETIC_MATCH_ONLY'
    assert {p.pair for p in r.pairs} == {
        tuple(sorted((a.id, b.id))) for a, b in combinations(scene.proxies, 2)}


def test_duplicate_inventory_rejected(scene, monkeypatch):
    from mr_robot_control import collision_policy as policy
    sc = synthetic(scene, .02)
    results = screen_configuration(sc, ZERO)
    monkeypatch.setattr(policy, 'screen_configuration', lambda *_: (results[0],)*3)
    with pytest.raises(ValueError, match='incomplete'):
        review_synthetic_configuration(sc, ZERO, phase='park')


def test_canonical_reloads_properties(fixtures, tmp_path):
    from shutil import copyfile
    for name in ('SHA256SUMS', NAME, NAME.replace('kinematics', 'properties')):
        copyfile(fixtures / name, tmp_path / name)
    p = tmp_path / NAME.replace('kinematics', 'properties')
    p.write_bytes(p.read_bytes()+b' ')
    with pytest.raises(ValueError, match='properties bytes'):
        review_configuration(ROOT, tmp_path, NAME, ZERO, phase='park')
    with pytest.raises(ValueError, match='properties bytes'):
        review_segment(ROOT, tmp_path, NAME, ZERO, ZERO)
