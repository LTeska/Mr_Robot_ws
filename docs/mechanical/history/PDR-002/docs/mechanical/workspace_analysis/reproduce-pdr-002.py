from pathlib import Path
import numpy as np, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, FancyBboxPatch, Arc, Circle, Polygon
from matplotlib.path import Path as MPath
from matplotlib.patches import PathPatch
import csv,yaml,zipfile,math
import argparse
parser=argparse.ArgumentParser();parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[3] if len(Path(__file__).resolve().parents)>3 else Path.cwd());parser.add_argument('--preview-dir',type=Path,default=None);args=parser.parse_args();root=args.root; mech=root/'docs/mechanical'; dr=mech/'drawings'; sp=mech/'specifications'; wa=mech/'workspace_analysis'
for directory in (dr,sp,wa): directory.mkdir(parents=True,exist_ok=True)
preview_dir=args.preview_dir or dr;preview_dir.mkdir(parents=True,exist_ok=True)
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'svg.fonttype':'none','axes.spines.top':False,'axes.spines.right':False})
ink='#243748'; teal='#136d77'; brown='#a7784a'; future='#a16a31'; pale='#f7f3e9'; rail='#546673'
def dim(ax,a,b,label,offset=(0,0),rot=0):
 ax.annotate('',b,a,arrowprops=dict(arrowstyle='<->',color=ink,lw=.9,shrinkA=0,shrinkB=0)); ax.text((a[0]+b[0])/2+offset[0],(a[1]+b[1])/2+offset[1],label,ha='center',va='center',rotation=rot,color=ink,fontsize=9,bbox=dict(facecolor='white',edgecolor='none',pad=1.1))
def box(ax,x,y,w,h,fc='#e6d4b8',ec=brown,**kw):
 p=Rectangle((x,y),w,h,facecolor=fc,edgecolor=ec,lw=1.2,**kw); ax.add_patch(p);return p
def save(fig,name):
 fig.savefig(dr/(name+'.svg'),bbox_inches='tight',pad_inches=.2);fig.savefig(preview_dir/(name+'.png'),dpi=155,bbox_inches='tight',pad_inches=.2);plt.close(fig)
