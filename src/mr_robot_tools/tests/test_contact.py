"""All measurements in these tests are synthetic, not executed artwork."""
from copy import deepcopy
from math import sqrt
from pathlib import Path

import pytest

from mr_robot_interfaces import ContractError, Validator
from mr_robot_tools import ContactEvaluator, PenCalibration, actual_mount_tcp, validate_definition

ROOT = Path(__file__).resolve().parents[3]
DOWN = [0, sqrt(0.5), 0, sqrt(0.5)]  # +X -> -Z


def pose(parent, child, xyz, q=None):
    return dict(frame_id=parent, child_frame_id=child, translation_m=xyz,
                rotation_xyzw=q if q is not None else [0, 0, 0, 1])


@pytest.fixture(scope="module")
def validator():
    return Validator(ROOT)


@pytest.fixture
def calibration():
    return PenCalibration("fixture-pen", "fixture-v1", "mr01", "cal1",
                          pose("tool_mount", "tool_tip", [0.22, 0, 0]))


@pytest.fixture
def definition(calibration):
    return dict(schema_version="1.0.0", kind="tool_definition", tool_id=calibration.tool_id,
                revision=calibration.tool_revision, compatible_mount_id=calibration.mount_id,
                nominal_mount_tcp=calibration.unloaded_mount_tcp, mass_kg=1.04,
                geometry=dict(path="fixture-only.json", sha256="a"*64, bytes=10),
                com_m=[0.1, 0, 0], inertia_kg_m2=[0.01, 0, 0, 0, 0.02, 0, 0, 0, 0.02],
                active_joint_defs=[], supported_operations=["draw"], medium_ids=["black_ink"])


@pytest.fixture
def observation(calibration):
    return dict(episode_id="fixture", sequence=0, timestamp_ns=4_000_000, contact_id="c1",
                phase="begin", intended_contact=True,
                tool_state=dict(schema_version="1.0.0", kind="tool_state", episode_id="fixture",
                                timestamp_ns=4_000_000, sequence=0, tool_id=calibration.tool_id,
                                tool_revision=calibration.tool_revision, lock_state="locked",
                                calibration_valid=True, calibration_revision="cal1", joints=[],
                                axial_deflection_m=0.003,
                                actual_mount_tcp=actual_mount_tcp(calibration, 0.003)),
                mount_id="mr01", measured_surface_id="canvas", nib_contact=True,
                actual_tcp_world=pose("world", "tool_tip", [0, 0, 1], DOWN),
                mount_world=pose("world", "tool_mount", [0, 0, 1.217], DOWN),
                canvas_world=pose("world", "canvas", [0, 0, 1]), force_N=0.6,
                normal_world=[0, 0, 1])


@pytest.fixture
def evaluator(validator, calibration, definition):
    return ContactEvaluator(validator, calibration, definition, surface_id="canvas",
                            width_m=0.4, height_m=0.3)


@pytest.mark.parametrize("delta", [0, 0.001, 0.003, 0.005, 0.006])
def test_actual_tcp(calibration, delta):
    assert actual_mount_tcp(calibration, delta)["translation_m"] == pytest.approx([.22-delta, 0, 0])


@pytest.mark.parametrize("delta", [-0.001, 0.007, float("nan"), True])
def test_reject_bad_deflection(calibration, delta):
    with pytest.raises(ContractError):
        actual_mount_tcp(calibration, delta)


def test_valid_measured_contact(evaluator, observation):
    before = deepcopy(observation)
    result = evaluator.classify(**observation)
    assert result["contact_valid"] and result["contact_uv_m"] == [0, 0]
    assert observation == before


@pytest.mark.parametrize("changes", [
    {"intended_contact": False}, {"measured_surface_id": "holder"}, {"nib_contact": False},
    {"force_N": 0.1}, {"force_N": 1.1}, {"force_N": None}, {"normal_world": [0, 0, -1]},
    {"normal_world": None}, {"mount_id": "wrong"}, {"phase": "end"},
    {"measured_surface_id": None, "nib_contact": False},
])
def test_contact_fault(evaluator, observation, changes):
    observation.update(changes)
    result = evaluator.classify(**observation)
    assert not result["contact_valid"] and "fault" in result


