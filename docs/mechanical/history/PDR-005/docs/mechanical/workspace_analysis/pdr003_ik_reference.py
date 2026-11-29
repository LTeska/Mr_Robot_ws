"""PDR-003: analytic six-axis pose and provisional clearance screen. NumPy, Matplotlib."""
from pathlib import Path
from itertools import product
import csv,numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'workspace_analysis'
L1,L2,Z,TOOL=1.45,1.50,1.15,.32
LIMIT=np.deg2rad([[-180,180],[-115,150],[-165,165],[-180,180],[-125,125],[-180,180]])
SIZES={'miniature':(.15,.15),'small':(.4,.3),'standard':(.8,.6),'large':(1.2,1.),'masterwork':(2.,1.5)}
# Study frame x toward canvas, y along world +X, z up. world=(5.6+y,4.35-x,z).
def wrap(q):return (q+np.pi)%(2*np.pi)-np.pi
def rot(q,axis):
 c,s=np.cos(q),np.sin(q);z=np.zeros_like(c);o=np.ones_like(c)
 vals={'x':[o,z,z,z,c,-s,z,s,c],'y':[c,z,s,z,o,z,-s,z,c],'z':[c,-s,z,s,c,z,z,z,o]}[axis]
 return np.stack(vals,-1).reshape(-1,3,3)
def fk(q,rail):
 r1=rot(q[:,0],'z');r2=r1@rot(-q[:,1],'y');r3=r2@rot(-q[:,2],'y');r=r3@rot(q[:,3],'x')@rot(q[:,4],'y')@rot(q[:,5],'x');S=np.column_stack([np.zeros(len(q)),rail,np.full(len(q),Z)]);E=S+L1*r2[:,:,0];W=E+L2*r3[:,:,0];T=W+TOOL*r[:,:,0];return S,E,W,T,r
def samples(a,b,n=21):return a[:,None,:]+(b-a)[:,None,:]*np.linspace(0,1,n)[None,:,None]
def boxdist(p,lo,hi):return np.linalg.norm(np.maximum(np.maximum(lo-p,p-hi),0),axis=-1)
def screen(u,v,lift,angle,w,d,mode):
 t=np.deg2rad(angle);st,ct=np.sin(t),np.cos(t);C=np.array([1.7,0,1+.45*st]);U=np.array([0,1,0]);V=np.array([ct,0,st]);N=np.array([-st,0,ct]);R=np.column_stack([-N,U,np.cross(-N,U)])
 T=C+u[:,None]*U+v[:,None]*V+lift[:,None]*N;W=T+TOOL*N;rail=u if mode=='aligned' else np.full_like(u,float(mode) if mode!='fixed' else 0.);S=np.column_stack([np.zeros(len(u)),rail,np.full(len(u),Z)]);P=W-S
 radius=np.hypot(P[:,0],P[:,1]);yaw=np.arctan2(P[:,1],P[:,0]);cc=(np.sum(P*P,axis=1)-L1*L1-L2*L2)/(2*L1*L2);reach=(np.abs(cc)<=1)&(np.abs(rail)<=1.3);bend=np.arccos(np.clip(cc,-1,1));qs=[];oks=[];masks=[];errors=[];clearances=[]
 for flip,elbow,wflip in product([0,1],[1,-1],[0,1]):
  q1=wrap(yaw+flip*np.pi);q3=elbow*bend;q2=wrap(np.arctan2(P[:,2],radius*(-1 if flip else 1))-np.arctan2(L2*np.sin(q3),L1+L2*np.cos(q3)));M=(rot(q1,'z')@rot(-q2-q3,'y')).transpose(0,2,1)@R
  q5=np.arccos(np.clip(M[:,0,0],-1,1));q4=np.arctan2(M[:,1,0],-M[:,2,0]);q6=np.arctan2(M[:,0,1],M[:,0,2]);
  if wflip:q5=-q5;q4+=np.pi;q6+=np.pi
  q=np.column_stack([q1,q2,q3,wrap(q4),q5,wrap(q6)]);S,E,Wf,Tf,Rf=fk(q,rail);err=np.linalg.norm(Tf-T,axis=1);re=np.max(np.abs(Rf-R),axis=(1,2));pose=reach&(err<1e-8)&(re<1e-8);jm=np.min(np.minimum(q-LIMIT[:,0],LIMIT[:,1]-q),axis=1);joints=pose&(jm>=0);margin=joints&(jm>=np.deg2rad(3))&(np.abs(np.sin(q3))>=np.sin(np.deg2rad(10)))&(np.abs(np.sin(q5))>=np.sin(np.deg2rad(5)))&(radius>=.10)
  clear=np.full(len(u),np.inf)
  for a,b,rr,ln in [(S,E,.10,L1),(E,Wf,.09,L2)]:
   p=samples(a,b);pr=rr+ln/40+.01;pc=p-C;local=np.stack([pc@U,pc@V,pc@N],-1);panel=boxdist(local,[-w/2,-d/2,-.03],[w/2,d/2,0]).min(axis=1)-pr
   room=np.min(np.stack([p[:,:,0]+3.85,4.35-p[:,:,0],p[:,:,1]+5.6,3.4-p[:,:,1],p[:,:,2],4.5-p[:,:,2]],-1),axis=(1,2))-pr
   base=p-np.column_stack([np.zeros(len(u)),rail,np.zeros(len(u))])[:,None,:];ped=boxdist(base,[-.2,-.2,.4],[.2,.2,Z-.15]).min(axis=1)-pr;carr=boxdist(base,[-.325,-.325,.15],[.325,.325,.4]).min(axis=1)-pr;clear=np.minimum.reduce([clear,panel,room,ped,carr])
  # tool shaft against upper arm; 50 mm tip exemption for intended canvas contact.
  p=samples(Wf,Tf,17);a=E-S;pa=p-S[:,None,:];f=np.clip(np.sum(pa*a[:,None,:],axis=2)/L1**2,0,1);dist=np.linalg.norm(pa-f[:,:,None]*a[:,None,:],axis=2).min(axis=1);clear=np.minimum(clear,dist-.16)
  p=samples(Wf,Tf+(Wf-Tf)*(.05/TOOL),17);pc=p-C;local=np.stack([pc@U,pc@V,pc@N],-1);clear=np.minimum(clear,boxdist(local,[-w/2,-d/2,-.03],[w/2,d/2,0]).min(axis=1)-.035)
  wc=Wf-C;local=np.stack([wc@U,wc@V,wc@N],-1);clear=np.minimum(clear,boxdist(local,[-w/2,-d/2,-.03],[w/2,d/2,0])-.12)
  ok=margin&(clear>=0);qs.append(q);oks.append(ok);masks.append(np.stack([pose,joints,margin,ok],-1));errors.append(np.stack([err,re],-1));clearances.append(clear)
 return np.stack(qs,1),np.stack(oks,1),np.stack(masks,1),np.stack(errors,1),np.stack(clearances,1)
