# Mr. Robot — engineering documentation

**Baseline:** DOC-003 / revision 0.8.0 · 2026-11-28

**Status:** Architecture decisions approved in Master Architecture; documentation consolidates architecture and PDR-001–007 with current candidate geometry for owner review, not a validated design or a production release. The project is a simulation-and-animation-only robotic artist and entertainment channel. The Git root is `~/Mr_Robot_ws`.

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
| [Project status](development/project-status.md) | Current phase, blockers and next actions |

## Authority and status

- Accepted ADRs establish architectural intent; later owner-approved revisions supersede older discussion. Formal requirements implement this intent; derived verification methods and numeric thresholds are not automatically approved by the ADRs.
- **V1** = required for initial release; **EXT** = architecture must accommodate the capability, implementation deferred; **RULE** = applies whenever relevant; **TBD** = not yet decided or validated.
- No preliminary sketch, example API, provisional dimension, estimate or proposed file format constitutes a validated engineering specification.
- Resolve contradictions through Master Architecture before implementing; never silently reinterpret a shared contract. Keep approved documents in Git; chats are not authoritative after incorporation.
- This package contains documents and reference validation fixtures/scripts only. It does not alter application code, dependencies, Git history, or the original academic project.

Current scope supersedes archived notes: notepad removed, straight V1 rail sufficient, future branched perimeter network and corner chair docking. Refer to current PDR-007 and ADR register first.
