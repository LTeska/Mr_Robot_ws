# ROB-01A — Independent offline nominal kinematics

Role 03, `feature/robotics-control`; base DOC-006 `85f903ad0a9d2814da6cafd03f0f29ff253e9c24`.
Interchange target 1.0.0. Offline technical increment, not runtime approval or V1 acceptance.
Only `src/mr_robot_control/` added. `src/mr_robot_recording/` deliberately deferred.

## Authority and dependency boundary

Read `docs/development/wave-b-handoff.md`, `docs/development/reports/WAVE-A-001.md`,
`design/MECH-01F-handoff.md`, ICD-001/002/004/006/009 and CDR-001. Use canonical
geometry revision 0.6.0, SHA-256
`700c29e31b9155336e60f7488ddb282e731ce1b4c75c16df829ffdab7050ddef`.
The accepted mechanical fixture generator produces 150 offline artifacts for 50
configurations. The loader checks the actual canonical YAML bytes, the exact accepted
SHA256SUMS digest `0c7305736b17ec996a153cfec29af75a7b5c920789251c0295839106f209f9bb`,
and the selected exact kinematics bytes against that manifest. It checks the private
format, revision, root, frame order, runtime flag and coordinate register. A modified
or new description/configuration is not authorized by this loader. The entire accepted
sweep is required for the test suite; only selected kinematics bytes are loaded for a
specific model. Model instances should be obtained through `load_model`, not constructed
from arbitrary data. No extra YAML parser, numerical package, ROS or simulator dependency;
standard-library implementation, existing pytest/Ruff for tests. Independent ICD-001
oracle constants in tests are test expectations, not production geometry.

## Public offline API

- `geometry.load_model(repo_root, fixture_dir, filename)` returns a frozen model
  of the accepted private frame tree, with exact description digest.
- `kinematics.forward(model, (s,J1,J2,J3,J4,J5,J6))` returns nominal world poses
  in metres/radians, active child-to-parent, proper row-major rotations. Includes
  `tool_mount`, `attachment_face`, `nominal_tool_tip`, `canvas`; no actual `tool_tip`.
- `kinematics.jacobian(model, coordinates)` returns 6 rows x 7 columns, world linear
  velocity then world angular velocity; rail column is m/m, angular part zero;
  rotary columns linear m/rad and angular rad/rad. Axes and origins derive from
  the accepted zero-edge tree. It is not a controller or a trajectory validator.
- `inverse_kinematics.inverse(model, target_world: Pose, s, reference=None)` returns
  `IKResult` with deterministic `Solution` tuples in increasing squared *direct*
  rotary displacement from the reference, default zero. Both signs of radial projection,
  elbow angle, and nonsingular X-Y-X wrist branch are considered, including in-limit
  equivalent angle representations. Hard limits are inclusive; no automatic joint
  wrap during execution. Every returned candidate passes FK residual verification.
  `OUTSIDE_REACH` is a wrist-center reach failure. `NO_LIMIT_VALID_RESIDUAL_SOLUTION`
  means no enumerated candidate passed limits and residual, not a collision or path
  verdict. Invalid values raise explicit errors. No automatic rail motion.

### Singularities and numerical decisions (proposed for Master review)

The shoulder yaw, planar elbow and X-Y-X wrist decomposition independently follow
ICD-001; no historical academic math imported. For a zero radial wrist position,
shoulder yaw is unobservable from position, so sample reference and cardinal yaw
angles; if no representative succeeds return `SINGULAR_SEARCH_INCOMPLETE`, never
claim exhaustive infeasibility. At wrist pitch zero, only the sum of roll angles is
observable; project reference onto each feasible sum line, respecting both joint
limits. `sampled_continuum` signals that a continuous family was sampled; singularity
flags describe each candidate. The +/-pi wrist pitch is outside accepted limits.
Straight elbow is a singularity even when a pose is reconstructible. These are
fixed-carriage geometric singularities, not a rank/conditioning guarantee for the
redundant seven-coordinate Jacobian. Near-singular paths must be separately checked.

