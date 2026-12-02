# ART-02A–D — Engineering handoff

Status: implementation evidence for owner verification and subsequent Master
Architecture review. This document does not grant final subsystem acceptance.
The final ART-02D commit/tree, BART test counts and fixture manifest checksum
must be supplied in the external final evidence report after owner verification.

## Controlled configuration

- DOC-006: `85f903ad0a9d2814da6cafd03f0f29ff253e9c24`
- Branch/worktree: `feature/art-engine-02`, `~/Mr_Robot_worktrees/art-02`
- ART-02A: `86bf0467a364b2e299250a7025b39a9eb03ff26c`
- ART-02B: `6a1a920a1a27ee813d467dcc1d17547877351461`
- ART-02C: `5f5da075cd8f63937481224544e92f5f5b1aee29`
- Exclusive write scope: `src/mr_robot_art/`
- ICD-001/003, interchange 1.0.0; V-04, V-05 and V-12 remain open.
- Geometry SHA-256: `700c29e31b9155336e60f7488ddb282e731ce1b4c75c16df829ffdab7050ddef`

## Implementation and verification boundary

A: bounded local PNG/JPEG ingestion, strict format and metadata preflight,
explicit EXIF orientation, unmanaged 8-bit sample policy and white alpha
compositing. B: integer grayscale, inclusive thresholding, original encoded
pixel-to-canvas affine, validated deterministic art plans and processing evidence.
C: opt-in exact and certified bounded simplification; default is unchanged B.
D: replay-bound planning workload evidence and separate synthetic fixture bundle.
No shared schema changes, actual tool calibration or execution records.

Owner-verified prior increments: A 80 tests, B 67 tests, C 541 tests, retained
ART-01 352 tests (1,040 total at C); 60 foundation tests, 48 reference checks,
Ruff and dependency consistency passed. ART-02A-CR-001 corrected indexed PNG
palette/transparency validation and added boundary tests. ART-02C-CR-001 corrected
test lint findings without suppressions or reduced coverage. Both closed at
subsystem level following owner verification. Final Master review pending.

Preserve the ART-01 accepted commit `e066fb560447e3f218b7327010890d55135f1be6`,
original branch/worktree, and all 48 fixture files. Accepted ART-01 fixture
manifest SHA-256: `81dd44b452949b9f6e9c53e188c24d61e8a833d191ca3221e6f66dea106ce35a`.

## Dependency and security boundary

ART-02-DEP-001: Python 3.14.4, dedicated `~/.venvs/mr_robot_art`, Pillow 13.0.0,
retained foundation pins. Approved wheel digest:
`e91c2b1cbeae768c98752e67e717e283d68dae45717b41f2d91eaee648e37b7d`.
Owner qualification archive digest:
`1a4ab26b850e9d00ce632fc2d0a1e5049011556916bfc379ceb59aa594b95c18`.
The shared and mechanical environments remain unchanged. No other new dependency.
SEC-ART-001 (libpng 1.6.58, CVE-2026-46675) and SEC-ART-002 (libjpeg-turbo 3.2.0,
CVE-2026-75466) remain open under restricted residual-risk acceptance. Not
remediated or formally unreachable. Reassess at ART-02 acceptance, before V1
production authorization, updated wheels or relevant new advisories. This report
is not that reassessment. Trusted local sources and internal fixtures only;
no network during decoding, external acquisition, audience submissions,
unrelated formats or FreeType processing. A venv is not a security sandbox;
untrusted imagery requires additional isolation, resource enforcement and review.

## Downstream evidence and obligations

- 03 Robotics: ordered, bounded intent strokes, source affine, workload estimates;
  independently determine reachability, collision and motion feasibility.
- 05 Tools: synthetic compatible tool fixture only; actual calibration, contact
  and material deposition remain outside ART-02A–D.
- 10 Orchestration: retain source, approval, plan, processing sidecar, selected
  tool definition and workload evidence; no automatic acquisition or posting.
- 11 Integration: explicitly use qualified artistic interpreter, reproduce
  ART-01 and ART-02 bundles, verify artifact references, validate plans and
  compare replayed processing/metrics. No interpreter fallback.
- 00 Master: review final source and BART evidence, reassess dependency risks,
  record decisions in DOC-007, authorize controlled integration separately.

Local evidence manifests and workload/processing sidecars are not new wire
record types. The mock geometry is an explicitly nonphysical placeholder.
Previews contain only planned polylines, not actual marks or renderer repair.

## Limitations

No automatic resizing, general color management, adaptive thresholding or
untrusted-input support. Resource limits reject many full-resolution photos;
conservative simplification can retain points. Workload measurements use
represented coordinates and approximate Euclidean arithmetic, not runtime
measurements. Fixture reproducibility is scoped to a fixed encoder/decoder
configuration; differing codec versions can change encoded bytes and identities.
No Level 2/3 implementation, Level 4 rejected; ART-02E/F, live simulation,
Wave C and independent merging into develop remain unauthorized.
