# ICD-006 — Studio, rail and stations

Revision 0.6.0 | Draft, not frozen or implemented.

## Authority
Studio owns nominal geometry; simulator owns live poses and switch states; mobility plans routes; director reads camera anchors.

## Proposed data contract
Manifest: `studio_id, revision, geometry_hash, station_id, frame_id, geometry_refs, permitted_operations, approach_pose_refs, departure_pose_refs, allowed_rail_positions`. V1 rail: signed s in [-1.3,1.3] m, straight, independent from six arm joints. Future graph: segment_id, arc length, direction, pose function reference, endpoints, curvature/speed bounds; junction routes and shared lock/alignment state, occupancy; no teleportation at branch. Future loop assists reach, not required. Chair dock ends inside chair; manual lever request validated against same state as any future actuator. No dedicated notepad. Camera anchors nominal and virtual unless modeled physical props.

## Error handling and compatibility
Use explicit schema version, stable IDs, SI and frame/time conventions from [ICD-001](ICD-001-draft-frames.md). Reject invalid or unsupported required data; preserve diagnostic context. Version incompatible changes and document migrations. No automatic override of architecture or safety constraints. Exact encoding, required/optional fields, tolerances and error enumerations require CDR review.

## Contract tests to implement
Check transforms and station limits against geometry revision; reject unreachable station and unlocked junction; future graph connectivity and valid continuous base poses. V1 tests not dependent on future network.