Accepted FK comparison: 1e-12 absolute, zero relative. Proposed private offline settings:
proper rotation component tolerance 1e-12; singular wrist/shoulder threshold 1e-10
(dimensionless sine magnitude / metres respectively), elbow flag 1e-10 sine;
cosine reach and angular-equivalence rounding 1e-12; cosine endpoint snap 2e-15
for floating-point exact straight/folded cases; verified IK maximum component
position and rotation residual 1e-9 (m / dimensionless); Jacobian central differences
h=1e-6 (m/rad), absolute comparison 2e-8. Nearest-reference roundtrip tolerance 1e-8
rad, continuity fixture 1e-9 rad. These are local numerical test settings, not
approved runtime tracking, singularity margin or collision tolerances. The solver
samples singular continua and is not an exhaustive general-purpose redundant IK.
Nearest reference is a local preference, not proof of continuous joint feasibility.

## Reproduce on BART (from the dedicated worktree)

```bash
(
set -euo pipefail
cd ~/Mr_Robot_worktrees/robotics
source ~/.venvs/mr_robot_develop/bin/activate
SHARED="$VIRTUAL_ENV/bin/python"
MECH="$HOME/.venvs/mr_robot_mechanical/bin/python"
"$SHARED" --version
"$SHARED" -m pip check
"$MECH" --version
"$MECH" -m pip check
OUT="$(mktemp -d)"
PYTHONPATH="$PWD/src/mr_robot_description" "$MECH" \
  src/mr_robot_description/scripts/generate_review_fixtures.py --output "$OUT/mech"
(cd "$OUT/mech" && sha256sum -c --quiet SHA256SUMS && sha256sum SHA256SUMS)
PYTHONPATH="$PWD/src/mr_robot_art:$PWD/src/mr_robot_interfaces" \
  "$SHARED" -m mr_robot_art.handoff --repo-root "$PWD" --output "$OUT/art"
sha256sum "$OUT/art/manifest.json"
ROB_MECH_FIXTURES="$OUT/mech" ROB_ART_FIXTURES="$OUT/art" \
  PYTHONPATH="$PWD/src/mr_robot_control:$PWD/src/mr_robot_interfaces" \
  "$SHARED" -m pytest -q src/mr_robot_control/tests
"$SHARED" -m ruff check src/mr_robot_control
PYTHON="$SHARED" bash scripts/check_foundation.sh
printf 'Offline fixture directory retained: %s\n' "$OUT"
)
```

Root pytest alone does not discover robotics tests. No installation, no editable
package, no dynamic SDF launch. Mechanical interpreter is used only for the
accepted mechanical generator; robotics runs in the shared interpreter.

## Evidence and remaining gates

Sandbox Python 3.13.5, pytest 9.0.2, PyYAML 6.0.3 for accepted mechanical fixture
regeneration: exact accepted manifest matched; 315 robotics pytest cases passed
(40 independent ICD-001 FK targets, 120 independent IK targets with all returned
branches checked, 12 seven-column finite-difference Jacobians, 50 canvas frame
configurations, singular/limit/provenance/malformed/infeasible/continuity tests).
Additional sandbox diagnostics: 1,000 regular/wrist/elbow/combined singular FK/IK
roundtrips with zero failed searches; 1,500 accepted mechanical API frame comparisons
across 100 deterministic states (seed 2901), max component difference 0.
Foundation pytest 60 passed, reference contracts 48 passed, docs manifest passed.
Sandbox Ruff unavailable; BART Python 3.14.4, pip checks and Ruff pending. Owner
verified clean baseline before this increment. No live BART modification, no runtime
or collision evidence. No source/schema/authority changes requested.

ROB-01B next: indexed rail candidate selection, art plan mapping, retracted travel,
continuous path checks, singularity/conditioning policy, geometric collision proxies
and failure evidence. Coordinate Role 05 calibration/payload and Role 06 frame/proxy
alignment. ROB-01C separate runtime candidate requires Master approval before any
motion; MECH-I03 remains open. No physical machine, no actual contact, no execution
records, no dynamics pass, no V-02/03/04/07 closure, no independent merge or Wave C.

