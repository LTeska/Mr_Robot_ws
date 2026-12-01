"""Offline mass ledger, independent inertia checks and source rejection."""
from dataclasses import replace
from fractions import Fraction as F
from itertools import product
import json
from math import isclose, nextafter
import os
from pathlib import Path
import shutil

import pytest

from mr_robot_control.mass_properties import (
    REMOVED, RETAINED, TOOL, _aggregate, _ledger, _tool_body, _transform,
    review_mass_properties,
)
from mr_robot_control.tool_geometry import load_tool_scene
from mr_robot_control.transforms import Pose, rotation

ROOT = Path(__file__).resolve().parents[3]
NAME = 'small-landscape-90.kinematics.json'
NAMES = [f'{p}-{o}-{t:02d}.kinematics.json' for p, o, t in product(
    ('miniature', 'small', 'standard', 'large', 'masterwork'),
    ('landscape', 'portrait'), (0, 30, 45, 60, 90))]
ZERO = (0.,)*7
ROTATED = (.7, .6, -.8, 1.1, -.4, .5, -.9)


@pytest.fixture(scope='session')
def fixtures():
    return Path(os.environ['ROB_MECH_FIXTURES'])


@pytest.fixture(scope='session')
def tool():
    return Path(os.environ['ROB_TOOL_ARTIFACTS'])


def review(fixtures, tool, q, name=NAME):
    return review_mass_properties(ROOT, fixtures, name, tool, q)


def close(a, b):
    # Test-only comparisons for floating-point mass arithmetic, not geometry policy.
    assert isclose(a, b, rel_tol=2e-13, abs_tol=2e-13)


def tensor_close(a, b):
    for x, y in zip(a, b):
        for i, j in zip(x, y):
            close(i, j)


def check_law(aggregate, law, delta):
    for c, a, b in zip(aggregate.com_m, law.com0_m, law.com_per_m):
        close(c, a+b*delta)
    for i, j in product(range(3), repeat=2):
        close(aggregate.inertia_kg_m2[i][j], law.inertia0_kg_m2[i][j]
              +law.inertia_per_m[i][j]*delta+law.inertia_per_m2[i][j]*delta**2)


@pytest.mark.parametrize('name', NAMES)
def test_all_configurations(fixtures, tool, name):
    reference = json.loads((tool/'pen-v1.json').read_text())
    for delta in (0., .003, .006):
        r = review(fixtures, tool, (*ROTATED, delta), name)
        assert r.status == 'OFFLINE_MASS_PROPERTIES_ONLY'
        assert set(b.id for b in r.retained) == set(RETAINED)
        assert set(b.id for b in r.removed) == set(REMOVED)
        assert tuple(b.id for b in r.replacement) == TOOL
        assert len(r.world_bodies) == 15
        assert r.world_aggregate.mass_kg == 185.84
        assert sum(F(str(b.mass_kg)) for b in r.retained) == F('184.80')
        assert sum(F(str(b.mass_kg)) for b in r.removed) == F('1.04')
        assert next(b.mass_kg for b in r.retained if b.id == 'coupling') == 1.5
        assert {i for g in r.frame_aggregates for i in g.constituent_ids} == set(RETAINED+TOOL)
        assert len(dict(r.source_hashes)) == 7
        check_law(r.world_aggregate, r.world_compression_law, delta)
        check_law(r.payload_in_attachment, r.payload_compression_law, delta)
        assert r.payload_in_mount.mass_kg == 1.04
        close(r.payload_in_mount.com_m[0], reference['nominal_payload_in_mount']['com_m'][0]-.04/1.04*delta)
        if delta == 0:
            tensor_close(r.payload_in_mount.inertia_kg_m2, tuple(
                tuple(reference['nominal_payload_in_mount']['inertia_kg_m2'][3*i:3*i+3]) for i in range(3)))
        assert all(r.world_aggregate.inertia_kg_m2[i][j] == r.world_aggregate.inertia_kg_m2[j][i]
                   for i, j in product(range(3), repeat=2))


@pytest.mark.parametrize('delta', [0., .00001, .001, .002, .003, .004, .005, .006, nextafter(.006, 0.)])
@pytest.mark.parametrize('q', [ZERO, ROTATED])
def test_independent_world_moments(fixtures, tool, delta, q):
    r = review(fixtures, tool, (*q, delta))
    # Independent second moment identity about world origin, then translate to COM.
    # Recover covariance from inertia: S = tr(I)/2*identity - I.
    total = r.world_aggregate.mass_kg
    center = [sum(b.mass_kg*b.com_m[i] for b in r.world_bodies)/total for i in range(3)]
    cov = [[sum((sum(b.inertia_kg_m2[k][k] for k in range(3))/2 if i == j else 0)
                - b.inertia_kg_m2[i][j]+b.mass_kg*b.com_m[i]*b.com_m[j] for b in r.world_bodies)
            -total*center[i]*center[j] for j in range(3)] for i in range(3)]
    for i in range(3):
        close(center[i], r.world_aggregate.com_m[i])
        for j in range(3):
            # This independent origin-based calculation suffers cancellation;
            # compare at a test-only absolute bound suited to metre-scale origins.
            assert r.world_aggregate.inertia_kg_m2[i][j] == pytest.approx(
                (sum(cov[k][k] for k in range(3)) if i == j else 0)-cov[i][j], abs=1e-10)
    check_law(r.world_aggregate, r.world_compression_law, delta)
    check_law(r.payload_in_attachment, r.payload_compression_law, delta)


