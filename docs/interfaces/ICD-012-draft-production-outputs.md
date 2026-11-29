# ICD-012 — Production exports and metadata

Revision 0.6.0 | Draft, not frozen or implemented.

## Authority
Production assembles exports; QA records results; human approves publication.

## Proposed data contract
Manifest: `episode_id, export_id, schema_version, record_hash, edl_hash, artifacts[]`, each artifact has type, relative path, sha256, size, media properties as applicable. V1 full video, vertical Short, thumbnail, captions, artwork for art episodes, metadata; non-art episodes use explicit not-applicable for artwork. Media properties include width/height, rational FPS, codec, duration, audio tracks, language. Rights/asset audit refs, QA status, review state, revision. Keep publication credentials out; approval records user decision only, not proof of upload. Outputs external to Git except intentionally retained fixtures.

## Error handling and compatibility
Use explicit schema version, stable IDs, SI and frame/time conventions from [ICD-001](ICD-001-draft-frames.md). Reject invalid or unsupported required data; preserve diagnostic context. Version incompatible changes and document migrations. No automatic override of architecture or safety constraints. Exact encoding, required/optional fields, tolerances and error enumerations require CDR review.

## Contract tests to implement
Decode videos, check dimensions/duration/caption timing, checksum and missing files, metadata licensing review, approval required; verify no automatic upload and non-art fixture.
