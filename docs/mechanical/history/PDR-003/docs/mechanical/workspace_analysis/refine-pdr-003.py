"""Refinement: preferred ratio, masterwork, every 5 degrees and 21x21 grid."""
import importlib.util,pathlib,csv,numpy as np
p=pathlib.Path(__file__).with_name('reproduce-pdr-003.py');s=importlib.util.spec_from_file_location('screen',p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);m.L1,m.L2=1.35,1.60
stations=[0.,-.25,.25,-.5,.5,-.8,.8,-1.1,1.1,-1.3,1.3];rows=[]
for fmt,w,d in [('landscape',2.,1.5),('portrait',1.5,2.)]:
 for a in range(0,91,5):
  uu,vv,hh=np.meshgrid(np.linspace(-w/2,w/2,21),np.linspace(-d/2,d/2,21),[0.,.1]);u,v,h=uu.ravel(),vv.ravel(),hh.ravel();covered=np.zeros(len(u),bool)
  for st in stations:
   idx=np.flatnonzero(~covered)
   if not len(idx):break
   q,ok,*_=m.screen(u[idx],v[idx],h[idx],a,w,d,st);covered[idx]=ok.any(axis=1)
  rows.append([fmt,a,len(u),covered.sum()]);
  if not covered.all():print('uncovered',rows[-1])
with p.with_name('PDR-003-refined-masterwork.csv').open('w') as f:wr=csv.writer(f);wr.writerow(['format','tilt_deg','targets','covered_at_one_or_more_fixed_stations']);wr.writerows(rows)
print('refinement',sum(r[3] for r in rows),'/',sum(r[2] for r in rows))
