# Project status and work allocation

As of 2026-11-28 | DOC-003 revision 0.8.0

| Area | Status |
|---|---|
| Initial architecture | All 12 ADRs accepted in discussion, including 006B and 012A |
| Documentation | Original docs committed at 316e9c5 on initial-design; DOC-001/002 accepted in discussion; DOC-003 patch based on their resulting tree (live commit hashes unverified) |
| Platform Setup | Separate workstream; no validated completion report available in Master Architecture |
| Mechanical and studio design | PDR-001–005 candidate geometry and discrete proxy screening; PDR-006 consolidated candidate and dynamics seed; PDR-007 static checks and proposed verification thresholds; CDR pending |
| Shared ICDs | 12 contract candidates, 22 record types; reference tests passed; CDR approval pending |
| Application implementation | Not authorized by this baseline |
| Integration/production | Not started/verified |

## BART and repository

Reported BART: i9-10900KF, RTX 2080 Ti 11 GB, 64 GB RAM, Ubuntu 22.04.5 LTS and ROS Humble; Linux SSD `/dev/nvme1n1` ~477 GiB, ~311 GiB available when reported, two ~2 TB NTFS drives. Target Ubuntu 26.04 LTS, ROS 2 Lyrical and Gazebo Jetty; all compatibility and storage values must be checked by Platform Setup. New Git root `~/Mr_Robot_ws`; provided archive inspected for structure and contains a clean initial-design branch at 316e9c5 and 12 tracked Markdown documentation files. Live workstation/repo was not accessed. No academic code copied, no installation or partition actions performed.

## Proposed workstreams

| Role | Responsibility | Authorization |
|---|---|---|
| 00 Master Architecture | ADRs, requirements, baseline approval, contract governance | Active |
| 01 Platform Setup | Preserve existing setup, install/validate target, report evidence | Previously authorized separately |
| 02 Mechanical Design | Parametric arm, rail, studio, tool and workspace study | Pending explicit design handoff |
| 03 Robotics & Control | Independent math, simulation motion, station transitions | Pending contracts/CDR |
| 04 Artistic Engine | Source processing and stroke planning | Pending relevant contract approval |
| 05 Tools & Materials | Attachment, contact-driven surface state | Pending contracts/CDR |
| 06 Studio & Visual Design | Geometry, visual identity, furniture and cameras | Pending geometry; concept work may be separately authorized |
| 07 Personality Engine | Character dialogue, events and canon | Pending relevant contract approval |
| 08 Rendering Engine | Blender replay and visual output | Pending record and geometry contracts |
| 09 Production Engine | Director, edit/audio/caption/export | Pending relevant contract approval |
| 10 Episode Orchestration | Config, lifecycle, recovery | Pending relevant contract approval |
| 11 Integration & Verification | Cross-system acceptance and release evidence | Pending workstream readiness |

Role IDs and file ownership are provisional until handoff. Chats do not automatically share state; versioned repository docs and explicit handoffs govern. Do not open parallel implementation work merely because documents exist. Master Architecture will provide copy-paste role prompts when authorized.

## Open items and immediate sequence

1. Owner applies DOC-003 after DOC-001 and DOC-002; verify baseline revision. Establish root scaffold and ignore policy separately.
2. Collect Platform Setup report and confirm compatibility; no live results assumed.
3. Review consolidated mechanical candidate and revised scope. Complete missing drawing details and quantitative collision/dynamic/interaction validation; approve geometry.
4. Review DOC-003 contracts and fixtures, approve or amend trial thresholds; review CDR.
5. Authorize dependent chats with assigned paths, branch/worktree, baseline revision, acceptance criteria and handoffs. Geometry-independent work may be approved earlier if its contracts suffice.
6. Integrate and verify; human reviews before release.

Prior effort ranges were planning estimates only; schedule and budget must be re-estimated after design and benchmarks. Open blockers: continuous collision/transition and contact dynamics not validated; ICD approval pending; platform report not received. No files on BART were modified by this documentation preparation.

Scope clarification: virtual simulation and animation only; no actual robot build, manufacturing CAD, physical actuator sizing or certification. Detailed virtual collision geometry and runtime verification remain required.
