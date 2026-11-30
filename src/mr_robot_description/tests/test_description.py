"""Read the serialized model using independent homogeneous-matrix algebra."""
import json
from math import cos, pi, sin
from pathlib import Path
from random import Random

import pytest

from mr_robot_description.description import description_bytes
from mr_robot_description.kinematics import GEOMETRY_HASH, arm_edges, canvas, load_geometry, world_poses

SOURCE = Path(__file__).resolve().parents[3] / 'docs/mechanical/specifications/MR-01-mechanical-candidate.yaml'
EPS = 1e-12


def matrix(r, p):
    return tuple(tuple(row) + (x,) for row, x in zip(r, p)) + ((0, 0, 0, 1),)


def product(a, b):
    return tuple(tuple(sum(x*y for x, y in zip(row, col)) for col in zip(*b)) for row in a)


IDENT = ((1, 0, 0), (0, 1, 0), (0, 0, 1))


def motion(joint, value):
    axis = tuple(joint['axis_child_zero'])
    if joint['kind'] == 'prismatic':
        return matrix(IDENT, tuple(value*x for x in axis))
    c, s = cos(value), sin(value)
    if axis == (1, 0, 0):
        r = ((1, 0, 0), (0, c, -s), (0, s, c))
    elif axis in ((0, 1, 0), (0, -1, 0)):
        s *= axis[1]
        r = ((c, 0, s), (0, 1, 0), (-s, 0, c))
    elif axis == (0, 0, 1):
        r = ((c, -s, 0), (s, c, 0), (0, 0, 1))
    else:
        raise AssertionError(f'unsupported test axis {axis}')
    return matrix(r, (0, 0, 0))


def parse_poses(raw, s, q):
    """Test-only reader; does not call production FK or transform math."""
    model = json.loads(raw)
    assert model['format'] == 'mr01-offline-kinematics/1'
    assert model['geometry_sha256'] == GEOMETRY_HASH
    assert model['runtime_ready'] is False
    values = dict(zip(('s', 'J1', 'J2', 'J3', 'J4', 'J5', 'J6'), (s, *q)))
    poses = {model['root']: matrix(IDENT, (0, 0, 0))}
    seen = set()
    for joint in model['joints']:
        assert joint['child'] not in poses
        origin = joint['origin']
        local = matrix(origin['rotation_row_major'], origin['translation_m'])
        if joint['kind'] != 'fixed':
            jid = joint['id']
            assert jid not in seen
            seen.add(jid)
            value = values[jid]
            low, high = joint['position_limits']
            assert low <= value <= high
            local = product(local, motion(joint, value))
        poses[joint['child']] = product(poses[joint['parent']], local)
    assert seen == set(values)
    return poses


@pytest.fixture(scope='module')
def g():
    return load_geometry(SOURCE)


def compare(g, raw, preset, orientation, theta, s, q):
    actual = parse_poses(raw, s, q)
    expected = world_poses((*arm_edges(g, s, q), canvas(g, preset, orientation, theta).edge))
    assert set(actual) == set(expected)
    for name, pose in expected.items():
        for a, b in zip(actual[name], matrix(pose.rotation, pose.translation)):
            assert a == pytest.approx(b, abs=EPS, rel=0)


def test_model_structure(g):
    raw = description_bytes(SOURCE, 'standard', 'landscape', 0.)
    assert raw == description_bytes(SOURCE, 'standard', 'landscape', 0.)
    d = json.loads(raw)
    assert d['geometry_revision'] == '0.6.0'
    assert d['interchange_target'] == '1.0.0'
    assert d['root'] == 'world'
    assert len(d['joints']) == 15
    moving = [j for j in d['joints'] if j['kind'] != 'fixed']
    assert [j['kind'] for j in moving] == ['prismatic'] + ['revolute']*6
    assert [j['id'] for j in moving] == ['s', 'J1', 'J2', 'J3', 'J4', 'J5', 'J6']
    assert [j['position_unit'] for j in moving] == ['m'] + ['rad']*6
    assert [tuple(j['axis_child_zero']) for j in moving] == [(0, 1, 0), *g.axes]
    assert [tuple(j['position_limits']) for j in moving] == [g.carriage_limits, *g.joint_limits]
    parents = {j['child']: j['parent'] for j in d['joints']}
    assert parents['canvas'] == 'rail_base'
    assert parents['wig_reference'] == 'upper_arm'
    assert 'tool_tip' not in parents
    assert set(d['omitted']) == {'collision', 'inertia', 'effort', 'actual_tool_tip', 'runtime_state'}


