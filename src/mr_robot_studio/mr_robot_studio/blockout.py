"""DOC-006 hash-bound, visual-only studio blockout (SI, Z up)."""
import argparse
import hashlib
import json
import math
from pathlib import Path

from mr_robot_interfaces import Validator, canonical_bytes

GEOMETRY = 'docs/mechanical/specifications/MR-01-mechanical-candidate.yaml'
DIGEST = '700c29e31b9155336e60f7488ddb282e731ce1b4c75c16df829ffdab7050ddef'
# Transcribed only from the exact hash above; no YAML dependency or alternate authority.
PRESETS = {'miniature': (.15, .15), 'small': (.4, .3), 'standard': (.8, .6),
           'large': (1.2, 1.), 'masterwork': (2., 1.5)}
CAMERAS = {'wide': (-2.65, -2.4, 2.5), 'detail': (-.8, 2.4, 2.1),
           'overhead': (1.7, 0., 4.2)}
IDENTITY = ((1., 0., 0.), (0., 1., 0.), (0., 0., 1.))
STUDY = ((0., 1., 0.), (-1., 0., 0.), (0., 0., 1.))


def transform(t: tuple, r: tuple, p: tuple) -> tuple:
    return tuple(t[i] + sum(r[i][j]*p[j] for j in range(3)) for i in range(3))


def study_to_world(p: tuple) -> tuple:
    return transform((5.6, 4.35, 0.), STUDY, p)


def plan_to_world(p: tuple) -> tuple:
    return (p[0], 8.2-p[1], p[2])


def rail_position(s: float) -> tuple:
    if type(s) not in (int, float) or not -1.3 <= s <= 1.3:
        raise ValueError('LIMIT: signed rail coordinate')
    return study_to_world((0., s, .15))


