"""Run only inside approved Blender background mode; no rendering or .blend output."""
import argparse
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Vector
from bpy_extras.object_utils import world_to_camera_view

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mr_robot_studio.compatibility import CAMERA, dump, read_mesh, record  # noqa: E402

TOL = 5e-6  # m, Blender float32 at room scale; not collision tolerance.


def compare_faces(expected, actual):
    """Match face polygons by material and cyclic vertex order, with float tolerance."""
    def key(mat, points):
        center = [sum(p[i] for p in points)/len(points) for i in range(3)]
        return (mat, len(points), *(math.floor(x/TOL) for x in center))

    from itertools import product
    buckets = defaultdict(list)
    for mat, points in expected:
        buckets[key(mat, points)].append(points)
    for mat, points in actual:
        material, n, x, y, z = key(mat, points)
        match = None
        for dx, dy, dz in product((-1, 0, 1), repeat=3):
            bucket = buckets[material, n, x+dx, y+dy, z+dz]
            for i, candidate in enumerate(bucket):
                if any(all(math.dist(p, candidate[(j+shift) % n]) <= TOL
                           for j, p in enumerate(points)) for shift in range(n)):
                    match = bucket, i
                    break
            if match is not None:
                break
        if match is None:
            raise ValueError(f'unmatched native face: {mat} {points}')
        match[0].pop(match[1])
    if any(buckets.values()):
        raise ValueError('missing native faces')


def check_mesh(repo, mesh):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    vertices, faces, _ = read_mesh(repo / mesh['obj'], repo / mesh['mtl'])
    status = bpy.ops.wm.obj_import(filepath=str(repo / mesh['obj']),
                                  forward_axis='Y', up_axis='Z', global_scale=1.0)
    if status != {'FINISHED'}:
        raise ValueError(f'OBJ import failed: {status}')
    actual = []
    for obj in bpy.context.scene.objects:
        if obj.type != 'MESH':
            raise ValueError(f'unexpected object type: {obj.type}')
        for face in obj.data.polygons:
            mat = obj.material_slots[face.material_index].material
            if mat is None:
                raise ValueError('missing native material')
            points = [tuple(obj.matrix_world @ obj.data.vertices[i].co) for i in face.vertices]
            actual.append((mat.name, points))
    expected = [(mat, [vertices[i] for i in ids]) for mat, ids in faces]
    if Counter(m for m, _ in actual) != Counter(m for m, _ in expected):
        raise ValueError(f'native face/material counts differ: {mesh["obj"]}')
    compare_faces(expected, actual)
    return dict(obj=mesh['obj'], faces=len(actual), status='pass', tolerance_m=TOL)


def check_cameras(repo):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
    scene.render.resolution_percentage = 100
    scene.render.pixel_aspect_x = scene.render.pixel_aspect_y = 1
    camera = bpy.data.objects.new('review_camera', bpy.data.cameras.new('review_camera'))
    scene.collection.objects.link(camera)
    scene.camera = camera
    report = json.loads((repo / CAMERA).read_bytes())
    results = []
    for cfg in report['configurations']:
        for view in cfg['views']:
            c = view['camera']
            camera.data.type = 'PERSP'
            camera.data.sensor_fit = 'HORIZONTAL'
            camera.data.sensor_width = c['sensor_width_m']*1000
            camera.data.lens = c['focal_length_m']*1000
            camera.data.clip_start, camera.data.clip_end = c['near_m'], c['far_m']
            camera.data.shift_x = camera.data.shift_y = 0
            camera.matrix_world = Matrix(c['blender_to_world_rotation']).to_4x4()
            camera.location = c['position_world_m']
            bpy.context.view_layer.update()
            # Optical points at known normalized coordinates, then compare native projection.
            rot = Matrix(c['optical_to_world_rotation'])
            origin = Vector(c['position_world_m'])
            worst = 0.
            for x, y, z in ((0, 0, 1), (.7, -.6, 2), (-.8, .5, 3)):
                p = origin + rot @ Vector((x*z*c['sensor_width_m']/(2*c['focal_length_m']),
                                          y*z*c['sensor_height_m']/(2*c['focal_length_m']), z))
                native = world_to_camera_view(scene, camera, p)
                worst = max(worst, abs(2*native.x-1-x), abs(1-2*native.y-y), abs(native.z-z))
            if worst > 2e-5:
                raise ValueError(f'native camera projection mismatch: {c["camera_id"]} {worst}')
            results.append(dict(preset=cfg['canvas']['preset'], orientation=cfg['canvas']['orientation'],
                                tilt_deg=cfg['tilt_deg'], camera_id=c['camera_id'],
                                max_error=worst, status='pass'))
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo-root', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    repo = args.repo_root.resolve()
    report = json.loads((repo / 'assets/studio/compatibility-v1/compatibility.json').read_bytes())
    for entry in report['inventory']:
        if record(repo, entry['path']) != entry:
            raise ValueError(f'stale native import input: {entry["path"]}')
    result = dict(blender_version=bpy.app.version_string, python_version=sys.version,
                  build_hash=bpy.app.build_hash.decode(), rendered=False, runtime_ready=False,
                  meshes=[check_mesh(repo, mesh) for mesh in report['meshes']],
                  cameras=check_cameras(repo))
    with args.output.open('xb') as out:
        out.write(dump(result))
    print(f'PASS: {len(result["meshes"])} meshes, {len(result["cameras"])} camera projections')


if __name__ == '__main__':
    main()
