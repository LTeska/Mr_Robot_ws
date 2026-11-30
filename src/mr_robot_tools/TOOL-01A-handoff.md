# TOOL-01A — offline tool/contact/deposition increment

**Status:** Prepared for owner verification; not Master-accepted. No live
execution, dynamic runtime candidate, or formal V1 acceptance.

- Baseline: `85f903ad0a9d2814da6cafd03f0f29ff253e9c24` (DOC-006).
- Target branch/worktree: `feature/tools-materials`, `~/Mr_Robot_worktrees/tools`.
- Owner reported exact branch, clean baseline, remote develop match, Python
  3.14.4, pip check, 60 foundation tests, 48 reference checks, Ruff and both
  approved hashes before implementation. The supplied archive was independently
  inspected in an isolated copy at the same commit. No access to BART itself.
- Geometry SHA-256: `700c29e31b9155336e60f7488ddb282e731ce1b4c75c16df829ffdab7050ddef`.
- Dynamics seed SHA-256: `85bb63ed8e9a8cb2979558b739ac950926fef056178a11ad34ca7cf586ac74ad`.
- Interchange 1.0.0. Only `src/mr_robot_tools/` and `src/mr_robot_materials/`
  changed. New dependencies: none; existing shared validator and pytest.

## Evidence and traceability

| Obligation | Offline evidence | Not demonstrated |
|---|---|---|
| ICD-004 / TOL-001 / V-02 | Tool binding, calibrated transform, deflection, force/lock/revision checks, inertia validation | Original removable tool geometry, actual calibration, dynamics |
| ICD-003/005 / MAT-001 / V-03/05 | Measured-input-only contact, lift, wrong surface, unexpected collision, boundary and gap fixtures | Actual simulation force, tracking, collisions, intended/executed comparison |
| ICD-005 / MAT-003 / V-05 | Ordered vector deposition, clipped footprint, duplicate replay, checkpoint integrity, prefix+tail | Renderer replay equivalence and final visual tolerance |
| ICD-009 / V-07 | Source sequence/timestamp, discontinuity ingestion, no invented contact, deterministic checkpoint | Real recorder, transport, completeness, synchronization |
| TOL-002 / V-12 | Independent mock revolute and prismatic definitions, no future operations enabled | Future tool control |

Executed in isolated archive copy (not BART): Python 3.13.5, pytest 9.0.2,
jsonschema 4.26.0. 76 combined subsystem tests passed (43 tools including cross-
package fixture; 33 materials); root foundation 60 passed; 22 positive, 21
negative, 5 cross-record/arithmetic reference checks passed; docs manifest
passed. Ruff not installed in this environment; target BART lint and Python
3.14.4 results remain pending. No dependency installation performed.

The combined regression command and explicit BART environment are in README.
No actual contact evidence or marks claimed: all fixtures are synthetic. The
fixture tool definition's geometry reference is deliberately a placeholder.

## Proposed decisions / questions to Master (not architecture approvals)

1. Private offline fixture semantics: 4 ms maximum continuous sample interval,
   1e-9 m pose/plane comparisons, 1e-9 axis-vector comparison, 1e-12 quaternion
   dot comparison; full 6 mm bottom-out rejected for deposition. Require clean
   released end and fresh contact ID after fault, subject to later runtime stop
   and recovery policy. Do not use these offline tolerances as runtime values.
2. Checkpoint payload object `{"events":[...]}` with sorted keys, compact JSON,
   single LF, hash of stored bytes. Empty artwork has no valid last_event_sequence
   in current wire shape. Propose explicit empty-prefix semantics or defer empty
   checkpoint until Master review; do not invent a sentinel.
3. `contact_sample` requires a tool ID and actual pose. Null identity/missing
   pose or simultaneous/extra collision observations cannot be represented
   faithfully by this single-sample shape alone. Future adapter must preserve
   raw evidence, record fault/discontinuity, never substitute nominal pose or
   omit additional collisions. Coordinate with 03/11 before runtime adapters.
4. Geometry-bound surface parameters, timestamps, raw collision partner identity,
   calibration and force are adapter responsibilities. Offline trust does not
   establish authenticity. Private diagnostics are not a shared record kind;
   recorder mapping and stream binding need coordination. No schema edits made.

## Next gate

Owner verifies patch and full target test commands; submit results to Master.
TOOL-01B: design original removable pen/holder geometry and mass/inertia in owned
paths. Use accepted `attachment_face` and `tool_mount`; replace temporary 1.04 kg
payload, do not add to it. Robot-side 1.50 kg coupling belongs to role 02. No
runtime geometry authority is introduced by TOOL-01A. Role 03 must review the
separate runtime configuration, collision pair policy and telemetry. Damping,
preload, actual normal force/deflection, tracking and sample spacing require
approved Gazebo trials. Never dynamically launch the accepted offline SDF.
Do not independently merge or authorize Wave C. Formal V1 remains open.
