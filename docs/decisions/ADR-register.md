# Architecture decision register

Revision 0.8.0 | 2026-11-28 | Owner: Master Architecture

All twelve primary ADRs were accepted in the architecture discussion. The subdecisions below are recorded under their parent ADRs. Approval is of the stated direction, not of unvalidated details.

## ADR-001 — Development platform | Accepted direction
**Decision:** BART is the initial development/production workstation. Target Ubuntu 26.04 LTS, ROS 2 Lyrical, Gazebo Jetty, Blender with NVIDIA acceleration, Python/C++, FFmpeg, Git and VS Code. Repository root `~/Mr_Robot_ws`. Temporarily dual boot, preserving the Ubuntu 22.04/Humble academic environment; allocate approximately 250 GiB to the new Linux installation subject to safe partition feasibility. Do not touch the two NTFS drives without explicit authorization.

**Rationale:** Separate the new system from the existing course environment; use current target tooling and existing hardware.

**Disposition (DOC-005):** [PLATFORM-001](../development/platform-baseline.md) accepted for initial development; versions and direct development pins recorded. Production-scale benchmarks, storage and future dependency changes remain open. No new hardware assumed.

## ADR-002 — Original arm and studio rail | Accepted
**Decision:** Create an original simulated articulated robotic arm mounted on a straight V1 working rail, with an expandable future curved/branched network and full perimeter workstation loop. Full one-sided coverage is required without the loop. Future gallery travel, chair-integrated corner docking and physically operated junction levers are supported. Automatic switching is proposed, not mandatory. Support a masterwork canvas of 2,000 × 1,500 mm and smaller canvases. Independently implement kinematics; original tool holder and exterior. A modular base and geometry-independent interfaces are the direction.

**Rationale:** Artistic versatility and an expressive, commercially distinguishable character; avoids dependence on commercial robot graphics and teammate-authored designs. Rail doubles as studio mobility.

**Open:** Six rotary joints plus independent carriage mobility is the candidate, not frozen geometry. V1 is a straight translation; future mobility is a graph of path-constrained segments, not a single global prismatic joint. Optimize link lengths, joint axes/limits, rail length, base height, workstation offsets and tool orientation. Validate continuous strokes, reach, collision and clearance. Indexed travel with tool lifted is the initial strategy; coordinated rail motion is an extension unless needed to meet V1 coverage/continuity. No physical manufacture or certification required.

**Owner clarification (DOC-003):** Simulation and animation only; no real robot will be constructed. Manufacturing CAD, actual actuator/gearbox sizing, electrical wiring, structural fatigue/stress analysis and hardware safety certification are outside scope. Use equivalent virtual geometry, inertia, constraints and contact models where they improve credible motion, stability or authentic artwork. Do not weaken software correctness, collision validation or recorded-contact requirements.

## ADR-003 — Separate simulation and rendering | Accepted
**Decision:** Gazebo executes mechanical interactions; record actual joint/object poses, tool contact, events and material state/deposition via authoritative simulation and material subsystems. Blender replays records for presentation, not motion or artwork correction; FFmpeg handles post-production. Renderer-independent records allow rerendering without resimulation.

**Rationale:** Authentic artwork, reproducibility, independent optimization and high-quality offline rendering.

**Open:** Record schema, sampling, interpolation and replay tolerances; benchmark fidelity.

## ADR-004 — Expandable cinematic studio | Accepted
**Decision:** Stylized animation leaning photorealistic, recognizably animated; believable light, surfaces, motion and materials. Functional V1 studio with adjustable/configurable canvas, basic tool storage, gallery and signature wig. The studio aesthetic is warm, intimate, traditional and homely. Master studio includes future corner host chair with rail docking, perimeter loop, gallery travel, paint, cleaning and other stations. Horizontal, inclined and vertical canvas orientations supported in the design; manual pre-episode configuration initially.

**Rationale:** A recognizable evolving virtual home and show set, not a deceptive photorealistic presentation.

**Open:** Dimensioned V1 and master layouts, precise canvas presets, orientation support and safe reach. Host corner, chair and dedicated host camera deferred under ADR-012.

## ADR-005 — Human-directed art | Accepted
**Decision:** Levels 1 (image reproduction) and 2 (interpretation) are the normal artwork modes; level 3 (composition from human brief) is maximum future autonomy. No level 4 autonomous selection of overall creative direction. V1 implements level 1, basic contours and lettering. Art plans are tool-independent intent, not the actual painted result.

**Rationale:** Artistic growth with editorial control and repeatable production. Episodes need not be artworks; upgrades, tests and studio changes are legitimate subjects.

**Open:** Algorithm choices and quality metrics; no fixed episode distribution. Level 2/3 implementation schedule is flexible.

## ADR-006 — Hybrid wrist tools | Accepted
**Decision:** Standardized original wrist coupling; precision attachments plus future gripper and very-long-term dexterous robotic hand. Tool descriptions support TCP, geometry, mass/inertia, joints, material compatibility, capabilities and limits. V1 pen and coupling; automatic changing deferred.

**Rationale:** Precise artwork without sacrificing future object interaction. Avoid assuming tools have no moving joints.

**Open:** Coupling geometry, power/data abstraction, tool calibration and attachment semantics.

### ADR-006B — Material behavior | Accepted
Use contact-driven geometric deposition for ink initially; approximate behavioral models for most future media (pressure, angle, speed, depletion, blending, drying); advanced physical models only when justified. Material engine owns actual surface state, Blender its appearance. No hidden source-image reveal or invented strokes.

