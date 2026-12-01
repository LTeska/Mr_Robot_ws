"""ART-02B: exact threshold, source correspondence and interchange regression."""
from dataclasses import replace
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path

import pytest
from PIL import Image

from mr_robot_art import APPROVED_GEOMETRY_HASH, SourceApproval
from mr_robot_art.contours import plan_binary_contours
from mr_robot_art.image_ingestion import decode_approved_image
from mr_robot_art.image_planning import build_image_art_plan, threshold_image
from mr_robot_art import image_planning
from mr_robot_interfaces import ContractError, Validator, canonical_bytes, verify_artifact

ROOT = Path(__file__).resolve().parents[3]


def source(tmp_path, fmt="PNG", exif_orientation=1, pixels=None):
    image = Image.new("RGB", (3, 2))
    image.putdata(pixels if pixels is not None else [(0, 0, 0), (255, 255, 255),
                  (255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 255)])
    exif = Image.Exif()
    exif[274] = exif_orientation
    buf = BytesIO()
    image.save(buf, fmt, exif=exif)
    data = buf.getvalue()
    (tmp_path / "image.bin").write_bytes(data)
    return SourceApproval("image.bin", sha256(data).hexdigest(), len(data), "raster", True)


@pytest.fixture(scope="module")
def validator():
    return Validator(ROOT)


@pytest.fixture(name="request_args")
def image_request_args(tmp_path, validator):
    records = json.loads((ROOT / "docs/interfaces/fixtures/valid-records.json").read_bytes())
    return dict(validator=validator, bundle_root=tmp_path, approval=source(tmp_path),
                episode_id="EP-image", canvas_id="canvas", canvas_preset="small",
                orientation="landscape", geometry_hash=APPROVED_GEOMETRY_HASH,
                tool_definition=next(r for r in records if r["kind"] == "tool_definition"),
                medium_id="black_ink", speed_m_s=.05)


@pytest.mark.parametrize("threshold,expected", [(0,"100000"), (29,"100010"),
    (76,"101010"), (128,"101010"), (150,"101110"), (254,"101110"), (255,"111111")])
def test_exact_threshold(tmp_path, threshold, expected):
    image = decode_approved_image(bundle_root=tmp_path, approval=source(tmp_path))
    mask = threshold_image(image, threshold)
    assert mask.grayscale == bytes([0,255,76,150,29,255])
    assert "".join(mask.rows) == expected
    assert mask.processing_record()["mask_sha256"] == sha256(expected.encode()).hexdigest()


@pytest.mark.parametrize("threshold", [-1, 256, 1.0, True, None, "128"])
def test_bad_threshold(request_args, threshold):
    with pytest.raises(ContractError) as exc:
        build_image_art_plan(**request_args, threshold=threshold)
    assert exc.value.code == "INVALID_INPUT"


