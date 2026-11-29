# MECH-01E1 — Offline mechanical properties

Approved starting commit DOC-005 `a75ab390bab622e88eb7ee60ede38345c8386263`; feature/mechanical-model. Last owner-confirmed commit `e5445c5e85048ac412ae658f838999fc9897b639` (MECH-01C). MECH-01D verification completed per owner output, final evidence and commit not yet supplied. This patch is built on the exact delivered 01D source, reconstructed locally; apply only after owner records and commits 01D. No shared paths, geometry, schemas, dependencies, or previously committed files changed. Interchange target 1.0.0.

## Master dispositions

MECH-I01: exact overlapping miniature clip union approved; canonical positions retained. MECH-I02: three coincident isotropic 4 kg wrist bodies, aggregate 12 kg and .05808 kg m^2 per axis; provisional. Role 02 owns mechanical wrist and robot-side coupling; role 05 owns removable adapters, holders, pens and compliance; role 03 owns integrated payload handling and dynamic validation. MECH-I03: coordinated implementation approved, no final efforts; this offline sidecar needs no provisional effort values. Private kinematics format and s/J1..J6 approved in principle; 16 frame definitions in MECH-01D-description.md. No Wave B execution or independent merge.

## Sidecar format

`mr01-offline-mechanical-properties/1` is a proposed package-private JSON extension, separate from the unmodified `mr01-offline-kinematics/1`; never an interchange record. Geometry and dynamics seed SHA-256 are verified over exact bytes before safe parsing. `kinematics_sha256` binds exact generated kinematic bytes for the same canvas configuration. Serialization: sorted-key indented UTF-8 JSON, final LF, finite numbers, exclusive file creation. Static artifact, no timestamps or runtime state. `runtime_ready=false`, `effort_limits=null` (unresolved, not zero). No new dependencies.

Collision proxies carry unique `id`, existing frame ID, shape, local center_m and dimensions in m. All primitive axes align with the named frame; `cylinder_x` axial direction +X; boxes axis aligned in their local frame; spheres isotropic. Transform through the 01D frame tree to world, not plan coordinates. These are candidate envelopes, not a collision engine or validated mesh. No collision-pair exclusions added. Rail bed box is a coarse envelope; pedestal transition extends the existing pedestal footprint through its schematic z interval and is explicitly provisional. Wrist housing appears once, at wrist_center. Elbow housing and wig follow upper_arm. Nominal coupling/holder/pen cylinders follow tool_mount/attachment_face/holder_end; holder and pen are temporary role 05 proxies. The flange stem radius and wig mount plate thickness are not specified; no invented dimensions. Detailed guides, actuation, contact, continuous clearance and pair-policy omitted.

Configured panel box spans width/height plus .05 m per side and -0.08..0 m normal in canvas frame. Post and trunnion bounds use configured canvas center height; foot and pod boxes are fixed to rail_base. Trunnion extends from outer panel edge to corresponding post center, not an actuated joint. Clip rule comes from MR-01 textual constants: U=±(width/2+.025), V=±(height/2-.08), footprint .04 x .08, normal -0.08..+.015. Canvas y=-V. The two symmetric V intervals on each miniature side overlap .07 m; identical U/normal bounds permit an exact rectangular union of .04 x .09 x .095 m per side. The original interval endpoints are retained in metadata; nonoverlapping clips stay separate. This is a derived operation, not canonical modification or collision suppression.

## Virtual inertia and ownership

`mass_ledger` records one entry per seed body except the approved three-way wrist split. Each entry identifies seed name, frame, mass_kg, com_m, principal_kg_m2 (about COM in frame axes), owner and temporary_payload. `link_inertias` is a derived aggregate view, NOT additional mass. A consumer must use one representation only. Aggregate entries record frame, mass, COM, full symmetric inertia tensor about COM in frame axes and constituent IDs. Primitives use analytical solid-box, sphere and X-axis cylinder formulas; all seed axes aligned in these local frames. For multiple bodies, m=sum(m_i), c=sum(m_i*c_i)/m, I=sum(I_i+m_i*(dot(r_i,r_i)*identity-r_i*r_i^T)), r_i=c_i-c. No mass added for collision geometry, rail bed or fixed studio objects. Static and massless reference frames have no artificial inertia. Fixed-body merging for simulator export remains future work.

| Seed | Frame / COM | kg |
|---|---|---:|
| carriage | rail_carriage / (0,0,.125) | 35 |
| pedestal | base_link / (0,0,.375), equivalent seed not collision box | 45 |
| shoulder housing | shoulder_yaw / origin | 18 |
| upper arm | upper_arm / (.675,0,0) | 32 |
| elbow housing | upper_arm / (1.35,0,0) | 14 |
| forearm | forearm / (.8,0,0) | 27 |
| wrist assembly | wrist_roll, wrist_pitch, wrist_center / each origin | 4 each |
| coupling | tool_mount / (.0175,0,0) | 1.5 |
| holder | attachment_face / (.065,0,0), temporary | 1 |
| pen | holder_end / (.0275,0,0), temporary | .04 |
| wig | upper_arm / (1.35,0,.265) | .3 |

Total 185.84 kg; role 02 subtotal 184.80 kg, temporary role 05 subtotal 1.04 kg; separate coupling+holder+pen seed 2.54 kg included exactly once. Replace temporary holder/pen proxies and masses with role 05 assets before integrated payload validation, do not add a second copy. The wrist seed isotropic moments .05808 kg m^2 split into .01936 per body. All masses are virtual assumptions, not measured properties or hardware ratings.

