# MECH-01 — Wave A mechanical handoff candidate

Role 02; `feature/mechanical-model`; `~/Mr_Robot_worktrees/mechanical`. Approved DOC-005 base `a75ab390bab622e88eb7ee60ede38345c8386263`; owner-reported clean pre-handoff commit `65500f00447e61d6d3a1ae0e78e0f3907cc731ff`. Final review commit and patch must be generated on BART after 01F checks. Interchange 1.0.0; ICD-001/004/006; V-02/V-12 remain OPEN. Request Wave A deliverable review, not runtime acceptance or permission to merge.

## History and scope

| Increment | Owner-confirmed commit | Evidence |
|---|---|---|
| 01B | 9d6fb82620a9b721fc8542ab910d08423646f1b8 | Parameter mapping; 60 foundation tests |
| 01C | e5445c5e85048ac412ae658f838999fc9897b639 | 102 tests, corrected Ruff, 289 pose comparisons, 50 canvas cases |
| 01D | d848cf6510ddc5741d62a07ff569f3046575de2d | Generated kinematics; target evidence in 01D report (full earlier log not returned to chat) |
| 01E1 | c0dd9ccf8338faa364bc6f08341db5fb15d2e27b | 215 tests, 24 miniature proxies, 185.84 kg, identical example hashes |
| 01E2 | 65500f00447e61d6d3a1ae0e78e0f3907cc731ff | 270 tests in 13.73 s, Ruff, 3 native parser checks Valid, 60 foundation tests in .38 s, 48 contract checks |
| 01F | pending | Expanded parser-only sweep and handoff |

Changed paths: `design/MECH-01*-*.md` and `src/mr_robot_description/` (README, requirements-dev.txt, pure Python modules kinematics/description/mechanical_properties/sdf_export, package tests, 01F fixture generator). Exact cumulative path/commit inventory from owner Git diff. No shared docs, canonical geometry, schemas, other role paths, external assets, or root dependency changes. Original implementation; no historical academic math/tool design imported. Straight rail and configured cradle only; no chair, notepad, loop, exchange, active tooling, voice or LLM.

Geometry revision 0.6.0 exact stored SHA-256 `700c29e31b9155336e60f7488ddb282e731ce1b4c75c16df829ffdab7050ddef`; seed SHA-256 `85bb63ed8e9a8cb2979558b739ac950926fef056178a11ad34ca7cf586ac74ad`. Both verified before safe YAML parsing. New revisions require explicit review and code/hash update. No parallel geometry authority.

## Frames, transforms, coordinate IDs

All translations metres; rotations radians, active child-to-parent, row-major 3x3 or normalized xyzw as declared. Compose T_world_parent @ T_parent_child. For a moving edge apply zero origin then local motion; no extraneous wrist offsets. World +X right, +Y rear, +Z up. Study maps (x,y,z) to (5.6+y,4.35-x,z); plan depth is NOT right-handed. SDF scope prefixes are not shared frame IDs.

| Frame | Parent | Zero translation m | Motion/rotation | SDF entity |
|---|---|---|---|---|
| world | none | 0 | identity | world |
| rail_base | world | (5.6,4.35,0) | Rz(-pi/2) | studio::rail_base |
| rail_carriage | rail_base | (0,0,.15) | s +Y | robot::rail_carriage |
| base_link | rail_carriage | (0,0,.25) | fixed | robot::base_link |
| shoulder_yaw | base_link | (0,0,.75) | J1 +Z | robot::shoulder_yaw |
| upper_arm | shoulder_yaw | (0,0,0) | J2 -Y | robot::upper_arm |
| forearm | upper_arm | (1.35,0,0) | J3 -Y | robot::forearm |
| wrist_roll | forearm | (1.60,0,0) | J4 +X | robot::wrist_roll |
| wrist_pitch | wrist_roll | (0,0,0) | J5 +Y | robot::wrist_pitch |
| wrist_center | wrist_pitch | (0,0,0) | J6 +X | robot::wrist_center |
| tool_mount | wrist_center | (.100,0,0) | fixed | robot::tool_mount |
| attachment_face | tool_mount | (.035,0,0) | fixed | robot::attachment_face |
| holder_end | attachment_face | (.130,0,0) | fixed | robot::holder_end |
| nominal_tool_tip | tool_mount | (.220,0,0) | fixed | robot::nominal_tool_tip |
| wig_reference | upper_arm | (1.35,0,.265) | fixed | robot::wig_reference |
| canvas | rail_base | (1.7,0,1+.45 sin(theta)) | columns U,-V,N | studio::canvas |

