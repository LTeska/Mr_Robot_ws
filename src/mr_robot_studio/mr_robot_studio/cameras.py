"""Nominal camera optics and sampled offline visibility; not a render or runtime pose."""
import argparse
from hashlib import sha256
import itertools
import json
import math
from pathlib import Path

from mr_robot_interfaces import canonical_bytes

from .blockout import CAMERAS, DIGEST, PRESETS, build, transform
from .visuals import AUTHORITIES, specifications

MANIFEST = 'assets/studio/styled-v1/manifest.json'
MOCKS = 'src/mr_robot_studio/fixtures/camera_mock_poses.json'
KINEMATICS = 'src/mr_robot_description/mr_robot_description/kinematics.py'
PINS = {**AUTHORITIES,
        'docs/interfaces/ICD-001-draft-frames.md':
            '6453061d2e384811a936d87dd5f4b50f270fe9bea90bc175dabc68b9f9695af0',
        KINEMATICS: '1c8813e25c00ca19192ccee14fd72c484ceeb6afdaa3bd4b05d18bc947356deb',
        MANIFEST: 'e0ceb38fb449d113907f5f265129ef39f9039811bd3604f90ff8a79c972811ed',
        MOCKS: '7a55031e02a37f8a2345c0c3935194eabc9766c79a25eba968c4786a2fa64c96'}
LENSES_MM = {'wide': 24., 'detail': 35., 'overhead': 32.}
SENSOR_M = (.036, .036*9/16)
NEAR_M, FAR_M = .05, 30.
EPS = 1e-8
TILTS_DEG = (0, 30, 45, 60, 90)


def sub(a, b):
    return tuple(x-y for x, y in zip(a, b))


def dot(a, b):
    return sum(x*y for x, y in zip(a, b))


def cross(a, b):
    return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])


def unit(v):
    n = math.hypot(*v)
    if not math.isfinite(n) or n < EPS:
        raise ValueError('degenerate camera direction')
    return tuple(x/n for x in v)


def transpose(r):
    return tuple(zip(*r))


def world_point(layout, frame, p):
    while frame != 'world':
        f = layout['frames'][frame]
        p = transform(f['translation_m'], f['rotation_row_major'], p)
        frame = f['parent']
    return p


def world_frame(layout, frame):
    t = world_point(layout, frame, (0, 0, 0))
    axes = [sub(world_point(layout, frame, axis), t) for axis in
            ((1, 0, 0), (0, 1, 0), (0, 0, 1))]
    return t, transpose(axes)


def look_at(position, target, up):
    forward = unit(sub(target, position))
    right = unit(cross(forward, up))
    down = cross(forward, right)
    optical = transpose((right, down, forward))
    # Blender local +X right, +Y up, -Z forward; active world-from-local.
    blender = tuple((r[0], -r[1], -r[2]) for r in optical)
    return optical, blender


def camera(layout, name):
    position = next(c['position_world_m'] for c in layout['cameras'] if c['camera_id'] == name)
    target = (5.6, 3.7, 1.35) if name == 'wide' else world_point(layout, 'canvas', (0, 0, 0))
    up = (0, 1, 0) if name == 'overhead' else (0, 0, 1)
    optical, blender = look_at(position, target, up)
    return dict(camera_id=name, position_world_m=position, target_world_m=target,
                up_hint_world=up, optical_to_world_rotation=optical,
                blender_to_world_rotation=blender, focal_length_m=LENSES_MM[name]/1000,
                sensor_width_m=SENSOR_M[0], sensor_height_m=SENSOR_M[1],
                near_m=NEAR_M, far_m=FAR_M, aspect_ratio=[16, 9],
                sensor_fit='horizontal', runtime_verified=False)


def project(cam, p):
    q = sub(p, cam['position_world_m'])
    x, y, z = (dot(a, q) for a in transpose(cam['optical_to_world_rotation']))
    if z <= EPS:
        return None
    f = cam['focal_length_m']
    return (2*f*x/(z*cam['sensor_width_m']), 2*f*y/(z*cam['sensor_height_m']), z)


def in_frame(p):
    return p is not None and abs(p[0]) <= 1+EPS and abs(p[1]) <= 1+EPS and NEAR_M <= p[2] <= FAR_M


def bounds(points):
    if any(p is None for p in points):
        return None
    return [min(p[0] for p in points), min(p[1] for p in points),
            max(p[0] for p in points), max(p[1] for p in points)]


def corners(lo, hi):
    return itertools.product(*zip(lo, hi))


def box_intersects(origin, target, lo, hi):
    """Closed box vs open-ended viewing segment; exclude target surface itself."""
    near, far = 0., 1-EPS
    for o, p, a, b in zip(origin, target, lo, hi):
        d = p-o
        if abs(d) < 1e-14:
            if o < a or o > b:
                return False
            continue
        t0, t1 = sorted(((a-o)/d, (b-o)/d))
        near, far = max(near, t0), min(far, t1)
        if near > far:
            return False
    return far >= near


def static_boxes(layout):
    return [(o['id'], *world_frame(layout, o['frame_id']), o['min_m'], o['max_m'])
            for o in layout['objects']]


def robot_boxes(mock):
    result = []
    for s in specifications():
        c = s['center_m']
        if s['shape'] == 'box':
            half = tuple(v/2 for v in s['size_m'])
        elif s['shape'] == 'sphere':
            half = (s['radius_m'],)*3
        else:
            half = (s['length_m']/2, s['radius_m'], s['radius_m'])
        lo, hi = (sub(c, half), tuple(a+b for a, b in zip(c, half)))
        f = mock['frames'][s['frame_id']]
        result.append((s['id'], f['translation_m'], f['rotation_row_major'], lo, hi))
    return result