@pytest.mark.parametrize('preset,w,h', [('miniature', .15, .15), ('small', .4, .3),
    ('standard', .8, .6), ('large', 1.2, 1.), ('masterwork', 2., 1.5)])
@pytest.mark.parametrize('orientation', ['portrait', 'landscape'])
@pytest.mark.parametrize('theta', [0., pi/6, pi/4, pi/3, pi/2])
def test_configurations(g, preset, w, h, orientation, theta):
    raw = description_bytes(SOURCE, preset, orientation, theta)
    assert raw == description_bytes(SOURCE, preset, orientation, theta)
    c = json.loads(raw)['canvas_configuration']
    assert (c['preset'], c['orientation'], c['tilt_rad']) == (preset, orientation, theta)
    assert (c['width_m'], c['height_m']) == ((h, w) if orientation == 'portrait' else (w, h))
    for s in (-1.3, 0., 1.3):
        compare(g, raw, preset, orientation, theta, s, [0.]*6)


def test_random_and_joint_limits(g):
    raw = description_bytes(SOURCE, 'masterwork', 'portrait', pi/4)
    rng = Random(104)
    for _ in range(256):
        compare(g, raw, 'masterwork', 'portrait', pi/4,
                rng.uniform(*g.carriage_limits), [rng.uniform(*b) for b in g.joint_limits])
    for j, bounds in enumerate(g.joint_limits):
        for endpoint in bounds:
            q = [0.]*6
            q[j] = endpoint
            compare(g, raw, 'masterwork', 'portrait', pi/4, 0., q)


@pytest.mark.parametrize('preset,orientation,theta', [('invalid','portrait',0.),
    ('small','invalid',0.), ('small','portrait',-1.), ('small','portrait',float('nan'))])
def test_reject_invalid(preset, orientation, theta):
    with pytest.raises(ValueError):
        description_bytes(SOURCE, preset, orientation, theta)


def test_stale_geometry(tmp_path):
    bad = tmp_path / 'bad.yaml'
    bad.write_bytes(SOURCE.read_bytes()+b'\n')
    with pytest.raises(ValueError, match='STALE_REVISION'):
        description_bytes(bad, 'small', 'portrait', 0.)


def test_cli_export(tmp_path, monkeypatch, capsys):
    from hashlib import sha256

    from mr_robot_description.description import main

    output = tmp_path / 'model.json'
    args = ['description', '--geometry', str(SOURCE), '--preset', 'standard',
            '--orientation', 'landscape', '--tilt-rad', '0', '--output', str(output)]
    monkeypatch.setattr('sys.argv', args)
    main()
    data = output.read_bytes()
    assert data == description_bytes(SOURCE, 'standard', 'landscape', 0.)
    assert capsys.readouterr().out == f'{sha256(data).hexdigest()}  {output}\n'
    with pytest.raises(SystemExit) as err:
        main()
    assert err.value.code == 2
    assert output.read_bytes() == data
    # A rejected request cannot create a new destination.
    bad_output = tmp_path / 'bad.json'
    monkeypatch.setattr('sys.argv', [*args[:-3], '-1', '--output', str(bad_output)])
    with pytest.raises(SystemExit) as err:
        main()
    assert err.value.code == 2
    assert not bad_output.exists()
