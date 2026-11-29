# Mr. Robot

Original simulation/animation-only robotic artist. Start with [engineering
 documentation](docs/README.md), [CDR-001](docs/development/CDR-001.md) and
[work allocation](docs/development/work-allocation.md). Runtime and public
release acceptance remain pending. No physical robot or autonomous posting.

## Foundation development

One Git repository; independently testable components under `src/`. Use a
role-specific branch/worktree and keep changes within assigned paths. The
shared interface package is pure Python; it has no ROS, Gazebo or Blender
runtime dependency. Do not source ROS or use Blender's Python to run these
checks. No live launch is included yet.

After Role 01 / owner approval of the proposed direct dependency pins and
interpreter, from the repository root (no global installation):

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pip install --no-build-isolation --no-deps -e .
.venv/bin/python -m pip check
PYTHON="$PWD/.venv/bin/python" bash scripts/check_foundation.sh
```

`pyproject.toml` discovers only the shared interfaces package. Downstream
packages own their manifests; ROS/colcon and Blender discovery are deferred to
platform and integration work. Pins are proposed, not a fully resolved lock;
record installed versions with `python -m pip freeze` in the setup report.
NumPy and PyYAML are used by numerical/mechanical documentation studies; Role
01 coordinates their isolated environment separately. Do not alter the course
environment or install system packages from this role.

## Shared validation (interchange 1.0.0)

```python
from pathlib import Path
from mr_robot_interfaces import Validator, strict_loads

validator = Validator(Path.cwd())  # explicit repository root
record = strict_loads(Path("example.json").read_bytes())
validator.validate(record)         # shape + initial record-local semantics
```

`ContractError.code` exposes ICD diagnostics. Use `validate_v1_request` for
initial reserved-feature checks at worker boundaries; valid future-shaped
records can still be inspected by `validate`. `read_jsonl` validates each line;
`validate_contiguous_stream` checks a single nonempty gap-free stream. The
caller must bind manifest stream identity, verify actual artifact references
(`verify_artifact`) and geometry hashes (`verify_geometry`) before use.
`canonical_bytes` emits sorted compact UTF-8 object JSON with one final LF;
external hashes always refer to persisted bytes. Hash checking assumes an
immutable local bundle, not concurrently modified untrusted files.

Schema and fixture authority remains in `docs/interfaces/`; geometry remains
in `docs/mechanical/specifications/MR-01-mechanical-candidate.yaml`. No schema
copy, asset, generated render, or fabricated execution/contact evidence is
included. The tests cover the existing reference fixtures/mutations and
additional parser, path, hash, V1 and stream smoke checks. They do not prove
full semantics, cross-record consistency, feasibility, clearance, contact,
replay or release readiness. See [V1 acceptance](docs/requirements/v1-acceptance.md).
