# ICD-003 — Art plan

Revision 0.6.0 | Draft, not frozen or implemented.

## Authority
Art owns intent; robotics owns feasible execution; materials owns marks.

## Proposed data contract
Manifest: `plan_id, schema_version, source_asset_id, source_hash, planner_version, seed?, autonomy_level, canvas_id, canvas_width_m, canvas_height_m, medium_id, strokes[]`. Stroke: `stroke_id, tool_id, points[]` each `u_m,v_m`, optional pressure intent and orientation policy; ordering, contact mode and nominal speed policy. Coordinates use centered ICD-001 canvas XY; explicit source-to-canvas mapping including pixel Y inversion. Finite values, nonempty stroke, points within active surface, compatible tool; no silent clamping or splitting of a contact stroke to make it feasible. Optional point-level time or pressure must have clear units; V1 constant pen orientation and geometric deposition only. Human specifies creative objective; Level 1–2 routine, maximum 3. Plan does not modify material state.

## Error handling and compatibility
Use explicit schema version, stable IDs, SI and frame/time conventions from [ICD-001](ICD-001-draft-frames.md). Reject invalid or unsupported required data; preserve diagnostic context. Version incompatible changes and document migrations. No automatic override of architecture or safety constraints. Exact encoding, required/optional fields, tolerances and error enumerations require CDR review.

## Contract tests to implement
Fixtures for corner mapping, portrait/landscape, closed path, duplicate/invalid IDs, out-of-bounds and infeasible stroke; check source hash and plan version; compare actual output separately.
