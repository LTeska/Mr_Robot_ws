"""Source-parameter and signed-residual review, never allowances."""
from collections import Counter
from copy import deepcopy
from dataclasses import replace
from fractions import Fraction
from itertools import product
import os
from pathlib import Path

import pytest

from mr_robot_control.interface_representation import (
    _parameters, _refine, review_representation_configuration, review_representation_segment,
)
from mr_robot_control.mechanical_interfaces import PAIR_IDS, _bound, _derive
from mr_robot_control.path_feasibility import assess, load_canvas, targets

ROOT = Path(__file__).resolve().parents[3]
NAME = 'small-landscape-90.kinematics.json'
ZERO = (0.,)*7
NAMES = [f'{p}-{o}-{t:02d}.kinematics.json' for p, o, t in product(
    ('miniature', 'small', 'standard', 'large', 'masterwork'), ('landscape', 'portrait'), (0, 30, 45, 60, 90))]
OK = 'SOURCE_REGION_ESTABLISHED_REVIEW_ONLY'
RESIDUAL = 'SIGNED_RESIDUAL_CONFINED_REVIEW_ONLY'
BAD = 'REPRESENTATION_UNRESOLVED'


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
def test_original_and_replacement_source_regions(fixtures, inputs, tool, name):
    original = review_representation_configuration(ROOT, fixtures, name, inputs, ZERO, phase='park')
    replaced = review_representation_configuration(ROOT, fixtures, name, inputs, (*ZERO, .003),
                                                    phase='park', tool_artifacts=tool)
    assert original.start == replaced.start
    assert original.status == replaced.status == 'CONFIGURATION_REJECTED'
    assert len(original.original_review.original.pairs) == (276 if name.startswith('miniature') else 325)
    assert len(replaced.original_review.original.pairs) == (325 if name.startswith('miniature') else 378)
    assert len(original.start) == (17 if name.startswith('miniature') else 19)
    for row, old in zip(original.start, original.original_review.candidates_start):
        assert row.pair == old.pair and row.original_topology == old.topology
        assert old.candidate_disposition == 'CANDIDATE_UNRESOLVED'
        assert row.disposition in (OK, RESIDUAL)
        if row.signed_gap_m is not None:
            gap = Fraction(row.signed_gap_m)
            assert gap == Fraction(old.boundary_gap_m)
            assert row.nominal_topology == 'BOUNDARY_CONTACT'
            errors = tuple(map(Fraction, row.face_residuals_m))
            assert gap == errors[1]-errors[0]
            assert Fraction(row.gap_residual_bound_m) == sum(map(abs, errors))
            assert row.disposition == (RESIDUAL if gap else OK)
            assert row.original_topology == ('DISJOINT' if gap > 0 else 'VOLUMETRIC_OVERLAP'
                                             if gap < 0 else 'BOUNDARY_CONTACT')


def test_aggregate_signed_residuals(fixtures, inputs):
    counts = Counter()
    for name in NAMES:
        _, f, c, applicable = _bound(ROOT, fixtures, name, inputs)
        parameters = _parameters(f)
        for spec in c:
            if tuple(sorted(spec['pair'])) not in applicable:
                continue
            old = _derive(f, spec, 0.)
            row = _refine(f, old, 0., parameters)
            counts[row.disposition] += 1
            if row.signed_gap_m is not None:
                gap = Fraction(row.signed_gap_m)
                counts['positive' if gap > 0 else 'negative' if gap < 0 else 'zero'] += 1
    assert counts == {OK: 790, RESIDUAL: 140, 'positive': 70, 'negative': 70, 'zero': 210}


@pytest.mark.parametrize('idx', range(21))
def test_reconstructed_parameter_mismatch(fixtures, inputs, idx):
    name = 'miniature-landscape-00.kinematics.json' if idx in (10, 13) else NAME
    _, f, _, _ = _bound(ROOT, fixtures, name, inputs)
    bad = deepcopy(f)
    p = bad['proxy_definitions'][PAIR_IDS[idx][0]]
    p['center_m'][0] += 1e-15
    with pytest.raises(ValueError, match='source parameter mismatch'):
        _parameters(bad)


