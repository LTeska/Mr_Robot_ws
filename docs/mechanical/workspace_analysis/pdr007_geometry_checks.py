"""PDR-007 deterministic static checks; no IK, continuous collision or dynamics claim.
Run with Python, NumPy, PyYAML; emits CSV to stdout only.
"""
import csv, sys
from pathlib import Path
import numpy as np
import yaml
ROOT = Path(__file__).resolve().parents[1]
g = yaml.safe_load((ROOT/'specifications/MR-01-mechanical-candidate.yaml').read_text())
rows=[]
def check(name,value,condition,unit):
    rows.append((name, f'{value:.9g}',unit,'PASS' if condition else 'FAIL'))
# study -> world proper rotation; plan x,d is only a drawing convention.
A=np.array([[0,1,0],[-1,0,0],[0,0,1.]])
b=np.array([5.6,4.35,0.])
check('study_world_determinant',np.linalg.det(A),np.allclose(A.T@A,np.eye(3)) and np.isclose(np.linalg.det(A),1),'1')
check('rail_center_plan_d',8.2-b[1],np.isclose(8.2-b[1],g['v1_track']['centerline_plan_d']),'m')
check('canvas_center_plan_d',8.2-(A@np.array([1.7,0,1])+b)[1],np.isclose(8.2-(A@np.array([1.7,0,1])+b)[1],5.55),'m')
for angle in (0,15,30,45,60,75,90):
    a=np.deg2rad(angle); U=np.array([0,1,0]); V=np.array([np.cos(a),0,np.sin(a)]); N=np.array([-np.sin(a),0,np.cos(a)])
    B=np.column_stack((U,-V,N)); check(f'canvas_frame_{angle}',np.linalg.det(B),np.allclose(B.T@B,np.eye(3)) and np.isclose(np.linalg.det(B),1),'1')
# Screen panel bounding corners, including backing; excludes actual clamps, shafts and actuation.
min_z=99.; min_side_gap=99.; max_x=-99.; min_x=99.
for size in g['canvas_presets'].values():
    for w,d in (size,size[::-1]):
        for a in np.linspace(0,np.pi/2,901):
            C=np.array([1.7,0,1+.45*np.sin(a)]); U=np.array([0,1,0]); V=np.array([np.cos(a),0,np.sin(a)]); N=np.array([-np.sin(a),0,np.cos(a)])
            for u in (-w/2-.05,w/2+.05):
                for v in (-d/2-.05,d/2+.05):
                    for h in (-.08,0):
                        p=C+u*U+v*V+h*N; min_z=min(min_z,p[2]); min_x=min(min_x,p[0]); max_x=max(max_x,p[0]); min_side_gap=min(min_side_gap,1.13-abs(p[1]))
check('panel_lowest_corner_sample',min_z,min_z>0,'m')
check('panel_to_post_side_gap',min_side_gap,min_side_gap>0,'m')
check('panel_near_extent',min_x,min_x>=.6-1e-9,'m')
check('panel_far_extent',max_x,max_x<=2.8+1e-9,'m')
# Rail-carriage end and lateral static clearances, no articulated swept volume.
rail=g['v1_track']; end_gap=(rail['usable_center_x'][0]-rail['physical_x'][0])-.325
check('carriage_end_margin',end_gap,end_gap>=0,'m')
check('carriage_to_workstation_long_edge',.6-.325,.6-.325>0,'m')
check('tool_axial_stack',.1+.035+.13+.055,np.isclose(.1+.035+.13+.055,.32),'m')
# Compliance arithmetic only; linear spring assumption no damping, no contact simulation.
for force in (.2,.6,1.):
    x=force/200; check(f'pen_static_compression_{force:.1f}N',x,0<x<=.006,'m')
check('sample_spacing_at_trial_speed',.05/250,.05/250<=.00025,'m')
writer=csv.writer(sys.stdout);writer.writerow(['check','value','unit','result']);writer.writerows(rows)
if any(r[-1]!='PASS' for r in rows):sys.exit(1)
