# Project status and work allocation

DOC-005 / revision 1.0.0 | 2026-11-29 | Master Architecture

| Area | Status |
|---|---|
| Architecture and CDR | DOC-001–004 committed; CDR-001 accepted for implementation at `d4adf4793fc6e64bcb22f74cd9ec4c7a45c82485` |
| Mechanical design | Controlled simulation geometry and trial targets; runtime validation pending |
| Interfaces | 12 ICDs / interchange 1.0.0; foundation validator and reference checks verified |
| Platform | [PLATFORM-001](reports/PLATFORM-001.md) accepted; no initial blocker |
| Foundation | [FND-01/FND-02](reports/FND-01-FND-02.md) accepted and closed; 60 pytest and 48 reference checks pass on BART |
| Common baseline | `develop` local/remote verified at `7d725d74d1dedeac46f57f6552156b0c6f7023bb` before DOC-005 |
| Wave A | 02/04/07 authorized after DOC-005 commit, checks and push; worktrees not yet confirmed |
| Waves B/C | Not yet authorized; 03/05/06 then 08/09/10 subject to review |
| IRR/TRR/PRR | Pending; formal V1 acceptance 0/12 |

## Immediate actions

Apply DOC-005 on develop, run manifest and foundation tests, verify clean state and push. Record actual resulting commit, create Wave A worktrees from it, start separate chats with complete prompts and actual baseline. See [Wave A handoff](wave-a-handoff.md). Role 01 dormant; Role 11 foundation complete, later integration gated. Master controls documentation and changes. No submodules. No actual product simulator validation yet.

Preserve coursework OS and other drives. No production capacity or upgrade conclusion until representative tests. Open engineering work: model/collision and continuous transitions, dynamic contact/tracking, camera visibility, rendering benchmarks, recording and end-to-end recovery. No physical manufacturing tasks. Future rail branches, chair, automatic exchange, voice, LLM and advanced media deferred; no notepad. See [platform baseline](platform-baseline.md), [allocation](work-allocation.md) and [CDR](CDR-001.md).
