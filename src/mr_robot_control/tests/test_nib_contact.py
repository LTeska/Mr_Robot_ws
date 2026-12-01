"""Source-bound nib geometry; synthetic positives are not canonical contact."""
from fractions import Fraction as F
from itertools import product
from math import radians
import os
from pathlib import Path
import shutil

import pytest

from mr_robot_control.nib_contact import (PAIR, _box, _compression_nondecreasing, _front_evidence, _load,
                                         _rows, review_nib_configuration, review_nib_segment)
from mr_robot_control.path_feasibility import TOOL_IN_CANVAS, assess, targets
from mr_robot_control.tool_geometry import (Component, ToolPlaced, inverse_actual_tcp,
                                          review_tool_configuration, review_tool_segment)
from mr_robot_control.transforms import Pose, rotation

ROOT = Path(__file__).resolve().parents[3]
NAME = 'small-landscape-90.kinematics.json'
ZERO = (0.,)*7
NAMES = [f'{p}-{o}-{t:02d}.kinematics.json' for p, o, t in product(
    ('miniature', 'small', 'standard', 'large', 'masterwork'),
    ('landscape', 'portrait'), (0, 30, 45, 60, 90))]


@pytest.fixture(scope='session')
def inputs():
    return ROOT, Path(os.environ['ROB_MECH_FIXTURES']), NAME, Path(os.environ['ROB_TOOL_ARTIFACTS'])


def point(args, q, phase='approach', event=None):
    return review_nib_configuration(*args, q, phase=phase, contact_event=event)


def target(args, height, delta=.003):
    scene, canvas = _load(*args)
    result = inverse_actual_tcp(scene, canvas.pose @ Pose((-.05, 0., height), TOOL_IN_CANVAS),
                                0., delta, reference=ZERO)
    assert result.solutions
    return (*result.solutions[0].coordinates, delta)


@pytest.mark.parametrize('name', NAMES)
def test_complete_bound_inventory(inputs, name):
    repo, fixtures, _, artifacts = inputs
    args = repo, fixtures, name, artifacts
    q = (*ZERO, .003)
    r = point(args, q, 'park')
    assert r.original == review_tool_configuration(*args, q, phase='park')
    assert len(r.original.pairs) == (325 if name.startswith('miniature') else 378)
    assert r.status == 'CONFIGURATION_REJECTED'
    assert PAIR not in r.other_rejected_pairs
    assert not r.runtime_authorized and r.deposition_status == 'NOT_ESTABLISHED'


def synthetic(gap=0., u=0., v=0., orientation=TOOL_IN_CANVAS, tcp_shift=0., radius=.00390625):
    # Dyadic synthetic fixture; not admitted through the public bound API.
    nib = ToolPlaced(Component('pen_nib', 'pen_slider', 'cone_x', 0., .015625, radius),
                     Pose((u, v, .015625+gap), orientation))
    apex = (nib.pose @ Pose((nib.part.x1, 0., 0.))).p
    tcp = (apex[0], apex[1], apex[2]+tcp_shift)
    return _front_evidence(Pose(), .5, .5, Pose((0., 0., -.0625)),
                           (.3125, .3125, .0625), nib, _box(nib.pose.p, nib.pose.p), _box(tcp, tcp))


def test_exact_front_contact():
    r = synthetic()
    assert r.contact_geometry and r.whole_nib_nonpenetration and r.apex_is_unique_minimum
    assert r.backing_apex_gap == (0, 0)
    assert not r.positive_subthreshold_geometry


@pytest.mark.parametrize('gap', [.0009765625, .00390625, .0078125])
def test_positive_front_gap(gap):
    r = synthetic(gap)
    assert r.positive_subthreshold_geometry and r.whole_nib_nonpenetration
    assert not r.contact_geometry


@pytest.mark.parametrize('gap', [-2**-58, -.001, -.05, -.125])
def test_negative_gap_never_contact(gap):
    r = synthetic(gap)
    assert r.backing_apex_gap[0] < 0
    assert not r.contact_geometry and not r.whole_nib_nonpenetration


