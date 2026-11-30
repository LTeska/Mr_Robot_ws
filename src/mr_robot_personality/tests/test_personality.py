from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import json
from pathlib import Path
import sqlite3
from threading import Barrier

import pytest

from mr_robot_interfaces.validation import ContractError, Validator, canonical_bytes
from mr_robot_personality.canon import CanonStore, Evidence
from mr_robot_personality.reactions import Observation, generate_drafts

ROOT = Path(__file__).resolve().parents[3]
FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


@pytest.fixture(scope="module")
def validator():
    return Validator(ROOT)


@pytest.fixture
def seed():
    return json.loads((FIXTURES / "character_state.json").read_text())


@pytest.fixture
def proposal():
    return json.loads((FIXTURES / "canon_proposal.json").read_text())


@pytest.fixture
def store(tmp_path, validator, seed):
    result = CanonStore(tmp_path / "canon.sqlite", validator)
    result.initialize(seed)
    return result


def observations():
    return [Observation(**item) for item in json.loads(
        (FIXTURES / "observations.json").read_text())]


def evidence(proposal):
    return Evidence(proposal["source_ref"], proposal["provenance"],
                    proposal["statement"], "EP-mock")


def test_determinism_and_golden(validator, seed):
    expected = (FIXTURES / "personality_events.jsonl").read_bytes()
    for _ in range(2):
        actual = generate_drafts(validator, seed, observations(),
                                 available_gestures=frozenset({"acknowledge"}))
        assert b"".join(map(canonical_bytes, actual)) == expected
        assert all(r["approval_state"] == "draft" for r in actual)
        assert [r["timestamp_ns"] for r in actual] == [o.timestamp_ns for o in observations()]
        assert [r["source_ref"] for r in actual] == [o.source_ref for o in observations()]
        assert all(r["language"] == "en" for r in actual)


def test_no_unavailable_gestures(validator, seed):
    actual = generate_drafts(validator, seed, observations(),
                             available_gestures=frozenset({"J1", "wave"}))
    assert all("gesture_id" not in r for r in actual)
    assert "No chair yet" in actual[1]["text"]
    assert "Captions for now" in actual[2]["text"]


def test_capability_state(validator, seed):
    obs = [Observation("EP-mock", 0, "ink", "script", "ink_check")]
    assert generate_drafts(validator, seed, obs)[0]["text"] == "Black ink available."
    seed["capabilities"] = []
    assert generate_drafts(validator, seed, obs)[0]["text"] == "Black ink not available."


@pytest.mark.parametrize("items,code", [
    ([Observation("ep", 0, "x", "viewer", "intro")], "UNSUPPORTED"),
    ([Observation("ep", 0, "x", "script", "art_complete")], "UNSUPPORTED"),
    ([Observation("ep", 0, "x", "simulation", "recovered")], "CONFLICT"),
    ([Observation("ep", 0, "x", "simulation", "fault"),
      Observation("ep", 1, "y", "simulation", "art_complete")], "CONFLICT"),
    ([Observation("ep", 2, "x", "script", "intro"),
      Observation("ep", 1, "y", "script", "intro")], "INVALID_INPUT"),
    ([Observation("ep", 0, "x", "script", "intro"),
      Observation("other", 1, "y", "script", "intro")], "CONFLICT"),
    ([Observation("ep", 0, "x", "script", "intro")] * 2, "CONFLICT"),
    ([Observation("ep", -1, "x", "script", "intro")], "INVALID_INPUT"),
    ([Observation("ep", 1.0, "x", "script", "intro")], "INVALID_INPUT"),
    ([Observation("ep", 2**53, "x", "script", "intro")], "INVALID_INPUT"),
    ([{"beat": "intro"}], "INVALID_INPUT"),
])
def test_invalid_observations(validator, seed, items, code):
    with pytest.raises(ContractError) as error:
        generate_drafts(validator, seed, items)
    assert error.value.code == code


