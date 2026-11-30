"""Candidate diagnostics must retain all original geometric failures."""
from collections import Counter
from dataclasses import replace
import json
from fractions import Fraction
from itertools import product
import os
from pathlib import Path
import shutil

import pytest

from mr_robot_control.collision import load_scene, screen_configuration
from mr_robot_control.mechanical_interfaces import (
    PAIR_IDS, _bound, _derive, _intersection, _nominal_containment, _topology,
    review_mechanical_configuration, review_mechanical_segment,
)
from mr_robot_control.path_feasibility import assess, load_canvas, targets
from mr_robot_control.tool_geometry import review_tool_configuration

ROOT = Path(__file__).resolve().parents[3]
NAME = 'small-landscape-90.kinematics.json'
ZERO = (0.,)*7
NAMES = [f'{p}-{o}-{t:02d}.kinematics.json' for p, o, t in product(
    ('miniature', 'small', 'standard', 'large', 'masterwork'), ('landscape', 'portrait'), (0, 30, 45, 60, 90))]
NEGATIVE = (('pedestal_transition', 'upper_arm'), ('pedestal', 'upper_arm'),
            ('upper_arm', 'forearm'), ('forearm', 'wig'), ('forearm', 'panel_backing'))


@pytest.fixture(scope='session')
def fixtures():
    return Path(os.environ['ROB_MECH_FIXTURES'])


@pytest.fixture(scope='session')
def inputs():
    return Path(os.environ['ROB_MECH_POLICY_INPUTS'])


@pytest.fixture(scope='session')
def tool():
    return Path(os.environ['ROB_TOOL_ARTIFACTS'])


@pytest.mark.parametrize('name', NAMES)
def test_all_bound_fixtures(fixtures, inputs, name):
    r = review_mechanical_configuration(ROOT, fixtures, name, inputs, ZERO, phase='park')
    scene = load_scene(ROOT, fixtures, name)
    assert r.original.pairs == screen_configuration(scene, ZERO)
    assert r.status == 'CONFIGURATION_REJECTED'
    miniature = name.startswith('miniature')
    assert len(r.original.pairs) == (276 if miniature else 325)
    assert len(r.candidates_start) == (17 if miniature else 19)
    assert Counter(c.kind for c in r.candidates_start) == {
        'assembly_overlap_candidate': 10 if miniature else 12, 'bounded_interface_contact_candidate': 7}
    for c in r.candidates_start:
        assert r.candidate(c.pair[::-1]) == c
        if c.kind == 'assembly_overlap_candidate':
            assert c.status == 'SOURCE_OVERLAP_SET_DERIVED_REVIEW_ONLY'
        elif Fraction(c.boundary_gap_m):
            assert c.status == 'CANDIDATE_UNRESOLVED'
        else:
            assert c.topology == 'BOUNDARY_CONTACT'
    for pair in NEGATIVE:
        with pytest.raises(ValueError, match='not an applicable'):
            r.candidate(pair)


@pytest.mark.parametrize('name', NAMES)
def test_composite_retains_every_pair(fixtures, inputs, tool, name):
    q = (*ZERO, .003)
    r = review_mechanical_configuration(ROOT, fixtures, name, inputs, q, phase='park', tool_artifacts=tool)
    assert r.original == review_tool_configuration(ROOT, fixtures, name, tool, q, phase='park')
    assert r.status == 'CONFIGURATION_REJECTED'
    assert len(r.original.pairs) == (325 if name.startswith('miniature') else 378)
    assert not any(set(c.pair) & {'holder', 'pen', 'holder_core', 'holder_guide', 'pen_body', 'pen_nib'}
                   for c in r.candidates_start)


@pytest.mark.parametrize('pair', PAIR_IDS)
def test_exact_candidate_identity(fixtures, inputs, pair):
    name = 'miniature-landscape-00.kinematics.json' if any('union' in p for p in pair) else NAME
    r = review_mechanical_configuration(ROOT, fixtures, name, inputs, ZERO, phase='park')
    c = r.candidate(pair)
    assert c.pair == tuple(sorted(pair)) and c.reference_frame and c.nominal_set and c.axis_bounds
    assert r.candidate(pair[::-1]) == c
    with pytest.raises(ValueError):
        r.candidate((pair[0], pair[0]))


@pytest.mark.parametrize('q', [(False,)*7, (float('nan'),)*7, (float('inf'),)*7,
                               (1.31,)*7, (0., 0., -2.1, 0., 0., 0., 0.), (0.,)*6])
def test_invalid_coordinates(fixtures, inputs, q):
    with pytest.raises(ValueError):
        review_mechanical_configuration(ROOT, fixtures, NAME, inputs, q, phase='park')


@pytest.mark.parametrize('filename', ['COL-DEC-004-mechanical-recommendation.md',
                                      'COL-DEC-004-mechanical-bindings.json'])