@pytest.mark.parametrize("changes", [
    {"tool_revision": "old"}, {"tool_id": "other"}, {"calibration_revision": "old"},
    {"lock_state": "unlocked", "calibration_valid": False},
    {"calibration_valid": False}, {"timestamp_ns": 3}, {"axial_deflection_m": 0.006},
    {"axial_deflection_m": 0.007}, {"axial_deflection_m": 0.002},
])
def test_invalid_tool_state(evaluator, observation, changes):
    observation["tool_state"].update(changes)
    assert not evaluator.classify(**observation)["contact_valid"]


def test_lift(evaluator, observation):
    observation.update(phase="end", intended_contact=False, nib_contact=False,
                       measured_surface_id=None, force_N=0, normal_world=None)
    result = evaluator.classify(**observation)
    assert not result["contact_valid"] and "fault" not in result


def test_actual_not_nominal(evaluator, observation):
    observation["actual_tcp_world"]["translation_m"][2] -= 0.003
    assert not evaluator.classify(**observation)["contact_valid"]


def test_missing_deflection(evaluator, observation):
    del observation["tool_state"]["axial_deflection_m"]
    assert evaluator.classify(**observation)["fault"]["code"] == "DATA_GAP"


def test_tilted_translated_canvas(evaluator, observation):
    # Rotate fixture by +90 around world X: canvas normal -> -Y, tool axis -> +Y.
    half = sqrt(0.5)
    observation.update(canvas_world=pose("world", "canvas", [2, 3, 4], [half, 0, 0, half]),
                       actual_tcp_world=pose("world", "tool_tip", [2.1, 3, 4.05], [.5,.5,.5,.5]),
                       mount_world=pose("world", "tool_mount", [2.1, 2.783, 4.05], [.5,.5,.5,.5]),
                       normal_world=[0, -1, 0])
    result = evaluator.classify(**observation)
    assert result["contact_valid"]
    assert result["contact_uv_m"] == pytest.approx([0.1, 0.05])


def test_outside_canvas(evaluator, observation):
    for name in ("actual_tcp_world", "mount_world"):
        observation[name]["translation_m"][0] = .21
    assert not evaluator.classify(**observation)["contact_valid"]


@pytest.mark.parametrize("inertia", [[1,0,0,0,1,0,0,0,3], [1,.2,0,0,1,0,0,0,1],
                                     [0,0,0,0,0,0,0,0,0], [-1,0,0,0,1,0,0,0,1]])
def test_inertia(validator, definition, inertia):
    definition["inertia_kg_m2"] = inertia
    with pytest.raises(ContractError):
        validate_definition(validator, definition)


def test_future_articulation_schema_only(validator, definition, calibration):
    definition["active_joint_defs"] = [dict(name="gripper", kind="revolute", lower=0,
                                            upper=1, velocity_limit=1),
                                       dict(name="finger_slide", kind="prismatic", lower=0,
                                            upper=.01, velocity_limit=.02)]
    validate_definition(validator, definition)
    with pytest.raises(ContractError, match="UNSUPPORTED"):
        ContactEvaluator(validator, calibration, definition, surface_id="canvas",
                         width_m=.4, height_m=.3)


def test_end_to_end_measured_contact_to_checkpoint(evaluator, observation, validator):
    from mr_robot_materials import Deposition, Surface, SurfaceState

    surface = Surface("fixture", "canvas", .4, .3)
    deposition = Deposition(validator, surface, tool_id="fixture-pen")
    samples = []
    for seq, (phase, u, contact, intended) in enumerate([
        ("begin", 0, False, False), ("begin", 0, True, True),
        ("sample", .0002, True, True), ("end", .0003, False, False),
        ("begin", .1, True, True), ("sample", .1002, True, True),
        ("sample", .102, True, True), ("sample", .1021, True, True),
        ("end", .1021, False, False), ("begin", .15, True, False),
    ]):
        o = deepcopy(observation)
        o.update(sequence=seq, timestamp_ns=seq*4_000_000, phase=phase,
                 contact_id="travel" if seq == 0 else "c1" if seq <= 3 else
                 "c2" if seq <= 8 else "unexpected", intended_contact=intended,
                 measured_surface_id="canvas" if contact else None, nib_contact=contact,
                 force_N=.6 if contact else 0, normal_world=[0,0,1] if contact else None)
        o["tool_state"].update(sequence=seq, timestamp_ns=seq*4_000_000)
        for name in ("mount_world", "actual_tcp_world"):
            o[name]["translation_m"][0] = u
        record = evaluator.classify(**o)
        samples.append(record)
        deposition.ingest(record)
    assert [e["source_sequences"] for e in deposition.state.events] == [[1], [1,2], [4], [4,5]]
    assert not deposition.state.covered(.05, 0)
    assert not deposition.state.covered(.102, 0)
    assert not deposition.state.covered(.15, 0)
    assert {d["code"] for d in deposition.diagnostics} == {"DATA_GAP", "CONTACT_FAULT"}
    cp, data = deposition.state.checkpoint(timestamp_ns=40_000_000, sequence=0, path="state.json")
    restored = SurfaceState.restore(validator, surface, cp, data)
    replay_contacts = Deposition(validator, surface, tool_id="fixture-pen")
    for r in samples:
        replay_contacts.ingest(r)
    assert restored.events == deposition.state.events == replay_contacts.state.events


