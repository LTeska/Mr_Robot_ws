# Wave B — Authorized development handoff

DOC-006 | 2026-11-29 | Master Architecture. [Wave A acceptance](reports/WAVE-A-001.md) complete; integrated `develop` at `a7c1667b29b514d89baef73e3eb97f11ac5c343e` before this patch. Authorization takes effect only after owner applies, verifies, commits and pushes DOC-006, supplies actual resulting hash and creates clean worktrees at that hash. No self-referential commit hash. No Wave C authorization.

| Role | Branch | Worktree under ~/Mr_Robot_worktrees | First milestone |
|---|---|---|---|
| 03 | feature/robotics-control | robotics | ROB-01: offline feasibility, reviewed runtime candidate, bounded motion |
| 05 | feature/tools-materials | tools | TOOL-01: pen, calibration, contact and deposition |
| 06 | feature/studio-design | studio | STUDIO-01: frame-aligned studio and visual assets |
| 04 | feature/art-engine-02 | art-02 | ART-02A–D: general image ingestion, processing, metrics |
| 11 | feature/integration | integration | INT-01: unified regression and adapter evidence |

New ART-02 branch intentionally preserves accepted ART-01 branch/worktree. Role 02/07 standby; scoped support only on explicit Master authorization with baseline and branch specified. No independent merges. Role 01 dormant unless platform issue. See [ownership](work-allocation.md) and [complete prompts](role-prompts.md).

## Boundaries and sequence

- ROB-01: start offline FK/IK/Jacobian, branch continuity, singularity, reach, rail and infeasible fixtures. Use accepted mechanical APIs and art plans; independently test mapping. Develop a separate runtime model in owned paths, propose trial effort/velocity bounds, collision-pair policy, validated initial configuration, payload strategy, controller and stop/fault behavior. Submit these to Master before dynamic launch. Do not launch the offline MECH-01 SDF. Once reviewed, bounded Gazebo trials on approved platform, small strokes first, actual timestamped motion/telemetry and record gaps, then reach/masterwork evidence; no perimeter assistance. MECH-I03 remains open until measured evidence accepted. No new runtime dependency without approval.
- TOOL-01: own removable tool geometry, mass/inertia, attachment state, calibration/compliance and actual contact/material records. Coordinate robot-side coupling and replacement of temporary 1.04 kg payload with 02/03. Pure synthetic contact/deposition tests first; never synthesize executed marks from intent or interpolate across lift/gap/fault. Trial values per controlled PDR-007, actual force/damping and runtime validation after reviewed runtime config. Report ICD-004/005 compatibility and evidence.
- STUDIO-01: low-poly blockout, dimensions and station/camera manifest, original or cleared assets, explicit mesh-to-frame transforms and collision envelope correspondence. Warm traditional homely style; recognizable original robot, wig, passive storage/gallery, straight rail and adjustable canvas. No chair, loop, notepad or source image mapped on canvas. No geometry authority changes. Preserve future space; coordinate camera/lighting interfaces for Wave C without authorizing 08. Verify native asset compatibility; no claim live alignment until measured.
- ART-02A–D: PNG/JPEG ingestion (decoder dependency request before installing), explicit deterministic orientation/color/alpha handling and resource/error limits; grayscale conversion and configurable thresholding; deterministic bounded contour simplification preserving valid topology/strokes; workload/complexity metrics (not feasibility guarantees). Retain ART-01 fixtures and semantics; no Level 4, no actual contact or artwork claims. ART-02E actual tool binding and F intended/executed comparison remain gated pending 03/05 interfaces and Master approval.
- INT-01: common runner covers root foundation and all package tests using explicit separate interpreters, Ruff, dependency checks, contract checks, geometry/hash/provenance, reproducible fixtures and actionable failure reports. Do not change domain behavior or root discovery in a way that silently omits tests. Coordinate mock adapters and common record validation with domains; report shared schema/transport changes to Master. Integrated dynamic launch only after runtime gate; full episode integration and V1 release remain gated.

## Common inputs

Geometry and seed hashes and accepted commits in [WAVE-A-001](reports/WAVE-A-001.md). Mechanical fixture generator and ART-01 bundle generator below; generate outside Git with fresh output directories. Personality synthetic fixtures live in `src/mr_robot_personality/fixtures/`; review API requires complete staged snapshot. Mock gesture `acknowledge` not approved trajectory. Every consumer verifies hashes, SI frames, ordered points and actual source timestamps. Fixture IDs are not runtime bindings.

