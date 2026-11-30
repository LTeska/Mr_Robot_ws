# Mr. Robot — engineering documentation

**Baseline:** DOC-006 / revision 1.0.0 · 2026-11-29

**Status:** Architecture decisions approved in Master Architecture; documentation consolidates architecture and PDR-001–007 with controlled implementation inputs accepted in CDR-001; platform and foundation accepted, Wave A accepted and integrated; Wave B gated by DOC-006 commit and verification, not a validated runtime design or a production release. The project is a simulation-and-animation-only robotic artist and entertainment channel. The Git root is `~/Mr_Robot_ws`.

## Reading order

| Document | Purpose |
|---|---|
| [Architecture decisions](decisions/ADR-register.md) | Approved direction, rationale and open implementation choices |
| [System architecture](architecture/system-architecture.md) | Subsystem boundaries, authorities and data flow |
| [System requirements](requirements/system-requirements.md) | Traceable, testable system obligations |
| [Interface baseline](interfaces/interface-baseline.md) | Candidate interchange schema, rules, fixtures and ICDs |
| [Character Bible](character/character-bible.md) | Identity, language, behavior and canon |
| [Product roadmap](development/product-roadmap.md) | V1.0 scope, later capabilities and content strategy |
| [Development standards](development/development-standards.md) | Git, quality, ownership and handoff rules |
| [Engineering design plan](mechanical/engineering-design-plan.md) | Workstation and robot schematic deliverables; validation gates |
| [Current mechanical baseline](mechanical/PDR-007.md) | Candidate authority, dynamics seed and CDR blockers |
| [Current mechanical parameters](mechanical/specifications/MR-01-mechanical-candidate.yaml) | Single candidate geometry input |
| [Historical studies](mechanical/history/README.md) | Preserved earlier packages; superseded scope, not authoritative |
| [V1.0 acceptance](requirements/v1-acceptance.md) | Release verification and evidence |
| [Commercial asset policy](development/commercial-asset-policy.md) | Rights, provenance and review |
| [CDR-001](development/CDR-001.md) | Implementation baseline and release gates |
| [Work allocation](development/work-allocation.md) | Branch ownership, dependencies and sequencing |
| [Development role prompts](development/role-prompts.md) | Copy-paste instructions for each chat |
| [Project status](development/project-status.md) | Current phase, blockers and next actions |
| [Platform baseline](development/platform-baseline.md) | Approved reference environment and direct dependencies |
| [PLATFORM-001](development/reports/PLATFORM-001.md) | Platform report summary and issue disposition |
| [Foundation acceptance](development/reports/FND-01-FND-02.md) | FND-01/FND-02 evidence and approval |
| [Wave A handoff](development/wave-a-handoff.md) | Historical Wave A launch instructions |
| [Wave A acceptance](development/reports/WAVE-A-001.md) | Accepted commits, evidence and engineering decisions |
| [Wave B handoff](development/wave-b-handoff.md) | Current conditional authorization, milestones and commands |

## Authority and status

- Accepted ADRs establish architectural intent; later owner-approved revisions supersede older discussion. Formal requirements implement this intent; derived verification methods and numeric thresholds are not automatically approved by the ADRs.
- **V1** = required for initial release; **EXT** = architecture must accommodate the capability, implementation deferred; **RULE** = applies whenever relevant; **TBD** = not yet decided or validated.
- CDR-001 identifies controlled implementation inputs upon owner acceptance; no preliminary sketch, example API or trial threshold constitutes runtime validation.
- Resolve contradictions through Master Architecture before implementing; never silently reinterpret a shared contract. Keep approved documents in Git; chats are not authoritative after incorporation.
- DOC-006 updates documentation only. Accepted Wave A code is integrated separately; no application code, dependencies, schema, geometry or original academic project changes in DOC-006.

Current scope supersedes archived notes: notepad removed, straight V1 rail sufficient, future branched perimeter network and corner chair docking. Refer to current PDR-007 and ADR register first.
