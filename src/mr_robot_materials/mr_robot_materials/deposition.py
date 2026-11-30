"""Contact-driven vector ink; fixture-only, no renderer or planned stroke input."""
from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
from math import dist, isfinite
from typing import Any

from mr_robot_interfaces import ContractError, Validator, canonical_bytes, strict_loads

Record = dict[str, Any]
GEOMETRY_HASH = "700c29e31b9155336e60f7488ddb282e731ce1b4c75c16df829ffdab7050ddef"
MODEL = "ink-v1"
WIDTH = 0.001
MAX_GAP_M = 0.00025
MAX_INTERVAL_NS = 4_000_000  # conservative offline trial at 250 Hz, not runtime approval


def require(ok: bool, message: str, code: str = "INVALID_INPUT") -> None:
    if not ok:
        raise ContractError(code, message)


@dataclass(frozen=True)
class Surface:
    episode_id: str
    surface_id: str
    width_m: float
    height_m: float

    def __post_init__(self) -> None:
        require(all(type(x) in (int, float) and isfinite(x) and x > 0
                    for x in (self.width_m, self.height_m)), "invalid surface dimensions")

    def contains(self, uv: list[float]) -> bool:
        return abs(uv[0]) <= self.width_m/2 and abs(uv[1]) <= self.height_m/2


def event_id(episode: str, surface: str, source: list[int]) -> str:
    return "ink-" + sha256(canonical_bytes({"episode": episode, "surface": surface,
                                           "source": source})).hexdigest()


class SurfaceState:
    """Replay a trusted material event stream, not raw contact or art intent.

    Geometry is the union of closed round-capped footprints intersected with the face.
    Replaying a checkpoint verifies bytes and event structure, not upstream authenticity.
    """

    def __init__(self, validator: Validator, surface: Surface):
        validator.verify_geometry(GEOMETRY_HASH)
        self.validator, self.surface = validator, surface
        self._events: list[Record] = []
        self._ids: dict[str, bytes] = {}

    @property
    def events(self) -> list[Record]:
        return deepcopy(self._events)

    def apply(self, event: Record) -> bool:
        self.validator.validate(event)
        require(event["kind"] == "deposition_event", "event required")
        s = self.surface
        require((event["episode_id"], event["surface_id"]) == (s.episode_id, s.surface_id),
                "event scope", "CONFLICT")
        require(event["material_id"] == "black_ink" and event["model_version"] == MODEL and
                event["width_m"] == WIDTH and event["rgba"] == [0, 0, 0, 1],
                "unsupported material", "UNSUPPORTED")
        require(type(event["sequence"]) is int and type(event["timestamp_ns"]) is int and
                all(type(x) is int for x in event["source_sequences"]), "integer event clock")
        source = event["source_sequences"]
        path = event["path_uv_m"]
        require(event["event_id"] == event_id(s.episode_id, s.surface_id, source),
                "event identity", "CONFLICT")
        data = canonical_bytes(event)
        if event["event_id"] in self._ids:
            require(self._ids[event["event_id"]] == data, "conflicting duplicate", "CONFLICT")
            return False
        require(event["sequence"] == len(self._events), "event sequence gap", "DATA_GAP")
        require(all(s.contains(uv) for uv in path), "event center outside surface")
        prev = self._events[-1] if self._events else None
        if prev:
            require(event["timestamp_ns"] >= prev["timestamp_ns"], "event time regression")
            require(source[-1] > prev["source_sequences"][-1], "source order", "CONFLICT")
        if len(source) == 2:
            require(prev is not None and event["contact_id"] == prev["contact_id"] and
                    source[0] == prev["source_sequences"][-1] and path[0] == prev["path_uv_m"][-1],
                    "segment without preceding point", "DATA_GAP")
            require(dist(*path) <= MAX_GAP_M, "event spatial gap", "DATA_GAP")
            require(event["timestamp_ns"] - prev["timestamp_ns"] <= MAX_INTERVAL_NS,
                    "event temporal gap", "DATA_GAP")
        else:
            require(not any(e["contact_id"] == event["contact_id"] for e in self._events),
                    "reused contact ID", "CONFLICT")
        self._events.append(deepcopy(event))
        self._ids[event["event_id"]] = data
        return True

    def covered(self, u_m: float, v_m: float) -> bool:
        """Exact geometric point query; no raster resolution or clipping of the path."""
        require(all(type(x) in (int, float) and isfinite(x) for x in (u_m, v_m)), "query point")
        q = [u_m, v_m]
        if not self.surface.contains(q):
            return False
        for event in self._events:
            a = event["path_uv_m"][0]
            b = event["path_uv_m"][-1]
            d = [b[i]-a[i] for i in range(2)]
            length2 = sum(x*x for x in d)
            t = min(1, max(0, sum((q[i]-a[i])*d[i] for i in range(2))/length2)) if length2 else 0
            if dist(q, [a[i]+t*d[i] for i in range(2)]) <= WIDTH/2:
                return True
        return False

    def checkpoint(self, *, timestamp_ns: int, sequence: int, path: str) -> tuple[Record, bytes]:
        """Return wire record and canonical ordered event-prefix object bytes."""
        require(bool(self._events), "empty checkpoint not representable", "UNSUPPORTED")
        s = self.surface
        last = self._events[-1]
        require(type(timestamp_ns) is int and type(sequence) is int, "integer checkpoint clock")
        require(timestamp_ns >= last["timestamp_ns"], "checkpoint precedes event")
        payload = canonical_bytes({"events": self._events})
        record = dict(schema_version="1.0.0", kind="surface_checkpoint", episode_id=s.episode_id,
                      timestamp_ns=timestamp_ns, sequence=sequence, surface_id=s.surface_id,
                      last_event_sequence=last["sequence"], model_version=MODEL,
                      width_m=s.width_m, height_m=s.height_m,
                      state=dict(path=path, bytes=len(payload), sha256=sha256(payload).hexdigest()))
        self.validator.validate(record)
        return record, payload

    @classmethod
    def restore(cls, validator: Validator, surface: Surface, record: Record,
                payload: bytes) -> "SurfaceState":
        validator.validate(record)
        require(record["kind"] == "surface_checkpoint", "checkpoint required")
        require(all(type(record[k]) is int for k in ("timestamp_ns", "sequence",
                    "last_event_sequence")), "integer checkpoint clock")
        require((record["episode_id"], record["surface_id"], record["width_m"], record["height_m"],
                 record["model_version"]) == (surface.episode_id, surface.surface_id,
                                             surface.width_m, surface.height_m, MODEL),
                "checkpoint scope", "CONFLICT")
        require(record["state"]["bytes"] == len(payload) and
                record["state"]["sha256"] == sha256(payload).hexdigest(),
                "checkpoint integrity", "CONFLICT")
        obj = strict_loads(payload)
        require(isinstance(obj, dict) and set(obj) == {"events"} and
                isinstance(obj["events"], list) and canonical_bytes(obj) == payload,
                "checkpoint payload format")
        state = cls(validator, surface)
        for e in obj["events"]:
            require(state.apply(e), "duplicate checkpoint event", "CONFLICT")
        require(bool(state._events) and state._events[-1]["sequence"] == record["last_event_sequence"]
                and state._events[-1]["timestamp_ns"] <= record["timestamp_ns"],
                "checkpoint prefix mismatch", "CONFLICT")
        return state


