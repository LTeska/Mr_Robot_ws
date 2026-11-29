# Interface baseline and ICD plan

DOC-004 / revision 0.9.0 | Interchange 1.0.0 is the controlled implementation baseline upon owner acceptance of [CDR-001](../development/CDR-001.md). Runtime verification pending.

## Shared conventions

Use SI (m, rad, s, kg, N, N·m) and right-handed frames internally. Millimeter/degree UI fields must declare units and convert at boundary. ICD-001 defines quaternion XYZW, transforms and time encoding. Use explicit frame IDs for poses and timestamped data. Candidate frame tree: `world → rail_base → rail_carriage → base_link → [arm links] → tool_mount → tool_tip`. Canvas, stations and cameras have named world-relative or parent-relative frames; dynamic frames use actual poses. Canvas-local XY and positive normal are defined in the updated draft ICD-001; See CDR-001 for conditional baseline disposition. Use simulation time for execution; separate wall time for logs and media time for final edit; preserve mapping for cuts, speed changes and captions.

## ICD register

| ID | Contract | Primary producers/consumers | Required contents |
|---|---|---|---|
| [ICD-001](ICD-001-draft-frames.md) | Frames and units | Mechanical, all spatial domains | Axis definitions, transforms, orientation convention, units, tolerances |
| [ICD-002](ICD-002-draft-robot-commands.md) | Commands and telemetry | Orchestrator/robotics/recorder | High-level actions, statuses, joint/pose records, cancel/fault semantics |
| [ICD-003](ICD-003-draft-art-plan.md) | Art plan | Art/robotics/tools | Plan IDs, canvas-local strokes, tool and medium, contact intent, ordering |
| [ICD-004](ICD-004-draft-tools.md) | Tool state | Tools/robotics/materials | TCP, attachment identity, active joints, geometry, limits, calibration |
| [ICD-005](ICD-005-draft-material-state.md) | Material state | Materials/recorder/renderer | Actual contact, deposition/removal, surface snapshots/deltas, replay |
| [ICD-006](ICD-006-draft-studio.md) | Studio | Studio/robotics/director | Station IDs, transforms, rail ranges, approaches, object geometry, operations |
| [ICD-007](ICD-007-draft-personality-events.md) | Personality events | Personality/orchestrator/director | Dialogue, gestures, timing, source/provenance and approval |
| [ICD-008](ICD-008-draft-episode-lifecycle.md) | Episode lifecycle | Orchestrator/all stages | Configuration, artifacts, validation, state transitions, retries, checkpoint validity |
| [ICD-009](ICD-009-draft-execution-record.md) | Execution recording | Gazebo/recorder/Blender | Versioned timestamps, actual poses, contacts, asset hashes, metadata |
| [ICD-010](ICD-010-draft-edit-render.md) | Rendering and edit plan | Director/renderer/production | Camera, source intervals, frame rate, speed, audio/caption timing, overrides |
| [ICD-011](ICD-011-draft-character-state.md) | Character state | Character store/personality | Verified memories, capabilities, approved canon, provenance, access |
| [ICD-012](ICD-012-draft-production-outputs.md) | Production exports | Production/operator | Media files, manifests, checksums, QA and review state |

All 12 ICDs now have a shared machine-readable [schema](schemas/interchange-v1.schema.json), [rules](contract-rules.md), [fixtures](fixtures/valid-records.json) and [reference test runner](validate_contracts.py). Owner acceptance of DOC-004 controls implementation use; runtime implementation and verification remain pending. Version records separately from code; preserve readers or explicit migrations for older episodes.

## Proposed technologies (not final pins)

ROS 2 topics for continuous state, actions for long tasks, services for short queries, TF2 for transforms; Python APIs for local non-ROS components; YAML configuration, JSON manifests and JSONL events; rosbag2/MCAP for simulation telemetry; SQLite for character state; NumPy or tiled textures for surface data; URDF/Xacro and SDF for physical descriptions; Blender assets for visuals. JSON/JSONL is the portable reference encoding; native transports are adapters. Benchmark performance during implementation. No mandatory dependency on ROS for standalone art/personality/director tasks.

## High-level action semantics

Candidate operations: travel to named station, select/attach tool, execute validated artwork plan, perform named gesture, communicate. Requests must have explicit success/failure and cancellation semantics. No LLM or art planner directly commands raw joint positions. Attach/detach and gesture execution respect availability, collisions and limits. A valid request is not a promise of feasibility; robotics validates before execution.
