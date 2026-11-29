# System requirements specification

Revision 0.8.0 | Derived from approved ADRs; requirement IDs and verification methods proposed for review. V1 = release obligation, EXT = interface/design extensibility, RULE = standing constraint. Trial numeric implementation targets are in [CDR-001](../development/CDR-001.md); final release thresholds require measured validation.

| ID | Scope | Requirement | Source | Verification |
|---|---|---|---|---|
| SYS-001 | RULE | System shall be simulation/animation-only (no physical manufacture or hardware deployment), using human-directed creative objectives and human publication approval. | 003,005,008 | Inspection + workflow test |
| SYS-002 | RULE | Code and artwork shall have documented authorized commercial provenance. | 002,011 | Asset audit |
| SYS-003 | V1 | Approved platform shall be installed and validated on BART, preserving academic environment during transition. | 001 | Setup report |
| SYS-004 | RULE | System shall separate simulation, art state, rendering and final media. | 003,010 | Architecture + replay test |
| ROB-001 | V1 | Original articulated arm shall travel on a straight V1 working rail, execute validated trajectories and reach required stations. | 002 | Workspace + motion test |
| ROB-002 | V1 | Kinematics shall be independently implemented and validated with FK/IK, limits, collision and singularity handling. | 002,012 | Numerical + simulation tests |
| ROB-003 | V1 | Arm shall support usable coverage of a 2,000 × 1,500 mm masterwork canvas and smaller canvases with required tool orientations, in portrait/landscape and all required tilts, using only the straight working rail (no perimeter loop). | 002,004 | Coverage analysis + demonstration |
| ROB-004 | V1 | Motion shall meet approved tracking/contact tolerances, reject infeasible requests and report faults explicitly. | 002,012A | Fault injection + tracking test |
| ROB-005 | EXT | Interfaces shall accommodate coordinated arm/rail motion, curved and branched rail networks, perimeter loop, alternative arm geometry and additional tool joints. | 002,006,010 | Interface/design review |
| STD-001 | V1 | Studio shall contain main artwork station, basic tool storage, gallery and original robot with signature wig. | 004,012 | Inspection + interaction test |
| STD-002 | V1 | Canvas setup shall support multiple sizes, portrait/landscape and horizontal, inclined and vertical orientations, configured before execution. | 004,012 | Geometry and configuration tests |
| STD-003 | EXT | Master studio shall reserve feasible expansion for corner host chair with rail docking, gallery travel, perimeter loop, lever-operated turnouts, tool exchange, paint mixing, cleaning and other stations. | 004,012 | Layout review |
| STD-004 | V1 | Named stations shall expose frames, travel range, permitted operations and approach/retreat constraints. | 002,010 | Station contract test |
| STD-005 | V1 | Studio shall appear intentionally animated with convincing materials, lighting and mechanical motion. | 004 | Human visual review |
| ART-001 | V1 | Planner shall accept authorized source imagery and produce valid black-ink contour and basic lettering plans. | 005,012 | Fixture tests + demo |
| ART-002 | RULE | Art plan shall specify intended strokes separately from actual resulting artwork. | 003,005 | Interface + provenance test |
| ART-003 | EXT | Planner shall accommodate levels 2 and 3; level 4 creative autonomy is excluded. | 005 | Design review |
| ART-004 | RULE | Artistic limitations may be retained if plans are technically valid; no deliberate corruption or hidden aesthetic corrections. | 012A | Plan/result review |
| TOL-001 | V1 | Original standardized wrist coupling and pen holder shall provide known TCP, collision geometry and physical parameters. | 006 | Design + calibration test |
| TOL-002 | EXT | Tool schema shall allow precision tools, active grippers, dexterous hands and additional joints. | 006 | Schema + mock test |
| MAT-001 | V1 | Ink shall be deposited from executed contact and motion; no marks from pre-rendered source reveal. | 003,006B | Contact/deposition tests |
| MAT-002 | EXT | Material model shall support future pressure, speed, angle, depletion, mixing, drying and removal behavior as appropriate. | 006B | Interface review |
| MAT-003 | V1 | Material engine shall provide authoritative replayable artwork state independent of visual renderer. | 003,006B | Replay equivalence test |
| PER-001 | V1 | Character shall express a consistent nonhuman identity, simplified English, gestures and captions; no physical writing required for communication. | 007,012 | Character and episode review |
| PER-002 | V1 | Dialogue and meaningful reactions shall be timestamped; character history shall persist across episodes with approved canon. | 007 | State and timing tests |
| PER-003 | EXT | Character subsystem shall support replaceable optional local LLM and optional voice independent of simulation. | 007 | Interface review |
| PER-004 | RULE | LLM shall not have social credentials, direct raw joint control or autonomous publication; drafts and canon updates require appropriate human approval. | 007 | Access and approval tests when implemented |
| PER-005 | RULE | External comments are untrusted data; avoid fabricated experiences and private disclosures. | 007 | Adversarial review when implemented |
| REC-001 | V1 | Records shall include actual mechanical/object states, relevant tool/contact events, material changes, dialogue and timing sufficient for validated replay. | 003,010 | Recording completeness and replay |
| REC-002 | V1 | Simulation time shall map explicitly to rendered/video time. | 010 | Sync test |
| PRD-001 | V1 | Automated rule-based director shall select cameras, pacing and highlights with configurable overrides. | 008 | Multi-episode demo |
| PRD-002 | V1 | Rendering shall use highest sustainable validated production profile, plan needed shots first, and resume after interruption. | 008 | Benchmark + recovery test |
| PRD-003 | V1 | Produce edited full episode, vertical Short, thumbnails, captions, artwork and publication metadata with appropriate sound. | 008,012 | Export and playback QA |
| PRD-004 | EXT | Support optional AI-assisted direction and independent voice/music/effects/caption tracks. | 007,008 | Interface review |
| ORC-001 | V1 | Support scripted and template-driven artwork and non-art episodes without source-code edits. | 009,012 | Fixture and episode test |
| ORC-002 | V1 | Validate configuration/assets, persist stage outputs, recover or restart from valid checkpoints; do not repeat successful upstream stages unnecessarily. | 009 | Fault injection |
| ORC-003 | EXT | Support future graphical control center and AI-assisted scripting. | 009 | Interface review |
| INT-001 | RULE | Version shared interfaces and use SI/right-handed coordinates; isolate implementation dependencies. | 010 | Contract tests + review |
| SYS-005 | RULE | Mechanical abstraction shall target stable, believable virtual behavior and genuine contact-driven artwork; no manufacturing or physical certification deliverables. | 002,003,006B | Design review + simulation tests |
| INT-002 | RULE | Mechanical design shall have one parametric authority for simulation and visual geometry. | 002,010 | Cross-model validation |
| DEV-001 | RULE | Branch/worktree ownership, tests, code style, dependency pins, logs, provenance and review shall follow development standards. | 011 | Repository audit |
| DEV-002 | RULE | Approve schematic and interface baselines before geometry-dependent implementation. | 012 | CDR evidence |
| QA-001 | V1 | Technical acceptance shall be independent of artistic proficiency, with no known release-blocking functional defects. | 012A | Acceptance suite + review |
| QA-002 | RULE | Preserve real artistic outcomes and approved learning history; technical faults remain faults. | 012A | Traceability and episode review |

## Thresholds to establish or refine during implementation

Joint and TCP errors, tracking/contact limits, minimum stroke dimensions and sampling, collision margins, joint limits, dexterous coverage resolution, supported tilt angles, rail transitions, replay interpolation error, sync tolerances, recovery success conditions, storage/VRAM budget, acceptable render throughput and output duration. Use the PDR-007 trial values under CDR-001; final values must be justified by virtual tool geometry, desired art fidelity, simulation and workstation benchmarks, not physical robot tests.
