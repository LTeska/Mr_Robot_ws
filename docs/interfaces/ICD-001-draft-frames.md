# ICD-001 — Coordinate frames (DOC-003 candidate v1.0.0)

Controlled implementation input on owner acceptance of [CDR-001](../development/CDR-001.md); runtime validation pending. SI m, rad, s, kg, N, N·m; right-handed rotations; quaternions xyzw, normalized; active rotation maps child coordinates into parent. A transform `T_parent_child` maps a point in child into parent; compose left to right as matrix multiplication `T_world_parent @ T_parent_child`. Simulation timestamps integer nanoseconds from episode clock, nonnegative, monotonic within stream (ties ordered by sequence); wall and media clocks separate. No automatic changes to published schemas.

World origin front-left floor, +X right, +Y rear, +Z up. Plan `(x,d)` rear-left, +d front; **not a right-handed 3D frame**. Convert to world `(x, 8.2-d,z)`. Study frame origin world `(5.6,4.35,0)`, study +x toward artwork (world -Y), +y along rail (world +X), +z up. Map `(x,y,z)` to `(5.6+y,4.35-x,z)`; determinant +1. V1 carriage parameter s = study y, range [-1.3,1.3]. Future graph uses segment ID, arc length and traversal direction, not a single global prismatic joint.

Arm study FK: shoulder `(0,s,1.15)`; `R1=Rz(q1)`, `R2=R1 Ry(-q2)`, `R3=R2 Ry(-q3)`, elbow = shoulder + 1.35 R2[:,0], wrist = elbow + 1.60 R3[:,0]; `Rtool=R3 Rx(q4) Ry(q5) Rx(q6)`; flange = wrist + 0.100 Rtool[:,0]; attachment face = wrist + 0.135 Rtool[:,0]; pen tip = wrist + 0.320 Rtool[:,0]. Tool +X points toward nib, not outward normal. Reference ideal wrist model only. Actual recorded transforms authoritative for replay.

Canvas frame centered on face: C=(1.7,0,1+0.45 sin θ) study. +X=U=(0,1,0), +Y=-V=(-cos θ,0,-sin θ), +Z=N=(-sin θ,0,cos θ). U cross (-V)=N. Art plan points (u,v) map to C+uU-vV; positive Z lifts away from canvas. **Prior study screen uses depth parameter along +V, not canvas +Y**; convert via v_art=-v_study. Image pixel origin top-left is a separate representation and needs an explicit image-to-canvas mapping. 

Frame tree: world -> rail_base -> rail_carriage -> base_link -> articulated link frames -> wrist_center -> tool_mount -> tool_tip; canvas, stations and camera optical frames separately named. V1 rail coordinate and study axes above are not a claim about visual mesh local axes; URDF and Blender importer must use explicit transforms. Optical camera frame +Z forward, +X right, +Y down; Blender local axes differ and need conversion. Tool and canvas transforms carry geometry revision and timestamps. Names and pose conventions are candidate contract rules; implementation tolerances remain subject to simulation verification and Master review.

V1 uses only the straight working rail. No dedicated writing stand or frame. The old recess is storage.

## DOC-003 binding candidate

The reference transform and frame definitions above are normative for the candidate. For pixel centers use integer column/row coordinates (0,0 is first pixel center); affine mapping coefficients [a,b,c,d,e,f] give u=a*column+b*row+c and v=d*column+e*row+f. Nominal flange and actual nib must not be confused. Revolute joint state uses rad, rad/s, N·m; prismatic state uses m, m/s, N.

Record kinds: `frame_sample`. Exact field names, required/optional status and value types: [interchange schema](schemas/interchange-v1.schema.json). Representative records: [fixtures](fixtures/valid-records.json). See [shared contract rules](contract-rules.md) for versioning, errors and test scope. Where earlier prose uses shorthand field names, the schema and this section take precedence.
