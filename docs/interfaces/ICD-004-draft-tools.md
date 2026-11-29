# ICD-004 — Tool state and coupling

Revision 0.6.0 | Draft, not frozen or implemented.

## Authority
Tools owns attachment identity and calibration; robotics uses collision/kinematics; materials uses actual contact.

## Proposed data contract
Definition: `tool_id, revision, compatible_mount_id, T_mount_tcp, geometry_ref/hash, mass_kg, com_m, inertia_kg_m2, active_joint_defs[], supported_operations, medium_ids, force_limits_N?, calibration_revision`. State: timestamp_ns, attached tool or null, lock state (`unknown|unlocked|locked`), calibration validity, active joint measurements, payload revision. V1 preconfigured pen, +X toward nib; wrist center to TCP 0.320 m nominal. Runtime TCP is explicit, never inferred from appearance. Exchange/hand future only. Failed lock or unknown TCP blocks contact motion.

## Error handling and compatibility
Use explicit schema version, stable IDs, SI and frame/time conventions from [ICD-001](ICD-001-draft-frames.md). Reject invalid or unsupported required data; preserve diagnostic context. Version incompatible changes and document migrations. No automatic override of architecture or safety constraints. Exact encoding, required/optional fields, tolerances and error enumerations require CDR review.

## Contract tests to implement
Known mount/TCP transform fixture; reject unknown tool, unlocked mount and stale calibration. Mock articulated tool with independent joint names and units.

PDR-007 proposes a compliant pen with 0.320 m unloaded nominal TCP. Record actual nib pose and measured axial deflection separately; actual calibration and contact limits require approval and Gazebo tests. Passive closed storage; no V1 exchanges.