All zero rotations identity except rail_base and canvas. Canvas U=(0,1,0), -V=(-cos(theta),0,-sin(theta)), N=(-sin(theta),0,cos(theta)) in study. Canvas +Z lifts away; historical study depth sign opposite art v. Five sizes, both orientations, 0..pi/2 configured tilt; no runtime tilting. Carriage s [-1.3,1.3] m; J1..J6 limits degrees for readability only: [-180,180],[-115,150],[-165,165],[-180,180],[-125,125],[-180,180]; generated limits rad. Nominal flange-to-tip .22 m, wrist-to-tip .32 m. Actual tool_tip reserved for calibrated measured tool state. Wig reference is envelope center, not verified mesh mounting surface. Model implicit SDF robot frame follows carriage; never use it as stationary rail_base. Station and camera optical frames deferred to role 06; no timestamps in offline artifacts.

## Package-private artifact specification

Kinematics `mr01-offline-kinematics/1`: root, format, geometry_revision, geometry_sha256, interchange_target, runtime_ready=false, canvas_configuration (preset, orientation, tilt_rad, width_m, height_m), joints, omitted. Each joint entry parent, child, kind, origin {translation_m, rotation_row_major}; moving entries additionally id, axis_child_zero, position_limits (inclusive pair), position_unit m/rad. Fixed entries have no motion ID. Ordered tree. JSON sorted keys, indent 2, finite values, UTF-8 LF. Private IDs approved in principle; not an interchange record or ROS topic.

Properties `mr01-offline-mechanical-properties/1`: format, geometry_sha256, geometry_revision, dynamics_seed_sha256, kinematics_sha256, canvas_configuration, runtime_ready=false, collision_proxies, mass_ledger, link_inertias, effort_limits=null, omitted. Proxy id/frame/shape/center_m plus size_m for box or radius_m for sphere/cylinder and length_m for cylinder_x; axes local, cylinder length along X. Clip union retains original y intervals. Ledger entries carry constituent seed identity, owner, temporary_payload, mass_kg, com_m, principal_kg_m2. Aggregate entries frame, mass_kg, com_m, inertia_kg_m2 (full row-major symmetric tensor about COM in frame axes), constituent_ids. See 01E1 report for complete per-body allocation and proxy assumptions. Ledger and aggregates are two views of the same mass, never additive. Same JSON serialization as kinematics. Both CLI outputs use exclusive creation. Properties binds exact corresponding kinematics bytes; SDF comments bind geometry, seed, kinematics and properties digests. The SDF file itself has a separate digest.

SDF 1.12: world mr01_offline_candidate; static studio rail/cradle link, 11 mass-bearing moving links, 3 explicit massless frames, 6 revolute + 1 world-connected prismatic + 4 fixed joints. Quaternion poses, central tensors including cross terms, cylinders converted local Z to parent X. Robot self_collide=true, no explicit pair suppression; native collision policy and initial overlaps unresolved. No plugins, visuals or dynamic controls. Omitted effort/velocity limits mean unbounded defaults; DO NOT launch simulation with this candidate. Zero pose is not a validated park pose. Native parser Valid only means structural check; independent test reader validates intended XML subset, not live Gazebo.

## Downstream interfaces