def test_mutated_policy_input(fixtures, inputs, tmp_path, filename):
    for p in inputs.glob('COL-DEC-004-mechanical-*'):
        shutil.copyfile(p, tmp_path/p.name)
    p = tmp_path/filename
    p.write_bytes(p.read_bytes()+b' ')
    with pytest.raises(ValueError, match='STALE_REVISION'):
        review_mechanical_configuration(ROOT, fixtures, NAME, tmp_path, ZERO, phase='park')


@pytest.mark.parametrize('filename', ['SHA256SUMS', NAME, NAME.replace('kinematics', 'properties')])
def test_mutated_mechanical_input(fixtures, inputs, tmp_path, filename):
    for n in ('SHA256SUMS', NAME, NAME.replace('kinematics', 'properties')):
        shutil.copyfile(fixtures/n, tmp_path/n)
    p = tmp_path/filename
    p.write_bytes(p.read_bytes()+b' ')
    with pytest.raises(ValueError, match='STALE_REVISION'):
        review_mechanical_configuration(ROOT, tmp_path, NAME, inputs, ZERO, phase='park')


@pytest.mark.parametrize('name', ['miniature-landscape-30.kinematics.json', NAME])
def test_affine_extreme_sweep(fixtures, inputs, name):
    scene = load_scene(ROOT, fixtures, name)
    lo = tuple(e.limits[0] for e in scene.model.moving)
    hi = tuple(e.limits[1] for e in scene.model.moving)
    r = review_mechanical_segment(ROOT, fixtures, name, inputs, lo, hi, max_depth=0)
    assert r.status == 'SEGMENT_REJECTED'
    assert r.interpolation == 'FIXED_FIXTURE_AFFINE_COORDINATES'
    assert len(r.swept_candidate_dispositions) == len(r.candidates_start)
    assert all(status == 'CANDIDATE_UNRESOLVED' for _, status in r.swept_candidate_dispositions)
    assert len(r.original.pairs) == (276 if name.startswith('miniature') else 325)
    start = {c.pair: c for c in r.candidates_start}
    end = {c.pair: c for c in r.candidates_end}
    rail = ('carriage', 'rail_bed')
    assert start[rail].axis_bounds != end[rail].axis_bounds
    assert start[rail].boundary_gap_m == end[rail].boundary_gap_m == '0'
    for pair in start.keys()-{rail}:
        assert start[pair] == end[pair]
    mid = tuple((a+b)/2 for a, b in zip(lo, hi))
    static = review_mechanical_configuration(ROOT, fixtures, name, inputs, mid, phase='transit')
    for c in static.candidates_start:
        if c.pair != rail:
            assert c == start[c.pair]


def test_compression_sweep(fixtures, inputs, tool):
    r = review_mechanical_segment(ROOT, fixtures, NAME, inputs, (*ZERO, 0.), (*ZERO, .006),
                                  max_depth=0, tool_artifacts=tool)
    assert len(r.original.pairs) == 378
    assert r.candidates_start == r.candidates_end
    assert r.status == 'SEGMENT_REJECTED'


def test_original_stroke_rejection(fixtures, inputs):
    c = load_canvas(ROOT, fixtures, NAME)
    path = assess(c, targets(c, ((-.05, 0.), (.05, 0.))), (0.,), reference=ZERO)
    assert path.selected is not None
    for sample in path.selected.samples:
        r = review_mechanical_configuration(ROOT, fixtures, NAME, inputs, sample.coordinates,
                                            phase=sample.target.phase)
        assert r.status == 'CONFIGURATION_REJECTED'
        original = {p.pair: p for p in r.original.pairs}
        assert all(original[tuple(sorted(pair))].status != 'PROXY_CLEARANCE_ESTABLISHED'
                   for pair in NEGATIVE[:4])


def test_no_diagnostic_penetration_tolerance():
    unit = (Fraction(0), Fraction(1))
    epsilon = Fraction(1, 10**16)
    for lower, expected in ((Fraction(1), 'BOUNDARY_CONTACT'),
                            (1-epsilon, 'VOLUMETRIC_OVERLAP'), (1+epsilon, 'DISJOINT')):
        assert _topology(_intersection((unit, unit, unit), (unit, unit, (lower, Fraction(2))))) == expected


def test_stored_boundary_residual_not_rounded(fixtures, inputs):
    _, f, c, _ = _bound(ROOT, fixtures, NAME, inputs)
    result = _derive(f, c[17], 0.)
    assert Fraction(result.boundary_gap_m) < 0
    assert result.topology == 'VOLUMETRIC_OVERLAP'
    assert result.status == 'CANDIDATE_UNRESOLVED'