## ROB-01B1 — Nominal sampled path feasibility

Increment baseline: owner commit `f704015d5b1f7e31b791e38d077bafcc464b8261`,
verified tree `1d9adc076e08fc00efa2ea8e14dd995ac9b60bfe`. Owner verified
315 robotics tests, 60 foundation tests, 48 contract checks, both approved
Python 3.14.4 environments, mechanical manifest and Ruff before committing.

`path_feasibility.load_canvas` consumes the same verified private kinematics
file and obtains canvas dimensions and world frame from it. `load_review_stroke`
accepts only the exact Wave A ART-01 manifest (SHA-256
`81dd44b452949b9f6e9c53e188c24d61e8a833d191ca3221e6f66dea106ce35a`),
checks the selected plan/source bytes and shared V1 validator, matches preset,
orientation, dimensions and plan ID to the manifest, and preserves the selected
stroke's ordered centered SI points. It is a private fixture adapter, not a
runtime art-plan binding, tool authorization or command handler.

`targets` builds a nominal tool pose with +X toward the surface (-canvas Z),
+Y along canvas X and +Z along -canvas Y. The roll choice is a proposed offline
setting. Positive normal offset is lift. Ordered input vertices and closed
polylines are preserved, without clamping or contact stroke splitting. An
approach and retract at each end use a proposed 0.05 m nominal offset. Every
segment is linearly subdivided with proposed maximum spacing 0.01 m; the first
surface endpoint is labelled contact intent. Labels do not assert actual contact.
Reject invalid points, duplicate consecutive points, nonpositive parameters and
excessive resource requests (4096 total samples, 32 distinct carriage indices).

`assess` uses caller-supplied finite rail indices within authority limits; index
spacing is not a new geometry authority. Each index is evaluated independently,
nearest to the reference carriage first, lower signed coordinate on ties. At
fixed index, greedy reference-nearest IK chooses regular solutions subject to a
proposed 0.15 rad maximum direct adjacent joint displacement. No wrapping across
limits; first sample is an independent IK seed, NOT validated from reference pose.
All tested indices are reported, including partial samples, first failed sample
index and diagnostic reason. The first complete sample sequence is selected; a
failure of the greedy search or finite index grid is NOT proof of infeasibility.
Exact singular samples are rejected; near-singularity conditioning is not bounded.
No exhaustive branch graph, inter-sample joint interpolation guarantee, velocity,
acceleration, time law, swept collision validation, safe initial pose, actual tool
binding or inter-stroke transit. `OFFLINE_SAMPLED_ONLY` is never a motion permit.

B1 uses small-canvas synthetic paths and one accepted closed raster stroke.
Independent ICD-001 mapping tests cover both small-canvas orientations and five
tilts. The 10 cm horizontal test stroke is sampled at five trial rail indices
(-1.30, -0.65, 0, +0.65, +1.30 m). The accepted small landscape vertical raster
stroke contains 35 ordered input points, 143 approach/contact/retract targets
at default settings; all three trial rail indices (-0.65, 0, +0.65 m) solve the
sample sequence. These are nominal sampled IK results, not continuous reach,
clearance, execution or coverage evidence. Tests explicitly exercise unreachable
and singular targets, excessive angular steps, invalid inputs, stale art bytes,
wrong canvas bindings and selection of an alternate index after a failed search.

B2 must consume accepted collision proxies, document exact versus conservative
checks, expose unresolved pairs and propose narrowly scoped intentional interfaces
for Master review. B3 must validate entry/retract/rail travel/inter-stroke paths
before broad coverage. No rail movement is emitted by B1. No new dependency,
shared authority change, dynamic SDF launch or actual execution/deposition record.
MECH-I03 and all runtime gates remain open. Offline sample spacing is NOT the
0.25 mm actual contact gap requirement or a replacement for CDR-001 tolerances.
