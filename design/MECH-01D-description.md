# MECH-01D — Reproducible offline description

Baseline: approved DOC-005 `a75ab390bab622e88eb7ee60ede38345c8386263`; owner-reported mechanical parent `e5445c5e85048ac412ae658f838999fc9897b639`, branch `feature/mechanical-model`. MECH-01C corrected BART evidence (2026-11-29T18:14:28-05:00): 102 mechanical tests (0.30 s), Ruff, 60 foundation tests (0.40 s), 48 contract checks, geometry and documentation integrity all passed. No merge authorized. Sandbox source reconstructed from archive and prior patches, not a live Git checkout; no prior files edited by this increment.

## Format and scope

`mr01-offline-kinematics/1` is a private intermediate JSON description, not an interchange record, ROS package, URDF/SDF or dynamic simulator input. Interchange target 1.0.0 is informational. Exact-byte MR-01 geometry hash is verified before safe YAML parsing; revision 0.6.0 and SHA-256 `700c29e31b9155336e60f7488ddb282e731ce1b4c75c16df829ffdab7050ddef` are embedded. This format has one configured canvas, one straight carriage, six revolute coordinates and fixed frames. All angles are rad and all translations m. No invented effort/inertia or live state. `runtime_ready` is false. No canonical geometry, schema, shared requirement or other role path changed. No new dependency.

Each ordered `joints` entry specifies parent, child, kind and zero-coordinate origin (`translation_m`, `rotation_row_major`, active child-to-parent mapping). For a moving joint, `axis_child_zero` is expressed in its zero joint frame, `position_limits` are inclusive and `position_unit` is m or rad. Apply origin then motion: `T_parent_child = T_origin @ T_motion(q)`. Fixed entries carry no moving coordinate. These origins are generated using the existing zero-configuration tree, not a second set of hand-entered dimensions. `s` and `J1`–`J6` are private coordinate IDs pending integration; no shared message schema created.

| Parent | Child | Motion | Local zero translation (m) |
|---|---|---|---|
| world | rail_base | fixed, Rz(-pi/2) | (5.6,4.35,0) |
| rail_base | rail_carriage | s, +Y | (0,0,.15) |
| rail_carriage | base_link | fixed | (0,0,.25) |
| base_link | shoulder_yaw | J1, +Z | (0,0,.75) |
| shoulder_yaw | upper_arm | J2, -Y | (0,0,0) |
| upper_arm | forearm | J3, -Y | (1.35,0,0) |
| forearm | wrist_roll | J4, +X | (1.6,0,0) |
| wrist_roll | wrist_pitch | J5, +Y | (0,0,0) |
| wrist_pitch | wrist_center | J6, +X | (0,0,0) |
| wrist_center | tool_mount | fixed | (.1,0,0) |
| tool_mount | attachment_face | fixed | (.035,0,0) |
| attachment_face | holder_end | fixed | (.13,0,0) |
| tool_mount | nominal_tool_tip | fixed | (.22,0,0) |
| upper_arm | wig_reference | fixed | (1.35,0,.265) |
| rail_base | canvas | fixed, configured | (1.7,0,1+.45 sin(theta)) |

All zero-origin rotations are identity except rail_base and canvas. Canvas rotation columns are ICD-001 U, -V, N. `world` is the root. `tool_tip` is reserved for actual calibrated execution state; no fabricated nominal live frame. Wig reference is proxy center, not verified mesh mount surface. Stations/cameras are role 06. No interchange timestamps belong in this static artifact.

## Reproduction

Use approved `~/.venvs/mr_robot_mechanical` (Python 3.14.4, PyYAML 6.0.3, pytest 9.0.2, Ruff 0.11.13) from the repository root:

```bash
export PYTHONPATH="$PWD/src/mr_robot_description"
output_dir=$(mktemp -d)
python -m mr_robot_description.description --preset masterwork --orientation landscape --tilt-rad 0.7853981633974483 --output "$output_dir/model.json"
python -m mr_robot_description.description --preset masterwork --orientation landscape --tilt-rad 0.7853981633974483 --output "$output_dir/repeat.json"
cmp "$output_dir/model.json" "$output_dir/repeat.json"
sha256sum "$output_dir/model.json"
python -m pytest -q src/mr_robot_description/tests
python -m ruff check src/mr_robot_description
```

Output is UTF-8, sorted-key indented JSON with final LF; finite values only. Output files are created exclusively, so existing files cannot be overwritten. Geometry hash and artifact hash have different meanings. Sandbox example SHA-256 `d671396b52d9870738b4a4fa2016684154d20438191a2ce3d1cc3d65c85fa88f`; compare the target digest and investigate any differences (cross-platform libm byte identity not asserted). Generated outputs are kept outside Git. No runtime loader is supplied; the independent reader is test-only.

