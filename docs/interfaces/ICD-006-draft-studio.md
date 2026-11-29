# ICD-006 — Studio, rail and stations

DOC-003 / revision 0.8.0 | Interchange 1.0.0; controlled implementation input on owner acceptance of [CDR-001](../development/CDR-001.md). Runtime validation pending.

## Authority
Studio owns nominal geometry; simulator owns live poses and switch states; mobility plans routes; director reads camera anchors.

## Proposed data contract
Manifest: `studio_id, revision, geometry_hash, station_id, frame_id, geometry_refs, permitted_operations, approach_pose_refs, departure_pose_refs, allowed_rail_positions`. V1 rail: signed s in [-1.3,1.3] m, straight, independent from six arm joints. Future graph: segment_id, arc length, direction, pose function reference, endpoints, curvature/speed bounds; junction routes and shared lock/alignment state, occupancy; no teleportation at branch. Future loop assists reach, not required. Chair dock ends inside chair; manual lever request validated against same state as any future actuator. No dedicated notepad. Camera anchors nominal and virtual unless modeled physical props.

## Error handling and compatibility
Use explicit schema version, stable IDs, SI and frame/time conventions from [ICD-001](ICD-001-draft-frames.md). Reject invalid or unsupported required data; preserve diagnostic context. Version incompatible changes and document migrations. No automatic override of architecture or safety constraints. Encoding, field shapes and error codes are now specified by the candidate schema; runtime tolerances and implementation require measured verification and Master review.

## Contract tests to implement
Check transforms and station limits against geometry revision; reject unreachable station and unlocked junction; future graph connectivity and valid continuous base poses. V1 tests not dependent on future network.

## DOC-003 binding candidate

V1 segment length is usable travel 2.6 m; signed coordinate [-1.3,1.3] differs from future arc-length [0,L]. No future switch hardware is required. Station intervals are closed; candidate approach/departure IDs refer to verified runtime poses. Geometry file hash binds all station and camera anchors. Future junction_state is reserved; V1 worker rejects unsupported switching.

Record kinds: `studio_manifest`, `junction_state`. Exact field names, required/optional status and value types: [interchange schema](schemas/interchange-v1.schema.json). Representative records: [fixtures](fixtures/valid-records.json). See [shared contract rules](contract-rules.md) for versioning, errors and test scope. Where earlier prose uses shorthand field names, the schema and this section take precedence.
