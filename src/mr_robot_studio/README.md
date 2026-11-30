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
