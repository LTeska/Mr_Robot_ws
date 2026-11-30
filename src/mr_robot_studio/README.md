# STUDIO-01A — offline blockout candidate

Role 06, `feature/studio-design`, DOC-006 base
`85f903ad0a9d2814da6cafd03f0f29ff253e9c24`; interchange 1.0.0.
Owned additions only under `src/mr_robot_studio/` and `assets/studio/`.
No new dependency: standard library plus approved shared validator.

## Reproduction

From repository root, using approved shared Python (no installation):

```bash
export PYTHONPATH="$PWD/src/mr_robot_studio:$PWD/src/mr_robot_interfaces"
PY="$HOME/.venvs/mr_robot_develop/bin/python"
"$PY" -m pytest -q src/mr_robot_studio/tests
"$PY" -m ruff check src/mr_robot_studio
OUT=$(mktemp -d)
"$PY" -m mr_robot_studio.blockout --repo-root "$PWD" --output "$OUT/blockout"
diff -r assets/studio/blockout-v1 "$OUT/blockout"
PYTHON="$PY" bash scripts/check_foundation.sh
```

Generator accepts `--preset`, `--orientation`, `--tilt-rad`. Output must not exist.
Default committed sample is masterwork landscape, flat. Geometry values are a
reviewed transcription candidate bound to exact MR-01 bytes, not an independent
geometry authority. Reject changed bytes before output. No YAML dependency.

`layout.json` is package-private `mr-robot-studio-offline/1`, not interchange.
Frames follow MECH-01F and ICD-001: rail_base is study frame; canvas +Z is
outward. OBJ is world-baked, metres, Z-up, identity mesh-to-world. Each object
records local bounds/frame and mechanical proxy ID where applicable. Face is
blank material partition at canvas z=0, no coincident artwork plane, UVs or
source image. No dynamics, contact, recorded frames, or fake deposition.
Room shell has floor, rear and side walls; front and ceiling omitted for review.
Gallery cabinet height .85 m and colors are provisional visual choices only;
its footprint follows approved gallery reservation. Room shell thickness .1 m
is a visual choice outside interior dimensions. Reservations are data, not
future hardware. Tool/storage pods are closed passive blocks. No robot mesh yet.

`studio_manifest.fixture.json` is a schema test fixture, never a dispatchable
station manifest: both pose IDs are explicit unresolved sentinels, operations
empty. Shared V1 schema validation alone cannot certify feasibility. Private
layout uses null pose IDs and runtime_ready=false. Consumers must not resolve
sentinels as actual poses or enable dispatch. Geometry artifact is relative to
repository root, other assets relative to generated directory. Rail coordinate
is signed study Y, not future arc length. Camera IDs have nominal positions only;
optical rotations, lens, visibility and clearance not yet verified. Wig bounds
are envelope only; no validated mount. No new shared frame or schema authority.

## Evidence and limitations

Sandbox Python 3.13.5: 65 studio tests (50 sampled canvas configurations),
60 foundation tests, 48 reference checks passed. Tests cover frame mapping,
canvas normals, clip count, rail/tilt rejection, stale geometry, deterministic
bundle/provenance and schema fixture. Not a continuous collision screen or
native Blender/Gazebo import test. Target Python 3.14.4 and Ruff checks pending
owner evidence. No live repository changes or dynamic launches performed.
Provenance records original procedural code and no external assets; public use
requires owner rights review. V-02/06/08/11 remain open.

Next: owner verification of this increment, then STUDIO-01B original visual
assets within mechanical envelopes; STUDIO-01C camera checks; STUDIO-01D native
asset compatibility and handoff. Request Master/03 review of unresolved pose
binding before any executable station manifest; no schema modification proposed.

## STUDIO-01B — original offline visual candidates

Incremental base (owner-reported) `dd24ab4d8c371b0c5fb0dad28e0bbd8797d4720d`,
verified reconstruction tree `6e6416ba1f8717cb3e951d697377f01afffaf8fd`.
STUDIO-01A BART: Python 3.14.4, 65 studio, 60 foundation and 48 contract
checks passed; Ruff and byte-identical regeneration passed; clean commit.

