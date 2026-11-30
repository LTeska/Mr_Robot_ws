"""Exact TOOL-01B geometry, deflection and all-pair negative evidence."""
from collections import Counter
from itertools import product
from math import cos, radians, sin
import os
from pathlib import Path
import shutil

import pytest

from mr_robot_control.collision import GUARD_M, Placed, Proxy, screen_configuration
from mr_robot_control.path_feasibility import assess, load_canvas, targets
from mr_robot_control.tool_geometry import (
    TOOL_HASH, TOOL_IDS, ToolPlaced, inverse_actual_tcp, load_tool_scene,
    review_tool_configuration, review_tool_segment, _screen,
)
from mr_robot_control.transforms import Pose, mv, rotation, scale

ROOT = Path(__file__).resolve().parents[3]
NAME = 'small-landscape-90.kinematics.json'
ZERO = (0.,)*7


@pytest.fixture(scope='session')
def fixtures():
    return Path(os.environ['ROB_MECH_FIXTURES'])


@pytest.fixture(scope='session')
def artifacts():
    return Path(os.environ['ROB_TOOL_ARTIFACTS'])


@pytest.fixture(scope='session')
def scene(fixtures, artifacts):
    return load_tool_scene(ROOT, fixtures, NAME, artifacts)


@pytest.fixture(scope='session')
def stroke(fixtures):
    canvas = load_canvas(ROOT, fixtures, NAME)
    result = assess(canvas, targets(canvas, ((-.05, 0.), (.05, 0.))), (0.,), reference=ZERO)
    assert result.selected is not None
    return result.selected.samples


@pytest.mark.parametrize('preset,orientation,tilt', list(product(
    ('miniature', 'small', 'standard', 'large', 'masterwork'), ('landscape', 'portrait'), (0, 30, 45, 60, 90))))
def test_inventory(fixtures, artifacts, preset, orientation, tilt):
    name = f'{preset}-{orientation}-{tilt:02d}.kinematics.json'
    sc = load_tool_scene(ROOT, fixtures, name, artifacts)
    result = review_tool_configuration(ROOT, fixtures, name, artifacts, (*ZERO, .003), phase='park')
    assert result.tool_sha256 == TOOL_HASH
    placed = sc.placed((*ZERO, .003))
    old = {p.id for p in sc.mechanical.proxies}
    assert set(placed) == old - {'holder', 'pen'} | set(TOOL_IDS)
    assert len(placed) == (26 if preset == 'miniature' else 28)
    assert len(result.pairs) == (325 if preset == 'miniature' else 378)
    assert result.status == 'CONFIGURATION_REJECTED'
    old_pairs = {p.pair: p for p in screen_configuration(sc.mechanical, ZERO)
                 if not set(p.pair) & {'holder', 'pen'}}
    for pair in result.pairs:
        if pair.pair in old_pairs:
            original = old_pairs[pair.pair]
            assert (pair.status, pair.lower_bound_m) == (original.status, original.lower_bound_m)
            assert pair.method == 'UNCHANGED_B2'


@pytest.mark.parametrize('compression', [0., .003, .006])
def test_tcp_and_frames(scene, compression):
    q = (0.1, .2, .3, -.4, .5, .6, -.7, compression)
    f = scene.frames(q)
    local = f['wrist_center'].inverse() @ f['actual_tcp']
    assert local.p == pytest.approx((.320-compression, 0., 0.), abs=1e-12)
    nominal = f['nominal_tool_tip'].inverse() @ f['actual_tcp']
    assert nominal.p == pytest.approx((-compression, 0., 0.), abs=1e-12)
    unloaded = scene.placed((*q[:7], 0.))
    deflected = scene.placed(q)
    for name in ('holder_core', 'holder_guide', 'coupling'):
        assert unloaded[name].pose == deflected[name].pose
    for name in ('pen_body', 'pen_nib'):
        p = unloaded[name].pose.inverse() @ deflected[name].pose
        assert p.p == pytest.approx((-compression, 0., 0.), abs=1e-12)