@pytest.mark.parametrize("orientation", range(1, 9))
@pytest.mark.parametrize("fmt", ["PNG", "JPEG"])
def test_orientation_composition(request_args, orientation, fmt):
    args = request_args
    args["approval"] = source(args["bundle_root"], fmt, orientation)
    result = build_image_art_plan(**args, threshold=190)
    record = result.art_plan
    args["validator"].validate_v1_request(record)
    verify_artifact(args["bundle_root"], record["source"])
    m = record["image_mapping"]
    assert (m["pixel_width"], m["pixel_height"]) == (3, 2)
    a,b,c,d,e,f = m["pixel_center_to_uv"]
    # Independent coordinate oracle, obtained by transposing unique pixel labels.
    labels = Image.new("L", (3, 2))
    labels.putdata(list(range(6)))
    ops = [None, Image.Transpose.FLIP_LEFT_RIGHT, Image.Transpose.ROTATE_180,
           Image.Transpose.FLIP_TOP_BOTTOM, Image.Transpose.TRANSPOSE,
           Image.Transpose.ROTATE_270, Image.Transpose.TRANSVERSE, Image.Transpose.ROTATE_90]
    if ops[orientation-1] is not None:
        labels = labels.transpose(ops[orientation-1])
    nw, nh = labels.size
    s = min(.4/nw, .3/nh)
    for index, label in enumerate(labels.tobytes()):
        x,y = label%3,label//3
        u,v = a*x+b*y+c,d*x+e*y+f
        assert (u,v) == pytest.approx((s*(index%nw-(nw-1)/2), -s*(index//nw-(nh-1)/2)))
    decoded = decode_approved_image(bundle_root=args["bundle_root"], approval=args["approval"])
    mask = threshold_image(decoded, 190)
    expected = plan_binary_contours(mask.rows, .4, .3)
    assert [[(p["u_m"], p["v_m"]) for p in stroke["points"]] for stroke in record["strokes"]] == [
        list(stroke) for stroke in expected.strokes]
    assert record["source"] == args["approval"].artifact()
    assert result.processing["plan_id"] == record["plan_id"]
    again = build_image_art_plan(**args, threshold=190)
    assert canonical_bytes(again.art_plan) == canonical_bytes(record)
    assert canonical_bytes(again.processing) == canonical_bytes(result.processing)


@pytest.mark.parametrize("preset", ["miniature", "small", "standard", "large", "masterwork"])
@pytest.mark.parametrize("orientation", ["landscape", "portrait"])
def test_canvas_coverage(request_args, preset, orientation):
    request_args.update(canvas_preset=preset, orientation=orientation)
    record = build_image_art_plan(**request_args).art_plan
    request_args["validator"].validate_v1_request(record)
    for index, stroke in enumerate(record["strokes"], 1):
        assert stroke["stroke_id"] == f"stroke-{index:06d}"
        assert stroke["points"][0] == stroke["points"][-1]
        assert all(a != b for a,b in zip(stroke["points"], stroke["points"][1:]))


def test_identity_binds_configuration_even_same_mask(request_args):
    a = build_image_art_plan(**request_args, threshold=100)
    b = build_image_art_plan(**request_args, threshold=101)
    assert a.art_plan["strokes"] == b.art_plan["strokes"]
    assert a.art_plan["plan_id"] != b.art_plan["plan_id"]
    assert a.processing["thresholding"]["mask_sha256"] == b.processing["thresholding"]["mask_sha256"]
    processing = dict(a.processing)
    processing.pop("plan_id")
    record = dict(a.art_plan)
    plan_id = record.pop("plan_id")
    assert plan_id == "plan-" + sha256(canonical_bytes({"processing": processing,
        "record": record, "tool_definition": request_args["tool_definition"]})).hexdigest()


def test_identity_binds_decoder_versions(request_args, monkeypatch):
    a = build_image_art_plan(**request_args)
    real_decode = image_planning.decode_approved_image
    def changed(**kwargs):
        decoded = real_decode(**kwargs)
        return replace(decoded, decoder_versions=(*decoded.decoder_versions, ("test", "1")))
    monkeypatch.setattr(image_planning, "decode_approved_image", changed)
    b = build_image_art_plan(**request_args)
    assert a.art_plan["strokes"] == b.art_plan["strokes"]
    assert a.art_plan["plan_id"] != b.art_plan["plan_id"]


def test_blank_mask_is_explicit_failure(request_args):
    request_args["approval"] = source(request_args["bundle_root"], pixels=[(255,255,255)]*6)
    with pytest.raises(ContractError) as exc:
        build_image_art_plan(**request_args, threshold=254)
    assert exc.value.code == "INVALID_INPUT"
    assert build_image_art_plan(**request_args, threshold=255).art_plan["strokes"]


@pytest.mark.parametrize("field,value,code", [
    ("autonomy_level", 4, "UNSUPPORTED"), ("autonomy_level", 2, "UNSUPPORTED"),
    ("autonomy_level", 3, "UNSUPPORTED"), ("autonomy_level", True, "INVALID_INPUT"),
    ("canvas_preset", "unknown", "INVALID_INPUT"), ("orientation", "bad", "INVALID_INPUT"),
    ("geometry_hash", "0"*64, "STALE_REVISION"), ("episode_id", "bad/id", "INVALID_INPUT"),
    ("canvas_id", "", "INVALID_INPUT"), ("medium_id", "red_ink", "UNSUPPORTED"),
    ("speed_m_s", 0, "INVALID_INPUT"), ("speed_m_s", float("nan"), "INVALID_INPUT"),
    ("tool_definition", {}, "INVALID_INPUT"),
])
def test_invalid_plan_request(request_args, field, value, code):
    request_args[field] = value
    with pytest.raises(ContractError) as exc:
        build_image_art_plan(**request_args)
    assert exc.value.code == code


@pytest.mark.parametrize("field,value,code", [("approved",False,"INVALID_INPUT"),
    ("sha256","0"*64,"CONFLICT"), ("source_kind","lettering","INVALID_INPUT")])
def test_source_approval(request_args, field, value, code):
    request_args["approval"] = replace(request_args["approval"], **{field:value})
    with pytest.raises(ContractError) as exc:
        build_image_art_plan(**request_args)
    assert exc.value.code == code


def test_technical_contour_failure(request_args, monkeypatch):
    def fail(*args):
        raise RuntimeError("injected")
    monkeypatch.setattr(image_planning, "plan_binary_contours", fail)
    with pytest.raises(ContractError) as exc:
        build_image_art_plan(**request_args)
    assert exc.value.code == "INTERNAL"


@pytest.mark.parametrize("field,value", [("width", 0), ("height", 4097),
    ("width", True), ("rgb", b""), ("rgb", bytearray(18)), ("width", 4096)])
def test_invalid_decoded_buffer(tmp_path, field, value):
    image = decode_approved_image(bundle_root=tmp_path, approval=source(tmp_path))
    with pytest.raises(ContractError) as exc:
        threshold_image(replace(image, **{field:value}))
    assert exc.value.code == "INVALID_INPUT"


def test_alpha_before_threshold(tmp_path):
    image = Image.new("RGBA", (3, 1))
    image.putdata([(0,0,0,0), (0,0,0,128), (0,0,0,255)])
    buf = BytesIO()
    image.save(buf, "PNG")
    data = buf.getvalue()
    (tmp_path / "alpha.png").write_bytes(data)
    approval = SourceApproval("alpha.png", sha256(data).hexdigest(), len(data), "raster", True)
    decoded = decode_approved_image(bundle_root=tmp_path, approval=approval)
    mask = threshold_image(decoded, 127)
    assert mask.grayscale == bytes([255,127,0])
    assert mask.rows == ("011",)


def test_unexpected_contour_version(request_args, monkeypatch):
    real = image_planning.plan_binary_contours
    def wrong(*args):
        return replace(real(*args), planner_version="unknown")
    monkeypatch.setattr(image_planning, "plan_binary_contours", wrong)
    with pytest.raises(ContractError) as exc:
        build_image_art_plan(**request_args)
    assert exc.value.code == "INTERNAL"
