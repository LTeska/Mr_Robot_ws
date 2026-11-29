"""PDR-004 additional assembly envelope screen; discrete poses only."""
import csv, argparse, numpy as np
from pathlib import Path
import pdr003_ik_reference as m
m.L1,m.L2=1.35,1.60
OUT=Path(__file__).parent
ST=[0,-.25,.25,-.5,.5,-.8,.8,-1.1,1.1,-1.3,1.3]
POD_TOP=.55
POD_BOTTOM=.12
def boxes(z):
 return [('post_left',[1.60,-1.27,.12],[1.80,-1.13,z]),('post_right',[1.60,1.13,.12],[1.80,1.27,z]),('foot_left',[1.45,-1.33,0],[1.95,-1.07,.12]),('foot_right',[1.45,1.07,0],[1.95,1.33,.12]),('tool_pod',[.77,-1.32,POD_BOTTOM],[1.42,-1.07,POD_TOP]),('notepad_pod',[.77,1.07,POD_BOTTOM],[1.12,1.32,POD_TOP])]
def test(u,v,h,a,w,d,s):
 q,ok,*_=m.screen(u,v,h,a,w,d,s); idx,b=np.where(ok); good=ok.copy(); t=np.deg2rad(a); st,ct=np.sin(t),np.cos(t); z=1+.45*st; C=np.array([1.7,0,z]); U=np.array([0,1,0]); V=np.array([ct,0,st]); N=np.array([-st,0,ct]);
 if not len(idx):return q,good
 S,E,W,T,R=m.fk(q[idx,b],np.full(len(idx),s));pieces=[]
 for p0,p1,r in [(S,E,.10),(E,W,.09),(W,W+(T-W)*(.135/.32),.055),(W+(T-W)*(.135/.32),W+(T-W)*(.265/.32),.035),(W+(T-W)*(.265/.32),T,.009)]:
  p=m.samples(p0,p1,31); inflate=np.linalg.norm(p1-p0,axis=1)/60+.01; pieces.append((p,r+inflate[:,None]))
 for p,r in [(S,.14),(E,.13),(W,.11)]:pieces.append((p[:,None,:],r+.01))
 passed=np.ones(len(idx),bool)
 for p,r in pieces:
  for name,lo,hi in boxes(z):passed &= (m.boxdist(p,lo,hi)-r).min(axis=1)>=-1e-10
  room=np.min(np.stack([p[:,:,0]+3.85,4.35-p[:,:,0],p[:,:,1]+5.6,3.4-p[:,:,1],p[:,:,2],4.5-p[:,:,2]],-1),axis=-1);passed &= (room-r).min(axis=1)>=0
 for p,r in pieces[:4]+pieces[5:]:
  pc=p-C; local=np.stack([pc@U,pc@V,pc@N],-1);passed &= (m.boxdist(local,[-w/2-.05,-d/2-.05,-.08],[w/2+.05,d/2+.05,0])-r).min(axis=1)>=0
 good[idx,b]=passed
 return q,good

def path(w,d,a,s,kind):
 f=np.linspace(-1,1,101);z=np.zeros_like(f);u,v={'cross':(f*w/2,z),'depth':(z,f*d/2),'diagonal':(f*w/2,f*d/2),'far_edge':(f*w/2,z+d/2),'near_edge':(f*w/2,z-d/2)}[kind];u=np.r_[np.repeat(u[0],10),u,np.repeat(u[-1],10)];v=np.r_[np.repeat(v[0],10),v,np.repeat(v[-1],10)];h=np.r_[np.linspace(.1,.01,10),z,np.linspace(.01,.1,10)];q,ok=test(u,v,h,a,w,d,s); cost=np.where(ok[0],0.,np.inf)
 for i in range(1,len(u)):
  delta=np.max(np.abs(q[i][None,:,:]-q[i-1][:,None,:]),axis=2);cost=np.where(ok[i][None,:]&(delta<=np.deg2rad(10)),np.maximum(cost[:,None],delta),np.inf).min(axis=0)
  if not np.isfinite(cost).any():return False
 return True
if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument("--raised-pods",action="store_true");args=parser.parse_args();prefix="PDR-004"
 if args.raised_pods: POD_TOP=.94;POD_BOTTOM=.65;prefix+="-raised-pods"
 rows=[]; paths=[]
 for fmt,w,d in [('landscape',2.,1.5),('portrait',1.5,2.)]:
  for a in range(0,91,15):
   uu,vv,hh=np.meshgrid(np.linspace(-w/2,w/2,11),np.linspace(-d/2,d/2,11),[0.,.1]);u,v,h=uu.ravel(),vv.ravel(),hh.ravel();covered=np.zeros(len(u),bool);fixed=0
   for s in ST:
    ix=np.flatnonzero(~covered)
    if not len(ix):break
    _,ok=test(u[ix],v[ix],h[ix],a,w,d,s);covered[ix]=ok.any(axis=1)
    if s==0:fixed=int(covered.sum())
   rows.append([fmt,a,len(u),fixed,int(covered.sum())]);print(rows[-1],flush=True)
   for kind in ['cross','depth','diagonal','far_edge','near_edge']:
    feasible=next((s for s in ST if path(w,d,a,s,kind)),None);paths.append([fmt,a,kind,feasible is not None,feasible]);
 for name,header,data in [(prefix+'-pose-screen.csv',['format','tilt_deg','targets','center_pass','any_station_pass'],rows),(prefix+'-stroke-screen.csv',['format','tilt_deg','stroke','pass','selected_station_m'],paths)]:
  with (OUT/name).open('w') as f:wr=csv.writer(f);wr.writerow(header);wr.writerows(data)
 print('TOTAL',sum(r[4] for r in rows),sum(r[2] for r in rows),'paths',sum(r[3] for r in paths),len(paths),flush=True)
