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
