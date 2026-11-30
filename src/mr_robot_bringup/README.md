# Integration bringup boundary

Role 11 owns cross-system launch and integration here. No ROS package or live
launch is provided until the platform is validated and domain packages expose
reviewed interfaces. Pure interchange code is independently discoverable via
root `pyproject.toml`; it does not require colcon, ROS, Gazebo or Blender.

## INT-01B.1 offline regression

From the dedicated approved checkout, run:

```bash
cd ~/Mr_Robot_worktrees/integration
source ~/.venvs/mr_robot_develop/bin/activate
bash scripts/check_regression.sh
```

The wrapper requires the approved shared, mechanical and artistic virtual environments;
no fallback, installation or shared editable install is performed. The runner
checks Python 3.14.4, direct pins, distinct virtual environments, pip integrity,
controlled geometry/seed hashes, the documentation manifest and reference
contracts. Each registered suite in `config/regression-suites.json` is executed
in a fresh process with explicit local import paths and Ruff coverage. Inherited
Python/pytest overrides and automatic third-party pytest plugin loading are
removed. It detects missing, unregistered or multiply registered conventional
pytest files (tracked or nonignored untracked), empty collection, count
regressions, skipped/xfail/xpass/deselected tests and nonzero command exits.

Register new package suites with their reviewed interpreter, import paths, test
root, minimum count and lint paths; do not lower accepted minima without Master
review. Tests must use the repository's conventional `test_*.py` or `*_test.py`
names. A minimum is a count regression guard, not a proof of identical node IDs.
Review Git status and the full terminal output as evidence; a failed preflight
blocks dependent checks. Any nonzero runner status is failure. This increment
covers offline regression and fixture reproducibility; adapters and runtime
verification are separate gates. No Gazebo/Blender launch or V1 acceptance.

The runner regenerates the accepted Wave A mechanical and ART-01F fixtures
using their existing generators in fresh `/tmp` directories outside Git,
then verifies the exact manifest SHA-256 values from WAVE-A-001 and all listed
file hashes (and artistic byte counts). It rejects missing, extra or symlink
files; scratch bundles are removed even after failure. A generator failure
blocks its verifier and fails the overall run. The output records manifest
hashes and counts; these are private synthetic/offline evidence, never actual
contact or execution.

ART-02-DEP-001 qualifies the dedicated `~/.venvs/mr_robot_art` environment.
Artistic pytest, Ruff and fixture generation now use that interpreter; the
shared interpreter still runs reference contracts and independent fixture
verification. The artistic preflight checks the approved prefix, retained
foundation pins, Pillow 13.0.0 and absence of PEP 610 editable installation
metadata. It requires the approved local wheel filename and SHA-256 from
Pillow's `direct_url.json` archive metadata. This corroborates the owner-side
qualification; it does not rehash the original wheel, prove installed file
integrity, or close SEC-ART-001/002. No fallback or installation is performed.
The shared and mechanical environments and ART-01 manifest are unchanged.
ART-02 implementation registration is a separate reviewed increment.

### INT-01C robotics profile (offline only)

The default runner remains for the accepted standalone integration configuration.
`bash scripts/check_regression.sh --robotics` is explicit and requires a clean,
committed, detached combined worktree with the exact accepted ROB-01A–B2 control
subtree. Build that worktree under INT-DEC-P14 using owner-verified component
commits and trees; retain the combined tree identity. Do not merge domain branches.
The profile adds the 477 robotics cases in the shared interpreter, after both
accepted fixture bundles are regenerated and independently verified. It also runs
an independent compatibility check on all 50 proxy inventories, an ordered ART-01
stroke, the documented rejected segment and synthetic intermediate/exhausted sweeps.
Inherited ROB_* overrides are removed; fixture paths come from the runner's scratch
workspace. No executable exemptions, measured contact, dynamic simulation or motion
authorization are provided. COL-DEC-002 remains provisional. Tools corrective
requirements TOOL-CR-001-R1 (effective tool-specific bottom-out) and TOOL-CR-002-R1
(preserve identified recovery obligations across later discontinuities) remain
planning-only until exact corrected source acceptance and authorization.

### INT-01C.2 — Tools offline profile

`bash scripts/check_regression.sh --tools` requires a clean committed detached
checkout of the accepted TOOL-01 component and Role 11 integration changes.
`--robotics --tools` additionally requires the exact accepted B2 control subtree;
no B3 policy or replacement collision assessment is enabled. The Tools profile
registers both package test roots as one 173-test minimum, with the shared
interpreter and exact subtree/artifact identities. The independent checker runs
only after reference contracts, mechanical fixture verification, Tools tests and
Tools Ruff pass. It uses synthetic observations and a private test-local recovery
authorization boundary, not a runtime adapter. Mass verification is arithmetic
against accepted mechanical ledgers and tool geometry; no integrated dynamics or
replacement collision certification is asserted. Material checkpoints restore
only material state; replay requires the ordered observations and recovery actions.