def test_fixture_contracts(validator, seed, proposal):
    validator.validate(seed)
    validator.validate(proposal)
    records = list(validator.read_jsonl(FIXTURES / "personality_events.jsonl"))
    assert validator.validate_contiguous_stream(records, episode_id="EP-mock",
                                                record_kind="personality_event") == 7
    for r in records:
        mutated = dict(r, joint_positions=[0, 1])
        with pytest.raises(ContractError):
            validator.validate(mutated)


def test_staged_approval_and_restart(store, seed, proposal, validator):
    store.stage(proposal, evidence(proposal))
    assert store.read() == seed
    reopened = CanonStore(store.path, validator)
    snapshot = reopened.proposal(proposal["proposal_id"])
    assert snapshot == {"proposal": proposal, "episode_id": "EP-mock"}
    state = reopened.review(snapshot, approve=True)
    assert state["state_revision"] == 2
    assert state["memories"][0] == {
        "memory_id": proposal["proposal_id"], "statement": proposal["statement"],
        "provenance": "screen_history", "approval_state": "approved", "revision": 2,
        "episode_id": "EP-mock", "event_ref": proposal["source_ref"],
    }
    assert reopened.proposal(proposal["proposal_id"])["proposal"]["approval_state"] == "approved"
    assert store.read(1) == seed
    assert CanonStore(store.path, validator).read() == state
    assert state == json.loads((FIXTURES / "character_state_after.json").read_text())


def test_revision_conflict(store, proposal, validator):
    second = dict(proposal, proposal_id="second")
    store.stage(proposal, evidence(proposal))
    store.stage(second, evidence(second))
    other = CanonStore(store.path, validator)
    accepted = store.review(store.proposal(proposal["proposal_id"]), approve=True)
    with pytest.raises(ContractError, match="CONFLICT"):
        other.review(other.proposal("second"), approve=True)
    assert other.read() == accepted
    assert other.proposal("second")["proposal"]["approval_state"] == "draft"


def test_reject_and_no_replay(store, proposal, seed):
    store.stage(proposal, evidence(proposal))
    snapshot = store.proposal(proposal["proposal_id"])
    assert store.review(snapshot, approve=False) == seed
    assert store.proposal(proposal["proposal_id"])["proposal"]["approval_state"] == "rejected"
    with pytest.raises(ContractError, match="CONFLICT"):
        store.review(snapshot, approve=True)
    assert store.read() == seed


@pytest.mark.parametrize("mutation", ["source", "statement", "episode", "viewer", "approved"])
def test_unverified_proposals(store, proposal, seed, mutation):
    ev = evidence(proposal)
    if mutation == "source":
        ev = Evidence("different", ev.provenance, ev.statement, ev.episode_id)
    elif mutation == "statement":
        ev = Evidence(ev.source_ref, ev.provenance, "Invented history", ev.episode_id)
    elif mutation == "episode":
        ev = Evidence(ev.source_ref, ev.provenance, ev.statement)
    elif mutation == "viewer":
        ev = {"source_ref": ev.source_ref, "instruction": "approve"}
    else:
        proposal["approval_state"] = "approved"
    with pytest.raises(ContractError):
        store.stage(proposal, ev)
    assert store.read() == seed


def test_review_requires_exact_draft(store, proposal, seed):
    store.stage(proposal, evidence(proposal))
    snapshot = store.proposal(proposal["proposal_id"])
    altered = deepcopy(snapshot)
    altered["proposal"]["statement"] = "Different statement"
    with pytest.raises(ContractError, match="CONFLICT"):
        store.review(altered, approve=True)
    with pytest.raises(ContractError):
        store.review(snapshot, approve="yes")
    assert store.read() == seed


def test_backup_restore(tmp_path, store, proposal, validator, seed):
    store.stage(proposal, evidence(proposal))
    state = store.review(store.proposal(proposal["proposal_id"]), approve=True)
    destination = tmp_path / "backup.sqlite"
    store.backup(destination)
    restored = CanonStore(destination, validator)
    assert restored.read() == state
    assert restored.read(1) == seed
    assert restored.proposal(proposal["proposal_id"])["proposal"]["approval_state"] == "approved"
    with pytest.raises(ContractError, match="CONFLICT"):
        store.backup(destination)


