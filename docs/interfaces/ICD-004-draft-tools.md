# ICD-004 — Tool state and coupling

DOC-003 / revision 0.8.0 | Interchange 1.0.0; controlled implementation input on owner acceptance of [CDR-001](../development/CDR-001.md). Runtime validation pending.

## Authority
Tools owns attachment identity and calibration; robotics uses collision/kinematics; materials uses actual contact.

## Proposed data contract
Definition: `tool_id, revision, compatible_mount_id, T_mount_tcp, geometry_ref/hash, mass_kg, com_m, inertia_kg_m2, active_joint_defs[], supported_operations, medium_ids, force_limits_N?, calibration_revision`. State: timestamp_ns, attached tool or null, lock state (`unknown|unlocked|locked`), calibration validity, active joint measurements, payload revision. V1 preconfigured pen, +X toward nib; wrist center to TCP 0.320 m nominal. Runtime TCP is explicit, never inferred from appearance. Exchange/hand future only. Failed lock or unknown TCP blocks contact motion.

## Error handling and compatibility
Use explicit schema version, stable IDs, SI and frame/time conventions from [ICD-001](ICD-001-draft-frames.md). Reject invalid or unsupported required data; preserve diagnostic context. Version incompatible changes and document migrations. No automatic override of architecture or safety constraints. Encoding, field shapes and error codes are now specified by the candidate schema; runtime tolerances and implementation require measured verification and Master review.

## Contract tests to implement
Known mount/TCP transform fixture; reject unknown tool, unlocked mount and stale calibration. Mock articulated tool with independent joint names and units.

PDR-007 proposes a compliant pen with 0.320 m unloaded nominal TCP. Record actual nib pose and measured axial deflection separately; actual calibration and contact limits require approval and Gazebo tests. Passive closed storage; no V1 exchanges.

## DOC-003 binding candidate

The tool_mount frame is the nominal flange at wrist +0.100 m; unloaded mount-to-tip offset is +0.220 m. The coupling consumes 0.035 m of that offset. Actual compliant TCP is shortened by measured deflection. The spring is simulated, not a real actuator specification. Inertia matrix is row-major about COM in declared tool-local axes; symmetric positive definite and physical triangle inequalities require validation.

Record kinds: `tool_definition`, `tool_state`. Exact field names, required/optional status and value types: [interchange schema](schemas/interchange-v1.schema.json). Representative records: [fixtures](fixtures/valid-records.json). See [shared contract rules](contract-rules.md) for versioning, errors and test scope. Where earlier prose uses shorthand field names, the schema and this section take precedence.
