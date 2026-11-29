# Work allocation and integration sequence

DOC-004 / revision 0.9.0. Effective after owner accepts and commits DOC-004. Read [CDR](CDR-001.md), [development standards](development-standards.md) and [role prompts](role-prompts.md).

## Branch and file ownership

`initial-design` is the supplied branch. Keep it intact until owner review. After committing DOC-004, use that commit as the design baseline. Role 11 establishes a reviewed foundation on `feature/foundation`, then owner merges that into the chosen integration branch (ultimately `main` per ADR-011). Create worktrees for roles from the same reviewed foundation commit. Do not assume main already contains the documentation or force-push. Individual branches and paths below are assigned design choices; ownership follows exact paths, not a broad subsystem name. Tests and configs specific to a package belong within its package unless noted. No role edits `docs/` without Master-approved patch; role 00 alone controls docs. No package may duplicate geometry or schemas as an independent authority. Reference docs are canonical; generated/cached copies must have revision/hash and be validated.

| Role | Branch | Exclusive write scope | Primary contracts |
|---|---|---|---|
| 00 Master Architecture | initial-design / approved docs branch | `docs/` | all |
| 01 Platform Setup | none initially | environment only; report to Master | V-01 |
| 02 Mechanical Model | feature/mechanical-model | `design/`, `src/mr_robot_description/` | 001, 004, 006 |
| 03 Robotics & Control | feature/robotics-control | `src/mr_robot_control/`, `src/mr_robot_recording/` | 001, 002, 004, 006, 009 |
| 04 Artistic Engine | feature/art-engine | `src/mr_robot_art/` | 001, 003 |
| 05 Tools & Materials | feature/tools-materials | `src/mr_robot_tools/`, `src/mr_robot_materials/` | 003, 004, 005, 009 |
| 06 Studio & Visual Design | feature/studio-design | `src/mr_robot_studio/`, `assets/studio/`, `assets/robot/`, `assets/tools/` | 001, 006, 009, 010 |
| 07 Personality Engine | feature/personality | `src/mr_robot_personality/` | 007, 011 |
| 08 Rendering Engine | feature/rendering | `src/mr_robot_rendering/` | 001, 005, 006, 009, 010 |
| 09 Production Engine | feature/production | `src/mr_robot_production/`, `assets/audio/` | 007, 009, 010, 012 |
| 10 Episode Orchestration | feature/orchestration | `src/mr_robot_orchestration/`, `episodes/` | 002, 003, 007, 008, 009, 010, 012 |
| 11 Integration & Verification | feature/foundation then feature/integration | root scaffold/dependency files, `src/mr_robot_interfaces/`, `src/mr_robot_bringup/`, `config/`, `scripts/`, `tests/` (shared/cross-domain) | all |

Scope changes need explicit approval. Robot description and collision proxies belong to 02; visual meshes/materials belong to 06, which consumes 02's transforms and envelopes. Studio nominal layout/station/camera manifest belongs to 06; physical cradle/track/tool mounting geometry belongs to 02. 05 owns attachment state, compliance/contact validity and material records; 03 owns actual motion and pose/telemetry capture, and the recorder transport/manifest assembler consumes authoritative streams, never rewrites them. 10 owns stage lifecycle and requests manifest generation, not the record content. 09 owns EDL and export/QA packaging; 08 owns Blender replay and rendered frame jobs. 07 owns canon and event content; 10 orchestrates validated gestures via 03. Integration owns shared runtime validators/adapters for portable interchange, not domain behavior. Application ROS messages/transport wrappers are coordinated via 11; domain-specific adapter implementation stays with the domain. Do not assume a pure Python component must be a ROS package; use installable/testable independent modules with explicit adapters. Keep private dependency manifests in each package; role 11 owns workspace-level dependency resolution/CI. Asset authors supply provenance alongside assets. No external assets without authorization.

## Foundation deliverable (first small implementation task)

Role 11 establishes `.gitignore` (build/install/log, caches, venv, generated renders/output, local secrets, bulk episodes; retain documented small fixtures and source assets), root README update with docs entry and development setup, Python project/tooling/development dependency manifest, package layout and shared interface library reading the authoritative schema, strict JSON parser/validator and fixture smoke tests. No need for empty directories in Git. Do not install packages globally or modify BART's OS from this role; local isolated environment after setup approval. `jsonschema` 4.x is required by reference script; 4.26.0 passed in the documentation environment, choose compatible pinned versions with role 01. Document NumPy/PyYAML for numerical studies. Do not pin ROS or Blender versions without platform report. Shared validators must cover semantics progressively beyond the reference sample. Root commands and ROS workspace discovery must avoid accidental coupling to Blender Python. Submit foundation review, then owner merges before parallel branches start. Foundation can be developed using a local isolated environment or offline docs/fixture work; state unexecuted tests honestly.

## Development sequence

| Wave | Roles | Exit criteria |
|---|---|---|
| F | 11 + 01 | Foundation commit reviewed; setup evidence independently collected. |
| A | 02, 04, 07, 09, 10 | Parametric mechanical input/model conventions; valid plans; consistent dialogue/canon; synthetic EDL/export and orchestration lifecycle using mocks. No dependency on running ROS for pure logic. |
| B | 03, 05, 06, 08 | Begin pure/fixture portions as soon as foundation exists; integrate actual model, Gazebo control/contact and studio once 02 and platform are ready; Blender replay with mock records before real records. |
| C | 11 integrates with all roles | Shared fixture and isolated tests, same geometry and contract, small end-to-end art episode, non-art scripted episode, fault/recovery. |
| D | 11 + owner | Masterwork and orientation suite, representative production benchmark, QA, rights, human review. |

Waves indicate dependency gates, not strict sequential staffing. Start 02/04/07 first if operator bandwidth is limited, then 03/05/06 and 08/09/10 when their relevant mock or model input is available. No need to open all chats simultaneously. Real Gazebo/Blender/FFmpeg runs require relevant platform smoke tests. Role 11 may work on integration tests while others implement; no merges without reviewed handoff. Suggested merge sequence: foundation, 02, 04/07, 03/05/06, 08/09, 10, integration; reconcile actual dependency graph before merge. Use small commits, branch-local tests, no force-push; owner integrates conflicts. Before merge run common tests and package tests from actual merged state.

## Handoff template

Role and branch/worktree; baseline commit and contract/geometry revision; changed paths and commits; delivered capabilities and non-goals; dependencies and provenance; exact commands/environment and actual test results; output/evidence locations; known limitations, open defects and requested decisions; downstream fixture or API; next tasks. Do not claim runtime acceptance based on mocks or reference fixture tests. Re-test after relevant upstream revisions. Explicitly label any technical failure and do not present it as artistic imperfection.
