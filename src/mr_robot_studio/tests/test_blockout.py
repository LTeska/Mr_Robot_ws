import hashlib
import json
import math
from pathlib import Path

import pytest
from mr_robot_interfaces import Validator, verify_artifact
from mr_robot_studio.blockout import (
    GEOMETRY, PRESETS, build, generate, mesh_bytes, rail_position, study_to_world,
    plan_to_world, transform,
)

ROOT = Path(__file__).resolve().parents[3]


@pytest.mark.parametrize('preset', PRESETS)
@pytest.mark.parametrize('orientation', ['landscape', 'portrait'])
@pytest.mark.parametrize('tilt', [0, math.pi/6, math.pi/4, math.pi/3, math.pi/2])
def test_canvas(preset, orientation, tilt):
    layout = build(ROOT, preset, orientation, tilt)
    cfg = layout['canvas_configuration']
    w, h = PRESETS[preset][::(-1 if orientation == 'portrait' else 1)]
    assert (cfg['width_m'], cfg['height_m']) == (w, h)
    frame = layout['frames']['canvas']
    r = frame['rotation_row_major']
    u, v, n = zip(*r)
    cross = (u[1]*v[2]-u[2]*v[1], u[2]*v[0]-u[0]*v[2], u[0]*v[1]-u[1]*v[0])
    assert cross == pytest.approx(n, abs=1e-12)
    assert study_to_world(frame['translation_m']) == pytest.approx((5.6, 2.65, 1+.45*math.sin(tilt)))
    assert study_to_world(transform(frame['translation_m'], r, (0,0,1))) == pytest.approx(
        (5.6, 2.65+math.sin(tilt), 1+.45*math.sin(tilt)+math.cos(tilt)))
    for obj in layout['objects']:
        assert all(a < b for a,b in zip(obj['min_m'], obj['max_m']))
    assert sum(o['id'].startswith('clip_') for o in layout['objects']) == (2 if preset=='miniature' else 4)
    assert mesh_bytes(layout).count(b'usemtl blank_canvas\n') == 1
    assert layout['artwork_source'] is None
    assert not layout['runtime_ready']


def test_frames():
    assert rail_position(-1.3) == pytest.approx((4.3, 4.35, .15))
    assert rail_position(1.3) == pytest.approx((6.9, 4.35, .15))
    assert plan_to_world((5.6, 5.55, 0)) == pytest.approx((5.6, 2.65, 0))
    layout = build(ROOT,'masterwork','landscape',0)
    for camera, expected in zip(layout['cameras'], [(3.2,7.,2.5),(8.,5.15,2.1),(5.6,2.65,4.2)]):
        assert camera['position_world_m'] == pytest.approx(expected)


@pytest.mark.parametrize('value', [-1.301, 1.301, float('nan'), float('inf'), True, '0'])
def test_bad_rail(value):
    with pytest.raises(ValueError):
        rail_position(value)


@pytest.mark.parametrize('value', [-.01, 1.58, float('nan'), float('inf'), True, '0'])
def test_bad_tilt(value):
    with pytest.raises(ValueError):
        build(ROOT,'small','landscape',value)


def test_stale(tmp_path):
    path = tmp_path / GEOMETRY
    path.parent.mkdir(parents=True)
    path.write_bytes((ROOT/GEOMETRY).read_bytes()+b'\n')
    with pytest.raises(ValueError, match='STALE_REVISION'):
        generate(tmp_path,tmp_path/'out')
    assert not (tmp_path/'out').exists()


def test_bundle(tmp_path):
    a, b = tmp_path/'a', tmp_path/'b'
    generate(ROOT,a)
    generate(ROOT,b)
    committed = ROOT/'assets/studio/blockout-v1'
    assert {p.name for p in a.iterdir()} == {p.name for p in committed.iterdir()}
    for p in a.iterdir():
        assert p.read_bytes() == (b/p.name).read_bytes() == (committed/p.name).read_bytes()
    fixture = json.loads((a/'studio_manifest.fixture.json').read_bytes())
    Validator(ROOT).validate_v1_request(fixture)
    verify_artifact(ROOT, fixture['geometry'])
    assert not fixture['stations'][0]['permitted_operations']
    assert fixture['stations'][0]['approach_pose_id'].startswith('UNRESOLVED_')
    provenance = json.loads((a/'provenance.json').read_bytes())
    for entry in provenance['assets']:
        data = (a/entry['path']).read_bytes()
        assert len(data) == entry['bytes']
        assert hashlib.sha256(data).hexdigest() == entry['sha256']
    with pytest.raises(FileExistsError):
        generate(ROOT,a)
