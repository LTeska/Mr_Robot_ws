"""Original synthetic fixtures for ART-01C; no external artwork."""
import json
import math
import os
import subprocess
import sys
from pathlib import Path

import pytest

from mr_robot_art import CONTOUR_VERSION, RasterContours, plan_binary_contours
from mr_robot_art.contours import MAX_RASTER_PIXELS, _graph, _loops
from mr_robot_interfaces import ContractError, Validator, canonical_bytes

ROOT = Path(__file__).resolve().parents[3]
ASYMMETRIC = ("11100", "10000", "11001", "10001", "00000")


def _assert_paths(result: RasterContours) -> None:
    assert result.strokes
    for path in result.strokes:
        assert len(path) >= 4 and path[0] == path[-1]
        assert len(set(path[:-1])) == len(path) - 1
        assert all(a != b for a, b in zip(path, path[1:]))
        for u, v in path:
            assert math.isfinite(u) and math.isfinite(v)
            assert abs(u) <= result.mapping.canvas_width_m / 2
            assert abs(v) <= result.mapping.canvas_height_m / 2


def test_rectangle() -> None:
    result = plan_binary_contours(("0000", "0110", "0110", "0000"), 4, 4)
    _assert_paths(result)
    assert len(result.strokes) == 1
    assert result.strokes[0] == ((-.5, 1.), (.5, 1.), (1., .5), (1., -.5),
                                 (.5, -1.), (-.5, -1.), (-1., -.5), (-1., .5), (-.5, 1.))


def test_hole() -> None:
    result = plan_binary_contours(("11111", "10001", "10001", "10001", "11111"), 5, 5)
    _assert_paths(result)
    assert len(result.strokes) == 2
    assert [max(abs(u) for u, _ in path) for path in result.strokes] == [2.5, 1.5]


def test_asymmetric_disconnected_and_ordered() -> None:
    result = plan_binary_contours(ASYMMETRIC, 5, 5)
    _assert_paths(result)
    left, right = result.strokes
    assert left[0] == (-2., 2.5)
    assert right[0] == (2., .5)
    assert max(u for u, _ in left) == .5
    assert min(u for u, _ in right) == 1.5
    assert min(v for _, v in left) == -1.5
    assert min(v for _, v in right) == -1.5


@pytest.mark.parametrize("rows", [("10", "01"), ("01", "10")])
def test_diagonal_foreground_is_not_joined(rows) -> None:
    result = plan_binary_contours(rows, 2, 2)
    _assert_paths(result)
    assert len(result.strokes) == 2
    assert all(len(path) == 5 for path in result.strokes)
    assert not set(result.strokes[0]) & set(result.strokes[1])


@pytest.mark.parametrize("rows", [("1",), ("11111",), ("1", "1", "1"), ("111", "111")])
def test_boundary_and_singleton_axes(rows) -> None:
    result = plan_binary_contours(rows, len(rows[0]), len(rows))
    _assert_paths(result)
    assert len(result.strokes) == 1
    u, v = zip(*result.strokes[0])
    assert (min(u), max(u)) == (-len(rows[0])/2, len(rows[0])/2)
    assert (min(v), max(v)) == (-len(rows)/2, len(rows)/2)


def test_single_pixel_is_outline_not_dot() -> None:
    result = plan_binary_contours(("1",), 1, 1)
    assert result.strokes == (((0., .5), (-.5, 0.), (0., -.5), (.5, 0.), (0., .5)),)


@pytest.mark.parametrize("width,height", [(0.15, 0.15), (0.4, 0.3), (0.8, 0.6),
    (1.2, 1.0), (2.0, 1.5), (1.5, 2.0), (0.3, 0.4), (0.6, 0.8), (1.0, 1.2)])
@pytest.mark.parametrize("nx,ny", [(11, 7), (7, 11), (7, 7), (4, 4)])
def test_sizes_and_affine(width, height, nx, ny) -> None:
    # Solid raster hits all four footprint extrema, including tight fit edges.
    result = plan_binary_contours(("1" * nx,) * ny, width, height)
    _assert_paths(result)
    (path,) = result.strokes
    a, b, c, d, e, f = result.mapping.coefficients
    grid_path, = _loops(_graph(("1" * nx,) * ny))
    for (u, v), (row2, col2) in zip(path, grid_path, strict=True):
        assert u == pytest.approx(a * col2/2 + b * row2/2 + c, abs=1e-15)
        assert v == pytest.approx(d * col2/2 + e * row2/2 + f, abs=1e-15)
    assert max(2 * max(abs(u) for u, _ in path)/width,
               2 * max(abs(v) for _, v in path)/height) == pytest.approx(1.)