@pytest.mark.parametrize('field', ['translation', 'rotation', 'axis', 'parent', 'kind', 'width'])
def test_frame_or_configuration_mismatch(fixtures, inputs, field):
    _, f, _, _ = _bound(ROOT, fixtures, NAME, inputs)
    bad = deepcopy(f)
    e = next(e for e in bad['frame_edges'] if e['child'] == 'upper_arm')
    if field == 'translation':
        e['origin']['translation_m'][0] = 1e-16
    elif field == 'rotation':
        e['origin']['rotation_row_major'][0][1] = 1e-16
    elif field == 'axis':
        e['axis_child_zero'][1] = 1
    elif field == 'width':
        bad['configuration']['width_m'] += 1e-6
    else:
        e[field] = 'invalid'
    with pytest.raises(ValueError, match='source parameter mismatch'):
        _parameters(bad)


@pytest.mark.parametrize('idx', range(21))
def test_out_of_region_result_not_accepted(fixtures, inputs, idx):
    name = 'miniature-landscape-00.kinematics.json' if idx in (10, 13) else NAME
    _, f, c, _ = _bound(ROOT, fixtures, name, inputs)
    old = _derive(f, c[idx], 0.)
    a, b = map(Fraction, old.axis_bounds[0])
    bad = replace(old, axis_bounds=((str(a-Fraction(1, 10**18)), str(b)), *old.axis_bounds[1:]))
    assert _refine(f, bad, 0., _parameters(f)).disposition == BAD


@pytest.mark.parametrize('name', [NAME, 'miniature-portrait-30.kinematics.json'])
def test_affine_full_range(fixtures, inputs, tool, name):
    scene, _, _, _ = _bound(ROOT, fixtures, name, inputs)
    lo = tuple(e.limits[0] for e in scene.model.moving)
    hi = tuple(e.limits[1] for e in scene.model.moving)
    r = review_representation_segment(ROOT, fixtures, name, inputs, (*lo, 0.), (*hi, .006),
                                      max_depth=0, tool_artifacts=tool)
    assert r.status == 'SEGMENT_REJECTED'
    assert all(x in (OK, RESIDUAL) for _, x in r.swept_representation)
    assert all(x == 'CANDIDATE_UNRESOLVED' for _, x in r.original_review.swept_candidate_dispositions)
    mid = tuple((a+b)/2 for a, b in zip(lo, hi))
    m = review_representation_configuration(ROOT, fixtures, name, inputs, (*mid, .003),
                                            phase='transit', tool_artifacts=tool)
    for a, b, c in zip(r.start, r.end, m.start):
        if a.pair == ('carriage', 'rail_bed'):
            assert a.source_region != b.source_region
            assert a.signed_gap_m == b.signed_gap_m == c.signed_gap_m == '0'
        else:
            assert a == b == c
    with pytest.raises(ValueError):
        review_representation_segment(ROOT, fixtures, name, inputs, (*lo, 0.), (*hi, .0061),
                                      max_depth=0, tool_artifacts=tool)
    assert replace(r, end=(replace(r.end[0], signed_gap_m='1'), *r.end[1:])).swept_representation[0][1] == BAD


def test_original_stroke_and_unrelated_failures(fixtures, inputs):
    canvas = load_canvas(ROOT, fixtures, NAME)
    path = assess(canvas, targets(canvas, ((-.05, 0.), (.05, 0.))), (0.,), reference=ZERO)
    assert path.selected is not None
    negative = {tuple(sorted(p)) for p in (('pedestal_transition', 'upper_arm'), ('pedestal', 'upper_arm'),
                ('upper_arm', 'forearm'), ('forearm', 'wig'))}
    for sample in path.selected.samples:
        r = review_representation_configuration(ROOT, fixtures, NAME, inputs, sample.coordinates,
                                                phase=sample.target.phase)
        assert r.status == 'CONFIGURATION_REJECTED'
        assert not negative & {c.pair for c in r.start}
        assert all(p.status != 'PROXY_CLEARANCE_ESTABLISHED' for p in r.original_review.original.pairs
                   if p.pair in negative)
    r = review_representation_configuration(ROOT, fixtures, 'small-landscape-30.kinematics.json',
                                            inputs, ZERO, phase='park')
    assert ('forearm', 'panel_backing') not in {c.pair for c in r.start}
    assert next(p for p in r.original_review.original.pairs if p.pair == ('forearm', 'panel_backing')).status == 'INTERSECTION_WITNESS'


@pytest.mark.parametrize('idx', range(14, 21))
def test_forged_signed_gap_rejected(fixtures, inputs, idx):
    _, f, c, _ = _bound(ROOT, fixtures, NAME, inputs)
    old = _derive(f, c[idx], 0.)
    bad = replace(old, boundary_gap_m=str(Fraction(old.boundary_gap_m)+Fraction(1, 10**20)))
    assert _refine(f, bad, 0., _parameters(f)).disposition == BAD
