"""Offline envelope and mass-conservation tests; no swept collision claim."""
import json
from collections import Counter
from hashlib import sha256
from math import pi
from pathlib import Path

import pytest

from mr_robot_description.description import description_bytes
from mr_robot_description.mechanical_properties import SEED_PATH, properties_bytes

SOURCE = Path(__file__).resolve().parents[3] / 'docs/mechanical/specifications/MR-01-mechanical-candidate.yaml'
SEED = SOURCE.parents[3] / SEED_PATH
EPS = 1e-12


def model(preset='standard', orientation='landscape', theta=0.):
    return json.loads(properties_bytes(SOURCE, SEED, preset, orientation, theta))


def bounds(box):
    return [(c-d/2, c+d/2) for c, d in zip(box['center_m'], box['size_m'])]


@pytest.mark.parametrize('preset,w,h', [('miniature', .15, .15), ('small', .4, .3),
    ('standard', .8, .6), ('large', 1.2, 1.), ('masterwork', 2., 1.5)])
@pytest.mark.parametrize('orientation', ['portrait', 'landscape'])
@pytest.mark.parametrize('theta', [0., pi/6, pi/4, pi/3, pi/2])
def test_configurations(preset, w, h, orientation, theta):
    if orientation == 'portrait':
        w, h = h, w
    raw = properties_bytes(SOURCE, SEED, preset, orientation, theta)
    assert raw == properties_bytes(SOURCE, SEED, preset, orientation, theta)
    data = json.loads(raw)
    kin = description_bytes(SOURCE, preset, orientation, theta)
    assert data['kinematics_sha256'] == sha256(kin).hexdigest()
    assert data['canvas_configuration'] == json.loads(kin)['canvas_configuration']
    assert data['geometry_sha256'] == sha256(SOURCE.read_bytes()).hexdigest()
    assert data['dynamics_seed_sha256'] == sha256(SEED.read_bytes()).hexdigest()
    assert data['runtime_ready'] is False and data['effort_limits'] is None
    frames = {'world', *(j['child'] for j in json.loads(kin)['joints'])}
    shapes = data['collision_proxies']
    assert len({s['id'] for s in shapes}) == len(shapes)
    assert all(s['frame'] in frames for s in shapes)
    for s in shapes:
        if s['shape'] == 'box':
            assert all(x > 0 for x in s['size_m'])
        elif s['shape'] == 'sphere':
            assert s['radius_m'] > 0
        elif s['shape'] == 'cylinder_x':
            assert s['length_m'] > 0 and s['radius_m'] > 0
        else:
            pytest.fail('unknown proxy')
    by_id = {s['id']: s for s in shapes}
    panel = by_id['panel_backing']
    assert panel['frame'] == 'canvas'
    assert panel['size_m'] == pytest.approx((w+.1, h+.1, .08), abs=EPS, rel=0)
    assert bounds(panel)[2] == pytest.approx((-.08, 0), abs=EPS, rel=0)
    clips = [s for s in shapes if s['id'].startswith('clip_')]
    # Independent expected canonical rectangles in canvas coordinates.
    yc = abs(h/2-.08)
    expected_y = [(-yc-.04, yc+.04)] if preset == 'miniature' else [
        (-yc-.04, -yc+.04), (yc-.04, yc+.04)]
    assert len(clips) == 2*len(expected_y)
    for sign in (-1, 1):
        pair = sorted((s for s in clips if sign*s['center_m'][0] > 0),
                      key=lambda s: s['center_m'][1])
        assert len(pair) == len(expected_y)
        for clip, interval in zip(pair, expected_y):
            assert clip['frame'] == 'canvas'
            u = sign*(w/2+.025)
            xb, yb, zb = bounds(clip)
            assert xb == pytest.approx((u-.02, u+.02), abs=EPS, rel=0)
            assert yb == pytest.approx(interval, abs=EPS, rel=0)
            assert zb == pytest.approx((-.08, .015), abs=EPS, rel=0)
            if preset == 'miniature':
                assert len(clip['canonical_y_intervals_m']) == 2
                assert clip['size_m'][1] == pytest.approx(.09, abs=EPS, rel=0)
    for side, y in [('left', -1.2), ('right', 1.2)]:
        post = by_id[f'post_{side}']
        assert post['frame'] == 'rail_base'
        assert post['center_m'][:2] == [1.7, y]
        canvas_z = next(j['origin']['translation_m'][2] for j in json.loads(kin)['joints']
                        if j['child'] == 'canvas')
        assert bounds(post)[2] == pytest.approx((.12, canvas_z), abs=EPS, rel=0)
        trunnion = by_id[f'trunnion_{side}']
        assert bounds(trunnion)[1] == pytest.approx(
            sorted((y, (w/2+.05)*(1 if y > 0 else -1))), abs=EPS, rel=0)


