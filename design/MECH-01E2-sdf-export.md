# MECH-01E2 — offline SDFormat export candidate

Status: generated and analytically compared in sandbox; target parser and regression pending.
Owner branch base: c0dd9ccf8338faa364bc6f08341db5fb15d2e27b (owner-reported clean commit).
Canonical geometry and seed unchanged; dependency pins unchanged (MECH-DEP-001).
Master MECH-01D disposition authorizes provisional wrist allocation, clip union and payload ownership.

## Format and mapping

SDF 1.12 world `mr01_offline_candidate`, with no plugins or visual meshes. The format choice is
an implementation proposal for native Gazebo Jetty consumption. References: SDFormat 1.12
[model](https://sdformat.org/spec/1.12/model/), [joint](https://sdformat.org/spec/1.12/joint/),
[link](https://sdformat.org/spec/1.12/link/), [collision](https://sdformat.org/spec/1.12/collision/).
The XML comments bind the exact canonical and intermediate bytes using SHA-256; the XML's own
hash is reported by the CLI, not embedded recursively. This is not an interchange record.
Both model origins coincide with the study frame at initial zero coordinates; the world origin
remains ICD-001. Explicit normalized xyzw quaternions encode active transforms in SI. Model
scopes are SDF names only, not changes to ICD frame identifiers. The full mapping is:

| ICD/internal frame | SDF entity | Parent/attachment |
|---|---|---|
| world | world | none |
| rail_base | studio::rail_base (static link) | world via studio model |
| canvas | studio::canvas (frame) | rail_base |
| rail_carriage | robot::rail_carriage (link) | world via s joint; initial pose relative to robot model |
| base_link | robot::base_link (link) | rail_carriage, fixed |
| shoulder_yaw | robot::shoulder_yaw (link) | base_link, J1 |
| upper_arm | robot::upper_arm (link) | shoulder_yaw, J2 |
| forearm | robot::forearm (link) | upper_arm, J3 |
| wrist_roll | robot::wrist_roll (link) | forearm, J4 |
| wrist_pitch | robot::wrist_pitch (link) | wrist_roll, J5 |
| wrist_center | robot::wrist_center (link) | wrist_pitch, J6 |
| tool_mount | robot::tool_mount (link) | wrist_center, fixed |
| attachment_face | robot::attachment_face (link) | tool_mount, fixed |
| holder_end | robot::holder_end (link) | attachment_face, fixed |
| nominal_tool_tip | robot::nominal_tool_tip (frame) | tool_mount |
| wig_reference | robot::wig_reference (frame) | upper_arm |

The physical rail and cradle share one static link; canvas proxies are transformed into it.
The prismatic joint attaches directly to world with its anchor and +Y axis expressed in the
zero-coordinate carriage frame (world +X). Rotary anchors coincide with their child origins;
axes and position limits match the intermediate model. The robot model's implicit frame follows
its canonical carriage link at runtime: it is NOT the stationary rail_base transform.
Wig collision is transformed to upper_arm. Cylinders reconcile sidecar +X with SDF local +Z through
Ry(+pi/2) applied to the primitive (i.e. SDF local +Z maps to parent +X). All boxes and spheres
retain dimensions and placements. No explicit pair exclusions; robot self_collide is true.
Simulator-native exclusions for joint-connected links and initial overlaps still require review.

Eleven moving mass-bearing links retain their full central tensors including off-diagonal
entries (SDF negative-product convention), COM offsets and mass values from the sidecar.
Four fixed joints connect already mass-bearing bodies, no epsilon masses added. The static
link has no assigned seed inertia; a parser may supply default inertial metadata, not moving
payload. No artificial links are created for wig, canvas or nominal TCP. Coupling belongs to
Role 02; 1.04 kg removable payload is temporary and must be replaced, not added by Role 05.

## Evidence and limitations

Sandbox Python 3.13.5: 270 mechanical tests passed (215 existing + 55 added). Independent
XML reader uses quaternion-to-matrix conversion and existing test-only principal-axis algebra;
418 configurations/poses (150 rail/canvas combinations, 256 seeded arm poses, 12 rotary
endpoints) compare all 16 frame poses with the JSON oracle, plus every collision pose/shape
and all eleven inertia tensors, COMs and masses. Same absolute 1e-12 SI/component criterion,
relative zero; not runtime thresholds. Deterministic regeneration across each configuration,
hash comments, stale source rejection, no overwrite, joint axis/limit inventory tested.
This reader validates our intended XML subset, not general SDFormat or Gazebo semantics.

No live Gazebo or Blender access in sandbox; actual libsdformat parser check pending on BART.
Ruff pending on BART. Model is NOT runtime-ready: no effort/velocity values (SDF defaults to
infinite), controller, actual TCP, station/camera optical frames, contact, visual assets,
collision-pair policy, reachability or continuous clearance evidence. Do not start dynamics
or use as release/world assembly. Zero coordinates are analytical, not a safe parked pose.
MECH-I03 remains open. V-02 and V-12 remain open. No Wave B work or independent merge.

## Target evidence — BART

Verification timestamp: 2026-11-29T20:03:48-05:00

Initial verification passed mechanical checks but stopped during ROS setup because AMENT_TRACE_SETUP_FILES was unset under nounset.

Corrected verification temporarily disables nounset during ROS initialization. No system or source modifications were required.

All recorded commands returned successful exit statuses. Parser diagnostics remain subject to engineering review.

```text
===== TARGET ENVIRONMENT =====
2026-11-29T20:03:31-05:00
c0dd9ccf8338faa364bc6f08341db5fb15d2e27b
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
270 passed in 13.73s
===== MECHANICAL STATIC ANALYSIS =====
All checks passed!
===== SDF EXPORT =====
0a24f4a9bebb336834864e546cc977e2eda50250bf17786f946ad161e83bf8dd  /tmp/tmp.jCCabjjiHx/miniature.sdf
0a24f4a9bebb336834864e546cc977e2eda50250bf17786f946ad161e83bf8dd  /tmp/tmp.jCCabjjiHx/repeat.sdf
e5be669f644f3b9f00c0db5ee608c9ded7fa6b2651b10283a0df3d6042fe91f9  /tmp/tmp.jCCabjjiHx/masterwork-horizontal.sdf
c6e53bc95c70b8fafec416ffadd78cff05805136c56a7a9d3f97cc2cbebdb426  /tmp/tmp.jCCabjjiHx/masterwork-vertical.sdf
===== REPRODUCIBILITY =====
Repeated generation is byte-identical.
e5be669f644f3b9f00c0db5ee608c9ded7fa6b2651b10283a0df3d6042fe91f9  /tmp/tmp.jCCabjjiHx/masterwork-horizontal.sdf
c6e53bc95c70b8fafec416ffadd78cff05805136c56a7a9d3f97cc2cbebdb426  /tmp/tmp.jCCabjjiHx/masterwork-vertical.sdf
0a24f4a9bebb336834864e546cc977e2eda50250bf17786f946ad161e83bf8dd  /tmp/tmp.jCCabjjiHx/miniature.sdf
0a24f4a9bebb336834864e546cc977e2eda50250bf17786f946ad161e83bf8dd  /tmp/tmp.jCCabjjiHx/repeat.sdf
===== PREVIOUS ARTIFACT COMPARISON =====
/tmp/tmp.jCCabjjiHx/miniature.sdf: OK
===== XML INVENTORY =====
SDF version: 1.12
Models: 2
Links: 12
Reference frames: 3
Joint types: {'prismatic': 1, 'fixed': 4, 'revolute': 6}
Collision proxies: 24
Explicit inertial bodies: 11
Total explicit mass: 185.84
Plugins: 0
Visuals: 0
===== FOUNDATION REGRESSION =====
22 positive records, 21 negative mutations, 5 cross-record/arithmetic checks passed.
............................................................             [100%]
60 passed in 0.38s
All checks passed!
===== GEOMETRY AND SEED INTEGRITY =====
docs/mechanical/specifications/MR-01-mechanical-candidate.yaml: OK
docs/mechanical/specifications/MR-01-dynamics-seed.yaml: OK
===== DOCUMENTATION INTEGRITY =====
Documentation manifest passed.
===== ROS ENVIRONMENT INITIALIZATION =====
ROS environment initialized successfully.
===== TARGET SDF PARSER =====
/opt/ros/lyrical/opt/gz_tools_vendor/bin/gz
Utilities for SDFormat files.
Usage: /opt/ros/lyrical/opt/sdformat_vendor/libexec/gz/sdformat/gz-sdformat-sdf [OPTIONS] [filepath]

Positionals:
  filepath TEXT               Path to an SDFormat file.
                              Required by: --check
                              Required by: --print
                              Required by: --inertial-stats
                              Required by: --graph


Options:
  -h [--help]                 Print this help message and exit

  -v [--version]              Print the current library version

  --force-version             Use a specific library version.

  --versions                  Show the available versions.

  -i [--preserve-includes]    Preserve included tags when printing converted arg (does not preserve merge-includes).
                              Requires: --print

  --degrees                   Printed pose rotations are will be in degrees.
                              Requires: --print

  --expand-auto-inertials     Auto-computed inertial values will be printed.
                              Requires: --print

  --precision INT             Set the output stream precision for floating point numbers.
                              Requires: --print

  --snap-to-degrees INT       Printed rotations are snapped to specified degree intervals.
                              Requires: --print

  --snap-tolerance FLOAT      Printed rotations are snapped if they are within this specified tolerance.
                              Requires: --print

[Option Group: command]
  Command to be executed.
  Options:
    -k [--check]                Check if an SDFormat file is valid.
                                Requires: filepath

    -d [--describe] TEXT=1.12   Print the aggregated SDFormat spec description. Latest version (1.12)

    -g [--graph] TEXT:{pose,frame}
                                Print the PoseRelativeTo or FrameAttachedTo graph by following
                                with either pose or frame as argument respectively.
                                (WARNING: This is for advanced use only and the output may change
                                without any promise of stability)
                                Requires: filepath

    --inertial-stats            Prints moment of inertia, centre of mass, and total mass from a model sdf file.
                                Requires: filepath

    -p [--print]                Print converted arg. Note the quaternion representation of the
                                rotational part of poses and unit vectors will be normalized.
                                Requires: filepath
                                Required by: --preserve-includes
                                Required by: --snap-tolerance
                                Required by: --snap-to-degrees
                                Required by: --precision
                                Required by: --expand-auto-inertials
                                Required by: --degrees


Checking miniature.sdf
Valid.
Parser command completed: miniature.sdf
Checking masterwork-horizontal.sdf
Valid.
Parser command completed: masterwork-horizontal.sdf
Checking masterwork-vertical.sdf
Valid.
Parser command completed: masterwork-vertical.sdf
===== NO DYNAMICS EXECUTED =====
```

## Target parser diagnostic review

All three generated configurations returned Valid from the
installed SDFormat parser. No unresolved parser warnings or
errors were present in the returned evidence.

The recorded terminal output required removal of 490 trailing
whitespace bytes. This normalization affected only the appended
verification evidence. Implementation files were independently
checked against the original patch.

Structural parser acceptance does not establish dynamic correctness,
collision-free motion, calibrated contact, or release readiness.
The exported model remains a parser-inspection candidate.
