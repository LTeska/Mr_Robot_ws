# Development standards and collaboration

DOC-006 / revision 1.0.0 | Accepted principles; [work allocation](work-allocation.md) defines assigned ownership and foundation gate on CDR acceptance.

## Git and ownership

`~/Mr_Robot_ws` is repository root; no nested Git repo under `src`. `develop` is the reviewed integration baseline; `initial-design` preserves CDR and `main` is for stable verified releases. Modular monorepo; no submodules initially. Owner approves all shared branch merges. Assign feature branches/worktrees by workstream (e.g. `feature/robotics-control`) and explicit owned paths before coding. Read current docs and contracts; do not rely on another conversation's memory. Avoid overlapping edits, interface changes and geometry changes outside assigned ownership. Raise proposed changes to Master Architecture, document rationale, compatibility and downstream impacts. Merge only after tests and integration review. Do not force-push or rewrite shared history without owner authorization.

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

Exact initial package names and ownership are assigned in work-allocation.md. Earlier proposed names include `mr_robot_interfaces`, `mr_robot_bringup`, `mr_robot_control`, `mr_robot_description`, `mr_robot_art`, `mr_robot_materials`, `mr_robot_studio`, `mr_robot_personality`, `mr_robot_production`; orchestration and tool boundaries will be assigned explicitly. Initial interface/bringup scaffold and accepted mechanical, art and personality packages exist; remaining package paths are allocations, not necessarily present yet. Exclude build/install/log, virtual environments, caches, generated renders, bulk episode data and secrets from Git. Configure external bulk storage; do not assume NTFS drives are available. Record licenses and asset IDs.

## Handoff checklist

Every workstream report: baseline commit/branch, scope, changed paths, tests run with actual results, interface version, design assumptions, dependency changes, known limitations/blockers, reproduction instructions, requested decisions and next actions. Master Architecture owns accepted ADRs and contract changes; integration verifies compatibility before merge into develop or release promotion to main. The repo is the source of truth after owner review. Implementation is authorized only per CDR-001 and the work allocation after owner acceptance and foundation review.

## Documentation patch delivery

Deliver large, reviewed documentation milestones as incremental binary-capable Git patches against the owner-provided commit or exact preceding patch tree. Include prerequisite order, suggested commit message and `git apply --check --index` verification. Preserve history and unrelated files; no blind ZIP replacement. DOC-001 updates architecture; DOC-002 adds preliminary mechanical evidence and linked draft ICDs; DOC-003 supplies interface contracts; DOC-004 records conditional CDR, controls implementation baselines and explicit handoffs. A patch containing drafts does not approve them. DOC-005 records platform/foundation acceptance and Wave A authorization. Confirm applied baseline before further changes. See [platform baseline](platform-baseline.md) for approved direct pins and environment separation; [Wave B handoff](wave-b-handoff.md) for exact worktree setup. DOC-006 records accepted Wave A evidence and bounded Wave B authorization. Preserve accepted feature history. Do not share editable installs across worktrees.