def build(repo: Path, preset: str, orientation: str, tilt_rad: float) -> dict:
    raw = (repo / GEOMETRY).read_bytes()
    if hashlib.sha256(raw).hexdigest() != DIGEST:
        raise ValueError('STALE_REVISION: MR-01 geometry')
    if preset not in PRESETS or orientation not in ('portrait', 'landscape'):
        raise ValueError('INVALID_INPUT: canvas configuration')
    if type(tilt_rad) not in (int, float) or not 0 <= tilt_rad <= math.pi/2:
        raise ValueError('LIMIT: canvas tilt')
    w, h = PRESETS[preset]
    if orientation == 'portrait':
        w, h = h, w
    c, s = math.cos(tilt_rad), math.sin(tilt_rad)
    z = 1 + .45*s
    frames = {'world': {'parent': None, 'translation_m': (0., 0., 0.),
                        'rotation_row_major': IDENTITY},
              'rail_base': {'parent': 'world', 'translation_m': (5.6, 4.35, 0.),
                            'rotation_row_major': STUDY},
              'canvas': {'parent': 'rail_base', 'translation_m': (1.7, 0., z),
                         'rotation_row_major': ((0., -c, -s), (1., 0., 0.), (0., -s, c))}}
    objects = []

    def box(name, frame, lo, hi, material, proxy=None):
        objects.append(dict(id=name, frame_id=frame, min_m=lo, max_m=hi,
                            material=material, mechanical_proxy_ref=proxy))

    # Visual-only room shell; front wall and ceiling omitted for offline viewing.
    box('floor', 'world', (0, 0, -.1), (9, 8.2, 0), 'wood')
    box('rear_wall', 'world', (0, 8.2, 0), (9, 8.3, 4.5), 'plaster')
    box('left_wall', 'world', (-.1, 0, 0), (0, 8.2, 4.5), 'plaster')
    box('right_wall', 'world', (9, 0, 0), (9.1, 8.2, 4.5), 'plaster')
    box('rail_bed', 'rail_base', (-.24, -1.7, 0), (.24, 1.7, .15), 'metal', 'rail_bed')
    box('panel_backing', 'canvas', (-w/2-.05, -h/2-.05, -.08),
        (w/2+.05, h/2+.05, 0), 'wood', 'panel_backing')
    # Blank face is a material partition of the backing top, not an added offset plane.
    for side, y in [('left', -1.2), ('right', 1.2)]:
        box('post_'+side, 'rail_base', (1.6, y-.07, .12), (1.8, y+.07, z),
            'wood', 'post_'+side)
        box('foot_'+side, 'rail_base', (1.45, y-.13, 0), (1.95, y+.13, .12),
            'wood', 'foot_'+side)
        low, high = sorted((y, math.copysign(w/2+.05, y)))
        box('trunnion_'+side, 'rail_base', (1.64, low, z-.06), (1.76, high, z+.06),
            'metal', 'trunnion_'+side)
        intervals = sorted((v-.04, v+.04) for v in (h/2-.08, -(h/2-.08)))
        groups = [('union', intervals[0][0], intervals[1][1])] if (
            intervals[1][0] <= intervals[0][1]) else [
                (str(i), a, b) for i, (a, b) in enumerate(intervals)]
        u = math.copysign(w/2+.025, y)
        for suffix, a, b in groups:
            name = f'clip_{side}_{suffix}'
            box(name, 'canvas', (u-.02, a, -.08), (u+.02, b, .015), 'metal', name)
    box('tool_pod', 'rail_base', (.77, -1.32, .12), (1.42, -1.07, .55), 'wood', 'tool_pod')
    box('storage_pod', 'rail_base', (.77, 1.07, .12), (1.12, 1.32, .55), 'wood', 'storage_pod')
    # Passive gallery blockout, within approved display footprint; height is visual proposal.
    box('gallery_display', 'world', (3.45, 7.65, 0), (8.35, 8.05, .85), 'wood')
    return dict(format='mr-robot-studio-offline/1', runtime_ready=False,
                geometry_revision='0.6.0', geometry_sha256=DIGEST,
                interchange_target='1.0.0', units='m_rad', room_m=[9., 8.2, 4.5],
                frames=frames, canvas_configuration=dict(preset=preset, orientation=orientation,
                    tilt_rad=tilt_rad, width_m=w, height_m=h), objects=objects,
                mesh_coordinates='world_z_up_m', mesh_to_world=dict(
                    translation_m=[0, 0, 0], rotation_row_major=IDENTITY),
                rail=dict(physical_x_m=[3.9, 7.3], signed_s_m=[-1.3, 1.3],
                          start_world_m=rail_position(-1.3), end_world_m=rail_position(1.3)),
                stations=[dict(station_id='artwork', frame_id='canvas',
                               allowed_rail_m=[-1.3, 1.3], permitted_operations=[],
                               approach_pose_id=None, departure_pose_id=None)],
                cameras=[dict(camera_id=k, position_world_m=study_to_world(v),
                              orientation=None, verified=False) for k, v in CAMERAS.items()],
                reservations_plan_xd_m=dict(host=[.3, .25, 1.95, 2.05],
                    loop=[3.55, 3.85, 7.65, 7.25], gallery=[3.45, .15, 8.35, .55],
                    paint=[8.2, 4.3, 8.85, 5.35], cleaning=[8.2, 5.6, 8.85, 6.65]),
                workstation_bounds_plan_xd_m=[4.25, 4.45, 6.95, 6.65],
                wig_envelope=dict(frame_id='wig_reference', size_m=[.36, .30, .22],
                                  mount_verified=False),
                artwork_source=None, collision_authority='Role 02; unchanged')


