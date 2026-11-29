# ICD-008 — Episode configuration and lifecycle

DOC-003 / revision 0.8.0 | Interchange 1.0.0; controlled implementation input on owner acceptance of [CDR-001](../development/CDR-001.md). Runtime validation pending.

## Authority
Orchestrator owns lifecycle; stage workers emit artifacts; human owns approval.

## Proposed data contract
Manifest: `episode_id, schema_version, episode_type, mode, objectives, studio_revision, robot_revision, assets[], artwork_plan_ref?, character_profile, production_profile, seed?, overrides`. Scripted and template modes V1, future AI-assisted. Stage DAG: preflight -> plan -> simulate -> validate -> direct -> render -> assemble -> QA -> human_review -> archive; retries only from valid artifacts and matching input hashes. Stage state `pending|running|succeeded|failed|cancelled|invalidated`, attempt ID, dependency hashes, outputs, diagnostic. Review may request downstream rerun. No automatic publishing. Non-artwork episode may have no artwork plan.

## Error handling and compatibility
Use explicit schema version, stable IDs, SI and frame/time conventions from [ICD-001](ICD-001-draft-frames.md). Reject invalid or unsupported required data; preserve diagnostic context. Version incompatible changes and document migrations. No automatic override of architecture or safety constraints. Encoding, field shapes and error codes are now specified by the candidate schema; runtime tolerances and implementation require measured verification and Master review.

## Contract tests to implement
Invalid/missing asset, interrupted render, changed plan invalidates downstream, resume without rerunning simulation, non-art fixture; approval distinct from QA.

## DOC-003 binding candidate

Stages form the listed linear dependency chain for V1 (plan may emit a no-art marker). Each stage consumes immutable upstream hashes and its configuration/software revision. Changing a stage input invalidates downstream results. Success requires verified output(s); human_review is explicit operator action. No publishing stage. For template art, source asset may precede generation of artwork_plan. AI-assisted mode is reserved.

Record kinds: `episode_manifest`, `stage_state`. Exact field names, required/optional status and value types: [interchange schema](schemas/interchange-v1.schema.json). Representative records: [fixtures](fixtures/valid-records.json). See [shared contract rules](contract-rules.md) for versioning, errors and test scope. Where earlier prose uses shorthand field names, the schema and this section take precedence.
