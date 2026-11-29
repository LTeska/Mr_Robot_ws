"""Mock/reference-only foundation tests; no simulator or Blender dependency."""
import copy
import importlib.util
from pathlib import Path

import pytest

from mr_robot_interfaces import (
    ContractError,
    Validator,
    bundle_path,
    canonical_bytes,
    sha256_file,
    strict_loads,
    verify_artifact,
)

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "docs/interfaces/fixtures/valid-records.json"
RECORDS = strict_loads(FIXTURES.read_bytes())
BY_KIND = {r["kind"]: r for r in RECORDS}


@pytest.fixture(scope="module")
def validator() -> Validator:
    return Validator(ROOT)


@pytest.mark.parametrize("record", RECORDS, ids=[r["kind"] for r in RECORDS])
def test_positive(validator, record):
    original = copy.deepcopy(record)
    validator.validate(record)
    assert record == original


def test_reference_parity(validator, monkeypatch):
    # Reuse the approved runner's negative mutations without maintaining a second copy.
    path = ROOT / "docs/interfaces/validate_contracts.py"
    spec = importlib.util.spec_from_file_location("reference_contracts", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "validate", validator.validate)
    module.run()


@pytest.mark.parametrize("data", [
    b'{"x":1,"x":2}', b'{"x":NaN}', b'{"x":Infinity}', b'{"x":-Infinity}',
    b'{"x":1e999}', b'\xef\xbb\xbf{}', b'\xff', b'{"x":9007199254740992}',
    b'{"x":-9007199254740992}', b'{"x":"\\ud800"}', b'{', b'{} {}',
    b'{"x":{"a":1,"a":2}}',
])
def test_invalid_json(data):
    with pytest.raises(ContractError, match="INVALID_INPUT"):
        strict_loads(data)


def test_canonical_bytes():
    assert canonical_bytes({"z": "é", "a": 1}) == '{"a":1,"z":"é"}\n'.encode()


@pytest.mark.parametrize("value", [float("nan"), float("inf"), 2**53, (1, 2), {1: "x"}])
def test_invalid_in_memory(value):
    with pytest.raises(ContractError):
        canonical_bytes({"x": value})


@pytest.mark.parametrize("path", ["../x", "a/../x", "/x", "a//x", "a\\x", "C:x", "a/./x", "a\x00"])
def test_invalid_path(tmp_path, path):
    with pytest.raises(ContractError, match="INVALID_INPUT"):
        bundle_path(tmp_path, path)


def test_symlink_escape(tmp_path):
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    (tmp_path / "outside").write_bytes(b"x")
    (bundle / "escape").symlink_to(tmp_path / "outside")
    with pytest.raises(ContractError, match="escapes bundle"):
        bundle_path(bundle, "escape")


def test_artifact_integrity(tmp_path):
    path = tmp_path / "data"
    path.write_bytes(b"abc")
    ref = {"path": "data", "bytes": 3, "sha256": sha256_file(path)}
    assert verify_artifact(tmp_path, ref) == path
    path.write_bytes(b"xyz")
    with pytest.raises(ContractError, match="hash mismatch"):
        verify_artifact(tmp_path, ref)
    path.write_bytes(b"longer")
    with pytest.raises(ContractError, match="size mismatch"):
        verify_artifact(tmp_path, ref)
    path.unlink()
    with pytest.raises(ContractError, match="NOT_FOUND"):
        verify_artifact(tmp_path, ref)


def test_geometry_authority(validator):
    assert validator.geometry_hash() == sha256_file(ROOT / "docs/mechanical/specifications/MR-01-mechanical-candidate.yaml")
    validator.verify_geometry(validator.geometry_hash())
    with pytest.raises(ContractError, match="STALE_REVISION"):
        validator.verify_geometry("0" * 64)


def test_version_and_unknown_field(validator):
    r = copy.deepcopy(BY_KIND["robot_command"])
    with pytest.raises(ContractError, match="UNSUPPORTED"):
        validator.validate(dict(r, schema_version="2.0.0"))
    with pytest.raises(ContractError, match="INVALID_INPUT"):
        validator.validate(dict(r, unexpected=True))


@pytest.mark.parametrize("kind, changes", [
    ("art_plan", {"autonomy_level": 2}),
    ("episode_manifest", {"mode": "ai_assisted"}),
    ("junction_state", {}),
])
def test_future_readable_not_executable(validator, kind, changes):
    r = dict(BY_KIND[kind], **changes)
    validator.validate(r)
    with pytest.raises(ContractError, match="UNSUPPORTED"):
        validator.validate_v1_request(r)


def test_future_command(validator):
    r = dict(BY_KIND["robot_command"], operation="attach_tool")
    with pytest.raises(ContractError, match="UNSUPPORTED"):
        validator.validate_v1_request(r)


def test_contiguous_stream(validator, tmp_path):
    first = dict(BY_KIND["frame_sample"], sequence=0, timestamp_ns=10)
    second = dict(first, sequence=1, timestamp_ns=10)
    third = dict(first, sequence=2, timestamp_ns=12)
    path = tmp_path / "stream.jsonl"
    path.write_bytes(b"".join(map(canonical_bytes, [first, second, third])))
    assert validator.validate_contiguous_stream(validator.read_jsonl(path), episode_id=first["episode_id"], record_kind="frame_sample") == 3
    for invalid in ([first, third], [first, dict(second, timestamp_ns=9)], [first, dict(second, episode_id="other")]):
        with pytest.raises(ContractError):
            validator.validate_contiguous_stream(invalid, episode_id=first["episode_id"], record_kind="frame_sample")
    path.write_bytes(canonical_bytes(first) + b"\n")
    with pytest.raises(ContractError, match="line 2"):
        list(validator.read_jsonl(path))


def test_zero_length_stroke_not_rescued_by_metadata(validator):
    r = copy.deepcopy(BY_KIND["art_plan"])
    stroke = r["strokes"][0]
    stroke["points"][1] = dict(stroke["points"][0])
    with pytest.raises(ContractError, match="zero-length"):
        validator.validate(r)