def mesh_bytes(layout: dict) -> bytes:
    """World-baked OBJ; each object has explicitly outward-wound faces."""
    lines = ['# Offline visual only; metres, Z up', 'mtllib blockout.mtl']
    index = 1
    frames = layout['frames']

    def world(frame, point):
        while frame != 'world':
            f = frames[frame]
            point = transform(f['translation_m'], f['rotation_row_major'], point)
            frame = f['parent']
        return point

    def emit(points, material):
        nonlocal index
        lines.extend('v '+ ' '.join(format(v, '.12g') for v in world(frame, p)) for p in points)
        lines.append('usemtl '+material)
        lines.append('f '+' '.join(str(i) for i in range(index, index+len(points))))
        index += len(points)

    for obj in layout['objects']:
        frame = obj['frame_id']
        a, b, c = obj['min_m']
        d, e, f = obj['max_m']
        lines.append('o '+obj['id'])
        vertices = [(a,b,c),(d,b,c),(d,e,c),(a,e,c),(a,b,f),(d,b,f),(d,e,f),(a,e,f)]
        faces = [(0,3,2,1),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7),(4,5,6,7)]
        for face in faces[:5] if obj['id'] == 'panel_backing' else faces:
            emit([vertices[i] for i in face], obj['material'])
        if obj['id'] == 'panel_backing':
            cfg = layout['canvas_configuration']
            w, h = cfg['width_m']/2, cfg['height_m']/2
            for x0,y0,x1,y1,mat in [(a,b,d,-h,'wood'),(a,h,d,e,'wood'),
                (a,-h,-w,h,'wood'),(w,-h,d,h,'wood'),(-w,-h,w,h,'blank_canvas')]:
                emit([(x0,y0,0),(x1,y0,0),(x1,y1,0),(x0,y1,0)], mat)
    return ('\n'.join(lines)+'\n').encode()


MATERIALS = b'''# Original procedural flat colors; no textures
newmtl wood
Kd 0.32 0.19 0.10
newmtl plaster
Kd 0.80 0.70 0.55
newmtl metal
Kd 0.25 0.27 0.29
newmtl blank_canvas
Kd 0.92 0.89 0.81
'''


def generate(repo: Path, output: Path, preset: str = 'masterwork',
             orientation: str = 'landscape', tilt_rad: float = 0.) -> None:
    layout = build(repo, preset, orientation, tilt_rad)
    # A schema-only fixture, deliberately NOT a runtime manifest. No dispatch permissions.
    fixture = dict(schema_version='1.0.0', kind='studio_manifest', studio_id='studio-offline-fixture',
                   revision='STUDIO-01A', geometry=dict(path=GEOMETRY, sha256=DIGEST,
                       bytes=(repo/GEOMETRY).stat().st_size),
                   stations=[dict(station_id='artwork', frame_id='canvas',
                       allowed_rail_m=[-1.3, 1.3], permitted_operations=[],
                       approach_pose_id='UNRESOLVED_APPROACH', departure_pose_id='UNRESOLVED_DEPARTURE')],
                   rail_segments=[dict(segment_id='v1_straight', geometry_type='straight',
                       length_m=2.6, pose_function_ref='signed_study_y', start_node='left',
                       end_node='right')], junctions=[], camera_ids=list(CAMERAS))
    Validator(repo).validate_v1_request(fixture)
    payloads = {'layout.json': canonical_bytes(json.loads(json.dumps(layout, allow_nan=False))), 'blockout.obj': mesh_bytes(layout),
                'blockout.mtl': MATERIALS, 'studio_manifest.fixture.json': canonical_bytes(fixture)}
    provenance = dict(format='studio-asset-provenance/1', geometry_sha256=DIGEST,
                      creator='Mr. Robot project, AI-assisted procedural implementation',
                      external_assets=[], status='pending_owner_review_not_release_cleared',
                      assets=[dict(path=k, sha256=hashlib.sha256(v).hexdigest(), bytes=len(v))
                              for k,v in sorted(payloads.items())])
    payloads['provenance.json'] = canonical_bytes(provenance)
    output.mkdir(parents=False, exist_ok=False)
    for name, data in payloads.items():
        (output/name).write_bytes(data)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo-root', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--preset', choices=PRESETS, default='masterwork')
    parser.add_argument('--orientation', choices=['landscape','portrait'], default='landscape')
    parser.add_argument('--tilt-rad', type=float, default=0.)
    a = parser.parse_args()
    generate(a.repo_root, a.output, a.preset, a.orientation, a.tilt_rad)


if __name__ == '__main__':
    main()
