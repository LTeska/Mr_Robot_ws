"""PDR-005 integration proxy study. Python + NumPy. No simulation or production control."""
import numpy as np, csv, itertools
from pathlib import Path
import pdr004_screen as prev
import pdr003_ik_reference as m
m.L1,m.L2=1.35,1.60
OUT=Path(__file__).parent
ST=prev.ST

def panel(a,w,d):
 t=np.deg2rad(a); c,s=np.cos(t),np.sin(t)
 return np.array([1.7,0,1+.45*s]), np.array([[0,c,-s],[1,0,0],[0,s,c]]), np.array([-w/2-.05,-d/2-.05,-.08]),np.array([w/2+.05,d/2+.05,0.])

def geometry(q,s):
 S,E,W,T,R=m.fk(q,s); r2=m.rot(q[:,0],'z')@m.rot(-q[:,1],'y'); return S,E,W,T,R,r2

def ik(T,R,s):
 W=T-.32*R[:,:,0]; P=W-np.column_stack([np.zeros(len(T)),np.full(len(T),s),np.full(len(T),m.Z)]); radius=np.hypot(P[:,0],P[:,1]); yaw=np.arctan2(P[:,1],P[:,0]); cc=(np.sum(P*P,axis=1)-m.L1**2-m.L2**2)/(2*m.L1*m.L2); bend=np.arccos(np.clip(cc,-1,1)); qs=[]; oks=[]
 for flip,elbow,wflip in itertools.product([0,1],[1,-1],[0,1]):
  q1=m.wrap(yaw+flip*np.pi); q3=elbow*bend; q2=m.wrap(np.arctan2(P[:,2],radius*(-1 if flip else 1))-np.arctan2(m.L2*np.sin(q3),m.L1+m.L2*np.cos(q3))); M=(m.rot(q1,'z')@m.rot(-q2-q3,'y')).transpose(0,2,1)@R; q5=np.arccos(np.clip(M[:,0,0],-1,1)); q4=np.arctan2(M[:,1,0],-M[:,2,0]); q6=np.arctan2(M[:,0,1],M[:,0,2]);
  if wflip:q5=-q5;q4+=np.pi;q6+=np.pi
  q=np.column_stack([q1,q2,q3,m.wrap(q4),q5,m.wrap(q6)]); _,_,_,Tf,Rf=m.fk(q,np.full(len(q),s)); jm=np.min(np.minimum(q-m.LIMIT[:,0],m.LIMIT[:,1]-q),axis=1); ok=(np.abs(cc)<=1)&(np.linalg.norm(Tf-T,axis=1)<1e-8)&(np.max(np.abs(Rf-R),axis=(1,2))<1e-8)&(jm>=np.deg2rad(3))&(np.abs(np.sin(q3))>=np.sin(np.deg2rad(10)))&(np.abs(np.sin(q5))>=np.sin(np.deg2rad(5)))&(radius>=.10);qs.append(q);oks.append(ok)
 return np.stack(qs,1),np.stack(oks,1)

