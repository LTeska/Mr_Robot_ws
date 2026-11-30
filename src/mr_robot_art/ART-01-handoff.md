# ART-01 — Artistic Engine subsystem handoff

Status: candidate for Master Architecture review after owner verifies ART-01F
and records its commit. Not integrated or V1 release accepted.

## Authority and scope

- Role 04; `feature/art-engine`; `~/Mr_Robot_worktrees/art` on BART.
- Approved DOC-005 architecture baseline `a75ab390bab622e88eb7ee60ede38345c8386263`.
- Interchange 1.0.0; ICD-001, ICD-003; V-04, V-05, V-12 remain open.
- Geometry authority: `docs/mechanical/specifications/MR-01-mechanical-candidate.yaml`,
  SHA-256 `700c29e31b9155336e60f7488ddb282e731ce1b4c75c16df829ffdab7050ddef`.
- Exclusive write scope: `src/mr_robot_art/`; no shared changes or dependencies.

| Increment | Owner-confirmed commit | Owner BART art tests |
|---|---|---:|
| ART-01B | `75a7aa153b467f3e03332ae4b51d3b34dc7bec89` | 77 |
| ART-01C | `55c139fb83ab971d3d618dad09091856f2c8deb5` | 146 |
| ART-01D | `1f2613875ca6aeda57b34f8f9883584df716cfd2` | 257 |
| ART-01E | `1986a52e8c72a870e68bb9f08816da96d294ca07` | 328 |
| ART-01F | pending owner commit | pending (352 expected) |

## Deliverables and decisions

- `mr_robot_art/mapping.py`: centered aspect-preserving pixel-center affine.
- `mr_robot_art/contours.py`: independent binary marching squares, four-connected
  foreground, deterministic closed contour ordering, including holes.
- `mr_robot_art/lettering.py`: independently authored 43-glyph uppercase,
  numeric and punctuation repertoire; multiline centered layout.
- `mr_robot_art/plans.py`: Level 1 plan assembly; exact source bytes/hash/count,
  trusted caller approval, approved geometry hash/presets, declared tool/media
  compatibility, deterministic identifiers, shared V1 validation.
- `mr_robot_art/handoff.py`: original synthetic sources, two source types across
  five canvas presets and both orientations, canonical JSON and planned-only SVG.
- `tests/`: package-local unit, contract, fault and reproducibility tests.
- README: public entry points and explicit test/generation instructions.

These are selected subsystem implementation policies, not new ADRs. No prior
academic implementation or external art/font assets were imported. The test tool
is derived from the shared reference fixture, with a real hash-bound placeholder
artifact replacing its fake geometry reference. It is not a mechanical design.

## Reproduction and evidence

From the assigned worktree, using the shared interpreter without installing packages:

```bash
cd ~/Mr_Robot_worktrees/art
source ~/.venvs/mr_robot_develop/bin/activate
python -m pip check
PYTHONPATH="$PWD/src/mr_robot_art:$PWD/src/mr_robot_interfaces" \
  python -m pytest -q src/mr_robot_art/tests
python -m ruff check src/mr_robot_art
PYTHON="$VIRTUAL_ENV/bin/python" bash scripts/check_foundation.sh
PYTHONPATH="$PWD/src/mr_robot_art:$PWD/src/mr_robot_interfaces" \
  python -m mr_robot_art.handoff --repo-root "$PWD" \
  --output "$HOME/Mr_Robot_ART01F_fixtures"
```

Owner BART evidence through ART-01E: Python 3.14.4, 328 art tests, 60 foundation
unit tests, 22 positive records, 21 negative mutations, 5 arithmetic/cross-record
checks, dependency consistency and Ruff passed. ART-01F sandbox evidence:
Python 3.13.5, pytest 9.0.2, 352 art tests (24 new), 60 foundation tests, all
48 reference checks and documentation manifest passed. Sandbox used reconstructed
file contents, not BART Git objects; Ruff unavailable there. ART-01F owner results
are not yet known. The 24 new tests cover 20 exported cases, inventory/hash checks,
cross-process exact file reproduction, existing-destination rejection and failure
without a completion manifest. Preview coordinate checks test display projection,
not a runtime geometric tolerance.

## Downstream handoff

Roles 03/05/10/11: use the generated directory as the artifact bundle root. Read
`manifest.json` as local evidence, not a new wire schema. `plans/*.json` are actual
interchange records. Verify source paths and hashes, validate the records before
acting, and preserve the ordered stroke and point sequences. Between strokes,
pen-up travel is required; never connect strokes as contact. Role 03 must evaluate
reachability, tool normal, speed, limits and collision; Role 05 owns actual contact
and compatible tool calibration; Role 10 must retain provenance and geometry
context, coordinate approval and lifecycle; Role 11 verifies adapters and actual
execution/replay. Synthetic IDs are fixture-only; no runtime binding is implied.
Roles 00/11 may inspect SVGs; they are planned artwork only, not rendered actual marks.

## Limitations and requested decisions

- ASCII binary raster only, not general PNG/JPEG/grayscale ingestion. The synthetic
  fixtures establish the bounded first milestone, not full V1 image reproduction.
- Lettering lacks lowercase, Unicode, kerning and automatic wrapping. No Level 2/3
  implementation; Level 4 rejected. No ink, robot motion, renderer repair or posting.
- Source authorization is a trusted caller assertion, not authenticated rights review.
- Geometry reader is deliberately pinned to the exact approved YAML revision. A
  changed authority requires reviewed adaptation/retest. Geometry hash is external
  evidence because the current plan schema has no field for it.
- Mock pen and requested speed are not an approved runtime tool or speed. No live
  attachment/calibration, motion feasibility, contact, material replay or visual QA.
- Generated fixture manifest is package-local evidence only; no schema changes.
- Master: review bounded ART-01 handoff, confirm fixture use and integration order;
  decide scheduling of general image decoding, rights intake, real tool binding and
  shared registration with Roles 01/05/10/11. Do not close V-04/V-05/V-12 on mocks.
- After BART validation, commit only the assigned subsystem files. No independent
  merge into develop. Send final commit, test output and generated bundle to Master
  Architecture; downstream work remains subject to its authorization.
