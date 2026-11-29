"""Rebuild current plan and camera candidate views from consolidated dimensions."""
from pathlib import Path
import yaml,numpy as np,matplotlib.pyplot as plt
from matplotlib.patches import Rectangle,FancyBboxPatch
P=Path(__file__).resolve().parent; out=P.parent/'drawings'; s=yaml.safe_load((P.parent/'specifications/MR-01-mechanical-candidate.yaml').read_text()); w=s['workstation']; f=s['future_network']; v=s['v1_track']; room=s['room']
plt.rcParams.update({'svg.fonttype':'none','font.size':10,'text.color':'#213547','axes.labelcolor':'#213547'})
def rect(ax,b,fc,ec='#526676',ls='-',alpha=1):
 x,y,X,Y=b; ax.add_patch(Rectangle((x,y),X-x,Y-y,facecolor=fc,edgecolor=ec,linestyle=ls,alpha=alpha,linewidth=1.2))
def center(b):return ((b[0]+b[2])/2,(b[1]+b[3])/2)
def line(ax,x,y,**kw):ax.plot(x,y,**kw)
def base(ax):
 rect(ax,[0,0,room['width'],room['depth']],'#f5f0e6','#213547');ax.set_aspect('equal');ax.set_xlim(-.55,9.5);ax.set_ylim(8.7,-.6);ax.axis('off')
def art(ax):
 rect(ax,w['bounds_plan_xd'],'#dbc3a0','#a17c52');x,y=w['canvas_center_plan_xd'];rect(ax,[x-1,y-.75,x+1,y+.75],'#fffdf4','#a17c52');rect(ax,[x-.75,y-1,x+.75,y+1],'none','#0b7380','--');ax.text(x,y,'MASTERWORK\n2.00 × 1.50 m',ha='center',va='center',weight='bold');
 for k,label in [('tools_bounds_plan_xd','TOOLS'),('storage_bounds_plan_xd','STORE')]:
  b=w[k];rect(ax,b,'#c3ad8d','#9d7850');ax.text(*center(b),label,ha='center',va='center',fontsize=7,rotation=90)
def arc(cx,cy,r,a,b):
 t=np.deg2rad(np.linspace(a,b,60));return cx+r*np.cos(t),cy+r*np.sin(t)
def rail(ax):
 loop=f['future_loop']; x,y,X,Y=loop['bounds_xy'];r=loop['corner_radius'];ax.add_patch(FancyBboxPatch((x,y),X-x,Y-y,boxstyle=f'round,pad=0,rounding_size={r}',fill=False,edgecolor='#7b8a93',linewidth=3,linestyle='--'))
 g=f['future_gallery']; h=f['future_host'];tx=f['future_trunk']['vertical_x']; R=f['future_trunk']['arc_radius'];glo,ghi=g['rail_x'];gy=g['rail_y']; d=v['centerline_plan_d'];
 for xx,yy in [(np.array([glo,ghi]),np.array([gy,gy])),arc(tx+R,gy+R,R,180,270),([tx,tx],[gy+R,d-R]),arc(tx+R,d-R,R,90,180),([tx+R,4.3],[d,d]),([.95,1.5],[1.45,1.45]),arc(1.5,2.3,.85,-90,0)]:line(ax,xx,yy,color='#7b8a93',lw=3,ls='--')
 line(ax,v['physical_x'],[d,d],color='#0b7380',lw=5,solid_capstyle='butt');line(ax,v['usable_center_x'],[d,d],color='#a5d2d6',lw=1.3)
 rect(ax,[5.6-.325,d-.325,5.6+.325,d+.325],'#92b6bc','#0b7380',alpha=.85);ax.plot(5.6,d,'o',color='#213547',ms=5)
