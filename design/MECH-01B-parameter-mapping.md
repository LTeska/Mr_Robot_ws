# MECH-01B — Controlled parameter mapping and contract review

Role 02; branch `feature/mechanical-model`; owner worktree `~/Mr_Robot_worktrees/mechanical`.
Baseline `a75ab390bab622e88eb7ee60ede38345c8386263` (DOC-005), interchange 1.0.0.
Status: mapping complete; proposed internal link frames and body assignments below are not yet generated or runtime validated. No changes to canonical docs or geometry.

## Source authority and evidence

- `docs/README.md`, ADR register, system architecture, requirements, CDR-001, work allocation, development standards, platform baseline, Wave A handoff, V1 acceptance, ICD-001/004/006, shared contract rules and fixtures inspected.
- `docs/mechanical/specifications/MR-01-mechanical-candidate.yaml` rev 0.6.0: exact-byte SHA-256 `700c29e31b9155336e60f7488ddb282e731ce1b4c75c16df829ffdab7050ddef`.
- `MR-01-dynamics-seed.yaml` rev 0.6.0: `85bb63ed8e9a8cb2979558b739ac950926fef056178a11ad34ca7cf586ac74ad`.
- `MR-01-verification-proposal.yaml` rev 0.7.0: `37ab34e88094a3d6035fd57dcb9e91e2bdd32bf54fed46c9d7a6fb3e051239b9`.
- Contract rules specify lowercase SHA-256 of exact bytes; ICD-006 binds station/camera anchors to geometry file hash. Use candidate file hash, not a hash of parsed YAML, for canonical geometry identity. Distinguish revision, hash, model generator version and generated artifact hashes. Schema fixture revisions and placeholder hashes are not real geometry identity; agree on the wire revision token with Master/11 before publishing records.
- Owner reported clean branch at approved commit and 60 foundation tests, 22 positive records, 21 negative mutations, 5 cross-record checks passed (Python 3.14.4). Supplied ZIP SHA-256 `486ac34743b1211b3b94ddc3ae45958b7b842862ac4f4d7bb63e9eee8393580c`; embedded commit matched, CRC check passed, 146/146 docs manifest entries passed in sandbox. Initial manifest invocation from repo root used wrong cwd; corrected to `docs/` and all entries passed.
- Existing PDR-007 static script rerun in sandbox Python 3.13.5, NumPy 2.3.5, PyYAML 6.0.3: 21/21 pass, output matches tracked CSV (diff exit 0). No new IK, dynamic, live ROS/Gazebo/Blender or cross-model tests. No package dependencies installed or approved by this work.

## Mapping (read source at generation time; no second geometry authority)

All geometry keys below are relative to MR-01-mechanical-candidate.yaml. Lengths SI; angle fields explicitly labeled degrees converted to radians at input boundary. Reject missing/inconsistent/unsupported data instead of silently supplying dimensions.

