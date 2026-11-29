# MR-01 offline mechanical reference — MECH-01C

This is pure Python domain code, not a ROS package or simulator plugin yet. Inputs are metres and radians; outputs are active transforms (row-major 3x3 rotations and XYZ translations). No simulated timestamps or live `frame_sample` records are produced. `nominal_tool_tip` is an unloaded internal reference, not an actual `tool_tip`. No collision-free or reachable pose guarantee is made.

Canonical input is `docs/mechanical/specifications/MR-01-mechanical-candidate.yaml` (revision 0.6.0). `load_geometry` fails closed if the exact-byte SHA-256 differs from the authorized hash. A changed geometry revision requires review and an explicit model update. Internal frame names and origin choices follow the proposal in MECH-01B; `holder_end` and `nominal_tool_tip` are internal additions. `wig_reference` is the envelope center, not a validated mounting plate surface. The canvas is a sibling of the arm under `rail_base`, so carriage movement does not translate the artwork. The mapping and height-law coefficients follow ICD-001; the latter are accepted only for the exact known formula. Nominal transforms use the rigid ideal intersecting wrist.

Run from the repository root, using a separately approved mechanical environment. Master-approved package-local direct dependencies (MECH-DEP-001) are in `requirements-dev.txt`; PyYAML 6.0.3 is approved only for the separate mechanical environment. It parses the controlled YAML without custom ad hoc parsing. No editable install is needed.

```bash
export PYTHONPATH="$PWD/src/mr_robot_description"
python -m pytest -q src/mr_robot_description/tests
python -m ruff check src/mr_robot_description
```

Example (offline only):

```python
from mr_robot_description.kinematics import (
    GEOMETRY_PATH, load_geometry, arm_edges, canvas, world_poses,
)
g = load_geometry(GEOMETRY_PATH)
c = canvas(g, 'standard', 'landscape', 0.0)
poses = world_poses((*arm_edges(g, 0.0, [0.0]*6), c.edge))
print(poses['tool_mount'], poses['nominal_tool_tip'], poses['canvas'])
```

An independent ICD-001 oracle uses explicit principal-axis rotation matrices and closed-form joint positions; the production tree uses Rodrigues rotations and composed local edges. `1e-12` maximum absolute component error (m for translation, dimensionless rotation entries; relative tolerance zero) is Master-approved for offline analytical equivalence only; it does not establish simulation tolerances. Tests include exact rail and rotary endpoints, single-joint signed quarter turns, seeded random poses, both orientations of all presets at five tilts, canvas corners and lift direction, hash mismatch and invalid inputs. No simulation or academic code was imported. See `design/MECH-01C-verification.md` for status.