@pytest.mark.parametrize('idx', range(21))
def test_nominal_bound_positive_and_outside(fixtures, inputs, idx):
    """Synthetic exact-decimal set proof only; not a canonical allowance."""
    name = 'miniature-landscape-00.kinematics.json' if idx in (10, 13) else NAME
    _, f, c, _ = _bound(ROOT, fixtures, name, inputs)
    result = _derive(f, c[idx], 0.)
    d = Fraction
    if idx <= 5:
        centers = (('0', '0', '.75'), ('0', '0', '0'), ('1.35', '0', '0'),
                   ('0', '0', '0'), ('1.60', '0', '0'), ('0', '0', '0'))
        r = ('.14', '.14', '.13', '.13', '.11', '.11')[idx]
        bounds = (('-.14', '.14'), ('-.14', '.14'), ('.61', '.75')) if idx == 0 else (
            (('0', '.14'), ('1.22', '1.35'), ('0', '.13'), ('1.49', '1.60'), ('.10', '.11'))[idx-1],)
        result = replace(result, axis_bounds=bounds, sphere_center=centers[idx], sphere_radius=r,
                         cylinder_radius=(None, '.10', '.10', '.09', '.09', '.055')[idx])
    elif idx in (6, 7):
        h = Fraction(f['frame_edges'][-1]['origin']['translation_m'][2])
        lat = ('-1.20', '-1.13') if idx == 6 else ('1.13', '1.20')
        result = replace(result, axis_bounds=(('1.64', '1.76'), lat, (str(h-d('.06')), str(h))))
    elif 8 <= idx <= 13:
        w = d(str(f['configuration']['width_m']))/2
        h = d(str(f['configuration']['height_m']))/2
        side = -1 if idx <= 10 else 1
        lat = sorted((side*(w+d('.005')), side*(w+d('.045'))))
        centers = sorted((h-d('.08'), -(h-d('.08'))))
        iv = [(x-d('.04'), x+d('.04')) for x in centers]
        a, b = (iv[0][0], iv[1][1]) if idx in (10, 13) else iv[0 if idx in (8, 11) else 1]
        result = replace(result, axis_bounds=(tuple(map(str, lat)), (str(a), str(b)), ('-.08', '0')))
    else:
        if idx == 14:
            bounds = (('-.24', '.24'), ('-.325', '.325'), ('.15', '.15'))
        elif idx in (15, 16):
            z = '.25' if idx == 15 else '.60'
            bounds = (('-.20', '.20'), ('-.20', '.20'), (z, z))
        elif idx in (17, 18):
            lat = ('-1.27', '-1.13') if idx == 17 else ('1.13', '1.27')
            bounds = (('1.60', '1.80'), lat, ('.12', '.12'))
        else:
            w = d(str(f['configuration']['width_m']))/2+d('.05')
            u = str(-w if idx == 19 else w)
            bounds = ((u, u),)
            # A bounded synthetic patch; every vertex satisfies both slanted inequalities.
            result = replace(result, patch_vn=(('-.01', '-.01'), ('.01', '-.01'),
                                               ('.01', '0'), ('-.01', '0')))
        result = replace(result, axis_bounds=bounds, topology='BOUNDARY_CONTACT')
    assert _nominal_containment(f, result, 0.)
    assert replace(result, nominal_contained=True).candidate_disposition == (
        'CANDIDATE_CONDITIONS_ESTABLISHED_REVIEW_ONLY')
    bad = replace(result, axis_bounds=(('-999', '999'), *result.axis_bounds[1:]))
    if idx == 0:
        bad = replace(result, sphere_radius='.15')
    assert not _nominal_containment(f, bad, 0.)


@pytest.mark.parametrize('idx', range(21))
@pytest.mark.parametrize('mutation', ['primitive', 'frame'])
def test_pair_binding_mutations(fixtures, inputs, tmp_path, idx, mutation):
    name = 'miniature-landscape-00.kinematics.json' if idx in (10, 13) else NAME
    prop = name.replace('kinematics', 'properties')
    for n in ('SHA256SUMS', name, prop):
        shutil.copyfile(fixtures/n, tmp_path/n)
    proxy = PAIR_IDS[idx][0]
    if mutation == 'primitive':
        p = tmp_path/prop
        data = json.loads(p.read_bytes())
        selected = next(x for x in data['collision_proxies'] if x['id'] == proxy)
        selected['center_m'][0] += 1e-6
    else:
        p = tmp_path/name
        data = json.loads(p.read_bytes())
        original = json.loads((fixtures/prop).read_bytes())
        frame = next(x['frame'] for x in original['collision_proxies'] if x['id'] == proxy)
        selected = next(x for x in data['joints'] if x['child'] == frame)
        selected['origin']['translation_m'][2] += 1e-6
    p.write_text(json.dumps(data))
    with pytest.raises(ValueError, match='STALE_REVISION'):
        review_mechanical_configuration(ROOT, tmp_path, name, inputs, ZERO, phase='park')
