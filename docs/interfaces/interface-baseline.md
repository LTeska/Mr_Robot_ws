# Interface baseline and ICD plan

Revision 0.1.0 | Direction accepted under ADR-010; this is not a frozen schema or executable API.

## Shared conventions

Use SI (m, rad, s, kg, N, N·m) and right-handed frames internally. Millimeter/degree UI fields must declare units and convert at boundary. Quaternion orientation convention, component order, transforms and time encoding must be explicitly frozen in ICD-001; candidate ROS convention xyzw. Use explicit frame IDs for poses and timestamped data. Candidate frame tree: `world → rail_base → rail_carriage → base_link → [arm links] → tool_mount → tool_tip`. Canvas, notepad, stations and cameras have named world-relative or parent-relative frames; dynamic frames use actual poses. Canvas-local XY surface axes and positive normal are TBD. Use simulation time for execution; separate wall time for logs and media time for final edit; preserve mapping for cuts, speed changes and captions.

## ICD register

| ID | Contract | Primary producers/consumers | Required contents |
|---|---|---|---|
| ICD-001 | Frames and units | Mechanical, all spatial domains | Axis definitions, transforms, orientation convention, units, tolerances |
| ICD-002 | Commands and telemetry | Orchestrator/robotics/recorder | High-level actions, statuses, joint/pose records, cancel/fault semantics |
| ICD-003 | Art plan | Art/robotics/tools | Plan IDs, canvas-local strokes, tool and medium, contact intent, ordering |
| ICD-004 | Tool state | Tools/robotics/materials | TCP, attachment identity, active joints, geometry, limits, calibration |
| ICD-005 | Material state | Materials/recorder/renderer | Actual contact, deposition/removal, surface snapshots/deltas, replay |
| ICD-006 | Studio | Studio/robotics/director | Station IDs, transforms, rail ranges, approaches, object geometry, operations |
| ICD-007 | Personality events | Personality/orchestrator/director | Dialogue, gestures, timing, source/provenance and approval |
| ICD-008 | Episode lifecycle | Orchestrator/all stages | Configuration, artifacts, validation, state transitions, retries, checkpoint validity |
| ICD-009 | Execution recording | Gazebo/recorder/Blender | Versioned timestamps, actual poses, contacts, asset hashes, metadata |
| ICD-010 | Rendering and edit plan | Director/renderer/production | Camera, source intervals, frame rate, speed, audio/caption timing, overrides |
| ICD-011 | Character state | Character store/personality | Verified memories, capabilities, approved canon, provenance, access |
| ICD-012 | Production exports | Production/operator | Media files, manifests, checksums, QA and review state |

All ICDs are pending detailed specification. Define schemas, compatibility, units, invalid-input behavior, failure status, ownership, examples and contract tests before releasing dependent work. Version records separately from code; preserve readers or explicit migrations for older episodes.

## Proposed technologies (not final pins)

ROS 2 topics for continuous state, actions for long tasks, services for short queries, TF2 for transforms; Python APIs for local non-ROS components; YAML configuration, JSON manifests and JSONL events; rosbag2/MCAP for simulation telemetry; SQLite for character state; NumPy or tiled textures for surface data; URDF/Xacro and SDF for physical descriptions; Blender assets for visuals. Choose per-contract encoding and performance needs at design review. No mandatory dependency on ROS for standalone art/personality/director tasks.

## High-level action semantics

Candidate operations: travel to named station, select/attach tool, execute validated artwork plan, perform named gesture, communicate. Requests must have explicit success/failure and cancellation semantics. No LLM or art planner directly commands raw joint positions. Attach/detach and gesture execution respect availability, collisions and limits. A valid request is not a promise of feasibility; robotics validates before execution.