```bash
export PYTHONPATH="$PWD/src/mr_robot_studio:$PWD/src/mr_robot_interfaces"
PY="$HOME/.venvs/mr_robot_develop/bin/python"
OUT=$(mktemp -d)
"$PY" -m mr_robot_studio.visuals --repo-root "$PWD" --output "$OUT/assets"
for d in robot/visual-v1 tools/visual-v1 studio/styled-v1; do
    diff -r "assets/$d" "$OUT/assets/$d"
done
"$PY" -m pytest -q src/mr_robot_studio/tests
"$PY" -m ruff check src/mr_robot_studio
PYTHON="$PY" bash scripts/check_foundation.sh
```

The 27-file generated bundle includes 12 frame-local OBJ/MTL component pairs,
one world-baked studio OBJ/MTL pair and a private visual manifest with explicit
identity mesh-to-frame bindings and SHA-256/size entries for all 26 payloads.
It verifies exact MR-01 geometry, accepted frame-register report and mechanical
proxy implementation bytes before generation. No YAML or mechanical environment
is used by this generator or its shared regression suite. No new dependencies.

Visual proposal: cream/petrol industrial enamel, graphite and bronze accents,
faceted joints, tapered arm housings, brown clustered wig curls, warm plaster,
wooden cradle and storage palette, 266 staggered floor planks. Material panels
partition existing surfaces rather than adding raised collision geometry. The
styled studio preserves STUDIO-01A's masterwork landscape flat sample and blank
canvas face. Other configurations remain available as STUDIO-01A blockouts;
styled variants and articulated canvas visual assembly are not delivered here.
All material colors and silhouette styling are proposals, not owner-approved
final appearance. No external source images, textures, artwork or commercial
assets. Rights review pending. OBJ coordinates are SI, right-handed, Z-up;
local +X is the accepted link/tool axis. Importers must not apply unrecorded
axis conversion, scaling or transform baking. Manifest is not an interchange
schema or runtime assembly instruction. No collision meshes, mass, joints,
controller or runtime world are delivered. Use actual recorded transforms only.

Wig: thirteen overlapping ellipsoid components, all within the accepted
.36 x .30 x .22 m envelope. No attachment or mount geometry. The nominal
reference offset leaves a gap between the proxy and elbow housing; do not
hide this with an unapproved connector. The final appearance and silhouette
require visual review. Holder and pen are temporary nominal visual candidates,
not actual Role 05 tool geometry or calibrated TCP. Coupling is only a visual
representation of the accepted Role 02 proxy. No physical specification changes.

Review environment Python 3.13.5: 82 studio tests (17 new), 60 foundation
and 48 reference checks passed; document manifest verified. Separate local
review against the existing mechanical collision helper (using sandbox PyYAML,
not a new target dependency) matched all 12 component frame/shape/dimension
specifications at 1e-12 absolute tolerance. OBJ readback tests verify vertices
within convex proxies at 1e-9 m serialization tolerance, face winding (except
wig), nonzero face area, material references, nominal nib endpoint, unchanged
canvas geometry, nonoverlapping floor partitions and reproducibility. This is
not continuous collision clearance, solid topology or native importer evidence;
wig lobes intentionally intersect, and surface partitions may have T-junctions.
Ruff unavailable in review environment; target lint and Python 3.14.4 verification
pending. Native Gazebo/Blender import, camera review, mount and runtime bindings
remain open. No dynamic launch. Next STUDIO-01C camera/visibility review, then
STUDIO-01D compatibility and handoff. V-02/06/08/11 remain open.

## STUDIO-01C — nominal camera optics and sampled geometric review

Owner-reported base `0c8bd0696bfe43893cd1dce4672f2d4b283a7474`, reconstructed
exact tree `a179ccbbe0734038f13102751eb1ad7d885c3791`. BART reported 82 studio,
60 foundation, 48 contract checks, Ruff and byte-identical visual bundle
regeneration on approved Python 3.14.4; clean STUDIO-01B commit.

```bash
export PYTHONPATH="$PWD/src/mr_robot_studio:$PWD/src/mr_robot_interfaces"
PY="$HOME/.venvs/mr_robot_develop/bin/python"
OUT=$(mktemp -d)
"$PY" -m mr_robot_studio.cameras --repo-root "$PWD" --output "$OUT/cameras"
diff -r assets/studio/camera-review-v1 "$OUT/cameras"
"$PY" -m pytest -q src/mr_robot_studio/tests
"$PY" -m ruff check src/mr_robot_studio
```

