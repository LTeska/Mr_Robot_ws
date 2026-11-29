# ICD-005 — Material state and deposition

DOC-003 / revision 0.8.0 | Interchange 1.0.0; controlled implementation input on owner acceptance of [CDR-001](../development/CDR-001.md). Runtime validation pending.

## Authority
Materials is authoritative for actual surface state; receives measured execution/contact from simulator; renderer reads only.

## Proposed data contract
Input: `episode_id, surface_id, tool_id, contact_id, timestamp_ns, actual_tcp_pose, contact_position_canvas_m, contact_normal, contact_valid, force_N?`, with frame and provenance. V1 valid contact plus actual motion determines marks; record geometric width, color and opacity policy. Output: ordered deposition events (`event_id, time_ns, sequence, affected_surface_region, material_id, model_version, payload_ref/hash`) plus checkpoint/snapshot and surface resolution/coordinate metadata. Explicit begin/end contact; no mark on approach or lift. Future removal, pressure, drying, mixing and tiled representation extensible. Contact threshold remains trial; the DOC-003 section below defines the V1 interchange representation; no artwork reconstruction from intended path.

## Error handling and compatibility
Use explicit schema version, stable IDs, SI and frame/time conventions from [ICD-001](ICD-001-draft-frames.md). Reject invalid or unsupported required data; preserve diagnostic context. Version incompatible changes and document migrations. No automatic override of architecture or safety constraints. Encoding, field shapes and error codes are now specified by the candidate schema; runtime tolerances and implementation require measured verification and Master review.

## Contract tests to implement
Synthetic contact/no-contact/lift sequence, idempotent event replay, restore snapshot and compare authoritative state; test boundary and invalid timestamp. Renderer cannot write material state.

PDR-007 proposes explicit measured nib position, contact phase, designated surface and validated actual contact, with sample gap bounded before deposition. No interpolation across missing measurements or contact breaks; unexpected contact faults even if no mark is generated. Numeric thresholds are trial values until CDR.

## DOC-003 binding candidate

V1 vector deposition is an ordered point or line segment with circular round cap and linear RGBA in [0,1], width in meters; clip only the deposited footprint at the surface boundary, not the commanded path. A begin can deposit a point; subsequent samples join only consecutive valid samples of the same contact. End never bridges a gap. Each event cites source sample sequences. Checkpoint payload uses canonical ordered event prefix JSON; binary/tiled state deferred. Invalid contact or a gap halts that contact segment and faults, never invents missing ink.

Record kinds: `contact_sample`, `deposition_event`, `surface_checkpoint`. Exact field names, required/optional status and value types: [interchange schema](schemas/interchange-v1.schema.json). Representative records: [fixtures](fixtures/valid-records.json). See [shared contract rules](contract-rules.md) for versioning, errors and test scope. Where earlier prose uses shorthand field names, the schema and this section take precedence.
