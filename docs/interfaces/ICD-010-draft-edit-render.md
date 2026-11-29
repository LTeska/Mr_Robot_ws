# ICD-010 — Edit decision list and rendering

Revision 0.6.0 | Draft, not frozen or implemented.

## Authority
Director owns edit intent; Blender consumes execution record and outputs frames; production conforms edit/audio/captions.

## Proposed data contract
EDL: `edl_id, record_id/hash, schema_version, output_profile, clips[]`, clip contains source_start_ns/source_end_ns, media_start_frame, frame_count, camera_id/path_ref, speed mapping, transition, override provenance. Use rational FPS numerator/denominator; source-to-media mapping explicit, monotonic per clip, cuts permitted. Audio/captions have media timeline; preserve readability under speed changes. Render job identifies geometry/assets, record, frame set, camera, settings and output checksums. Frames independently resumable. Rendering may stylize illumination, not modify executed motion or marks. Highest sustainable profile determined by benchmark.

## Error handling and compatibility
Use explicit schema version, stable IDs, SI and frame/time conventions from [ICD-001](ICD-001-draft-frames.md). Reject invalid or unsupported required data; preserve diagnostic context. Version incompatible changes and document migrations. No automatic override of architecture or safety constraints. Exact encoding, required/optional fields, tolerances and error enumerations require CDR review.

## Contract tests to implement
Golden cut/time-lapse mapping, caption timing, render interrupted/resumed with same job hash; reject gaps or ambiguous frame ownership; verify actual artwork replay.