def path(ax,xy,code,**kwargs):ax.add_patch(PathPatch(MPath(xy,code),fill=False,**kwargs))
# floor plan; y down
fig,ax=plt.subplots(figsize=(12,10));ax.set_aspect('equal');ax.set_xlim(-.65,9.65);ax.set_ylim(8.8,-.85); ax.axis('off');fig.suptitle('DWG-001-D  |  Studio floor plan',x=.11,ha='left',fontsize=19,fontweight='bold',color=ink);ax.set_title('PDR-002 · Rev 0.2.0 · Dimensioned concept, not validated · metres',loc='left',fontsize=11,color=ink,pad=12)
box(ax,0,0,9,8.2,fc=pale,ec=ink); dim(ax,(0,-.29),(9,-.29),'9.00 m',(0,-.12));dim(ax,(-.3,0),(-.3,8.2),'8.20 m',(-.15,0),90)
# gallery display and host
box(ax,3.45,.15,4.9,.40,fc='#d4dfd1',ec='#64816d');ax.text(5.90,.35,'GALLERY WALL  ·  V1 display',ha='center',va='center',fontsize=10,color=ink)
box(ax,.3,.25,1.65,1.8,fc='#e9dbc6',ec=future,linestyle='--');ax.text(1.125,.49,'FUTURE HOST',ha='center',fontsize=9,color=ink);box(ax,.48,.72,1.02,.85,fc='#b5bba0',ec='#667761');ax.text(.99,.92,'chair',ha='center',fontsize=9);ax.plot(.95,1.45,'o',color=future,ms=6);ax.text(.95,1.82,'dock',ha='center',fontsize=8)
# future track path gallery to loop, quarter circular approx using bezier kappa
k=.55228475
verts=[(8.35,1.20),(3.25,1.20),(3.25-.9*k,1.20),(2.35,2.10-.9*k),(2.35,2.10),(2.35,2.95),(2.35,2.95+.9*k),(3.25-.9*k,3.85),(3.25,3.85),(4.30,3.85)]
code=[1,2,4,4,4,2,4,4,4,2];path(ax,verts,code,edgecolor=rail,lw=5,capstyle='round');path(ax,verts,code,edgecolor='#d4dadb',lw=1.7,capstyle='round')
# host branch schematic, tangent at main with .85 radius
v=[(2.35,2.30),(2.35,2.30-.85*k),(1.5+.85*k,1.45),(1.5,1.45),(.95,1.45)]; c=[1,4,4,4,2];path(ax,v,c,edgecolor=rail,lw=5,capstyle='round');path(ax,v,c,edgecolor='#d4dadb',lw=1.7,capstyle='round')
ax.add_patch(FancyBboxPatch((3.55,3.85),4.10,3.40,boxstyle='round,pad=0,rounding_size=.75',fill=False,ec=rail,lw=5));ax.add_patch(FancyBboxPatch((3.55,3.85),4.10,3.40,boxstyle='round,pad=0,rounding_size=.75',fill=False,ec='#d4dadb',lw=1.7));
# V1 overlay extension provisional
ax.plot([3.9,7.3],[3.85,3.85],color=teal,lw=5,solid_capstyle='butt');ax.plot([4.3,6.9],[3.85,3.85],color='#91d3ce',lw=1.5);ax.plot([3.9,4.3],[3.85,3.85],color=teal,lw=5,ls=':');ax.plot([6.9,7.3],[3.85,3.85],color=teal,lw=5,ls=':')
# actual stations
box(ax,4.25,4.45,2.70,2.20,fc='#dfc39e');box(ax,4.60,4.80,2,1.50,fc='#fffdf7',ec=brown);box(ax,4.85,4.55,1.50,2,fc='none',ec=teal,linestyle='--');ax.text(5.6,5.42,'MASTER CANVAS',ha='center',fontsize=11,fontweight='bold',color=ink);ax.text(5.6,5.64,'2.00 × 1.50 m',ha='center',color=ink);ax.text(5.6,5.86,'portrait outline dashed',ha='center',fontsize=8,color=teal)
box(ax,4.28,4.62,.25,.65,fc='#c4b49c',ec=brown);ax.text(4.405,4.945,'TOOLS',ha='center',va='center',rotation=90,fontsize=8);box(ax,6.67,4.62,.25,.35,fc='white',ec=brown);ax.text(6.795,4.795,'NOTE',ha='center',va='center',rotation=90,fontsize=7)
# carriage and future furniture reservations
box(ax,5.275,3.525,.65,.65,fc='#91b7bd',ec=teal);ax.plot(5.6,3.85,'o',color=ink,ms=6);ax.text(5.6,3.29,'V1 carriage / straight working rail',ha='center',fontsize=10,color=teal,fontweight='bold')
for x,y,w,h,txt in [(8.20,4.3,.65,1.05,'future\npaint'),(8.20,5.6,.65,1.05,'future\ncleaning')]:box(ax,x,y,w,h,fc='none',ec=future,linestyle='--');ax.text(x+w/2,y+h/2,txt,ha='center',va='center',fontsize=8,color=future)
ax.text(5.8,2.25,'OPEN STUDIO / CAMERA SPACE',ha='center',color='#8b775e',fontsize=11);ax.text(5.8,2.48,'No fixed equipment in travel or swept envelope',ha='center',color='#8b775e',fontsize=8)
for x,y,txt,tx,ty in [(2.35,2.3,'J1 host turnout zone',.25,2.65),(4.3,3.85,'J2 loop turnout zone',3.05,4.45)]:
 ax.plot(x,y,'o',ms=7,color=future);ax.annotate(txt,(x,y),(tx,ty),fontsize=8,color=future,arrowprops=dict(arrowstyle='-',color=future,lw=.8))
