# TOOL-01A-R1 — Corrective source review handoff

Master Architecture authorized TOOL-CR-001 and TOOL-CR-002 corrections; final
acceptance pending. TOOL-01B authorization retained but geometry is not included.

- Parent commit on BART: `9196464221dff504c636cf3431d080aa49320e65`.
- Parent tree: `cb30e500d1e0ad7f8995d4220536b2d697b414bd`.
- DOC-006 baseline: `85f903ad0a9d2814da6cafd03f0f29ff253e9c24`.
- Owner confirmed exact parent locally/remotely, clean worktree, Python 3.14.4,
  76 subsystem tests and Ruff before R1.
- Isolated reconstruction used the cumulative A review patch; parent tree
  matched exactly. No access to BART or its actual commit object.
- Only owned tools/materials paths; no dependencies or shared authority edits.

## TOOL-CR-001

The pen evaluator now checks nominal +X orientation (approved offline 1e-9
axis comparison), copies declared limits at construction and requires measured
force to satisfy both the declared band, if present, and fixed trial band.
A declared pen_compliance prismatic joint requires exactly one matching
measurement with position equal to axial deflection and within declared
inclusive bounds; absolute measured velocity must not exceed its limit.
Missing measurement faults DATA_GAP; inconsistent identity/position faults
CONTACT_FAULT; declared limit violations fault LIMIT. Wrong nominal axis raises
STALE_REVISION at construction. No-joint legacy fixtures still use independent
axial deflection and empty joint measurements; undeclared joints are rejected.
Generic articulated definition validation is unchanged. Broad declarations do
not relax trial limits; an empty effective range cannot yield valid contact.

## TOOL-CR-002

The consumer preserves the active contact ID, or first faulted contact ID when
no active contact exists. Ordinary unrelated ends cannot clear a known fault.
An unidentified discontinuity or missing sequence without active contact
requires explicit subsystem-local recovery via
`ingest(released_end, recover_unidentified=True)`. A subsequent missing-evidence
boundary without active contact makes any previously known pre-active fault
unidentified. Active identity is retained across gaps. The explicit flag is
not a bypass for a known identity. It requires the trusted adapter to establish
release and safe boundary, and the end must be in scope, consecutive, correctly
framed, noncontact, non-intended and fault-free. Invalid explicit requests raise
before consuming the sample. Ordinary faulting samples are consumed and logged.
Prior artwork remains intact. Failed/suppressed valid contact IDs and ends are
reserved, and recovery must be followed by a fresh begin. For deterministic
contact replay the adapter must retain recovery actions as well as observations
and discontinuities. No new wire schema, runtime recovery authority, or live
contact-state checkpoint is introduced.

## Evidence

Four reproductions (three CR-001 contradictions and unrelated end CR-002)
failed on the exact original tree before changes. The corrected offline suite
passes 100 tests (76 existing + 24 added), root foundation 60, reference
checks 22 positive + 21 negative + 5 cross-record/arithmetic. Documentation
manifest, compilation and Git whitespace checks passed. Synthetic inputs only.
Isolated environment Python 3.13.5, pytest 9.0.2, jsonschema 4.26.0; no Ruff
installed, no dependencies installed. BART Python 3.14.4 and Ruff pending.

TOOL-I01 and TOOL-I02 remain open with previously approved dispositions.
Role 11 must update compatibility fixtures for explicit unidentified recovery;
role 03/11 must preserve raw observations and recovery provenance. Original
pen geometry, runtime calibration, dynamics and formal V1 remain gated or
pending. Do not merge independently. Submit R1 evidence to Master for review.