def test_arm_proxies():
    s = {p['id']: p for p in model()['collision_proxies']}
    assert s['rail_bed']['size_m'] == [.48, 3.4, .15]
    assert s['carriage']['size_m'] == [.65, .65, .25]
    assert s['pedestal_transition']['provisional'] is True
    assert s['elbow_housing']['frame'] == 'upper_arm'
    assert s['elbow_housing']['center_m'] == [1.35, 0, 0]
    assert s['wrist_housing']['radius_m'] == .11
    assert s['wig']['frame'] == 'wig_reference'
    assert s['wig']['size_m'] == [.36, .30, .22]
    for name, length, radius in [('upper_arm', 1.35, .1), ('forearm', 1.6, .09),
                                 ('coupling', .035, .055), ('holder', .13, .035),
                                 ('pen', .055, .009)]:
        assert s[name]['shape'] == 'cylinder_x'
        assert s[name]['length_m'] == length
        assert s[name]['radius_m'] == radius
        assert s[name]['center_m'] == [length/2, 0, 0]
    assert s['coupling']['owner'] == '02' and not s['coupling']['temporary_payload']
    assert all(s[x]['temporary_payload'] and s[x]['owner'] == '05' for x in ('holder', 'pen'))


def determinant(m):
    a,b,c = m
    return a[0]*(b[1]*c[2]-b[2]*c[1])-a[1]*(b[0]*c[2]-b[2]*c[0])+a[2]*(b[0]*c[1]-b[1]*c[0])


def test_mass_ledger_and_inertias():
    data = model()
    entries = data['mass_ledger']
    aggregates = data['link_inertias']
    ids = {b['id'] for b in entries}
    assert len(ids) == len(entries) == 13
    assert Counter(b['seed'] for b in entries) == Counter({
        'carriage': 1, 'pedestal': 1, 'shoulder_housing': 1, 'upper_arm': 1,
        'elbow_housing': 1, 'forearm': 1, 'wrist_assembly': 3, 'coupling': 1,
        'holder': 1, 'pen': 1, 'wig': 1})
    assert sum(b['mass_kg'] for b in entries) == pytest.approx(185.84, abs=EPS, rel=0)
    assert sum(b['mass_kg'] for b in aggregates) == pytest.approx(185.84, abs=EPS, rel=0)
    assert Counter(x for b in aggregates for x in b['constituent_ids']) == Counter(ids)
    payload = [b for b in entries if b['id'] in ('coupling', 'holder', 'pen')]
    assert sum(b['mass_kg'] for b in payload) == pytest.approx(2.54, abs=EPS, rel=0)
    assert sum(b['mass_kg'] for b in entries if b['temporary_payload']) == pytest.approx(
        1.04, abs=EPS, rel=0)
    wrists = [b for b in entries if b['seed'] == 'wrist_assembly']
    assert sum(b['mass_kg'] for b in wrists) == 12
    for b in wrists:
        assert b['mass_kg'] == 4 and b['com_m'] == [0, 0, 0]
        assert b['principal_kg_m2'] == pytest.approx([.01936]*3, abs=EPS, rel=0)
    assert [sum(b['principal_kg_m2'][i] for b in wrists) for i in range(3)] == pytest.approx(
        [.05808]*3, abs=EPS, rel=0)
    for b in aggregates:
        tensor = b['inertia_kg_m2']
        # Inertia and corresponding second moment must be positive definite.
        for i in range(3):
            for j in range(3):
                assert tensor[i][j] == pytest.approx(tensor[j][i], abs=EPS, rel=0)
        half_trace = sum(tensor[i][i] for i in range(3))/2
        moment = [[half_trace*(i == j)-tensor[i][j] for j in range(3)] for i in range(3)]
        for m in (tensor, moment):
            assert m[0][0] > 0 and m[0][0]*m[1][1]-m[0][1]**2 > 0
            assert determinant(m) > 0
    upper = next(b for b in aggregates if b['frame'] == 'upper_arm')
    assert upper['mass_kg'] == pytest.approx(46.3, abs=EPS, rel=0)
    # Independent origin moment -> combined COM calculation for the XZ entry.
    mx = (32*.675 + 14*1.35 + .3*1.35)/46.3
    mz = .3*.265/46.3
    assert upper['com_m'] == pytest.approx([mx, 0, mz], abs=EPS, rel=0)
    assert upper['inertia_kg_m2'][0][2] == pytest.approx(
        -.3*1.35*.265+46.3*mx*mz, abs=EPS, rel=0)


@pytest.mark.parametrize('bad_source', [True, False])
def test_stale_inputs(tmp_path, bad_source):
    original = SOURCE if bad_source else SEED
    bad = tmp_path/'bad.yaml'
    bad.write_bytes(original.read_bytes()+b'\n')
    with pytest.raises(ValueError, match='STALE_REVISION'):
        properties_bytes(bad if bad_source else SOURCE, SEED if bad_source else bad,
                         'small', 'portrait', 0.)


def test_cli_no_overwrite(tmp_path, monkeypatch):
    from mr_robot_description.mechanical_properties import main
    output = tmp_path/'sidecar.json'
    monkeypatch.setattr('sys.argv', ['properties', '--geometry', str(SOURCE), '--seed', str(SEED),
        '--preset', 'miniature', '--orientation', 'portrait', '--tilt-rad', '0',
        '--output', str(output)])
    main()
    raw = output.read_bytes()
    assert raw == properties_bytes(SOURCE, SEED, 'miniature', 'portrait', 0.)
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 2 and output.read_bytes() == raw
