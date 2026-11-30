# Materials — TOOL-01A offline increment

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
  the fixture. This is not automatic runtime recovery authorization.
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
