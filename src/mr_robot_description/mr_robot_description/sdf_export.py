"""Offline SDF 1.12 world candidate; no controllers or validated dynamics."""
import argparse
import json
from hashlib import sha256
from math import sqrt
from pathlib import Path
from xml.etree import ElementTree as ET

from .description import description_bytes
from .kinematics import GEOMETRY_PATH, IDENTITY_ROTATION, Transform
from .mechanical_properties import SEED_PATH, properties_bytes


def _vector(values):
    return ' '.join(format(float(v), '.17g') for v in values)


def _quaternion(r):
    # Select the largest quaternion component to avoid small denominators.
    candidates = (1+r[0][0]-r[1][1]-r[2][2], 1-r[0][0]+r[1][1]-r[2][2],
                  1-r[0][0]-r[1][1]+r[2][2], 1+r[0][0]+r[1][1]+r[2][2])
    i = max(range(4), key=candidates.__getitem__)
    a = sqrt(candidates[i])/2
    d = 4*a
    if i == 0:
        q = (a, (r[0][1]+r[1][0])/d, (r[0][2]+r[2][0])/d, (r[2][1]-r[1][2])/d)
    elif i == 1:
        q = ((r[0][1]+r[1][0])/d, a, (r[1][2]+r[2][1])/d, (r[0][2]-r[2][0])/d)
    elif i == 2:
        q = ((r[0][2]+r[2][0])/d, (r[1][2]+r[2][1])/d, a, (r[1][0]-r[0][1])/d)
    else:
        q = ((r[2][1]-r[1][2])/d, (r[0][2]-r[2][0])/d, (r[1][0]-r[0][1])/d, a)
    n = sqrt(sum(v*v for v in q))
    return tuple(v/n for v in q)


def _pose(element, transform, relative_to=None):
    attrs = {'rotation_format': 'quat_xyzw'}
    if relative_to is not None:
        attrs['relative_to'] = relative_to
    ET.SubElement(element, 'pose', attrs).text = _vector(
        (*transform.translation, *_quaternion(transform.rotation)))


def _origin(edge):
    o = edge['origin']
    return Transform(tuple(o['translation_m']), tuple(map(tuple, o['rotation_row_major'])))


def _text(parent, tag, value):
    ET.SubElement(parent, tag).text = str(value)


def _inertial(link, data):
    inertial = ET.SubElement(link, 'inertial', auto='false')
    _pose(inertial, Transform(tuple(data['com_m'])))
    _text(inertial, 'mass', _vector([data['mass_kg']]))
    tensor = ET.SubElement(inertial, 'inertia')
    for name, i, j in [('ixx', 0, 0), ('ixy', 0, 1), ('ixz', 0, 2),
                       ('iyy', 1, 1), ('iyz', 1, 2), ('izz', 2, 2)]:
        _text(tensor, name, _vector([data['inertia_kg_m2'][i][j]]))


def _collision(link, proxy, offset):
    element = ET.SubElement(link, 'collision', name=proxy['id'])
    shape = proxy['shape']
    # SDF cylinder has its length along local Z; sidecar cylinders along X.
    rotation = ((0, 0, 1), (0, 1, 0), (-1, 0, 0)) if shape == 'cylinder_x' else IDENTITY_ROTATION
    _pose(element, offset @ Transform(tuple(proxy['center_m']), rotation))
    geometry = ET.SubElement(element, 'geometry')
    primitive = ET.SubElement(geometry, 'cylinder' if shape == 'cylinder_x' else shape)
    if shape == 'box':
        _text(primitive, 'size', _vector(proxy['size_m']))
    elif shape in ('sphere', 'cylinder_x'):
        _text(primitive, 'radius', _vector([proxy['radius_m']]))
        if shape == 'cylinder_x':
            _text(primitive, 'length', _vector([proxy['length_m']]))
    else:
        raise ValueError(f'unsupported collision proxy {shape}')


