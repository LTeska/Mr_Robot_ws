# Mr. Robot Artistic Engine — ART-01B

Baseline: DOC-005, `a75ab390bab622e88eb7ee60ede38345c8386263`.
Interchange 1.0.0; ICD-001 and ICD-003. Owner: Role 04.
Controlled geometry rev 0.6.0 SHA-256 at this baseline:
`700c29e31b9155336e60f7488ddb282e731ce1b4c75c16df829ffdab7050ddef`.
This digest is baseline evidence, not a separate runtime geometry authority.

## Scope

`PixelCenterMapping` implements an immutable centered, uniform, nonrotated
fit of the entire raster pixel footprint onto explicit active canvas dimensions
in metres. For width/height `nx, ny`, and active surface `W, H`,
`s = min(W/nx, H/ny)` and `[a,b,c,d,e,f]` is
`[s,0,-s*(nx-1)/2,0,-s,s*(ny-1)/2]`. Row zero maps toward positive v.
The exact affine is applied to integer source indices and exported by
`to_record()` in the schema's `image_mapping` shape. This is a planner policy,
not a new ICD rule. Invalid inputs and out-of-bounds points raise the shared
`ContractError` with `INVALID_INPUT`; no silent clipping.

The mapper does not select or verify a physical canvas; the later plan producer
must verify geometry against the shared authority and obtain active dimensions
from its configuration. Tests exercise the documented preset dimensions as
fixtures only. There is no image decoder, contour generation, lettering, plan
publication, motion, actual ink, or simulator integration in this increment.
No third-party art assets or academic implementation code are used.

## Reproduction on BART

No new dependencies or editable installs. Use the existing shared foundation
interpreter with worktree-local Python import paths (do not source ROS).

```bash
cd ~/Mr_Robot_worktrees/art
source ~/.venvs/mr_robot_develop/bin/activate
PYTHONPATH="$PWD/src/mr_robot_art:$PWD/src/mr_robot_interfaces" \
  python -m pytest -q src/mr_robot_art/tests
python -m ruff check src/mr_robot_art
PYTHON="$VIRTUAL_ENV/bin/python" bash scripts/check_foundation.sh
```

Local tests cover the reference art_plan affine, asymmetric orientation, nine
canvas size/format combinations, three image orientations, singleton axes,
malformed dimensions/indices, numeric underflow, and repeatable serialization.
The reference plan mutation is a mock schema/semantic test only; placeholder
source hash is not publication provenance. Floating-point comparison tolerances
in tests are numerical test assertions, not new mechanical acceptance limits.
Root pytest/package registration remains Role 11's responsibility.

Sandbox evidence: Python 3.13.5, pytest 9.0.2, jsonschema 4.26.0; 77 mapping
cases passed, 60 foundation tests passed, 22 positive + 21 negative + 5
cross-record/arithmetic checks passed; documentation manifest 146/146 verified.
Ruff unavailable in sandbox; owner must run approved Ruff and all tests on BART.
This increment does not close ART-01 or any V1 release gate.

## ART-01C — Binary raster contour planning

Preceding owner-verified commit: `75a7aa153b467f3e03332ae4b51d3b34dc7bec89`
(ART-01B). BART evidence: 77 art tests, 60 foundation tests, 48 contract checks,
Ruff and clean worktree after commit.

`plan_binary_contours(rows, canvas_width_m, canvas_height_m)` accepts a nonempty
rectangular tuple/list of strings (`1` foreground, `0` background; top row first).
The immutable `RasterContours` result contains the mapper, version
`binary-contour-0.1.0`, and ordered closed paths of `(u_m, v_m)` points.
Each path is one intended contact stroke; transitions between paths require a
lift by downstream execution. This is not a complete interchange record.