def test_unattached_cannot_forge_identity(evaluator, observation):
    observation["tool_state"].update(tool_id=None, calibration_valid=False, lock_state="unlocked")
    with pytest.raises(ContractError, match="retain raw evidence"):
        evaluator.classify(**observation)


def test_inconsistent_joint(evaluator, observation):
    observation["tool_state"]["joints"] = [dict(name="pen_compliance", kind="prismatic",
                                                 position=.002, velocity=0)]
    assert not evaluator.classify(**observation)["contact_valid"]


@pytest.mark.parametrize("case", ["force", "position"])
def test_declared_limits_prevent_ink(validator, calibration, definition, observation, case):
    from mr_robot_materials import Deposition, Surface

    if case == "force":
        definition["force_band_N"] = [.2, .4]
    else:
        definition["active_joint_defs"] = [dict(name="pen_compliance", kind="prismatic",
                                                lower=0, upper=.001, velocity_limit=.1)]
        observation["tool_state"]["joints"] = [dict(name="pen_compliance", kind="prismatic",
                                                    position=.003, velocity=0)]
    evaluator = ContactEvaluator(validator, calibration, definition, surface_id="canvas",
                                width_m=.4, height_m=.3)
    engine = Deposition(validator, Surface("fixture", "canvas", .4, .3), tool_id="fixture-pen")
    record = evaluator.classify(**observation)
    assert not record["contact_valid"] and record["fault"]["code"] == "LIMIT"
    assert engine.ingest(record) is None
    assert engine.state.events == []


def test_reversed_nominal_axis(validator, calibration, definition):
    definition["nominal_mount_tcp"] = pose("tool_mount", "tool_tip", [.22, 0, 0], [0, 0, 1, 0])
    validate_definition(validator, definition)  # generic wire validation is unchanged
    with pytest.raises(ContractError):
        ContactEvaluator(validator, calibration, definition, surface_id="canvas",
                         width_m=.4, height_m=.3)


@pytest.mark.parametrize("case", ["missing", "wrong_name", "wrong_kind", "duplicate",
                                  "inconsistent", "lower", "velocity", "negative_velocity",
                                  "trial_force", "trial_travel", "undeclared", "valid"])
def test_compliance_binding_and_trial_intersection(validator, calibration, definition, observation, case):
    from mr_robot_materials import Deposition, Surface

    joint = dict(name="pen_compliance", kind="prismatic", lower=0, upper=.006, velocity_limit=.1)
    measurement = dict(name="pen_compliance", kind="prismatic", position=.003, velocity=0)
    definition["active_joint_defs"] = [joint]
    observation["tool_state"]["joints"] = [measurement]
    definition["force_band_N"] = [.1, 2]
    if case == "missing":
        observation["tool_state"]["joints"] = []
    elif case == "wrong_name":
        measurement["name"] = "other"
    elif case == "wrong_kind":
        measurement["kind"] = "revolute"
    elif case == "duplicate":
        observation["tool_state"]["joints"].append(deepcopy(measurement))
    elif case == "inconsistent":
        measurement["position"] = .002
    elif case == "lower":
        joint["lower"] = .004
    elif case in ("velocity", "negative_velocity"):
        measurement["velocity"] = .101 if case == "velocity" else -.101
    elif case == "trial_force":
        observation["force_N"] = 1.1
    elif case == "trial_travel":
        joint["upper"] = .01
        measurement["position"] = observation["tool_state"]["axial_deflection_m"] = .006
    elif case == "undeclared":
        definition["active_joint_defs"] = []
    elif case == "valid":
        joint["upper"] = .004
        measurement["velocity"] = -.1
        definition["force_band_N"] = [.6, .6]
    evaluator = ContactEvaluator(validator, calibration, definition, surface_id="canvas",
                                width_m=.4, height_m=.3)
    engine = Deposition(validator, Surface("fixture", "canvas", .4, .3), tool_id="fixture-pen")
    before = deepcopy(observation)
    result = evaluator.classify(**observation)
    assert result["contact_valid"] == (case == "valid")
    assert (engine.ingest(result) is not None) == (case == "valid")
    assert len(engine.state.events) == int(case == "valid")
    assert observation == before