def reservations(ax):
 for b,l,fc in [(f['future_gallery']['display_bounds_xy'],'GALLERY WALL · V1 DISPLAY','#d3dfce'),(f['future_host']['bay_bounds_xy'],'FUTURE HOST','#eadbc5'),(f['future_service_reservations']['paint_bounds_xy'],'future\npaint','#eadbc5'),(f['future_service_reservations']['cleaning_bounds_xy'],'future\ncleaning','#eadbc5')]:
  rect(ax,b,fc,ls='--' if 'future' in l.lower() else '-');ax.text(*center(b),l,ha='center',va='center',fontsize=9)
 ax.plot(.95,1.45,'o',color='#a17c52');ax.text(.95,1.72,'chair dock',ha='center',fontsize=8)
def dim(ax,a,b,label,off=(0,0)):
 ax.annotate('',xy=b,xytext=a,arrowprops={'arrowstyle':'<->','color':'#213547','lw':.9});ax.text((a[0]+b[0])/2+off[0],(a[1]+b[1])/2+off[1],label,ha='center',va='center',fontsize=9,bbox=dict(facecolor='white',edgecolor='none',alpha=.9,pad=1))
def save(fig,name):
 fig.savefig(out/(name+'.svg'),bbox_inches='tight');fig.savefig(out/(name+'.png'),dpi=145,bbox_inches='tight');plt.close(fig)
fig,ax=plt.subplots(figsize=(10,9));base(ax);reservations(ax);rail(ax);art(ax);dim(ax,(0,-.27),(9,-.27),'9.00 m');dim(ax,(-.3,0),(-.3,8.2),'8.20 m');dim(ax,(3.55,7.65),(7.65,7.65),'4.10 m');dim(ax,(7.9,3.85),(7.9,7.25),'3.40 m');ax.text(5.6,3.38,'V1 STRAIGHT RAIL · 3.40 m',ha='center',weight='bold',color='#0b7380');ax.text(5.6,2.50,'Open studio / future expansion',ha='center',color='#887051');ax.text(.2,7.65,'Dashed grey: future network\nTeal: V1 rail\nNo writing stand',va='center',fontsize=9);ax.set_title('DWG-001-D-r06  |  Studio floor plan\nCandidate, dimensions in metres · Turnout geometry schematic',loc='left',weight='bold',pad=15);save(fig,'DWG-001-D-r06')
fig,ax=plt.subplots(figsize=(9,7));rail(ax);art(ax);ax.set_xlim(3.05,8.2);ax.set_ylim(7.85,3.05);ax.set_aspect('equal');ax.axis('off');dim(ax,(4.25,6.9),(6.95,6.9),'2.70 m');dim(ax,(7.1,4.45),(7.1,6.65),'2.20 m');dim(ax,(3.55,7.65),(7.65,7.65),'4.10 m loop');ax.text(5.6,3.48,'3.40 m physical V1 rail / 2.60 m travel',ha='center',color='#0b7380');ax.set_title('DWG-003-D-r06  |  Workstation and rail\nMasterwork landscape and portrait; low storage pods',loc='left',weight='bold');save(fig,'DWG-003-D-r06')
fig,ax=plt.subplots(figsize=(9,8));base(ax);reservations(ax);rail(ax);art(ax);
for name,xyz in s['virtual_camera_anchors_study'].items():
 if not isinstance(xyz,list):continue
 xx,yy,zz=xyz; px,pd=5.6+yy,3.85+xx;ax.plot(px,pd,marker='^',color='#944f2f',ms=9);ax.annotate(f'{name} · z={zz:.2f} m',(px,pd),xytext=(8,-16 if name=='overhead' else 9),textcoords='offset points',fontsize=9,color='#944f2f');
 if name!='overhead':ax.annotate('',xy=(5.6,5.55),xytext=(px,pd),arrowprops={'arrowstyle':'->','color':'#944f2f','linestyle':'dotted'})
ax.set_title('DWG-012-D-r06  |  Virtual camera anchors\nNominal aim only · No visibility or lighting validation',loc='left',weight='bold');save(fig,'DWG-012-D-r06')
