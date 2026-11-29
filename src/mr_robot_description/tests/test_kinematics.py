"""Independent ICD-001 oracle; constants here are contract fixtures, not model inputs."""
from math import cos, pi, radians, sin
from pathlib import Path
from random import Random

import pytest

from mr_robot_description.kinematics import (
    GEOMETRY_HASH, Edge, Transform, arm_edges, canvas, load_geometry, world_poses,
)

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / 'docs/mechanical/specifications/MR-01-mechanical-candidate.yaml'
# Master-approved offline absolute component comparison only; not a motion tolerance.
EPS = 1e-12


@pytest.fixture(scope='module')
def g():
    return load_geometry(SOURCE)


def rx(a):
    return ((1, 0, 0), (0, cos(a), -sin(a)), (0, sin(a), cos(a)))


def ry(a):
    return ((cos(a), 0, sin(a)), (0, 1, 0), (-sin(a), 0, cos(a)))


def rz(a):
    return ((cos(a), -sin(a), 0), (sin(a), cos(a), 0), (0, 0, 1))


def mul(a, b):
    # Explicit dot products, independent of production transform implementation.
    return tuple(tuple(x*u+y*v+z*w for u, v, w in zip(*b)) for x, y, z in a)


def col(r, n):
    return tuple(row[n] for row in r)


def along(p, r, length):
    return tuple(x+length*y for x, y in zip(p, col(r, 0)))


def world(p):
    x, y, z = p
    return (5.6+y, 4.35-x, z)


def check_pose(actual, p, r):
    assert actual.translation == pytest.approx(world(p), abs=EPS, rel=0)
    expected = (r[1], tuple(-x for x in r[0]), r[2])
    for a, b in zip(actual.rotation, expected):
        assert a == pytest.approx(b, abs=EPS, rel=0)
    a, b, c = (col(actual.rotation, i) for i in range(3))
    cross = (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])
    assert cross == pytest.approx(c, abs=EPS, rel=0)
    for v in (a, b, c):
        assert sum(x*x for x in v) == pytest.approx(1, abs=EPS, rel=0)


def compare(g, s, q):
    r1 = rz(q[0])
    r2 = mul(r1, ry(-q[1]))
    r3 = mul(r2, ry(-q[2]))
    r4 = mul(r3, rx(q[3]))
    r5 = mul(r4, ry(q[4]))
    r6 = mul(r5, rx(q[5]))
    shoulder = (0, s, 1.15)
    elbow = along(shoulder, r2, 1.35)
    wrist = along(elbow, r3, 1.60)
    wig = tuple(x+.265*y for x, y in zip(elbow, col(r2, 2)))
    ident = rx(0)
    expected = {
        'rail_base': ((0, 0, 0), ident), 'rail_carriage': ((0, s, .15), ident),
        'base_link': ((0, s, .4), ident), 'shoulder_yaw': (shoulder, r1),
        'upper_arm': (shoulder, r2), 'forearm': (elbow, r3), 'wrist_roll': (wrist, r4),
        'wrist_pitch': (wrist, r5), 'wrist_center': (wrist, r6),
        'tool_mount': (along(wrist, r6, .100), r6),
        'attachment_face': (along(wrist, r6, .135), r6),
        'holder_end': (along(wrist, r6, .265), r6),
        'nominal_tool_tip': (along(wrist, r6, .320), r6), 'wig_reference': (wig, r2),
    }
    poses = world_poses(arm_edges(g, s, q))
    assert set(poses) == set(expected) | {'world'}
    for name, (p, r) in expected.items():
        check_pose(poses[name], p, r)


def test_source(g, tmp_path):
    assert g.revision == '0.6.0' and g.sha256 == GEOMETRY_HASH
    assert g.carriage_limits == (-1.3, 1.3)
    assert g.axes == ((0,0,1), (0,-1,0), (0,-1,0), (1,0,0), (0,1,0), (1,0,0))
    assert g.wig_size == (.36, .30, .22)
    altered = tmp_path / 'altered.yaml'
    altered.write_bytes(SOURCE.read_bytes()+b'\n')
    with pytest.raises(ValueError, match='STALE_REVISION'):
        load_geometry(altered)
    with pytest.raises(FileNotFoundError):
        load_geometry(tmp_path / 'missing.yaml')


@pytest.mark.parametrize('s', [-1.3, 0, 1.3])
@pytest.mark.parametrize('q', [(0,)*6, tuple(map(radians, (0,120,-135,0,-90,0))),
                              (.4,-.7,1.2,-.9,.6,-1.1)])