def sdf_bytes(source: Path, seed: Path, preset: str, orientation: str, tilt_rad: float) -> bytes:
    """Generate a collision-only SDF world, tied to exact canonical and intermediate bytes."""
    kin = description_bytes(source, preset, orientation, tilt_rad)
    props = properties_bytes(source, seed, preset, orientation, tilt_rad)
    d, p = json.loads(kin), json.loads(props)
    if p['kinematics_sha256'] != sha256(kin).hexdigest():
        raise ValueError('intermediate binding mismatch')
    root = ET.Element('sdf', version='1.12')
    root.append(ET.Comment(' OFFLINE CANDIDATE: runtime_ready=false; no controllers; '
                           'effort and velocity limits not validated; do not run dynamics. '))
    for key, digest in [('geometry', d['geometry_sha256']), ('dynamics_seed', p['dynamics_seed_sha256']),
                        ('kinematics', sha256(kin).hexdigest()), ('properties', sha256(props).hexdigest())]:
        root.append(ET.Comment(f' {key}_sha256={digest} '))
    root.append(ET.Comment(' Nominal holder and pen are temporary Role 05 payload; replace, do not add. '))
    world = ET.SubElement(root, 'world', name='mr01_offline_candidate')
    edges = {e['child']: e for e in d['joints']}
    study = _origin(edges['rail_base'])
    studio = ET.SubElement(world, 'model', name='studio', canonical_link='rail_base')
    _text(studio, 'static', 'true')
    _pose(studio, study)
    rail = ET.SubElement(studio, 'link', name='rail_base')
    robot = ET.SubElement(world, 'model', name='robot', canonical_link='rail_carriage')
    _text(robot, 'static', 'false')
    _text(robot, 'self_collide', 'true')
    _pose(robot, study)
    inertias = {b['frame']: b for b in p['link_inertias']}
    links = {'rail_base': rail}
    frames = {}
    for name, edge in edges.items():
        if name == 'rail_base':
            continue
        parent = edge['parent']
        if name not in inertias:
            model = studio if name == 'canvas' else robot
            frame = ET.SubElement(model, 'frame', name=name, attached_to=parent)
            _pose(frame, _origin(edge), parent)
            frames[name] = (parent, _origin(edge))
            continue
        link = ET.SubElement(robot, 'link', name=name)
        links[name] = link
        _pose(link, _origin(edge), '__model__' if name == 'rail_carriage' else parent)
        _inertial(link, inertias[name])
        joint = ET.SubElement(robot, 'joint', name=edge.get('id', f'fixed_{name}'),
                              type=edge['kind'])
        _text(joint, 'parent', 'world' if name == 'rail_carriage' else parent)
        _text(joint, 'child', name)
        _pose(joint, Transform(), name)
        if edge['kind'] != 'fixed':
            axis = ET.SubElement(joint, 'axis')
            _text(axis, 'xyz', _vector(edge['axis_child_zero']))
            limits = ET.SubElement(axis, 'limit')
            _text(limits, 'lower', _vector([edge['position_limits'][0]]))
            _text(limits, 'upper', _vector([edge['position_limits'][1]]))
    for proxy in p['collision_proxies']:
        name = proxy['frame']
        parent, offset = frames.get(name, (name, Transform()))
        _collision(links[parent], proxy, offset)
    ET.indent(root, space='  ')
    return ET.tostring(root, encoding='utf-8', xml_declaration=True)+b'\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--geometry', type=Path, default=GEOMETRY_PATH)
    parser.add_argument('--seed', type=Path, default=SEED_PATH)
    parser.add_argument('--preset', required=True)
    parser.add_argument('--orientation', choices=('portrait', 'landscape'), required=True)
    parser.add_argument('--tilt-rad', type=float, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    try:
        raw = sdf_bytes(args.geometry, args.seed, args.preset, args.orientation, args.tilt_rad)
        with args.output.open('xb') as stream:
            stream.write(raw)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(f'{sha256(raw).hexdigest()}  {args.output}')


if __name__ == '__main__':
    main()