## Verification and reproduction

From mechanical worktree with approved environment active, `export PYTHONPATH="$PWD/src/mr_robot_description"`. Run `python -m pytest -q src/mr_robot_description/tests` and `python -m ruff check src/mr_robot_description`. Generate with `python -m mr_robot_description.mechanical_properties --preset miniature --orientation portrait --tilt-rad 0.7853981633974483 --output /tmp/unique-new-file.json`; use new file paths and compare repeat bytes. Generate corresponding kinematics with the 01D CLI and compare its exact SHA-256 to the sidecar field. Keep artifacts out of Git. No extra packages.

Sandbox Python 3.13.5: 215/215 mechanical tests (160 previous + 55 new) passed in 5.43 s; 50 all-preset/orientation/tilt configurations check sidecar binding, deterministic bytes, positive dimensions, named frames, clip interval union, panel/posts/trunnions. Both miniature orientations at all five tilts; 24 proxies for miniature and 26 for other presets. Additional cases cover arm proxies, seed identity, mass conservation, wrist split, payload uniqueness, full tensor symmetry/positive definiteness/physical triangle inequalities (positive second moment), independent upper-arm COM and XZ cross term, stale source/seed rejection, no overwrite. Analytical comparison uses absolute component tolerance 1e-12, rel=0; new mass and inertia arithmetic units kg and kg m^2 are proposed roundoff checks only, not runtime tolerances. Foundation 60 tests (1.25 s), 48 contract checks and docs manifest passed. Ruff not available in sandbox; target verification required. No claim of live collision queries, clearance, dynamics or cross-simulator evidence.

## Remaining work

01E1 is the offline property mapping only. Request review of sidecar format, schematic transition proxy, COM allocations and mass/inertia arithmetic thresholds. 01E2/F must address simulator-compatible generation, fixed-frame merging, collision-pair treatment without blanket disabling, mesh alignment, configuration/pose cross-model tests and coordinated efforts/payload with roles 03/05/06/11. V-02/V-12 open. No runtime acceptance or merge requested.

## Target evidence — BART

Verification timestamp: 2026-11-29T18:31:27-05:00

All commands below completed successfully.

```text
===== TARGET ENVIRONMENT =====
2026-11-29T18:31:20-05:00
d848cf6510ddc5741d62a07ff569f3046575de2d
Python 3.14.4
No broken requirements found.
iniconfig==2.3.1
packaging==26.4
pluggy==1.7.0
Pygments==2.21.0
pytest==9.0.2
PyYAML==6.0.3
ruff==0.11.13
===== MECHANICAL REGRESSION =====
........................................................................ [ 33%]
........................................................................ [ 66%]
.......................................................................  [100%]
215 passed in 5.58s
===== MECHANICAL LINT =====
All checks passed!
===== GENERATE KINEMATIC MODEL =====
ba9550feed1e0407bdfd025a60000c253fa2be1c3317989a9bf0a4c009d25823  /tmp/tmp.dHXeReWjhK/kinematics.json
===== GENERATE MECHANICAL PROPERTIES =====
e0007107a4ac4da0eea78a4d0ddafd58523eb64d5153bfcee8388aa2d111e02c  /tmp/tmp.dHXeReWjhK/properties.json
e0007107a4ac4da0eea78a4d0ddafd58523eb64d5153bfcee8388aa2d111e02c  /tmp/tmp.dHXeReWjhK/repeat.json
===== REPRODUCIBILITY =====
Repeated generation is byte-identical.
ba9550feed1e0407bdfd025a60000c253fa2be1c3317989a9bf0a4c009d25823  /tmp/tmp.dHXeReWjhK/kinematics.json
e0007107a4ac4da0eea78a4d0ddafd58523eb64d5153bfcee8388aa2d111e02c  /tmp/tmp.dHXeReWjhK/properties.json
===== MODEL INVENTORY =====
Kinematics artifact binding: PASS
Geometry hash: 700c29e31b9155336e60f7488ddb282e731ce1b4c75c16df829ffdab7050ddef
Dynamics seed hash: 85bb63ed8e9a8cb2979558b739ac950926fef056178a11ad34ca7cf586ac74ad
Format: mr01-offline-mechanical-properties/1
Runtime ready: False
Effort limits: None
Collision proxies: 24
Mass ledger entries: 13
Aggregated inertial frames: 11
Total virtual mass: 185.84
Temporary payload mass: 1.04
clip_left_union dimensions: [0.04000000000000001, 0.09000000000000001, 0.095] original intervals: [[-0.045000000000000005, 0.034999999999999996], [-0.034999999999999996, 0.045000000000000005]]
clip_right_union dimensions: [0.04000000000000001, 0.09000000000000001, 0.095] original intervals: [[-0.045000000000000005, 0.034999999999999996], [-0.034999999999999996, 0.045000000000000005]]
===== FOUNDATION REGRESSION =====
22 positive records, 21 negative mutations, 5 cross-record/arithmetic checks passed.
............................................................             [100%]
60 passed in 0.40s
All checks passed!
===== GEOMETRY AND SEED INTEGRITY =====
docs/mechanical/specifications/MR-01-mechanical-candidate.yaml: OK
docs/mechanical/specifications/MR-01-dynamics-seed.yaml: OK
===== DOCUMENTATION INTEGRITY =====
Documentation manifest passed.
```
