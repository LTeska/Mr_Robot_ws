import numpy as np, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle, FancyBboxPatch
from pathlib import Path
import pdr005 as p
import pdr003_ik_reference as m
D=Path(__file__).resolve().parents[1]/'drawings'
plt.rcParams.update({'font.size':10,'axes.titlesize':12,'figure.facecolor':'white'})
def save(fig,name):
 fig.savefig(D/(name+'.svg'),bbox_inches='tight');fig.savefig(D/(name+'.png'),dpi=160,bbox_inches='tight');plt.close(fig)
def rect(ax,x,y,w,h,c,label=None):
 ax.add_patch(Rectangle((x,y),w,h,facecolor=c,edgecolor='#515d62',lw=1.3));
 if label:ax.text(x+w/2,y+h/2,label,ha='center',va='center',fontsize=9)
fig,ax=plt.subplots(figsize=(9,7));ax.set_aspect('equal');ax.set(xlim=(-2.1,3.7),ylim=(-2.25,2.25),xlabel='Study x — toward artwork (m)',ylabel='Study y — along rail (m)');ax.grid(alpha=.16);rect(ax,-.24,-1.7,.48,3.4,'#aeb8bc');rect(ax,-.325,-.325,.65,.65,'#748c98');rect(ax,.6,-1.35,2.2,2.7,'#e4d1b0');rect(ax,.7,-.75,2.,1.5,'#fcf8eb','Flat portrait canvas');ax.add_patch(Rectangle((.95,-1),1.5,2,fill=False,ls='--',edgecolor='#88785f'));rect(ax,.77,-1.32,.65,.25,'#a18a6c','Tools');rect(ax,.77,1.07,.35,.25,'#a18a6c','Store');rect(ax,-1.125,.725,.35,.25,'#a18a6c');rect(ax,-1.07,.76,.24,.18,'#fcf8eb');ax.annotate('New notepad stand\n350 × 250; top z=0.85 m',(-.95,.85),(-1.98,1.65),arrowprops={'arrowstyle':'->'});ax.annotate('950 mm offset',(-.95,.85),(0,.85),arrowprops={'arrowstyle':'<->'},ha='center');ax.annotate('Original recess\nretained as storage',(.945,1.195),(1.4,1.8),arrowprops={'arrowstyle':'->'});ax.plot([0,0],[-1.3,1.3],color='#117c81',lw=2);ax.set_title('DWG-011-D | Proposed separate writing stand\nV1 local plan, future perimeter and chair excluded');save(fig,'DWG-011-D')
fig,ax=plt.subplots(figsize=(9,7));ax.set_aspect('equal');ax.set(xlim=(-1.8,3.3),ylim=(0,4.5),xlabel='Study x (m)',ylabel='Elevation z (m)');ax.grid(alpha=.16);rect(ax,-.325,.15,.65,.25,'#748c98');rect(ax,-.2,.4,.4,.65,'#aeb8bc');rect(ax,-1.125,.12,.35,.73,'#bca17d');ax.plot([.7,2.7],[1,1],lw=6,color='#ab875c');q=np.deg2rad([[0,120,-135,0,-90,0]]);S,E,W,T,R,r2=p.geometry(q,np.array([0.]));P=np.vstack([S,E,W,T]);ax.plot(P[:3,0],P[:3,2],lw=12,color='#607681',solid_capstyle='round');ax.plot(P[2:,0],P[2:,2],lw=5,color='#97734e');ax.scatter(P[:,0],P[:,2],color='#274953');wig=E[0]+r2[0]@np.array([0,0,.265]);ax.add_patch(Circle(wig[[0,2]],.18,color='#8d6848',alpha=.7));ax.text(-1.68,4.27,'Candidate parked joints (deg):\n0, 120, −135, 0, −90, 0\nStatic translation only; transition paths pending.',va='top');ax.set_title('DWG-015-D | Folded travel posture — side projection');save(fig,'DWG-015-D')
fig,ax=plt.subplots(figsize=(9,7));ax.set_aspect('equal');ax.set(xlim=(-3.1,4.2),ylim=(-3.2,3.2),xlabel='Study x (m)',ylabel='Study y (m)');ax.grid(alpha=.16);rect(ax,.6,-1.35,2.2,2.7,'#e4d1b0');rect(ax,.95,-1,1.5,2,'#fcf8eb','Canvas');rect(ax,-.24,-1.7,.48,3.4,'#aeb8bc');rect(ax,-1.125,.725,.35,.25,'#a18a6c');cams=[('Wide',-2.65,-2.4),('Detail',-.8,2.4),('Overhead',1.7,0),('Notepad',-2.05,1.5)];
for name,x,y in cams:
 ax.scatter(x,y,marker='^',s=90,color='#286f83');ax.annotate(name,(x,y),xytext=(8,6),textcoords='offset points');target=(-.95,.85) if name=='Notepad' else (1.7,0);ax.plot([x,target[0]],[y,target[1]],ls='--',color='#286f83',alpha=.6)
ax.set_title('DWG-012-D | Candidate virtual camera anchors\nPlacement only — framing, occlusion and lights not validated');save(fig,'DWG-012-D')
