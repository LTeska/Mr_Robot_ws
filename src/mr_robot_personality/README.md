# Personality Engine — PER-01

Role 07, branch `feature/personality`, worktree `~/Mr_Robot_worktrees/personality`.
Base `a75ab390bab622e88eb7ee60ede38345c8386263` (DOC-005), interchange
1.0.0, Character Bible 0.6.0. No geometry dependency or changes. Original
script templates; no external assets, model, ROS, Gazebo, Blender or network.

## Run from the assigned worktree

```bash
cd ~/Mr_Robot_worktrees/personality
source ~/.venvs/mr_robot_develop/bin/activate
export PYTHONPATH="$PWD/src/mr_robot_personality:$PWD/src/mr_robot_interfaces"
python -m pytest -q src/mr_robot_personality/tests
python -m ruff check src/mr_robot_personality
PYTHON="$HOME/.venvs/mr_robot_develop/bin/python" bash scripts/check_foundation.sh
```

No new third-party dependencies or editable installs. Uses the shared validator,
Python standard-library SQLite and the accepted pytest/Ruff tools. Python >=3.10
syntax. Tests use temporary databases; keep operational database files and backups
outside Git and supply the database path explicitly. No shared configuration changes.

## Private APIs and authority boundaries

- `reactions.generate_drafts(validator, state, observations, available_gestures=...)`:
  complete ordered episode batch of trusted `Observation` values to validated
  ICD-007 drafts; copies episode timestamps and references, assigns contiguous
  sequence and deterministic scoped IDs. No clock generation or execution. Source
  adapters must resolve refs and attest actual semantic events; script beats may
  not assert technical completion. A `fault` is a confirmed stopped fault and
  `recovered` is confirmed clearance, not an automatic retry or resumed motion.
  Mock assumes one unresolved fault at a time, and a full episode batch. This
  deliberately does not define an upstream event taxonomy or streaming protocol.
- `canon.CanonStore`: explicit operator initialization from approved empty-history
  seed; `stage(draft, evidence)` stores a draft with matching verified evidence;
  `review(exact_draft, approve=True/False)` is a trusted operator-only boundary.
  Transactions compare expected revision, append immutable approved snapshots,
  retain proposal decisions, reject stale/different/repeated reviews. `read(revision)`
  returns validated JSON snapshots; `backup(path)` uses SQLite consistent backup
  and refuses overwrite. `Evidence` is an adapter-attested source, not a proof of
  source authenticity; no viewer access, operator authentication or verification
  against actual episode manifests exists yet. Never construct trusted inputs from
  audience text. No dynamic preference/capability mutation or revision migration
  API in this milestone; accepted store selection is still a Master review item.
- The private types are not new interchange record kinds. Only ICD-007/011 records
  are exposed as fixture interchange. A caller must not equate approval with
  technical validation, media QA or publication. No generated record is approved
  automatically. The store does not turn reactions into canon automatically.

## Coordination fixtures (all synthetic, not canon or actual execution)

`fixtures/observations.json` is private mock input. `personality_events.jsonl`
contains seven drafts; `mock_approved_events.jsonl` illustrates explicit mock
orchestrator approval (not a live approval). `character_state.json` and
`character_state_after.json` show revisions 1 and 2; `canon_proposal.json` is the
pending proposal. The memory statement describes synthetic test artwork only.
Do not import the sample state into the real character database.

- Role 03: `acknowledge` is a **provisional mock gesture ID**, not a registered
  or feasible motion; withheld unless the supplied catalog includes it. Agree
  actual gesture names/capability registration and collision checks with 03/10.
- Role 09: use the mock-approved events for caption/time mapping tests, preserve
  source timestamps, sequence and language. Do not present drafts. No EDL timing
  or voice rendering here.
- Role 10: draft events are high-level requests; approval and scheduling are
  external, with actual gesture feasibility checked by 03. Provide trusted
  simulation or declared script sources. A new attempt or replay must not append
  this entire batch to an existing stream as though it were new execution.

## Evidence and limits

Archive checksum and embedded commit checked; docs manifest verified. Sandbox
Python 3.13.5: shared contract checker 22 positive, 21 negative, 5 cross-record
checks; 60 foundation pytest tests; subsystem tests cover deterministic golden
outputs, unsupported sources/gestures/capabilities, timestamp order, provenance,
fault/recovery, approvals, revision conflict, restart and SQLite backup recovery.
BART Python 3.14.4 and Ruff verification of the patch are pending; sandbox Ruff
unavailable. See the milestone handoff for final test counts.

V-06: partial character/canon fixture evidence only. V-07: timestamp/stream
fixtures only, no actual recording/replay. V-12: initial standalone process and
contract evidence only. No claim of complete acceptance. Runtime source reference
resolution, trusted operator wiring, gesture registry, media timing and publication
review remain integration work; no simulator or render runs performed. SQLite
is a proposed local implementation choice, not a new architecture decision.
