"""Test additional fixed carriage stations on the same V1 straight rail; no loop."""
import importlib.util,pathlib,csv,numpy as np
p=pathlib.Path(__file__).with_name('reproduce-pdr-003.py');s=importlib.util.spec_from_file_location('screen',p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
rows=[]; paths=[]; stations=[0.,-.25,.25,-.5,.5,-.8,.8,-1.1,1.1,-1.3,1.3]
for name,l1,l2 in [('E',1.45,1.5),('E-ratio',1.35,1.6)]:
 m.L1,m.L2=l1,l2
 for canvas,(w0,d0) in m.SIZES.items():
  for fmt,w,d in [('landscape',w0,d0),('portrait',d0,w0)]:
   for a in range(0,91,15):
    uu,vv,hh=np.meshgrid(np.linspace(-w/2,w/2,11),np.linspace(-d/2,d/2,11),[0.,.1]);u,v,h=uu.ravel(),vv.ravel(),hh.ravel(); covered=np.zeros(len(u),bool)
    for st in stations:
     q,ok,*_=m.screen(u,v,h,a,w,d,st);covered|=ok.any(axis=1)
     if covered.all():break
    rows.append([name,canvas,fmt,a,len(u),covered.sum()])
    if canvas=='masterwork':
     for kind in ['cross','depth','diagonal','far_edge','near_edge']:
      for st in stations:
       good,idx,peak=m.pathcheck(w,d,a,st,kind)
       if good:break
      paths.append([name,fmt,a,kind,good,st if good else '',peak if good else ''])
 for rr in [r for r in rows if r[0]==name and r[4]!=r[5]]:print('uncovered',rr)
 print(name,'coverage',sum(r[5] for r in rows if r[0]==name),'/',sum(r[4] for r in rows if r[0]==name),'paths',sum(r[4] for r in paths if r[0]==name),'/',sum(r[0]==name for r in paths))
 print('failed strokes',[r[:4] for r in paths if r[0]==name and not r[4]])
for fn,head,data in [('PDR-003-rail-options.csv',['candidate','canvas','format','tilt_deg','targets','covered_at_one_or_more_fixed_stations'],rows),('PDR-003-stroke-options.csv',['candidate','format','tilt_deg','stroke','sampled_continuity_pass','selected_station_offset_m','min_peak_joint_step_deg'],paths)]:
 with p.with_name(fn).open('w') as f:wr=csv.writer(f);wr.writerow(head);wr.writerows(data)
