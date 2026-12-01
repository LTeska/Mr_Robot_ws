"""Consolidated COL-DEC-002/003 predicates: no observation or policy activation."""
from fractions import Fraction as F
from itertools import product
import json
from math import radians, sin, cos
import os
from pathlib import Path
import shutil
from types import SimpleNamespace

import pytest

from mr_robot_control.geometry import Edge, Model
from mr_robot_control.nib_contact import _load, _inputs
from mr_robot_control.nib_interval import Interval, reference_frames, trig_bounds
from mr_robot_control.nib_policy import (Endpoint, STAGING, _active_box, _angle, _endpoint,
    _point_geometry, _reference_path, review_contact_policy_configuration,
    review_contact_policy_segment)
from mr_robot_control.path_feasibility import TOOL_IN_CANVAS
from mr_robot_control.tool_geometry import (Component, ToolPlaced, ToolScene, inverse_actual_tcp,
    review_tool_configuration, review_tool_segment)
from mr_robot_control.transforms import Pose, rotation

ROOT = Path(__file__).resolve().parents[3]
NAME = 'small-landscape-90.kinematics.json'
CASE = 'small-landscape-raster'
STROKE = 'stroke-000001'
ZERO = (0.,)*7
NAMES = [f'{p}-{o}-{t:02d}.kinematics.json' for p, o, t in product(
    ('miniature', 'small', 'standard', 'large', 'masterwork'),
    ('landscape', 'portrait'), (0, 30, 45, 60, 90))]


@pytest.fixture(scope='session')
def inputs():
    return ROOT, Path(os.environ['ROB_MECH_FIXTURES']), NAME, Path(os.environ['ROB_TOOL_ARTIFACTS'])


@pytest.fixture(scope='session')
def art():
    return Path(os.environ['ROB_ART_FIXTURES'])


def target(args, uv=(0., 0.), height=0., delta=.003):
    scene, canvas = _load(*args)
    ik = inverse_actual_tcp(scene, canvas.pose@Pose((*uv, height), TOOL_IN_CANVAS),
                            0., delta, reference=ZERO)
    assert ik.solutions
    return (*ik.solutions[0].coordinates, delta)


def synthetic(u=0., v=0., gap=0., angle=0., width=.5, nominal=None,
              tcp_shift=0., radius=.00390625):
    orientation = (Pose(r=rotation((0., 1., 0.), radians(angle)))@Pose(r=TOOL_IN_CANVAS)).r
    # At zero angle the dyadic construction yields exact contact including edges.
    nib = ToolPlaced(Component('pen_nib', 'pen_slider', 'cone_x', 0., .015625, radius),
                     Pose((u, v, .015625+gap), orientation))
    p = (nib.pose@Pose((nib.part.x1, 0., 0.))).p
    canvas = SimpleNamespace(pose=Pose(), width_m=width, height_m=.5)
    return _point_geometry(canvas, (F(width) if nominal is None else nominal, F(1,2)),
                           Pose((0., 0., -.0625)), (.3125, .3125, .0625), nib,
                           Pose((p[0], p[1], p[2]+tcp_shift)))


@pytest.mark.parametrize('u,v', [(.25,0.),(-.25,0.),(0.,.25),(0.,-.25),(.25,.25),(-.25,-.25)])
def test_exact_artwork_boundary_is_inclusive(u,v):
    g = synthetic(u,v)
    assert g.active_face_member and g.physical_front_interior and g.exact_front_contact


@pytest.mark.parametrize('u,v', [(.25+2**-50,0.),(.27,0.),(.3125,0.),(.4,0.),(0.,-.27)])
def test_no_margin_or_side_permission(u,v):
    g = synthetic(u,v)
    assert not g.active_face_member and not g.exact_front_contact


def test_exact_boundary_encoding_not_neighbourhood():
    g = synthetic(u=.2, width=.4, nominal=F(2,5))
    assert not g.nominal_active_member and g.stored_active_member
    assert g.exact_boundary_source_correspondence and g.exact_front_contact
    assert not synthetic(u=.2+2**-50,width=.4,nominal=F(2,5)).exact_front_contact
    nominal = (F(2,5), F(1,2))
    stored = (F(.4),F(.5))
    assert _active_box(((F(.2),F(.2)),(F(0),F(0))), nominal, stored)
    assert not _active_box(((F(1,5),F(.2)),(F(0),F(0))), nominal, stored)


