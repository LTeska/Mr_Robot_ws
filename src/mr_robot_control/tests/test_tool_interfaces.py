"""Review-only COL-DEC-007 local geometry and retained all-pair evidence."""
from dataclasses import replace
from fractions import Fraction as F
from itertools import product
from math import nextafter
import os
from pathlib import Path
import shutil

import pytest

from mr_robot_control.path_feasibility import assess, load_canvas, targets
from mr_robot_control.tool_geometry import load_tool_scene, review_tool_configuration, review_tool_segment
from mr_robot_control.tool_interfaces import (
    BOUNDARY, PAIRS, REVIEW, SEPARATED, _derive, review_tool_mating_configuration,
    review_tool_mating_segment,
)
from mr_robot_control.transforms import Pose

ROOT = Path(__file__).resolve().parents[3]
NAME = 'small-landscape-90.kinematics.json'
ZERO = (0.,)*7
NAMES = [f'{p}-{o}-{t:02d}.kinematics.json' for p, o, t in product(
    ('miniature', 'small', 'standard', 'large', 'masterwork'), ('landscape', 'portrait'), (0, 30, 45, 60, 90))]


@pytest.fixture(scope='session')
def fixtures():
    return Path(os.environ['ROB_MECH_FIXTURES'])


@pytest.fixture(scope='session')
def tool():
    return Path(os.environ['ROB_TOOL_ARTIFACTS'])


@pytest.fixture(scope='session')
def scene(fixtures, tool):
    return load_tool_scene(ROOT, fixtures, NAME, tool)


@pytest.mark.parametrize('name', NAMES)
def test_inventory(fixtures, tool, name):
    q = (*ZERO, .003)
    result = review_tool_mating_configuration(ROOT, fixtures, name, tool, q, phase='park')
    assert result.original == review_tool_configuration(ROOT, fixtures, name, tool, q, phase='park')
    assert len(result.original.pairs) == (325 if name.startswith('miniature') else 378)
    assert result.status == 'CONFIGURATION_REJECTED'
    assert tuple(x.pair for x in result.candidates) == PAIRS
    assert all(x.disposition == REVIEW for x in result.candidates)
    assert all(x.local_represented_topology == BOUNDARY for x in result.candidates[:3])
    assert all(x.local_represented_topology == SEPARATED for x in result.candidates[3:])
    assert len(result.ordinary_local_lower_bounds_m) == 5
    assert result.candidate(('pen_nib', 'panel_backing')) is None


@pytest.mark.parametrize('pair', PAIRS)
def test_reverse_lookup(fixtures, tool, pair):
    result = review_tool_mating_configuration(ROOT, fixtures, NAME, tool, (*ZERO, 0.), phase='park')
    assert result.candidate(pair) == result.candidate(tuple(reversed(pair)))
    raw = next(p for p in result.original.pairs if p.pair == pair)
    assert raw.status != 'PROXY_CLEARANCE_ESTABLISHED'


@pytest.mark.parametrize('delta', [0., .001, .003, .005, .006, nextafter(.006, 0.)])
def test_exact_local_bounds(scene, delta):
    q = (*ZERO, delta)
    rows, ordinary = _derive(scene, q, q)
    for row in rows[:3]:
        assert row.source_gap_range_m == row.constructed_local_gap_range_m == ('0', '0')
        assert F(row.nominal_gap_residual_bound_m) == sum(abs(F(x)) for x in row.nominal_face_residuals_m)
    assert rows[0].source_region == ('0', '0', str(F(.035)))
    assert rows[1].source_region == tuple(map(str, (F(.12), F(.0095), F(.035))))
    assert rows[2].source_region == tuple(map(str, (F(.04), F(0), F(.003))))
    assert F(rows[3].source_gap_range_m[0]) == F(.0095)-F(.009)
    assert F(rows[3].source_engagement_range_m[0]) == F(.003)+F(delta)
    assert F(rows[4].source_gap_range_m[0]) == F(.13)-F(delta)-F(.003)-F(.12)
    actual = F(.13-delta)-F(.003)-F(.12)
    assert F(rows[4].constructed_local_gap_range_m[0]) == actual > 0
    assert abs(actual-F(rows[4].source_gap_range_m[0])) <= F(rows[4].construction_error_bound_m)
    assert all(F(gap) > F('.01') for _, gap in ordinary)


@pytest.mark.parametrize('reverse', [False, True])
def test_full_affine(fixtures, tool, scene, reverse):
    a = tuple(e.limits[0] for e in scene.mechanical.model.moving)+(0.,)
    b = tuple(e.limits[1] for e in scene.mechanical.model.moving)+(.006,)
    if reverse:
        a, b = b, a
    result = review_tool_mating_segment(ROOT, fixtures, NAME, tool, a, b, max_depth=0)
    assert result.original == review_tool_segment(ROOT, fixtures, NAME, tool, a, b, max_depth=0)
    assert result.status == 'SEGMENT_REJECTED'
    assert result.applicability == 'FIXED_FIXTURE_AFFINE_LOCAL_ANALYTICAL_ONLY'
    assert len(result.original.pairs) == 378
    assert len(result.start_embedding_residuals_m) == len(result.end_embedding_residuals_m) == 5
    for i in range(101):
        delta = .006*i/100
        q = (*ZERO, delta)
        rows, _ = _derive(scene, q, q)
        for whole, part in zip(result.candidates, rows):
            low, high = map(F, whole.constructed_local_gap_range_m)
            assert low <= F(part.constructed_local_gap_range_m[0]) <= high
        low, high = map(F, result.candidates[3].constructed_engagement_range_m)
        assert low <= F(rows[3].constructed_engagement_range_m[0]) <= high