class Deposition:
    """Consume one ordered contact stream. Faulted contact cannot resume without end.

    Returns a new event or None; diagnostics are separate from unchanged source records.
    The adapter must stop on faults and preserve the original observations.
    """

    def __init__(self, validator: Validator, surface: Surface, *, tool_id: str):
        self.state = SurfaceState(validator, surface)
        self.tool_id = tool_id
        self._last_sequence = -1
        self._last_ns = 0
        self._active: str | None = None
        self._previous: Record | None = None
        self._used: set[str] = set()
        self._faulted = False
        self._fault_contact: str | None = None
        self._fault_unidentified = False
        self._diagnostics: list[Record] = []

    @property
    def diagnostics(self) -> list[Record]:
        return deepcopy(self._diagnostics)

    def _fault(self, sample: Record, code: str, message: str, *, unidentified: bool = False) -> None:
        self._previous = None
        if not self._faulted:
            self._fault_contact = self._active or (None if unidentified else sample.get("contact_id"))
        if unidentified and self._active is None:
            # Additional uncertainty is a separate obligation, never a replacement
            # for a previously identified fault.
            self._fault_unidentified = True
        self._faulted = True
        if "contact_id" in sample:
            self._used.add(sample["contact_id"])
        self._diagnostics.append(dict(sequence=sample["sequence"], timestamp_ns=sample["timestamp_ns"],
                                      code=code, message=message))

    def discontinuity(self, record: Record) -> None:
        """Consume a recorder discontinuity affecting the contact stream."""
        self.state.validator.validate(record)
        require(record["kind"] == "discontinuity" and record["stream_id"] == "contact" and
                record["episode_id"] == self.state.surface.episode_id, "discontinuity scope")
        require(all(type(record[k]) is int for k in ("sequence", "timestamp_ns")) and
                type(record.get("end_ns", 0)) is int, "integer discontinuity clock")
        require(record["timestamp_ns"] >= self._last_ns, "discontinuity time regression")
        require(record.get("end_ns", record["timestamp_ns"]) >= record["timestamp_ns"],
                "discontinuity end precedes start")
        self._fault(record, "DATA_GAP" if record["reason"] == "gap" else "CONTACT_FAULT",
                    "declared " + record["reason"], unidentified=True)
        self._last_ns = record.get("end_ns", record["timestamp_ns"])

    def ingest(self, sample: Record, *, recover_unidentified: bool = False) -> Record | None:
        """Explicit offline recovery flag is only for a released end after an unknown fault."""
        self.state.validator.validate(sample)
        s = self.state.surface
        require(sample["kind"] == "contact_sample" and sample["episode_id"] == s.episode_id,
                "contact stream scope", "CONFLICT")
        seq, ns, cid = sample["sequence"], sample["timestamp_ns"], sample["contact_id"]
        require(type(seq) is int and type(ns) is int, "integer contact clock")
        require(seq > self._last_sequence and ns >= self._last_ns, "contact order", "CONFLICT")
        gap = seq != self._last_sequence + 1
        require(type(recover_unidentified) is bool, "invalid recovery flag")
        released = (sample["phase"] == "end" and not sample["measured_contact"] and
                    not sample["intended_contact"] and sample["tool_id"] == self.tool_id and
                    sample["surface_id"] == s.surface_id and
                    sample["actual_tcp_pose"]["frame_id"] == "world" and
                    sample["actual_tcp_pose"]["child_frame_id"] == "tool_tip")
        if recover_unidentified:
            require(self._faulted and self._fault_unidentified and self._fault_contact is None
                    and not gap and released and not sample.get("fault"),
                    "unidentified recovery requires explicit clean released end", "CONTACT_FAULT")
        self._last_sequence, self._last_ns = seq, ns
        if gap:
            self._fault(sample, "DATA_GAP", "missing contact sequence", unidentified=True)
        if sample.get("fault"):
            self._fault(sample, sample["fault"]["code"], sample["fault"]["message"])
        if sample["phase"] == "end":
            if (not released or
                    (self._active is not None and cid != self._active) or
                    (self._faulted and self._fault_contact != cid and not recover_unidentified)):
                self._fault(sample, "CONTACT_FAULT", "invalid or unrelated contact end")
            elif not sample.get("fault") and not gap:
                self._active, self._previous = None, None
                self._fault_contact = None
                if recover_unidentified:
                    self._fault_unidentified = False
                self._faulted = self._fault_unidentified
            self._used.add(cid)
            return None
        if not sample["contact_valid"]:
            if sample["measured_contact"] or sample["intended_contact"] or self._active is not None:
                self._fault(sample, "CONTACT_FAULT", "invalid or interrupted contact")
            return None
        if self._faulted:
            self._used.add(cid)
            return None
        if (sample["surface_id"] != s.surface_id or sample["tool_id"] != self.tool_id or
                not s.contains(sample["contact_uv_m"]) or
                sample["actual_tcp_pose"]["frame_id"] != "world" or
                sample["actual_tcp_pose"]["child_frame_id"] != "tool_tip" or
                not 0.2 <= sample.get("force_N", -1) <= 1.0):
            self._fault(sample, "CONTACT_FAULT", "invalid material input binding")
            return None
        uv = sample["contact_uv_m"]
        if sample["phase"] == "begin":
            if self._active is not None or cid in self._used:
                self._fault(sample, "CONTACT_FAULT", "overlapping or reused contact")
                return None
            source, path = [seq], [uv]
            self._active = cid
            self._used.add(cid)
        else:
            prev = self._previous
            if self._active != cid or prev is None:
                self._fault(sample, "CONTACT_FAULT", "sample without valid begin")
                return None
            if (dist(prev["contact_uv_m"], uv) > MAX_GAP_M or
                    ns - prev["timestamp_ns"] > MAX_INTERVAL_NS or seq != prev["sequence"] + 1):
                self._fault(sample, "DATA_GAP", "contact sample spacing exceeded")
                return None
            source, path = [prev["sequence"], seq], [prev["contact_uv_m"], uv]
        event = dict(schema_version="1.0.0", kind="deposition_event", episode_id=s.episode_id,
                     timestamp_ns=ns, sequence=len(self.state._events),
                     event_id=event_id(s.episode_id, s.surface_id, source), surface_id=s.surface_id,
                     contact_id=cid, material_id="black_ink", model_version=MODEL,
                     source_sequences=source, path_uv_m=path, width_m=WIDTH, rgba=[0, 0, 0, 1])
        self.state.apply(event)
        self._previous = deepcopy(sample)
        return deepcopy(event)
