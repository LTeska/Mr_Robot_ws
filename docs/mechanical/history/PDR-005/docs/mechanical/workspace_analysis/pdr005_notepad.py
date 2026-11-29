"""Compare alternate writing stand with original recess, both masterwork formats."""
import numpy as np
import pdr005 as p
import pdr004_screen as prev
orig=prev.boxes
# Candidate stand on opposite side of rail; old pod retained as storage.
def run():
 rows=[]; art=[]
 for name,cx,cy,z in [('recess',.945,1.195,.55),('opposite_stand',-.95,.85,.85)]:
  def boxes(height):
   b=orig(height)
   if name!='recess':b.append(('writing_stand',[cx-.175,cy-.125,.12],[cx+.175,cy+.125,z]))
   return b
  prev.boxes=boxes
  contact='notepad_pod' if name=='recess' else 'writing_stand'
  for fmt,w,d in [('landscape',2,1.5),('portrait',1.5,2)]:
   for a in range(0,91,15):
    lines=[];t=np.linspace(-1,1,31)
    for y in [cy-.065,cy,cy+.065]:
     x=cx+.10*t;lines.extend(np.column_stack([np.r_[x[0],x,x[-1]],np.full(33,y),np.r_[z+.11,np.full(31,z+.01),z+.11]]))
    T=[]
    for i,x in enumerate(lines):
     if i:T.extend(np.linspace(lines[i-1],x,max(2,int(np.linalg.norm(x-lines[i-1])/.008)+1))[1:])
     else:T.append(x)
    T=np.asarray(T);R=np.broadcast_to(np.array([[0.,0,1],[0,1,0],[-1,0,0]]),(len(T),3,3));passed=None;num=0
    for s in p.ST:
     q,ok=p.ik(T,R,s);ix,b=np.where(ok);good=ok.copy();cl=p.clearance(q[ix,b],np.full(len(ix),s),a,w,d,True,contact,True) if len(ix) else np.array([]);good[ix,b]=cl>=0;num=max(num,int(good.any(axis=1).sum()));sel=p.select(q,good)
     if sel is not None:passed=s;break
    rows.append([name,fmt,a,len(T),num,passed is not None,passed]);print(rows[-1],flush=True)
    if name!='recess':
     u,v,h=[x.ravel() for x in np.meshgrid(np.linspace(-w/2,w/2,11),np.linspace(-d/2,d/2,11),[0,.1])];cov=np.zeros(len(u),bool)
     for s in p.ST:
      ix=np.flatnonzero(~cov)
      if not len(ix):break
      q,ok=prev.test(u[ix],v[ix],h[ix],a,w,d,s);ii,b=np.where(ok)
      if len(ii):cov[ix[ii[p.clearance(q[ii,b],np.full(len(ii),s),a,w,d,True,'canvas',True)>=0]]]=True
     art.append([fmt,a,len(u),int(cov.sum())]);print('ART',art[-1],flush=True)
 p.write('PDR-005-notepad-comparison.csv',['layout','format','tilt_deg','samples','max_station_point_pass','path_pass','station_m'],rows)
 p.write('PDR-005-stand-artwork-screen.csv',['format','tilt_deg','targets','pass'],art)
 # recheck previously passing travel candidates with new stand
 import csv
 old=list(csv.reader(open(p.OUT/'PDR-005-travel-screen.csv')))[1:];q=np.deg2rad(np.array([list(map(float,r[:6])) for r in old]));good=np.ones(len(q),bool);minc=np.full(len(q),np.inf)
 for a in [0,30,60,90]:
  for w,d in [(2,1.5),(1.5,2)]:
   for s in np.linspace(-1.3,1.3,27):
    ix=np.flatnonzero(good)
    if not len(ix):break
    c=p.clearance(q[ix],np.full(len(ix),s),a,w,d,True,None,True);minc[ix]=np.minimum(minc[ix],c);good[ix]=c>=0
 new=[[*old[i][:7],float(minc[i])] for i in np.flatnonzero(good)];new.sort(key=lambda r:r[-1],reverse=True);p.write('PDR-005-stand-travel-screen.csv',['q1_deg','q2_deg','q3_deg','q4_deg','q5_deg','q6_deg','radial_proxy_m','min_sample_clearance_m'],new);print('TRAVEL WITH STAND',len(new),new[:2],flush=True)
if __name__=='__main__':run()