## ADR-007 — Persistent personality and LLM embodiment | Accepted
**Decision:** Scripted and event-driven V1 character, persistent verified state, timestamps, gestures and primary on-screen captions. No physical notepad requirement. Optional local-first replaceable LLM in future, accessible independently for dialogue, comment replies and social drafts (YouTube, Instagram, TikTok, X and others). Voice-compatible interfaces now, optional synthetic voice or actor later. No social credentials, autonomous publication, unrestricted joint control or unapproved canon writes. Human editorial review.

**Rationale:** Consistent character independent of body, model and platform; viewers see actual development.

**Open:** Model, runtime, memory store/retrieval, voice, safeguards and character evaluation. GPU resource contention requires benchmarking.

## ADR-008 — Automated production | Accepted
**Decision:** Rule/event-driven automated direction and editing (level 2); AI-assisted level 3 optional if useful. Regular published output is the highest sustainable repeatable quality, not an intentionally inferior tier. Plan edit/cameras/speed before costly renders; retain manual overrides, resumability, captions/audio, Shorts, thumbnails, metadata and human approval.

**Rationale:** Low operator labor without sacrificing visual presentation or authenticity.

**Open:** Resolution, FPS, renderer settings and throughput budgets from benchmarks; native 4K/Cycles/OptiX are candidates, not mandatory release settings.

## ADR-009 — Episode orchestration | Accepted
**Decision:** V1 scripted and template-driven episodes (template primary); future optional AI-assisted scripting. Stage-based execution, validation, checkpoints, restartable outputs; CLI initially, graphical control center later. Support artwork and non-art episodes.

**Rationale:** Repeatability, recovery and automation without imposing manual editing.

**Open:** CLI, configuration schema, artifact layout, retry/recovery policies.

## ADR-010 — Modular interfaces | Accepted
**Decision:** Distinct domain ownership, versioned shared contracts, geometry-independent components not coupled unnecessarily to ROS/Gazebo/Blender, high-level validated robot actions, SI/right-handed frames, authoritative simulation clock mapped to final video timeline. Independent tests/mocks. See interface baseline.

**Rationale:** Parallel development and replaceable implementations.

**Open:** ICDs, exact serialization, transport decisions, transforms, time semantics, compatibility and integration tests.

## ADR-011 — Development standards | Accepted as revised (DOC-005)
**Decision:** Modular monorepo at workspace root; independently testable packages, no nested repositories or submodules initially. Preserve `initial-design` as CDR history, `develop` as shared reviewed integration branch, `main` for stable verified releases. Dedicated feature branches/worktrees, file ownership, controlled changes, tests, Markdown, Ruff, public Python type hints, clang-format, structured logs, dependency/version provenance, secrets excluded, owner-reviewed merges. Future package extraction requires explicit review and a real independent maintenance need. Bulk generated media stays outside Git; approved source assets may use Git LFS with a documented policy.

**Rationale:** Avoid divergence across development chats and preserve reproducibility.

**Open:** CI and production asset retention policies, full runtime integration, transitive dependency locking as needed. Ownership and initial scaffold established; see [foundation acceptance](../development/reports/FND-01-FND-02.md).

## ADR-012 — Release scope and work allocation | Accepted as revised
**Decision:** V1 original arm/rail, ink, basic art, multiple canvas sizes/orientations, working studio, wig, captions, automated cinematic media production, verification, manual publication. Host corner and chair explicitly deferred; dedicated host camera also deferred in accepted revised scope. Defer tool exchange, advanced media, LLM and other enhancements. Master plan reserves future space. Establish repository documentation, engineering schematics and mechanical/interface baseline before geometry-dependent implementation. Independent work may be authorized when contracts permit.

**Rationale:** Deliver an original functioning character without requiring a finished studio or expert artistic abilities. Growth is content.

### ADR-012A — Artistic imperfection vs technical correctness | Accepted
Artistic plans may be aesthetically immature or suboptimal yet valid; all subsystems must execute their specified functions correctly. No deliberate bugs, invalid commands, hidden retouching, or artificial degradation. Preserve genuine outcomes, lessons and versioned artistic methods. Technical failures are diagnosed and fixed, not excused as character development.

**Open:** Final release tolerances, design/verification evidence, actual task allocation and operator review. No zero-defect guarantee is implied; known release-blocking defects must be resolved.

## DOC-004 implementation disposition

DOC-004 disposition: [CDR-001](../development/CDR-001.md) establishes the controlled implementation geometry, ICD 1.0.0 and trial criteria on owner acceptance; [work allocation](../development/work-allocation.md) assigns file ownership. Earlier Open paragraphs describe design-stage issues; runtime verification and controlled revisions remain open, not a requirement to repeat theoretical design before development.

## DOC-006 implementation dispositions

[WAVE-A-001](../development/reports/WAVE-A-001.md) records approved MECH-DEP-001, MECH-I01–03, MECH-DEC-001–006, ART-DEC-001–009 and PER-DEC-001–005 with evidence and limitations. These refine implementation under ADR-003/005/006/007/010/011 without changing geometry, interchange or release scope. MECH-I03 remains open. [Wave B handoff](../development/wave-b-handoff.md) implements ADR-012 with bounded parallel ART-02A–D and INT-01 authorization; no Wave C or V1 release approval.