@pytest.mark.parametrize('delta', [-1e-6, .006001, float('nan'), float('inf'), True, '0'])
def test_invalid_compression(scene, delta):
    with pytest.raises(ValueError):
        scene.frames((*ZERO, delta))
    with pytest.raises(ValueError):
        inverse_actual_tcp(scene, Pose(), 0., delta)


@pytest.mark.parametrize('filename', ['pen-v1.json', 'pen-v1-definition.json'])
def test_mutated_artifact(fixtures, artifacts, tmp_path, filename):
    for name in ('pen-v1.json', 'pen-v1-definition.json'):
        shutil.copyfile(artifacts/name, tmp_path/name)
    p = tmp_path/filename
    p.write_bytes(p.read_bytes()+b' ')
    with pytest.raises(ValueError, match='STALE_REVISION'):
        load_tool_scene(ROOT, fixtures, NAME, tmp_path)


def test_annular_bore_and_cone(scene):
    guide, nib = (next(p for p in scene.components if p.id == name)
                  for name in ('holder_guide', 'pen_nib'))
    guide, nib = ToolPlaced(guide, Pose()), ToolPlaced(nib, Pose())
    assert not guide.contains((.125, 0., 0.))
    assert not guide.contains((.125, .009, 0.))
    assert guide.contains((.125, .010, 0.))
    assert not guide.contains((.125, .0095, 0.))
    assert nib.contains((.0475, .001, 0.))
    assert not nib.contains((.0475, .002, 0.))
    assert not nib.contains((.055, 0., 0.))
    assert nib.support((1., 0., 0.)) == pytest.approx(.055)
    assert nib.support((-1., 0., 0.)) == pytest.approx(-.040)
    assert nib.support((0., 1., 0.)) == pytest.approx(.003)


@pytest.mark.parametrize('delta', [0., .003, .006])
def test_guide_fit_and_guard(fixtures, artifacts, delta):
    review = review_tool_configuration(ROOT, fixtures, NAME, artifacts, (*ZERO, delta), phase='park')
    indexed = {p.pair: p for p in review.pairs}
    guide = indexed[('holder_guide', 'pen_body')]
    assert guide.lower_bound_m == pytest.approx(.0005-GUARD_M)
    assert guide.status == 'CLEARANCE_UNCERTIFIED'
    assert guide.witness_world_m is None
    core = indexed[('holder_core', 'pen_body')]
    assert core.lower_bound_m == pytest.approx(.007-delta-GUARD_M, abs=1e-12)
    assert core.status == 'CLEARANCE_UNCERTIFIED'


@pytest.mark.parametrize('delta,angle', list(product([0., .003, .006], [0., 2.])))
def test_plane_support(scene, delta, angle):
    # Attachment pose chosen so the actual apex is at the world plane x=0.
    a = radians(angle)
    r = rotation((0., 1., 0.), a)
    att = Pose(scale(mv(r, (.185-delta, 0., 0.)), -1.), r)
    slider = att @ Pose((.130-delta, 0., 0.))
    for part in scene.components:
        placed = ToolPlaced(part, slider if part.moving else att)
        gap = -placed.pose.p[0]-placed.support((1., 0., 0.))
        expected = {'holder_core': (.065-delta)*cos(a)-.035*sin(a),
                    'holder_guide': (.055-delta)*cos(a)-.035*sin(a),
                    'pen_body': .015*cos(a)-.009*sin(a), 'pen_nib': 0.}[part.id]
        assert gap == pytest.approx(expected, abs=1e-12)


@pytest.mark.parametrize('delta', [0., .003, .006])
def test_compensated_stroke(fixtures, artifacts, scene, stroke, delta):
    ref = ZERO
    counts = Counter()
    for sample in stroke:
        result = inverse_actual_tcp(scene, sample.target.pose, 0., delta, ref)
        assert result.solutions
        ref = result.solutions[0].coordinates
        review = review_tool_configuration(ROOT, fixtures, NAME, artifacts, (*ref, delta), phase=sample.target.phase)
        assert review.actual_tcp.p == pytest.approx(sample.target.pose.p, abs=1e-9)
        for a, b in zip(review.actual_tcp.r, sample.target.pose.r):
            assert a == pytest.approx(b, abs=1e-9)
        assert review.status == 'CONFIGURATION_REJECTED'
        indexed = {p.pair: p for p in review.pairs}
        nib = indexed[('panel_backing', 'pen_nib')]
        counts[nib.status] += 1
        assert nib.witness_world_m is None
        assert all(indexed[tuple(sorted((part, 'panel_backing')))].status == 'PROXY_CLEARANCE_ESTABLISHED'
                   for part in ('holder_core', 'holder_guide', 'pen_body'))
    assert counts == {'PROXY_CLEARANCE_ESTABLISHED': 8, 'CLEARANCE_UNCERTIFIED': 13}