dim(ax,(3.55,7.65),(7.65,7.65),'4.10 m loop',(0,.13));dim(ax,(7.78,3.85),(7.78,7.25),'3.40 m loop',(.12,0),90)
ax.text(.18,7.72,'WORLD: +X right, +Y up page, +Z up\nTeal = V1 track; grey = future network\nDotted teal = provisional V1 end modules',fontsize=8,color=ink,va='bottom');ax.text(8.94,8.46,'Turnouts and chair dock geometry are reservations, not designed mechanisms.',ha='right',fontsize=8,color=ink)
save(fig,'DWG-001-D')
# workstation detail plan
fig,ax=plt.subplots(figsize=(10,8));ax.set_aspect('equal');ax.set_xlim(2.9,8.25);ax.set_ylim(7.9,3.15);ax.axis('off');fig.suptitle('DWG-003-D  |  Workstation and perimeter rail',x=.12,ha='left',fontsize=18,fontweight='bold',color=ink);ax.set_title('PDR-002 · Rev 0.2.0 · metres · plan view, horizontal canvas',loc='left',fontsize=10,color=ink)
ax.add_patch(FancyBboxPatch((3.55,3.85),4.1,3.4,boxstyle='round,pad=0,rounding_size=.75',fill=False,ec=rail,lw=6));ax.plot([3.9,7.3],[3.85,3.85],lw=5,color=teal);box(ax,4.25,4.45,2.7,2.2,fc='#e3caa8');box(ax,4.6,4.8,2,1.5,fc='#fffdf7');box(ax,4.85,4.55,1.5,2,fc='none',ec=teal,linestyle='--');box(ax,4.28,4.62,.25,.65,fc='#c4b49c');box(ax,6.67,4.62,.25,.35,fc='white');ax.text(4.4,4.95,'TOOLS',rotation=90,ha='center',va='center',fontsize=8);ax.text(6.795,4.795,'NOTE',rotation=90,ha='center',va='center',fontsize=8)
ax.plot(5.6,5.55,'+',color=ink);ax.text(5.6,5.48,'Canvas centre',ha='center',color=ink);ax.text(5.6,5.75,'2.00 × 1.50 landscape',ha='center',color=ink);ax.text(5.6,5.91,'1.50 × 2.00 portrait (dashed)',ha='center',color=teal,fontsize=9)
box(ax,5.275,3.525,.65,.65,fc='#91b7bd',ec=teal);ax.plot(5.6,3.85,'o',color=ink,ms=5);dim(ax,(3.9,3.37),(7.3,3.37),'3.40 V1 physical rail',(0,-.12));dim(ax,(4.3,4.24),(6.9,4.24),'2.60 usable centre travel',(0,0));dim(ax,(4.25,6.92),(6.95,6.92),'2.70 workstation',(0,.01));dim(ax,(7.13,4.45),(7.13,6.65),'2.20',(.02,0),90);dim(ax,(3.25,3.85),(3.25,7.25),'3.40 loop',(0,0),90);dim(ax,(3.55,7.63),(7.65,7.63),'4.10 loop',(0,.05));ax.annotate('R0.75 nominal',(3.78,4.05),(3.02,3.52),arrowprops=dict(arrowstyle='-',color=ink),fontsize=9,color=ink);ax.annotate('0.60 centreline to\nworkstation edge',(6.5,4.15),(7.38,4.35),arrowprops=dict(arrowstyle='-',color=ink),fontsize=8,color=ink);ax.annotate('0.70 centreline to\nworkstation edge',(3.9,5.5),(3.60,6.45),arrowprops=dict(arrowstyle='-',color=ink),fontsize=8,color=ink);ax.text(5.6,7.38,'Future loop; no dependency for baseline coverage',ha='center',fontsize=9,color=ink);save(fig,'DWG-003-D')
# side tilt plot with arm simplified two links shown for worst contact wrist point fixed aligned
fig,ax=plt.subplots(figsize=(11,8));ax.set_aspect('equal');ax.set_xlim(-.65,3.65);ax.set_ylim(-.2,4.65);ax.set_xlabel('Distance from working rail centreline (m)');ax.set_ylabel('Elevation above floor (m)');ax.grid(alpha=.14);fig.suptitle('DWG-002-D / DWG-004-D  |  Canvas elevation and reach screen',x=.11,ha='left',fontsize=17,fontweight='bold',color=ink);ax.set_title('PDR-002 · Rev 0.2.0 · portrait masterwork · illustrative arm posture',loc='left',fontsize=10,color=ink)
ax.axhline(0,color=ink);ax.axhline(4.5,color=ink,ls='--',lw=1);ax.text(.10,4.52,'ceiling 4.50',ha='left',fontsize=9);box(ax,-.24,0,.48,.15,fc='#7f909c',ec=rail);box(ax,-.325,.15,.65,.25,fc='#aebcc3',ec=rail);box(ax,-.18,.4,.36,.75,fc='#bdc9ce',ec=rail);ax.plot(0,1.15,'o',color=ink,ms=8);ax.text(-.04,1.25,'shoulder\nz = 1.15',ha='right',fontsize=9,color=ink)
for a,col in [(0,teal),(30,'#8b7858'),(60,'#a16a31'),(90,'#704f91')]:
 t=np.deg2rad(a); z=1+.45*np.sin(t);ys=1.7+np.array([-1,1])*np.cos(t);zs=z+np.array([-1,1])*np.sin(t);ax.plot(ys,zs,lw=4,color=col,label=f'{a}°');ax.plot(1.7,z,'o',color=col,ms=4)
