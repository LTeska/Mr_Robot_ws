"""Offline collision and mass sidecar; not a simulator-ready model."""
import argparse
import json
from hashlib import sha256
from pathlib import Path
from typing import Any

import yaml

from .description import description_bytes
from .kinematics import GEOMETRY_HASH, GEOMETRY_PATH, canvas, load_geometry

SEED_PATH = Path('docs/mechanical/specifications/MR-01-dynamics-seed.yaml')
SEED_HASH = '85bb63ed8e9a8cb2979558b739ac950926fef056178a11ad34ca7cf586ac74ad'
FORMAT = 'mr01-offline-mechanical-properties/1'


def _read(path: Path, expected: str) -> dict[str, Any]:
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != expected:
        raise ValueError(f'STALE_REVISION: {path}')
    return yaml.safe_load(raw)


def _box(name, frame, center, size, **meta):
    return dict(id=name, frame=frame, shape='box', center_m=center, size_m=size, **meta)


def _bounds(name, frame, low, high, **meta):
    return _box(name, frame, [(a+b)/2 for a, b in zip(low, high)],
                [b-a for a, b in zip(low, high)], **meta)


def _cylinder(name, frame, length, radius, **meta):
    return dict(id=name, frame=frame, shape='cylinder_x', center_m=(length/2, 0, 0),
                length_m=length, radius_m=radius, **meta)


def _sphere(name, frame, center, radius):
    return dict(id=name, frame=frame, shape='sphere', center_m=center, radius_m=radius)


def _clips(width, height, back):
    # MR-01 textual clip rule: U=±(width/2+.025), V=±(height/2-.08).
    # Canvas y=-V, so the unordered symmetric interval set is unchanged.
    result = []
    for side, u in (('left', -(width/2+.025)), ('right', width/2+.025)):
        intervals = sorted((v-.04, v+.04) for v in (height/2-.08, -(height/2-.08)))
        groups = [[0, 1]] if intervals[1][0] <= intervals[0][1] else [[0], [1]]
        for indices in groups:
            lo, hi = intervals[indices[0]][0], intervals[indices[-1]][1]
            suffix = 'union' if len(indices) == 2 else str(indices[0])
            result.append(_bounds(f'clip_{side}_{suffix}', 'canvas',
                                  (u-.02, lo, -back), (u+.02, hi, .015),
                                  canonical_y_intervals_m=[intervals[i] for i in indices]))
    return result


def _collision(d, c):
    arm, rail, wrist, cradle = (d[k] for k in ('arm', 'rail_assembly', 'wrist', 'cradle'))
    upper, fore = arm['upper_arm_m'], arm['forearm_m']
    mount, top = rail['mount_top_z'], rail['carriage_top_z']
    px, py, pz = rail['carriage_xyz']
    lo, hi = arm['pedestal_box_study_at_s0_m']
    transition = arm['upper_pedestal_transition']['z_range']
    radii = arm['housing_radii_m']
    shapes = [
        _box('rail_bed', 'rail_base', (0, 0, mount/2),
             (rail['candidate_bed_width'], rail['v1_physical_length'], mount)),
        _box('carriage', 'rail_carriage', (0, 0, pz/2), (px, py, pz)),
        _bounds('pedestal', 'base_link', (lo[0], lo[1], lo[2]-top),
                (hi[0], hi[1], hi[2]-top)),
        _bounds('pedestal_transition', 'base_link', (lo[0], lo[1], transition[0]-top),
                (hi[0], hi[1], transition[1]-top), provisional=True),
        _sphere('shoulder_housing', 'shoulder_yaw', (0, 0, 0), radii['shoulder']),
        _cylinder('upper_arm', 'upper_arm', upper, arm['link_radii_m'][0]),
        _sphere('elbow_housing', 'upper_arm', (upper, 0, 0), radii['elbow']),
        _cylinder('forearm', 'forearm', fore, arm['link_radii_m'][1]),
        _sphere('wrist_housing', 'wrist_center', (0, 0, 0), radii['wrist']),
        _box('wig', 'wig_reference', (0, 0, 0), d['wig']['proxy_box_m']),
    ]
    for name, frame, length, diameter, owner in (
        ('coupling', 'tool_mount', 'coupling_length', 'coupling_diameter', '02'),
        ('holder', 'attachment_face', 'holder_length', 'holder_max_diameter', '05'),
        ('pen', 'holder_end', 'exposed_pen_length', 'pen_max_diameter', '05'),
    ):
        shapes.append(_cylinder(name, frame, wrist[length], wrist[diameter]/2,
                                owner=owner, temporary_payload=owner == '05'))
    margin, back = cradle['panel_outer_margin'], cradle['back_depth']
    shapes.append(_box('panel_backing', 'canvas', (0, 0, -back/2),
                       (c.width+2*margin, c.height+2*margin, back)))
    z = c.edge.transform.translation[2]
    bottom = cradle['post_bottom_z']
    sx, sy = cradle['post_cross_section_xy']
    fx, fy, fz = cradle['foot_size_xyz']
    tx, tz = d['extra_collision_proxies']['trunnion_box_half_width_xz']
    for side, (x, y) in zip(('left', 'right'), cradle['post_centers_xy']):
        shapes.extend([
            _box(f'post_{side}', 'rail_base', (x, y, (z+bottom)/2), (sx, sy, z-bottom)),
            _box(f'foot_{side}', 'rail_base', (x, y, fz/2), (fx, fy, fz)),
        ])
        low, high = sorted((y, (c.width/2+margin)*(1 if y > 0 else -1)))
        shapes.append(_bounds(f'trunnion_{side}', 'rail_base', (x-tx, low, z-tz),
                              (x+tx, high, z+tz)))
    for name in ('tool_pod', 'storage_pod'):
        shapes.append(_bounds(name, 'rail_base', *cradle[f'{name}_box']))
    return shapes + _clips(c.width, c.height, back)


