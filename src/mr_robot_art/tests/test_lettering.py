"""Original lettering fixtures; no fonts or external art assets."""
from dataclasses import FrozenInstanceError
import json
import math
import os
from pathlib import Path
import subprocess
import sys

import pytest

from mr_robot_art import LETTERING_VERSION, SUPPORTED_CHARACTERS, plan_lettering
from mr_robot_art.lettering import MAX_TEXT_CHARACTERS, MAX_TEXT_LINES
from mr_robot_interfaces import ContractError, Validator, canonical_bytes

ROOT = Path(__file__).resolve().parents[3]
GLYPHS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.,!?-:'"
CANVASES = [(0.15, 0.15), (0.4, 0.3), (0.8, 0.6), (1.2, 1.), (2., 1.5),
            (0.3, 0.4), (0.6, 0.8), (1., 1.2), (1.5, 2.)]


def assert_valid(result):
    assert result.strokes and result.planner_version == LETTERING_VERSION
    for path in result.strokes:
        assert len(path) >= 2
        assert all(a != b for a, b in zip(path, path[1:]))
        for u, v in path:
            assert math.isfinite(u) and math.isfinite(v)
            assert abs(u) <= result.canvas_width_m / 2
            assert abs(v) <= result.canvas_height_m / 2


@pytest.mark.parametrize("char", list(GLYPHS))
def test_each_glyph(char):
    assert_valid(plan_lettering(char, 4, 6))


def test_repertoire_and_distinct_glyphs():
    assert SUPPORTED_CHARACTERS == GLYPHS + " \n"
    assert len({plan_lettering(c, 4, 6).strokes for c in GLYPHS}) == len(GLYPHS)


def test_asymmetric_f_exact_orientation():
    result = plan_lettering("F", 4, 6)
    assert result.strokes == (((-2., -3.), (-2., 3.), (2., 3.)),
                              ((-2., 0.), (1., 0.)))


def test_closed_and_open_paths():
    result = plan_lettering("O!", 10, 6)
    assert len(result.strokes) == 3
    assert result.strokes[0][0] == result.strokes[0][-1]
    assert all(path[0] != path[-1] for path in result.strokes[1:])
    assert result.strokes[-1] == ((3., -2.), (3., -3.))


def test_word_spacing_and_reading_order():
    result = plan_lettering("L L", 16, 6)
    left, right = result.strokes
    assert left == ((-8., 3.), (-8., -3.), (-4., -3.))
    assert right == ((4., 3.), (4., -3.), (8., -3.))


def test_multiline_centering_and_order():
    first, second, third = plan_lettering("LL\nL", 10, 15).strokes
    assert first == ((-5., 7.5), (-5., 1.5), (-1., 1.5))
    assert second == ((1., 7.5), (1., 1.5), (5., 1.5))
    assert third == ((-2., -1.5), (-2., -7.5), (2., -7.5))


def test_explicit_whitespace_preserved():
    (path,) = plan_lettering(" L \n\n", 16, 24).strokes
    assert path == ((-2., 12.), (-2., 6.), (2., 6.))
    (path,) = plan_lettering(" L", 10, 6).strokes
    assert path == ((1., 3.), (1., -3.), (5., -3.))


@pytest.mark.parametrize("width,height", CANVASES)
@pytest.mark.parametrize("text", ["MR ROBOT!", "F\nL\n7", "AB\nCD"])
def test_canvas_fits(width, height, text):
    result = plan_lettering(text, width, height)
    assert_valid(result)
    points = [p for path in result.strokes for p in path]
    # Check the fit against the same text in unit-scale logical coordinates.
    lines = text.split("\n")
    scale = min(width / (6 * max(map(len, lines)) - 2), height / (9 * len(lines) - 3))
    unit = plan_lettering(text, 6 * max(map(len, lines)) - 2, 9 * len(lines) - 3)
    for actual, logical in zip(points, [p for path in unit.strokes for p in path], strict=True):
        assert actual == pytest.approx(tuple(x * scale for x in logical), abs=1e-15)


@pytest.mark.parametrize("text", [None, 7, True, b"A", [], "", " ", " \n  ", "abc", "A\tB",
                                  "A\r\nB", "A\x00", "é", "🙂", "/", "A"*(MAX_TEXT_CHARACTERS+1),
                                  "A\n"*MAX_TEXT_LINES])
def test_invalid_text(text):
    with pytest.raises(ContractError, match="INVALID_INPUT"):
        plan_lettering(text, .4, .3)


@pytest.mark.parametrize("width,height", [(0, 1), (-1, 1), (1, 0), (1, -1), (True, 1),
                                           (1, "1"), (float("nan"), 1), (1, float("inf")),
                                           (10**500, 1), (5e-324, 5e-324)])
def test_invalid_canvas(width, height):
    with pytest.raises(ContractError, match="INVALID_INPUT"):
        plan_lettering("A", width, height)


def test_maximum_supported_lengths():
    assert_valid(plan_lettering("L"*MAX_TEXT_CHARACTERS, 2, 1.5))
    assert_valid(plan_lettering("\n".join(["F"]*MAX_TEXT_LINES), 1.5, 2))


@pytest.mark.parametrize("bad", [(((0, 0),),), (((0, 0), (0, 0)),), (((0, 0), (5, 6)),), ()])
def test_internal_glyph_fault(monkeypatch, bad):
    monkeypatch.setattr("mr_robot_art.lettering._GLYPHS", {"A": bad})
    with pytest.raises(ContractError, match="INTERNAL"):
        plan_lettering("A", 4, 6)


def test_immutable_result():
    result = plan_lettering("A", .4, .3)
    with pytest.raises(FrozenInstanceError):
        result.canvas_width_m = 1
    assert isinstance(result.strokes, tuple) and isinstance(result.strokes[0], tuple)


def test_mock_interchange_and_deterministic_bytes():
    records = json.loads((ROOT / "docs/interfaces/fixtures/valid-records.json").read_text())
    template = next(r for r in records if r["kind"] == "art_plan")
    del template["image_mapping"]
    def encode(result):
        return dict(template, source_kind="lettering", planner_version=result.planner_version,
                    strokes=[dict(template["strokes"][0], stroke_id=f"letter-{i:04d}",
                                  points=[{"u_m": u, "v_m": v} for u, v in path])
                             for i, path in enumerate(result.strokes)])
    result = plan_lettering("MR ROBOT!\nV1", .4, .3)
    record = encode(result)
    Validator(ROOT).validate_v1_request(record)
    assert canonical_bytes(record) == canonical_bytes(encode(plan_lettering("MR ROBOT!\nV1", .4, .3)))


def test_cross_process_determinism():
    code = ("from mr_robot_art import plan_lettering; "
            "from mr_robot_interfaces import canonical_bytes; import sys; "
            "r=plan_lettering('MR ROBOT!\\nV1',.4,.3); "
            "sys.stdout.buffer.write(canonical_bytes({'strokes': "
            "[[list(p) for p in s] for s in r.strokes], 'version': r.planner_version, "
            "'width': r.canvas_width_m, 'height': r.canvas_height_m}))")
    outputs = [subprocess.check_output([sys.executable, "-c", code], cwd=ROOT,
        env=dict(os.environ, PYTHONHASHSEED=seed,
                 PYTHONPATH=os.pathsep.join(str(ROOT / "src" / package) for package in
                                           ("mr_robot_art", "mr_robot_interfaces"))))
               for seed in ("1", "987654")]
    assert outputs[0] == outputs[1]
