# ICD-007 — Personality and communication events

DOC-003 / revision 0.8.0 | Interchange 1.0.0; controlled implementation input on owner acceptance of [CDR-001](../development/CDR-001.md). Runtime validation pending.

## Authority
Personality proposes text/gestures; orchestrator approves execution and robotics validates gestures; director maps events to presentation time.

## Proposed data contract
Event: `event_id, episode_id, timestamp_ns, sequence, event_type, source_ref, text?, language?, gesture_id?, emotion_tag?, priority?, duration_hint_s?, approval_state`. V1 scripted/event-driven captions; voice optional future. Event source may be real simulation event or declared script beat; do not invent successful actions. Text is independent of voice/caption rendering. Gesture is a named high-level request, never direct joints. LLM drafts untrusted until validated; viewer inputs cannot alter canon or issue commands. Avoid duplicate caption/voice presentation unless configured.

## Error handling and compatibility
Use explicit schema version, stable IDs, SI and frame/time conventions from [ICD-001](ICD-001-draft-frames.md). Reject invalid or unsupported required data; preserve diagnostic context. Version incompatible changes and document migrations. No automatic override of architecture or safety constraints. Encoding, field shapes and error codes are now specified by the candidate schema; runtime tolerances and implementation require measured verification and Master review.

## Contract tests to implement
Same dialogue event creates readable caption without voice; voice-compatible metadata survives; reject raw joint instructions, invalid event references and unsafe gesture; verify timing after time-lapse.

## DOC-003 binding candidate

A dialogue needs text and language; gesture needs gesture_id; reactions need text or gesture. Only approved events enter public presentation. An approved gesture request still requires robotics feasibility. Caption and optional voice are two presentations of the same event, not two independent statements.

Record kinds: `personality_event`. Exact field names, required/optional status and value types: [interchange schema](schemas/interchange-v1.schema.json). Representative records: [fixtures](fixtures/valid-records.json). See [shared contract rules](contract-rules.md) for versioning, errors and test scope. Where earlier prose uses shorthand field names, the schema and this section take precedence.