The algorithm traces the 0.5 isovalue by marching squares with zero-valued
virtual exterior samples. Diagonal foreground samples remain disconnected at
ambiguous cells (four-connected foreground). Every crossing is represented on
an exact doubled-integer grid, each cycle starts at its smallest (row, column)
vertex, and its first neighbor is the lexicographically smaller choice. Cycles
are sorted by their start, not by estimated travel time. No winding/fill meaning
is assigned. Half-integer contour vertices are not pixel centers: the same
ideal centered uniform affine is evaluated with exact rational dimension ratios
and rounded once to float, avoiding boundary overshoot due to cancellation in
rounded coefficients. The exported pixel-center coefficients remain unchanged;
re-evaluation of those rounded coefficients at a contour vertex can differ by
floating-point roundoff. This is a numerical implementation choice, not a new
contract tolerance. No clipping or invented offsets are applied.

Blank, malformed, oversized (>262144 pixels), or numerically collapsed rasters
are rejected with INVALID_INPUT. An inconsistent contour graph is INTERNAL.
An isolated foreground pixel gives a four-segment diamond outline, not a dot
or point-only mark; no pressure effects are implied. The contour planner does
not support arbitrary open vector paths, grayscale, anti-aliasing, image file
decoding, fill, thinning, smoothing, simplification or lettering. Small-scale
contours may be infeasible for the simulated robot; no claim of feasibility is
made. No stroke is split to make it feasible. The size cap and topology rules
are versioned local planner policies, not architecture or mechanical limits.

Reproduce with the same commands above. Tests cover known contours, holes,
orientation, disjoint cycles, diagonal ambiguity, all approved canvas format
fixtures, malformed input, numeric collapse, fault injection, a mock interchange
record and deterministic serialization across Python processes. One exhaustive
test checks the crossing oracle on all 511 nonblank 3x3 rasters. The reference
fixture adaptation is not publishable provenance. Full source decoding, real
artifact hashes, controlled canvas selection, tool/medium compatibility and
complete art_plan generation remain future ART-01 work. No new dependencies,
no historical academic code, no actual ink or simulator calls.

## ART-01D — Basic geometric lettering

Preceding owner-verified commit: `55c139fb83ab971d3d618dad09091856f2c8deb5`
(ART-01C). BART evidence: 146 art tests, 60 foundation tests, 48 contract checks,
Ruff and clean worktree after commit.

`plan_lettering(text, canvas_width_m, canvas_height_m)` returns immutable
`LetteringStrokes` (active dimensions, ordered canvas-local paths, and version
`geometric-lettering-0.1.0`). It uses original 4 x 6 integer-cell polylines,
with character advance 6 and line advance 9. Supported repertoire is A–Z,
0–9, `. , ! ? - : '` plus ASCII space and LF. Each line is centered within
its nominal width and the whole text block fits uniformly into the explicit
canvas dimensions. For longest line length N and L lines, the nominal block
is (6N-2) x (9L-3). Explicit whitespace consumes layout area, including blank
lines and leading/trailing spaces; no automatic wrapping, normalization,
rotation, clipping or case conversion. Y is inverted into canvas-local +v.
The centered fit uses exact rational dimension ratios and rounds coordinates
once to floats. Distinct logical vertices may not collapse to one coordinate;
shared glyph junctions and closed paths are intentionally allowed. All strokes
are ordered by line, character and glyph path; lift between paths. Punctuation
marks use short intentional line segments, not point-only marks.

Blank, malformed, unsupported, nonfinite, numerically collapsed, or oversized
text/dimensions are INVALID_INPUT. Local text limits: 4096 characters including
whitespace and 128 lines; these are implementation limits, not ICD limits.
Malformed internal glyph geometry is INTERNAL. No external fonts, dependencies,
source publication or simulated motion. Fit is a nominal cell-box fit, not
optical centering, typographic kerning or a minimum executable glyph size.
Lettering does not use a raster affine; ICD-003 permits `source_kind=lettering`
without `image_mapping`. The mock interchange test uses the reference fixture's
placeholder artifact identity; real artifact provenance and tool/geometry
compatibility are still required for ART-01E. Reproduce with the commands above.

## ART-01E — V1 plan assembly

`build_art_plan` accepts an explicit repository `Validator`, artifact bundle root,
`SourceApproval(path, sha256, bytes, source_kind, approved)`, episode/canvas IDs,
canvas preset and orientation, expected geometry hash, a validated `tool_definition`,
medium ID, positive nominal speed in m/s, and optional autonomy level (default 1).
It returns a new `art_plan` dictionary validated with `validate_v1_request`.
Use the shared `canonical_bytes` for persistence. No I/O writes or motion occur.

