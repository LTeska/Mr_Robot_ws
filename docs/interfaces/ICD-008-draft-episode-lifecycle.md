# ICD-008 — Episode configuration and lifecycle

Revision 0.6.0 | Draft, not frozen or implemented.

## Authority
Orchestrator owns lifecycle; stage workers emit artifacts; human owns approval.

## Proposed data contract
Manifest: `episode_id, schema_version, episode_type, mode, objectives, studio_revision, robot_revision, assets[], artwork_plan_ref?, character_profile, production_profile, seed?, overrides`. Scripted and template modes V1, future AI-assisted. Stage DAG: preflight -> plan -> simulate -> validate -> direct -> render -> assemble -> QA -> human_review -> archive; retries only from valid artifacts and matching input hashes. Stage state `pending|running|succeeded|failed|cancelled|invalidated`, attempt ID, dependency hashes, outputs, diagnostic. Review may request downstream rerun. No automatic publishing. Non-artwork episode may have no artwork plan.

## Error handling and compatibility
Use explicit schema version, stable IDs, SI and frame/time conventions from [ICD-001](ICD-001-draft-frames.md). Reject invalid or unsupported required data; preserve diagnostic context. Version incompatible changes and document migrations. No automatic override of architecture or safety constraints. Exact encoding, required/optional fields, tolerances and error enumerations require CDR review.

## Contract tests to implement
Invalid/missing asset, interrupted render, changed plan invalidates downstream, resume without rerunning simulation, non-art fixture; approval distinct from QA.
