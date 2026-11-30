# Work allocation and integration sequence

DOC-006 / revision 1.0.0. CDR and foundation accepted; see current authorization below. Read [CDR](CDR-001.md), [development standards](development-standards.md) and [role prompts](role-prompts.md).

## Branch and file ownership

`initial-design` preserves CDR-001; `develop` is the owner-reviewed integration branch; `main` is for stable verified releases. Wave A was integrated at `a7c1667b29b514d89baef73e3eb97f11ac5c343e` and verified locally/remotely. Create Wave B worktrees from the verified DOC-006 commit on develop; preserve Wave A branches and worktrees. No force-push, nested repositories or submodules. Individual branches and paths below are assigned design choices; ownership follows exact paths, not a broad subsystem name. Tests and configs specific to a package belong within its package unless noted. No role edits `docs/` without Master-approved patch; role 00 alone controls docs. No package may duplicate geometry or schemas as an independent authority. Reference docs are canonical; generated/cached copies must have revision/hash and be validated.

| Role | Branch | Exclusive write scope | Primary contracts |
|---|---|---|---|
| 00 Master Architecture | develop / approved docs branch | `docs/` | all |
| 01 Platform Setup | none initially | environment only; report to Master | V-01 |
| 02 Mechanical Model | feature/mechanical-model | `design/`, `src/mr_robot_description/` | 001, 004, 006 |
| 03 Robotics & Control | feature/robotics-control | `src/mr_robot_control/`, `src/mr_robot_recording/` | 001, 002, 004, 006, 009 |
| 04 Artistic Engine | feature/art-engine (accepted); feature/art-engine-02 | `src/mr_robot_art/` | 001, 003 |
| 05 Tools & Materials | feature/tools-materials | `src/mr_robot_tools/`, `src/mr_robot_materials/` | 003, 004, 005, 009 |
| 06 Studio & Visual Design | feature/studio-design | `src/mr_robot_studio/`, `assets/studio/`, `assets/robot/`, `assets/tools/` | 001, 006, 009, 010 |
| 07 Personality Engine | feature/personality | `src/mr_robot_personality/` | 007, 011 |
| 08 Rendering Engine | feature/rendering | `src/mr_robot_rendering/` | 001, 005, 006, 009, 010 |
| 09 Production Engine | feature/production | `src/mr_robot_production/`, `assets/audio/` | 007, 009, 010, 012 |
| 10 Episode Orchestration | feature/orchestration | `src/mr_robot_orchestration/`, `episodes/` | 002, 003, 007, 008, 009, 010, 012 |
| 11 Integration & Verification | feature/foundation then feature/integration | root scaffold/dependency files, `src/mr_robot_interfaces/`, `src/mr_robot_bringup/`, `config/`, `scripts/`, `tests/` (shared/cross-domain) | all |

Scope changes need explicit approval. Robot description and collision proxies belong to 02; visual meshes/materials belong to 06, which consumes 02's transforms and envelopes. Studio nominal layout/station/camera manifest belongs to 06; physical cradle/track/tool mounting geometry belongs to 02. 05 owns attachment state, compliance/contact validity and material records; 03 owns actual motion and pose/telemetry capture, and the recorder transport/manifest assembler consumes authoritative streams, never rewrites them. 10 owns stage lifecycle and requests manifest generation, not the record content. 09 owns EDL and export/QA packaging; 08 owns Blender replay and rendered frame jobs. 07 owns canon and event content; 10 orchestrates validated gestures via 03. Integration owns shared runtime validators/adapters for portable interchange, not domain behavior. Application ROS messages/transport wrappers are coordinated via 11; domain-specific adapter implementation stays with the domain. Do not assume a pure Python component must be a ROS package; use installable/testable independent modules with explicit adapters. Keep private dependency manifests in each package; role 11 owns workspace-level dependency resolution/CI. Asset authors supply provenance alongside assets. No external assets without authorization.

## Foundation deliverable — complete

Role 11 foundation is accepted; see [FND-01/FND-02](reports/FND-01-FND-02.md). Direct dependencies approved in [platform baseline](platform-baseline.md). Shared validator is initial only; runtime semantic checks remain work. Root pytest/packaging discovers foundation tests/interfaces only; each package owns its tests and manifests; Role 11 coordinates later common registration. No empty placeholder packages required.

## Development sequence and current gate

| Wave | Roles | Status / exit criteria |
|---|---|---|
| Foundation | 01, 11 | Accepted / closed |
| A | 02, 04, 07 | Accepted, merged and pushed; [evidence](reports/WAVE-A-001.md) |
| B | 03, 05, 06, 04 (ART-02A–D), 11 (INT-01) | Conditional authorization after DOC-006 verification, commit and push; [bounded milestones and gates](wave-b-handoff.md) |
| C | 08, 09, 10 | Pending Master authorization; replay/render, edit/export and lifecycle/recovery; synthetic records may unblock early authorized tasks |
| Integration | 11 with all roles | Pending; same geometry and contract, small art and non-art episode, faults/recovery |
| Release | 00, 11 | Pending; full V1 verification, production benchmark, QA, provenance and human review |

Waves are authorization and dependency gates, not rigid staffing schedules. Master may explicitly authorize earlier independent work. No merges without reviewed handoff; owner integrates in dependency order, running common and package tests against the merged state. Role 11 INT-01 may develop common regression and mock integration infrastructure; dynamic integrated launch remains gated. Roles 02/07 standby; no additional feature work without explicit authorization. See [Wave B handoff](wave-b-handoff.md) for exact branches, paths and commands.

## Handoff template

Role and branch/worktree; baseline commit and contract/geometry revision; changed paths and commits; delivered capabilities and non-goals; dependencies and provenance; exact commands/environment and actual test results; output/evidence locations; known limitations, open defects and requested decisions; downstream fixture or API; next tasks. Do not claim runtime acceptance based on mocks or reference fixture tests. Re-test after relevant upstream revisions. Explicitly label any technical failure and do not present it as artistic imperfection.
