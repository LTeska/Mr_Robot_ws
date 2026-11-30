"""Primitive geometry, provenance and conservative interval regressions."""
from collections import Counter
from itertools import combinations
from math import pi, sqrt
import os
from pathlib import Path
import shutil

import pytest

from mr_robot_control.collision import (
    Proxy, Placed, Scene, load_scene, screen_pair, screen_configuration,
    motion_coefficients, screen_interval, screen_segment,
)
from mr_robot_control.kinematics import forward
from mr_robot_control.transforms import Pose, rotation

ROOT = Path(__file__).resolve().parents[3]
ZERO_Q = (0.,)*7
CLEAR = 'PROXY_CLEARANCE_ESTABLISHED'
UNKNOWN = 'CLEARANCE_UNCERTIFIED'
OVERLAP = 'INTERSECTION_WITNESS'


@pytest.fixture(scope='session')
def fixtures():
    return Path(os.environ['ROB_MECH_FIXTURES'])


@pytest.fixture(scope='session')
def scene(fixtures):
    return load_scene(ROOT, fixtures, 'small-landscape-90.kinematics.json')


@pytest.mark.parametrize('tilt', [0, 30, 45, 60, 90])
@pytest.mark.parametrize('orientation', ['portrait', 'landscape'])
@pytest.mark.parametrize('preset', ['miniature', 'small', 'standard', 'large', 'masterwork'])
def test_inventory(fixtures, tilt, orientation, preset):
    s = load_scene(ROOT, fixtures, f'{preset}-{orientation}-{tilt:02d}.kinematics.json')
    assert len(s.proxies) == (24 if preset == 'miniature' else 26)
    results = screen_configuration(s, ZERO_Q)
    assert len(results) == len(s.proxies)*(len(s.proxies)-1)//2
    assert {r.pair for r in results} == {
        tuple(sorted((a.id, b.id))) for a, b in combinations(s.proxies, 2)}
    assert any(r.status != CLEAR for r in results)


def placed(name, shape, dims, pos=(0., 0., 0.), r=None):
    return Placed(Proxy(name, 'world', (0.,)*3, shape, dims),
                  Pose(pos) if r is None else Pose(pos, r))


@pytest.mark.parametrize('shape,dims,extent', [
    ('box', (.2, .1, .3), .2), ('sphere', (.2,), .2), ('cylinder_x', (.2, .1), .2)])
@pytest.mark.parametrize('other,odims,oextent', [
    ('box', (.15, .1, .1), .15), ('sphere', (.15,), .15),
    ('cylinder_x', (.15, .1), .15)])
@pytest.mark.parametrize('gap,expected', [(.02, CLEAR), (.005, UNKNOWN), (0., UNKNOWN)])
def test_axis_gap(shape, dims, extent, other, odims, oextent, gap, expected):
    a = placed('a', shape, dims)
    b = placed('b', other, odims, (extent+oextent+gap, 0., 0.))
    result = screen_pair(a, b)
    assert result.status == expected
    assert result.lower_bound_m == pytest.approx(gap, abs=2e-10, rel=0)
    assert screen_pair(b, a) == result


@pytest.mark.parametrize('shape,dims', [('box', (.2, .1, .3)), ('sphere', (.2,)),
                                        ('cylinder_x', (.2, .1))])
def test_center_witness(shape, dims):
    a = placed('a', shape, dims)
    b = placed('b', 'sphere', (.01,), (.01, 0., 0.))
    assert screen_pair(a, b).status == OVERLAP


def test_partial_sphere_overlap_and_tangency():
    a = placed('a', 'sphere', (.2,))
    b = placed('b', 'sphere', (.2,), (.3, 0., 0.))
    assert screen_pair(a, b).status == OVERLAP
    assert screen_pair(a, placed('b', 'sphere', (.2,), (.4, 0., 0.))).status == UNKNOWN