Source approval is a trusted caller assertion tied to exact bytes and source kind;
not a license check or authenticated credential. The caller must keep approval
and license evidence separately and preserve the bundle source unchanged.
Raster source format is ASCII rectangular 0/1 rows separated by LF, with optional
single terminal LF; lettering is exact ASCII text including spaces/newlines.
Neither format is a general-purpose image decoder. No silent text normalization.
Size limits follow the underlying planners (including raster line separators).

Canvas dimensions come from the exact DOC-005 geometry authority, not copied
constants. The narrow preset-block reader is hash-gated and is NOT a general YAML
parser. Changed geometry requires review and a new supported digest. Canvas ID
is caller-assigned; active canvas identity and tilt remain runtime obligations.
The tool definition must declare `draw` and the `black_ink` medium (fixture wire
IDs, pending role 05 integration). The caller supplies the selected/preinstalled
tool; this layer checks declared compatibility, not actual attachment/calibration,
tool geometry artifact contents, motion feasibility or deposition. Nominal speed
is supplied explicitly; no feasible speed is inferred or promised.

Plan identity is SHA-256 of canonical JSON containing assembly version, geometry
hash, tool definition and all output fields except plan_id; strokes are numbered
in deterministic plan-local order. No seed is needed. The schema has no geometry
hash or authorization field: preserve those inputs in the episode context.
The record itself contains the exact source path, byte count and hash; consumers
must revalidate the artifact before use. Repeated input produces identical bytes
in the reference Python environment. Revisions are not silently substituted.

Tests use original synthetic source bytes and the shared reference tool definition
(mock, not a live tool; its geometry artifact is a placeholder). No new dependencies.
ART-01F will provide persisted example bundles and handoff evidence.

## ART-01F: portable synthetic fixture handoff

From the repository root, using the approved shared interpreter (no new installs):

```bash
source ~/.venvs/mr_robot_develop/bin/activate
PYTHONPATH="$PWD/src/mr_robot_art:$PWD/src/mr_robot_interfaces" \
  python -m mr_robot_art.handoff --repo-root "$PWD" \
  --output "$HOME/Mr_Robot_ART01F_fixtures"
```

Choose a new output directory for every run; the generator refuses an existing
one. The directory contains five original synthetic sources, twenty canonical
`art_plan` records, twenty SVG planned-only previews, a mock tool definition and
nonphysical placeholder geometry, and a local completion manifest. The manifest
is not an interchange record. It binds artifact paths and hashes to each case,
records the approved geometry identity, and describes synthetic approval scope.
A missing completion manifest means generation did not finish successfully.
The reference commit in the manifest identifies ART-01E, not a live Git query.

Preview line widths are display-only; the previews do not represent contact,
actual ink, feasibility or calibrated rendering. No tool geometry, speed,
attachment, source publication rights or execution has been accepted by this
fixture generation. See [ART-01 handoff](ART-01-handoff.md) for evidence and
remaining integration gates. Do not commit generated bundles.

## ART-02A — Restricted PNG/JPEG ingestion

DOC-006 baseline `85f903ad0a9d2814da6cafd03f0f29ff253e9c24`;
ART-02-DEP-001 authorizes Pillow 13.0.0 only in `~/.venvs/mr_robot_art`
(Python 3.14.4), retaining approved foundation pins. Wheel SHA-256:
`e91c2b1cbeae768c98752e67e717e283d68dae45717b41f2d91eaee648e37b7d`.
SEC-ART-001/002 remain open under restricted residual-risk acceptance. Trusted
local approved sources and original internal fixtures only; no audience inputs,
automatic external acquisition, unrelated decoders or FreeType/font processing.
No networking in this module; offline operation must also be enforced by the
operator. A venv and input limits are not process isolation or a security sandbox.

