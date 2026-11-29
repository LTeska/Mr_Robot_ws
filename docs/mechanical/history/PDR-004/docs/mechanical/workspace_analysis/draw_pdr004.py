from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle,Circle,Arc,Ellipse,FancyBboxPatch
from matplotlib.backends.backend_agg import FigureCanvasAgg
import pdr004_screen as p
m=p.m
ROOT=Path(__file__).parents[1]; OUT=ROOT/'drawings'
C='#344e61'; F='#c6d8de'; B='#a87a4c'; L='#137c80'; G='#e8e0d2'
def rect(ax,x,y,w,h,c=F,edge=C,**kw): ax.add_patch(Rectangle((x,y),w,h,facecolor=c,edgecolor=edge,linewidth=1.2,**kw))
def circ(ax,x,y,r,c=F,**kw):ax.add_patch(Circle((x,y),r,facecolor=c,edgecolor=C,linewidth=1.2,**kw))
def line(ax,a,b,**kw):ax.plot([a[0],b[0]],[a[1],b[1]],**kw)
def dim(ax,a,b,label,off=(0,0)):
 ax.annotate('',b,a,arrowprops=dict(arrowstyle='<->',color=C,lw=.9)); ax.text((a[0]+b[0])/2+off[0],(a[1]+b[1])/2+off[1],label,ha='center',va='center',fontsize=9,color=C,bbox=dict(fc='white',ec='none',pad=1.3))
def setup(ax,title,xlim,ylim,xlabel='m',ylabel='m'):
 ax.set(xlim=xlim,ylim=ylim,xlabel=xlabel,ylabel=ylabel);ax.set_aspect('equal');ax.set_title(title,loc='left',fontsize=12,fontweight='bold',color=C,pad=10);ax.grid(alpha=.13);ax.set_axisbelow(True)
def save(fig,id,title):
 fig.suptitle(f'{id}  |  {title}',x=.06,ha='left',fontsize=19,fontweight='bold',color=C);fig.text(.06,.025,'MR-01  •  PDR-004 / rev 0.4.0  •  PRELIMINARY SIMULATION ENVELOPES — NOT FOR MANUFACTURE',fontsize=9,color=C);fig.tight_layout(rect=[.03,.065,.98,.92]);fig.savefig(OUT/(id+'.svg'));fig.savefig(OUT/(id+'.png'),dpi=135);plt.close(fig)
# arm assembly from actual far edge posture, chosen feasible branch
fig,ax=plt.subplots(figsize=(11,7));setup(ax,'Side elevation — flat portrait, far-edge contact',(-.65,3.3),(-.1,4.5),'Distance from rail (m)','Elevation (m)')
q,ok=p.test(np.array([0.]),np.array([1.]),np.array([0.]),0,1.5,2.,0);k=np.flatnonzero(ok[0])[0];S,E,W,T,_=m.fk(q[:,k],np.array([0.]));pts=np.vstack([S,E,W,T])[:,[0,2]]
rect(ax,-.325,.15,.65,.25);rect(ax,-.2,.4,.4,.60);rect(ax,-.16,1.0,.32,.15);rect(ax,.65,.92,2.1,.08,G,B);line(ax,[-.45,.15],[.45,.15],c=C,lw=5)
for a,b,r in [(pts[0],pts[1],.1),(pts[1],pts[2],.09)]:
 v=b-a;n=np.array([-v[1],v[0]])/np.linalg.norm(v)*r;ax.fill(*np.array([a+n,b+n,b-n,a-n]).T,fc=F,ec=C,lw=1.2)
for i,r in enumerate([.14,.13,.11]):circ(ax,*pts[i],r);circ(ax,*pts[i],.025,L)
line(ax,pts[2],pts[3],c=B,lw=4);ax.scatter(*pts[3],s=15,c=L,zorder=5)
for a,b,l in [(pts[0],pts[1],'1,350 mm'),(pts[1],pts[2],'1,600 mm')]:
 v=b-a;n=np.array([-v[1],v[0]])/np.linalg.norm(v)*.22;dim(ax,a+n,b+n,l)
