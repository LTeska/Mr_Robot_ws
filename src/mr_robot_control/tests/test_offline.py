"""Independent closed-form ICD-001 oracle and negative/edge cases."""
from math import cos, pi, sin, radians, atan2
from pathlib import Path
from random import Random
import os
import shutil

import pytest

from mr_robot_control.geometry import load_model, GEOMETRY_PATH
from mr_robot_control.inverse_kinematics import inverse
from mr_robot_control.kinematics import forward, jacobian
from mr_robot_control.transforms import Pose

ROOT = Path(__file__).resolve().parents[3]
NAME = 'small-landscape-45.kinematics.json'


@pytest.fixture(scope='session')
def fixtures():
    # Missing fixtures are a hard failure, not silently skipped tests.
    return Path(os.environ['ROB_MECH_FIXTURES'])


@pytest.fixture(scope='session')
def model(fixtures):
    return load_model(ROOT, fixtures, NAME)


def mul(a, b):
    return tuple(tuple(sum(a[i][k]*b[k][j] for k in range(3)) for j in range(3))
                 for i in range(3))


def rx(a):
    return ((1, 0, 0), (0, cos(a), -sin(a)), (0, sin(a), cos(a)))


def ry(a):
    return ((cos(a), 0, sin(a)), (0, 1, 0), (-sin(a), 0, cos(a)))


def rz(a):
    return ((cos(a), -sin(a), 0), (sin(a), cos(a), 0), (0, 0, 1))


def oracle(q):
    # Explicit ICD-001 formula, not the production tree evaluator or mechanical code.
    s, a, b, c, d, e, f = q
    radial = 1.35*cos(b)+1.60*cos(b+c)
    wrist = (radial*cos(a), s+radial*sin(a), 1.15+1.35*sin(b)+1.60*sin(b+c))
    r = mul(mul(mul(mul(rz(a), ry(-b-c)), rx(d)), ry(e)), rx(f))
    world_r = mul(((0, 1, 0), (-1, 0, 0), (0, 0, 1)), r)
    return wrist, r, world_r


def world(p):
    return (5.6+p[1], 4.35-p[0], p[2])


def flat(m):
    return tuple(x for row in m for x in row)


def assert_pose(a, b, tol=1e-9):
    assert a.p == pytest.approx(b.p, abs=tol, rel=0)
    assert flat(a.r) == pytest.approx(flat(b.r), abs=tol, rel=0)


@pytest.mark.parametrize('seed', range(40))
def test_fk_independent(model, seed):
    rng = Random(seed)
    q = tuple(rng.uniform(*e.limits) for e in model.moving)
    frames = forward(model, q)
    wrist, r, world_r = oracle(q)
    assert frames['wrist_center'].p == pytest.approx(world(wrist), abs=1e-12, rel=0)
    for name, offset in [('tool_mount', .100), ('attachment_face', .135),
                         ('nominal_tool_tip', .320)]:
        p = tuple(wrist[i]+offset*r[i][0] for i in range(3))
        assert_pose(frames[name], Pose(world(p), world_r), 1e-12)
    assert 'tool_tip' not in frames


@pytest.mark.parametrize('seed', range(120))
def test_roundtrip(model, seed):
    rng = Random(500+seed)
    q = tuple(rng.uniform(*e.limits) for e in model.moving)
    wrist, r, world_r = oracle(q)
    target = Pose(world(tuple(wrist[i]+.320*r[i][0] for i in range(3))), world_r)
    result = inverse(model, target, q[0], q)
    assert result.reason == 'SOLVED'
    assert result.solutions[0].coordinates == pytest.approx(q, abs=1e-8, rel=0)
    for sol in result.solutions:
        assert model.validate(sol.coordinates) == sol.coordinates
        assert_pose(forward(model, sol.coordinates)['nominal_tool_tip'], target)
    # Non-oracle seed exercises alternative branch enumeration.
    assert inverse(model, target, q[0]).solutions


@pytest.mark.parametrize('seed', range(12))
def test_jacobian_independent(model, seed):
    rng = Random(300+seed)
    q = tuple(rng.uniform(lo*.8, hi*.8) for lo, hi in (e.limits for e in model.moving))
    j = jacobian(model, q)
    assert len(j) == 6 and all(len(row) == 7 for row in j)
    h = 1e-6
    base = forward(model, q)['nominal_tool_tip']
    for i in range(7):
        low, high = list(q), list(q)
        low[i] -= h
        high[i] += h
        p = forward(model, tuple(high))['nominal_tool_tip']
        m = forward(model, tuple(low))['nominal_tool_tip']
        dp = tuple((a-b)/(2*h) for a, b in zip(p.p, m.p))
        dr = tuple(tuple((p.r[a][b]-m.r[a][b])/(2*h) for b in range(3)) for a in range(3))
        skew = mul(dr, tuple(zip(*base.r)))
        omega = ((skew[2][1]-skew[1][2])/2, (skew[0][2]-skew[2][0])/2,
                 (skew[1][0]-skew[0][1])/2)
        assert tuple(row[i] for row in j) == pytest.approx((*dp, *omega), abs=2e-8, rel=0)


@pytest.mark.parametrize('filename', sorted(f'{p}-{o}-{d:02}.kinematics.json'
    for p in ('miniature', 'small', 'standard', 'large', 'masterwork')
    for o in ('portrait', 'landscape') for d in (0, 30, 45, 60, 90)))
