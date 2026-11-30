"""TOOL-01B geometry review fixtures. No measured runtime evidence."""
from hashlib import sha256
from math import cos, radians, sin, sqrt
from pathlib import Path
from shutil import copytree

import pytest

from mr_robot_interfaces import ContractError, Validator, canonical_bytes
from mr_robot_materials import Deposition, Surface
from mr_robot_tools import ContactEvaluator, actual_mount_tcp
from mr_robot_tools.pen_candidate import (
    DEFINITION_PATH, GEOMETRY_PATH, SEED_PATH, components, definition_for, eligible_nib_pair,
    geometry, load_candidate, mass_properties, plane_clearance,
)

ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture(scope='module')
def candidate():
    validator = Validator(ROOT)
    definition, calibration = load_candidate(validator, ROOT)
    return validator, definition, calibration


def test_exact_artifact(candidate):
    _, definition, calibration = candidate
    raw = (ROOT / GEOMETRY_PATH).read_bytes()
    assert raw == canonical_bytes(geometry())
    assert definition == definition_for(raw)
    assert definition['geometry']['sha256'] == sha256(raw).hexdigest()
    assert definition['geometry']['bytes'] == len(raw)
    assert calibration.tool_id == definition['tool_id']
    assert calibration.unloaded_mount_tcp == definition['nominal_mount_tcp']
    assert not geometry()['runtime_ready']


@pytest.mark.parametrize('path', [GEOMETRY_PATH, DEFINITION_PATH, SEED_PATH])
def test_changed_artifact_rejected(tmp_path, path):
    copytree(ROOT / 'docs', tmp_path / 'docs')
    copytree(ROOT / GEOMETRY_PATH.parent, tmp_path / GEOMETRY_PATH.parent)
    changed = tmp_path / path
    changed.write_bytes(changed.read_bytes() + b' ')
    with pytest.raises(ContractError, match='STALE_REVISION'):
        load_candidate(Validator(tmp_path), tmp_path)


def test_mass_ledger_and_moments():
    parts = components()
    assert [p['id'] for p in parts] == ['holder_core', 'holder_guide', 'pen_body', 'pen_nib']
    assert sum(p['mass_kg'] for p in parts[:2]) == pytest.approx(1.)
    assert sum(p['mass_kg'] for p in parts[2:]) == pytest.approx(.04)
    assert geometry()['replace_temporary_ids'] == ['holder', 'pen']
    assert geometry()['retain_robot_side_id'] == 'coupling'
    # Independently sum first moments and axial second moments from component COMs.
    expected_com = (.9*.060 + .1*.125 + .0398*.1485 + .0002*.17375)/1.04
    expected_axial = (.9*.035**2/2 + .1*(.035**2+.0095**2)/2
                      + .0398*.009**2/2 + .0002*3*.003**2/10)
    expected_transverse = (
        .9*((.120**2+3*.035**2)/12+(.060-expected_com)**2)
        + .1*((.010**2+3*(.035**2+.0095**2))/12+(.125-expected_com)**2)
        + .0398*((.043**2+3*.009**2)/12+(.1485-expected_com)**2)
        + .0002*(3*.003**2/20+3*.015**2/80+(.17375-expected_com)**2)
    )
    nominal = mass_properties(parts, mount=True)
    assert nominal['mass_kg'] == pytest.approx(1.04)
    assert nominal['com_m'] == pytest.approx([.035+expected_com, 0, 0])
    assert nominal['inertia_kg_m2'] == pytest.approx([
        expected_axial, 0, 0, 0, expected_transverse, 0, 0, 0, expected_transverse])
    assert geometry()['moving_in_slider']['com_m'][0] == pytest.approx(
        (.0398*.0185+.0002*.04375)/.04)


@pytest.mark.parametrize('delta', [0., .001, .003, .005, .006])
def test_stack_and_internal_clearance(candidate, delta):
    _, _, calibration = candidate
    assert actual_mount_tcp(calibration, delta)['translation_m'] == pytest.approx([.22-delta, 0, 0])
    core, guide, body, nib = components()
    assert .130-delta+body['x0_m'] >= core['x1_m'] + .001-1e-12
    assert guide['x1_m']-(.130-delta+body['x0_m']) == pytest.approx(.003+delta)
    assert guide['bore_radius_m']-body['radius_m'] == pytest.approx(.0005)
    assert body['x1_m'] == nib['x0_m']
    assert .035+.130+nib['x1_m'] == pytest.approx(.220)
    assert mass_properties(components(), delta, mount=True)['com_m'][0] == pytest.approx(
        mass_properties(components(), mount=True)['com_m'][0]-.04*delta/1.04)