## Sandbox results and boundaries

Python 3.13.5, PyYAML 6.0.3, pytest 9.0.2: 160 mechanical tests passed in 1.78 s (102 previous + 58 new). New reader uses independent 4x4 matrix composition and principal-axis formulas on parsed JSON, compared against MECH-01C FK at 418 configurations (50 canvas configurations x 3 rail positions, plus 256 seeded random poses and 12 single-joint endpoints). Each comparison includes all 16 frames including world and canvas; absolute component error <= 1e-12 m (translation) or dimensionless (rotation), relative tolerance 0, approved offline only. Prior independent ICD-001 oracle remains in suite. New cases also verify exact repeat bytes, metadata, IDs/limits/units, invalid configurations, stale geometry and CLI no-overwrite behavior. Two separate CLI exports were byte-identical. Foundation pytest 60 passed in 1.21 s, 48 contract checks passed, documentation manifest passed. Ruff unavailable in sandbox: neither mechanical nor foundation lint claimed here. BART verification pending.

This is an intermediate description, not independent Gazebo or Blender validation. No collision geometry, inertial distribution, effort metadata, velocity/acceleration controller limits, calibrated TCP, continuous reach or collision proof. V-02/V-12 open. No release or integration request yet.

## Master review requests before affected MECH-01E/F work

- MECH-I01: miniature depth .15 m gives two clip centers separated by .01 m vs .08 m footprints, overlap .07 m. Request decision on intended miniature proxy union or revised clip rule; no canonical change or suppression yet.
- MECH-I02: request review of a provisional symmetric 4/4/4 kg split across wrist_roll, wrist_pitch, wrist_center with coincident COMs at wrist center and one-third of the spherical seed inertia each (0.01936 kg m^2 per principal axis). Sum 12 kg and 0.05808 kg m^2 per axis at common center; virtual approximation only, not a hardware design or validated dynamics. Request agreement on single ownership of coupling/holder/pen payload vs role 05.
- MECH-I03: ask role 03 and Master for simulation-only effort-limit selection and verification approach. Trial speed/acceleration seed and static gravity loads are not actuator ratings. No numeric effort value proposed or inserted. Runtime description remains gated.
- Request review of intermediate format and private coordinate IDs. Subsequent simulator export must preserve frame identities and be independently parsed/compared; no fake defaults to make it load. Complete collision/mesh envelopes and seed inertia checks in a bounded following increment, then runtime gates with roles 03/05/06/11.

## Target evidence — BART

Verification timestamp: 2026-11-29T18:22:22-05:00

All commands below completed successfully.

```text
===== TARGET ENVIRONMENT =====
2026-11-29T18:22:19-05:00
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
........................................................................ [ 45%]
........................................................................ [ 90%]
................                                                         [100%]
160 passed in 1.73s
===== MECHANICAL LINT =====
All checks passed!
===== DESCRIPTION GENERATION =====
d671396b52d9870738b4a4fa2016684154d20438191a2ce3d1cc3d65c85fa88f  /tmp/tmp.1kP0OCi55Q/model.json
d671396b52d9870738b4a4fa2016684154d20438191a2ce3d1cc3d65c85fa88f  /tmp/tmp.1kP0OCi55Q/repeat.json
===== REPRODUCIBILITY =====
Repeated generation is byte-identical.
d671396b52d9870738b4a4fa2016684154d20438191a2ce3d1cc3d65c85fa88f  /tmp/tmp.1kP0OCi55Q/model.json
===== MODEL INVENTORY =====
Format: mr01-offline-kinematics/1
Geometry revision: 0.6.0
Geometry hash: 700c29e31b9155336e60f7488ddb282e731ce1b4c75c16df829ffdab7050ddef
Runtime ready: False
Canvas: {'height_m': 1.5, 'orientation': 'landscape', 'preset': 'masterwork', 'tilt_rad': 0.7853981633974483, 'width_m': 2}
Joint counts: {'fixed': 8, 'prismatic': 1, 'revolute': 6}
Omitted: ['collision', 'inertia', 'effort', 'actual_tool_tip', 'runtime_state']
===== FOUNDATION REGRESSION =====
22 positive records, 21 negative mutations, 5 cross-record/arithmetic checks passed.
............................................................             [100%]
60 passed in 0.40s
All checks passed!
===== GEOMETRY INTEGRITY =====
docs/mechanical/specifications/MR-01-mechanical-candidate.yaml: OK
===== DOCUMENTATION INTEGRITY =====
Documentation manifest passed.
```
