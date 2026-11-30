import json
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET

import pytest
from mr_robot_studio.compatibility import audit, generate, read_mesh, record, sdf_fixture

ROOT = Path(__file__).resolve().parents[3]
REPORT = ROOT / 'assets/studio/compatibility-v1/compatibility.json'


@pytest.fixture(scope='module')
def result():
    return audit(ROOT)


def test_inventory(result):
    assert len(result['inventory']) == 33
    assert len(result['meshes']) == 14
    assert sum(m['faces'] for m in result['meshes']) == 2240
    assert {m['obj']: m['unused_vertices'] for m in result['meshes'] if m['unused_vertices']} == {
        'assets/studio/styled-v1/studio.obj': 4}
    assert not result['runtime_ready'] and not result['rendered']
    assert result['native_blender'] == result['native_gazebo_mesh_load'] == 'not_run'
    assert result['station_dispatch'] == 'disabled'
    assert result['rights_status'] == 'pending_owner_review_not_release_cleared'
    for entry in result['inventory']:
        assert record(ROOT, entry['path']) == entry


def test_regeneration(tmp_path):
    generate(ROOT, tmp_path/'audit', tmp_path/'sdf')
    assert (tmp_path/'audit/compatibility.json').read_bytes() == REPORT.read_bytes()
    assert len(list((tmp_path/'sdf').glob('*.sdf'))) == 14
    with pytest.raises(FileExistsError):
        generate(ROOT, tmp_path/'audit')


@pytest.mark.parametrize('index', range(14))
def test_sdf_parser_fixture(result, index):
    mesh = result['meshes'][index]
    root = ET.fromstring(sdf_fixture(ROOT, mesh))
    assert root.tag == 'sdf'
    assert root.findtext('model/static') == 'true'
    assert root.findtext('.//mesh/uri') == (ROOT/mesh['obj']).as_uri()
    assert root.findtext('.//mesh/scale') == '1 1 1'
    assert len(root.findall('.//visual')) == 1
    for tag in ('world', 'collision', 'joint', 'plugin', 'inertial', 'sensor'):
        assert root.find(f'.//{tag}') is None


@pytest.mark.parametrize('mutation', ['texture', 'nonfinite', 'bad_index', 'unknown_material',
                                      'wrong_library', 'incomplete_mtl'])
def test_strict_mesh(tmp_path, mutation):
    obj = 'mtllib x.mtl\nv 0 0 0\nv 1 0 0\nv 0 1 0\nusemtl good\nf 1 2 3\n'
    mtl = 'newmtl good\nKd .2 .3 .4\n'
    if mutation == 'texture':
        mtl += 'map_Kd image.png\n'
    elif mutation == 'nonfinite':
        obj = obj.replace('v 1 0 0', 'v nan 0 0')
    elif mutation == 'bad_index':
        obj = obj.replace('f 1 2 3', 'f 1 2 4')
    elif mutation == 'unknown_material':
        obj = obj.replace('usemtl good', 'usemtl bad')
    elif mutation == 'wrong_library':
        obj = obj.replace('x.mtl', '../x.mtl')
    else:
        mtl = 'newmtl good\n'
    (tmp_path/'x.obj').write_text(obj)
    (tmp_path/'x.mtl').write_text(mtl)
    with pytest.raises(ValueError):
        read_mesh(tmp_path/'x.obj', tmp_path/'x.mtl')


@pytest.mark.parametrize('mutation', ['payload', 'extra', 'manifest', 'symlink'])
def test_reject_stale_inventory(tmp_path, result, mutation):
    from mr_robot_studio.cameras import PINS
    paths = {e['path'] for e in result['inventory']} | set(PINS)
    for path in paths:
        dest = tmp_path/path
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT/path, dest)
    target = tmp_path/'assets/studio/blockout-v1/blockout.obj'
    if mutation == 'payload':
        target.write_bytes(target.read_bytes()+b'\n')
    elif mutation == 'extra':
        target.with_suffix('.extra').write_text('unexpected')
    elif mutation == 'manifest':
        path = tmp_path/'assets/studio/blockout-v1/provenance.json'
        path.write_bytes(path.read_bytes()+b'\n')
    else:
        target.unlink()
        target.symlink_to(ROOT/'assets/studio/blockout-v1/blockout.obj')
    with pytest.raises(ValueError):
        audit(tmp_path)


def test_report_has_no_runtime_claim():
    report = json.loads(REPORT.read_bytes())
    assert report['sdf_purpose'] == 'parser-only; never launch'
