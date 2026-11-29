from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from mr_robot_interfaces import ContractError, Validator, canonical_bytes, verify_artifact
from mr_robot_interfaces.validation import GEOMETRY_PATH, SCHEMA_PATH

from mr_robot_art import APPROVED_GEOMETRY_HASH, SourceApproval, build_art_plan
from mr_robot_art import plans

ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture(scope="module")
def validator():
    return Validator(ROOT)


@pytest.fixture
def request_args(tmp_path, validator):
    data = b"11100\n10000\n11001\n00000\n"
    (tmp_path / "source.txt").write_bytes(data)
    fixtures = json.loads((ROOT / "docs/interfaces/fixtures/valid-records.json").read_bytes())
    tool = next(r for r in fixtures if r["kind"] == "tool_definition")
    return dict(validator=validator, bundle_root=tmp_path,
                approval=SourceApproval("source.txt", sha256(data).hexdigest(), len(data),
                                        "raster", True),
                episode_id="EP-art-test", canvas_id="canvas", canvas_preset="small",
                orientation="landscape", geometry_hash=APPROVED_GEOMETRY_HASH,
                tool_definition=tool, medium_id="black_ink", speed_m_s=0.05)


def source(args, data, kind):
    (args["bundle_root"] / "source.txt").write_bytes(data)
    args["approval"] = SourceApproval("source.txt", sha256(data).hexdigest(), len(data), kind, True)


@pytest.mark.parametrize("kind,data", [("raster", b"111\n100\n101\n"),
                                       ("lettering", b"MR ROBOT!\nV1")])
@pytest.mark.parametrize("preset,dims", [("miniature", (.15, .15)), ("small", (.4, .3)),
    ("standard", (.8, .6)), ("large", (1.2, 1.0)), ("masterwork", (2., 1.5))])
@pytest.mark.parametrize("orientation", ["landscape", "portrait"])
def test_full_plan(request_args, kind, data, preset, dims, orientation):
    a = request_args
    source(a, data, kind)
    a.update(canvas_preset=preset, orientation=orientation)
    r = build_art_plan(**a)
    a["validator"].validate_v1_request(r)
    verify_artifact(a["bundle_root"], r["source"])
    assert r["source_kind"] == kind
    assert ("image_mapping" in r) == (kind == "raster")
    w, h = dims if orientation == "landscape" else dims[::-1]
    assert r["canvas"] == {"canvas_id": "canvas", "width_m": w, "height_m": h}
    assert [s["stroke_id"] for s in r["strokes"]] == [
        f"stroke-{i:06d}" for i in range(1, len(r["strokes"]) + 1)]
    assert all(s["tool_id"] == "pen" and s["speed_m_s"] == .05
               and s["orientation_policy"] == "surface_normal" for s in r["strokes"])
    assert canonical_bytes(r) == canonical_bytes(build_art_plan(**a))


@pytest.mark.parametrize("field,value,code", [
    ("autonomy_level", 2, "UNSUPPORTED"), ("autonomy_level", 3, "UNSUPPORTED"),
    ("autonomy_level", 4, "UNSUPPORTED"), ("autonomy_level", True, "INVALID_INPUT"),
    ("autonomy_level", 0, "INVALID_INPUT"), ("autonomy_level", 1.0, "INVALID_INPUT"),
    ("canvas_preset", "unknown", "INVALID_INPUT"), ("orientation", "sideways", "INVALID_INPUT"),
    ("geometry_hash", "0" * 64, "STALE_REVISION"), ("episode_id", "bad/id", "INVALID_INPUT"),
    ("canvas_id", "", "INVALID_INPUT"), ("medium_id", "red_ink", "UNSUPPORTED"),
    ("speed_m_s", 0, "INVALID_INPUT"), ("speed_m_s", float("nan"), "INVALID_INPUT"),
    ("speed_m_s", True, "INVALID_INPUT"), ("tool_definition", {}, "INVALID_INPUT"),
])
def test_bad_request(request_args, field, value, code):
    request_args[field] = value
    with pytest.raises(ContractError) as e:
        build_art_plan(**request_args)
    assert e.value.code == code


@pytest.mark.parametrize("field,value,code", [
    ("approved", False, "INVALID_INPUT"), ("approved", 1, "INVALID_INPUT"),
    ("source_kind", "composition", "UNSUPPORTED"), ("source_kind", "unknown", "INVALID_INPUT"),
    ("sha256", "0" * 64, "CONFLICT"), ("sha256", "A" * 64, "INVALID_INPUT"),
    ("bytes", 1, "CONFLICT"), ("bytes", True, "INVALID_INPUT"),
    ("bytes", 524289, "INVALID_INPUT"), ("path", "../source.txt", "INVALID_INPUT"),
    ("path", "missing.txt", "NOT_FOUND"),
])
def test_bad_approval(request_args, field, value, code):
    request_args["approval"] = replace(request_args["approval"], **{field: value})
    with pytest.raises(ContractError) as e:
        build_art_plan(**request_args)
    assert e.value.code == code


@pytest.mark.parametrize("kind,data", [("raster", b"0\n0"), ("raster", b"11\n1"),
    ("raster", b"12"), ("raster", b"1\r\n1"), ("raster", b"1\n\n"),
    ("lettering", b"abc"), ("lettering", b" \n"), ("lettering", b"\xff"),
    ("lettering", b"A\r\nB")])
