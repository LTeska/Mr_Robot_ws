# ICD-009 — Execution recording and replay

DOC-003 / revision 0.8.0 | Interchange 1.0.0; controlled implementation input on owner acceptance of [CDR-001](../development/CDR-001.md). Runtime validation pending.

## Authority
Recorder serializes authoritative actual simulation/material/event streams; replay consumes immutable record.

## Proposed data contract
Manifest: `record_id, episode_id, schema_version, geometry_revision/hash, asset_hashes, tool_revision, clock_epoch, streams[], completeness_state`. Stream sample: timestamp_ns, sequence, frame_id, state payload; joint and base poses, objects, tools, contact, material event refs, communication. Separate simulation from wall/media time. Nondecreasing per stream, ties ordered by sequence. Explicit frame tree and coordinate convention, units, interpolation policy by type. Never interpolate across attachment, switch, teleport/fault or discontinuity events without declared policy. Loss/gaps detected and marked; no fabricated poses. JSONL is the V1 portable transport; native MCAP/rosbag2 is optional.

## Error handling and compatibility
Use explicit schema version, stable IDs, SI and frame/time conventions from [ICD-001](ICD-001-draft-frames.md). Reject invalid or unsupported required data; preserve diagnostic context. Version incompatible changes and document migrations. No automatic override of architecture or safety constraints. Encoding, field shapes and error codes are now specified by the candidate schema; runtime tolerances and implementation require measured verification and Master review.

## Contract tests to implement
Golden fixture with irregular timestamps, moving base, contact lift, attachment discontinuity and gap; reject wrong geometry hash, verify replay and sync within approved tolerances (TBD).

## DOC-003 binding candidate

Portable baseline: UTF-8 JSON Lines per stream; manifest hashes exact bytes; native MCAP/rosbag2 optional parallel evidence, not required by Blender. Frame samples use linear translation and shortest-arc quaternion SLERP only within valid continuous intervals; contact and attachment flags are step or exact events. Never interpolate across declared gaps or discontinuities. A complete record has no unexplained required-stream gaps; partial records are diagnostic, not eligible for normal release.

Record kinds: `execution_manifest`, `discontinuity`. Exact field names, required/optional status and value types: [interchange schema](schemas/interchange-v1.schema.json). Representative records: [fixtures](fixtures/valid-records.json). See [shared contract rules](contract-rules.md) for versioning, errors and test scope. Where earlier prose uses shorthand field names, the schema and this section take precedence.