| Source keys | Model consumer / interpretation |
|---|---|
| `coordinate_conventions.world`, `.study`, `.plan`, `room` | World/study rigid transform; plan x,d is a drawing convention only. Room 9 x 8.2 x 4.5 m. |
| `v1_track.physical_x`, `.usable_center_x`, `.centerline_plan_d`, `.mount_top_z`, `rail_assembly` | Static 3.4 m rail, s in [-1.3,1.3] along study +Y, 0.48 m bed width candidate, guide centers 0.28 apart; carriage box 0.65 x 0.65 x 0.25, bottom z=.15, top z=.40. No future network geometry instantiated. |
| `arm.shoulder_height_m`, `.shoulder_horizontal_offset_m`, `.upper_arm_m`, `.forearm_m` | Shoulder (0,s,1.15), zero horizontal offset, successive +X translations 1.35 and 1.60 m. |
| `arm.axes_in_successive_parent_frames`, `.axis_sequence`, `.joint_limits_deg` | J1..J6 local +Z,-Y,-Y,+X,+Y,+X. Limits degrees [-180,180],[-115,150],[-165,165],[-180,180],[-125,125],[-180,180]. J4/5/6 share wrist center. |
| `arm.housing_radii_m`, `.link_radii_m`, `.pedestal_box_study_at_s0_m`, `.upper_pedestal_transition` | Spherical housings radii .14/.13/.11; cylinders along link +X radii .10/.09; pedestal proxy box x/y ±.20, z=.40..1.00; upper transition to z=1.15 schematic. |
| `wrist`, `arm.wrist_center_to_pen_tip_m` | Flange .100, coupling .035, holder .130, exposed pen .055 m, total .320. Coupling/holder/pen envelope diameters .110/.070/.018. Role 05 owns actual attachment and compliance. |
| `wig` | Upper-arm-side elbow frame, center offset (0,0,.265), proxy box .36 x .30 x .22 m. Mount plate width .16; no unapproved thickness or geometry. |
| `cradle`, `workstation`, `canvas_presets` | Fixed pre-episode configuration. Canvas center study (1.7,0,1+.45 sin(theta)), theta 0..90 degrees; all five presets in both orientations. Panel extends .05 per edge, backing .08 behind face. Posts centers x=1.7, y=±1.2, cross section .20 x .14, bottom .12; feet .50 x .26 x .12. |
| `cradle.tool_pod_box`, `.storage_pod_box` | Passive closed envelopes at specified bounds. No dedicated notepad, tool exchange or protruding tools. |
| `extra_collision_proxies` | Trunnion half-width .06 in x/z, extends from panel outer width to posts; four clip footprint .04 x .08 in U,V, normal extent -.08..+.015; miniature overlap issue below. |
| `travel`, `virtual_camera_anchors_study`, `future_network` | Travel pose and clearance historical candidates, not certified. Camera/station manifest role 06; preserve anchor inputs but do not publish its manifest. Future network reservation only. |

## Proposed internal link hierarchy (MECH-01C)

Active transforms map child to parent. World-to-study placement is translation (5.6,4.35,0) and rotation Rz(-pi/2). Adopt `rail_base` at study floor origin, `rail_carriage` at carriage bottom plane, `base_link` at carriage top. These origin choices are not specified by ICD; internal link names below are proposed, not a contract revision. Rail prismatic joint name proposal `carriage` (independent of J1..J6). Review before downstream adoption.

| Parent -> child | Translation in parent, m | Rotation |
|---|---|---|
| world -> rail_base | (5.6,4.35,0) | Rz(-pi/2) |
| rail_base -> rail_carriage | (0,s,.15) | I |
| rail_carriage -> base_link | (0,0,.25) | I |
| base_link -> shoulder_yaw | (0,0,.75) | Rz(q1) |
| shoulder_yaw -> upper_arm | (0,0,0) | Ry(-q2) |
| upper_arm -> forearm | (1.35,0,0) | Ry(-q3) |
| forearm -> wrist_roll | (1.60,0,0) | Rx(q4) |
| wrist_roll -> wrist_pitch | (0,0,0) | Ry(q5) |
| wrist_pitch -> wrist_center | (0,0,0) | Rx(q6) |
| wrist_center -> tool_mount | (.100,0,0) | I |
| tool_mount -> attachment_face | (.035,0,0) | I |
| tool_mount -> nominal TCP reference | (.220,0,0) | I |
| upper_arm -> wig reference | (1.35,0,.265) | I |

Nominal TCP reference is not an additional authoritative live `tool_tip`. In a rigid offline fixture only, `tool_tip` equals the nominal reference; actual compliant tool_tip is role 05/03's measured state. Keep model-time static definitions separate from execution samples with actual simulation nanoseconds. No fabricated frame_sample stream.