def test_groups_against_source(fixtures, tool):
    r = review(fixtures, tool, (*ZERO, 0.))
    d = json.loads((tool/'pen-v1.json').read_text())
    for frame, key in [('attachment_face', 'stationary_in_attachment'), ('pen_slider', 'moving_in_slider')]:
        # The attachment group includes only the new holder; retained coupling is in tool_mount.
        g = next(g for g in r.frame_aggregates if g.frame == frame)
        assert g.mass_kg == d[key]['mass_kg']
        for a, b in zip(g.com_m, d[key]['com_m']):
            close(a, b)
        for i, j in product(range(3), repeat=2):
            close(g.inertia_kg_m2[i][j], d[key]['inertia_kg_m2'][3*i+j])
    props = json.loads((fixtures/NAME.replace('kinematics', 'properties')).read_text())
    for g in r.frame_aggregates:
        if g.frame in ('attachment_face', 'pen_slider'):
            continue
        old = next(p for p in props['link_inertias'] if p['frame'] == g.frame)
        assert g.constituent_ids == tuple(old['constituent_ids'])
        close(g.mass_kg, old['mass_kg'])
        tensor_close(g.inertia_kg_m2, old['inertia_kg_m2'])


@pytest.mark.parametrize('idx', range(4))
def test_component_independent_exact_formulas(fixtures, tool, idx):
    r = review(fixtures, tool, (*ZERO, 0.))
    p = json.loads((tool/'pen-v1.json').read_text())['components'][idx]
    b = r.replacement[idx]
    m, x0, x1, rad = (F(str(p[k])) for k in ('mass_kg', 'x0_m', 'x1_m', 'radius_m'))
    length = x1-x0
    # Integrate normalized axial/radial moments of uniform cross sections.
    if idx == 3:
        # Disk area proportional to (1-t)^2 on 0<=t<=1.
        mean_t, mean_t2, mean_radius2 = F(1, 4), F(1, 10), rad**2*F(3, 5)
    else:
        mean_t, mean_t2 = F(1, 2), F(1, 3)
        mean_radius2 = rad**2+F(str(p.get('bore_radius_m', 0)))**2
    close(b.com_m[0], float(x0+length*mean_t))
    close(b.inertia_kg_m2[0][0], float(m*mean_radius2/2))
    close(b.inertia_kg_m2[1][1], float(m*(mean_radius2/4+length*length*(mean_t2-mean_t**2))))


def test_tensor_rotation_and_translation(fixtures, tool):
    b = review(fixtures, tool, (*ZERO, 0.)).replacement[0]
    p = Pose((3., 4., 5.), rotation((0., 0., 1.), 1.5707963267948966))
    w = _transform(b, p, 'world')
    close(w.com_m[0], 3.)
    close(w.com_m[1], 4.+b.com_m[0])
    close(w.inertia_kg_m2[0][0], b.inertia_kg_m2[1][1])
    close(w.inertia_kg_m2[1][1], b.inertia_kg_m2[0][0])
    # Translate two equal masses along a diagonal: negative product of inertia.
    a = replace(w, id='a', com_m=(0., 0., 0.))
    c = replace(w, id='c', com_m=(2., 4., 0.))
    g = _aggregate((a, c), 'world')
    assert g.com_m == (1., 2., 0.)
    close(g.inertia_kg_m2[0][1], 2*w.inertia_kg_m2[0][1]-4*w.mass_kg)


@pytest.mark.parametrize('delta', [-.001, .00601, float('nan'), float('inf'), True, '0.003'])
def test_invalid_compression(fixtures, tool, delta):
    with pytest.raises(ValueError):
        review(fixtures, tool, (*ZERO, delta))


@pytest.mark.parametrize('q', [(0.,)*7, (0.,)*9, (1.31, *ZERO[1:], 0.), (0., 4., *ZERO[2:], 0.)])
def test_invalid_robot_coordinates(fixtures, tool, q):
    with pytest.raises(ValueError):
        review(fixtures, tool, q)


@pytest.mark.parametrize('filename', ['pen-v1.json', 'pen-v1-definition.json'])
def test_stale_tool(fixtures, tool, tmp_path, filename):
    shutil.copytree(tool, tmp_path/'tool')
    p = tmp_path/'tool'/filename
    p.write_bytes(p.read_bytes()+b' ')
    with pytest.raises(ValueError, match='STALE_REVISION'):
        review(fixtures, tmp_path/'tool', (*ZERO, 0.))


