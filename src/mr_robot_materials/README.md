# Materials — TOOL-01A / TOOL-01A-R1 offline increment

Interchange 1.0.0. This implementation accepts **validated measured-contact
records** from Tools (or clearly identified offline fixtures), not art plans,
source images, renderer events or commanded poses. No runtime adapter included.

`Deposition(validator, Surface(episode_id, surface_id, width_m, height_m),
tool_id=...)` consumes one contact stream scoped to a single bound pen and
surface. `ingest(sample)` returns an immutable-by-copy deposition event or None.
`diagnostics` exposes private copied fault evidence (not a new wire kind). Input
samples are not changed. The caller must retain raw input and stop/record faults;
only the caller can establish actual stream authenticity. Do not feed a merely
schema-valid untrusted contact stream into the material producer.

- A valid begin deposits one round point. A sample extends only a preceding
  consecutive valid sample of the same active contact. End does not deposit.
- Spatial spacing max 0.25 mm; an additional conservative offline interval
  ceiling of 4 ms reflects the 250 Hz trial cadence. This is a proposed fixture
  gap policy, not a runtime tolerance. A missing sequence, excess spacing,
  invalid contact or declared discontinuity faults and blocks the contact. A
  clean explicit end followed by a fresh contact ID permits a new segment in
  the fixture. R1 binds that end to the active contact, or the first faulted
  contact ID when no active contact exists. Unrelated end records cannot
  clear or replace a known fault identity. An identified active contact keeps
  its identity even across a discontinuity. Without an active identity, a
  missing sequence or declared discontinuity adds an unidentified recovery
  obligation. R2 preserves an existing identified pre-active fault alongside
  that obligation. A matching clean end clears only the known obligation;
  the unidentified one remains latched. Subsequent ordinary ends cannot clear
  an unidentified fault. Existing active-contact discontinuities remain bound
  to the active identity.
- For unidentified scope only, the trusted offline adapter may explicitly call
  `ingest(released_end, recover_unidentified=True)` after independently
  establishing release and a safe local boundary. This requires a consecutive
  sequence, nonregressing timestamp, correct episode/tool/surface, world-to-tip
  pose frames, no measured contact, no contact intent and no fault. The flag
  cannot bypass a known fault identity or clear an active contact. If both
  obligations exist, first consume a matching clean end without the flag, then
  a separate consecutive released end with the flag. An invalid
  explicit request raises `ContractError` before consuming that sample. The
  adapter must preserve raw evidence and retain the explicit recovery action
  for replay; the flag is subsystem-local, not a new interchange field or
  automatic runtime recovery authorization. Recovery never adds ink. The next
  deposited begin requires a fresh contact ID; IDs of faulted or suppressed
  valid contacts and end records cannot be reused.
- `discontinuity(record)` consumes a matching ICD-009 `discontinuity` record
  for stream ID `contact` (private fixture binding). It latches the contact
  fault. Gap detection adds a local diagnostic; a future recorder adapter must
  emit authoritative discontinuity records and mark partial runs appropriately.
- Malformed/out-of-order records raise `ContractError`; the adapter must stop,
  retain evidence and signal discontinuity, not catch and silently continue.
- Round-capped 1 mm opaque linear-black paths are authoritative ordered vector
  events with exact source sequences, source timestamp and deterministic IDs.
  The footprint is the union of disks/capsules intersected with the centered
  active rectangle. `SurfaceState.covered(u,v)` evaluates this definition
  analytically, retaining original centerline points; no rasterization or
  commanded-path clipping. Outside-bound nib centers never create ink.

## Replay and checkpoint

`SurfaceState.apply(event)` verifies scope, order, identity, material model,
source continuity and path constraints. Exact duplicate events return False;
conflicting identities or broken sequence raise. `events` returns deep copies.
Replay is a consumer of trusted producer events; it cannot infer whether an
upstream producer fabricated records. The cross-package test compares direct
state, independent replay of original contact samples, and restored event state.

`checkpoint(timestamp_ns=..., sequence=..., path=...)` returns a shared
`surface_checkpoint` record plus canonical UTF-8 bytes of the ordered prefix
object `{"events":[...]}`. The caller writes those exact bytes and resolves
artifact path within its bundle using shared `bundle_path`/`verify_artifact`.
`SurfaceState.restore(...)` takes verified payload bytes (checks exact length,
SHA-256, canonical encoding, scope, prefix length and event order); subsequent
material events can replay from the checkpoint. Checkpoint sequence ordering and
artifact path handling belong to the recorder. No empty-surface checkpoint is
invented: shared last_event_sequence has no empty sentinel, so the operation
raises UNSUPPORTED. This restores artwork only, not an in-flight contact state,
robot state, fault recovery, or permission to resume interrupted execution.

See `../mr_robot_tools/README.md` for commands and handoff.