Independent ICD-001 zero-pose expected world translations at s=0: shoulder (5.6,4.35,1.15), elbow (5.6,3.00,1.15), wrist (5.6,1.40,1.15), flange (5.6,1.30,1.15), attachment (5.6,1.265,1.15), unloaded tip (5.6,1.08,1.15). All rotary frames have Rz(-pi/2). Zero pose is an FK test, not a safe robot command. At s=±1.3 all these x coordinates change by ±1.3. Canvas frame columns in study: U=(0,1,0), -V=(-cos theta,0,-sin theta), N=(-sin theta,0,cos theta). Use right-handed transform, no pixel sign assumptions. Frame pose comparison to independent closed form and generated model is pending.

## Virtual body mapping proposal

Seed entries are equivalent solid primitives; 185.84 kg total moving assembly; 2.54 kg coupling/holder/pen included, not additive. Proposed carriage -> carriage; base_link -> pedestal; shoulder_yaw -> shoulder housing; upper_arm -> upper-arm cylinder, elbow housing and wig; forearm -> forearm cylinder; wrist bodies -> wrist assembly partition (not three copies); tool adapter -> coupling/holder/pen with role 05/03 agreement. Elbow housing allocation to upper-arm side is an implementation choice. COM reference placements to validate: carriage center halfway through box, pedestal center at base_link +.375 z for equivalent .75 height (collision proxy differs), upper and forearm cylinders at half length, housings at their joint centers, wig at upper_arm + (1.35,0,.265). Coupling, holder and pen centers at wrist +.1175/.200/.2925 along final +X. Inertias about COM using seed shape formulas, rotate into link axes, aggregate with parallel-axis theorem; check symmetric positive definite and physical triangle inequalities. No duplicate payload in robot and separate tool. Wrist 12 kg split and intermediate inertias not defined in seed: choose and document before dynamic model. Seed velocities/accelerations are trial tuning inputs, not final limits. No effort values inferred from static gravity bounds.

## Issues / review before affected implementation

1. Miniature clip overlap: depth=.15 gives V=±(.075-.08)=±(-.005), separation .01 m, less than .08 m clip footprint. Two clips on each side overlap .07 m in V. Do not silently reposition or delete; request Master-approved geometry interpretation before definitive cradle collision export. The nominal canvas frame is unaffected.
2. Ideal wrist has one equivalent 12 kg sphere, no distribution among three rotating bodies. Need reviewed virtual split, positive inertias, and narrow intended-interface collision exclusions. Pedestal transition/clamps/guide mechanics and trunnion detailing are schematic; do not claim detailed clearance.
3. URDF bounded joints require velocity/effort metadata; approved seed includes trial velocities but not efforts. First generate offline kinematic description/frames; no invented actuator ratings or live execution. Confirm simulator representation and trial effort settings with 03/Master before runtime. Standard library XML generation plus YAML parser is a proposed dependency-minimal approach; no dependency installation yet. PyYAML must be pinned and checked in per-role environment; optional NumPy for existing static checks not required by future generator unless justified.
4. Confirm internal origin/ID proposal, canonical geometry revision token, role 05 attachment/coupling mass boundary and role 06 station/mesh alignment before publishing integration handoff. Frame names of normative ICD remain unchanged.
5. No evidence yet of full one-sided coverage, continuous self/environment clearance, actual nib calibration, tool dynamics, station approaches, or cross-model consistency. Historical samples not release evidence. V-02 and V-12 remain open. Future network, chair, notepad, automatic exchange, voice and LLM excluded from V1 implementation.

## Next milestone

MECH-01C: implement pure-domain transform model reading hash-checked YAML, explicit limits and input validation, compare independent ICD-001 reference to composed frame tree with zero/nonzero/all-axis and rail endpoint fixtures; validate all five presets in both formats and tilt endpoints/intermediates, rigid nominal TCP and actual-tool boundary. Then MECH-01D/E generate parametric description and collision/inertia mapping. Proposed numerical FK roundoff tolerance to be stated and reviewed separately from CDR trial motion tolerances. Deliver package-local tests, reproducible generator, evidence and Master handoff before integration. No merge independently.