for i,l in enumerate(['J2 / Ø280','J3 / Ø260','J4–6 / Ø220','TCP']):ax.annotate(l,pts[i],xytext=pts[i]+np.array([.14,.18 if i<3 else -.22]),fontsize=9,arrowprops=dict(arrowstyle='-',color=C))
dim(ax,(-.48,0),(-.48,1.15),'1,150',(.0,0));ax.axhline(4.5,ls='--',color=C);ax.text(.1,4.15,'J1: vertical yaw; J2/J3: pitch; J4/J5/J6: X/Y/X wrist\nEnvelope diameters, not final casing shapes. No wig modeled.',fontsize=10)
save(fig,'DWG-006-E2','Arm assembly envelope')
# carriage
fig,(a,b)=plt.subplots(1,2,figsize=(11,6));setup(a,'End elevation',(-.6,.6),(-.05,.62),'Across rail (m)','Elevation (m)');rect(a,-.325,.15,.65,.25);rect(a,-.24,0,.48,.15,G);rect(a,-.19,.105,.10,.045,C);rect(a,.09,.105,.1,.045,C);rect(a,-.2,.4,.4,.12);dim(a,(-.325,.55),(.325,.55),'650 mm');dim(a,(.46,.15),(.46,.4),'250 mm');a.text(0,.045,'150 mm rail top',ha='center',fontsize=8)
setup(b,'Top view — straight and future curve',(-.9,1.55),(-.8,1.35),'m','m');t=np.linspace(0,np.pi/2,100);R=.75; b.plot(R*np.cos(t),R*np.sin(t),color=C,lw=3);b.plot((R+.24)*np.cos(t),(R+.24)*np.sin(t),c=C,lw=1);b.plot((R-.24)*np.cos(t),(R-.24)*np.sin(t),c=C,lw=1);b.plot([0,-.75],[R,R],c=C,lw=3);rect(b,-.325,R-.325,.65,.65,alpha=.75);b.plot([-.21,.21],[R,R],'o',c=L);dim(b,(-.21,R+.43),(.21,R+.43),'420 mm guides');b.text(.65,.12,'R750\nfuture',fontsize=10,color=C);b.text(-.78,-.6,'Guide mechanism and turnout TBD',fontsize=9);save(fig,'DWG-005-E2','Carriage and rail envelopes')
# coupling + pen: axis in mm
for id,title,holder in [('DWG-008-E2','Universal wrist coupling',False),('DWG-009-E2','Black ink pen assembly',True)]:
 fig,ax=plt.subplots(figsize=(11,5));setup(ax,'Axial section — final wrist local +X toward tool tip',(-125,350),(-130,130),'Axial distance from wrist center (mm)','Radius (mm)');ax.axhline(0,ls='-.',color=C,lw=.8);circ(ax,0,0,110);rect(ax,80,-45,20,90,G);rect(ax,100,-55,35,110,F);rect(ax,135,-35,130,70,G);rect(ax,265,-9,30,18,B);ax.fill([295,320,295],[-9,0,9],fc=B,ec=C);ax.scatter(320,0,c=L,s=12);dim(ax,(0,120),(100,120),'100');dim(ax,(100,-78),(135,-78),'35');dim(ax,(135,-78),(265,-78),'130');dim(ax,(265,-78),(320,-78),'55');dim(ax,(0,-116),(320,-116),'320 mm total');ax.text(0,55,'Wrist',ha='center',fontsize=10);ax.annotate('Ø110 coupling\nkeyed face / lock TBD',(118,55),(155,92),arrowprops=dict(arrowstyle='-',color=C),fontsize=9);ax.annotate('Ø70 holder max',(200,35),(245,65),arrowprops=dict(arrowstyle='-',color=C),fontsize=9);ax.annotate('Ø18 pen envelope; tapered nib',(298,5),(235,-47),arrowprops=dict(arrowstyle='-',color=C),fontsize=9);save(fig,id,title)
# cradle plan and elevation
fig,(a,b)=plt.subplots(1,2,figsize=(12,7));setup(a,'Plan — landscape, horizontal',( -.45,3.2),(-1.6,1.6),'Toward workstation (m)','Along rail (m)');rect(a,.6,-1.35,2.2,2.7,'none',B,linestyle='--');rect(a,.95,-1,1.5,2,G,B);rect(a,.90,-1.05,1.6,2.1,'none',B);a.axvline(0,c=C,lw=4);rect(a,-.325,-.325,.65,.65);forbidden=None
for name,lo,hi in p.boxes(1.):rect(a,lo[0],lo[1],hi[0]-lo[0],hi[1]-lo[1],F if 'pod' not in name else '#d3b48a');
a.text(1.0,-1.19,'Tools',fontsize=8,ha='center');a.text(.95,1.19,'Pad',fontsize=8,ha='center');a.text(1.7,0,'Canvas',ha='center',fontsize=10);dim(a,(0,-1.48),(1.7,-1.48),'1,700 mm')
setup(b,'Side view — portrait tilt envelope',(-.4,3.15),(-.05,2.8),'Toward workstation (m)','Elevation (m)');b.axvline(0,c=C,lw=4);rect(b,.77,.12,.65,.43,'#d3b48a');rect(b,1.60,.12,.20,1.33,F,alpha=.5);b.text(1.83,.26,'side post\n(out of plane)',fontsize=8); 
for angle in (0,45,90):
 t=np.deg2rad(angle);z=1+.45*np.sin(t);V=np.array([np.cos(t),np.sin(t)]);N=np.array([-np.sin(t),np.cos(t)]);A=np.array([1.7,z])-1.05*V;B2=np.array([1.7,z])+1.05*V;P=np.array([A,B2,B2-.08*N,A-.08*N]);b.fill(*P.T,fc=G,ec=B,alpha=.65);b.scatter(1.7,z,c=L,s=15);b.text(*(B2+np.array([.06,.03])),f'{angle}°',fontsize=9)
b.text(.82,.36,'Low pod\n550 mm',fontsize=8);dim(b,(2.93,0),(2.93,1),'1,000');save(fig,'DWG-004-E2','Open-frame adjustable canvas cradle')
# wig provisional
fig,ax=plt.subplots(figsize=(8,5));setup(ax,'Local upper-arm frame at elbow — mounting concept',(-.4,.4),(-.28,.5),'Local transverse (m)','Local +Z (m)');circ(ax,0,0,.13);rect(ax,-.08,.13,.16,.025,G);ax.add_patch(Ellipse((0,.265),.36,.22,fc='#b99570',ec=C,ls='--',alpha=.6));dim(ax,(-.18,.42),(.18,.42),'360 mm candidate envelope');ax.annotate('Removable accessory plate',(0,.145),(.19,.18),fontsize=9,arrowprops=dict(arrowstyle='-',color=C));ax.text(-.37,-.23,'NOT included in clearance screen. Mount frame rotates with upper arm.',fontsize=9);save(fig,'DWG-013-E2','Removable wig mounting envelope')
