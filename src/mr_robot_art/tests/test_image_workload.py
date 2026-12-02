"""ART-02D local evidence, independent arithmetic and replay integrity tests."""
from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
import math
import os
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

import pytest
from PIL import Image, ImageOps
from mr_robot_interfaces import ContractError, Validator, canonical_bytes, strict_loads, verify_artifact

from mr_robot_art import image_handoff
from mr_robot_art.image_planning import ImagePlan, build_image_art_plan
from mr_robot_art.plans import SourceApproval
from mr_robot_art.workload import measure_image_plan

ROOT = Path(__file__).resolve().parents[3]
CASES = [(preset, orientation, mode) for preset in image_handoff.PRESETS
         for orientation in image_handoff.ORIENTATIONS for mode, _ in image_handoff.MODES]


@pytest.fixture(scope="module")
def evidence_bundle(tmp_path_factory):
    root = tmp_path_factory.mktemp("image-handoff") / "bundle"
    manifest = image_handoff.generate_bundle(ROOT, root)
    validator = Validator(ROOT)
    tool = strict_loads(verify_artifact(root, manifest["mock_tool"]).read_bytes())
    return root, manifest, validator, tool


def _entry(bundle, case):
    return next(entry for entry in bundle[1]["cases"] if entry["case"] == case)


def _read(bundle, entry, key):
    data = verify_artifact(bundle[0], entry[key]).read_bytes()
    record = strict_loads(data)
    assert data == canonical_bytes(record)
    return record


def _measure_args(bundle, case="small-landscape-bounded"):
    root, _, validator, tool = bundle
    entry = _entry(bundle, case)
    ref = entry["source"]
    approval = SourceApproval(ref["path"], ref["sha256"], ref["bytes"], "raster", True)
    result = ImagePlan(_read(bundle, entry, "plan"), _read(bundle, entry, "processing"))
    return dict(validator=validator, bundle_root=root, approval=approval,
                result=result, tool_definition=deepcopy(tool))


def _distance(a, b):
    return math.sqrt((a["u_m"]-b["u_m"])**2 + (a["v_m"]-b["v_m"])**2)


@pytest.mark.parametrize("preset,orientation,mode", CASES)
def test_case_metrics_and_preview(evidence_bundle, preset, orientation, mode):
    bundle = evidence_bundle
    root, _, validator, tool = bundle
    group = f"{preset}-{orientation}"
    entry = _entry(bundle, f"{group}-{mode}")
    plan = _read(bundle, entry, "plan")
    processing = _read(bundle, entry, "processing")
    metrics = _read(bundle, entry, "workload")
    validator.validate_v1_request(plan)
    assert metrics["plan_id"] == plan["plan_id"] == processing["plan_id"] == entry["plan_id"]
    assert metrics["plan_sha256"] == entry["plan"]["sha256"]
    assert metrics["processing_sha256"] == entry["processing"]["sha256"]
    assert metrics["tool_definition_sha256"] == bundle[1]["mock_tool"]["sha256"]
    assert metrics["source"] == plan["source"] == entry["source"]
    original = _read(bundle, _entry(bundle, group + "-disabled"), "plan")
    exact = _read(bundle, _entry(bundle, group + "-exact"), "plan")
    strokes = [stroke["points"] for stroke in plan["strokes"]]
    original_count = sum(len(stroke["points"]) for stroke in original["strokes"])
    exact_count = sum(len(stroke["points"]) for stroke in exact["strokes"])
    count = sum(map(len, strokes))
    assert metrics["original_point_count"] == original_count
    assert metrics["exact_point_count"] == (original_count if mode == "disabled" else exact_count)
    assert metrics["output_point_count"] == count <= original_count
    assert metrics["points_removed"] == original_count-count
    assert metrics["point_reduction_percent"] == pytest.approx(100*(original_count-count)/original_count)
    assert metrics["contour_count"] == metrics["stroke_count"] == len(strokes)
    assert metrics["contact_segment_count"] == count-len(strokes)
    assert metrics["inter_stroke_transfer_count"] == len(strokes)-1
    distances = [sum(_distance(a, b) for a, b in zip(stroke, stroke[1:])) for stroke in strokes]
    assert metrics["planned_contact_distance_m"] == pytest.approx(sum(distances))
    assert metrics["straight_line_transfer_estimate_m"] == pytest.approx(sum(
        _distance(a[-1], b[0]) for a, b in zip(strokes, strokes[1:])))
    assert metrics["nominal_contact_only_duration_s"] == pytest.approx(sum(
        distance/stroke["speed_m_s"] for distance, stroke in zip(distances, plan["strokes"])))
    assert metrics["simplification_mode"] == mode
    assert metrics["max_deviation_upper_bound_m"] <= (0.02 if mode == "bounded" else 0)
    # Independent Pillow orientation/alpha oracle for these controlled black/white fixtures.
    with Image.open(verify_artifact(root, entry["source"]), formats=["PNG", "JPEG"]) as encoded:
        assert metrics["encoded_dimensions"] == list(encoded.size)
        normalized = ImageOps.exif_transpose(encoded).convert("RGBA")
        opaque = Image.alpha_composite(Image.new("RGBA", normalized.size, "white"), normalized)
        pixels = opaque.tobytes()
        foreground = sum((299*r+587*g+114*b+500)//1000 <= 128
                         for r, g, b in zip(pixels[::4], pixels[1::4], pixels[2::4]))
        assert metrics["normalized_dimensions"] == list(normalized.size)
        assert metrics["pixel_count"] == normalized.width*normalized.height
        assert metrics["foreground_pixel_count"] == foreground
        assert metrics["foreground_fraction"] == pytest.approx(foreground/metrics["pixel_count"])
    svg = ET.fromstring(verify_artifact(root, entry["preview"]).read_bytes())
    assert "NOT EXECUTED" in " ".join(svg.itertext())
    paths = svg.findall(".//{http://www.w3.org/2000/svg}polyline")
    assert len(paths) == len(strokes)
    w, h = plan["canvas"]["width_m"], plan["canvas"]["height_m"]
    scale = 600/max(w, h)
    for path, stroke in zip(paths, strokes):
        vertices = [tuple(map(float, value.split(","))) for value in path.attrib["points"].split()]
        assert len(vertices) == len(stroke)
        for (x, y), point in zip(vertices, stroke):
            assert x == pytest.approx(16+(point["u_m"]+w/2)*scale, abs=1e-8)
            assert y == pytest.approx(32+(h/2-point["v_m"])*scale, abs=1e-8)
    assert metrics == measure_image_plan(**_measure_args(bundle, entry["case"]))
    assert tool["geometry"] == bundle[1]["mock_geometry"]


