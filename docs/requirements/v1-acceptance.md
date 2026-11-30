# V1.0 acceptance and verification plan

Revision 0.9.0 | Verification mapping; scope accepted. Runtime release evidence pending; see [CDR-001](../development/CDR-001.md). Artistic excellence is not a release blocker; technical correctness is mandatory within approved specifications.

| Test | Requirements | Acceptance evidence |
|---|---|---|
| V-01 Platform | SYS-003 | Setup report, version/driver tests, ROS/Gazebo/Blender/FFmpeg smoke tests, preserved course environment |
| V-02 Mechanical baseline | ROB-001–003, STD-002–004, TOL-001, INT-002 | Approved drawings, one-sided straight-rail coverage analysis without perimeter assistance, limits and frame alignment, tool calibration, cross-model consistency |
| V-03 Motion reliability | ROB-002–004 | FK/IK and trajectory tests, collision rejection, station transitions, continuous stroke tracking, infeasible command tests |
| V-04 Masterwork demo | ROB-003, ART-001, MAT-001 | Completed representative 2 × 1.5 m drawing without manual motion intervention; smaller and orientation fixtures verified |
| V-05 Art integrity | ART-002, ART-004, MAT-001, MAT-003, QA-002 | Compare intended plan, measured contact/pose and actual marks; no source reveal, invisible retouch or unintended deposition; replay matches authoritative state within approved tolerance |
| V-06 Character and studio | STD-001, STD-005, PER-001–002 | Wig, gallery, basic gestures and captions; approved persistent history; correct station interactions |
| V-07 Recording | REC-001–002, SYS-004 | Complete valid record with timestamps and actual states; independent Blender replay, aligned material and pose history |
| V-08 Director and render | PRD-001–002 | Automated edit plan, shot coverage, varied pacing, manual override, representative benchmark and resume test; human visual quality review |
| V-09 Export | PRD-003 | Playable full episode and vertical Short; captions, thumbnail, artwork and metadata; audio levels and sync checked |
| V-10 Orchestration | ORC-001–002 | Multiple substantially different episodes without code edits, including scripted non-art and template artwork; invalid config rejection; fault injection and recovery without rerunning valid upstream stages |
| V-11 Rights and publication | SYS-001–002, QA-001 | Asset provenance and editorial approval; no autonomous publication; no known release-blocking defects |
| V-12 Extensibility and process | ROB-005, STD-003, ART-003, TOL-002, MAT-002, PER-003–005, PRD-004, ORC-003, INT-001, DEV-001–002 | Contract reviews, mocks where useful, deferred capability boundaries; repository and test evidence; LLM-specific runtime tests deferred until implemented |

## Artistic vs technical classification

Accept valid but aesthetically weak composition, too many contours, limited shading, suboptimal stroke ordering, or imperfect artistic choices. Reject invalid or out-of-bounds commands, bad kinematics, unintended collisions, missing/unintended marks due to bugs, bad transformations, corrupt recordings, incorrect replay and sync errors. A deterministic planner may produce a valid but unattractive plan; a violation of its own specified behavior is a technical defect. No deliberate bugs or fabricated learning experiences. Record plan version and actual outcome for later comparisons.

## Release evidence template

For each test: ID, baseline commit, config/asset versions, environment, procedure, expected result and approved numeric tolerance, observed result, evidence path, pass/fail/block, issue link and reviewer. For visual quality: representative shots, chosen repeatable profile, render time/VRAM/storage and owner approval. Fix known release-blocking defects; do not claim zero defects. A failure requires correction or an explicit owner-approved scope change. No host corner/chair, voice, LLM, automatic tool exchange or advanced painting required at V1.

## Review gates

SRR (architecture accepted) → PDR (candidate mechanical design) → CDR (approved mechanical/interface baseline) → IRR (subsystem integration readiness) → TRR (end-to-end test readiness) → PRR (production readiness and release approval). PDR evidence is prepared; CDR accepted as implementation release only. [Wave A technical acceptance and repository regression](../development/reports/WAVE-A-001.md) complete; full IRR, TRR and PRR remain pending. Formal V1 acceptance 0/12; subsystem evidence is not a release pass.

PDR-007 adds [proposed mechanical verification criteria](../mechanical/specifications/MR-01-verification-proposal.yaml) and [verification plan](../mechanical/PDR-007.md); these are controlled trial targets upon CDR acceptance, not validated final tolerances or passed runtime tests.
