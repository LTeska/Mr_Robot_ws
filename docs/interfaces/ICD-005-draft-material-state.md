# ICD-005 — Material state and deposition

Revision 0.6.0 | Draft, not frozen or implemented.

## Authority
Materials is authoritative for actual surface state; receives measured execution/contact from simulator; renderer reads only.

## Proposed data contract
Input: `episode_id, surface_id, tool_id, contact_id, timestamp_ns, actual_tcp_pose, contact_position_canvas_m, contact_normal, contact_valid, force_N?`, with frame and provenance. V1 valid contact plus actual motion determines marks; record geometric width, color and opacity policy. Output: ordered deposition events (`event_id, time_ns, sequence, affected_surface_region, material_id, model_version, payload_ref/hash`) plus checkpoint/snapshot and surface resolution/coordinate metadata. Explicit begin/end contact; no mark on approach or lift. Future removal, pressure, drying, mixing and tiled representation extensible. Snapshot/delta format and contact threshold TBD; no artwork reconstruction from intended path.

## Error handling and compatibility
Use explicit schema version, stable IDs, SI and frame/time conventions from [ICD-001](ICD-001-draft-frames.md). Reject invalid or unsupported required data; preserve diagnostic context. Version incompatible changes and document migrations. No automatic override of architecture or safety constraints. Exact encoding, required/optional fields, tolerances and error enumerations require CDR review.

## Contract tests to implement
Synthetic contact/no-contact/lift sequence, idempotent event replay, restore snapshot and compare authoritative state; test boundary and invalid timestamp. Renderer cannot write material state.

PDR-007 proposes explicit measured nib position, contact phase, designated surface and validated actual contact, with sample gap bounded before deposition. No interpolation across missing measurements or contact breaks; unexpected contact faults even if no mark is generated. Numeric thresholds are trial values until CDR.
