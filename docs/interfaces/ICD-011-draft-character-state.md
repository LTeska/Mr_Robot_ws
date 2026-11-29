# ICD-011 — Persistent character state

Revision 0.6.0 | Draft, not frozen or implemented.

## Authority
Character store owns approved canon; personality reads; operator approves changes.

## Proposed data contract
State: `character_id, state_revision, character_bible_revision, capabilities[], inventory[], memories[], preferences[]`. Memory: `memory_id, episode_id?, event_ref?, statement, provenance, approval_state, revision`. Distinguish real project development facts, in-character fiction, and approved on-screen history. No claims of unavailable capabilities. Proposed changes staged and reviewed, write with expected revision. Local-first optional LLM reads only authorized context; no social credentials or direct posting. Model is replaceable; character state stable. SQLite candidate, migrations/backup TBD.

## Error handling and compatibility
Use explicit schema version, stable IDs, SI and frame/time conventions from [ICD-001](ICD-001-draft-frames.md). Reject invalid or unsupported required data; preserve diagnostic context. Version incompatible changes and document migrations. No automatic override of architecture or safety constraints. Exact encoding, required/optional fields, tolerances and error enumerations require CDR review.

## Contract tests to implement
Reject unapproved canon, conflicting revision and untrusted viewer instruction; restore backup and verify timeline; model swap retains state.