- 03: `load_geometry`, `arm_edges(g,s,q)`, `world_poses(edges)`, `canvas(g,preset,orientation,tilt_rad)` and JSON joint tree. Use radians, m, actual simulation timestamps; independently validate IK, singularities, limits, effort and collisions; no LLM joint control.
- 04: canvas dimensions and world transform; art coordinate convention above. Nominal geometry is not actual marks or execution state.
- 05: tool_mount and attachment_face; nominal TCP is only reference. Role 02 owns 1.5 kg robot-side coupling; remove/replace temporary holder 1 kg and pen .04 kg with role 05 definitions, never add a duplicate. Full seed 185.84 kg, role 02 subtotal 184.80 kg; three 4 kg isotropic wrist bodies at coincident centers each .01936 kg m^2, aggregate .05808 per axis. Actual TCP/compliance/calibration remains role 05, integrated payload/dynamics role 03.
- 06/08: use frame table, explicit local mesh-to-frame transforms, collision envelope data; do not treat wig proxy as finished mesh or repair authoritative artwork in render. Role 06 owns station/camera manifests and visual assets. Actual execution transforms authoritative for Blender replay.
- 11: fixtures below, compare exact geometry hash, coordinate IDs and frame semantics; package tests not root-discovered. Shared integration and merge owner-controlled.

## Verification and reproduction

Approved Python 3.14.4 separate `~/.venvs/mr_robot_mechanical`, direct pins PyYAML 6.0.3, pytest 9.0.2, Ruff 0.11.13 (MECH-DEP-001). BART installed transitive iniconfig 2.3.1, packaging 26.4, pluggy 1.7.0, Pygments 2.21.0. Shared environment `~/.venvs/mr_robot_develop` unchanged. ROS Lyrical/Gazebo Jetty environment separate. No editable installs. Run from dedicated worktree root; export PYTHONPATH=$PWD/src/mr_robot_description; run python -m pytest -q src/mr_robot_description/tests and python -m ruff check src/mr_robot_description. Fixture script `python src/mr_robot_description/scripts/generate_review_fixtures.py --output /path/to/new/directory` generates 150 artifacts (50 configurations: 5 presets x 2 orientations x 5 tilts 0,30,45,60,90 deg) plus SHA256SUMS. Generate twice in distinct directories, compare manifests and verify hashes for both. Keep out of Git. With mechanical environment deactivated, source ROS with nounset temporarily off and run `gz sdf -k FILE` for every SDF; record exit status and diagnostics. Never start dynamics. Common checks use shared interpreter via scripts/check_foundation.sh.

Sandbox reconstructed from archive and delivered patches; owner-added target report sections not reconstructed. Fresh Python 3.13.5 run: 270 mechanical tests passed in 13.57 s, 150 artifacts twice, identical manifests; manifest SHA-256 `0c7305736b17ec996a153cfec29af75a7b5c920789251c0295839106f209f9bb`. Foundation 60 passed in 1.23 s and 48 contract checks passed; common script then stopped because Ruff unavailable. Native SDFormat and Ruff unavailable here. Target 01E2 miniature SDF hash `0a24f4a9bebb336834864e546cc977e2eda50250bf17786f946ad161e83bf8dd` matched sandbox; target horizontal and vertical masterwork hashes in 01E2 report. 418 XML-to-JSON pose comparisons: 150 canvas/rail configurations, 256 seeded poses, 12 single-axis endpoints, all 16 frames plus collision/inertial checks. 01C independent ICD-001 oracle retained. Approved absolute max component error <= 1e-12 m for translation, dimensionless rotation entries, relative=0; mass/inertia roundoff checks at 1e-12 kg / kg m^2 proposed, not runtime criteria. Target evidence to append after 01F. No claim of continuous coverage from sampled poses.

## Acceptance trace and Master review

