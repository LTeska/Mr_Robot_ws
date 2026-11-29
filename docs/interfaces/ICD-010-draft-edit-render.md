# ICD-010 — Edit decision list and rendering

DOC-003 / revision 0.8.0 | Interchange 1.0.0; controlled implementation input on owner acceptance of [CDR-001](../development/CDR-001.md). Runtime validation pending.

## Authority
Director owns edit intent; Blender consumes execution record and outputs frames; production conforms edit/audio/captions.

## Proposed data contract
EDL: `edl_id, record_id/hash, schema_version, output_profile, clips[]`, clip contains source_start_ns/source_end_ns, media_start_frame, frame_count, camera_id/path_ref, speed mapping, transition, override provenance. Use rational FPS numerator/denominator; source-to-media mapping explicit, monotonic per clip, cuts permitted. Audio/captions have media timeline; preserve readability under speed changes. Render job identifies geometry/assets, record, frame set, camera, settings and output checksums. Frames independently resumable. Rendering may stylize illumination, not modify executed motion or marks. Highest sustainable profile determined by benchmark.

## Error handling and compatibility
Use explicit schema version, stable IDs, SI and frame/time conventions from [ICD-001](ICD-001-draft-frames.md). Reject invalid or unsupported required data; preserve diagnostic context. Version incompatible changes and document migrations. No automatic override of architecture or safety constraints. Encoding, field shapes and error codes are now specified by the candidate schema; runtime tolerances and implementation require measured verification and Master review.

## Contract tests to implement
Golden cut/time-lapse mapping, caption timing, render interrupted/resumed with same job hash; reject gaps or ambiguous frame ownership; verify actual artwork replay.

## DOC-003 binding candidate

Cuts only in V1 interchange; future transitions require revision. Each clip owns half-open media frames [start,start+count), contiguous from zero. Source interval [start,end); frame k maps to start + (end-start)*k/count, using exact rational arithmetic before sampling. FPS is rational; captions use half-open frame ranges on final media time, and may be held/cut for readability without inventing dialogue. Render job frame indices unique; cache keys include record, EDL, geometry, assets, settings and renderer version.

Record kinds: `edit_plan`, `render_job`. Exact field names, required/optional status and value types: [interchange schema](schemas/interchange-v1.schema.json). Representative records: [fixtures](fixtures/valid-records.json). See [shared contract rules](contract-rules.md) for versioning, errors and test scope. Where earlier prose uses shorthand field names, the schema and this section take precedence.
