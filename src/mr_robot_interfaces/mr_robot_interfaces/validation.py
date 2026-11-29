"""Portable interchange validation; authorities remain in docs/interfaces."""

import hashlib
import json
import math
from pathlib import Path
from typing import Any, Iterable

from jsonschema import Draft202012Validator, ValidationError

VERSION = "1.0.0"
MAX_INTEGER = 2**53 - 1
SCHEMA_PATH = Path("docs/interfaces/schemas/interchange-v1.schema.json")
GEOMETRY_PATH = Path("docs/mechanical/specifications/MR-01-mechanical-candidate.yaml")


class ContractError(ValueError):
    """Stable contract diagnostic with human-readable detail."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        super().__init__(f"{code}: {message}")


def require(condition: bool, message: str, code: str = "INVALID_INPUT") -> None:
    if not condition:
        raise ContractError(code, message)


def _check_json(value: Any) -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            require(isinstance(key, str), "JSON keys must be strings")
            _check_json(key)
            _check_json(item)
    elif isinstance(value, list):
        for item in value:
            _check_json(item)
    elif isinstance(value, str):
        try:
            value.encode("utf-8", errors="strict")
        except UnicodeError as exc:
            raise ContractError("INVALID_INPUT", "invalid Unicode string") from exc
    elif value is None or isinstance(value, bool):
        return
    elif isinstance(value, int):
        require(abs(value) <= MAX_INTEGER, "integer exceeds portable range")
    elif isinstance(value, float):
        require(math.isfinite(value), "nonfinite number")
    else:
        raise ContractError("INVALID_INPUT", "not a JSON value")


def strict_loads(data: bytes) -> Any:
    """Decode strict UTF-8 JSON, including rejection of exponent overflow."""
    def pairs(items: list[tuple[str, Any]]) -> dict[str, Any]:
        result = {}
        for key, value in items:
            require(key not in result, f"duplicate key: {key}")
            result[key] = value
        return result

    def reject(token: str) -> None:
        raise ContractError("INVALID_INPUT", f"nonfinite constant: {token}")

    try:
        text = data.decode("utf-8", errors="strict")
        require(not text.startswith("\ufeff"), "UTF-8 BOM is forbidden")
        result = json.loads(text, object_pairs_hook=pairs, parse_constant=reject)
        _check_json(result)
        return result
    except ContractError:
        raise
    except (UnicodeError, ValueError, RecursionError) as exc:
        raise ContractError("INVALID_INPUT", str(exc)) from exc


def canonical_bytes(value: Any) -> bytes:
    """Canonical record serialization for this Python implementation."""
    _check_json(value)
    require(isinstance(value, dict), "canonical record must be an object")
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")


def sha256_file(path: Path) -> str:
    """Hash exact stored bytes, not parsed or reserialized data."""
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def bundle_path(root: Path, relative: str) -> Path:
    """Resolve a portable relative path inside an existing bundle."""
    require(isinstance(relative, str) and bool(relative), "empty bundle path")
    require(not any(x in relative for x in ("\\", ":", "\x00", "\n", "\r")),
            "invalid bundle path")
    require(all(part not in ("", ".", "..") for part in relative.split("/")),
            "nonrelative or traversing bundle path")
    try:
        base = root.resolve(strict=True)
        require(base.is_dir(), "bundle root must be a directory")
        path = (base / relative).resolve(strict=False)
        require(path.is_relative_to(base) and path != base, "path escapes bundle")
        return path
    except (OSError, RuntimeError) as exc:
        raise ContractError("IO_ERROR", str(exc)) from exc


def verify_artifact(root: Path, artifact: dict[str, Any]) -> Path:
    """Check an artifact reference against its actual file size and SHA-256."""
    require(isinstance(artifact, dict) and set(artifact) == {"path", "bytes", "sha256"},
            "invalid artifact reference")
    require(type(artifact["bytes"]) is int and 0 <= artifact["bytes"] <= MAX_INTEGER,
            "invalid artifact byte count")
    digest = artifact["sha256"]
    require(isinstance(digest, str) and len(digest) == 64 and
            all(ch in "0123456789abcdef" for ch in digest), "invalid artifact hash")
    path = bundle_path(root, artifact["path"])
    require(path.is_file(), f"artifact missing: {artifact['path']}", "NOT_FOUND")
    try:
        require(path.stat().st_size == artifact["bytes"], "artifact size mismatch", "CONFLICT")
        require(sha256_file(path) == artifact["sha256"], "artifact hash mismatch", "CONFLICT")
    except OSError as exc:
        raise ContractError("IO_ERROR", str(exc)) from exc
    return path


def _unique(values: Iterable[Any], message: str) -> None:
    items = list(values)
    require(len(items) == len(set(items)), message, "CONFLICT")


def _walk(value: Any) -> None:
    if isinstance(value, dict):
        if "rotation_xyzw" in value:
            require(abs(math.hypot(*value["rotation_xyzw"]) - 1) <= 1e-6, "quaternion norm")
            require(value["frame_id"] != value["child_frame_id"], "self frame")
        if {"path", "sha256", "bytes"} <= value.keys():
            relative = value["path"]
            require(not any(ch in relative for ch in ("\x00", "\n", "\r")), "invalid path")
        for item in value.values():
            _walk(item)
    elif isinstance(value, list):
        for item in value:
            _walk(item)


def _semantics(r: dict[str, Any]) -> None:
    """Record-local invariants from ICDs and the authoritative reference sample."""
    _walk(r)
    k = r["kind"]
    if k == "command_status":
        require(r["status"] not in ("failed", "rejected", "cancelled") or "diagnostic" in r,
                "terminal diagnostic")
    elif k == "robot_telemetry":
        _unique((j["name"] for j in r["joints"]), "duplicate joint")
        require({f"J{i}" for i in range(1, 7)} <=
                {j["name"] for j in r["joints"] if j["kind"] == "revolute"}, "missing arm joint")
        # ICD-001/006 v1 signed rail contract, not a second geometry model.
        if r["carriage"]["segment_id"] == "v1_straight":
            require(abs(r["carriage"]["coordinate_m"]) <= 1.3, "rail range")
    elif k == "art_plan":
        require(r["source_kind"] != "raster" or "image_mapping" in r, "source mapping required")
        _unique((s["stroke_id"] for s in r["strokes"]), "duplicate stroke")
        for stroke in r["strokes"]:
            points = stroke["points"]
            for p in points:
                require(abs(p["u_m"]) <= r["canvas"]["width_m"] / 2 and
                        abs(p["v_m"]) <= r["canvas"]["height_m"] / 2, "outside canvas")
            require(any((p["u_m"], p["v_m"]) != (points[0]["u_m"], points[0]["v_m"])
                        for p in points[1:]), "zero-length stroke")
    elif k == "tool_definition":
        _unique((j["name"] for j in r["active_joint_defs"]), "duplicate tool joint")
        require(all(j["lower"] <= j["upper"] for j in r["active_joint_defs"]), "tool joint range")
        if "force_band_N" in r:
            require(r["force_band_N"][0] <= r["force_band_N"][1], "force range")
    elif k == "tool_state":
        if r["calibration_valid"]:
            require(r["tool_id"] is not None and r["lock_state"] == "locked" and
                    all(x in r for x in ("tool_revision", "calibration_revision", "actual_mount_tcp")),
                    "invalid calibration")
    elif k == "contact_sample":
        if r["contact_valid"]:
            require(r["intended_contact"] and r["measured_contact"] and r["phase"] != "end" and
                    "contact_uv_m" in r and "normal_world" in r and "fault" not in r, "invalid contact")
            require(abs(math.hypot(*r["normal_world"]) - 1) <= 1e-6, "normal norm")
    elif k == "deposition_event":
        seq = r["source_sequences"]
        require(len(seq) == len(r["path_uv_m"]), "sample/path count")
        require(all(b == a + 1 for a, b in zip(seq, seq[1:])), "contact gap")
    elif k == "studio_manifest":
        _unique((s["station_id"] for s in r["stations"]), "duplicate station")
        _unique((s["segment_id"] for s in r["rail_segments"]), "duplicate segment")
        require(all(s["allowed_rail_m"][0] <= s["allowed_rail_m"][1] for s in r["stations"]),
                "station interval")
    elif k == "personality_event":
        if r["event_type"] == "dialogue":
            require("text" in r and "language" in r, "dialogue fields")
        if r["event_type"] == "gesture":
            require("gesture_id" in r, "gesture id")
        if r["event_type"] == "reaction":
            require("text" in r or "gesture_id" in r, "reaction fields")
        if "text" in r:
            require("language" in r, "text language")
    elif k == "stage_state":
        require(r["status"] != "succeeded" or bool(r["outputs"]), "missing outputs")
        require(r["status"] not in ("failed", "cancelled") or "diagnostic" in r, "stage diagnostic")
    elif k == "execution_manifest":
        _unique((s["stream_id"] for s in r["streams"]), "duplicate stream")
        for s in r["streams"]:
            require(s["first_ns"] <= s["last_ns"] <= r["duration_ns"], "stream time range")
            require(all(0 <= a < b <= r["duration_ns"] for a, b in s["gaps"]), "invalid gap")
            require(r["completeness_state"] != "complete" or not s["gaps"], "complete with gap")
    elif k == "discontinuity":
        require(r["end_ns"] >= r["timestamp_ns"], "discontinuity interval")
    elif k == "edit_plan":
        end = 0
        for c in r["clips"]:
            require(c["media_start_frame"] == end and c["source_start_ns"] < c["source_end_ns"],
                    "invalid clip interval")
            end += c["frame_count"]
            require(end <= MAX_INTEGER, "media frame overflow")
        _unique((c["clip_id"] for c in r["clips"]), "duplicate clip")
        require(all(c["start_frame"] < c["end_frame"] <= end for c in r["captions"]), "caption interval")
    elif k == "render_job":
        _unique(r["frame_indices"], "duplicate frame")
    elif k == "character_state":
        _unique((m["memory_id"] for m in r["memories"]), "duplicate memory")
        require(all(m["provenance"] != "screen_history" or
                    ("episode_id" in m and "event_ref" in m) for m in r["memories"]), "history provenance")
    elif k == "production_manifest":
        types = {a["artifact_type"] for a in r["artifacts"]}
        require({"full_video", "short", "thumbnail", "captions", "metadata"} <= types, "missing output")
        require(("artwork" in types) == (r["artwork_status"] == "included"), "artwork status")
        require(r["review_state"] != "approved" or r["qa_status"] == "passed", "approval before QA")
        _unique((a["artifact"]["path"] for a in r["artifacts"]), "duplicate artifact")
        for a in r["artifacts"]:
            if a["artifact_type"] in ("full_video", "short"):
                require("media" in a, "missing media")
            if a["artifact_type"] == "short":
                require(a["media"]["height"] > a["media"]["width"], "not vertical")


class Validator:
    """Explicit repository authority; no copied schema or current-directory fallback."""

    def __init__(self, repo_root: Path) -> None:
        self.repo_root = repo_root.resolve(strict=True)
        self.schema = strict_loads((self.repo_root / SCHEMA_PATH).read_bytes())
        Draft202012Validator.check_schema(self.schema)
        self._validator = Draft202012Validator(self.schema)

    def validate(self, record: Any) -> None:
        """Validate a record without changing it or claiming execution feasibility."""
        _check_json(record)
        require(isinstance(record, dict), "record must be a JSON object")
        if isinstance(record.get("schema_version"), str):
            require(record["schema_version"] == VERSION, "interchange version", "UNSUPPORTED")
        try:
            self._validator.validate(record)
        except ValidationError as exc:
            raise ContractError("INVALID_INPUT", f"{exc.json_path}: {exc.message}") from exc
        _semantics(record)

    def validate_v1_request(self, record: Any) -> None:
        """Worker gate for explicitly reserved features; readers may accept them."""
        if isinstance(record, dict) and record.get("schema_version") == VERSION:
            if record.get("kind") == "robot_command" and record.get("operation") in (
                "attach_tool", "operate_turnout"
            ):
                raise ContractError("UNSUPPORTED", "future robot operation")
        self.validate(record)
        kind = record["kind"]
        if kind == "art_plan":
            require(record["autonomy_level"] == 1 and record["source_kind"] != "composition",
                    "future art feature", "UNSUPPORTED")
        elif kind == "episode_manifest":
            require(record["mode"] != "ai_assisted", "future episode mode", "UNSUPPORTED")
        elif kind == "junction_state":
            raise ContractError("UNSUPPORTED", "future junction state")
        elif kind == "robot_telemetry":
            require(record["carriage"]["segment_id"] == "v1_straight",
                    "future rail segment", "UNSUPPORTED")
        elif kind == "studio_manifest":
            require(not record["junctions"] and len(record["rail_segments"]) == 1 and
                    record["rail_segments"][0]["segment_id"] == "v1_straight" and
                    record["rail_segments"][0]["geometry_type"] == "straight",
                    "future rail network", "UNSUPPORTED")

    def geometry_hash(self) -> str:
        """Return the digest of the current controlled geometry file."""
        return sha256_file(self.repo_root / GEOMETRY_PATH)

    def verify_geometry(self, expected_hash: str) -> None:
        """Compare an expected geometry digest against the current authority."""
        require(expected_hash == self.geometry_hash(), "geometry hash mismatch", "STALE_REVISION")

    def validate_contiguous_stream(
        self, records: Iterable[dict[str, Any]], *, episode_id: str, record_kind: str
    ) -> int:
        """Check one gap-free stream. Partial/gap-aware verification is separate."""
        count = 0
        last_ns = 0
        for record in records:
            self.validate(record)
            require(record.get("episode_id") == episode_id and record["kind"] == record_kind,
                    "stream identity mismatch", "CONFLICT")
            require(record.get("sequence") == count, "stream sequence gap", "DATA_GAP")
            timestamp = record.get("timestamp_ns")
            require(isinstance(timestamp, (int, float)) and timestamp >= last_ns,
                    "stream timestamp regressed or missing", "INVALID_INPUT")
            last_ns = timestamp
            count += 1
        require(count > 0, "empty contiguous stream", "DATA_GAP")
        return count

    def read_jsonl(self, path: Path) -> Iterable[dict[str, Any]]:
        """Yield strict, validated records from one UTF-8 JSON object per line."""
        with path.open("rb") as stream:
            for line_no, line in enumerate(stream, start=1):
                try:
                    record = strict_loads(line)
                    self.validate(record)
                except ContractError as exc:
                    raise ContractError(exc.code, f"line {line_no}: {exc}") from exc
                yield record
