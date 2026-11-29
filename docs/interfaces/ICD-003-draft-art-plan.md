# ICD-003 — Art plan

DOC-003 / revision 0.8.0 | Interchange 1.0.0; controlled implementation input on owner acceptance of [CDR-001](../development/CDR-001.md). Runtime validation pending.

## Authority
Art owns intent; robotics owns feasible execution; materials owns marks.

## Proposed data contract
Manifest: `plan_id, schema_version, source_asset_id, source_hash, planner_version, seed?, autonomy_level, canvas_id, canvas_width_m, canvas_height_m, medium_id, strokes[]`. Stroke: `stroke_id, tool_id, points[]` each `u_m,v_m`, optional pressure intent and orientation policy; ordering, contact mode and nominal speed policy. Coordinates use centered ICD-001 canvas XY; explicit source-to-canvas mapping including pixel Y inversion. Finite values, nonempty stroke, points within active surface, compatible tool; no silent clamping or splitting of a contact stroke to make it feasible. Optional point-level time or pressure must have clear units; V1 constant pen orientation and geometric deposition only. Human specifies creative objective; Level 1–2 routine, maximum 3. Plan does not modify material state.

## Error handling and compatibility
Use explicit schema version, stable IDs, SI and frame/time conventions from [ICD-001](ICD-001-draft-frames.md). Reject invalid or unsupported required data; preserve diagnostic context. Version incompatible changes and document migrations. No automatic override of architecture or safety constraints. Encoding, field shapes and error codes are now specified by the candidate schema; runtime tolerances and implementation require measured verification and Master review.

## Contract tests to implement
Fixtures for corner mapping, portrait/landscape, closed path, duplicate/invalid IDs, out-of-bounds and infeasible stroke; check source hash and plan version; compare actual output separately.

## DOC-003 binding candidate

V1 supports level 1 only; schema permits levels 2/3 for future readers but workers must reject unsupported levels. Ordered strokes and points are intentional; no silent clipping or splitting. Source affine mandatory for raster input; lettering can use an authorized vector/text source artifact without a pixel transform. Composition source is reserved for later autonomy. Coordinates use centered canvas XY, surface normal approach. Point-only marks and variable pressure are deferred; repeatable short valid strokes can represent early dots only if actually executed.

Record kinds: `art_plan`. Exact field names, required/optional status and value types: [interchange schema](schemas/interchange-v1.schema.json). Representative records: [fixtures](fixtures/valid-records.json). See [shared contract rules](contract-rules.md) for versioning, errors and test scope. Where earlier prose uses shorthand field names, the schema and this section take precedence.
