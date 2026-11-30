# Integration bringup boundary

Role 11 owns cross-system launch and integration here. No ROS package or live
launch is provided until the platform is validated and domain packages expose
reviewed interfaces. Pure interchange code is independently discoverable via
root `pyproject.toml`; it does not require colcon, ROS, Gazebo or Blender.

## INT-01A offline regression

From the dedicated approved checkout, run:

```bash
cd ~/Mr_Robot_worktrees/integration
source ~/.venvs/mr_robot_develop/bin/activate
bash scripts/check_regression.sh
```

The wrapper uses only the approved shared and mechanical virtual environments;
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
covers offline regression only; fixture regeneration, adapters and runtime
verification are separate gates. No Gazebo/Blender launch or V1 acceptance.
