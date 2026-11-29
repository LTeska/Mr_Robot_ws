# ICD-002 — Robot commands and telemetry

Revision 0.6.0 | Draft, not frozen or implemented.

## Authority
Orchestrator requests; robotics validates and executes; Gazebo measured state is authoritative. Recorder consumes results.

## Proposed data contract
Request: `schema_version, episode_id, command_id, geometry_revision, operation, parameters, deadline_sim_ns?`. Operations: `travel_to(station_id)`, `execute_stroke(plan_id, stroke_id)`, `retract`, `perform_gesture(gesture_id)`, `stop`; future `attach_tool`, `operate_turnout`. Status: `accepted|rejected|running|succeeded|failed|cancelled`, reason_code, timestamp_ns, progress, result reference. Idempotency key is command_id within episode; never blindly retry a partial motion. Telemetry: joint names, position_rad, velocity_rad_s, effort_Nm if available, actual carriage pose and segment/coordinate, tool pose, attachment state, contact and fault flags. Requests use named frames; limits and collision checks are hard constraints; cancellation leads to defined safe halt, not a promise of instant stopping. Indexed rail changes only with validated retraction in V1.

## Error handling and compatibility
Use explicit schema version, stable IDs, SI and frame/time conventions from [ICD-001](ICD-001-draft-frames.md). Reject invalid or unsupported required data; preserve diagnostic context. Version incompatible changes and document migrations. No automatic override of architecture or safety constraints. Exact encoding, required/optional fields, tolerances and error enumerations require CDR review.

## Contract tests to implement
Reject stale geometry, invalid joint arrays, unknown station and infeasible path. Exercise duplicate request, cancelled motion, fault and recorded partial execution; verify actual rather than requested poses.