# wrist at far edge horizontal approach 0.42 above canvas, elbow via circle intersection
p=np.array([2.7,1.42]);s=np.array([0,1.15]);v=p-s;d=np.linalg.norm(v);a=(1.45**2-1.5**2+d*d)/(2*d);e=s+a*v/d+np.sqrt(1.45**2-a*a)*np.array([-v[1],v[0]])/d;ax.plot([s[0],e[0],p[0]],[s[1],e[1],p[1]],color=rail,lw=11,solid_capstyle='round',alpha=.85);ax.plot([s[0],e[0],p[0]],[s[1],e[1],p[1]],'o',color='#b9c8d0',ms=9);ax.plot([2.7,2.7],[1.42,1.10],color=brown,lw=4);ax.plot([2.7,2.7],[1.10,1.0],color=teal,ls=':',lw=1.5);ax.annotate('Wrist centre at 100 mm approach',(2.7,1.42),(2.12,2.8),arrowprops=dict(arrowstyle='-',color=ink),fontsize=9);ax.text(e[0]-.25,e[1]+.22,'elbow',fontsize=9,color=ink);ax.text(.45,1.75,'L1 1.45',fontsize=9,color=ink);ax.text(2.05,1.95,'L2 1.50',fontsize=9,color=ink);dim(ax,(0,.22),(2.7,.22),'2.70 far-edge horizontal reach',(0,-.12));ax.legend(loc='upper right',title='Canvas tilt');ax.text(.02,3.72,'Spherical wrist reach screen only.\nJoint, housing, clamp and collision checks pending.\nSupport mechanism omitted.',fontsize=9,color=ink);save(fig,'DWG-002-D')
# screen data
sizes={'miniature':(.15,.15),'small':(.4,.3),'standard':(.8,.6),'large':(1.2,1),'masterwork':(2,1.5)}
rows=[]
for name,(w0,d0) in sizes.items():
 for fmt,(w,d) in [('landscape',(w0,d0)),('portrait',(d0,w0))]:
  for angle in range(91):
   t=np.deg2rad(angle);u,v=np.meshgrid(np.linspace(-w/2,w/2,41),np.linspace(-d/2,d/2,41));Y=1.7+v*np.cos(t);Z=1+.45*np.sin(t)+v*np.sin(t);R=[];F=[]
   for h in [.32,.42]:
    yy=Y-h*np.sin(t);zz=Z+h*np.cos(t)-1.15; R.append(np.hypot(yy,zz));F.append(np.sqrt(u*u+yy*yy+zz*zz))
   rows.append([name,fmt,angle,float(np.min(R)),float(np.max(R)),float(np.max(F))])
