# ICD-002 — Robot commands and telemetry

DOC-003 / revision 0.8.0 | Interchange 1.0.0; controlled implementation input on owner acceptance of [CDR-001](../development/CDR-001.md). Runtime validation pending.

## Authority
Orchestrator requests; robotics validates and executes; Gazebo measured state is authoritative. Recorder consumes results.

## Proposed data contract
Request: `schema_version, episode_id, command_id, geometry_revision, operation, parameters, deadline_sim_ns?`. Operations: `travel_to(station_id)`, `execute_stroke(plan_id, stroke_id)`, `retract`, `perform_gesture(gesture_id)`, `stop`; future `attach_tool`, `operate_turnout`. Status: `accepted|rejected|running|succeeded|failed|cancelled`, reason_code, timestamp_ns, progress, result reference. Idempotency key is command_id within episode; never blindly retry a partial motion. Telemetry: joint names, position_rad, velocity_rad_s, effort_Nm if available, actual carriage pose and segment/coordinate, tool pose, attachment state, contact and fault flags. Requests use named frames; limits and collision checks are hard constraints; cancellation leads to defined safe halt, not a promise of instant stopping. Indexed rail changes only with validated retraction in V1.

## Error handling and compatibility
Use explicit schema version, stable IDs, SI and frame/time conventions from [ICD-001](ICD-001-draft-frames.md). Reject invalid or unsupported required data; preserve diagnostic context. Version incompatible changes and document migrations. No automatic override of architecture or safety constraints. Encoding, field shapes and error codes are now specified by the candidate schema; runtime tolerances and implementation require measured verification and Master review.

## Contract tests to implement
Reject stale geometry, invalid joint arrays, unknown station and infeasible path. Exercise duplicate request, cancelled motion, fault and recorded partial execution; verify actual rather than requested poses.

## DOC-003 binding candidate

The command ID is scoped to an episode. A duplicate identical request returns the prior status; conflicting payload returns CONFLICT. Legal transitions: accepted -> running -> succeeded/failed/cancelled, accepted -> cancelled/failed; rejected is terminal. Stop/cancel requests have their own IDs. Reject unsupported future operations rather than ignoring them. No contact motion with invalid tool state. V1 straight rail coordinate is signed study y.

Record kinds: `robot_command`, `command_status`, `robot_telemetry`. Exact field names, required/optional status and value types: [interchange schema](schemas/interchange-v1.schema.json). Representative records: [fixtures](fixtures/valid-records.json). See [shared contract rules](contract-rules.md) for versioning, errors and test scope. Where earlier prose uses shorthand field names, the schema and this section take precedence.