def test_inventory(evidence_bundle):
    root, manifest, validator, tool = evidence_bundle
    validator.validate(tool)
    assert len(manifest["cases"]) == len({entry["plan_id"] for entry in manifest["cases"]}) == 30
    assert len(manifest["sources"]) == 4
    expected = {"manifest.json"}
    for ref in (manifest["mock_tool"], manifest["mock_geometry"], *manifest["sources"]):
        verify_artifact(root, ref)
        expected.add(ref["path"])
    for entry in manifest["cases"]:
        expected.update(entry[key]["path"] for key in ("source", "plan", "processing", "workload", "preview"))
    assert len(expected) == 127
    assert {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()} == expected
    assert (root/"manifest.json").read_bytes() == canonical_bytes(manifest)
    assert any(_read(evidence_bundle, entry, "workload")["approximate_vertices_removed"] > 0
               for entry in manifest["cases"])


def test_reproducibility(evidence_bundle, tmp_path):
    other = tmp_path/"second"
    env = dict(os.environ, PYTHONHASHSEED="3571", PYTHONPATH=os.pathsep.join(
        str(ROOT/p) for p in ("src/mr_robot_art", "src/mr_robot_interfaces")))
    subprocess.run([sys.executable, "-m", "mr_robot_art.image_handoff", "--repo-root", str(ROOT),
                    "--output", str(other)], env=env, check=True, capture_output=True)
    def inventory(root):
        return {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}
    assert inventory(other) == inventory(evidence_bundle[0])


@pytest.mark.parametrize("mutation", ["plan_id", "sidecar_id", "count", "mask", "speed", "extra"])
def test_reject_altered_records(evidence_bundle, mutation):
    args = _measure_args(evidence_bundle)
    plan, processing = args["result"].art_plan, args["result"].processing
    if mutation == "plan_id":
        plan["plan_id"] = "plan-"+"0"*64
    elif mutation == "sidecar_id":
        processing["plan_id"] = "plan-"+"0"*64
    elif mutation == "count":
        processing["simplification"]["original_point_count"] += 1
    elif mutation == "mask":
        processing["thresholding"]["mask_sha256"] = "0"*64
    elif mutation == "speed":
        plan["strokes"][0]["speed_m_s"] *= 2
    else:
        processing["unexpected"] = True
    with pytest.raises(ContractError) as exc:
        measure_image_plan(**args)
    assert exc.value.code == "CONFLICT"