def test_declared_limits_preserve_prefix_and_binding(validator, calibration, definition, observation):
    from mr_robot_materials import Deposition, Surface

    definition["force_band_N"] = [.2, .6]
    definition["active_joint_defs"] = [dict(name="pen_compliance", kind="prismatic",
                                            lower=0, upper=.0035, velocity_limit=.1)]
    observation["tool_state"]["joints"] = [dict(name="pen_compliance", kind="prismatic",
                                                position=.003, velocity=0)]
    evaluator = ContactEvaluator(validator, calibration, definition, surface_id="canvas",
                                width_m=.4, height_m=.3)
    engine = Deposition(validator, Surface("fixture", "canvas", .4, .3), tool_id="fixture-pen")
    assert engine.ingest(evaluator.classify(**observation))
    prefix = engine.state.events
    definition["force_band_N"][1] = 1  # must not mutate trusted limits
    definition["active_joint_defs"][0]["upper"] = .006
    observation.update(sequence=1, timestamp_ns=8_000_000, phase="sample", force_N=.7)
    observation["tool_state"]["timestamp_ns"] = 8_000_000
    assert engine.ingest(evaluator.classify(**observation)) is None
    assert engine.state.events == prefix
    observation["force_N"] = .6
    observation["tool_state"]["joints"][0]["position"] = .004
    observation["tool_state"]["axial_deflection_m"] = .004
    result = evaluator.classify(**observation)
    assert not result["contact_valid"] and result["fault"]["code"] == "LIMIT"
    assert result["fault"]["message"] == "compliance limit or bottom-out"


@pytest.mark.parametrize("upper", [.003, .006, .010, None])
@pytest.mark.parametrize("offset", [-.0001, 0, .0001])
def test_effective_compression_stop(validator, calibration, definition, observation, upper, offset):
    from mr_robot_materials import Deposition, Surface

    if upper is not None:
        definition["active_joint_defs"] = [dict(name="pen_compliance", kind="prismatic",
                                                lower=0, upper=upper, velocity_limit=.1)]
    evaluator = ContactEvaluator(validator, calibration, definition, surface_id="canvas",
                                width_m=.4, height_m=.3)
    engine = Deposition(validator, Surface("fixture", "canvas", .4, .3), tool_id="fixture-pen")

    def set_deflection(delta):
        state = observation["tool_state"]
        state["axial_deflection_m"] = delta
        # Supply independent synthetic poses even for out-of-travel observations.
        state["actual_mount_tcp"] = pose("tool_mount", "tool_tip", [.22-delta, 0, 0])
        observation["mount_world"]["translation_m"][2] = 1+.22-delta
        if upper is not None:
            state["joints"] = [dict(name="pen_compliance", kind="prismatic",
                                    position=delta, velocity=0)]

    set_deflection(.002)
    assert engine.ingest(evaluator.classify(**observation))
    prefix = engine.state.events
    observation.update(sequence=1, timestamp_ns=8_000_000, phase="sample")
    observation["tool_state"].update(sequence=1, timestamp_ns=8_000_000)
    stop = min(.006, upper) if upper is not None else .006
    set_deflection(stop + offset)
    before = deepcopy(observation)
    result = evaluator.classify(**observation)
    assert observation == before
    assert result["contact_valid"] == (offset < 0)
    if offset < 0:
        assert engine.ingest(result)
        assert engine.state.events[:-1] == prefix
    else:
        assert result["fault"]["code"] == "LIMIT"
        assert engine.ingest(result) is None
        assert engine.state.events == prefix
