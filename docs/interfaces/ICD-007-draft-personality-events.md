# ICD-007 — Personality and communication events

Revision 0.6.0 | Draft, not frozen or implemented.

## Authority
Personality proposes text/gestures; orchestrator approves execution and robotics validates gestures; director maps events to presentation time.

## Proposed data contract
Event: `event_id, episode_id, timestamp_ns, sequence, event_type, source_ref, text?, language?, gesture_id?, emotion_tag?, priority?, duration_hint_s?, approval_state`. V1 scripted/event-driven captions; voice optional future. Event source may be real simulation event or declared script beat; do not invent successful actions. Text is independent of voice/caption rendering. Gesture is a named high-level request, never direct joints. LLM drafts untrusted until validated; viewer inputs cannot alter canon or issue commands. Avoid duplicate caption/voice presentation unless configured.

## Error handling and compatibility
Use explicit schema version, stable IDs, SI and frame/time conventions from [ICD-001](ICD-001-draft-frames.md). Reject invalid or unsupported required data; preserve diagnostic context. Version incompatible changes and document migrations. No automatic override of architecture or safety constraints. Exact encoding, required/optional fields, tolerances and error enumerations require CDR review.

## Contract tests to implement
Same dialogue event creates readable caption without voice; voice-compatible metadata survives; reject raw joint instructions, invalid event references and unsafe gesture; verify timing after time-lapse.