Import `decode_approved_image` explicitly from `mr_robot_art.image_ingestion`.
The accepted ART-01 package import and planner remain unchanged and do not
require Pillow. The API takes `bundle_root: Path` and the existing raster
`SourceApproval`; checks exact original byte count/hash before decoding, then
returns immutable `DecodedImage`. File extension is not authoritative. The
result contains row-major opaque RGB bytes, original and normalized dimensions,
EXIF orientation, integer affine mapping original encoded pixel centers to
normalized pixel centers, original source reference and actual codec versions.
`processing_record()` returns local versioned provenance including RGB digest,
limits and alpha policy; not a wire record. ART-02B must compose the orientation
affine with canvas mapping, retain original provenance and bind configuration
into plan identity. This increment does not emit an art_plan or change schemas.

Policy `trusted-image-ingestion-0.1.0` (local, not architecture limits):

- 8 MiB encoded bytes; each dimension 1..4096; at most 262144 pixels; no resize,
  crop or resampling. Metadata <= 64 KiB per item and 256 KiB total, at most
  8192 structural markers/chunks. PNG compressed scanline size bounded separately.
- Only single-image PNG and baseline/progressive 8-bit grayscale/RGB JPEG.
  PNG supports grayscale (including packed low-bit-depth), palette, RGB and
  their supported transparency forms, max 8 bits per sample. PNG chunks limited
  to IHDR, PLTE, tRNS, sRGB, eXIf, IDAT and IEND; rejects ICC, gamma/chromaticity,
  text, ancillary extensions and APNG, even a single-frame animation marker.
  JPEG allows JFIF/EXIF plus the supported frame/scan/table/restart structures;
  rejects ICC, XMP, MPF, comments, other APP markers and CMYK. This is a narrow
  subset of otherwise valid PNG/JPEG, not a universal image importer.
- EXIF orientation 1..8 honored via explicit integer coordinate permutation
  (including metadata-declared reflection); missing orientation defaults to 1.
  Narrow IFD0 validation, duplicate/invalid orientation rejected; other EXIF
  tags ignored, no recursive EXIF traversal. No color-management transformation.
  Treat permitted RGB values as unmanaged display samples; ignore sRGB intent.
- White alpha composite, per channel `(sample*alpha + 255*(255-alpha) + 127)//255`.
  No linear-light correction. Preserve aspect ratio after orientation.
- Strict PNG CRC, bounded zlib completeness and scanline checks; JPEG structural
  marker checks and full Pillow load with truncated-image flag false; both
  verify then reopen with explicit PNG/JPEG allowlist and bomb warnings as errors.
  This is not a full independent JPEG entropy or metadata validator; native
  decoder limitations remain. Trusted input only, no global Pillow flag changes.
- Explicit contract errors, no fallback decoder or silent repair. No execution,
  source publication, actual material, tool binding or new architecture decisions.

Run from the repo root, using the qualified dedicated interpreter:

```bash
source ~/.venvs/mr_robot_art/bin/activate
PYTHONPATH="$PWD/src/mr_robot_art:$PWD/src/mr_robot_interfaces" \
  python -m pytest -q src/mr_robot_art/tests
python -m ruff check src/mr_robot_art
PYTHON="$VIRTUAL_ENV/bin/python" bash scripts/check_foundation.sh
```

Use the existing ART-01 handoff generator and compare all 48 files and the
accepted manifest digest independently. Record BART results before commit.
No general untrusted image decoding or production use is authorized.

## ART-02B — grayscale, threshold and encoded-image plan assembly

The dedicated Artistic Engine interpreter is required for the new explicit API:
`mr_robot_art.image_planning.build_image_art_plan`. Existing ART-01 imports,
ASCII binary raster and lettering APIs, identities and fixture generation are
unchanged. Only approved local PNG/JPEG bytes are accepted by this API, under
ART-02A restrictions. No new dependency, runtime tool binding or simulation.

`threshold_image(decoded_image, threshold=128)` returns an immutable
`ThresholdMask` with normalized width/height, grayscale bytes and binary rows.
For each opaque (already white-composited) RGB pixel, compute the unmanaged
sample-space luma approximation `(299*R + 587*G + 114*B + 500)//1000`.
The threshold must be a Python integer (not bool), 0 through 255 inclusive.
A grayscale value <= threshold becomes foreground `1`, all others `0`.
No adaptive threshold, gamma conversion, resizing or inversion is performed.
An empty foreground mask is representable by the preprocessing API, but plan
assembly rejects it as INVALID_INPUT; a full mask produces a boundary contour.