def pathcheck(w,d,angle,mode,kind):
 f=np.linspace(-1,1,101);z=np.zeros_like(f);u,v={'cross':(f*w/2,z),'depth':(z,f*d/2),'diagonal':(f*w/2,f*d/2),'far_edge':(f*w/2,z+d/2),'near_edge':(f*w/2,z-d/2)}[kind];u=np.r_[np.repeat(u[0],10),u,np.repeat(u[-1],10)];v=np.r_[np.repeat(v[0],10),v,np.repeat(v[-1],10)];h=np.r_[np.linspace(.1,.01,10),z,np.linspace(.01,.1,10)];q,ok,*_=screen(u,v,h,angle,w,d,mode);cost=np.where(ok[0],0.,np.inf)
 for i in range(1,len(u)):
  delta=np.max(np.abs(q[i][None,:,:]-q[i-1][:,None,:]),axis=2);cost=np.where(ok[i][None,:]&(delta<=np.deg2rad(10)),np.maximum(cost[:,None],delta),np.inf).min(axis=0)
  if not np.isfinite(cost).any():return False,i,np.nan
 return True,-1,float(np.rad2deg(cost.min()))
def main():
 rows=[];paths=[];maxerr=np.zeros(2)
 for name,(w0,d0) in SIZES.items():
  for fmt,(w,d) in [('landscape',(w0,d0)),('portrait',(d0,w0))]:
   for angle in (range(0,91,15)):
    n=11;uu,vv,hh=np.meshgrid(np.linspace(-w/2,w/2,n),np.linspace(-d/2,d/2,n),[0.,.1]);u,v,h=uu.ravel(),vv.ravel(),hh.ravel()
    for mode in ['aligned','fixed']:
     q,ok,m,e,cl=screen(u,v,h,angle,w,d,mode);counts=m.any(axis=1).sum(axis=0);maxerr=np.maximum(maxerr,e[m[:,:,0]].max(axis=0) if m[:,:,0].any() else 0);best=np.where(ok,cl,-np.inf).max(axis=1);rows.append([name,fmt,angle,n,mode,len(u),*counts,float(best[np.isfinite(best)].min()) if ok.any() else np.nan])
    if name=='masterwork' and angle%15==0:
     for mode,kind in product(['aligned','fixed'],['cross','depth','diagonal','far_edge','near_edge']):paths.append([fmt,angle,mode,kind,*pathcheck(w,d,angle,mode,kind)])
 for fn,head,data in [('PDR-003-pose-screen.csv',['canvas','format','tilt_deg','grid_n','carriage','targets','pose_ik','joint_limits','joint_margin_and_singularity','proxy_collision_pass','min_best_proxy_clearance_m'],rows),('PDR-003-stroke-screen.csv',['format','tilt_deg','carriage','stroke','sampled_continuity_pass','first_failed_sample','min_peak_joint_step_deg'],paths)]:
  with (OUT/fn).open('w') as f:cw=csv.writer(f);cw.writerow(head);cw.writerows(data)
 for mode in ['aligned','fixed']:
  a=np.array([r[5:10] for r in rows if r[4]==mode]);print(mode,'counts',a.sum(axis=0),'stroke',sum(p[4] for p in paths if p[2]==mode),'/',sum(p[2]==mode for p in paths));print('worst',sorted([r for r in rows if r[4]==mode],key=lambda r:r[9]/r[5])[:5]);print('failed strokes',[p for p in paths if p[2]==mode and not p[4]][:20])
 print('max residual',maxerr)
 q,ok,m,e,cl=screen(np.array([0.]),np.array([1.]),np.array([0.]),0,1.5,2,'fixed');idx=int(np.argmax(np.where(ok[0],cl[0],-np.inf)));S,E,W,T,R=fk(q[:,idx],np.array([0.]));pts=np.vstack([S,E,W,T]);print('example',np.rad2deg(q[0,idx]),ok[0,idx],pts)
 fig,ax=plt.subplots(figsize=(9,7));ax.set_aspect('equal');ax.set(xlim=(-.65,3.25),ylim=(-.1,4.5),xlabel='Perpendicular distance from rail (m)',ylabel='Elevation (m)');ax.grid(alpha=.18);ax.plot([-.325,.325,.325,-.325,-.325],[.15,.15,.4,.4,.15],color='#566670');ax.plot([-.2,.2,.2,-.2,-.2],[.4,.4,1.,1.,.4],color='#566670');ax.plot([0,0],[1,1.15],lw=10,color='#566670');ax.plot([.7,2.7],[1,1],lw=5,color='#a5804f',label='Flat portrait masterwork');ax.plot(pts[:3,0],pts[:3,2],lw=13,color='#566670',solid_capstyle='round');ax.plot(pts[:3,0],pts[:3,2],lw=7,color='#c1d1d5',solid_capstyle='round');ax.plot(pts[2:,0],pts[2:,2],lw=4,color='#966b47');ax.scatter(pts[:,0],pts[:,2],color='#246d79',zorder=4)
 for p,l,off in zip(pts,['J2 shoulder','J3 elbow','J4–J6 wrist','Pen TCP'],[(-.12,.12),(0,.18),(.1,.18),(.1,-.17)]):ax.annotate(l,p[[0,2]],xytext=(p[0]+off[0],p[2]+off[1]),fontsize=10)
 for a,b,label in [(pts[0],pts[1],'1.450 m'),(pts[1],pts[2],'1.500 m')]:ax.text((a[0]+b[0])/2-.06,(a[2]+b[2])/2+.10,label,fontsize=10,bbox=dict(facecolor='white',edgecolor='none',alpha=.9))
 ax.text(.03,4.30,'J1 yaw about vertical; ideal intersecting wrist axes.\nFlat portrait far-edge contact, fixed carriage.\nHousing, supports and offsets remain provisional.',fontsize=10,va='top');ax.legend(loc='lower right');fig.suptitle('DWG-007-E | MR-01 kinematic candidate',fontsize=18,fontweight='bold');fig.tight_layout();fig.savefig(ROOT/'drawings/DWG-007-E.svg');fig.savefig(ROOT/'DWG-007-E.png',dpi=160);plt.close(fig)
if __name__=='__main__':main()