@pytest.mark.parametrize('angle', [0., .5, 1., 1.5, 2.])
@pytest.mark.parametrize('delta', [0., .001, .003, .005, .006])
def test_contact_plane_clearance(delta, angle):
    c, s = cos(radians(angle)), sin(radians(angle))
    result = plane_clearance(delta, angle)
    assert result['pen_nib'] == 0.
    assert result['pen_body'] == pytest.approx(.015*c-.009*s)
    assert result['holder_guide'] == pytest.approx((.055-delta)*c-.035*s)
    assert result['holder_core'] == pytest.approx((.065-delta)*c-.035*s)
    assert min(result[k] for k in result if k != 'pen_nib') > .010
    # Cone base is wholly in front of the face, so every point except apex is too.
    assert .015*c-.003*s > 0.


def screen(**changes):
    args = dict(pairs=[('pen_nib', 'panel_backing')], evidence_complete=True, phase='begin',
                intended=True, width_m=.4, height_m=.3, point_canvas=[0, 0, 0],
                tcp_canvas=[0, 0, 0], axis_canvas=[0, 0, -1])
    args.update(changes)
    return eligible_nib_pair(**args)


@pytest.mark.parametrize('changes', [dict(phase='sample'),
    dict(point_canvas=[.2, .15, 0], tcp_canvas=[.2, .15, 0]),
    dict(axis_canvas=[sin(radians(2)), 0, -cos(radians(2))])])
def test_expected_pair(changes):
    assert screen(**changes)


@pytest.mark.parametrize('changes', [dict(phase='end'), dict(phase='approach'),
    dict(intended=False), dict(evidence_complete=False), dict(pairs=[]),
    dict(pairs=[('pen_body', 'panel_backing')]), dict(pairs=[('holder_core', 'panel_backing')]),
    dict(pairs=[('holder_guide', 'panel_backing')]), dict(pairs=[('pen_nib', 'clip_left_0')]),
    dict(pairs=[('pen_nib', 'panel_backing'), ('pen_body', 'panel_backing')]),
    dict(pairs=[('pen_nib', 'panel_backing'), ('pen_nib', 'panel_backing')]),
    dict(point_canvas=[.201, 0, 0], tcp_canvas=[.201, 0, 0]),
    dict(point_canvas=[0, 0, -.001], tcp_canvas=[0, 0, -.001]),
    dict(point_canvas=[.001, 0, 0]), dict(tcp_canvas=[0, 0, .001]),
    dict(axis_canvas=[0, 0, 1]), dict(axis_canvas=[sin(radians(3)), 0, -cos(radians(3))]),
    dict(axis_canvas=[0, 0, 0]), dict(width_m=float('inf')), dict(point_canvas=None)])
def test_noneligible_pair(changes):
    assert not screen(**changes)


def pose(parent, child, xyz, q):
    return dict(frame_id=parent, child_frame_id=child, translation_m=xyz, rotation_xyzw=q)


def test_candidate_contact_and_fault_preserves_ink(candidate):
    validator, definition, calibration = candidate
    evaluator = ContactEvaluator(validator, calibration, definition, surface_id='canvas',
                                 width_m=.4, height_m=.3)
    engine = Deposition(validator, Surface('fixture', 'canvas', .4, .3), tool_id=definition['tool_id'])
    q = [0, sqrt(.5), 0, sqrt(.5)]
    state = dict(schema_version='1.0.0', kind='tool_state', episode_id='fixture',
                 sequence=0, timestamp_ns=0, tool_id=definition['tool_id'],
                 tool_revision=definition['revision'], lock_state='locked', calibration_valid=True,
                 calibration_revision=calibration.calibration_revision,
                 joints=[dict(name='pen_compliance', kind='prismatic', position=.003, velocity=0)],
                 axial_deflection_m=.003, actual_mount_tcp=actual_mount_tcp(calibration, .003))
    obs = dict(episode_id='fixture', sequence=0, timestamp_ns=0, contact_id='c1', phase='begin',
               intended_contact=True, tool_state=state, mount_id=definition['compatible_mount_id'],
               measured_surface_id='canvas', nib_contact=True,
               actual_tcp_world=pose('world', 'tool_tip', [0, 0, 1], q),
               mount_world=pose('world', 'tool_mount', [0, 0, 1.217], q),
               canvas_world=pose('world', 'canvas', [0, 0, 1], [0, 0, 0, 1]),
               force_N=.6, normal_world=[0, 0, 1])
    assert screen()
    assert engine.ingest(evaluator.classify(**obs)) is not None
    prefix = engine.state.events
    # Fixture-only gate: preserve both observed pairs, never normalize as valid contact.
    raw_pairs = [('pen_nib', 'panel_backing'), ('holder_core', 'panel_backing')]
    assert not screen(pairs=raw_pairs, phase='sample')
    engine.discontinuity(dict(schema_version='1.0.0', kind='discontinuity', episode_id='fixture',
                              sequence=0, timestamp_ns=4_000_000, end_ns=4_000_000,
                              stream_id='contact', reason='fault'))
    assert raw_pairs == [('pen_nib', 'panel_backing'), ('holder_core', 'panel_backing')]
    obs.update(sequence=1, timestamp_ns=4_000_000, phase='sample')
    state.update(sequence=1, timestamp_ns=4_000_000)
    assert engine.ingest(evaluator.classify(**obs)) is None
    assert engine.state.events == prefix
