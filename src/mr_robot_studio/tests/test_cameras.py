"""Review optical transforms and sampled visibility, not runtime camera behavior."""
import itertools
import json
import math
from pathlib import Path
import shutil

import pytest
from mr_robot_studio.blockout import CAMERAS, PRESETS, build, study_to_world, transform
from mr_robot_studio.cameras import (
    MANIFEST, MOCKS, PINS, box_intersects, camera, cross, dot, generate, in_frame,
    look_at, project, review, robot_boxes, transpose, verify_inputs, world_point,
)

ROOT = Path(__file__).resolve().parents[3]
REPORT = ROOT/'assets/studio/camera-review-v1/camera_review.json'


@pytest.fixture(scope='module')
def evidence():
    return review(ROOT)


@pytest.mark.parametrize('name', CAMERAS)
@pytest.mark.parametrize('angle', [0, 45, 90])
def test_camera_axes_and_anchor(name, angle):
    layout = build(ROOT, 'masterwork', 'landscape', math.radians(angle))
    cam = camera(layout, name)
    assert cam['position_world_m'] == study_to_world(CAMERAS[name])
    r, b = cam['optical_to_world_rotation'], cam['blender_to_world_rotation']
    for matrix in (r, b):
        x, y, z = transpose(matrix)
        assert cross(x, y) == pytest.approx(z, abs=1e-12)
        assert [dot(a, a) for a in (x, y, z)] == pytest.approx([1, 1, 1])
        assert [dot(x, y), dot(x, z), dot(y, z)] == pytest.approx([0, 0, 0], abs=1e-12)
    assert transpose(b)[0] == transpose(r)[0]
    assert transpose(b)[1] == tuple(-v for v in transpose(r)[1])
    assert transpose(b)[2] == tuple(-v for v in transpose(r)[2])
    assert project(cam, cam['target_world_m'])[:2] == pytest.approx((0, 0), abs=1e-12)
    assert project(cam, cam['position_world_m']) is None
    assert cam['runtime_verified'] is False


def test_projection_convention_and_clipping():
    cam = camera(build(ROOT, 'small', 'landscape', 0.), 'overhead')
    t, r = cam['position_world_m'], cam['optical_to_world_rotation']
    for nx, ny in itertools.product((-1., 0., 1.), repeat=2):
        z = 2.
        f = cam['focal_length_m']
        p = transform(t, r, (nx*z*cam['sensor_width_m']/(2*f), ny*z*cam['sensor_height_m']/(2*f), z))
        assert project(cam, p) == pytest.approx((nx, ny, z))
        assert in_frame(project(cam, p))
    for z in (-1., .01, 31.):
        assert not in_frame(project(cam, transform(t, r, (0., 0., z))))
    assert not in_frame(project(cam, transform(t, r, (3., 0., 1.))))


@pytest.mark.parametrize('target,up', [((0,0,0),(0,0,1)), ((0,0,1),(0,0,1))])
def test_degenerate_camera_rejected(target, up):
    with pytest.raises(ValueError):
        look_at((0,0,0), target, up)


@pytest.mark.parametrize('origin,target,hit', [
    ((-1,.5,.5),(2,.5,.5),True), ((-1,2,.5),(2,2,.5),False),
    ((-1,.5,.5),(0,.5,.5),False), ((-1,.5,.5),(-.1,.5,.5),False),
    ((.5,.5,.5),(2,.5,.5),True), ((-1,0,.5),(2,0,.5),True),
])
def test_segment_box(origin, target, hit):
    assert box_intersects(origin, target, (0,0,0), (1,1,1)) is hit


