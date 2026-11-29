# ICD-009 — Execution recording and replay

Revision 0.6.0 | Draft, not frozen or implemented.

## Authority
Recorder serializes authoritative actual simulation/material/event streams; replay consumes immutable record.

## Proposed data contract
Manifest: `record_id, episode_id, schema_version, geometry_revision/hash, asset_hashes, tool_revision, clock_epoch, streams[], completeness_state`. Stream sample: timestamp_ns, sequence, frame_id, state payload; joint and base poses, objects, tools, contact, material event refs, communication. Separate simulation from wall/media time. Nondecreasing per stream, ties ordered by sequence. Explicit frame tree and coordinate convention, units, interpolation policy by type. Never interpolate across attachment, switch, teleport/fault or discontinuity events without declared policy. Loss/gaps detected and marked; no fabricated poses. MCAP/rosbag2 candidate transport, container/index details TBD.

## Error handling and compatibility
Use explicit schema version, stable IDs, SI and frame/time conventions from [ICD-001](ICD-001-draft-frames.md). Reject invalid or unsupported required data; preserve diagnostic context. Version incompatible changes and document migrations. No automatic override of architecture or safety constraints. Exact encoding, required/optional fields, tolerances and error enumerations require CDR review.

## Contract tests to implement
Golden fixture with irregular timestamps, moving base, contact lift, attachment discontinuity and gap; reject wrong geometry hash, verify replay and sync within approved tolerances (TBD).