with (wa/'PDR-002-reach-screen.csv').open('w') as f:
 writer=csv.writer(f);writer.writerow(['canvas','format','tilt_deg','aligned_wrist_min_m','aligned_wrist_max_m','fixed_centre_wrist_max_m']);writer.writerows([[*r[:3],*[round(x,6) for x in r[3:]]] for r in rows])
print('max',max(rows,key=lambda r:r[4]),max(rows,key=lambda r:r[5]),'min',min(rows,key=lambda r:r[3]))
params={'revision':'0.2.0','status':'candidate_not_validated','units':'m unless explicitly marked','world':{'origin':'front_left_floor','x':'right','y':'towards_rear','z':'up'},'plan_coordinates':{'origin':'rear_left_floor','x':'right','d':'towards_front','z':'up','world_transform':'[x, 8.2-d, z]','note':'All XY fields below denote plan x,d, not right-handed world x,y.'},'room':{'width':9.,'depth':8.2,'height':4.5},'workstation':{'bounds_xy':[4.25,4.45,6.95,6.65],'canvas_center_xy':[5.6,5.55],'canvas_center_z_formula':'1.0 + 0.45*sin(tilt_rad)','tilt_deg':[0,90],'face_normal_world':'[0,+sin(tilt),cos(tilt)]','tools_bounds_xy':[4.28,4.62,4.53,5.27],'notepad_bounds_xy':[6.67,4.62,6.92,4.97],'support':'open tilting cradle, not full tabletop; TBD'},'v1_track':{'centerline_y':3.85,'physical_x':[3.9,7.3],'usable_center_x':[4.3,6.9],'end_module_each':.4,'mount_top_z':.15},'future_loop':{'bounds_xy':[3.55,3.85,7.65,7.25],'corner_radius':.75,'length_m':round(2*(4.1+3.4)-8*.75+2*math.pi*.75,6),'junction_geometry':'TBD; reserve upper-left tangent merge; verify routes and replaceable V1 end modules'},'future_gallery':{'rail_y':1.2,'rail_x':[3.25,8.35],'display_bounds_xy':[3.45,.15,8.35,.55]},'future_host':{'bay_bounds_xy':[.3,.25,1.95,2.05],'dock_xy':[.95,1.45],'branch_radius':.85,'junction_nominal_xy':[2.35,2.3]},'future_trunk':{'vertical_x':2.35,'arc_radius':.9},'future_service_reservations':{'paint_bounds_xy':[8.20,4.3,8.85,5.35],'cleaning_bounds_xy':[8.20,5.6,8.85,6.65]},'carriage':{'footprint_xy':[.65,.65],'top_z':.4},'arm_screen':{'shoulder_z':1.15,'shoulder_xy_offset':0.,'upper_arm':1.45,'forearm':1.50,'wrist_center_to_tip':.32,'approach_lift':.10,'wrist_center_max_reach':2.95,'nominal_max_tcp_reach':3.27,'joint_arrangement':'candidate 6R spherical wrist; axes/limits not defined'},'canvas_presets':sizes,'validation':{'sample_grid':[41,41],'tilt_step_deg':1,'tool_normal_offsets':[.32,.42],'limitations':['no full IK','no joint limits','no collisions','no continuous paths','no switch geometry','no dynamic validation']}}
(sp/'PDR-002-layout-D.yaml').write_text(yaml.safe_dump(params,sort_keys=False))