def test_all_canvas_frames(fixtures, filename):
    model = load_model(ROOT, fixtures, filename)
    t = radians(int(filename.split('-')[2].split('.')[0]))
    canvas = forward(model, (0.,)*7)['canvas']
    assert_pose(canvas, Pose(world((1.7, 0., 1+.45*sin(t))),
        ((1., 0., 0.), (0., cos(t), sin(t)), (0., -sin(t), cos(t)))), 1e-12)


@pytest.mark.parametrize('q,flag', [
    ((.3,.4,.2,.6,.7,0.,-.9), 'wrist'),
    ((.3,.4,.2,0.,.7,.8,-.9), 'elbow'),
    ((0.,.7,pi/2-atan2(1.6*sin(.7),1.35+1.6*cos(.7)),.7,.5,.4,.3), 'shoulder'),
    ((0.,)*7, 'wrist'),
])
def test_singular(model, q, flag):
    target = forward(model, q)['nominal_tool_tip']
    result = inverse(model, target, q[0], q)
    assert result.solutions and flag in result.solutions[0].singularities
    assert_pose(forward(model, result.solutions[0].coordinates)['nominal_tool_tip'], target)
    if flag in ('wrist', 'shoulder'):
        assert result.sampled_continuum


@pytest.mark.parametrize('index', range(7))
@pytest.mark.parametrize('side', [0, 1])
def test_limits(model, index, side):
    q = [0., .3,.4,.5,.6,.7,.8]
    q[index] = model.moving[index].limits[side]
    q = tuple(q)
    target = forward(model, q)['nominal_tool_tip']
    result = inverse(model, target, q[0], q)
    assert result.solutions
    assert_pose(forward(model, result.solutions[0].coordinates)['nominal_tool_tip'], target)
    invalid = list(q)
    invalid[index] += (-1 if side == 0 else 1)*.001
    with pytest.raises(ValueError, match='LIMIT'):
        forward(model, tuple(invalid))


def test_continuity(model):
    q = (.2,.3,.4,.5,.6,.7,.8)
    ref = q
    for i in range(1, 31):
        goal = tuple(x+.001*i if j else x for j,x in enumerate(q))
        result = inverse(model, forward(model, goal)['nominal_tool_tip'], q[0], ref)
        assert result.solutions
        ref = result.solutions[0].coordinates
        assert ref == pytest.approx(goal, abs=1e-9, rel=0)


def test_unreachable(model):
    assert inverse(model, Pose((100.,0.,0.)), 0.).reason == 'OUTSIDE_REACH'
    # Wrist center exactly at shoulder: inner reach exclusion.
    assert inverse(model, Pose((5.92,4.35,1.15)), 0.).reason == 'OUTSIDE_REACH'
    # Wrist 0.26 m from shoulder requires elbow beyond +/-165 degrees.
    result = inverse(model, Pose((5.92,4.35-.26,1.15)), 0.)
    assert not result.solutions and result.reason == 'NO_LIMIT_VALID_RESIDUAL_SOLUTION'


@pytest.mark.parametrize('q', [(0.,)*6, (0.,)*8, (float('nan'),)*7, (True,)*7,
                              (float('inf'),)*7, ('0',)*7, (10**400,)*7])
def test_invalid_coordinates(model, q):
    with pytest.raises(ValueError):
        forward(model, q)


@pytest.mark.parametrize('r', [((1,0,0),(0,1,0),(0,0,-1)), ((2,0,0),(0,1,0),(0,0,1)),
                              ((1,0,0),(0,1,0)), ((1,0,0),(0,1,0),(0,0,float('nan')))])
def test_bad_rotation(r):
    with pytest.raises(ValueError):
        Pose(r=r)


def test_bad_provenance(fixtures, tmp_path):
    copy = tmp_path/'fixture'
    copy.mkdir()
    for name in ('SHA256SUMS', NAME):
        shutil.copyfile(fixtures/name, copy/name)
    with pytest.raises(ValueError, match='unsupported fixture'):
        load_model(ROOT, copy, '../'+NAME)
    (copy/NAME).write_bytes((copy/NAME).read_bytes()+b' ')
    with pytest.raises(ValueError, match='description bytes'):
        load_model(ROOT, copy, NAME)
    (copy/'SHA256SUMS').write_bytes(b'fake')
    with pytest.raises(ValueError, match='fixture manifest'):
        load_model(ROOT, copy, NAME)
    (tmp_path/GEOMETRY_PATH).parent.mkdir(parents=True)
    (tmp_path/GEOMETRY_PATH).write_text('fake')
    with pytest.raises(ValueError, match='canonical geometry'):
        load_model(tmp_path, copy, NAME)


@pytest.mark.parametrize('seed', range(20))
@pytest.mark.parametrize('kind', ['elbow', 'wrist', 'both'])
def test_singular_regression(model, seed, kind):
    rng = Random(700+seed)
    q = [rng.uniform(*e.limits) for e in model.moving]
    if kind in ('elbow', 'both'):
        q[3] = 0.
    if kind in ('wrist', 'both'):
        q[5] = 0.
    q = tuple(q)
    target = forward(model, q)['nominal_tool_tip']
    result = inverse(model, target, q[0], q)
    assert result.solutions
    assert_pose(forward(model, result.solutions[0].coordinates)['nominal_tool_tip'], target)
    for flag in (('elbow', 'wrist') if kind == 'both' else (kind,)):
        assert flag in result.solutions[0].singularities


def test_endpoint_branch_selection(model):
    q = (0., pi, .2, .4, .5, .6, .7)
    target = forward(model, q)['nominal_tool_tip']
    for yaw in (-pi, pi):
        reference = (0., yaw, *q[2:])
        result = inverse(model, target, 0., reference)
        assert result.solutions[0].coordinates == pytest.approx(reference, abs=1e-9, rel=0)