Private `mr-robot-studio-camera-review/1` report, not interchange or runtime
configuration. Pins exact MR-01, ICD-001, frame register, mechanical proxy and
kinematics source bytes, visual manifest and synthetic pose fixture; verifies
all 26 visual payload sizes and hashes. Uses accepted fixed anchor translations,
no new mechanical authority. Provisional pinhole model: horizontal sensor fit,
36 mm width, 16:9 aspect, 24/35/32 mm focal lengths (wide/detail/overhead),
0.05/30 m clip distances, centered principal point, zero distortion. Wide aims
at world (5.6, 3.7, 1.35) m; detail and overhead aim at configured canvas center.
World +Z up hint except overhead +Y. Active optical-to-world rotation columns
are right/down/forward; Blender-to-world columns are right/up/backward. Both
are proper rotations. NDC x right, y down, range [-1,1]; not pixel-center
coordinates. Blender import must use explicit sensor fit and focal units in mm,
clip distances in m and the supplied Blender rotation, not reapply axis changes.
No vertical framing profile, render job, frame sample or timestamp is fabricated.

Fifty static configurations (five presets, two orientations, five angles),
150 views: corner frustum checks plus 25 interior cell-center rays each. Report
separates non-front, sample outside frustum, static obstruction, robot obstruction
and clear counts; when static and robot block the same ray, static takes priority
and both blocker IDs are retained. These are sample counts, not area fractions or
pixel visibility guarantees. Box tests exclude the target endpoint (1e-8 of the
segment). Room/fixture boxes from configured blockout; no front wall/ceiling.
Styled visual mesh exists only for flat masterwork landscape; other geometries
are blockout-based. Camera settings are review proposals; actual lens/lighting,
visual appeal, continuous camera coverage and native rendering remain unverified.

The synthetic fixture contains three *ideal FK only* snapshots from the accepted
Role 02 `load_geometry`, `arm_edges` and `world_poses` helpers, evaluated locally
with sandbox PyYAML (not a shared or new target dependency). Inputs: signed rail
0, -1.3, +1.3 m; joint angles in degrees respectively [0,0,0,0,0,0],
[15,50,-95,0,0,0], [-15,60,-105,0,0,0], converted to radians before calling FK.
Extract the ten frame IDs in the fixture, store world-from-frame translations
and active matrices rounded to 12 decimals (+0.0 to normalize negative zero).
No motion commands, collision-approved poses, real tool calibration, execution
records or simulated timestamps. The same three snapshots are screened against
flat and vertical masterwork landscape for 18 mock views. Oriented enclosing
boxes of the accepted proxies intentionally overestimate cylindrical/spherical
visual extents; silhouette output is projected box bounds, not the visible mesh
silhouette. Wig mount remains unverified and the gap is not repaired. Do not
use these mock snapshots to drive the simulator or authoritative replay.

Findings: static corner framing wide 50/50, detail 44/50, overhead 48/50;
front-facing wide/detail 50/50, overhead 40/50 (all ten vertical configurations
edge-on). All 25 samples clear in 47, 39 and 40 views respectively; these counts
do not require all corners in frame. Mock robot occlusions and wig clipping
are explicitly retained. Wide frames the wig envelope in all six mock views;
detail/overhead each frame it in only two. Role 08 should treat the overhead
anchor as unsuitable for vertical canvas and review wide/detail alternate lens
choices and shot selection with Master before final camera approval. No anchor
moved, and no Wave C implementation authorized.

Local Python 3.13.5 evidence: 108 studio tests (26 new), 60 foundation, 48
reference contract checks, documentation integrity and regeneration passed.
Ruff unavailable locally; BART target Python and Ruff pending. No Blender or
Gazebo launches. Next STUDIO-01D static native compatibility/handoff subject to
platform and architecture gates. V-02/06/08/11 remain open.

## STUDIO-01D — compatibility review and handoff candidate

Owner-reported STUDIO-01C commit `4d5104a894e1a2dccf1e3fbfafbbed52d58a2d26`,
reconstructed exact tree `df80fe120b7aefc197773da7c0a447049eb12a66`. BART
reported 108 studio tests, 60 foundation tests, 48 reference checks, Ruff,
byte-identical camera report and clean committed worktree on Python 3.14.4.
Earlier A–C evidence above is historical; these owner results supersede the
pending target checks for those increments. No new dependency or shared edits.

