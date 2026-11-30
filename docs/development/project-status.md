# Project status and work allocation

DOC-006 / revision 1.0.0 | 2026-11-29 | Master Architecture

| Area | Status |
|---|---|
| Architecture/CDR | DOC-001–004 accepted for implementation; historical CDR at `d4adf4793fc6e64bcb22f74cd9ec4c7a45c82485` |
| Platform/foundation | PLATFORM-001 and FND-01/FND-02 accepted and closed; DOC-005 baseline `a75ab390bab622e88eb7ee60ede38345c8386263` |
| Wave A | MECH-01, ART-01, PER-01/R1 accepted, integrated, pushed; 3/3 technical acceptance and merges |
| Integration | `a7c1667b29b514d89baef73e3eb97f11ac5c343e` / tree `49f8977254677c835887ee315c71143ee3750fb4`; 726 pytest + 48 contract checks pass on BART |
| Wave B | 03/05/06 plus 04 ART-02A–D and 11 INT-01 authorized only after DOC-006 commit, target verification, push and worktree setup |
| Standby | 01 dormant; 02/07 accepted, targeted support by explicit authorization only |
| Wave C | 08/09/10 gated; ART-02E/F gated on downstream interfaces |
| IRR/TRR/PRR | Full system gates pending; formal V1 acceptance 0/12 |

See [Wave A acceptance](reports/WAVE-A-001.md), [Wave B handoff](wave-b-handoff.md), [allocation](work-allocation.md) and [CDR](CDR-001.md). Record actual DOC-006 hash after commit and push. Retain accepted branch history. No shared contracts or geometry revision changed.

Open: MECH-I03 effort/velocity, runtime configuration review (offline SDF must not be launched), collision-pair policy, actual TCP/payload/contact, IK and continuous one-sided rail workspace, studio visibility and measured frame alignment, record/replay, actual ink, production benchmark, end-to-end QA and recovery. No physical machine or manufacturing engineering. Preserve coursework OS and other drives; no hardware upgrade until benchmark evidence. Future rail branches, chair, tool exchange, voice, LLM and advanced media deferred; no notepad. Human publication approval remains mandatory.