@pytest.mark.parametrize('gap', [-2**-58,-.001,-.125,.001,.007])
def test_signed_gaps_never_contact(gap):
    g = synthetic(gap=gap)
    assert not g.exact_front_contact
    assert (g.backing_apex[2] > 0) == (gap > 0)
    assert g.whole_nib_nonpenetration == (gap > 0)


def test_cone_nonpenetration_and_tcp_residual():
    g = synthetic(tcp_shift=2**-55)
    assert g.whole_nib_nonpenetration and g.backing_apex[2] == 0
    assert g.backing_tcp[2] > 0 and not g.exact_front_contact
    g = synthetic(gap=.001,angle=45.,radius=.1)
    assert not g.whole_nib_nonpenetration and not g.exact_front_contact


@pytest.mark.parametrize('slope,expected', [(F(0),'WITHIN_LIMIT'),(F(349,10000),'WITHIN_LIMIT'),
    (F(34920769,10**9),'WITHIN_LIMIT'),(F(34920770,10**9),'OUTSIDE_LIMIT'),
    (F(35,1000),'OUTSIDE_LIMIT'),(F(1),'OUTSIDE_LIMIT')])
def test_exact_angle_comparison(slope,expected):
    assert _angle((0,0,1),(slope,0,-1)) == expected
    assert _angle((0,0,1),(slope,0,1)) == 'OUTSIDE_LIMIT'


@pytest.mark.parametrize('name', NAMES)
def test_every_bound_fixture_preserves_complete_inventory(inputs,name):
    repo,fixtures,_,artifacts = inputs
    args = repo,fixtures,name,artifacts
    q = (*ZERO,.003)
    r = review_contact_policy_configuration(*args,q,phase='park')
    assert r.original == review_tool_configuration(*args,q,phase='park')
    assert len(r.original.pairs) == (325 if name.startswith('miniature') else 378)
    assert r.status == 'CONFIGURATION_REJECTED' and r.review_result == 'REJECTED_OTHER_PAIRS'
    assert r.source.tcp == r.original.actual_tcp
    assert not r.runtime_authorized and r.material_deposition_eligibility == 'NOT_ESTABLISHED'
    assert r.synthetic_observation_eligibility == 'NOT_ESTABLISHED_NO_OBSERVATIONS'


@pytest.mark.parametrize('delta', [0.,.003,.006])
def test_compensated_contact_source_construction(inputs,delta):
    q = target(inputs,delta=delta)
    r = review_contact_policy_configuration(*inputs,q,phase='contact',event='begin')
    scene,_ = _load(*inputs)
    backing,nib,tcp = _inputs(scene,q)
    assert r.source.decimal_apex_attachment == F(185,1000)-F(str(delta))
    assert r.source.stored_apex_attachment == F(.13)+F(.055)-F(delta)
    assert r.source.constructed_slider_attachment == F(.13-delta)
    assert r.geometry.apex_world == tuple(F(p)+F(row[0])*F(nib.part.x1)
                                         for p,row in zip(nib.pose.p,nib.pose.r))
    assert r.geometry.tcp_world == tuple(F(x) for x in tcp.p)
    assert r.source.backing == backing.pose
    assert r.original == review_tool_configuration(*inputs,q,phase='contact')
    assert r.candidate_geometry == 'UNRESOLVED_OR_INELIGIBLE'
    assert r.status == 'CONFIGURATION_REJECTED'


@pytest.mark.parametrize('phase,event', [('contact',None),('contact','end'),('approach','begin'),
                                         ('retract','sample'),('park','sample'),('recovery',None)])
def test_invalid_phase_event(inputs,phase,event):
    with pytest.raises(ValueError):
        review_contact_policy_configuration(*inputs,(*ZERO,0.),phase=phase,event=event)


@pytest.mark.parametrize('delta', [-.001,.007,float('nan'),float('inf'),True,'0'])
def test_invalid_compression(inputs,delta):
    with pytest.raises(ValueError):
        review_contact_policy_configuration(*inputs,(*ZERO,delta),phase='contact',event='begin')


def test_plan_binding_selects_exact_endpoints(inputs,art):
    repo,_,_,_ = inputs
    _,canvas = _load(*inputs)
    plan = json.loads((art/'plans'/f'{CASE}.json').read_bytes(),parse_float=F)
    stroke = plan['strokes'][1]
    for phase,index in (('approach',0),('retract',-1)):
        e = _endpoint(repo,art,canvas,CASE,stroke['stroke_id'],phase)
        assert e.decimal_uv == tuple(stroke['points'][index][k] for k in ('u_m','v_m'))
        assert e.stored_uv == tuple(F(float(x)) for x in e.decimal_uv)
        assert e.endpoint_kind == ('first' if index == 0 else 'last')


