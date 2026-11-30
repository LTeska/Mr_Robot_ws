"""Synthetic ICD-005 fixtures; no plans, images, or simulation output."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path

import pytest

from mr_robot_interfaces import ContractError, Validator, canonical_bytes
from mr_robot_materials import Deposition, Surface, SurfaceState

ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture(scope="module")
def validator():
    return Validator(ROOT)


@pytest.fixture
def surface():
    return Surface("fixture", "canvas", .4, .3)


@pytest.fixture
def engine(validator, surface):
    return Deposition(validator, surface, tool_id="fixture-pen")


def sample(seq, uv=(0, 0), *, phase="sample", cid="c1", valid=True, **changes):
    r = dict(schema_version="1.0.0", kind="contact_sample", episode_id="fixture",
             sequence=seq, timestamp_ns=seq*4_000_000, surface_id="canvas", tool_id="fixture-pen",
             contact_id=cid, phase=phase, intended_contact=valid, measured_contact=valid,
             contact_valid=valid, contact_uv_m=list(uv), normal_world=[0, 0, 1],
             force_N=.6 if valid else 0,
             actual_tcp_pose=dict(frame_id="world", child_frame_id="tool_tip",
                                  translation_m=[*uv, 1], rotation_xyzw=[0, .7071067811865476,
                                                                         0, .7071067811865476]))
    r.update(changes)
    return r


def draw(engine):
    records = [sample(0, phase="begin"), sample(1, (.0002, 0)),
               sample(2, (.0004, 0), phase="end", valid=False),
               sample(3, (.1, .1), phase="begin", valid=False, cid="travel"),
               sample(4, (.1, .1), phase="begin", cid="c2"),
               sample(5, (.1002, .1), cid="c2"),
               sample(6, (.1002, .1), phase="end", cid="c2", valid=False)]
    for r in records:
        before = deepcopy(r)
        engine.ingest(r)
        assert before == r
    return records


def test_lift_and_replay(engine, validator, surface):
    draw(engine)
    assert not engine.diagnostics
    events = engine.state.events
    assert [e["source_sequences"] for e in events] == [[0], [0,1], [4], [4,5]]
    assert engine.state.covered(.0001, 0)
    assert not engine.state.covered(.05, .05)
    assert engine.state.covered(.1, .1)
    replay = SurfaceState(validator, surface)
    for e in events:
        assert replay.apply(e)
        assert not replay.apply(e)
    assert replay.events == events
    cp, data = engine.state.checkpoint(timestamp_ns=28_000_000, sequence=0, path="state.json")
    restored = SurfaceState.restore(validator, surface, cp, data)
    assert restored.events == events
    assert restored.checkpoint(timestamp_ns=28_000_000, sequence=0, path="state.json") == (cp, data)


def test_boundary_clip(engine):
    engine.ingest(sample(0, (.2, .15), phase="begin"))
    assert engine.state.covered(.2, .15)
    assert engine.state.covered(.1998, .1498)
    assert not engine.state.covered(.20001, .15)
    assert not engine.state.covered(.2, .15001)
    assert engine.state.events[0]["path_uv_m"] == [[.2,.15]]


@pytest.mark.parametrize("changes", [{"sequence": 2}, {"timestamp_ns": 4_000_001},
    {"contact_uv_m": [.000251, 0]}, {"surface_id": "other"}, {"tool_id": "wrong"},
    {"force_N": .1}, {"contact_id": "wrong"}, {"phase": "begin"},
    {"contact_valid": False}, {"contact_uv_m": [.201, 0]},
    {"contact_valid": False, "fault": {"code": "CONTACT_FAULT", "message": "collision"}}])
def test_fault_latches_and_preserves_prefix(engine, changes):
    engine.ingest(sample(0, phase="begin"))
    bad = sample(1, (.0002,0))
    bad.update(changes)
    assert engine.ingest(bad) is None
    assert engine.diagnostics
    assert engine.ingest(sample(3, (.00021,0))) is None
    assert len(engine.state.events) == 1
    engine.ingest(sample(4, phase="end", valid=False))
    assert engine.ingest(sample(5, (.01,0), phase="begin", cid="c2"))
    assert len(engine.state.events) == 2


def test_unwanted_contact(engine):
    assert engine.ingest(sample(0, phase="begin", valid=False, measured_contact=True)) is None
    assert engine.diagnostics and not engine.state.events


def test_first_sample_without_begin(engine):
    assert engine.ingest(sample(0)) is None
    assert engine.diagnostics and not engine.state.events


def test_no_contact_no_marks(engine):
    for seq in range(3):
        assert engine.ingest(sample(seq, valid=False)) is None
    assert not engine.diagnostics and not engine.state.events


def test_declared_discontinuity(engine):
    engine.ingest(sample(0, phase="begin"))
    engine.discontinuity(dict(schema_version="1.0.0", kind="discontinuity", episode_id="fixture",
                              sequence=0, timestamp_ns=1, end_ns=4_000_000,
                              stream_id="contact", reason="gap"))
    assert engine.ingest(sample(1, (.0001,0))) is None
    assert engine.diagnostics[-1]["code"] == "DATA_GAP"
    assert len(engine.state.events) == 1


def test_invalid_end_cannot_clear_fault(engine):
    engine.ingest(sample(0, phase="begin"))
    engine.ingest(sample(1, (.001,0)))
    engine.ingest(sample(2, phase="end", valid=False, cid="wrong"))
    assert engine.ingest(sample(3, phase="begin", cid="new")) is None
    assert len(engine.state.events) == 1


def test_reused_contact_id(engine):
    engine.ingest(sample(0, phase="begin"))
    engine.ingest(sample(1, phase="end", valid=False))
    assert engine.ingest(sample(2, phase="begin")) is None
    assert engine.diagnostics


def test_order_rejected(engine):
    engine.ingest(sample(0, phase="begin"))
    engine.ingest(sample(1, (.0001,0)))
    with pytest.raises(ContractError):
        engine.ingest(sample(1))
    with pytest.raises(ContractError):
        engine.ingest(sample(2, timestamp_ns=1))
    assert len(engine.state.events) == 2


def test_checkpoint_prefix_plus_tail(engine, validator, surface):
    first = engine.ingest(sample(0, phase="begin"))
    cp, data = engine.state.checkpoint(timestamp_ns=0, sequence=0, path="state.json")
    second = engine.ingest(sample(1, (.0002,0)))
    restored = SurfaceState.restore(validator, surface, cp, data)
    assert not restored.apply(first)
    assert restored.apply(second)
    assert restored.events == engine.state.events


@pytest.mark.parametrize("mutation", ["bytes", "hash", "count", "scope", "time", "noncanonical",
                                      "duplicate", "invalid_source"])
def test_checkpoint_rejection(engine, validator, surface, mutation):
    draw(engine)
    cp, data = engine.state.checkpoint(timestamp_ns=28_000_000, sequence=0, path="state.json")
    if mutation == "bytes":
        data += b" "
    elif mutation == "hash":
        cp["state"]["sha256"] = "a"*64
    elif mutation == "count":
        cp["last_event_sequence"] += 1
    elif mutation == "scope":
        cp["width_m"] = .3
    elif mutation == "time":
        cp["timestamp_ns"] = 0
    else:
        events = engine.state.events
        if mutation == "duplicate":
            events.append(events[-1])
        elif mutation == "invalid_source":
            events[1]["source_sequences"] = [0, 2]
        data = canonical_bytes({"events": events})
        if mutation == "noncanonical":
            data += b" "
        cp["state"].update(bytes=len(data), sha256=sha256(data).hexdigest())
    with pytest.raises(ContractError):
        SurfaceState.restore(validator, surface, cp, data)


def test_conflicting_duplicate(engine):
    event = engine.ingest(sample(0, phase="begin"))
    event["timestamp_ns"] += 1
    with pytest.raises(ContractError, match="CONFLICT"):
        engine.state.apply(event)
    assert len(engine.state.events) == 1


def test_empty_checkpoint_rejected(engine):
    with pytest.raises(ContractError, match="UNSUPPORTED"):
        engine.state.checkpoint(timestamp_ns=0, sequence=0, path="state.json")


def test_mutation_isolation(engine):
    event = engine.ingest(sample(0, phase="begin"))
    event["path_uv_m"][0][0] = 1
    engine.state.events[0]["path_uv_m"][0][0] = 1
    assert engine.state.events[0]["path_uv_m"] == [[0,0]]


def test_integer_clock(engine):
    with pytest.raises(ContractError):
        engine.ingest(sample(0, phase="begin", sequence=0.0))
    assert not engine.state.events


def test_failed_begin_requires_matching_recovery(engine):
    engine.ingest(sample(0, phase="begin"))
    engine.ingest(sample(1, phase="end", valid=False))
    prefix = engine.state.events
    engine.ingest(sample(2, phase="begin", cid="failed", valid=False, measured_contact=True))
    engine.ingest(sample(3, phase="end", cid="unrelated", valid=False))
    assert engine.ingest(sample(4, phase="begin", cid="new")) is None
    assert engine.state.events == prefix
    engine.ingest(sample(5, phase="end", cid="failed", valid=False))
    assert engine.ingest(sample(6, phase="begin", cid="fresh"))
    assert engine.state.events[:-1] == prefix


def test_unidentified_discontinuity_recovery(engine):
    engine.ingest(sample(0, phase="begin"))
    engine.ingest(sample(1, phase="end", valid=False))
    prefix = engine.state.events
    engine.discontinuity(dict(schema_version="1.0.0", kind="discontinuity", episode_id="fixture",
                              sequence=0, timestamp_ns=4_000_000, end_ns=8_000_000,
                              stream_id="contact", reason="gap"))
    engine.ingest(sample(2, phase="end", valid=False, cid="unrelated"))
    assert engine.ingest(sample(3, phase="begin", cid="blocked")) is None
    release = sample(4, phase="end", valid=False, cid="release")
    for changes in ({"measured_contact": True}, {"intended_contact": True},
                    {"tool_id": "wrong"}, {"surface_id": "wrong"}, {"sequence": 5},
                    {"actual_tcp_pose": dict(release["actual_tcp_pose"], frame_id="canvas")},
                    {"fault": {"code": "CONTACT_FAULT", "message": "uncertain"}}):
        with pytest.raises(ContractError):
            engine.ingest(dict(release, **changes), recover_unidentified=True)
        assert engine.state.events == prefix
    assert engine.ingest(release, recover_unidentified=True) is None
    assert engine.state.events == prefix
    assert engine.ingest(sample(5, phase="begin", cid="fresh"))
    assert engine.state.events[:-1] == prefix


@pytest.mark.parametrize("cid", ["failed", "blocked", "release"])
def test_recovery_requires_fresh_identity(engine, cid):
    engine.ingest(sample(0, phase="begin", cid="failed", valid=False, measured_contact=True))
    engine.ingest(sample(1, phase="begin", cid="blocked"))
    with pytest.raises(ContractError):
        engine.ingest(sample(2, phase="end", valid=False, cid="release"), recover_unidentified=True)
    engine.ingest(sample(2, phase="end", valid=False, cid="release"))
    engine.ingest(sample(3, phase="end", valid=False, cid="failed"))
    assert engine.ingest(sample(4, phase="begin", cid=cid)) is None
    assert not engine.state.events


def test_discontinuity_with_active_identity_requires_matching_end(engine):
    engine.ingest(sample(0, phase="begin"))
    prefix = engine.state.events
    engine.discontinuity(dict(schema_version="1.0.0", kind="discontinuity", episode_id="fixture",
                              sequence=0, timestamp_ns=1, end_ns=4_000_000,
                              stream_id="contact", reason="gap"))
    with pytest.raises(ContractError):
        engine.ingest(sample(1, phase="end", valid=False, cid="other"), recover_unidentified=True)
    engine.ingest(sample(1, phase="end", valid=False, cid="other"))
    assert engine.ingest(sample(2, phase="begin", cid="blocked")) is None
    engine.ingest(sample(3, phase="end", valid=False))
    assert engine.state.events == prefix
    assert engine.ingest(sample(4, phase="begin", cid="fresh"))


def test_gap_before_active_requires_explicit_recovery(engine, validator, surface):
    replay = Deposition(validator, surface, tool_id="fixture-pen")
    records = [(sample(1, phase="begin", cid="missing_prefix"), False),
               (sample(2, phase="end", cid="missing_prefix", valid=False), False),
               (sample(3, phase="begin", cid="blocked"), False),
               (sample(4, phase="end", cid="release", valid=False), True),
               (sample(5, phase="begin", cid="fresh"), False)]
    for record, flag in records:
        assert engine.ingest(record, recover_unidentified=flag) == replay.ingest(
            record, recover_unidentified=flag)
    assert [e["source_sequences"] for e in engine.state.events] == [[5]]
    assert engine.state.events == replay.state.events
    assert engine.diagnostics == replay.diagnostics


@pytest.mark.parametrize("source", ["discontinuity", "sequence_gap"])
def test_pre_active_fault_survives_additional_uncertainty(engine, validator, surface, source):
    replay = Deposition(validator, surface, tool_id="fixture-pen")

    def ingest(record, flag=False):
        before = deepcopy(record)
        result = engine.ingest(record, recover_unidentified=flag)
        assert result == replay.ingest(record, recover_unidentified=flag)
        assert record == before
        assert engine.state.events == replay.state.events
        assert engine.diagnostics == replay.diagnostics
        return result

    assert ingest(sample(0, phase="begin"))
    ingest(sample(1, phase="end", valid=False))
    prefix = engine.state.events
    ingest(sample(2, phase="begin", cid="failed", valid=False, measured_contact=True))
    if source == "discontinuity":
        record = dict(schema_version="1.0.0", kind="discontinuity", episode_id="fixture",
                      sequence=0, timestamp_ns=8_000_001, end_ns=12_000_000,
                      stream_id="contact", reason="gap")
        for consumer in (engine, replay):
            consumer.discontinuity(record)
        seq = 3
    else:
        ingest(sample(4, phase="end", valid=False, cid="failed"))  # gap cannot recover
        seq = 5
    for cid in ("unrelated", "failed"):
        for consumer in (engine, replay):
            with pytest.raises(ContractError):
                consumer.ingest(sample(seq, phase="end", valid=False, cid=cid),
                                recover_unidentified=True)
            assert consumer.state.events == prefix
    ingest(sample(seq, phase="end", valid=False, cid="unrelated"))
    assert ingest(sample(seq+1, phase="begin", cid="blocked")) is None
    ingest(sample(seq+2, phase="end", valid=False, cid="failed"))
    assert ingest(sample(seq+3, phase="begin", cid="still_blocked")) is None
    assert engine.state.events == prefix
    ingest(sample(seq+4, phase="end", valid=False, cid="release"), True)
    assert engine.state.events == prefix
    assert ingest(sample(seq+5, phase="begin", cid="fresh"))
    assert engine.state.events[:-1] == prefix


def test_repeated_uncertainty_cannot_erase_known_obligation(engine):
    engine.ingest(sample(0, phase="begin", cid="failed", valid=False, measured_contact=True))
    for seq in (0, 1):
        engine.discontinuity(dict(schema_version="1.0.0", kind="discontinuity",
                                  episode_id="fixture", sequence=seq, timestamp_ns=seq, end_ns=seq,
                                  stream_id="contact", reason="gap"))
    with pytest.raises(ContractError):
        engine.ingest(sample(1, phase="end", valid=False, cid="release"),
                      recover_unidentified=True)
    engine.ingest(sample(1, phase="end", valid=False, cid="failed"))
    assert engine.ingest(sample(2, phase="begin", cid="blocked")) is None
    engine.ingest(sample(3, phase="end", valid=False, cid="release"),
                  recover_unidentified=True)
    assert engine.ingest(sample(4, phase="begin", cid="fresh"))
    assert [e["source_sequences"] for e in engine.state.events] == [[4]]
