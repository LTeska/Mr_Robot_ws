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
`bash scripts/check_regression.sh --robotics --tools --mechanical-policy-inputs DIR`
requires a clean committed detached combined worktree with exact accepted
ROB-01B3.5 consolidated and TOOL-01 subtrees.
Build under INT-DEC-P14 using owner-verified component commits and trees; retain
combined tree identity. Do not merge domain branches. The 1464 cumulative robotics
cases run once, after reference contracts, both fixture verifications, Tools
regression and Tools compatibility pass. The accepted tool artifact directory is
supplied by the runner; inherited ROB_* overrides are removed. The checker
retains the original 15,760 pair inventory and diagnostic sweep and checks the
replacement 18,370 logical pairs, raw retained classifications, supplemental
witnesses, modeled TCP and compression sweep. No executable interface allowances,
measured contact or runtime authorization are provided.
DIR must be outside the checkout and contain the exact Role 02 recommendation,
binding JSON and independent Role 11 COL-I02 signed-gap reference, plus the
original partial and consolidated B3.5 review ZIPs. The runner
checks all five hashes, copies verified bytes into a fresh scratch directory,
strips inherited ROB_* paths, and rechecks staged bytes before and after robotics.
The checker independently verifies exact binding, 21 review-only families, 930
instances, original results, signed gaps, and fixed-fixture affine diagnostics.
R1 adds independent source/nominal region and signed residual verification.
All representation results remain review-only. B3.3T adds independent exact local
mating checks over 74 cases (73 historical-shaped cases plus the supplemental
miniature landscape 90-degree sweep). The committed Role 11 reference binds
complete original/review hashes, not executable permissions or exact world
topology. Original archive comparison remains a separate evidence obligation.
B3.4 adds independent mass-property checks over 1400 unique states, with separately
bound full historical (1000) and preparation (1000) record digests and 600
shared comparisons. Checks include all 15 entries (185.84 kg), independent
source FK, component moments, aggregate inertia and fixed-robot compression laws.
B3.5 adds independent exact point geometry and live full diagnostic replay
against both original partial and consolidated archives: 188 historical points,
four sweeps, six planned transitions and 12 planned endpoints. All 71,516
historical and 2,268 planned assessments, and all 198 rejections, are preserved.
R1/R2 are supplementary evidence; no R3 or ART-02 source is included.
Native dynamics remain excluded. Arithmetic comparisons confer no collision
permission or dynamic authority.

### INT-01C.2 — Tools offline profile

`bash scripts/check_regression.sh --tools` requires a clean committed detached
checkout of the accepted TOOL-01 component and Role 11 integration changes.
`--robotics --tools --mechanical-policy-inputs DIR` additionally enables the
exact accepted consolidated B3.5 control subtree;
no executable collision allowances are enabled. The Tools profile
registers both package test roots as one 173-test minimum, with the shared
interpreter and exact subtree/artifact identities. The independent checker runs
only after reference contracts, mechanical fixture verification, Tools tests and
Tools Ruff pass. It uses synthetic observations and a private test-local recovery
authorization boundary, not a runtime adapter. Mass verification is arithmetic
against accepted mechanical ledgers and tool geometry; no integrated dynamics or
replacement collision certification is asserted. Material checkpoints restore
only material state; replay requires the ordered observations and recovery actions.

### INT-01C.9 — ART-02 controlled offline profile

Use `scripts/check_regression.sh --robotics --tools --mechanical-policy-inputs DIR --art02`
only in the exact detached combined composition. The standalone integration
checkout continues to register ART-01. The explicit profile replaces (does not
add a second copy of) the artistic suite with the exact 1,093 accepted identities.
The qualified Python 3.14.4 artistic interpreter, recorded installed inventory,
PEP 610 metadata and original approved Pillow 13.0.0 wheel bytes must match.
No install or fallback is performed. Both fixture generators run in separate
scratch directories, preserving the 48 ART-01 and 127 ART-02 files and their
original manifest metadata. Only ART-01 fixtures feed inherited robotics checks.
ART-02 evidence is synthetic planned geometry only. SEC-ART-001/002 remain open;
no external acquisition, audience input, network-facing decoding, production
security clearance, execution, ART-02E/F or R3 migration is authorized.