def test_compression_sweep(fixtures, artifacts, scene):
    a, b = (*ZERO, 0.), (*ZERO, .006)
    result = review_tool_segment(ROOT, fixtures, NAME, artifacts, a, b)
    assert result.status == 'SEGMENT_REJECTED'
    assert len(result.pairs) == 378
    indexed = {p.pair: p for p in result.pairs}
    assert indexed[('holder_guide', 'pen_body')].travel_bound_m == pytest.approx(.006)
    assert indexed[('pen_body', 'pen_nib')].travel_bound_m == pytest.approx(.012)
    assert indexed[('coupling', 'holder_core')].travel_bound_m == 0.
    assert indexed[('holder_guide', 'pen_body')].status == 'SAMPLE_REJECTED'
    assert scene.coefficients('pen_body')[-1] == 1.
    assert scene.coefficients('holder_core')[-1] == 0.


def test_primitive_witnesses(scene):
    guide, nib = (ToolPlaced(next(p for p in scene.components if p.id == name), Pose())
                  for name in ('holder_guide', 'pen_nib'))
    bore = Placed(Proxy('fixture', 'world', (0.,)*3, 'sphere', (.001,)), Pose((.125, 0., 0.)))
    material = Placed(bore.proxy, Pose((.125, .020, 0.)))
    assert _screen(guide, bore, 0.).status == 'CLEARANCE_UNCERTIFIED'
    result = _screen(guide, material, 0.)
    assert result.status == 'INTERSECTION_WITNESS'
    assert result.witness_world_m is not None
    assert guide.contains(result.witness_world_m) and material.strictly_contains(result.witness_world_m)
    material = Placed(bore.proxy, Pose((.0475, 0., 0.)))
    assert _screen(nib, material, 0.).status == 'INTERSECTION_WITNESS'
    distant = Placed(bore.proxy, Pose((.075, 0., 0.)))
    assert _screen(nib, distant, 0.).lower_bound_m == pytest.approx(.019-GUARD_M)
    assert _screen(nib, distant, 0.).status == 'PROXY_CLEARANCE_ESTABLISHED'


@pytest.mark.parametrize('delta', [0., .003, .006])
def test_fixed_joint_stroke(fixtures, artifacts, stroke, delta):
    contact = next(s for s in stroke if s.target.phase == 'contact')
    report = review_tool_configuration(ROOT, fixtures, NAME, artifacts,
                                       (*contact.coordinates, delta), phase='contact')
    canvas = load_canvas(ROOT, fixtures, NAME)
    apex = canvas.pose.inverse() @ report.actual_tcp
    assert apex.p == pytest.approx((-.05, 0., delta), abs=1e-9)
    assert report.status == 'CONFIGURATION_REJECTED'


def test_compensated_sweep(fixtures, artifacts, scene, stroke):
    samples = [s for s in stroke if s.target.phase == 'contact'][:2]
    start = samples[0].coordinates
    target = samples[1].target.pose
    end = inverse_actual_tcp(scene, target, 0., .006, start).solutions[0].coordinates
    result = review_tool_segment(ROOT, fixtures, NAME, artifacts, (*start, 0.), (*end, .006))
    assert len(result.pairs) == 378
    assert result.status == 'SEGMENT_REJECTED'
    indexed = {p.pair: p for p in result.pairs}
    assert indexed[('panel_backing', 'pen_nib')].status == 'SAMPLE_REJECTED'
    assert indexed[('panel_backing', 'pen_nib')].travel_bound_m >= .006
    assert indexed[('panel_backing', 'pen_nib')].interval == (0., 0.)
