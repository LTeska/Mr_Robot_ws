# WAVE-A-001 — Subsystem and integrated repository acceptance

DOC-006 | 2026-11-29 | Master Architecture. Technical milestone acceptance, not V1 release acceptance.

## Configuration and evidence

Common DOC-005 baseline `a75ab390bab622e88eb7ee60ede38345c8386263`; interchange 1.0.0. Owner-controlled merge sequence MECH → ART → PER on isolated `feature/wave-a-integration`, then fast-forward to `develop`. Local and remote develop confirmed at `a7c1667b29b514d89baef73e3eb97f11ac5c343e`, tree `49f8977254677c835887ee315c71143ee3750fb4`. Owner output: all three feature heads matched accepted commits, clean worktrees retained. 42 additions, 5,003 lines, no changes to baseline files. Review archive SHA-256 `a123da8fd6db7d6a418cca8189732671fffb5e51931b3251f5924f7cb15c6192`; Master verified archive, HEAD and tree in preparation of DOC-006. Archive origin is a local clone, not proof of live remote state; remote evidence is owner output.

| Milestone | Accepted commit | Merge commit (short) | Files / additions | Status |
|---|---|---|---|---|
| MECH-01B–G | `1f9d289ada1864d68e9be660714ddd37d490d44d` | `bed25f9` | 18 / 2370 | Accepted; offline only |
| ART-01A–F | `e066fb560447e3f218b7327010890d55135f1be6` | `b817e66` | 13 / 1736 | Accepted; synthetic plans only |
| PER-01 / R1 | `093da667f6ae71c21e490b390d1601b6df60d64e` | `a7c1667` | 11 / 897 | Accepted; standalone only |

## BART integrated regression (owner output)

| Check | Result |
|---|---|
| Shared Python 3.14.4, pip check | Pass |
| Foundation pytest | 60 passed, 0.40 s |
| Art + personality pytest | 396 passed (352 + 44), 3.91 s |
| Mechanical Python 3.14.4, pip check | Pass |
| Mechanical pytest | 270 passed, 14.02 s |
| Reference contract checks | 22 positive, 21 negative, 5 cross-record/arithmetic |
| Ruff | Pass, shared and mechanical |
| Mechanical regeneration | 150 artifacts / 50 configurations, manifest exact match |
| Docs manifest, Git whitespace, clean integration tree | Pass |

726 pytest tests and 48 reference checks, total 774; counts exclude additional parser/fixture/lint checks. No system-level functional connection inferred. Reproduce with the commands in [Wave B handoff](../wave-b-handoff.md). Shared and mechanical environments remain isolated. Root pytest alone discovers foundation tests only.

## Mechanical acceptance

Source: [MECH-01F engineering handoff](../../../design/MECH-01F-handoff.md), final MECH-01G owner report and Master review. The committed handoff predates final owner results; this record supersedes its pending status. Final mechanical tree `9ab085dba6565a9dc354c1c6fe7aaef9f6bfeaed`; review archive SHA-256 `182b8135527d3402aff534d31c0c5c08a021ffb30e2bafb1b0541babadc6b59e`, patch `757abe94a93a5b9caba129d04ebe82ff72a89a599b0bdedef7fcd26d57447389`, fixture SHA256SUMS `0c7305736b17ec996a153cfec29af75a7b5c920789251c0295839106f209f9bb`. Master review reconstructed exact tree, checked 14 manifest entries and six reports, regenerated 150 artifacts; reported BART 289 independent arm pose and 418 generated-model comparisons, 50 native SDF parser checks Valid (SDFormat 16.1.0). No dynamic execution.

