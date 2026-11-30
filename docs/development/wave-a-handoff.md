# Wave A — Historical development handoff

**Superseded for current launch instructions by [Wave B handoff](wave-b-handoff.md).** Wave A accepted and integrated; commands below are historical, not to be rerun.

DOC-005 | 2026-11-29 | Master Architecture. Foundation and PLATFORM-001 accepted. Begin only after owner applies DOC-005 to `develop`, runs the checks, pushes and confirms the actual resulting commit. The commit of this patch cannot be known before owner commits it; use the resulting verified hash, not the older foundation hash, as the common starting point.

| Role | Branch | Worktree | Initial milestone |
|---|---|---|---|
| 02 Mechanical Model | `feature/mechanical-model` | `~/Mr_Robot_worktrees/mechanical` | Parametric model and FK/frame mapping; collision/inertial envelopes and geometry hash |
| 04 Artistic Engine | `feature/art-engine` | `~/Mr_Robot_worktrees/art` | Deterministic V1 canvas-space plan, contour/lettering, bounds and pen lifts |
| 07 Personality Engine | `feature/personality` | `~/Mr_Robot_worktrees/personality` | Scripted dialogue/reactions/gestures, persistent canon and fixtures |

Use exact ownership and complete prompts in [work allocation](work-allocation.md) and [role prompts](role-prompts.md). No authority to modify shared contracts, canonical geometry, dependency manifests, docs or other roles' files. Real simulator execution requires the accepted relevant environment. No physical machine will be built. Do not merge independently. Return milestone reports to Master. Other workstreams 03/05/06/08/09/10 remain gated; Role 11 may review/test foundation and prepare integration checks, but not begin cross-system integration or merge without authorization.

## Owner commands (after DOC-005 is applied and committed)

```bash
cd ~/Mr_Robot_ws
source ~/.venvs/mr_robot_develop/bin/activate
python -m pip check
PYTHON="$HOME/.venvs/mr_robot_develop/bin/python" bash scripts/check_foundation.sh
git status --short --branch
git rev-parse HEAD
git push origin develop
git ls-remote origin refs/heads/develop
```

Proceed only if tests pass, tree clean and local/remote commits agree. Check existing branches/worktrees and paths first; if any already exists, inspect instead of recreating or deleting it.

```bash
cd ~/Mr_Robot_ws
git branch -avv
git worktree list
mkdir -p ~/Mr_Robot_worktrees
git worktree add -b feature/mechanical-model ~/Mr_Robot_worktrees/mechanical develop
git worktree add -b feature/art-engine ~/Mr_Robot_worktrees/art develop
git worktree add -b feature/personality ~/Mr_Robot_worktrees/personality develop
git worktree list
for wt in mechanical art personality; do
  git -C "$HOME/Mr_Robot_worktrees/$wt" status --short --branch
  git -C "$HOME/Mr_Robot_worktrees/$wt" rev-parse HEAD
done
```

Provide each role its actual branch, path and verified DOC-005 commit along with its complete prompt; use a snapshot of the correct worktree or explicit files where needed. Each worktree has an independent checkout, not independent Git history. For pure Python tests use the explicit isolated interpreter (no ROS/Blender sourcing); avoid concurrent editable installs of different worktrees into a shared environment. Create per-role isolated environments for package-specific installs, declare dependencies and provide exact commands. No global installs. Retain foundation worktree and historical branch.