def test_rotated_cylinder_and_box():
    r = rotation((0., 0., 1.), pi/2)
    cyl = placed('a', 'cylinder_x', (.5, .1), r=r)
    box = placed('b', 'box', (.1, .2, .3), (.25, 0., 0.))
    assert cyl.support_radius((1., 0., 0.)) == pytest.approx(.1)
    assert cyl.support_radius((0., 1., 0.)) == pytest.approx(.5)
    assert cyl.support_radius((sqrt(.5), sqrt(.5), 0.)) == pytest.approx(.6*sqrt(.5))
    assert screen_pair(cyl, box).lower_bound_m == pytest.approx(.05, abs=2e-10)
    rotbox = placed('b', 'box', (.1, .2, .3), (.35, 0., 0.), r)
    assert screen_pair(cyl, rotbox).lower_bound_m == pytest.approx(.05, abs=2e-10)


def test_rotated_mixed_projection_is_lower_bound():
    # Two spheres: the center axis gives exact Euclidean surface distance.
    a = placed('a', 'sphere', (.1,))
    b = placed('b', 'sphere', (.2,), (.4, .4, .4))
    assert screen_pair(a, b).lower_bound_m == pytest.approx(sqrt(.48)-.3, abs=2e-10)


def rail_scene(scene, offset=(0., 0., .15)):
    return Scene(scene.model, (Proxy('moving', 'rail_carriage', (0.,)*3, 'sphere', (.1,)),
                               Proxy('fixed', 'rail_base', offset, 'sphere', (.1,))), 'mock')


def rail(s):
    return (s, *ZERO_Q[1:])


def test_midpoint_collision_with_clear_endpoints(scene):
    s = rail_scene(scene)
    pair = ('fixed', 'moving')
    assert screen_configuration(s, rail(-1))[0].status == CLEAR
    assert screen_configuration(s, rail(1))[0].status == CLEAR
    result = screen_interval(s, pair, rail(-1), rail(1))
    assert result.status == 'SAMPLE_REJECTED'
    assert result.interval == (.5, .5)
    assert result.sample.status == OVERLAP


def test_quarter_collision_requires_subdivision(scene):
    s = rail_scene(scene, (0., -.5, .15))
    result = screen_interval(s, ('fixed', 'moving'), rail(-1), rail(1))
    assert result.status == 'SAMPLE_REJECTED'
    assert result.interval == (.25, .25)
    assert result.sample.status == OVERLAP


def test_clear_sweep_requires_bound(scene):
    s = rail_scene(scene, (.25, 0., .15))
    args = (s, ('fixed', 'moving'), rail(-1), rail(1))
    r = screen_interval(*args, max_depth=0)
    assert r.status == 'SWEEP_UNCERTIFIED' and r.interval == (0., 1.)
    assert r.sample.status == CLEAR
    r = screen_interval(*args, max_depth=6)
    assert r.status == 'PROXY_SWEEP_ESTABLISHED' and r.evaluations > 3
    # Independent analytic oracle: minimum center distance = 0.25 m.
    assert .25-.2 > .01
    assert screen_segment(s, rail(-1), rail(1)) == (r,)


def test_rotational_midpoint_collision(scene):
    model = scene.model
    center = (.675, 0., 0.)
    world = (forward(model, ZERO_Q)['upper_arm'] @ Pose(center)).p
    s = Scene(model, (Proxy('moving', 'upper_arm', center, 'sphere', (.03,)),
                      Proxy('fixed', 'world', world, 'sphere', (.03,))), 'mock')
    start, end = (0., -.6, *ZERO_Q[2:]), (0., .6, *ZERO_Q[2:])
    assert screen_configuration(s, start)[0].status == CLEAR
    assert screen_configuration(s, end)[0].status == CLEAR
    r = screen_interval(s, ('fixed', 'moving'), start, end)
    assert r.status == 'SAMPLE_REJECTED' and r.interval == (.5, .5)
    assert r.sample.status == OVERLAP