- MECH-DEP-001: PyYAML 6.0.3 approved, installed and verified in dedicated mechanical Python 3.14.4 environment, with existing pytest 9.0.2/Ruff 0.11.13. Safe parsing only after exact-byte geometry and seed checks. No shared pin change.
- MECH-DEC-001: approve exact 16-frame register and transform conventions in engineering handoff, 7 independent coordinates `s`, `J1`–`J6`, active child-to-parent composition, SI and right-handed frames. `nominal_tool_tip` is unloaded; actual `tool_tip` comes from calibration and measured compliance. SDF implicit robot frame follows carriage, not stationary rail. Canvas fixed relative to rail reference for configured tilt. Wig reference is envelope center.
- MECH-DEC-002: approve private `mr01-offline-kinematics/1` and `mr01-offline-mechanical-properties/1` formats, not interchange amendments or separate geometry authorities.
- MECH-DEC-003: approve native SDF 1.12 structural inspection candidate, static studio and articulated robot, world-connected prismatic joint. No plugins/controllers, no approved effort/velocity limits, unresolved collision overlaps. DO NOT launch this candidate dynamically; zero pose not validated park pose. Role 03 must develop separately reviewed runtime configuration.
- MECH-I01 / MECH-DEC-004: miniature clip exact union implemented both orientations; preserve canonical positions, provisional collision proxies and robot-to-clip checks. No blanket collision suppression; final pair policy open.
- MECH-I02 / MECH-DEC-005: approved virtual wrist distribution three 4 kg bodies, coincident COM, 0.01936 kg m² each principal axis, aggregate 12 kg / 0.05808 kg m² per axis. Moving mass seed 185.84 kg = 184.80 kg Role 02 + 1.04 kg temporary removable payload (1 kg holder, 0.04 kg pen). Robot coupling 1.5 kg owned by 02. Role 05 replaces temporary payload, never supplements it. Ledger and aggregated tensors describe same mass, not additive. Articulated dynamics not established by conservation.
- MECH-DEC-006: offline absolute component tolerances 1e-12 m, dimensionless rotation, kg, kg m² respectively; relative tolerance zero. Not runtime tracking/contact/clearance tolerances.
- MECH-I03 OPEN: Role 03 establishes trial effort/velocity limits and verifies holding, acceleration, braking, travel, drawing and contact; log effort/saturation/tracking. No real actuator ratings or unlimited effort to conceal faults.

Geometry SHA-256 `700c29e31b9155336e60f7488ddb282e731ce1b4c75c16df829ffdab7050ddef`; dynamics seed `85bb63ed8e9a8cb2979558b739ac950926fef056178a11ad34ca7cf586ac74ad`. No amendments. V-02/V-12 remain open.

## Artistic acceptance

Source: [ART-01 handoff](../../../src/mr_robot_art/ART-01-handoff.md), final evidence report and Master review. Source archive `10f1273b89728cc1838a674b146fe99d391f266a6533da8440e70e545ae1099b`; BART fixture archive `f54232e9ca83b4e2136a00dd77e7564476908d1a20126e9a0cf44ce999dfe2c5`; fixture manifest `81dd44b452949b9f6e9c53e188c24d61e8a833d191ca3221e6f66dea106ce35a`. Fixture reference commit `1986a52e8c72a870e68bb9f08816da96d294ca07` distinct from accepted ART-01F. Master verified 352 tests, 511 extra nonblank 3x3 topology cases, 48/48 regenerated bundle files, 20 plans / 386 strokes / 2184 points, five presets both orientations, five original sources, 20 planned-only SVGs. No dependencies added.

ART-DEC-001–009 approved: intent distinct from execution/deposition; deterministic binary marching squares with four-connected foreground; 43 original geometric glyphs; trusted source approval and exact byte verification distinct from rights audit; planned-only SVGs; narrow hash-bound preset reader; deterministic topology and content-derived IDs; private synthetic fixture bundle. No runtime tool or motion claims. Fixtures approved for authorized roles 02/03/05/10/11; mock pen not actual tool. No renderer source reveal or hidden repair. V-04/V-05/V-12 remain open. ART-02A–D authorized only after DOC-006 gate; actual tool binding and executed comparison deferred pending downstream evidence.

## Personality acceptance

PER-01 `0fc9a7081982cfbf8aa24d0de74b7d859d0fa79a`, corrected R1 accepted above; incremental patch SHA-256 `d3bc00c175c633a83baa3154bcb9aff572502c8ef5fa7683d672c4ff1f228191`. [Personality README](../../../src/mr_robot_personality/README.md) describes API; final owner handoff supersedes historical pending status. Master reviewed 44 tests, concurrency and transaction rollback. PER-CR-001 CLOSED: reject overlapping unresolved faults; sequential fault/recovery supported. PER-CR-002 CLOSED: inspect and approve exact staged proposal plus explicit episode identity (null permitted when appropriate), verify both within transaction; incomplete/mismatched review fails without state change. PER-DEC-001–005 approved: local SQLite revisioned canon, ordered deterministic batches, mock named gestures, subsystem-local tests, explicit approval. Draft events and synthetic mock approvals are not actual execution approval. Authentication and execution-source resolution remain Role 10 obligations; actual gesture catalog/feasibility Role 03. Seven scripted cases, one unresolved fault, no live streaming, voice, LLM or autonomous publishing. V-06/V-07/V-12 remain open.

## Remaining gates

All Wave A corrections closed. IRR for full system, TRR, PRR remain pending; formal V1 0/12 (including V-01 evidence not separately recorded as formal release pass). No live dynamic simulation, one-sided workspace proof, continuous collision-free motion, actual TCP/calibrated contact, deposited ink, runtime recordings, Blender replay or production QA demonstrated by this milestone. Role 03/05/06 runtime coordination and Role 11 regression tooling next. Role 02/07 standby; do not alter accepted branches without explicit support authorization. Preserve all histories. See [Wave B handoff](../wave-b-handoff.md).