def test_review_complete_and_conservative(evidence):
    assert evidence['runtime_ready'] is evidence['rendered'] is False
    cfgs = evidence['configurations']
    assert {(c['canvas']['preset'], c['canvas']['orientation'], c['tilt_deg']) for c in cfgs} == set(
        itertools.product(PRESETS, ('landscape', 'portrait'), (0,30,45,60,90)))
    assert len(cfgs) == 50
    for c in cfgs:
        assert {v['camera']['camera_id'] for v in c['views']} == set(CAMERAS)
        for v in c['views']:
            vis = v['visibility']
            assert sum(vis['sample_counts'].values()) == 25
            assert vis['sample_counts']['robot_blocked'] == 0
            assert all(isinstance(n, int) and 0 <= n <= 25 for n in vis['sample_counts'].values())
            if c['tilt_deg'] == 90 and v['camera']['camera_id'] == 'overhead':
                assert vis['face'] == 'edge_on' and vis['sample_counts']['non_front'] == 25
    assert any(not v['visibility']['all_corners_in_frame'] for c in cfgs for v in c['views'])
    assert any(v['visibility']['sample_counts']['static_blocked'] for c in cfgs for v in c['views'])


def test_mock_coverage_and_occlusion(evidence):
    mocks = evidence['synthetic_pose_reviews']
    assert len(mocks) == 18
    assert {(m['tilt_deg'],m['camera_id'],m['mock_id']) for m in mocks} == set(
        itertools.product((0,90), CAMERAS, ('zero','left_raised','right_raised')))
    assert any(m['visibility']['sample_counts']['robot_blocked'] for m in mocks)
    assert any(not m['silhouette']['wig']['all_box_corners_in_frame'] for m in mocks)
    for m in mocks:
        assert sum(m['visibility']['sample_counts'].values()) == 25
        c = next(c for c in evidence['configurations'] if c['tilt_deg']==m['tilt_deg']
                 and c['canvas']['preset']=='masterwork' and c['canvas']['orientation']=='landscape')
        v = next(v['visibility'] for v in c['views'] if v['camera']['camera_id']==m['camera_id'])
        assert m['visibility']['sample_counts']['clear'] <= v['sample_counts']['clear']


def test_fixture_frames_and_wig_envelope():
    mocks = verify_inputs(ROOT)['poses']
    for m in mocks:
        assert len(robot_boxes(m)) == 12
        for f in m['frames'].values():
            x,y,z = transpose(f['rotation_row_major'])
            assert cross(x,y) == pytest.approx(z, abs=2e-12)
        t = m['frames']['rail_carriage']['translation_m']
        assert t == pytest.approx(study_to_world((0,m['rail_m'],.15)))
        wig = m['frames']['wig_reference']
        upper = m['frames']['upper_arm']
        assert wig['translation_m'] == pytest.approx(transform(
            upper['translation_m'],upper['rotation_row_major'],(1.35,0,.265)), abs=3e-12)
        assert wig['rotation_row_major'] == upper['rotation_row_major']
        _, _, _, lo, hi = next(b for b in robot_boxes(m) if b[0]=='wig')
        assert lo == pytest.approx((-.18,-.15,-.11))
        assert hi == pytest.approx((.18,.15,.11))


def test_canvas_reference_center():
    for a in (0.,math.pi/4,math.pi/2):
        layout = build(ROOT,'masterwork','landscape',a)
        assert world_point(layout,'canvas',(0,0,0)) == pytest.approx((5.6,2.65,1+.45*math.sin(a)))


@pytest.mark.parametrize('path', [MOCKS, MANIFEST, 'assets/robot/visual-v1/wig.obj'])
def test_stale_inputs_rejected(tmp_path, path):
    manifest = json.loads((ROOT/MANIFEST).read_bytes())
    for p in [*PINS, *('assets/'+a['path'] for a in manifest['assets'])]:
        target = tmp_path/p
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT/p,target)
    with (tmp_path/path).open('ab') as f:
        f.write(b'\n')
    with pytest.raises(ValueError, match='STALE_'):
        generate(tmp_path,tmp_path/'output')
    assert not (tmp_path/'output').exists()


def test_reproduction(tmp_path, evidence):
    assert json.loads(REPORT.read_bytes()) == evidence
    generate(ROOT, tmp_path/'review')
    assert (tmp_path/'review/camera_review.json').read_bytes() == REPORT.read_bytes()
    with pytest.raises(FileExistsError):
        generate(ROOT, tmp_path/'review')