@pytest.mark.parametrize('what', ['manifest','plan','source'])
def test_mutated_plan_inputs_rejected(inputs,art,tmp_path,what):
    shutil.copytree(art,tmp_path/'art')
    bundle = tmp_path/'art'
    manifest = json.loads((bundle/'manifest.json').read_bytes())
    entry = next(x for x in manifest['cases'] if x['case'] == CASE)
    p = bundle/('manifest.json' if what == 'manifest' else entry[what]['path'])
    p.write_bytes(p.read_bytes()+b' ')
    _,canvas = _load(*inputs)
    with pytest.raises(ValueError):
        _endpoint(ROOT,bundle,canvas,CASE,STROKE,'approach')


@pytest.mark.parametrize('case,stroke', [('small-portrait-raster',STROKE),(CASE,'unknown'),('unknown',STROKE)])
def test_wrong_plan_binding(inputs,art,case,stroke):
    _,canvas = _load(*inputs)
    with pytest.raises(ValueError):
        _endpoint(ROOT,art,canvas,case,stroke,'approach')


@pytest.mark.parametrize('phase', ['approach','retract','park','transit','recovery'])
def test_missing_transition_authority_or_wrong_phase(inputs,phase):
    with pytest.raises(ValueError):
        review_contact_policy_segment(*inputs,(*ZERO,0.),(*ZERO,0.),phase=phase)


@pytest.mark.parametrize('partitions', [0,33,True,1.5])
def test_invalid_interval_budget(inputs,partitions):
    with pytest.raises(ValueError):
        review_contact_policy_segment(*inputs,(*ZERO,0.),(*ZERO,0.),phase='contact',partitions=partitions)


@pytest.mark.parametrize('a,b', [(F(-1),F(1)),(F(1,10),F(1,5)),(F(-3),F(-2)),(F(0),F(0))])
def test_trigonometric_reference_enclosure(a,b):
    s,c = trig_bounds(Interval(a,b))
    if a == b == 0:
        assert s.bounds == (0,0) and c.bounds == (1,1)
    else:
        # Secondary numerical checks only, not the interval proof.
        for j in range(11):
            x = float(a+(b-a)*j/10)
            assert float(s.lo)-1e-15 <= sin(x) <= float(s.hi)+1e-15
            assert float(c.lo)-1e-15 <= cos(x) <= float(c.hi)+1e-15


def synthetic_path():
    # Synthetic isolated normal prismatic model, never admitted to bound APIs.
    edges = [Edge('world','rail',Pose(),'prismatic','s',(0.,0.,1.),(-1.,1.))]
    parent = 'rail'
    for i in range(1,7):
        child = f'joint{i}'
        edges.append(Edge(parent,child,Pose(),'revolute',f'J{i}',(1.,0.,0.),(-1.,1.)))
        parent = child
    edges.append(Edge(parent,'attachment_face',Pose((0.,0.,.015625),TOOL_IN_CANVAS),'fixed'))
    model = Model(tuple(edges),'synthetic')
    part = Component('pen_nib','pen_slider','cone_x',0.,.015625,.00390625)
    scene = ToolScene(SimpleNamespace(model=model),(part,),(0.,0.,0.),(-1.,0.,0.),
                      (.015625,0.,0.),(0.,.006),'synthetic','synthetic')
    canvas = SimpleNamespace(pose=Pose(),width_m=.5,height_m=.5)
    endpoint = Endpoint('synthetic','synthetic','synthetic','synthetic','synthetic','first',(F(0),F(0)),(F(0),F(0)))
    return scene,canvas,part,endpoint


@pytest.mark.parametrize('phase,reverse,success', [('approach',False,True),('retract',True,True),
                                                     ('approach',True,False),('retract',False,False)])
