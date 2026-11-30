"""Independent XML reader; no simulator semantics or physics claimed."""
import json
from math import pi, sqrt
from random import Random
from xml.etree import ElementTree as ET

import pytest

from mr_robot_description.description import description_bytes
from mr_robot_description.kinematics import load_geometry
from mr_robot_description.mechanical_properties import SEED_PATH, properties_bytes
from mr_robot_description.sdf_export import main, sdf_bytes
from test_description import EPS, IDENT, SOURCE, matrix, motion, parse_poses, product

SEED = SOURCE.parent / SEED_PATH.name


def vec(element):
    return tuple(map(float, element.text.split()))


def pose(element):
    node = element.find('pose')
    if node is None:
        return matrix(IDENT, (0, 0, 0))
    assert node.get('rotation_format') == 'quat_xyzw'
    a, b, c, x, y, z, w = vec(node)
    assert sqrt(x*x+y*y+z*z+w*w) == pytest.approx(1., abs=EPS, rel=0)
    r = ((1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)),
         (2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)),
         (2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)))
    return matrix(r, (a, b, c))


def same(actual, expected):
    for a, b in zip(actual, expected):
        assert a == pytest.approx(b, abs=EPS, rel=0)


def read(raw, s, q):
    root = ET.fromstring(raw)
    assert root.tag == 'sdf' and root.get('version') == '1.12'
    world = root.find('world')
    studio = world.find("model[@name='studio']")
    robot = world.find("model[@name='robot']")
    assert studio.findtext('static') == 'true'
    assert robot.findtext('static') == 'false'
    assert robot.findtext('self_collide') == 'true'
    assert not root.findall('.//plugin') and not root.findall('.//visual')
    values = dict(zip(('s', 'J1', 'J2', 'J3', 'J4', 'J5', 'J6'), (s, *q)))
    poses = {'world': matrix(IDENT, (0, 0, 0))}
    for model in (studio, robot):
        model_pose = pose(model)
        joints = {j.findtext('child'): j for j in model.findall('joint')}
        for link in model.findall('link'):
            name = link.get('name')
            assert name not in poses
            origin = pose(link)
            node = link.find('pose')
            ref = '__model__' if node is None else node.get('relative_to')
            parent_pose = model_pose if ref == '__model__' else poses[ref]
            if name in joints:
                j = joints[name]
                assert j.find('pose').get('relative_to') == name
                same(pose(j), matrix(IDENT, (0, 0, 0)))
                assert j.findtext('parent') == ('world' if name == 'rail_carriage' else ref)
                kind = j.get('type')
                if kind != 'fixed':
                    axis = j.find('axis')
                    assert axis.find('xyz').get('expressed_in') is None
                    assert axis.find('limit/effort') is None and axis.find('limit/velocity') is None
                    value = values.pop(j.get('name'))
                    low, high = (float(axis.findtext('limit/'+k)) for k in ('lower', 'upper'))
                    assert low <= value <= high
                    origin = product(origin, motion(dict(kind=kind,
                        axis_child_zero=vec(axis.find('xyz'))), value))
            poses[name] = product(parent_pose, origin)
        for frame in model.findall('frame'):
            name, ref = frame.get('name'), frame.get('attached_to')
            assert name not in poses and frame.find('pose').get('relative_to') == ref
            poses[name] = product(poses[ref], pose(frame))
    assert not values
    return root, poses


def check_pose(raw, kin, s, q):
    root, actual = read(raw, s, q)
    expected = parse_poses(kin, s, q)
    assert set(actual) == set(expected) and len(actual) == 16
    for name in actual:
        same(actual[name], expected[name])
    return root, actual


def check_properties(root, poses, sidecar):
    seen_collisions, seen_inertias = set(), set()
    expected = {p['id']: p for p in sidecar['collision_proxies']}
    inertias = {p['frame']: p for p in sidecar['link_inertias']}
    mass = 0.
    for model in root.findall('./world/model'):
        for link in model.findall('link'):
            name = link.get('name')
            data = link.find('inertial')
            if data is not None:
                assert name not in seen_inertias
                seen_inertias.add(name)
                p = inertias[name]
                assert data.get('auto') == 'false'
                assert float(data.findtext('mass')) == pytest.approx(p['mass_kg'], abs=EPS, rel=0)
                mass += float(data.findtext('mass'))
                same(pose(data), matrix(IDENT, p['com_m']))
                for key, i, j in [('ixx',0,0), ('ixy',0,1), ('ixz',0,2),
                                  ('iyy',1,1), ('iyz',1,2), ('izz',2,2)]:
                    assert float(data.findtext('inertia/'+key)) == pytest.approx(
                        p['inertia_kg_m2'][i][j], abs=EPS, rel=0)
            else:
                assert model.get('name') == 'studio'
            for col in link.findall('collision'):
                cid = col.get('name')
                assert cid not in seen_collisions
                seen_collisions.add(cid)
                p = expected[cid]
                rotation = ((0,0,1),(0,1,0),(-1,0,0)) if p['shape'] == 'cylinder_x' else IDENT
                target = product(poses[p['frame']], matrix(rotation, p['center_m']))
                same(product(poses[name], pose(col)), target)
                shape = col.find('geometry')[0]
                assert shape.tag == ('cylinder' if p['shape'] == 'cylinder_x' else p['shape'])
                if shape.tag == 'box':
                    assert vec(shape.find('size')) == pytest.approx(p['size_m'], abs=EPS, rel=0)
                else:
                    assert float(shape.findtext('radius')) == pytest.approx(p['radius_m'], abs=EPS, rel=0)
                    if shape.tag == 'cylinder':
                        assert float(shape.findtext('length')) == pytest.approx(p['length_m'], abs=EPS, rel=0)
    assert seen_collisions == set(expected)
    assert seen_inertias == set(inertias)
    assert mass == pytest.approx(185.84, abs=EPS, rel=0)


