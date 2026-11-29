# Project status and work allocation

DOC-004 / revision 0.9.0 | 2026-11-28

| Area | Status |
|---|---|
| Architecture | All 12 ADRs accepted, including 006B and 012A; simulation/animation only |
| Documentation | Supplied snapshot 316e9c5; DOC-001–003 reconstructed and verified; live commit hashes not known; DOC-004 prepared for owner acceptance |
| Mechanical design | Preferred geometry and trial criteria identified for controlled implementation; no complete runtime validation |
| Interfaces | 12 ICDs, 22 record types, reference tests pass in documentation environment; controlled on owner CDR acceptance |
| Platform | Setup report outstanding; owner reports jsonschema unavailable locally |
| CDR | [CDR-001](CDR-001.md) ready for owner acceptance; permits implementation, not public production |
| Application implementation | Not started in reconstructed docs baseline; role 11 foundation is first authorized task after acceptance |
| IRR/TRR/PRR | Pending actual implementation and verification |

BART reported i9-10900KF, RTX 2080 Ti 11 GB, 64 GB RAM. Target Ubuntu 26.04 LTS, ROS 2 Lyrical, Gazebo Jetty, Blender NVIDIA acceleration, FFmpeg, Git, Python/C++; role 01 verifies actual versions, GPU and storage. Preserve old course environment; no unapproved disk or OS changes. No source copied from academic project. Git root `~/Mr_Robot_ws`.

## Immediate actions

1. Owner applies DOC-004 after DOC-001–003 and commits accepted baseline; verify checksums and report actual commit/branch. `jsonschema` missing locally is not waived; role 11 addresses isolated dependencies and reruns tests.
2. Continue role 01 independently; open role 11 foundation chat with its [prompt](role-prompts.md). Review/merge foundation before other worktrees branch from it.
3. Follow [allocation](work-allocation.md) and [role prompts](role-prompts.md) to start work in dependency order, initially mocks/pure logic where possible; no unvalidated environment execution.
4. Submit role handoffs and change requests to Master; perform IRR, TRR and PRR in sequence.

No runtime validation claimed. Open blockers: detailed virtual model/collision and continuous transitions, dynamic contact/trajectory tracking, camera visibility and renderer benchmarks, execution recording and end-to-end recovery. No physical manufacturing tasks. All future rail branches, host chair, switches, automatic exchange, voice, LLM and advanced media deferred. No notepad requirement. All development estimates are preliminary, not commitments.