def test_exact_real_reference_open_interval_proof(phase,reverse,success):
    scene,canvas,part,endpoint = synthetic_path()
    start = (float(STAGING),)+(0.,)*7
    end = (0.,)*8
    if reverse:
        start,end = end,start
    points = [SimpleNamespace(geometry=SimpleNamespace(tcp_world=tuple(F(x.value.lo) for x in
              reference_frames(scene,q,q)['actual_tcp'][0]))) for q in (start,end)]
    r = _reference_path(scene,canvas,(F(1,2),F(1,2)),Pose((0.,0.,-.0625)),
                        (.3125,.3125,.0625),part,start,end,*points,phase,endpoint,4)
    assert r.normal_line_established and r.active_region_established and r.alignment_established
    assert r.unique_apex_established and r.whole_nib_nonpenetration_established
    assert r.direction_established == success
    assert r.open_interval_positive_established == success
    assert not r.exact_contact_established
    assert r.corridor_height_established


@pytest.mark.parametrize('phase', ['approach','retract'])
def test_actual_articulated_transition_not_promoted(inputs,art,phase):
    _,canvas = _load(*inputs)
    e = _endpoint(ROOT,art,canvas,CASE,STROKE,phase)
    uv = tuple(float(x) for x in e.stored_uv)
    a,b = target(inputs,uv,.05),target(inputs,uv,0.)
    if phase == 'retract':
        a,b = b,a
    r = review_contact_policy_segment(*inputs,a,b,phase=phase,art=art,case=CASE,
                                      stroke_id=STROKE,max_depth=0,partitions=4)
    assert r.original == review_tool_segment(*inputs,a,b,max_depth=0)
    assert r.reference.cells[0].interval[0] == 0 and r.reference.cells[-1].interval[1] == 1
    assert len(r.affine_coordinate_bounds) == 8 and r.rounded_coordinate_limits_established
    assert not r.represented.representation_consistency_established
    assert not r.continuous_candidate_geometry and not r.staging_ordinary_clearance
    assert not r.designated_contact_endpoint_established
    assert r.status == 'SEGMENT_REJECTED' and not r.runtime_authorized
    assert r.material_deposition_eligibility == 'NOT_ESTABLISHED'


def test_fixed_compression_positive_gap_not_complete_transition(inputs,art):
    a = target(inputs,height=.002,delta=.001)
    b = (*a[:7],.006)
    r = review_contact_policy_segment(*inputs,a,b,phase='retract',art=art,case=CASE,
                                      stroke_id=STROKE,max_depth=0,partitions=4)
    assert r.represented.scope == 'FIXED_ROBOT_CLOSED_COMPRESSION_ENCLOSURE'
    assert r.represented.whole_nib_nonpenetration_established
    assert r.represented.backing_apex_bounds[2][0] > 0
    assert not r.represented.open_interval_positive_established
    assert not r.continuous_candidate_geometry


def test_stationary_nominal_contact_does_not_snap_residual(inputs):
    q = target(inputs)
    r = review_contact_policy_segment(*inputs,q,q,phase='contact',max_depth=0,partitions=1)
    assert r.represented.scope == 'EXACT_STATIONARY_REPRESENTED'
    assert not r.continuous_candidate_geometry and r.status == 'SEGMENT_REJECTED'
    assert not r.runtime_authorized


def test_articulated_positive_endpoints_do_not_prove_nonpenetration():
    # Exact real reference: the apex is on a radius-one arc, with positive
    # gaps at the two endpoints but a negative gap halfway. Endpoint-only
    # acceptance would miss the interior crossing.
    from dataclasses import replace
    scene,canvas,part,endpoint = synthetic_path()
    edges = list(scene.mechanical.model.edges)
    edges[-1] = replace(edges[-1], origin=Pose((0.,0.,-.984375),TOOL_IN_CANVAS))
    scene = replace(scene, mechanical=SimpleNamespace(model=Model(tuple(edges),'synthetic')))
    start = (.9998,-.03,0.,0.,0.,0.,0.,0.)
    end = (.9998,.03,0.,0.,0.,0.,0.,0.)
    points = [SimpleNamespace(geometry=SimpleNamespace(tcp_world=tuple(x.value.lo for x in
              reference_frames(scene,q,q)['actual_tcp'][0]))) for q in (start,end)]
    r = _reference_path(scene,canvas,(F(1,2),F(1,2)),Pose((0.,0.,-.0625)),
                        (.3125,.3125,.0625),part,start,end,*points,'approach',endpoint,8)
    assert r.start_projection[2][0] > 0 and r.end_projection[2][0] > 0
    assert reference_frames(scene,start,end,F(1,2),F(1,2))['actual_tcp'][0][2].value.hi < 0
    assert not r.whole_nib_nonpenetration_established
    assert not r.open_interval_positive_established and not r.direction_established
    assert not r.normal_line_established
