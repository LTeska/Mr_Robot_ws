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