@pytest.mark.parametrize('u,v', [(.25, 0.),(-.25,0.),(0.,.25),(0.,-.25),(.27,0.),(.4,0.)])
def test_edge_and_margin_rejected(u, v):
    r = synthetic(u=u, v=v)
    assert not r.active_interior_established and not r.contact_geometry


@pytest.mark.parametrize('angle', [2.01, 10., 90., 180.])
def test_wrong_alignment(angle):
    r = synthetic(orientation=(Pose(r=rotation((0.,1.,0.), radians(angle))) @ Pose(r=TOOL_IN_CANVAS)).r)
    assert not r.alignment_established and not r.contact_geometry


def test_tcp_residual_not_snapped():
    r = synthetic(tcp_shift=2**-55)
    assert r.whole_nib_nonpenetration and r.backing_apex_gap == (0, 0)
    assert r.backing_tcp_gap[0] > 0 and not r.contact_geometry


def test_whole_cone_base_penetration():
    r = synthetic(gap=.001, orientation=(Pose(r=rotation((0.,1.,0.), radians(45)))
                  @ Pose(r=TOOL_IN_CANVAS)).r, radius=.1)
    assert r.backing_apex_gap[0] > 0 and not r.whole_nib_nonpenetration


def test_dual_basis_not_rounded_transpose():
    p = Pose(r=rotation((0.,0.,1.), .3))
    rows = _rows(p)
    for i, row in enumerate(rows):
        for j, col in enumerate(zip(*p.r)):
            assert sum(a*F(b) for a,b in zip(row,col)) == (i == j)


@pytest.mark.parametrize('h', [.001, .004, .007])
def test_canonical_positive_diagnostics(inputs, h):
    r = point(inputs, target(inputs, h))
    assert r.geometric_result == 'POSITIVE_FRONT_GAP_POINT_REVIEW_ONLY'
    assert r.other_rejected_pairs and r.status == 'CONFIGURATION_REJECTED'
    assert r.policy_status == 'PHASE_POLICY_UNRESOLVED_REVIEW_ONLY'


@pytest.mark.parametrize('delta', [0., .003, .006])
def test_compensated_contact_retains_signed_residual(inputs, delta):
    q = target(inputs, 0., delta)
    r = point(inputs, q, 'contact', 'begin')
    assert r.original.actual_tcp == _load(*inputs)[0].frames(q)['actual_tcp']
    assert r.evidence.alignment_established and r.evidence.active_interior_established
    assert abs(float(r.evidence.backing_apex_gap[0])) < 1e-12  # diagnostic test only
    assert not r.runtime_authorized and r.status == 'CONFIGURATION_REJECTED'
    if r.evidence.backing_apex_gap[0] < 0:
        assert not r.evidence.contact_geometry and not r.evidence.whole_nib_nonpenetration


@pytest.mark.parametrize('phase,event', [('contact',None),('contact','end'),('approach','begin'),
                                         ('park','sample'),('other',None)])
def test_invalid_phase_evidence(inputs, phase, event):
    with pytest.raises(ValueError):
        point(inputs, (*ZERO,0.), phase, event)


@pytest.mark.parametrize('delta', [-.001,.007,float('nan'),float('inf'),True,'0'])
def test_invalid_compression(inputs, delta):
    with pytest.raises(ValueError):
        point(inputs, (*ZERO,delta))


@pytest.mark.parametrize('file', ['pen-v1.json','pen-v1-definition.json'])
def test_tool_binding_mutation(inputs, tmp_path, file):
    repo, fixtures, name, artifacts = inputs
    for p in artifacts.glob('*.json'):
        shutil.copyfile(p,tmp_path/p.name)
    p = tmp_path/file
    p.write_bytes(p.read_bytes()+b' ')
    with pytest.raises(ValueError, match='STALE_REVISION'):
        point((repo,fixtures,name,tmp_path), (*ZERO,0.))


