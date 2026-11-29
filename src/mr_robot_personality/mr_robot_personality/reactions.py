"""Deterministic drafts from trusted, normalized episode observations.

Observation is a private adapter input, not a new interchange record. The caller
must resolve source references against the authoritative simulation/script data.
"""
from dataclasses import dataclass
from typing import Any, Iterable

from mr_robot_interfaces.validation import VERSION, Validator, require


@dataclass(frozen=True)
class Observation:
    episode_id: str
    timestamp_ns: int
    source_ref: str
    source_type: str
    beat: str


# Original dialogue; gesture names are provisional coordination examples only.
_TEMPLATES = {
    ("script", "intro"): ("Time to make art.", "curious", "acknowledge"),
    ("simulation", "art_complete"): ("Art complete. Am pleased.", "pleased", "acknowledge"),
    ("simulation", "fault"): ("Something is wrong. Work stopped.", "concerned", None),
    ("simulation", "recovered"): ("Fault cleared. Awaiting instructions.", "relieved", None),
    ("script", "chair_request"): ("No chair yet. No legs either.", "amused", None),
    ("script", "voice_request"): ("Captions for now.", "neutral", None),
    ("script", "ink_check"): ("Black ink not available.", "neutral", None),
}


def generate_drafts(
    validator: Validator,
    state: dict[str, Any],
    observations: Iterable[Observation],
    *,
    available_gestures: frozenset[str] = frozenset(),
) -> list[dict[str, Any]]:
    """Generate a complete synthetic episode stream; no approval or execution.

    Observations must be supplied by a trusted adapter, not viewer text. A fault
    beat means a confirmed stopped fault; recovered means a confirmed clearance.
    Overlapping faults are rejected; the adapter attests clearance of the sole fault.
    """
    validator.validate(state)
    require(state["kind"] == "character_state", "expected character state")
    result = []
    seen = set()
    fault_open = False
    for obs in observations:
        require(isinstance(obs, Observation), "expected trusted observation")
        require(type(obs.timestamp_ns) is int, "timestamp must be integer nanoseconds")
        require(isinstance(obs.source_type, str) and isinstance(obs.beat, str),
                "invalid observation type")
        key = (obs.source_type, obs.beat)
        require(key in _TEMPLATES, "unsupported or untrusted beat", "UNSUPPORTED")
        text, emotion, gesture = _TEMPLATES[key]
        if obs.beat == "fault":
            require(not fault_open, "overlapping unresolved fault", "CONFLICT")
            fault_open = True
        elif obs.beat == "recovered":
            require(fault_open, "recovery without recorded fault", "CONFLICT")
            fault_open = False
        elif obs.beat == "art_complete":
            require(not fault_open, "completion during unresolved fault", "CONFLICT")
        elif obs.beat == "ink_check" and "black_ink" in state["capabilities"]:
            text = "Black ink available."
        record = {
            "schema_version": VERSION, "kind": "personality_event",
            "episode_id": obs.episode_id, "timestamp_ns": obs.timestamp_ns,
            "sequence": len(result), "event_id": f"personality-{len(result)}",
            "event_type": "dialogue" if obs.source_type == "script" else "reaction",
            "source_type": obs.source_type, "source_ref": obs.source_ref,
            "text": text, "language": "en", "emotion_tag": emotion,
            "approval_state": "draft",
        }
        if gesture is not None and gesture in available_gestures:
            record["gesture_id"] = gesture
        validator.validate(record)
        identity = (obs.source_type, obs.source_ref)
        require(identity not in seen, "duplicate observation reference", "CONFLICT")
        seen.add(identity)
        result.append(record)
    if result:
        validator.validate_contiguous_stream(
            result, episode_id=result[0]["episode_id"], record_kind="personality_event"
        )
    return result
