# STUDIO-01 — Cumulative review candidate

Role 06 / DOC-006 / interchange 1.0.0. This is a source-review handoff, not
Master acceptance or a runtime authorization. Baseline
`85f903ad0a9d2814da6cafd03f0f29ff253e9c24`; owner branch `feature/studio-design`.
Only `src/mr_robot_studio/`, `assets/studio/`, `assets/robot/`, `assets/tools/`
changed; no new dependencies. All generated geometry is original procedural
candidate work; no external assets or textures. Commercial rights/appearance
review remains pending. No approved collision or mechanics changes.

## Configuration

| Increment | Owner commit | Tree | Evidence |
|---|---|---|---|
| A | `dd24ab4d8c371b0c5fb0dad28e0bbd8797d4720d` | `6e6416ba1f8717cb3e951d697377f01afffaf8fd` | BART 65 studio tests, deterministic blockout |
| B | `0c8bd0696bfe43893cd1dce4672f2d4b283a7474` | `a179ccbbe0734038f13102751eb1ad7d885c3791` | BART 82 studio tests, deterministic styled assets |
| C | `4d5104a894e1a2dccf1e3fbfafbbed52d58a2d26` | `df80fe120b7aefc197773da7c0a447049eb12a66` | BART 108 studio tests, deterministic camera review |
| D | Pending owner commit | Supplied with incremental patch | Local 135 studio tests; target and native evidence pending |

All A–C owner reports include Python 3.14.4, pip check, 60 foundation pytest,
48 reference checks, Ruff, geometry/docs checks and clean milestone commit.
A–C reconstructed trees match exactly in review container. D local Python
3.13.5: 135 studio tests, 60 foundation tests and 48 reference contract checks.
Ruff not available locally. Native Blender/Gazebo not available locally.
See README for exact reproduction. D owner evidence must record commit/tree,
patch SHA, target lint, regeneration, actual native tool versions, all native
results and failures; never turn missing native evidence into a pass.

MR-01 rev 0.6.0 SHA-256:
`700c29e31b9155336e60f7488ddb282e731ce1b4c75c16df829ffdab7050ddef`.
Asset provenance and identities: `assets/studio/compatibility-v1/compatibility.json`
(33 pre-D asset artifacts, 14 OBJ/MTL pairs, 2,240 faces). It is not a full
repository inventory. Cumulative review patch must be independently applied
against DOC-006 and reconstructed tree compared to owner commit. Preserve branch
and clean worktree; no independent merge.

## Decisions submitted for Master disposition

| ID | Proposal / scope |
|---|---|
| STUDIO-D01 | Portable original OBJ/MTL; local SI right-handed Z-up; explicit transforms |
| STUDIO-D02 | Provisional blockout wood/plaster/metal/blank canvas palette |
| STUDIO-D03 | 0.85 m passive gallery display height, visual only |
| STUDIO-D04 | Front wall and ceiling omitted; 0.1 m shell outside interior |
| STUDIO-D05 | Cream/petrol/graphite/bronze provisional robot palette |
| STUDIO-D06 | Clustered curly wig within accepted envelope; no mount |
| STUDIO-D07 | Staggered oak planks and warm plaster; flat masterwork only |
| STUDIO-D08 | 24/35/32 mm lenses wide/detail/overhead; fixed anchors |
| STUDIO-D09 | 36 mm horizontal sensor, 16:9, centered principal point |
| STUDIO-D10 | 25 interior rays and conservative OBBs, not pixel visibility |
| STUDIO-D11 | 5e-6 m native face comparison; 2e-5 projection numerical error; not runtime tolerances |
| STUDIO-D12 | Isolated SDF 1.12 parser fixtures only; no simulation or collision assembly |

## Open limitations / downstream coordination

| ID | Status and proposed owner action |
|---|---|
| STUDIO-I01 | 03/Master: verified station approach/departure IDs and allowed operations; sentinels not dispatchable |
| STUDIO-I02 | Offline camera analysis complete in C; native projection and actual rendered visibility separate |
| STUDIO-I03 | D native import evidence pending; Gazebo parser pass does not prove mesh loading |
| STUDIO-I04 | 02/Master: wig envelope accepted, mounting gap unresolved; do not hide or fill gap without approval |
| STUDIO-I05 | D Python 3.14.4 target verification and Ruff pending |
| STUDIO-I06 | 05/03: replace nominal holder/pen visual binding with actual calibrated geometry; do not equate nominal tip and TCP |
| STUDIO-I07 | Styled studio flat masterwork only; 50 blockout configurations available; no live articulated canvas assembly |
| STUDIO-I08 | Owner/Master: final appearance and rights review pending |
| STUDIO-I09 | Overhead camera edge-on for all ten 90-degree canvas configurations |
| STUDIO-I10 | Detail corner clipping in six of fifty static configurations |
| STUDIO-I11 | Mock robot occlusion and wig clipping retained; no continuous coverage guarantee |
| STUDIO-I12 | 08/Master: native projection and rendering/lighting review; no Wave C implementation |
| STUDIO-I13 | Vertical video composition not implemented |
| STUDIO-I14 | Four unused styled-floor vertices; harmless to referenced faces in offline audit; preserve prior bytes |
| STUDIO-I15 | Gazebo native mesh loading, color/material fidelity and measured alignment not demonstrated |

## Contract and acceptance boundaries

- ICD-001: exact frame register, active child-to-parent transforms; plan not
  a right-handed 3D frame. Mesh local or world-baked as explicitly declared.
- ICD-006: geometry-bound station schema fixture only, permitted operations
  empty, unresolved approach/departure, signed rail coordinate [-1.3, 1.3] m,
  future reservations only. No junction control or verified station motion.
- ICD-009: visual assets and hashes support later replay; synthetic mock poses
  are not executed records, actual timestamps or measured transforms.
- ICD-010: nominal cameras only. Actual execution/contact/deposition remains
  authoritative. Blank canvas; no source-image reveal, repaired marks or
  renderer-created executed artwork. No EDL/render job or episode implementation.
- V-02, V-06, V-08, V-11 remain OPEN. No formal V1 pass inferred.

Role 11: use approved shared interpreter and explicit studio test path;
regenerate the four private bundles outside Git; distinguish native evidence
from offline tests. Role 08 coordination only: exact camera matrices and hashes
are available for later approved review, not an authorization to start Wave C.
Master controls acceptance, any corrective work, and subsequent integration.
