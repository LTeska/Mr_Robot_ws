# ICD-012 — Production exports and metadata

DOC-003 / revision 0.8.0 | Interchange 1.0.0; controlled implementation input on owner acceptance of [CDR-001](../development/CDR-001.md). Runtime validation pending.

## Authority
Production assembles exports; QA records results; human approves publication.

## Proposed data contract
Manifest: `episode_id, export_id, schema_version, record_hash, edl_hash, artifacts[]`, each artifact has type, relative path, sha256, size, media properties as applicable. V1 full video, vertical Short, thumbnail, captions, artwork for art episodes, metadata; non-art episodes use explicit not-applicable for artwork. Media properties include width/height, rational FPS, codec, duration, audio tracks, language. Rights/asset audit refs, QA status, review state, revision. Keep publication credentials out; approval records user decision only, not proof of upload. Outputs external to Git except intentionally retained fixtures.

## Error handling and compatibility
Use explicit schema version, stable IDs, SI and frame/time conventions from [ICD-001](ICD-001-draft-frames.md). Reject invalid or unsupported required data; preserve diagnostic context. Version incompatible changes and document migrations. No automatic override of architecture or safety constraints. Encoding, field shapes and error codes are now specified by the candidate schema; runtime tolerances and implementation require measured verification and Master review.

## Contract tests to implement
Decode videos, check dimensions/duration/caption timing, checksum and missing files, metadata licensing review, approval required; verify no automatic upload and non-art fixture.

## DOC-003 binding candidate

Required outputs: full_video, at least one short, thumbnail, captions, metadata; artwork for art episodes, explicit not_applicable otherwise. Video artifacts carry media properties, Short is vertical, review approval requires QA passed and rights audit. Exact encoder/resolution and render profile are benchmark decisions. No upload or credentials. Hashes are verified on actual files at runtime; fixtures are synthetic and do not contain media.

Record kinds: `production_manifest`. Exact field names, required/optional status and value types: [interchange schema](schemas/interchange-v1.schema.json). Representative records: [fixtures](fixtures/valid-records.json). See [shared contract rules](contract-rules.md) for versioning, errors and test scope. Where earlier prose uses shorthand field names, the schema and this section take precedence.