`build_image_art_plan` takes the same named planning request arguments as
ART-01 `build_art_plan`, plus the optional integer `threshold`. It returns a
fresh `ImagePlan(art_plan, processing)` with two caller-owned dictionaries:

- `art_plan` is validated interchange 1.0.0, source_kind raster, Level 1 only,
  planner_version `encoded-image-contour-0.1.0`, and the original encoded
  artifact reference. Geometry and declared tool/medium checks reuse ART-01
  policy; they do not establish runtime tool identity or feasibility.
- `processing` is a subsystem-local provenance sidecar, not a new interchange
  record. It includes decoder and codec versions, original and normalized
  dimensions, orientation and affine, RGB hash, grayscale and binary mask
  hashes, threshold and policy, normalized canvas mapping, contour version,
  geometry hash, canvas selection and the corresponding plan ID. The mask hash
  covers row-major ASCII 0/1 bytes without row separators; dimensions are
  supplied by ingestion provenance. Persist original source and both records
  together, alongside the exact selected tool definition.

The wire `image_mapping` reports ORIGINAL encoded pixel dimensions and composes
encoded-to-normalized with normalized-to-canvas affine coefficients. EXIF
reflections are intentional source normalization, not accidental canvas
mirroring. Contours are generated in normalized raster coordinates using the
accepted four-connected foreground planner, then centered on the approved
canvas. No clamping, splitting, simplification or added contact is performed.
The static planner version identifies the algorithm; the plan ID is SHA-256
of canonical bytes of `{processing, tool_definition, record}` before adding
`plan_id` to either dictionary. Thus even a threshold change that leaves the
mask unchanged changes the ID; decoder version changes do likewise. The
returned dictionaries are mutable copies and must be treated as evidence, not
edited without recomputing and validating provenance. The sidecar must travel
with the plan; the current shared schema has no processing-configuration field.
Reproducibility is scoped to the recorded decoder environment. No cross-codec
version JPEG equality is promised. ART-02C/D will add bounded simplification
and workload evidence; ART-02E/F remain gated.

### ART-02C — Opt-in bounded contour simplification

`build_image_art_plan(..., simplification=None)` retains the ART-02B record,
sidecar and plan identity exactly. To opt in, import `Simplification` from
`mr_robot_art.simplification` and pass `Simplification()` for exact collinear
removal, or `Simplification("bounded", tolerance_m=0.001)` for additional
certified approximate removals. Tolerance is an explicit finite number in
metres, in [0, 2]; exact mode requires zero. This is a local planning policy,
not a robot accuracy or feasibility requirement. No implicit tolerance is used.

The simplifier consumes only the accepted binary contour planner's output.
It preserves each closed stroke, first point, order and all retained vertex
coordinates. Exact removal uses integer cross products on the exact binary64
coordinate ratios, and removes only a middle vertex on the closed segment
between its neighbours. Near-collinearity is not treated as exact. The pinned
start can retain a redundant vertex. Rounded diagonal sequences can also
retain vertices that would be collinear in ideal pixel coordinates.

Bounded mode first performs exact removal, then considers original adjacent
edge pairs in deterministic order. For replacement of A-B-C by A-C, squared
distance of B to the closed segment A-C is compared exactly to the squared
configured tolerance. The original two-edge path and chord have symmetric
Hausdorff distance at most this distance: distance to the convex chord is
convex along either old edge, and projection onto the chord is continuous
and covers the chord. All other current edges must avoid the closed swept
triangle, except for incident edges leaving it strictly at the endpoints.
This certifies a local deformation without crossing or enclosing another
boundary. Endpoints of accepted edits are pinned for the remainder of the
pass, so original edge pairs do not overlap and error bounds do not accumulate.
The original first point is always pinned, and no contour is reduced below
three distinct vertices. Retained endpoints and convex chords stay in bounds.
These guarantees concern the represented piecewise-linear intent, not ideal
image geometry, nib width, physical topology or actual robot motion.