def test_reject_rehashed_false_evidence(evidence_bundle):
    args = _measure_args(evidence_bundle)
    plan, processing = args["result"].art_plan, args["result"].processing
    plan.pop("plan_id")
    processing.pop("plan_id")
    processing["simplification"]["original_point_count"] += 1
    plan_id = "plan-"+sha256(canonical_bytes({"processing": processing, "record": plan,
                                            "tool_definition": args["tool_definition"]})).hexdigest()
    plan["plan_id"] = processing["plan_id"] = plan_id
    with pytest.raises(ContractError) as exc:
        measure_image_plan(**args)
    assert exc.value.code == "CONFLICT"


@pytest.mark.parametrize("field,value,code", [("approved", False, "INVALID_INPUT"),
    ("sha256", "0"*64, "CONFLICT"), ("source_kind", "lettering", "INVALID_INPUT")])
def test_approval(evidence_bundle, field, value, code):
    args = _measure_args(evidence_bundle)
    args["approval"] = replace(args["approval"], **{field: value})
    with pytest.raises(ContractError) as exc:
        measure_image_plan(**args)
    assert exc.value.code == code


def test_bad_sidecar(evidence_bundle):
    args = _measure_args(evidence_bundle)
    args["result"].processing.pop("thresholding")
    with pytest.raises(ContractError) as exc:
        measure_image_plan(**args)
    assert exc.value.code == "INVALID_INPUT"


def test_source_tampering(evidence_bundle, tmp_path):
    args = _measure_args(evidence_bundle)
    source = tmp_path/args["approval"].path
    source.parent.mkdir()
    source.write_bytes(b"modified")
    args["bundle_root"] = tmp_path
    with pytest.raises(ContractError) as exc:
        measure_image_plan(**args)
    assert exc.value.code == "CONFLICT"


def test_no_input_mutation(evidence_bundle):
    args = _measure_args(evidence_bundle)
    before = deepcopy((args["result"], args["tool_definition"]))
    metrics = measure_image_plan(**args)
    assert (args["result"], args["tool_definition"]) == before
    metrics["source"]["sha256"] = "changed"
    metrics["max_deviation_squared_m2"]["numerator"] = "changed"
    assert (args["result"], args["tool_definition"]) == before


def test_duration_overflow(evidence_bundle):
    args = _measure_args(evidence_bundle)
    plan = args["result"].art_plan
    args["result"] = build_image_art_plan(
        validator=args["validator"], bundle_root=args["bundle_root"], approval=args["approval"],
        episode_id=plan["episode_id"], canvas_id=plan["canvas"]["canvas_id"], canvas_preset="small",
        orientation="landscape", geometry_hash=evidence_bundle[1]["geometry_sha256"],
        tool_definition=args["tool_definition"], medium_id="black_ink", speed_m_s=5e-324,
    )
    with pytest.raises(ContractError) as exc:
        measure_image_plan(**args)
    assert exc.value.code == "INVALID_INPUT"


def test_existing_destination(evidence_bundle):
    root, manifest, _, _ = evidence_bundle
    with pytest.raises(FileExistsError):
        image_handoff.generate_bundle(ROOT, root)
    assert (root/"manifest.json").read_bytes() == canonical_bytes(manifest)


def test_no_manifest_on_failure(tmp_path, monkeypatch):
    def fail(**kwargs):
        raise RuntimeError("synthetic failure")
    monkeypatch.setattr(image_handoff, "measure_image_plan", fail)
    output = tmp_path/"failed"
    with pytest.raises(RuntimeError, match="synthetic failure"):
        image_handoff.generate_bundle(ROOT, output)
    assert output.is_dir()
    assert not (output/"manifest.json").exists()


def test_altered_tool_definition(evidence_bundle):
    args = _measure_args(evidence_bundle)
    args["tool_definition"]["tool_id"] = "other-tool"
    with pytest.raises(ContractError) as exc:
        measure_image_plan(**args)
    assert exc.value.code == "CONFLICT"


@pytest.mark.parametrize("result", [None, {}, ImagePlan([], {}), ImagePlan({}, [])])
def test_invalid_result(evidence_bundle, result):
    args = _measure_args(evidence_bundle)
    args["result"] = result
    with pytest.raises(ContractError) as exc:
        measure_image_plan(**args)
    assert exc.value.code == "INVALID_INPUT"
