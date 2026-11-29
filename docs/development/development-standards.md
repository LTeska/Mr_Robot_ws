# Development standards and collaboration

Revision 0.1.0 | Accepted principles; specific CI and branch names provisional.

## Git and ownership

`~/Mr_Robot_ws` is repository root; no nested Git repo under `src`. `main` is reviewed integration baseline. Assign feature branches/worktrees by workstream (e.g. `feature/robotics-control`) and explicit owned paths before coding. Read current docs and contracts; do not rely on another conversation's memory. Avoid overlapping edits, interface changes and geometry changes outside assigned ownership. Raise proposed changes to Master Architecture, document rationale, compatibility and downstream impacts. Merge only after tests and integration review. Do not force-push or rewrite shared history without owner authorization.

## Coding and testing

Python: Ruff, public API type hints, explicit errors, testable pure domain logic. C++: clang-format, explicit interfaces and tests; language standard and compiler settings TBD. Use configuration, not scattered constants; no unversioned geometry duplicates. Markdown for docs; use structured logging, explicit status and recoverable failures. Pin dependencies, record versions, configs and random seeds where relevant. No secrets in source or logs. Tests: unit, interface/fixture, integration and regression, including failure paths; use pytest and ROS tooling as applicable. Numeric tolerances require approval and rationale. Test independent components using mocks without launching full simulation. No claiming tests passed when not executed.

## Planned repository layout

```
Mr_Robot_ws/
  docs/                # current documentation package
  design/              # parametric robot, rail, tools, workstations
  src/                 # ROS packages and independent domain components
  config/              # versioned settings and presets
  assets/              # cleared source assets and manifests
  episodes/            # small configuration/source references
  scripts/             # repeatable operator/developer tooling
  tests/               # cross-subsystem tests and fixtures
```

Exact package names and ownership TBD. Earlier proposed names include `mr_robot_interfaces`, `mr_robot_bringup`, `mr_robot_control`, `mr_robot_description`, `mr_robot_art`, `mr_robot_materials`, `mr_robot_studio`, `mr_robot_personality`, `mr_robot_production`; orchestration and tool boundaries will be assigned explicitly. Source paths are proposals, not created by this document set. Exclude build/install/log, virtual environments, caches, generated renders, bulk episode data and secrets from Git. Configure external bulk storage; do not assume NTFS drives are available. Record licenses and asset IDs.

## Handoff checklist

Every workstream report: baseline commit/branch, scope, changed paths, tests run with actual results, interface version, design assumptions, dependency changes, known limitations/blockers, reproduction instructions, requested decisions and next actions. Master Architecture owns accepted ADRs and contract changes; integration verifies compatibility before main merge. The repo is the source of truth after owner review. No parallel implementation is implicitly authorized by this document.

## Documentation patch delivery

Deliver large, reviewed documentation milestones as incremental binary-capable Git patches against the owner-provided commit or exact preceding patch tree. Include prerequisite order, suggested commit message and `git apply --check --index` verification. Preserve history and unrelated files; no blind ZIP replacement. DOC-001 updates architecture; DOC-002 adds preliminary mechanical evidence and linked draft ICDs; DOC-003 freezes approved interfaces; DOC-004 records CDR and explicit handoffs. A patch containing drafts does not approve them. Confirm applied baseline before further changes.
