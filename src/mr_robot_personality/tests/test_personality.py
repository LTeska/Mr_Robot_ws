from copy import deepcopy
import json
from pathlib import Path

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
    assert reopened.proposal(proposal["proposal_id"]) == proposal
    state = reopened.review(proposal, approve=True)
    assert state["state_revision"] == 2
    assert state["memories"][0] == {
        "memory_id": proposal["proposal_id"], "statement": proposal["statement"],
        "provenance": "screen_history", "approval_state": "approved", "revision": 2,
        "episode_id": "EP-mock", "event_ref": proposal["source_ref"],
    }
    assert reopened.proposal(proposal["proposal_id"])["approval_state"] == "approved"
    assert store.read(1) == seed
    assert CanonStore(store.path, validator).read() == state
    assert state == json.loads((FIXTURES / "character_state_after.json").read_text())


def test_revision_conflict(store, proposal, validator):
    second = dict(proposal, proposal_id="second")
    store.stage(proposal, evidence(proposal))
    store.stage(second, evidence(second))
    other = CanonStore(store.path, validator)
    accepted = store.review(proposal, approve=True)
    with pytest.raises(ContractError, match="CONFLICT"):
        other.review(second, approve=True)
    assert other.read() == accepted
    assert other.proposal("second")["approval_state"] == "draft"


def test_reject_and_no_replay(store, proposal, seed):
    store.stage(proposal, evidence(proposal))
    assert store.review(proposal, approve=False) == seed
    assert store.proposal(proposal["proposal_id"])["approval_state"] == "rejected"
    with pytest.raises(ContractError, match="CONFLICT"):
        store.review(proposal, approve=True)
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
    altered = dict(proposal, statement="Different statement")
    with pytest.raises(ContractError, match="CONFLICT"):
        store.review(altered, approve=True)
    with pytest.raises(ContractError):
        store.review(proposal, approve="yes")
    assert store.read() == seed


def test_backup_restore(tmp_path, store, proposal, validator, seed):
    store.stage(proposal, evidence(proposal))
    state = store.review(proposal, approve=True)
    destination = tmp_path / "backup.sqlite"
    store.backup(destination)
    restored = CanonStore(destination, validator)
    assert restored.read() == state
    assert restored.read(1) == seed
    assert restored.proposal(proposal["proposal_id"])["approval_state"] == "approved"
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