@pytest.mark.parametrize('idx,field,value', [
    (0, 'x0', -.000001), (0, 'radius', .036), (0, 'frame', 'tool_mount'),
    (1, 'shape', 'cylinder_x'), (1, 'bore', .009), (1, 'bore', .0089),
    (1, 'x0', .119999999999), (1, 'x1', .131), (2, 'radius', .0095),
    (2, 'x0', -.01), (2, 'x1', .041), (2, 'frame', 'attachment_face'),
    (3, 'shape', 'cylinder_x'), (3, 'x0', .039), (3, 'x1', .056), (3, 'radius', .004),
])
def test_component_mutation(scene, idx, field, value):
    parts = list(scene.components)
    parts[idx] = replace(parts[idx], **{field: value})
    with pytest.raises(ValueError, match='representation mismatch'):
        _derive(replace(scene, components=tuple(parts)), (*ZERO, 0.), (*ZERO, .006))


@pytest.mark.parametrize('field,value', [
    ('unloaded_slider', (.13, 1e-16, 0.)), ('slider_axis', (-1., 1e-16, 0.)),
    ('travel', (0., .007)), ('apex_in_slider', (.056, 0., 0.)),
    ('tool_sha256', 'bad'), ('definition_sha256', 'bad'), ('components', ()),
])
def test_scene_mutation(scene, field, value):
    with pytest.raises(ValueError, match='representation mismatch'):
        _derive(replace(scene, **{field: value}), (*ZERO, 0.), (*ZERO, .006))


@pytest.mark.parametrize('child', ['attachment_face', 'tool_mount'])
def test_shifted_frame(scene, child):
    model = scene.mechanical.model
    edges = tuple(replace(e, origin=Pose((e.origin.p[0], 1e-16, 0.))) if e.child == child else e
                  for e in model.edges)
    bad = replace(scene, mechanical=replace(scene.mechanical, model=replace(model, edges=edges)))
    with pytest.raises(ValueError, match='representation mismatch'):
        _derive(bad, (*ZERO, 0.), (*ZERO, .006))


@pytest.mark.parametrize('field,value', [('center', (.0175, 1e-16, 0.)), ('dimensions', (.018, .055)),
                                         ('frame', 'attachment_face')])
def test_coupling_mutation(scene, field, value):
    proxies = tuple(replace(p, **{field: value}) if p.id == 'coupling' else p for p in scene.mechanical.proxies)
    bad = replace(scene, mechanical=replace(scene.mechanical, proxies=proxies))
    with pytest.raises(ValueError, match='representation mismatch'):
        _derive(bad, (*ZERO, 0.), (*ZERO, .006))


@pytest.mark.parametrize('delta', [-1e-9, nextafter(.006, 1.), float('nan'), float('inf'), True, '0'])
def test_invalid_compression(scene, delta):
    with pytest.raises(ValueError):
        _derive(scene, (*ZERO, 0.), (*ZERO, delta))


@pytest.mark.parametrize('filename', ['pen-v1.json', 'pen-v1-definition.json'])
def test_mutated_artifact(fixtures, tool, tmp_path, filename):
    for name in ('pen-v1.json', 'pen-v1-definition.json'):
        shutil.copyfile(tool/name, tmp_path/name)
    path = tmp_path/filename
    path.write_bytes(path.read_bytes()+b' ')
    with pytest.raises(ValueError, match='STALE_REVISION'):
        review_tool_mating_configuration(ROOT, fixtures, NAME, tmp_path, (*ZERO, 0.), phase='park')


def test_actual_world_residual_not_promoted(fixtures, tool):
    q = (.1, .2, .3, -.4, .5, .6, -.7, .003)
    result = review_tool_mating_configuration(ROOT, fixtures, NAME, tool, q, phase='contact')
    assert any(F(v) != 0 for _, vec in result.start_embedding_residuals_m for v in vec)
    assert result.applicability == 'FIXED_FIXTURE_LOCAL_ANALYTICAL_ONLY'
    assert result.status == 'CONFIGURATION_REJECTED'


def test_original_stroke_and_negative_pairs(fixtures, tool):
    canvas = load_canvas(ROOT, fixtures, NAME)
    result = assess(canvas, targets(canvas, ((-.05, 0.), (.05, 0.))), (0.,), reference=ZERO)
    assert result.selected is not None
    forbidden = {tuple(sorted(p)) for p in (('pedestal_transition', 'upper_arm'), ('pedestal', 'upper_arm'),
                 ('upper_arm', 'forearm'), ('forearm', 'wig'), ('forearm', 'panel_backing'))}
    for sample in result.selected.samples:
        row = review_tool_mating_configuration(ROOT, fixtures, NAME, tool, (*sample.coordinates, .003),
                                               phase=sample.target.phase)
        assert row.status == 'CONFIGURATION_REJECTED'
        assert not forbidden & {c.pair for c in row.candidates}
        assert forbidden <= {p.pair for p in row.original.pairs}
        assert all(p.status != 'PROXY_CLEARANCE_ESTABLISHED' for p in row.original.pairs
                   if p.pair in forbidden- {('forearm', 'panel_backing')})
    negative = review_tool_mating_configuration(ROOT, fixtures, 'small-landscape-30.kinematics.json', tool,
                                                (*ZERO, 0.), phase='park')
    assert next(p for p in negative.original.pairs if p.pair == ('forearm', 'panel_backing')).status == \
        'INTERSECTION_WITNESS'
