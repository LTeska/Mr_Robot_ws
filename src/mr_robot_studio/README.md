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