def test_coefficients(scene):
    p = {p.id: p for p in scene.proxies}
    assert motion_coefficients(scene.model, p['rail_bed']) == ZERO_Q
    assert motion_coefficients(scene.model, p['carriage']) == (1., *ZERO_Q[1:])
    c = motion_coefficients(scene.model, p['upper_arm'])
    assert c[0] == 1. and c[1] >= 1.35 and c[2] >= 1.35 and c[3:] == (0.,)*4
    assert all(x > 0 for x in motion_coefficients(scene.model, p['pen']))


def test_zero_pose_not_park(scene):
    counts = Counter(r.status for r in screen_configuration(scene, ZERO_Q))
    assert counts == {CLEAR: 296, UNKNOWN: 24, OVERLAP: 5}
    assert next(r for r in screen_configuration(scene, ZERO_Q)
                if r.pair == ('carriage', 'rail_bed')).status == UNKNOWN
    assert next(r for r in screen_configuration(scene, ZERO_Q)
                if r.pair == ('clip_left_0', 'panel_backing')).status == OVERLAP


@pytest.mark.parametrize('depth', [-1, 11, True, 1.5])
def test_bad_depth(scene, depth):
    with pytest.raises(ValueError):
        screen_interval(scene, ('carriage', 'rail_bed'), ZERO_Q, ZERO_Q, max_depth=depth)


@pytest.mark.parametrize('pair', [('missing', 'rail_bed'), ('rail_bed', 'rail_bed'), ('rail_bed',)])
def test_bad_pair(scene, pair):
    with pytest.raises(ValueError):
        screen_interval(scene, pair, ZERO_Q, ZERO_Q)


def test_bad_coordinate(scene):
    with pytest.raises(ValueError):
        screen_interval(scene, ('carriage', 'rail_bed'), rail(-2), ZERO_Q)


@pytest.mark.parametrize('shape,dims', [('box', (1., 2.)), ('sphere', (-1.,)),
                                        ('cylinder_x', (1., float('nan'))), ('mesh', (1.,))])
def test_bad_proxy(shape, dims):
    with pytest.raises(ValueError):
        Proxy('a', 'world', (0.,)*3, shape, dims)


def test_bad_inventory(scene):
    with pytest.raises(ValueError):
        Scene(scene.model, (scene.proxies[0],)*2, 'mock')
    with pytest.raises(ValueError):
        Scene(scene.model, (Proxy('bad', 'unknown', (0.,)*3, 'sphere', (.1,)),), 'mock')


def test_tampered_properties(fixtures, tmp_path):
    name = 'small-landscape-90'
    for file in ('SHA256SUMS', name+'.kinematics.json', name+'.properties.json'):
        shutil.copyfile(fixtures/file, tmp_path/file)
    p = tmp_path/(name+'.properties.json')
    p.write_bytes(p.read_bytes()+b' ')
    with pytest.raises(ValueError, match='properties bytes'):
        load_scene(ROOT, tmp_path, name+'.kinematics.json')


def test_actual_small_canvas_segment(scene, fixtures):
    from mr_robot_control.path_feasibility import assess, load_canvas, targets

    canvas = load_canvas(ROOT, fixtures, 'small-landscape-90.kinematics.json')
    path = targets(canvas, ((-.05, 0.), (.05, 0.)))
    attempt = assess(canvas, path, (0.,), reference=ZERO_Q).selected
    assert attempt is not None
    contact = [s.coordinates for s in attempt.samples if s.target.phase == 'contact']
    assert len(contact) == 11
    results = screen_segment(scene, contact[0], contact[1])
    assert len(results) == 325
    assert Counter(r.status for r in results) == {
        'PROXY_SWEEP_ESTABLISHED': 294, 'SAMPLE_REJECTED': 31}
    indexed = {r.pair: r for r in results}
    assert indexed['panel_backing', 'pen'].status == 'SAMPLE_REJECTED'
    assert indexed['pedestal_transition', 'upper_arm'].sample.status == OVERLAP
    assert indexed['forearm', 'wig'].status == 'SAMPLE_REJECTED'