| Requirement | Evidence / remaining work |
|---|---|
| ROB-001/002 | Straight rail/FK/axes/limits offline; IK, station reach, singularity and collision rejection, trajectory verification open |
| ROB-003 | Configurable canvas frames, NOT one-sided coverage proof; refined grid, tilts, approaches and representative strokes open |
| STD-002 | Five presets/both orientations/five sampled tilts, exact configuration transform; actual simulator setup open |
| STD-003/ROB-005 | Extension boundaries preserved; no future graph/chair/tool changes; shared contract review |
| STD-004 | Station frame/approach manifests and station motion open |
| TOL-001/002 | Nominal mount and virtual seed; calibrated actual nib and contact/active tool fixtures open |
| INT-001/002 | SI, active right-handed frames, hash authority and private formats; actual Gazebo/Blender comparison and shared integration open |
| DEV-001/002 | Approved baseline, pins and owner branch checks; final review/merge pending |

MECH-I01 exact miniature clip union implemented with canonical positions, both orientations tested. MECH-I02 approved provisional split implemented; temporary payload replacement pending. MECH-I03 final effort limits open. Request final review of 16 frame IDs, SDF format and two-model layout, properties sidecar, provisional transition proxy, mass/COM mapping and arithmetic thresholds. Flange stem radius, guide detail and wig mount plate thickness unspecified; collision-pair policy, intentional contacts, continuous clearance and dynamic validation outstanding. No blanket collision disable. Historical static studies do not establish current runtime criteria. No actual timestamps/marks fabricated. Review request to Master after target sweep and clean commit; no independent merge or unauthorized Wave B implementation. V-02/V-12 remain OPEN.

## Target evidence — BART

Verification timestamp: 2026-11-29T20:16:10-05:00

All recorded commands completed successfully. Native parser diagnostics remain subject to review.

