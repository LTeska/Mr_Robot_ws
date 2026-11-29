"""Masterwork-only dimensional sensitivity, same pose screen. Candidate pedestal top follows shoulder."""
import importlib.util, pathlib, csv, numpy as np
p=pathlib.Path(__file__).with_name('reproduce-pdr-003.py'); spec=importlib.util.spec_from_file_location('screen',p); m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
# Shoulder changes must move pedestal top with shoulder; main screen uses Z-.15.
rows=[]
for name,l1,l2,z in [('E',1.45,1.50,1.15),('E-low',1.45,1.50,.95),('E-high',1.45,1.50,1.40),('E-high2',1.45,1.50,1.65),('E-ratio',1.35,1.60,1.15)]:
 m.L1,m.L2,m.Z=l1,l2,z
 for fmt,w,d in [('landscape',2.,1.5),('portrait',1.5,2.)]:
  for a in range(0,91,15):
   uu,vv,hh=np.meshgrid(np.linspace(-w/2,w/2,11),np.linspace(-d/2,d/2,11),[0.,.1]);u,v,h=uu.ravel(),vv.ravel(),hh.ravel()
   for mode in ['aligned','fixed']:
    q,ok,mask,e,cl=m.screen(u,v,h,a,w,d,mode);rows.append([name,l1,l2,z,fmt,a,mode,len(u),*mask.any(axis=1).sum(axis=0)])
with p.with_name('PDR-003-sensitivity.csv').open('w') as f:
 wr=csv.writer(f);wr.writerow(['candidate','L1_m','L2_m','shoulder_z_m','format','tilt_deg','carriage','targets','pose_ik','joint_limits','joint_margin_and_singularity','proxy_collision_pass']);wr.writerows(rows)
for name in dict.fromkeys(r[0] for r in rows):
 print(name,[(mode,np.array([r[7:] for r in rows if r[0]==name and r[6]==mode]).sum(axis=0).tolist()) for mode in ['aligned','fixed']])