Approximation is skipped above 2,048 edges after exact removal, and stops
after 250,000 retained-edge checks; already certified edits remain valid.
Uncertified candidates remain unchanged. These deterministic limits bound the
quadratic stage; no wall-clock-dependent behavior or optimality is claimed.

Opt-in plans use `encoded-image-contour-0.2.0`. Their processing sidecars bind
policy, tolerance, resource limits, point counts (including closure copies),
rejections, approximate removals, stop status and deviation evidence to the
plan ID. The squared distance certificate is an exact rational in square
metres, encoded as decimal numerator/denominator strings; the floating
upper bound is the configured tolerance when a nonzero edit was accepted,
otherwise zero. It is not an observed execution error. The sidecar remains
local evidence; no interchange schema changes are made. Existing ART-01
and ART-02B unsimplified records are unaffected.

### ART-02D — Workload evidence and synthetic image handoff

`mr_robot_art.workload.measure_image_plan` returns a local evidence dictionary,
not an interchange record. Supply the existing `ImagePlan`, the exact selected
`tool_definition`, the repository `Validator`, bundle directory and trusted
`SourceApproval` (not a hash-derived authorization). It replays the complete
image plan and processing sidecar, then rechecks the source and threshold mask.
Stale, altered or rehashed false evidence is rejected. The replay adds an
additional planning pass and bounded source decode; it is an offline evidence
operation, not a runtime scheduling requirement. The input records and their
identities are unchanged.

```python
from mr_robot_art.workload import measure_image_plan

metrics = measure_image_plan(
    validator=validator, bundle_root=bundle_root, approval=approval,
    result=result, tool_definition=tool_definition,
)
```

The `encoded-image-workload-0.1.0` evidence binds the canonical plan, processing
and selected tool SHA-256 values, source artifact, and plan ID. It includes
encoded/normalized dimensions, foreground pixel count/fraction, contour and
stroke counts, original/exact/output point counts (including closure copies),
point reduction, contact segments, inter-stroke transfer count, planned contact
distance, straight-line canvas-local transfer estimate, nominal contact-only
duration, simplification certificate, and actual retained-edge checks. Disabled
simplification reports unchanged counts (the exact stage was not run).
A transfer is counted between every adjacent pair of strokes, even if its
canvas-local distance is zero. Contact length sums Euclidean segments within
strokes, never connecting strokes. Nominal duration sums stroke lengths divided
by their requested speeds. Nonfinite workload values fail explicitly; no
invented acceleration, lift height, robot joint movement or travel speed is used.
Distances/durations use represented binary64 coordinates and `math.fsum`, not
exact geometric lengths. These are estimates of artistic workload, not motion
feasibility, collision clearance, calibration or execution time guarantees.

Generate a new trusted synthetic bundle outside the Git worktree:

```bash
PYTHONPATH="$PWD/src/mr_robot_art:$PWD/src/mr_robot_interfaces" \
    python -m mr_robot_art.image_handoff --repo-root "$PWD" \
    --output "$HOME/Mr_Robot_ART02D_fixtures"
```

Use the qualified Artistic Engine interpreter. The separate bundle contains 30
cases (five canvas presets, two orientations, three simplification modes), four
original PNG/JPEG fixtures, mock tool and placeholder, plan JSON, processing JSON,
workload JSON, planned-only SVGs and a final checksum manifest (127 files).
Each preset/orientation group uses the same approved source across modes; the
bounded demonstration tolerance is 0.02 m, not a production recommendation.
Sources include transparency, asymmetric EXIF orientations, a reflected image,
holes and boundary contact. A fixed encoder/decoder environment is required for
byte-for-byte regeneration (including encoder-produced JPEG and PNG bytes).
No existing destination is overwritten; failed runs do not write a completion
manifest. The original ART-01 generator and fixture semantics are untouched.
The manifest references the committed ART-02C starting configuration; the owner
must bind the final ART-02D commit and BART manifest hash in acceptance evidence.

The trusted-local/offline restrictions and SEC-ART-001/002 remain controlling.
No actual tool binding, executed artwork comparison, live simulation or external
image acquisition is authorized. See `ART-02-handoff.md` for the handoff boundary.