@pytest.mark.parametrize('suffix', ['kinematics.json','properties.json','SHA256SUMS'])
def test_mechanical_binding_mutation(inputs, tmp_path, suffix):
    repo, fixtures, name, artifacts = inputs
    for file in (name,name.replace('kinematics','properties'),'SHA256SUMS'):
        shutil.copyfile(fixtures/file,tmp_path/file)
    p = tmp_path/(suffix if suffix == 'SHA256SUMS' else name.replace('kinematics.json',suffix))
    p.write_bytes(p.read_bytes()+b' ')
    with pytest.raises(ValueError,match='STALE_REVISION'):
        point((repo,tmp_path,name,artifacts), (*ZERO,0.))


@pytest.mark.parametrize('phase,reverse,positive', [('retract',False,True),('approach',True,True),
                                                    ('approach',False,False),('retract',True,False),
                                                    ('transit',False,False)])
def test_fixed_robot_interval(inputs, phase, reverse, positive):
    a = target(inputs,.002,.001)
    b = (*a[:7],.006)
    if reverse:
        a,b = b,a
    r = review_nib_segment(*inputs,a,b,phase=phase)
    assert r.original == review_tool_segment(*inputs,a,b)
    assert r.evidence.positive_subthreshold_geometry
    assert (r.geometric_result == 'POSITIVE_FRONT_GAP_SUBSEGMENT_REVIEW_ONLY') == positive
    assert r.status == 'SEGMENT_REJECTED' and not r.runtime_authorized
    for j in range(5):
        q = (*a[:7], min(a[7],b[7])+abs(a[7]-b[7])*j/4)
        e = point(inputs,q).evidence
        for value, bound in ((e.backing_apex_gap,r.evidence.backing_apex_gap),
                             (e.backing_tcp_gap,r.evidence.backing_tcp_gap)):
            assert bound[0] <= value[0] <= value[1] <= bound[1]


def test_interval_crossing_plane_rejected(inputs):
    a = target(inputs,.001,.003)
    b = (*a[:7],0.)
    r = review_nib_segment(*inputs,a,b,phase='approach')
    assert r.evidence.backing_apex_gap[0] < 0
    assert not r.evidence.whole_nib_nonpenetration
    assert r.geometric_result == 'GEOMETRY_UNRESOLVED_OR_REJECTED'


def test_articulated_sweep_unresolved(inputs):
    a,b = target(inputs,.002),target(inputs,.004)
    r = review_nib_segment(*inputs,a,b,phase='retract')
    assert r.geometric_result == 'ARTICULATED_SWEEP_UNRESOLVED'
    assert r.evidence is None and r.original == review_tool_segment(*inputs,a,b)


def test_ordinary_threshold_not_changed(inputs):
    r = point(inputs,target(inputs,.011))
    assert not r.evidence.positive_subthreshold_geometry
    assert r.geometric_result == 'GEOMETRY_UNRESOLVED_OR_REJECTED'


def test_original_stroke_and_nonexempt_pairs(inputs):
    _,canvas = _load(*inputs)
    stroke = assess(canvas,targets(canvas,((-.05,0.),(.05,0.))),(0.,),reference=ZERO)
    assert stroke.selected is not None and len(stroke.selected.samples) == 21
    mandatory = {tuple(sorted(p)) for p in (('pedestal_transition','upper_arm'),('pedestal','upper_arm'),
                 ('upper_arm','forearm'),('forearm','wig'),('forearm','panel_backing'))}
    for sample in stroke.selected.samples:
        phase = sample.target.phase
        r = point(inputs,(*sample.coordinates,0.),phase,'sample' if phase == 'contact' else None)
        assert r.status == 'CONFIGURATION_REJECTED' and not r.runtime_authorized
        assert mandatory <= {p.pair for p in r.original.pairs}
        assert all(p.pair in r.other_rejected_pairs for p in r.original.pairs
                   if p.pair in mandatory and p.status != 'PROXY_CLEARANCE_ESTABLISHED')


@pytest.mark.parametrize('normal,axis,expected', [((0,0,1),(0,0,-1),True),
    ((1,1,0),(-2,1,0),False),((0,0,1),(0,0,1),False),((0,0,1),(1,0,0),False)])
def test_componentwise_monotonicity(normal, axis, expected):
    assert _compression_nondecreasing(normal, axis) == expected