def blockers(origin, point, boxes):
    result = []
    for name, t, r, lo, hi in boxes:
        rt = transpose(r)
        a = tuple(dot(row, sub(origin, t)) for row in rt)
        b = tuple(dot(row, sub(point, t)) for row in rt)
        if box_intersects(a, b, lo, hi):
            result.append(name)
    return result


def visibility(layout, cam, extra=()):
    cfg = layout['canvas_configuration']
    w, h = cfg['width_m'], cfg['height_m']
    center = world_point(layout, 'canvas', (0, 0, 0))
    normal = sub(world_point(layout, 'canvas', (0, 0, 1)), center)
    facing = dot(normal, unit(sub(cam['position_world_m'], center)))
    face = 'front' if facing > EPS else 'back' if facing < -EPS else 'edge_on'
    points = [world_point(layout, 'canvas', (u, v, 0))
              for u, v in itertools.product((-w/2, w/2), (-h/2, h/2))]
    projected = [project(cam, p) for p in points]
    static = static_boxes(layout)
    counts = dict(out_of_frame=0, non_front=0, static_blocked=0, robot_blocked=0, clear=0)
    hits = set()
    # Fixed 5x5 interior cell centers: not pixel area or continuous coverage.
    for i, j in itertools.product(range(5), repeat=2):
        p = world_point(layout, 'canvas', (w*((i+.5)/5-.5), h*((j+.5)/5-.5), 0))
        if face != 'front':
            counts['non_front'] += 1
        elif not in_frame(project(cam, p)):
            counts['out_of_frame'] += 1
        else:
            a = blockers(cam['position_world_m'], p, static)
            b = blockers(cam['position_world_m'], p, extra)
            hits.update('studio:'+n for n in a)
            hits.update('robot:'+n for n in b)
            if a:
                counts['static_blocked'] += 1
            elif b:
                counts['robot_blocked'] += 1
            else:
                counts['clear'] += 1
    return dict(face=face, facing_cosine=facing, all_corners_in_frame=all(map(in_frame, projected)),
                canvas_ndc_bounds=bounds(projected), sample_counts=counts, blockers=sorted(hits))


def silhouette(cam, boxes):
    def envelope(items):
        points = [project(cam, transform(t, r, p)) for _, t, r, lo, hi in items
                  for p in corners(lo, hi)]
        return dict(ndc_bounds=bounds(points), all_box_corners_in_frame=all(map(in_frame, points)))
    return dict(robot=envelope(boxes), wig=envelope([b for b in boxes if b[0] == 'wig']))


def verify_inputs(repo):
    for path, digest in PINS.items():
        if sha256((repo/path).read_bytes()).hexdigest() != digest:
            raise ValueError('STALE_REVISION: '+path)
    manifest = json.loads((repo/MANIFEST).read_bytes())
    for asset in manifest['assets']:
        data = (repo/'assets'/asset['path']).read_bytes()
        if len(data) != asset['bytes'] or sha256(data).hexdigest() != asset['sha256']:
            raise ValueError('STALE_ASSET: '+asset['path'])
    return json.loads((repo/MOCKS).read_bytes())


def rounded(value):
    if isinstance(value, float):
        return round(value, 9)+0.
    if isinstance(value, dict):
        return {k: rounded(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [rounded(v) for v in value]
    return value


def review(repo):
    mocks = verify_inputs(repo)
    configurations, dynamic_mock_reviews = [], []
    for preset, orientation, angle in itertools.product(PRESETS, ('landscape', 'portrait'), TILTS_DEG):
        layout = build(repo, preset, orientation, math.radians(angle))
        results = []
        for name in CAMERAS:
            cam = camera(layout, name)
            results.append(dict(camera=cam, visibility=visibility(layout, cam)))
            if preset == 'masterwork' and orientation == 'landscape' and angle in (0, 90):
                for mock in mocks['poses']:
                    boxes = robot_boxes(mock)
                    dynamic_mock_reviews.append(dict(tilt_deg=angle, camera_id=name, mock_id=mock['id'],
                        visibility=visibility(layout, cam, boxes), silhouette=silhouette(cam, boxes)))
        configurations.append(dict(canvas=layout['canvas_configuration'], tilt_deg=angle, views=results))
    return rounded(dict(format='mr-robot-studio-camera-review/1', interchange_target='1.0.0',
        geometry_sha256=DIGEST, input_sha256=PINS, runtime_ready=False, rendered=False,
        optical_axes='+X right, +Y down, +Z forward', blender_axes='+X right, +Y up, -Z forward',
        ndc_axes='+X right, +Y down; range [-1,1]', samples_per_view=25,
        visibility_method='interior samples, studio OBBs, conservative robot proxy enclosing OBBs',
        configurations=configurations, synthetic_pose_reviews=dynamic_mock_reviews,
        limitations=['not pixel visibility or continuous pose coverage', 'not collision or motion evidence',
                     'front wall and ceiling omitted', 'non-flat styled assets not delivered',
                     'wig mount and nominal tool bindings unverified', 'no lighting, lens distortion or native render']))


def generate(repo, output):
    data = canonical_bytes(review(repo))
    output.mkdir(parents=False, exist_ok=False)
    (output/'camera_review.json').write_bytes(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo-root', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    generate(args.repo_root, args.output)


if __name__ == '__main__':
    main()