def test_fixtures(g, s, q):
    compare(g, s, q)


LIMITS = tuple(tuple(map(radians, pair)) for pair in
               ((-180,180),(-115,150),(-165,165),(-180,180),(-125,125),(-180,180)))


@pytest.mark.parametrize('j', range(6))
@pytest.mark.parametrize('end', [0,1])
def test_independent_axes_and_limits(g, j, end):
    assert g.joint_limits == LIMITS
    q = [0.]*6
    q[j] = LIMITS[j][end]
    compare(g, 0, q)
    q[j] += (-1 if end == 0 else 1)*1e-9
    with pytest.raises(ValueError, match='LIMIT'):
        arm_edges(g, 0, q)


def test_seeded_poses(g):
    rng = Random(101)
    for _ in range(256):
        compare(g, rng.uniform(-1.3, 1.3), [rng.uniform(*b) for b in LIMITS])


@pytest.mark.parametrize('s', [-1.300000001, 1.300000001, float('nan'), float('inf'), True, '0'])
def test_bad_carriage(g, s):
    with pytest.raises(ValueError):
        arm_edges(g, s, [0]*6)


@pytest.mark.parametrize('q', [[0]*5, [0]*7, [0]*5+[float('nan')], [0]*5+[True]])
def test_bad_joints(g, q):
    with pytest.raises(ValueError):
        arm_edges(g, 0, q)


PRESETS = [('miniature', .15, .15), ('small', .4, .3), ('standard', .8, .6),
           ('large', 1.2, 1.), ('masterwork', 2., 1.5)]


@pytest.mark.parametrize('preset,w,h', PRESETS)
@pytest.mark.parametrize('orientation', ['portrait','landscape'])
@pytest.mark.parametrize('theta', [0, pi/6, pi/4, pi/3, pi/2])
def test_canvas(g, preset, w, h, orientation, theta):
    c = canvas(g, preset, orientation, theta)
    assert (c.width, c.height) == ((h,w) if orientation == 'portrait' else (w,h))
    pose = world_poses((*arm_edges(g, 1.3, [0]*6), c.edge))['canvas']
    center = (1.7, 0., 1+.45*sin(theta))
    expected = ((0,-cos(theta),-sin(theta)), (1,0,0), (0,-sin(theta),cos(theta)))
    check_pose(pose, center, expected)
    for u in (-c.width/2, c.width/2):
        for v in (-c.height/2, c.height/2):
            # ICD art +v is negative historical depth; +z is outward.
            p = (center[0]-v*cos(theta), u, center[2]-v*sin(theta))
            assert pose.apply((u,v,0)) == pytest.approx(world(p), abs=EPS, rel=0)
    lifted = (center[0]-.01*sin(theta), 0, center[2]+.01*cos(theta))
    assert pose.apply((0,0,.01)) == pytest.approx(world(lifted), abs=EPS, rel=0)


@pytest.mark.parametrize('preset,orientation,tilt', [
    ('unknown','portrait',0), ('small','other',0), ('small','portrait',-1e-9),
    ('small','portrait',pi/2+1e-9), ('small','portrait',float('inf'))])
def test_bad_canvas(g, preset, orientation, tilt):
    with pytest.raises(ValueError):
        canvas(g, preset, orientation, tilt)


def test_wig_parent_and_actual_tcp_boundary(g):
    a = world_poses(arm_edges(g, 0, [0]*6))
    b = world_poses(arm_edges(g, 0, [0,0,1,0,0,0]))
    assert a['wig_reference'] == b['wig_reference']
    assert a['wrist_center'] != b['wrist_center']
    assert 'tool_tip' not in a  # No fabricated actual measured nib.
    assert a['tool_mount'].apply((.22,0,0)) == pytest.approx(
        a['nominal_tool_tip'].translation, abs=EPS, rel=0)


def test_bad_tree():
    edge = Edge('world','a',Transform())
    with pytest.raises(ValueError):
        world_poses((edge, edge))
    with pytest.raises(ValueError):
        world_poses((Edge('missing','a',Transform()),))


@pytest.mark.parametrize('j', range(6))
@pytest.mark.parametrize('angle', [-pi/2, pi/2])
def test_signed_quarter_turn(g, j, angle):
    q = [0.]*6
    q[j] = angle
    compare(g, 0, q)