@pytest.mark.parametrize("rows", [[], (), "1", [""], ["1", "00"], ["2"], [" 1"],
    [True], [[1]], ["1", None], ["0"], ["000", "000"], ["1" * (MAX_RASTER_PIXELS+1)]],
    ids=["empty-list", "empty-tuple", "string", "empty-row", "ragged", "nonbinary", "space",
         "bool", "nested", "none-row", "blank-single", "blank", "resource-limit"])
def test_invalid_raster(rows) -> None:
    with pytest.raises(ContractError, match="INVALID_INPUT"):
        plan_binary_contours(rows, .4, .3)


@pytest.mark.parametrize("width,height", [(0, 1), (1, -1), (float("nan"), 1),
                                           (1, float("inf")), (True, 1), (5e-324, 5e-324)])
def test_invalid_or_unrepresentable_canvas(width, height) -> None:
    with pytest.raises(ContractError, match="INVALID_INPUT"):
        plan_binary_contours(("1",), width, height)


def test_broken_topology_is_technical_failure(monkeypatch) -> None:
    monkeypatch.setattr("mr_robot_art.contours._graph", lambda rows: {(0, 0): [(0, 1)]})
    with pytest.raises(ContractError, match="INTERNAL"):
        plan_binary_contours(("1",), 1., 1.)


def test_exhaustive_small_rasters() -> None:
    # Independent edge-crossing oracle: every unlike pair of adjacent samples
    # (including virtual exterior zeroes) contributes exactly one contour vertex.
    for mask in range(1, 512):
        rows = tuple("".join(str((mask >> (3*j+i)) & 1) for i in range(3)) for j in range(3))
        result = plan_binary_contours(rows, 3, 3)
        _assert_paths(result)
        expected = set()
        for j in range(3):
            padded = "0" + rows[j] + "0"
            expected.update((j*2, 2*i-1) for i in range(4) if padded[i] != padded[i+1])
        for i in range(3):
            padded = "0" + "".join(row[i] for row in rows) + "0"
            expected.update((2*j-1, i*2) for j in range(4) if padded[j] != padded[j+1])
        actual = [(round(2*(1-v)), round(2*(u+1)))
                  for path in result.strokes for u, v in path[:-1]]
        assert len(actual) == len(set(actual)) and set(actual) == expected, rows


def test_mock_interchange_and_reproducibility() -> None:
    fixture = json.loads((ROOT / "docs/interfaces/fixtures/valid-records.json").read_text())
    plan = next(record for record in fixture if record["kind"] == "art_plan")
    first = plan_binary_contours(ASYMMETRIC, .4, .3)
    second = plan_binary_contours(list(ASYMMETRIC), .4, .3)
    assert first == second and first.planner_version == CONTOUR_VERSION
    # Test-only adapter using existing mock artifact identity and speed/tool fields.
    template = plan["strokes"][0]
    def encode(result):
        return dict(plan, planner_version=result.planner_version,
                    image_mapping=result.mapping.to_record(), strokes=[
                        dict(template, stroke_id=f"contour-{i:04d}",
                             points=[{"u_m": u, "v_m": v} for u, v in path])
                        for i, path in enumerate(result.strokes)])
    record = encode(first)
    Validator(ROOT).validate_v1_request(record)
    assert canonical_bytes(record) == canonical_bytes(encode(second))


def test_cross_process_determinism() -> None:
    code = ("from mr_robot_art import plan_binary_contours; "
            "from mr_robot_interfaces import canonical_bytes; "
            "import sys; r=plan_binary_contours(" + repr(ASYMMETRIC) + ",.4,.3); "
            "sys.stdout.buffer.write(canonical_bytes({'strokes': "
            "[[list(p) for p in s] for s in r.strokes], "
            "'mapping': r.mapping.to_record(), 'version': r.planner_version}))")
    outputs = [subprocess.check_output([sys.executable, "-c", code], cwd=ROOT,
        env=dict(os.environ, PYTHONHASHSEED=seed,
                 PYTHONPATH=os.pathsep.join(str(ROOT / "src" / package) for package in
                                           ("mr_robot_art", "mr_robot_interfaces"))))
               for seed in ("1", "987654")]
    assert outputs[0] == outputs[1]
