"""Additional sampled masterwork strokes, with new stand, wig, clips, trunnions."""
import numpy as np
import pdr005 as p
import pdr004_screen as prev
orig=prev.boxes
def boxes(z):return orig(z)+[('writing_stand',[-1.125,.725,.12],[-.775,.975,.85])]
prev.boxes=boxes
rows=[]
for fmt,w,d in [('landscape',2,1.5),('portrait',1.5,2)]:
 for a in range(0,91,15):
  for kind in ['cross','depth','diagonal','far_edge','near_edge']:
   f=np.linspace(-1,1,101);z=np.zeros_like(f);u,v={'cross':(f*w/2,z),'depth':(z,f*d/2),'diagonal':(f*w/2,f*d/2),'far_edge':(f*w/2,z+d/2),'near_edge':(f*w/2,z-d/2)}[kind];u=np.r_[np.repeat(u[0],10),u,np.repeat(u[-1],10)];v=np.r_[np.repeat(v[0],10),v,np.repeat(v[-1],10)];h=np.r_[np.linspace(.1,.01,10),z,np.linspace(.01,.1,10)];station=None;peak=None
   for s in p.ST:
    q,ok=prev.test(u,v,h,a,w,d,s);ix,b=np.where(ok);good=ok.copy();c=p.clearance(q[ix,b],np.full(len(ix),s),a,w,d,True,'canvas',True) if len(ix) else np.array([]);good[ix,b]=c>=0;sel=p.select(q,good)
    if sel is not None:station=s;peak=float(np.rad2deg(np.max(np.abs(np.diff(sel,axis=0)))));break
   rows.append([fmt,a,kind,station is not None,station,peak]);print(rows[-1],flush=True)
p.write('PDR-005-stand-strokes.csv',['format','tilt_deg','stroke','pass','station_m','peak_adjacent_step_deg'],rows)
