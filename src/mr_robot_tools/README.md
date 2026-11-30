# Tools — TOOL-01A / R1 / R2 offline increments

Baseline DOC-006 (`85f903ad0a9d2814da6cafd03f0f29ff253e9c24`), interchange 1.0.0.
This package is a **synthetic offline fixture**, not an approved runtime tool or
calibration procedure. No simulator, planned strokes, ROS, Blender or new
third-party dependency. See `TOOL-01A-handoff.md` for historical evidence and `TOOL-01A-R1-handoff.md`
for the first corrective increment; see `TOOL-01A-R2-handoff.md` for R2.

## API and boundaries

- `validate_definition(validator, definition)` validates shared tool records and
  physical inertia invariants. Generic revolute/prismatic joint definitions are
  permitted by this function; the preinstalled pen evaluator does not operate
  future grippers or tool exchanges. Fixture geometry artifact references are
  placeholders, never approved asset bindings.
- `PenCalibration` binds tool ID/revision, mount ID, calibration revision and an
  explicitly supplied unloaded `tool_mount -> tool_tip` calibrated transform.
  It is trusted input to this offline test, not measured or authenticated here.
- `actual_mount_tcp(calibration, deflection_m)` retracts the calibrated tip along
  its local +X by measured compression. No inferred force, planned compression,
  or TCP from appearance. The 0.220 m unloaded nominal offset is checked against
  the definition. Its nominal rotation must map nib +X to mount +X within
  the approved offline 1e-9 axis-vector comparison. Roll about that axis is
  not restricted by this check. A calibrated transform may differ from nominal.
- `ContactEvaluator.classify(...)` consumes an already synchronized tool state,
  explicit measured world mount/canvas/tip transforms and independent collision
  observations (surface ID, nib-only flag, outward world normal, force). The
  caller owns capture/synchronization and collision enumeration. The API models
  one relevant collision observation per sample; simultaneous collisions must
  be resolved by a future adapter that faults non-nib contacts rather than
  dropping them. The evaluator checks the tool binding, lock, calibration,
  compression, consistency of measured TCP, surface-local UV and signed face
  distance, alignment and force. Output is a validated ICD-005 `contact_sample`.
  A known unintended/wrong-surface contact preserves measured pose and surface
  identity but has `contact_valid=false` and a diagnostic. End never deposits;
  this fixture requires a released intent and no measured contact on end.
  `contact_valid` is not a motion authorization.

`force_N` is measured normal force magnitude, not a spring estimate. Trial
limits: 6 mm travel (full compression treated as bottom-out for deposition),
0.2–1.0 N steady band, 2° axis/normal alignment. R1 intersects the fixed trial
limits with any declared `force_band_N` (inclusive), and a declared
`pen_compliance` prismatic joint's lower position and absolute velocity limit.
R2 excludes the effective mechanical compression stop from valid deposition:
`0 <= delta < min(0.006, declared_upper)` when a joint is declared, otherwise
`0 <= delta < 0.006`. The declared lower bound is still inclusive. A declared joint requires exactly one matching joint measurement
whose position equals measured axial deflection. The legacy no-joint fixture
requires an empty joint list and separate axial deflection. Undeclared or
inconsistent joints cannot deposit. Definitions are copied into the evaluator
binding so later caller mutation cannot loosen those limits. Generic articulated
wire validation remains independent of pen operation. The ideal spring seed remains
200 N/m; no runtime damping or preload assumption. Private offline numerical
pose/face checks use 1e-9 m and 1e-9 axis-vector difference (quaternion dot check
1e-12); they are fixture consistency checks only, not runtime tolerances.
`normal_world` must point outward from the designated canvas; measured nib +X
must point into the face. Geometry hash is checked against the controlled file.
Surface dimensions and poses are supplied by the fixture; no new frame or
geometry authority is created.

If an observation is malformed, missing actual pose or has null tool identity,
there is no legal contact record with the required fields. Raise `ContractError`,
preserve the raw observation and tool state in the calling adapter and emit a
fault/discontinuity instead; never insert nominal pose or a fabricated tool ID.
No adapter exists yet. The schema has no direct collision-body list or unknown
tool identity field, so the actual raw collision source must be retained by
03/recorder. Stale or missing metadata never permits deposition.

## Reproduce on BART

```bash
cd ~/Mr_Robot_worktrees/tools
source ~/.venvs/mr_robot_develop/bin/activate
export PYTHONPATH="$PWD/src/mr_robot_tools:$PWD/src/mr_robot_materials:$PWD/src/mr_robot_interfaces"
python -m pytest -q src/mr_robot_tools/tests src/mr_robot_materials/tests
python -m ruff check src/mr_robot_tools src/mr_robot_materials
```

No editable installs, PyYAML or shared configuration changes. Explicit test
paths are required because root pytest discovers foundation only. The combined
suite includes a cross-package synthetic contact-to-checkpoint test.

## TOOL-01B offline removable pen candidate

See [TOOL-01B handoff](TOOL-01B-handoff.md) for exact geometry, mass ledger,
ROB-I04 contact policy and downstream coordination. The private geometry and
interchange definition artifacts in `geometry/` are verified by
`mr_robot_tools.pen_candidate.load_candidate(validator, repo_root)`; the
returned calibration is nominal only. `plane_clearance(delta, angle_deg)`
provides analytic infinite-plane evidence, and `eligible_nib_pair(...)` is a
synthetic pair/point eligibility screen only, not a runtime contact adapter or
collision exemption. All current R2 limits and fault handling apply.