@pytest.mark.parametrize('filename', [NAME, NAME.replace('kinematics', 'properties'), 'SHA256SUMS'])
def test_stale_fixture(fixtures, tool, tmp_path, filename):
    for name in [NAME, NAME.replace('kinematics', 'properties'), 'SHA256SUMS']:
        shutil.copyfile(fixtures/name, tmp_path/name)
    p = tmp_path/filename
    p.write_bytes(p.read_bytes()+b' ')
    with pytest.raises(ValueError, match='STALE_REVISION'):
        review(tmp_path, tool, (*ZERO, 0.))


@pytest.mark.parametrize('mutation', ['duplicate', 'missing', 'owner', 'flag', 'frame', 'mass', 'inertia', 'coupling'])
def test_bad_mechanical_inventory(fixtures, tool, mutation):
    p = json.loads((fixtures/NAME.replace('kinematics', 'properties')).read_text())
    d = json.loads((tool/'pen-v1.json').read_text())
    scene = load_tool_scene(ROOT, fixtures, NAME, tool)
    rows = p['mass_ledger']
    if mutation == 'duplicate':
        rows.append(rows[0])
    elif mutation == 'missing':
        rows.pop()
    elif mutation == 'coupling':
        next(b for b in rows if b['id'] == 'coupling')['mass_kg'] += .1
    else:
        field, val = {'owner': ('owner', '05'), 'flag': ('temporary_payload', True),
                      'frame': ('frame', 'unknown'), 'mass': ('mass_kg', -1),
                      'inertia': ('principal_kg_m2', [1., 1., 4.])}[mutation]
        rows[0][field] = val
    with pytest.raises(ValueError):
        _ledger(p, d, scene.frames((*ZERO, 0.)))


@pytest.mark.parametrize('field,value', [('mass_kg', 0), ('x1_m', .1), ('radius_m', -1),
                                        ('bore_radius_m', .035), ('shape', 'box')])
def test_bad_tool_primitive(tool, field, value):
    p = json.loads((tool/'pen-v1.json').read_text())['components'][1]
    p[field] = value
    with pytest.raises(ValueError):
        _tool_body(p)


def test_bad_aggregate_inventory(fixtures, tool):
    b = review(fixtures, tool, (*ZERO, 0.)).replacement[0]
    for entries in ((), (b, b), (replace(b, frame='world'),)):
        with pytest.raises(ValueError):
            _aggregate(entries, b.frame)


@pytest.mark.parametrize('name', NAMES)
def test_full_range_at_joint_limits(fixtures, tool, name):
    scene = load_tool_scene(ROOT, fixtures, name, tool)
    for end in (0, 1):
        q = tuple(e.limits[end] for e in scene.mechanical.model.moving)
        for delta in (0., .00123456789, .00432198765, .006):
            r = review(fixtures, tool, (*q, delta), name)
            assert r.world_aggregate.mass_kg == 185.84
            assert r.world_compression_law.travel_m == (0., .006)
            check_law(r.world_aggregate, r.world_compression_law, delta)
            check_law(r.payload_in_attachment, r.payload_compression_law, delta)


@pytest.mark.parametrize('path', ['MR-01-mechanical-candidate.yaml', 'MR-01-dynamics-seed.yaml'])
def test_stale_authority(fixtures, tool, tmp_path, path):
    source = ROOT/'docs/mechanical/specifications'
    dest = tmp_path/'docs/mechanical/specifications'
    dest.mkdir(parents=True)
    for f in ('MR-01-mechanical-candidate.yaml', 'MR-01-dynamics-seed.yaml'):
        shutil.copyfile(source/f, dest/f)
    p = dest/path
    p.write_bytes(p.read_bytes()+b' ')
    with pytest.raises(ValueError, match='STALE_REVISION'):
        review_mass_properties(tmp_path, fixtures, NAME, tool, (*ZERO, 0.))


@pytest.mark.parametrize('mutation', ['remove', 'retain', 'duplicate', 'frame', 'mass'])
def test_bad_replacement_inventory(fixtures, tool, mutation):
    p = json.loads((fixtures/NAME.replace('kinematics', 'properties')).read_text())
    d = json.loads((tool/'pen-v1.json').read_text())
    scene = load_tool_scene(ROOT, fixtures, NAME, tool)
    if mutation == 'remove':
        d['replace_temporary_ids'] = ['coupling', 'pen']
    elif mutation == 'retain':
        d['retain_robot_side_id'] = 'holder'
    elif mutation == 'duplicate':
        d['components'][0]['id'] = 'coupling'
    elif mutation == 'frame':
        d['components'][2]['frame'] = 'attachment_face'
    else:
        d['components'][0]['mass_kg'] = .91
        d['components'][1]['mass_kg'] = .09
    with pytest.raises(ValueError):
        _ledger(p, d, scene.frames((*ZERO, 0.)))
