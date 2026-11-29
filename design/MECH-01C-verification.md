# MECH-01C — Offline kinematic reference

Branch `feature/mechanical-model`; owner-confirmed starting commit `9d6fb82620a9b721fc8542ab910d08423646f1b8`, descended from approved DOC-005 `a75ab390bab622e88eb7ee60ede38345c8386263`. Interchange 1.0.0. Sandbox reconstruction from exact baseline archive plus checksum-verified MECH-01B patch, not a live clone or the original Git commit object. MECH-01C modifies only `design/` and `src/mr_robot_description/`.

## Results

- Sandbox Python 3.13.5, PyYAML 6.0.3, pytest 9.0.2, jsonschema 4.26.0. No new packages installed in sandbox or on BART by this role.
- Package-local pytest: 102 passed in 0.36 s. 289 independent arm-pose comparisons (9 fixed, 12 joint endpoints, 12 signed quarter-turn, 256 seeded random; seed 101), 14 non-world frames each. All 50 canvas configurations (5 presets x 2 orientations x 5 angles) compare center, basis, four corners, outward lift. The tests additionally cover hash mismatch, absent file, invalid limits and inputs, frame tree errors, nominal TCP and wig attachment. These samples are not swept-volume or reach tests.
- Master-approved offline numerical threshold 1e-12 for position in metres and dimensionless rotation elements, relative tolerance zero (`pytest.approx(abs=EPS, rel=0)`). The norm is the maximum absolute component difference for each translation vector and rotation matrix (entrywise maximum, not the induced matrix infinity norm). This is an analytical equivalence criterion, not runtime motion/contact/collision accuracy.
- Foundation regression in sandbox: 60 tests pass; 22 positive records, 21 negative mutations and 5 cross-record/arithmetic checks pass. Documentation manifest passes. Ruff unavailable in sandbox; owner-side Ruff still required. See target evidence below.
- During development, subtracting world-coordinate endpoints yielded a slightly asymmetric binary-float range and rejected the exact -1.3 m endpoint. Fixed by deriving signed bounds from half the approved usable travel; regression covers both exact limits and just-outside inputs.

## Interfaces and decisions

- `load_geometry(path)` hashes the stored bytes before loading and only supports the approved MR-01 revision/hash. Geometry values are sourced from YAML; the ICD-001 study basis and height-law coefficients are explicit controlled formula constants. No schema or geometry authority changes.
- `arm_edges(g,s,q)` and `world_poses(edges)` implement active parent-child transforms and ordered tree composition. `canvas(g,preset,orientation,tilt_rad)` yields a configured frame and dimensions. The ICD frame `canvas` is attached under the study-aligned `rail_base`, independent of carriage translation. Matrix outputs are internal, not interchange records; quaternion serialization and timestamps are deferred to integration. Internal IDs follow MECH-01B, with `holder_end` and `nominal_tool_tip` additions. `wig_reference` names the proxy center, not the mount surface. Master approved the naming approach in principle; the full frame table and semantics require final downstream review. No authoritative actual `tool_tip` is published; role 05/03 owns measured calibrated TCP and execution.
- Independent reference is test-only and uses ICD-001 closed-form positions and principal-axis matrices, not the production Rodrigues implementation. No historical academic tools imported. The production API is offline, not a motion command or limit/safety certification.
- MECH-DEP-001: Master approved PyYAML==6.0.3 in `~/.venvs/mr_robot_mechanical`; pytest==9.0.2 and ruff==0.11.13 retained. No root dependencies or editable install. This is a direct-pin list, not a transitive lock.

## Remaining gates / handoff

V-02 and V-12 open. MECH-I01 miniature clip overlap, MECH-I02 wrist mass split and MECH-I03 effort limits remain open. No collision geometry export, virtual inertia generation, URDF/SDF, ROS package, simulator execution, actual tool calibration, reachability, station approach, mesh or Blender consistency verified. No frame_sample stream manufactured. Next: finish BART verification and frame-ID review; proceed to offline parametric description with independent generated-model FK tests, then reviewed collision/inertial modeling. Request Master disposition of the three issues before affected integration. Do not merge independently.

## Target evidence — initial BART run, before lint correction

Owner-provided terminal output (2026-11-29): branch and parent commit guards, staged original patch integrity/reverse check, allowed-path guard, geometry hash, documentation manifest and Python version guards passed. Shared and mechanical interpreters both Python 3.14.4. Mechanical pytest collected 102 and passed 102 in 0.30 s (sandbox 0.36 s); same test suite, including 289 independent arm comparisons and 50 canvas configurations. `pip check`: no broken requirements. Observed `pip freeze`:

```text
iniconfig==2.3.1
packaging==26.4
pluggy==1.7.0
Pygments==2.21.0
pytest==9.0.2
PyYAML==6.0.3
ruff==0.11.13
```

Ruff failed with one E741 finding at `kinematics.py:19` (identity matrix constant `I`). The fail-fast script did not reach the foundation regression or final verification marker. MECH-01C-FIX-001 renames the constant and its two references to `IDENTITY_ROTATION` without altering values or equations; updates dependency/tolerance approval records and test comment. No shared configuration or pins changed. Corrected target results must be appended after successful rerun before commit. No live simulator validation claimed.

## Target evidence — corrected BART run

Verification timestamp: 2026-11-29T18:14:28-05:00

All commands below completed successfully.

```text
===== MECHANICAL REGRESSION =====
........................................................................ [ 70%]
..............................                                           [100%]
102 passed in 0.30s
===== MECHANICAL LINT =====
All checks passed!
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
