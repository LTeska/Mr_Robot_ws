"""Static asset audit and visual-only SDF parser fixtures; never a runtime world."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import math
from pathlib import Path
import xml.etree.ElementTree as ET

BLOCK = 'assets/studio/blockout-v1'
STYLE = 'assets/studio/styled-v1'
CAMERA = 'assets/studio/camera-review-v1/camera_review.json'
PINS = {
    BLOCK + '/provenance.json': '0321d003611f4c7488b8ca7707d2a91f6a514e82c9f9ecafc285c382f9abecd4',
    STYLE + '/manifest.json': 'e0ceb38fb449d113907f5f265129ef39f9039811bd3604f90ff8a79c972811ed',
    CAMERA: 'cf8d0ba00e434e846cc006b86d4e6d09d85f7ebc95f2e6528c7d3b1506a8dde5',
}


def checked_path(repo, name):
    p = repo / name
    if not p.resolve().is_relative_to(repo.resolve()) or p.resolve() != p.absolute():
        raise ValueError(f'unsafe path: {name}')
    return p


def record(repo, name):
    data = checked_path(repo, name).read_bytes()
    return dict(path=name, bytes=len(data), sha256=sha256(data).hexdigest())


def dump(data):
    return (json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def lines(path):
    for line in path.read_text(encoding='utf-8').splitlines():
        parts = line.split('#', 1)[0].split()
        if parts:
            yield parts[0], parts[1:]


def triple(values):
    if len(values) != 3:
        raise ValueError('expected three coordinates')
    result = tuple(map(float, values))
    if not all(map(math.isfinite, result)):
        raise ValueError('non-finite coordinate')
    return result


def read_mesh(obj, mtl):
    """Strict subset used by our own procedural assets, not a general OBJ importer."""
    materials, name = {}, None
    for op, args in lines(mtl):
        if op == 'newmtl' and len(args) == 1 and args[0] not in materials:
            name = args[0]
            materials[name] = None
        elif op == 'Kd' and name is not None and materials[name] is None:
            rgb = triple(args)
            if not all(0 <= c <= 1 for c in rgb):
                raise ValueError('diffuse color outside unit range')
            materials[name] = rgb
        else:
            raise ValueError(f'unsupported MTL statement: {op}')
    if not materials or any(v is None for v in materials.values()):
        raise ValueError('incomplete materials')
    vertices, faces = [], []
    material, library = None, False
    for op, args in lines(obj):
        if op == 'mtllib' and args == [mtl.name] and not library:
            library = True
        elif op == 'o' and len(args) == 1:
            continue
        elif op == 'v':
            vertices.append(triple(args))
        elif op == 'usemtl' and len(args) == 1 and args[0] in materials:
            material = args[0]
        elif op == 'f' and material is not None and len(args) >= 3:
            ids = tuple(int(i)-1 for i in args)
            if len(set(ids)) != len(ids) or any(i < 0 or i >= len(vertices) for i in ids):
                raise ValueError('invalid face indices')
            faces.append((material, ids))
        else:
            raise ValueError(f'unsupported OBJ statement: {op}')
    if not library or not faces or not vertices:
        raise ValueError('incomplete OBJ')
    return vertices, faces, materials


def mesh_summary(obj, mtl):
    vertices, faces, materials = read_mesh(obj, mtl)
    used = {i for _, ids in faces for i in ids}
    axes = list(zip(*(vertices[i] for i in used)))
    return dict(vertices=len(vertices), unused_vertices=len(vertices)-len(used), faces=len(faces),
                bounds_m=[list(map(min, axes)), list(map(max, axes))],
                faces_by_material=dict(Counter(mat for mat, _ in faces)), materials=materials)


def audit(repo):
    # Shared dependencies are only required by offline audit, not Blender's bundled Python.
    from mr_robot_interfaces import Validator, verify_artifact
    from .blockout import DIGEST
    from .cameras import verify_inputs
    from .visuals import specifications

    repo = repo.resolve()
    for name, expected in PINS.items():
        if record(repo, name)['sha256'] != expected:
            raise ValueError(f'stale review artifact: {name}')
    verify_inputs(repo)
    block = json.loads((repo / BLOCK / 'provenance.json').read_bytes())
    style = json.loads((repo / STYLE / 'manifest.json').read_bytes())
    camera = json.loads((repo / CAMERA).read_bytes())
    layout = json.loads((repo / BLOCK / 'layout.json').read_bytes())
    fixture = json.loads((repo / BLOCK / 'studio_manifest.fixture.json').read_bytes())
    inventory = {name: record(repo, name) for name in PINS}
    for base, manifest in ((BLOCK, block), ('assets', style)):
        if manifest['geometry_sha256'] != DIGEST or manifest['external_assets']:
            raise ValueError('geometry or provenance mismatch')
        for entry in manifest['assets']:
            name = f'{base}/{entry["path"]}'
            actual = record(repo, name)
            if name in inventory or actual != {**entry, 'path': name}:
                raise ValueError(f'asset mismatch: {name}')
            inventory[name] = actual
    roots = (BLOCK, STYLE, 'assets/robot/visual-v1', 'assets/tools/visual-v1',
             'assets/studio/camera-review-v1')
    on_disk = {p.relative_to(repo).as_posix() for root in roots
               for p in (repo / root).rglob('*') if p.is_file() or p.is_symlink()}
    if on_disk != set(inventory):
        raise ValueError('asset inventory contains missing or unlisted paths')
    Validator(repo).validate_v1_request(fixture)
    verify_artifact(repo, fixture['geometry'])
    if (layout['runtime_ready'] or style['runtime_ready'] or camera['runtime_ready']
            or camera['rendered'] or layout['artwork_source'] is not None
            or style['studio']['artwork_source'] is not None or fixture['junctions']):
        raise ValueError('unexpected runtime or artwork authority')
    for station in fixture['stations']:
        if (station['permitted_operations'] or station['approach_pose_id'] != 'UNRESOLVED_APPROACH'
                or station['departure_pose_id'] != 'UNRESOLVED_DEPARTURE'):
            raise ValueError('dispatchable station fixture')
    specs = {spec['id']: spec['frame_id'] for spec in specifications()}
    if {b['mechanical_proxy_ref']: b['frame_id'] for b in style['bindings']} != specs:
        raise ValueError('mechanical binding mismatch')
    bindings = [dict(asset='studio/blockout-v1/blockout.obj',
                     material='studio/blockout-v1/blockout.mtl', frame_id='world',
                     mesh_to_frame=layout['mesh_to_world']), style['studio'], *style['bindings']]
    meshes = []
    for binding in bindings:
        obj, mtl = ('assets/' + binding[k] for k in ('asset', 'material'))
        if obj not in inventory or mtl not in inventory:
            raise ValueError('unlisted mesh binding')
        tf = binding['mesh_to_frame']
        if tf != {'translation_m': [0, 0, 0],
                  'rotation_row_major': [[1, 0, 0], [0, 1, 0], [0, 0, 1]]}:
            raise ValueError('unexpected mesh-to-frame transform')
        meshes.append(dict(obj=obj, mtl=mtl, frame_id=binding['frame_id'], mesh_to_frame=tf,
                           **mesh_summary(repo / obj, repo / mtl)))
    return dict(format='mr-robot-studio-compatibility-review/1', geometry_sha256=DIGEST,
                interchange_target='1.0.0', runtime_ready=False, rendered=False,
                rights_status=style['rights_status'], inventory=sorted(inventory.values(),
                    key=lambda item: item['path']), meshes=meshes,
                native_blender='not_run', native_gazebo_mesh_load='not_run',
                station_dispatch='disabled', sdf_purpose='parser-only; never launch')


def sdf_fixture(repo, mesh):
    """One isolated visual per descriptor, no assembly, collision or plugin."""
    sdf = ET.Element('sdf', version='1.12')
    model = ET.SubElement(sdf, 'model', name='studio_visual_parser_fixture')
    ET.SubElement(model, 'static').text = 'true'
    link = ET.SubElement(model, 'link', name='isolated_mesh')
    visual = ET.SubElement(link, 'visual', name='visual_only')
    geometry = ET.SubElement(visual, 'geometry')
    element = ET.SubElement(geometry, 'mesh')
    ET.SubElement(element, 'uri').text = checked_path(repo.resolve(), mesh['obj']).as_uri()
    ET.SubElement(element, 'scale').text = '1 1 1'
    ET.indent(sdf)
    return ET.tostring(sdf, encoding='utf-8', xml_declaration=True) + b'\n'


def generate(repo, output, sdf_output=None):
    result = audit(repo)
    output.mkdir(parents=False, exist_ok=False)
    (output / 'compatibility.json').write_bytes(dump(result))
    if sdf_output is not None:
        sdf_output.mkdir(parents=False, exist_ok=False)
        for mesh in result['meshes']:
            name = Path(mesh['obj']).stem
            (sdf_output / f'{name}.sdf').write_bytes(sdf_fixture(repo, mesh))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo-root', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--sdf-output', type=Path)
    args = parser.parse_args()
    generate(args.repo_root, args.output, args.sdf_output)


if __name__ == '__main__':
    main()