@pytest.mark.parametrize('preset', ['miniature','small','standard','large','masterwork'])
@pytest.mark.parametrize('orientation', ['portrait','landscape'])
@pytest.mark.parametrize('theta', [0., pi/6, pi/4, pi/3, pi/2])
def test_export_configurations(preset, orientation, theta):
    args = (preset, orientation, theta)
    raw = sdf_bytes(SOURCE, SEED, *args)
    assert raw == sdf_bytes(SOURCE, SEED, *args)
    kin = description_bytes(SOURCE, *args)
    props = json.loads(properties_bytes(SOURCE, SEED, *args))
    for s in (-1.3, 0., 1.3):
        root, poses = check_pose(raw, kin, s, [0.]*6)
        check_properties(root, poses, props)


def test_random_poses_and_endpoints():
    g = load_geometry(SOURCE)
    args = ('masterwork', 'landscape', pi/4)
    raw, kin = sdf_bytes(SOURCE, SEED, *args), description_bytes(SOURCE, *args)
    rng = Random(105)
    props = json.loads(properties_bytes(SOURCE, SEED, *args))
    for _ in range(256):
        root, poses = check_pose(raw, kin, rng.uniform(*g.carriage_limits),
                                  [rng.uniform(*bounds) for bounds in g.joint_limits])
        check_properties(root, poses, props)
    for j, bounds in enumerate(g.joint_limits):
        for endpoint in bounds:
            q = [0.]*6
            q[j] = endpoint
            root, poses = check_pose(raw, kin, 0., q)
            check_properties(root, poses, props)


def test_structure_and_hashes():
    from hashlib import sha256
    args = ('miniature','portrait',pi/4)
    raw = sdf_bytes(SOURCE, SEED, *args)
    for label, data in [('geometry', SOURCE.read_bytes()), ('dynamics_seed', SEED.read_bytes()),
                        ('kinematics', description_bytes(SOURCE, *args)),
                        ('properties', properties_bytes(SOURCE, SEED, *args))]:
        assert f'{label}_sha256={sha256(data).hexdigest()}'.encode() in raw
    root = ET.fromstring(raw)
    assert b'runtime_ready=false' in raw
    assert len(root.findall('.//model')) == 2
    assert len(root.findall('.//link')) == 12
    assert len(root.findall('.//frame')) == 3
    assert len(root.findall('.//joint')) == 11
    g = load_geometry(SOURCE)
    for name, axis, bounds in zip(('s','J1','J2','J3','J4','J5','J6'),
                                  ((0,1,0), *g.axes), (g.carriage_limits, *g.joint_limits)):
        j = root.find(f'.//joint[@name="{name}"]')
        assert j.get('type') == ('prismatic' if name == 's' else 'revolute')
        assert vec(j.find('axis/xyz')) == pytest.approx(axis, abs=EPS, rel=0)
        assert tuple(float(j.findtext('axis/limit/'+k)) for k in ('lower','upper')) == bounds
    assert not root.findall('.//link[@name="tool_tip"]')
    assert not root.findall('.//frame[@name="tool_tip"]')
    assert len(root.findall('.//collision')) == 24


@pytest.mark.parametrize('which', ['geometry','seed'])
def test_stale_source(tmp_path, which):
    bad = tmp_path / 'bad.yaml'
    bad.write_bytes((SOURCE if which == 'geometry' else SEED).read_bytes()+b'\n')
    with pytest.raises(ValueError, match='STALE_REVISION'):
        sdf_bytes(bad if which == 'geometry' else SOURCE, bad if which == 'seed' else SEED,
                  'small','portrait',0.)


def test_cli(tmp_path, monkeypatch):
    output = tmp_path / 'world.sdf'
    args = ['sdf_export','--geometry',str(SOURCE),'--seed',str(SEED),'--preset','standard',
            '--orientation','portrait','--tilt-rad','0','--output',str(output)]
    monkeypatch.setattr('sys.argv',args)
    main()
    raw = output.read_bytes()
    assert raw == sdf_bytes(SOURCE, SEED, 'standard','portrait',0.)
    with pytest.raises(SystemExit):
        main()
    assert output.read_bytes() == raw