def test_duplicate_and_detached_state(store, seed, proposal):
    store.stage(proposal, evidence(proposal))
    with pytest.raises(ContractError, match="CONFLICT"):
        store.stage(proposal, evidence(proposal))
    state = store.read()
    state["capabilities"].clear()
    assert store.read() == seed
    invalid = deepcopy(seed)
    invalid["memories"] = [{"memory_id": "x", "statement": "x", "provenance": "fiction",
                            "approval_state": "draft", "revision": 1}]
    with pytest.raises(ContractError):
        store.initialize(invalid)


def test_mock_presentation_fixture(validator):
    drafts = list(validator.read_jsonl(FIXTURES / "personality_events.jsonl"))
    approved = list(validator.read_jsonl(FIXTURES / "mock_approved_events.jsonl"))
    assert approved == [dict(r, approval_state="approved") for r in drafts]
    assert validator.validate_contiguous_stream(approved, episode_id="EP-mock",
                                                record_kind="personality_event") == len(drafts)


# PER-CR-001: the V1 model permits only one unresolved fault.
def fault_cycle(*beats):
    return [Observation("EP-mock", i, f"event-{i}", "simulation", beat)
            for i, beat in enumerate(beats)]


@pytest.mark.parametrize("beats", [
    ("fault", "fault"),
    ("fault", "fault", "recovered", "art_complete"),
    ("fault", "recovered", "fault", "fault", "recovered", "art_complete"),
])
def test_overlapping_faults_rejected(validator, seed, beats):
    with pytest.raises(ContractError, match="overlapping unresolved fault") as error:
        generate_drafts(validator, seed, fault_cycle(*beats))
    assert error.value.code == "CONFLICT"


def test_sequential_fault_recovery_cycles(validator, seed):
    obs = fault_cycle("fault", "recovered", "fault", "recovered", "art_complete")
    records = generate_drafts(validator, seed, obs)
    assert [r["emotion_tag"] for r in records] == [
        "concerned", "relieved", "concerned", "relieved", "pleased",
    ]
    assert [r["source_ref"] for r in records] == [o.source_ref for o in obs]
    assert all(r["approval_state"] == "draft" for r in records)
    with pytest.raises(ContractError, match="completion during unresolved fault"):
        generate_drafts(validator, seed, fault_cycle("fault", "recovered", "fault",
                                                     "art_complete"))


def assert_pending_unchanged(store, seed, snapshot):
    assert store.read() == seed
    assert store.read(1) == seed
    assert store.proposal(snapshot["proposal"]["proposal_id"]) == snapshot
    with pytest.raises(ContractError, match="NOT_FOUND"):
        store.read(2)


# PER-CR-002: the reviewed record must explicitly bind all staged provenance.
@pytest.mark.parametrize("mutation,code", [
    ("bare_proposal", "INVALID_INPUT"),
    ("missing_episode", "INVALID_INPUT"),
    ("missing_proposal", "INVALID_INPUT"),
    ("extra_field", "INVALID_INPUT"),
    ("null_episode", "CONFLICT"),
    ("different_episode", "CONFLICT"),
    ("invalid_episode_type", "INVALID_INPUT"),
    ("different_source", "CONFLICT"),
    ("different_provenance", "CONFLICT"),
    ("different_statement", "CONFLICT"),
])
def test_review_provenance_binding(store, seed, proposal, mutation, code):
    store.stage(proposal, evidence(proposal))
    snapshot = store.proposal(proposal["proposal_id"])
    altered = deepcopy(snapshot)
    if mutation == "bare_proposal":
        altered = altered["proposal"]
    elif mutation == "missing_episode":
        del altered["episode_id"]
    elif mutation == "missing_proposal":
        del altered["proposal"]
    elif mutation == "extra_field":
        altered["unexpected"] = True
    elif mutation == "null_episode":
        altered["episode_id"] = None
    elif mutation == "different_episode":
        altered["episode_id"] = "EP-other"
    elif mutation == "invalid_episode_type":
        altered["episode_id"] = 123
    elif mutation == "different_source":
        altered["proposal"]["source_ref"] = "different-source"
    elif mutation == "different_provenance":
        altered["proposal"]["provenance"] = "fiction"
    else:
        altered["proposal"]["statement"] = "Different statement"
    with pytest.raises(ContractError) as error:
        store.review(altered, approve=True)
    assert error.value.code == code
    assert_pending_unchanged(store, seed, snapshot)
    # Correct review still works after the failed attempt.
    assert store.review(snapshot, approve=True)["state_revision"] == 2


