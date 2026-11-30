"""ART-01B independent mapping and shared-contract checks."""
import json
import math
from pathlib import Path

import pytest

from mr_robot_art import PixelCenterMapping
from mr_robot_interfaces import ContractError, Validator, canonical_bytes

ROOT = Path(__file__).resolve().parents[3]


def test_reference_fixture() -> None:
    records = json.loads((ROOT / "docs/interfaces/fixtures/valid-records.json").read_text())
    plan = next(record for record in records if record["kind"] == "art_plan")
    mapping = PixelCenterMapping(400, 300, 0.4, 0.3)
    assert mapping.to_record() == plan["image_mapping"]
    assert mapping.map_pixel(0, 0) == (-0.1995, 0.1495)
    assert mapping.map_pixel(399, 299) == pytest.approx((0.1995, -0.1495))
    # Test-only mutation of reference fixture; not a publishable source asset.
    plan["image_mapping"] = mapping.to_record()
    plan["strokes"][0]["points"] = [
        {"u_m": u, "v_m": v} for u, v in (mapping.map_pixel(0, 0), mapping.map_pixel(399, 299))
    ]
    Validator(ROOT).validate_v1_request(plan)


@pytest.mark.parametrize("width,height", [(0.15, 0.15), (0.4, 0.3), (0.8, 0.6),
                                         (1.2, 1.0), (2.0, 1.5), (1.5, 2.0),
                                         (0.3, 0.4), (0.6, 0.8), (1.0, 1.2)])
@pytest.mark.parametrize("nx,ny", [(11, 7), (7, 11), (7, 7)])
def test_sizes_and_orientations(width: float, height: float, nx: int, ny: int) -> None:
    # Dimensions are test cases from controlled geometry rev 0.6.0, not runtime authority.
    mapping = PixelCenterMapping(nx, ny, width, height)
    a, b, c, d, e, f = mapping.coefficients
    assert a > 0 and e == -a and b == d == 0
    assert max(a * nx / width, a * ny / height) == pytest.approx(1.0)
    assert a * nx <= width or math.isclose(a * nx, width)
    assert a * ny <= height or math.isclose(a * ny, height)
    for j in range(ny):
        for i in range(nx):
            u, v = mapping.map_pixel(i, j)
            assert (u, v) == (a*i+b*j+c, d*i+e*j+f)
            assert abs(u) <= width/2 and abs(v) <= height/2
            assert u == pytest.approx(a*(i-(nx-1)/2), abs=1e-15)
            assert v == pytest.approx(-a*(j-(ny-1)/2), abs=1e-15)
    assert mapping.map_pixel(nx//2, ny//2) == pytest.approx((0.0, 0.0), abs=1e-15)


def test_asymmetric_orientation() -> None:
    mapping = PixelCenterMapping(5, 3, 0.4, 0.3)
    top_left = mapping.map_pixel(0, 0)
    top_right = mapping.map_pixel(4, 0)
    bottom_left = mapping.map_pixel(0, 2)
    # An asymmetric L: rightward top arm, downward left arm.
    assert top_left[0] < top_right[0] and top_left[1] == top_right[1]
    assert top_left[0] == bottom_left[0] and top_left[1] > bottom_left[1]
    assert top_left[0] < 0 < top_right[0] and bottom_left[1] < 0 < top_left[1]


@pytest.mark.parametrize("nx,ny", [(1, 1), (1, 5), (5, 1)])
def test_singleton_axes(nx: int, ny: int) -> None:
    mapping = PixelCenterMapping(nx, ny, 0.4, 0.3)
    for j in range(ny):
        for i in range(nx):
            u, v = mapping.map_pixel(i, j)
            if nx == 1:
                assert u == 0
            if ny == 1:
                assert v == 0


@pytest.mark.parametrize("bad", [0, -1, True, 1.5, 2**53, float("inf"), "4", None])
@pytest.mark.parametrize("axis", [0, 1])
def test_invalid_raster_dimensions(bad: object, axis: int) -> None:
    dims = [4, 3]
    dims[axis] = bad
    with pytest.raises(ContractError, match="INVALID_INPUT"):
        PixelCenterMapping(*dims, 0.4, 0.3)


@pytest.mark.parametrize("bad", [0, -1, True, float("nan"), float("inf"),
                                 -float("inf"), "0.4", None, 10**400])
@pytest.mark.parametrize("axis", [0, 1])
def test_invalid_canvas_dimensions(bad: object, axis: int) -> None:
    dims = [0.4, 0.3]
    dims[axis] = bad
    with pytest.raises(ContractError, match="INVALID_INPUT"):
        PixelCenterMapping(4, 3, *dims)


@pytest.mark.parametrize("i,j", [(-1, 0), (4, 0), (0, -1), (0, 3), (0.5, 0),
                                 (0, 1.0), (True, 0), (0, False), (float("nan"), 0)])
def test_bad_pixel_index(i: object, j: object) -> None:
    with pytest.raises(ContractError, match="INVALID_INPUT"):
        PixelCenterMapping(4, 3, 0.4, 0.3).map_pixel(i, j)


def test_unrepresentable_scale() -> None:
    with pytest.raises(ContractError, match="INVALID_INPUT"):
        PixelCenterMapping(4, 3, 5e-324, 0.3)


def test_reproducible_serialization() -> None:
    first = PixelCenterMapping(17, 13, 1.5, 2.0)
    second = PixelCenterMapping(17, 13, 1.5, 2.0)
    assert canonical_bytes(first.to_record()) == canonical_bytes(second.to_record())
    record = first.to_record()
    record["pixel_center_to_uv"][0] = 999
    assert first.to_record() == second.to_record()