def test_malformed_source(request_args, kind, data):
    source(request_args, data, kind)
    with pytest.raises(ContractError) as e:
        build_art_plan(**request_args)
    assert e.value.code == "INVALID_INPUT"


@pytest.mark.parametrize("field,value", [("medium_ids", []), ("supported_operations", ["erase"])])
def test_incompatible_tool(request_args, field, value):
    request_args["tool_definition"][field] = value
    with pytest.raises(ContractError) as e:
        build_art_plan(**request_args)
    assert e.value.code == "UNSUPPORTED"


def test_changed_geometry(request_args, tmp_path):
    repo = tmp_path / "mock_repo"
    for p in (GEOMETRY_PATH, SCHEMA_PATH):
        (repo / p).parent.mkdir(parents=True, exist_ok=True)
        (repo / p).write_bytes((ROOT / p).read_bytes())
    (repo / GEOMETRY_PATH).write_bytes((repo / GEOMETRY_PATH).read_bytes() + b"\n")
    request_args["validator"] = Validator(repo)
    with pytest.raises(ContractError) as e:
        build_art_plan(**request_args)
    assert e.value.code == "STALE_REVISION"


def test_symlink_escape(request_args, tmp_path):
    root = tmp_path / "bundle"
    root.mkdir()
    (root / "source.txt").symlink_to(tmp_path / "source.txt")
    request_args["bundle_root"] = root
    with pytest.raises(ContractError) as e:
        build_art_plan(**request_args)
    assert e.value.code == "INVALID_INPUT"


def test_source_tamper(request_args):
    p = request_args["bundle_root"] / "source.txt"
    p.write_bytes(p.read_bytes().replace(b"111", b"011", 1))
    with pytest.raises(ContractError) as e:
        build_art_plan(**request_args)
    assert e.value.code == "CONFLICT"


@pytest.mark.parametrize("strokes", [(), (((0., 0.),),), (((0., 0.), (0., 0.)),),
    (((0., 0.), (2., 0.)),), (((0., 0.), (float("nan"), 0.)),), (((0., 0.), (0.,)),)])
def test_faulty_planner(request_args, monkeypatch, strokes):
    source(request_args, b"A", "lettering")
    monkeypatch.setattr(plans, "plan_lettering", lambda *a: SimpleNamespace(
        planner_version=plans.LETTERING_VERSION, strokes=strokes,
        canvas_width_m=.4, canvas_height_m=.3))
    with pytest.raises(ContractError) as e:
        build_art_plan(**request_args)
    assert e.value.code == "INTERNAL"


def test_identity_changes_and_no_mutation(request_args):
    a = request_args
    original_tool = deepcopy(a["tool_definition"])
    first = build_art_plan(**a)
    for field, value in [("episode_id", "EP-other"), ("speed_m_s", .06),
                         ("orientation", "portrait"), ("canvas_id", "other")]:
        assert build_art_plan(**(a | {field: value}))["plan_id"] != first["plan_id"]
    tool = original_tool | {"revision": "mock-v2"}
    assert build_art_plan(**(a | {"tool_definition": tool}))["plan_id"] != first["plan_id"]
    assert a["tool_definition"] == original_tool
    first["strokes"].clear()
    assert build_art_plan(**a)["strokes"]
    assert list(a["bundle_root"].iterdir()) == [a["bundle_root"] / "source.txt"]


def test_wrong_affine(request_args, monkeypatch):
    result = plans.plan_binary_contours(["11"], .4, .3)
    monkeypatch.setattr(plans, "plan_binary_contours", lambda *a: result)
    with pytest.raises(ContractError) as e:
        build_art_plan(**request_args)
    assert e.value.code == "INTERNAL"


def test_unexpected_fault(request_args, monkeypatch):
    def fault(*args):
        raise RuntimeError("injected fault")
    monkeypatch.setattr(plans, "plan_binary_contours", fault)
    with pytest.raises(ContractError) as e:
        build_art_plan(**request_args)
    assert e.value.code == "INTERNAL"


def test_cross_process_identity(request_args):
    import os
    import subprocess
    import sys
    from dataclasses import asdict

    args = request_args.copy()
    expected = canonical_bytes(build_art_plan(**args))
    args.pop("validator")
    args["bundle_root"] = str(args["bundle_root"])
    args["approval"] = asdict(args["approval"])
    script = """
import json, sys
from pathlib import Path
from mr_robot_art import SourceApproval, build_art_plan
from mr_robot_interfaces import Validator, canonical_bytes
a = json.loads(sys.argv[1])
a['approval'] = SourceApproval(**a['approval'])
a['bundle_root'] = Path(a['bundle_root'])
a['validator'] = Validator(Path.cwd())
sys.stdout.buffer.write(canonical_bytes(build_art_plan(**a)))
"""
    for seed in ("1", "2"):
        actual = subprocess.check_output([sys.executable, "-c", script, json.dumps(args)],
            cwd=ROOT, env={**os.environ, "PYTHONHASHSEED": seed,
                           "PYTHONPATH": os.pathsep.join(str(ROOT / "src" / p) for p in
                                                        ("mr_robot_art", "mr_robot_interfaces"))})
        assert actual == expected
