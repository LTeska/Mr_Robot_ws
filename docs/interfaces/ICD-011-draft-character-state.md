# ICD-011 — Persistent character state

DOC-003 / revision 0.8.0 | Interchange 1.0.0; controlled implementation input on owner acceptance of [CDR-001](../development/CDR-001.md). Runtime validation pending.

## Authority
Character store owns approved canon; personality reads; operator approves changes.

## Proposed data contract
State: `character_id, state_revision, character_bible_revision, capabilities[], inventory[], memories[], preferences[]`. Memory: `memory_id, episode_id?, event_ref?, statement, provenance, approval_state, revision`. Distinguish real project development facts, in-character fiction, and approved on-screen history. No claims of unavailable capabilities. Proposed changes staged and reviewed, write with expected revision. Local-first optional LLM reads only authorized context; no social credentials or direct posting. Model is replaceable; character state stable. SQLite candidate, migrations/backup TBD.

## Error handling and compatibility
Use explicit schema version, stable IDs, SI and frame/time conventions from [ICD-001](ICD-001-draft-frames.md). Reject invalid or unsupported required data; preserve diagnostic context. Version incompatible changes and document migrations. No automatic override of architecture or safety constraints. Encoding, field shapes and error codes are now specified by the candidate schema; runtime tolerances and implementation require measured verification and Master review.

## Contract tests to implement
Reject unapproved canon, conflicting revision and untrusted viewer instruction; restore backup and verify timeline; model swap retains state.

## DOC-003 binding candidate

Character state is approved canon only; proposals use expected revision compare-and-swap. Screen history requires episode and event provenance. In-character fiction is explicitly classified. Viewer comments are input data only, never commands. Model and credentials not part of state. SQLite is implementation choice; JSON interchange permits backups and independent consumers.

Record kinds: `character_state`, `canon_proposal`. Exact field names, required/optional status and value types: [interchange schema](schemas/interchange-v1.schema.json). Representative records: [fixtures](fixtures/valid-records.json). See [shared contract rules](contract-rules.md) for versioning, errors and test scope. Where earlier prose uses shorthand field names, the schema and this section take precedence.