def _principal(shape, mass, dimensions):
    if shape == 'box':
        x, y, z = dimensions
        return tuple(mass*v/12 for v in (y*y+z*z, x*x+z*z, x*x+y*y))
    if shape == 'sphere':
        return (2*mass*dimensions[0]**2/5,)*3
    if shape == 'cylinder_x':
        length, radius = dimensions
        transverse = mass*(3*radius**2+length**2)/12
        return (mass*radius**2/2, transverse, transverse)
    raise ValueError(f'unsupported seed shape {shape}')


def _ledger(d, seed):
    arm, rail, wrist = d['arm'], d['rail_assembly'], d['wrist']
    upper, fore = arm['upper_arm_m'], arm['forearm_m']
    by_name = {b['name']: b for b in seed['bodies']}
    wx, wy, wz = d['wig']['center_offset_from_elbow_upper_arm_local_m']
    mapping = {
        'carriage': ('rail_carriage', (0, 0, rail['carriage_xyz'][2]/2)),
        'pedestal': ('base_link', (0, 0, by_name['pedestal']['dimensions_m'][2]/2)),
        'shoulder_housing': ('shoulder_yaw', (0, 0, 0)),
        'upper_arm': ('upper_arm', (upper/2, 0, 0)),
        'elbow_housing': ('upper_arm', (upper, 0, 0)),
        'forearm': ('forearm', (fore/2, 0, 0)),
        'coupling': ('tool_mount', (wrist['coupling_length']/2, 0, 0)),
        'holder': ('attachment_face', (wrist['holder_length']/2, 0, 0)),
        'pen': ('holder_end', (wrist['exposed_pen_length']/2, 0, 0)),
        'wig': ('upper_arm', (upper+wx, wy, wz)),
    }
    entries = []
    for body in seed['bodies']:
        name, mass = body['name'], body['mass_kg']
        inertia = _principal(body['shape'], mass, body['dimensions_m'])
        if name == 'wrist_assembly':
            for frame in ('wrist_roll', 'wrist_pitch', 'wrist_center'):
                entries.append(dict(id=frame, seed=name, frame=frame, mass_kg=mass/3,
                                    com_m=(0, 0, 0), principal_kg_m2=[v/3 for v in inertia],
                                    owner='02', temporary_payload=False))
        else:
            frame, com = mapping[name]
            temporary = name in ('holder', 'pen')
            entries.append(dict(id=name, seed=name, frame=frame, mass_kg=mass, com_m=com,
                                principal_kg_m2=inertia, owner='05' if temporary else '02',
                                temporary_payload=temporary))
    return entries


def _aggregate(entries):
    """Per-frame full inertia at combined COM; seed axes are frame-aligned."""
    groups = {}
    for entry in entries:
        groups.setdefault(entry['frame'], []).append(entry)
    result = []
    for frame, bodies in groups.items():
        mass = sum(b['mass_kg'] for b in bodies)
        com = [sum(b['mass_kg']*b['com_m'][i] for b in bodies)/mass for i in range(3)]
        tensor = [[0.]*3 for _ in range(3)]
        for b in bodies:
            r = [a-c for a, c in zip(b['com_m'], com)]
            norm2 = sum(x*x for x in r)
            for i in range(3):
                for j in range(3):
                    delta = i == j
                    tensor[i][j] += (b['principal_kg_m2'][i]*delta +
                                     b['mass_kg']*(norm2*delta-r[i]*r[j]))
        result.append(dict(frame=frame, mass_kg=mass, com_m=com, inertia_kg_m2=tensor,
                           constituent_ids=[b['id'] for b in bodies]))
    return result


def properties_bytes(source: Path, seed_path: Path, preset: str,
                     orientation: str, tilt_rad: float) -> bytes:
    """Serialize a sidecar bound to exact geometry, seed and kinematic bytes."""
    g = load_geometry(source)
    c = canvas(g, preset, orientation, tilt_rad)
    data = _read(source, GEOMETRY_HASH)
    seed = _read(seed_path, SEED_HASH)
    model = description_bytes(source, preset, orientation, tilt_rad)
    ledger = _ledger(data, seed)
    value = dict(format=FORMAT, geometry_sha256=g.sha256, geometry_revision=g.revision,
                 dynamics_seed_sha256=SEED_HASH, kinematics_sha256=sha256(model).hexdigest(),
                 canvas_configuration=json.loads(model)['canvas_configuration'],
                 runtime_ready=False, collision_proxies=_collision(data, c),
                 mass_ledger=ledger, link_inertias=_aggregate(ledger),
                 effort_limits=None, omitted=['flange_stem_shape', 'guide_detail',
                     'mount_plate_thickness', 'actual_tool_contact', 'collision_pair_policy',
                     'actuators', 'continuous_clearance', 'runtime_state'])
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+'\n').encode('utf-8')


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--geometry', type=Path, default=GEOMETRY_PATH)
    parser.add_argument('--seed', type=Path, default=SEED_PATH)
    parser.add_argument('--preset', required=True)
    parser.add_argument('--orientation', choices=('portrait', 'landscape'), required=True)
    parser.add_argument('--tilt-rad', type=float, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    try:
        raw = properties_bytes(args.geometry, args.seed, args.preset, args.orientation,
                               args.tilt_rad)
        with args.output.open('xb') as stream:
            stream.write(raw)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(f'{sha256(raw).hexdigest()}  {args.output}')


if __name__ == '__main__':
    main()
