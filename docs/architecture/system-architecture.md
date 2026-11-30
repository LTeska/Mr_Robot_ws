# System architecture

Revision 0.1.0 | SRR baseline | Architecture direction accepted; interchange 1.0.0 established, Wave A accepted per [DOC-006](../development/reports/WAVE-A-001.md); runtime validation pending.

## Objective and boundary

Produce original, cinematic entertainment featuring a simulated robotic artist. Human operator chooses episode objectives, source rights and publication. Actual virtual tool motion generates artwork; the system is not a physical robot product. Content includes art, new tools, techniques, experiments, studio changes, character and upgrades.

## System flow

```mermaid
flowchart TD
 H[Human operator] --> O[Episode orchestrator]
 O --> A[Art planner]
 O --> P[Personality]
 O --> S[Studio and tools]
 A --> R[Robotics control]
 P --> R
 S --> R
 R --> G[Gazebo execution]
 G --> M[Material engine]
 G --> E[Episode recorder]
 M --> E
 P --> E
 E --> D[Automated director]
 D --> B[Blender replay]
 D --> F[Post-production]
 B --> F
 E --> F
 F --> Q[Technical QA and human review]
 Q --> Z[Manual publication and approved archive]
```

The arrows indicate conceptual information flow, not finalized APIs. Personality requests go through validated high-level action interfaces, not raw actuator control. Orchestrator owns scheduling across domains.

## Ownership and dependencies

| Domain | Authority / responsibility | Boundary |
|---|---|---|
| Orchestrator | Episode lifecycle, stage state, retries | No implementation of stroke math or rendering |
| Art | Intended composition and strokes | No direct writes to resulting artwork |
| Robotics | Trajectory validation and measured joint/TCP state from simulation | Does not determine visual style |
| Gazebo | Actual simulated mechanical state and contacts | Not the cinematic renderer |
| Tools | Attachment identity, geometry, TCP, interactions | Tool-specific control via approved interface |
| Materials | Actual deposition/removal and surface state | Consumes executed contact, not intended source image |
| Studio | Station geometry, frames, objects and capability definitions | Simulation provides actual dynamic poses |
| Personality | Dialogue, gestures, approved preferences and contextual reactions | No direct joint or publication access |
| Character store | Approved canon, memory and capability history | Runtime drafts do not become canon automatically |
| Recorder | Versioned executed state and event artifacts | Does not alter simulation outcomes |
| Director | Edit plan, camera choices, playback time mapping | No rewriting artwork state |
| Blender | Cinematic frames and visual appearance | Replays mechanical and material truth |
| Production | Video assembly, sound, captions, exports | Retains original record and approval boundaries |
| Operator | Creative objectives, editorial approval and release | No automatic publication in V1 |

Art, kinematics math, material core, personality, director and media assembly should be testable without ROS/Gazebo. Gazebo and Blender integrations are adapters with a shared geometric source of truth. Robotics integration uses ROS 2; no ROS dependency for standalone character console or video editing.

## Episode lifecycle

Configuration → preflight → planning → simulation/recording → execution validation → direction → render → post-production → technical QA → human review → archive. Scripted and template-driven modes available at V1. Future AI suggestions are subject to validation/approval. Stages persist versioned inputs/outputs; failures produce explicit status, not silent success. Resume a failed stage without repeating valid upstream work. Simulator recovery must preserve state consistency or restart from a documented valid boundary; no claim of arbitrary deterministic rollback.

## Authenticity and timing

Record actual robot poses, tool contact and resulting surface changes on authoritative simulation time. Render and edit using a mapping to final video time; captions must remain readable and speech natural. Preserve artistic errors; reject bugs and corrupted records. Blender may enhance lighting, surfaces and camera presentation but not invent strokes or hide technical failures. Separate music, SFX, voice and caption tracks where practical. Plan cuts before costly rendering; produce full video, Shorts, thumbnails, artwork and metadata from validated artifacts.

## Storage and hardware

BART: Intel i9-10900KF, RTX 2080 Ti 11 GB VRAM, 64 GB RAM (reported). Reference platform under ADR-001 accepted in [PLATFORM-001](../development/platform-baseline.md); product-scale verification pending. Keep source and small design assets in Git; bulk simulation logs, frame sequences, caches and exports outside Git at configurable paths. Storage and concurrency budgets, including LLM vs Blender GPU usage, are TBD. Avoid simultaneous heavy GPU jobs until benchmarked.