### Offline integrity review

`compatibility.py` verifies the pinned A–C manifests, geometry and camera input
hashes, all 33 previous asset files (including manifests and fixtures), no extra
files within the five prior asset directories, all 14 mesh/MTL pairs, explicit
identity mesh-to-frame bindings and the disabled station contract fixture. It
accepts only the OBJ/MTL subset actually used by the original generators; it
rejects textures, unsupported statements, invalid indices, nonfinite coordinates,
unlisted paths, and stale data. It reports 2,240 faces, and four unused vertices
in the styled studio floor from replacing the original top face with planks.
Those vertices do not participate in faces; no previous asset bytes changed.
This parser is not a general-purpose importer, topology proof, collision check,
render, or rights clearance. `compatibility.json` is a deterministic private
review report, not an interchange record. Its native statuses remain `not_run`;
actual owner evidence is separate and must not be invented in the report.

From repository root on BART, using separate approved application contexts:

```bash
export PYTHONPATH="$PWD/src/mr_robot_studio:$PWD/src/mr_robot_interfaces"
PY="$HOME/.venvs/mr_robot_develop/bin/python"
OUT=$(mktemp -d)
"$PY" -m mr_robot_studio.compatibility --repo-root "$PWD" \
    --output "$OUT/audit" --sdf-output "$OUT/sdf"
diff -r assets/studio/compatibility-v1 "$OUT/audit"
"$PY" -m pytest -q src/mr_robot_studio/tests
"$PY" -m ruff check src/mr_robot_studio
PYTHON="$PY" bash scripts/check_foundation.sh
```

### Native checks (no simulation launch)

Use the same `OUT` from the offline check. Blender uses its bundled Python,
not the shared virtual environment; no add-on, pip installation or user startup
script is needed. `--python-exit-code 1` propagates script failure.

```bash
# Separate shell/context, with the absolute OUT from the offline check.
env -u PYTHONPATH -u PYTHONHOME "$HOME/.local/bin/blender" --version
env -u PYTHONPATH -u PYTHONHOME "$HOME/.local/bin/blender" \
    --background --factory-startup --disable-autoexec --python-exit-code 1 \
    --python src/mr_robot_studio/scripts/check_blender_static.py -- \
    --repo-root "$PWD" --output "$OUT/blender.json"
# In a separate native ROS/Gazebo context, as required by platform baseline:
(
    set -eo pipefail
    set +u
    source /opt/ros/lyrical/setup.bash
    set -u
    gz sdf --version
    for file in "$OUT"/sdf/*.sdf; do
        gz sdf -k "$file"
    done
)
```

Blender script imports each OBJ in an empty scene with explicit Y-forward,
Z-up, unit scale, and compares referenced polygon vertices, cyclic winding,
material names and face multiplicities in imported world coordinates (5e-6 m
absolute tolerance, not a runtime tolerance). It also checks 150 native pinhole
camera projections using three synthetic optical points per configuration,
2e-5 maximum NDC/depth numerical error. No rendering or saved Blender scene;
material color fidelity, lighting, pixel visibility, full articulated assembly,
and measured replay alignment remain unverified. The script has not been run in
Blender in the local review environment. If native import alters a face or
material name, stop and report the discrepancy rather than weakening the check.

Gazebo fixtures are 14 independent SDF 1.12 static model descriptors with
absolute file URIs, one visual each, unit scale, no collisions, joints, sensors,
plugins or runtime world. They are generated only outside Git for `gz sdf -k`
parser validation. They do not establish native mesh loading, material fidelity,
rendering or measured alignment. DO NOT pass these to `gz sim`. Actual Gazebo
mesh load and live visual compatibility must be demonstrated in a separately
reviewed configuration with 03/Master. Never launch the offline MECH-01 model.
No runtime pose binding or new authority is created by this increment.

### Handoff disposition

See `STUDIO-01-handoff.md` for cumulative evidence, decisions, remaining gates
and downstream responsibilities. Local Python 3.13.5: 135 studio tests (27 new),
60 foundation tests, 48 reference checks. Ruff and native apps unavailable in
local review environment; target lint, native checks and commit pending owner
evidence. No formal V1 acceptance or Wave C authorization.