def clearance(q,s,a,w,d,wig=False,contact=None,extra=False):
 """Sampled conservative capsules vs boxes, plus selected nonadjacent pairs. Adjacent joints excluded. Contact exempt only last pen segment against designated surface."""
 S,E,W,T,R,r2=geometry(q,s); C,B,lo,hi=panel(a,w,d); boxes=prev.boxes(C[2]);
 if extra:
  # candidate pivot shafts extending between panel side and posts, 60mm radius box proxy
  for sign in [-1,1]:
   y0,y1=sorted([sign*(w/2+.05),sign*1.2]); boxes.append(('trunnion',[1.64,y0,C[2]-.06],[1.76,y1,C[2]+.06]))
  # four retaining clips on the back/outer margin, not on active artwork. In panel frame.
  clips=[]
  for u in [-w/2-.025,w/2+.025]:
   for v in [-d/2+.08,d/2-.08]: clips.append((np.array([u-.02,v-.04,-.08]),np.array([u+.02,v+.04,.015])))
 else: clips=[]
 pieces=[]
 for name,A,D,r in [('upper',S,E,.10),('fore',E,W,.09),('coupling',W,W+(T-W)*(.135/.32),.055),('holder',W+(T-W)*(.135/.32),W+(T-W)*(.265/.32),.035),('pen',W+(T-W)*(.265/.32),T,.009)]:
  p=m.samples(A,D,33); pieces.append((name,p,r+np.linalg.norm(D-A,axis=1)[:,None]/64+.01))
 for name,p,r in [('shoulder',S,.14),('elbow',E,.13),('wrist',W,.11)]:pieces.append((name,p[:,None,:],r+.01))
 if wig:
  # oriented box proxy, .36 x .30 x .22, centered on upper-arm local +Z at .265 m
  # sample box with 5x5x5 grid and inflate by half diagonal of grid cell
  offsets=np.array(list(itertools.product(np.linspace(-.18,.18,5),np.linspace(-.15,.15,5),np.linspace(.155,.375,5)))); p=E[:,None,:]+np.einsum('nij,kj->nki',r2,offsets); pieces.append(('wig',p,.01+np.linalg.norm([.09,.075,.055])/2))
 best=np.full(len(q),np.inf)
 for name,p,r in pieces:
  room=np.min(np.stack([p[:,:,0]+3.85,4.35-p[:,:,0],p[:,:,1]+5.6,3.4-p[:,:,1],p[:,:,2],4.5-p[:,:,2]],-1),axis=-1); best=np.minimum(best,(room-r).min(axis=1))
  for bn,blo,bhi in boxes:
   if name=='pen' and bn==contact:continue
   best=np.minimum(best,(m.boxdist(p,blo,bhi)-r).min(axis=1))
  local=(p-C)@B
  if not (name=='pen' and contact=='canvas'):best=np.minimum(best,(m.boxdist(local,lo,hi)-r).min(axis=1))
  for cl,ch in clips:best=np.minimum(best,(m.boxdist(local,cl,ch)-r).min(axis=1))
  if name!='shoulder':
   base=p-np.column_stack([np.zeros(len(q)),s,np.zeros(len(q))])[:,None,:]
   # upper capsule attaches at shoulder; ignore first 0.25m against pedestal only
   start=6 if name=='upper' else 0
   for blo,bhi in [([-.2,-.2,.4],[.2,.2,1.05]),([-.325,-.325,.15],[.325,.325,.4])]:best=np.minimum(best,(m.boxdist(base[:,start:],blo,bhi)-r).min(axis=1))
 # selected nonadjacent self collisions: wrist/tool vs upper, tool vs fore beyond joint interface.
 def segdist(p,A,D):
  V=D-A; f=np.clip(np.sum((p-A[:,None,:])*V[:,None,:],axis=2)/np.sum(V*V,axis=1)[:,None],0,1);return np.linalg.norm(p-A[:,None,:]-f[:,:,None]*V[:,None,:],axis=2)
 for name,p,r in pieces:
  if name in ('wrist','coupling','holder','pen'):best=np.minimum(best,(segdist(p,S,E)-r-.10).min(axis=1))
  if name in ('holder','pen'):best=np.minimum(best,(segdist(p,E,W-.18*(W-E)/m.L2)-r-.09).min(axis=1))
  if name=='wig':
   # allow mount contact with upper arm/elbow; forearm beyond first .20 m must clear
   best=np.minimum(best,(segdist(p,E+.20*(W-E)/m.L2,W)-r-.09).min(axis=1));best=np.minimum(best,(segdist(p,W,T)-r-.055).min(axis=1))
 return best

def select(q,ok):
 cost=np.where(ok[0],0.,np.inf); parents=[]
 for i in range(1,len(q)):
  delta=np.max(np.abs(q[i][None,:,:]-q[i-1][:,None,:]),axis=2); v=np.where(ok[i][None,:]&(delta<=np.deg2rad(10)),np.maximum(cost[:,None],delta),np.inf);parents.append(v.argmin(axis=0));cost=v.min(axis=0)
 if not np.isfinite(cost).any():return None
 k=int(cost.argmin()); idx=[k]
 for p in parents[::-1]:k=int(p[k]);idx.append(k)
 return q[np.arange(len(q)),idx[::-1]]

def write(name,header,rows):
 with (OUT/name).open('w') as f: cw=csv.writer(f);cw.writerow(header);cw.writerows(rows)