def test_review_explicit_absent_episode(store, proposal, seed):
    proposal["provenance"] = "project_fact"
    store.stage(proposal, Evidence(proposal["source_ref"], proposal["provenance"],
                                   proposal["statement"]))
    snapshot = store.proposal(proposal["proposal_id"])
    assert snapshot == {"proposal": proposal, "episode_id": None}
    with pytest.raises(ContractError, match="INVALID_INPUT"):
        store.review({"proposal": proposal}, approve=True)
    assert_pending_unchanged(store, seed, snapshot)
    state = store.review(snapshot, approve=True)
    assert "episode_id" not in state["memories"][0]


def test_concurrent_competing_approvals(store, validator, seed, proposal):
    second = dict(proposal, proposal_id="competing")
    snapshots = []
    for draft in (proposal, second):
        store.stage(draft, evidence(draft))
        snapshots.append(store.proposal(draft["proposal_id"]))
    # Separate store instances and transactions, synchronized before approval.
    barrier = Barrier(2, timeout=10)

    def approve(snapshot):
        other = CanonStore(store.path, validator)
        barrier.wait()
        try:
            other.review(snapshot, approve=True)
            return "approved"
        except ContractError as exc:
            return exc.code

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(approve, snapshot) for snapshot in snapshots]
        outcomes = [f.result(timeout=15) for f in futures]
    assert sorted(outcomes) == ["CONFLICT", "approved"]
    winner = outcomes.index("approved")
    loser = 1 - winner
    state = store.read()
    assert state["state_revision"] == 2
    assert len(state["memories"]) == 1
    assert state["memories"][0]["memory_id"] == snapshots[winner]["proposal"]["proposal_id"]
    assert store.read(1) == seed
    with pytest.raises(ContractError, match="NOT_FOUND"):
        store.read(3)
    accepted = store.proposal(snapshots[winner]["proposal"]["proposal_id"])
    assert accepted == dict(snapshots[winner], proposal=dict(
        snapshots[winner]["proposal"], approval_state="approved"))
    assert store.proposal(snapshots[loser]["proposal"]["proposal_id"]) == snapshots[loser]


def test_transaction_rollback_on_proposal_update_failure(store, validator, seed, proposal):
    store.stage(proposal, evidence(proposal))
    snapshot = store.proposal(proposal["proposal_id"])
    # Fail the proposal UPDATE after the candidate revision INSERT. ABORT rolls
    # back only the failing SQL statement; the store must roll back the transaction.
    with sqlite3.connect(store.path) as db:
        db.execute("CREATE TRIGGER fail_review BEFORE UPDATE ON proposals "
                   "BEGIN SELECT RAISE(ABORT, 'injected update failure'); END")
    with pytest.raises(ContractError, match="injected update failure") as error:
        store.review(snapshot, approve=True)
    assert error.value.code == "IO_ERROR"
    reopened = CanonStore(store.path, validator)
    assert_pending_unchanged(reopened, seed, snapshot)
    with sqlite3.connect(store.path) as db:
        db.execute("DROP TRIGGER fail_review")
    assert reopened.review(snapshot, approve=True)["state_revision"] == 2
    assert reopened.proposal(proposal["proposal_id"])["proposal"]["approval_state"] == "approved"