```text
===== TARGET ENVIRONMENT =====
2026-11-29T20:15:39-05:00
65500f00447e61d6d3a1ae0e78e0f3907cc731ff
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
........................................................................ [ 26%]
........................................................................ [ 53%]
........................................................................ [ 80%]
......................................................                   [100%]
270 passed in 13.84s
===== MECHANICAL STATIC ANALYSIS =====
All checks passed!
===== GENERATE REVIEW FIXTURES =====
150 artifacts generated for 50 configurations
150 artifacts generated for 50 configurations
===== ARTIFACT REPRODUCIBILITY =====
All 150 artifact hashes verified in both runs.
Repeated manifests are byte-identical.
===== REVIEW MANIFEST HASH =====
0c7305736b17ec996a153cfec29af75a7b5c920789251c0295839106f209f9bb  /tmp/tmp.7Uxv2ECoCu/fixtures/SHA256SUMS
===== CROSS-ENVIRONMENT MANIFEST COMPARISON =====
BART and sandbox manifests match exactly.
===== FOUNDATION REGRESSION =====
22 positive records, 21 negative mutations, 5 cross-record/arithmetic checks passed.
............................................................             [100%]
60 passed in 0.40s
All checks passed!
===== CANONICAL SOURCE INTEGRITY =====
docs/mechanical/specifications/MR-01-mechanical-candidate.yaml: OK
docs/mechanical/specifications/MR-01-dynamics-seed.yaml: OK
===== DOCUMENTATION INTEGRITY =====
Documentation manifest passed.
===== ROS ENVIRONMENT =====
/opt/ros/lyrical/opt/gz_tools_vendor/bin/gz
16.1.0
===== FULL SDF PARSER SWEEP =====
Checking large-landscape-00.sdf
Valid.
Checking large-landscape-30.sdf
Valid.
Checking large-landscape-45.sdf
Valid.
Checking large-landscape-60.sdf
Valid.
Checking large-landscape-90.sdf
Valid.
Checking large-portrait-00.sdf
Valid.
Checking large-portrait-30.sdf
Valid.
Checking large-portrait-45.sdf
Valid.
Checking large-portrait-60.sdf
Valid.
Checking large-portrait-90.sdf
Valid.
Checking masterwork-landscape-00.sdf
Valid.
Checking masterwork-landscape-30.sdf
Valid.
Checking masterwork-landscape-45.sdf
Valid.
Checking masterwork-landscape-60.sdf
Valid.
Checking masterwork-landscape-90.sdf
Valid.
Checking masterwork-portrait-00.sdf
Valid.
Checking masterwork-portrait-30.sdf
Valid.
Checking masterwork-portrait-45.sdf
Valid.
Checking masterwork-portrait-60.sdf
Valid.
Checking masterwork-portrait-90.sdf
Valid.
Checking miniature-landscape-00.sdf
Valid.
Checking miniature-landscape-30.sdf
Valid.
Checking miniature-landscape-45.sdf
Valid.
Checking miniature-landscape-60.sdf
Valid.
Checking miniature-landscape-90.sdf
Valid.
Checking miniature-portrait-00.sdf
Valid.
Checking miniature-portrait-30.sdf
Valid.
Checking miniature-portrait-45.sdf
Valid.
Checking miniature-portrait-60.sdf
Valid.
Checking miniature-portrait-90.sdf
Valid.
Checking small-landscape-00.sdf
Valid.
Checking small-landscape-30.sdf
Valid.
Checking small-landscape-45.sdf
Valid.
Checking small-landscape-60.sdf
Valid.
Checking small-landscape-90.sdf
Valid.
Checking small-portrait-00.sdf
Valid.
Checking small-portrait-30.sdf
Valid.
Checking small-portrait-45.sdf
Valid.
Checking small-portrait-60.sdf
Valid.
Checking small-portrait-90.sdf
Valid.
Checking standard-landscape-00.sdf
Valid.
Checking standard-landscape-30.sdf
Valid.
Checking standard-landscape-45.sdf
Valid.
Checking standard-landscape-60.sdf
Valid.
Checking standard-landscape-90.sdf
Valid.
Checking standard-portrait-00.sdf
Valid.
Checking standard-portrait-30.sdf
Valid.
Checking standard-portrait-45.sdf
Valid.
Checking standard-portrait-60.sdf
Valid.
Checking standard-portrait-90.sdf
Valid.
Native SDFormat parser checks: 50/50
===== NO DYNAMICS EXECUTED =====
===== CUMULATIVE OWNERSHIP AUDIT =====
design/MECH-01B-parameter-mapping.md
design/MECH-01C-verification.md
design/MECH-01D-description.md
design/MECH-01E1-properties.md
design/MECH-01E2-sdf-export.md
design/MECH-01F-handoff.md
src/mr_robot_description/README.md
src/mr_robot_description/mr_robot_description/__init__.py
src/mr_robot_description/mr_robot_description/description.py
src/mr_robot_description/mr_robot_description/kinematics.py
src/mr_robot_description/mr_robot_description/mechanical_properties.py
src/mr_robot_description/mr_robot_description/sdf_export.py
src/mr_robot_description/requirements-dev.txt
src/mr_robot_description/scripts/generate_review_fixtures.py
src/mr_robot_description/tests/test_description.py
src/mr_robot_description/tests/test_kinematics.py
src/mr_robot_description/tests/test_mechanical_properties.py
src/mr_robot_description/tests/test_sdf_export.py
===== COMMIT HISTORY =====
65500f0 feat: export reproducible SDFormat mechanical model candidates
c0dd9cc feat: generate mechanical collision proxies and virtual inertias
d848cf6 feat: generate reproducible offline mechanical descriptions
e5445c5 feat: implement hash-bound mechanical FK and canvas frames
9d6fb82 design: map MR-01 mechanical parameters and frame contracts
```

## Final Wave A technical review

The BART verification completed successfully using Python 3.14.4
and SDFormat 16.1.0.

- 270 mechanical tests passed.
- 60 foundation tests passed.
- 48 contract validation checks passed.
- Ruff reported no violations.
- All 50 sampled SDF configurations returned Valid.
- No unresolved native parser diagnostics were reported.
- All 150 generated artifact hashes matched the sandbox manifest.
- Canonical geometry, dynamics seed and documentation integrity passed.
- All cumulative changes remained within Role 02 ownership.

The Wave A mechanical technical deliverables are complete and
submitted for Master Architecture review.

This is not release acceptance or authorization for dynamic
execution. V-02 and V-12 remain open.

No independent integration into develop is authorized.
