"""ICD-001 pixel-center mapping: centered, uniform fit without rotation."""
from dataclasses import dataclass, field
import math

from mr_robot_interfaces import ContractError

_MAX_PIXEL_DIMENSION = 2**53 - 1  # Interchange 1.0.0 portable integer limit.


def _positive_dimension(value: float, name: str) -> float:
    if type(value) not in (int, float):
        raise ContractError("INVALID_INPUT", f"{name} must be a positive finite number")
    try:
        dimension = float(value)
    except OverflowError as exc:
        raise ContractError("INVALID_INPUT", f"{name} is not representable") from exc
    if not math.isfinite(dimension) or dimension <= 0:
        raise ContractError("INVALID_INPUT", f"{name} must be a positive finite number")
    return dimension


@dataclass(frozen=True)
class PixelCenterMapping:
    """Immutable raster-to-canvas mapping; dimensions are supplied by the caller.

    Canvas dimensions are active surface dimensions in metres. Pixel indices
    are zero-based integers. The whole pixel footprint is fitted, not merely
    the span between first and last pixel centers. No geometry lookup occurs.
    """

    pixel_width: int
    pixel_height: int
    canvas_width_m: float
    canvas_height_m: float
    coefficients: tuple[float, float, float, float, float, float] = field(init=False)

    def __post_init__(self) -> None:
        for name in ("pixel_width", "pixel_height"):
            value = getattr(self, name)
            if type(value) is not int or not 1 <= value <= _MAX_PIXEL_DIMENSION:
                raise ContractError("INVALID_INPUT", f"invalid {name}")
        width = _positive_dimension(self.canvas_width_m, "canvas_width_m")
        height = _positive_dimension(self.canvas_height_m, "canvas_height_m")
        object.__setattr__(self, "canvas_width_m", width)
        object.__setattr__(self, "canvas_height_m", height)
        scale = min(width / self.pixel_width, height / self.pixel_height)
        if not math.isfinite(scale) or scale <= 0:
            raise ContractError("INVALID_INPUT", "unrepresentable pixel scale")
        c = -scale * ((self.pixel_width - 1) / 2)
        f = scale * ((self.pixel_height - 1) / 2)
        # Normalize negative zero for singleton axes.
        object.__setattr__(self, "coefficients", (scale, 0.0, c or 0.0, 0.0, -scale, f))
        first = self.map_pixel(0, 0)
        last = self.map_pixel(self.pixel_width - 1, self.pixel_height - 1)
        if self.pixel_width > 1:
            if not (first[0] < self.map_pixel(1, 0)[0]
                    and self.map_pixel(self.pixel_width - 2, 0)[0] < last[0]):
                raise ContractError("INVALID_INPUT", "indistinguishable column coordinates")
        if self.pixel_height > 1:
            if not (first[1] > self.map_pixel(0, 1)[1]
                    and self.map_pixel(0, self.pixel_height - 2)[1] > last[1]):
                raise ContractError("INVALID_INPUT", "indistinguishable row coordinates")

    def map_pixel(self, column: int, row: int) -> tuple[float, float]:
        """Apply the exact exported affine to a valid pixel center; never clamp."""
        if (type(column) is not int or type(row) is not int
                or not 0 <= column < self.pixel_width
                or not 0 <= row < self.pixel_height):
            raise ContractError("INVALID_INPUT", "pixel index outside raster or not integer")
        a, b, c, d, e, f = self.coefficients
        u = a * column + b * row + c
        v = d * column + e * row + f
        if (not math.isfinite(u) or not math.isfinite(v)
                or abs(u) > self.canvas_width_m / 2
                or abs(v) > self.canvas_height_m / 2):
            raise ContractError("INVALID_INPUT", "pixel mapping outside active canvas")
        return u, v

    def to_record(self) -> dict[str, int | list[float]]:
        """Return the interchange 1.0.0 image_mapping object (not an art_plan)."""
        return {
            "pixel_width": self.pixel_width,
            "pixel_height": self.pixel_height,
            "pixel_center_to_uv": list(self.coefficients),
        }