def main():
 rows=[]
 # notch: 250 x 350 pod, proposed pad 180 x 240, centered, 10mm thick; use inset 15mm active area.
 for a in [0,30,60,90]:
  for mode in ['bare','wig']:
   for kind in ['notepad','tool_inspection']:
    if kind=='notepad':
     # 3 lines across pad along study x, with lifts; flat top z=.56; no pen contact with pod except intended pad.
     t=np.linspace(-1,1,31); lines=[]
     for y in [1.13,1.195,1.26]:
      x=.945+.10*t; lines.extend(np.column_stack([np.r_[x[0],x,x[-1]],np.full(33,y),np.r_[.66,np.full(31,.56),.66]]));
     # interpolate between lines incl lift approach for continuity
     T=[]
     for i,p in enumerate(lines):
      if i:T.extend(np.linspace(lines[i-1],p,max(2,int(np.linalg.norm(p-lines[i-1])/.008)+1))[1:])
      else:T.append(p)
     T=np.asarray(T); contact='notepad_pod'
    else:
     # reach pen-tip inspection waypoint above empty rack, no attachment exchange
     T=np.column_stack([np.linspace(.87,1.32,61),np.full(61,-1.195),np.full(61,.70)]);contact=None
    R=np.broadcast_to(np.array([[0.,0,1],[0,1,0],[-1,0,0]]),(len(T),3,3)); passed=None; num=0
    for s in ST:
     q,ok=ik(T,R,s); ix,b=np.where(ok); good=ok.copy(); cl=clearance(q[ix,b],np.full(len(ix),s),a,2,1.5,mode=='wig',contact,True) if len(ix) else np.array([]);good[ix,b]=cl>=0; num=max(num,int(good.any(axis=1).sum())); sel=select(q,good)
     if sel is not None:passed=s;break
    rows.append([a,mode,kind,len(T),num,passed is not None,passed]);print(rows[-1],flush=True)
 write('PDR-005-station-screen.csv',['canvas_tilt_deg','accessory','task','path_samples','max_station_point_pass','continuous_sample_pass','station_m'],rows)
 # artwork screen, exact PDR004 candidate plus extra proxy and optional wig, 7 inclinations 11x11.
 rows=[]
 for fmt,w,d in [('landscape',2,1.5),('portrait',1.5,2)]:
  for a in range(0,91,15):
   u,v,h=[z.ravel() for z in np.meshgrid(np.linspace(-w/2,w/2,11),np.linspace(-d/2,d/2,11),[0,.1])]; cov=np.zeros((2,len(u)),bool)
   for s in ST:
    ix=np.flatnonzero(~cov[1]);
    if not len(ix):break
    q,ok=prev.test(u[ix],v[ix],h[ix],a,w,d,s);ii,b=np.where(ok)
    if not len(ii):continue
    for j,wig in enumerate([False,True]):
     c=clearance(q[ii,b],np.full(len(ii),s),a,w,d,wig,'canvas',True);cov[j,ix[ii[c>=0]]]=True
   rows.append([fmt,a,len(u),int(cov[0].sum()),int(cov[1].sum())]);print(rows[-1],flush=True)
 write('PDR-005-artwork-screen.csv',['format','tilt_deg','targets','bare_pass','wig_pass'],rows)
 # folded static posture sweep; same q at 27 stations, 4 canvas tilts, both formats. No transitions into posture.
 candidates=np.array(list(itertools.product([0,90,-90,180],[60,80,100,120,140],[ -155,-135,-115,115,135,155],[0,90],[-90,0,90],[0])),float); candidates=candidates[np.all((np.deg2rad(candidates)>=m.LIMIT[:,0]+np.deg2rad(3))&(np.deg2rad(candidates)<=m.LIMIT[:,1]-np.deg2rad(3)),axis=1)]; q=np.deg2rad(candidates); ok=np.ones(len(q),bool); minc=np.full(len(q),np.inf)
 # restrict compact carriage-local envelope horizontally, not simply a collision-free extended arm
 S,E,W,T,R,r2=geometry(q,np.zeros(len(q))); extent=np.max(np.linalg.norm(np.stack([E,W,T],1)[:,:,:2],axis=2),axis=1)+.26;ok &= extent<=1.6
 for a,w,d,s in itertools.product([0,30,60,90],[2.,1.5],[1.5,2.],np.linspace(-1.3,1.3,27)):
  if w==d:continue
  ix=np.flatnonzero(ok)
  if not len(ix):break
  c=clearance(q[ix],np.full(len(ix),s),a,w,d,True,None,True);minc[ix]=np.minimum(minc[ix],c);ok[ix]=c>=0
 rows=[[*(candidates[i].tolist()),float(extent[i]),float(minc[i])] for i in np.flatnonzero(ok)];rows.sort(key=lambda r:r[-1],reverse=True);write('PDR-005-travel-screen.csv',['q1_deg','q2_deg','q3_deg','q4_deg','q5_deg','q6_deg','radial_proxy_m','min_sample_clearance_m'],rows);print('TRAVEL',len(candidates),len(rows),rows[:2],flush=True)
if __name__=='__main__':main()
