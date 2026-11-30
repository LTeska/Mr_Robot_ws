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