## Owner verification (run before and after DOC-006 commit as appropriate)

```bash
cd ~/Mr_Robot_ws
SHARED="$HOME/.venvs/mr_robot_develop/bin/python"
MECH="$HOME/.venvs/mr_robot_mechanical/bin/python"
"$SHARED" -m pip check
"$MECH" -m pip check
PYTHON="$SHARED" bash scripts/check_foundation.sh
PYTHONPATH="$PWD/src/mr_robot_art:$PWD/src/mr_robot_personality:$PWD/src/mr_robot_interfaces" \
  "$SHARED" -m pytest -q src/mr_robot_art/tests src/mr_robot_personality/tests
"$SHARED" -m ruff check src/mr_robot_art src/mr_robot_personality
PYTHONPATH="$PWD/src/mr_robot_description" "$MECH" -m pytest -q src/mr_robot_description/tests
"$MECH" -m ruff check src/mr_robot_description
```

Expected 60 + 396 + 270 pytest, 48 reference checks, no lint/dependency failures. Abort on failure. Reproduce fixtures (fresh temp root):

```bash
cd ~/Mr_Robot_ws
OUT="$(mktemp -d)"
PYTHONPATH="$PWD/src/mr_robot_description" "$HOME/.venvs/mr_robot_mechanical/bin/python" \
  src/mr_robot_description/scripts/generate_review_fixtures.py --output "$OUT/mech"
(cd "$OUT/mech" && sha256sum -c --quiet SHA256SUMS && sha256sum SHA256SUMS)
PYTHONPATH="$PWD/src/mr_robot_art:$PWD/src/mr_robot_interfaces" "$HOME/.venvs/mr_robot_develop/bin/python" \
  -m mr_robot_art.handoff --repo-root "$PWD" --output "$OUT/art"
sha256sum "$OUT/art/manifest.json"
```

Compare manifests against exact hashes in acceptance report. Neither fixture is a runtime world or executed artwork.

## Worktree creation (only after owner confirms DOC-006 commit and remote)

```bash
(
set -euo pipefail
cd ~/Mr_Robot_ws
test "$(git branch --show-current)" = develop
test -z "$(git status --porcelain)"
BASE="$(git rev-parse HEAD)"
test "$(git log -1 --format=%s)" = 'docs: accept Wave A and authorize Wave B (DOC-006)'
test "$(git ls-remote origin refs/heads/develop | cut -f1)" = "$BASE"
git branch -avv
git worktree list
mkdir -p ~/Mr_Robot_worktrees
for pair in robotics-control:robotics tools-materials:tools studio-design:studio art-engine-02:art-02 integration:integration; do
  branch="feature/${pair%%:*}"
  path="$HOME/Mr_Robot_worktrees/${pair#*:}"
  test ! -e "$path"
  if git show-ref --verify --quiet "refs/heads/$branch"; then echo "Branch exists: $branch" >&2; exit 1; fi
done
for pair in robotics-control:robotics tools-materials:tools studio-design:studio art-engine-02:art-02 integration:integration; do
  branch="feature/${pair%%:*}"
  path="$HOME/Mr_Robot_worktrees/${pair#*:}"
  git worktree add -b "$branch" "$path" "$BASE"
  test "$(git -C "$path" rev-parse HEAD)" = "$BASE"
  test -z "$(git -C "$path" status --porcelain)"
done
git worktree list
printf 'Wave B baseline: %s\n' "$BASE"
)
```

If any path/branch already exists, stop and inspect; never delete or overwrite it. Preserve Wave A worktrees and integration branch. Supply each role exact baseline, worktree snapshot and complete prompt. Use shared environment for approved pure Python tests, mechanical environment only for its approved dependencies; no editable installs shared between worktrees. ROS and Blender remain separate. Ask for approval before new dependencies or live runtime configuration. Wave B exit: reviewed technical handoffs, accepted runtime/model/contact/studio evidence with explicit limitations, ART-02A–D and INT-01 regression evidence, controlled merges and integrated target verification; Master determines whether Wave C is unblocked. No formal V1 release pass inferred.
