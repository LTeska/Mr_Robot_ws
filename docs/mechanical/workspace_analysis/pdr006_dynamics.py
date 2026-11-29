"""PDR-006 static conservative bound and inertial primitives. No simulation."""
from pathlib import Path
import yaml, math, csv
P=Path(__file__).resolve().parent
d=yaml.safe_load((P.parent/'specifications/MR-01-dynamics-seed.yaml').read_text())
g=d['gravity_m_s2']; m={b['name']:b['mass_kg'] for b in d['bodies']}
with (P/'PDR-006-inertias.csv').open('w') as f:
 w=csv.writer(f);w.writerow(['body','mass_kg','Ixx_kg_m2','Iyy_kg_m2','Izz_kg_m2'])
 for b in d['bodies']:
  s=b['shape'];M=b['mass_kg'];a=b['dimensions_m']
  if s=='box': x,y,z=a; I=[M*(y*y+z*z)/12,M*(x*x+z*z)/12,M*(x*x+y*y)/12]
  elif s=='sphere': I=[.4*M*a[0]**2]*3
  else: L,r=a;I=[.5*M*r*r,M*(3*r*r+L*L)/12,M*(3*r*r+L*L)/12]
  w.writerow([b['name'],M,*I])
L1,L2=1.35,1.60; tool=[('coupling',.1175),('holder',.20),('pen',.2925)]
# Triangle-inequality lever-arm bounds, not inverse dynamics. Wig lies at elbow plus offset.
T2=g*(m['upper_arm']*L1/2+m['elbow_housing']*L1+m['forearm']*(L1+L2/2)+m['wrist_assembly']*(L1+L2)+m['wig']*(L1+.265)+sum(m[n]*(L1+L2+r) for n,r in tool))
T3=g*(m['forearm']*L2/2+m['wrist_assembly']*L2+sum(m[n]*(L2+r) for n,r in tool))
Tw=g*sum(m[n]*r for n,r in tool)
# J1 vertical: zero gravity torque. Ideal spherical wrist: centered wrist mass, tool collinear. J6 axial roll zero for symmetric tool.
with (P/'PDR-006-static-gravity.csv').open('w') as f:
 w=csv.writer(f);w.writerow(['joint','gravity_bound_Nm','note']);w.writerows([['J1',0,'vertical axis'],['J2',T2,'shoulder upper bound'],['J3',T3,'elbow upper bound'],['J4',Tw,'conservative wrist bound'],['J5',Tw,'conservative wrist bound'],['J6',0,'axially symmetric tool only']])
print('total candidate mass kg',sum(m.values()),'J2,J3,wrist upper bounds Nm',T2,T3,Tw)
# Quintic rest-to-rest move: peak speed 1.875 D/T and peak acceleration (10/sqrt(3))*D/T^2.
D=2.6;v=d['rail_velocity_seed_m_s'];a=d['rail_acceleration_seed_m_s2'];T=max(1.875*D/v,math.sqrt((10/math.sqrt(3))*D/a));print('rail example minimum quintic duration seconds',T)
