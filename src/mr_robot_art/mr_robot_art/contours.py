"""Independent binary-raster contour planner, without simulator dependencies."""
from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache
import math

from mr_robot_interfaces import ContractError

from .mapping import PixelCenterMapping

CONTOUR_VERSION = "binary-contour-0.1.0"
MAX_RASTER_PIXELS = 262_144  # Local resource limit, not an ICD constraint.
GridPoint = tuple[int, int]  # (doubled row, doubled column), for exact topology.
UVPoint = tuple[float, float]

# Corner bits TL, TR, BR, BL; edge indices top, right, bottom, left.
# Cases 5 and 10 isolate diagonal foreground corners (4-connected foreground).
_SEGMENTS = (
    (), ((0, 3),), ((0, 1),), ((3, 1),),
    ((1, 2),), ((0, 3), (1, 2)), ((0, 2),), ((3, 2),),
    ((2, 3),), ((0, 2),), ((0, 1), (2, 3)), ((1, 2),),
    ((3, 1),), ((0, 1),), ((0, 3),), (),
)


@dataclass(frozen=True)
class RasterContours:
    """Ordered closed pen-down paths; lift between paths. Not a wire record."""

    mapping: PixelCenterMapping
    strokes: tuple[tuple[UVPoint, ...], ...]
    planner_version: str = CONTOUR_VERSION


def _validate_rows(rows: list[str] | tuple[str, ...]) -> tuple[str, ...]:
    if type(rows) not in (list, tuple) or not rows or type(rows[0]) is not str:
        raise ContractError("INVALID_INPUT", "expected nonempty sequence of binary raster rows")
    width = len(rows[0])
    if not width or width * len(rows) > MAX_RASTER_PIXELS:
        raise ContractError("INVALID_INPUT", "empty raster or local pixel limit exceeded")
    if any(type(row) is not str or len(row) != width or set(row) - {"0", "1"}
           for row in rows):
        raise ContractError("INVALID_INPUT", "raster must be rectangular with only 0/1 pixels")
    return tuple(rows)


def _graph(rows: tuple[str, ...]) -> dict[GridPoint, list[GridPoint]]:
    # Zero-valued virtual pixels outside raster close contours at its footprint.
    width = len(rows[0])
    blank = "0" * (width + 2)
    padded = (blank, *("0" + row + "0" for row in rows), blank)
    graph: dict[GridPoint, list[GridPoint]] = {}
    for j, (top, bottom) in enumerate(zip(padded, padded[1:]), start=-1):
        for i in range(-1, width):
            k = i + 1
            case = (int(top[k]) | int(top[k + 1]) << 1
                    | int(bottom[k + 1]) << 2 | int(bottom[k]) << 3)
            if not _SEGMENTS[case]:
                continue
            y, x = 2 * j, 2 * i
            vertices = ((y, x + 1), (y + 1, x + 2), (y + 2, x + 1), (y + 1, x))
            for a, b in _SEGMENTS[case]:
                p, q = vertices[a], vertices[b]
                graph.setdefault(p, []).append(q)
                graph.setdefault(q, []).append(p)
    return graph


def _loops(graph: dict[GridPoint, list[GridPoint]]) -> tuple[tuple[GridPoint, ...], ...]:
    if not graph:
        raise ContractError("INVALID_INPUT", "blank raster has no drawable contours")
    if any(len(neighbors) != 2 or len(set(neighbors)) != 2 or p in neighbors
           for p, neighbors in graph.items()):
        raise ContractError("INTERNAL", "contour graph is not a collection of cycles")
    visited: set[GridPoint] = set()
    loops = []
    for start in sorted(graph):
        if start in visited:
            continue
        path = [start]
        visited.add(start)
        previous, current = start, min(graph[start])
        while current != start:
            if current in visited or current not in graph or previous not in graph[current]:
                raise ContractError("INTERNAL", "invalid contour traversal")
            path.append(current)
            visited.add(current)
            a, b = graph[current]
            previous, current = current, b if a == previous else a
        if len(path) < 3 or previous not in graph[start]:
            raise ContractError("INTERNAL", "degenerate contour cycle")
        loops.append(tuple((*path, start)))
    return tuple(loops)


def plan_binary_contours(
    rows: list[str] | tuple[str, ...], canvas_width_m: float, canvas_height_m: float,
) -> RasterContours:
    """Trace the 0.5 isovalue of a binary raster (1=foreground, 0=background).

    Raster order is top to bottom, left to right. Half-integer contour locations
    are not pixel centers. Evaluate the same centered uniform affine analytically
    with exact ratios of the supplied binary64 dimensions, then round once to
    floats; avoids spurious boundary overflow from rounded affine coefficients.
    No clipping, simplification, smoothing, travel optimization or dot marks.
    """
    raster = _validate_rows(rows)
    mapping = PixelCenterMapping(len(raster[0]), len(raster), canvas_width_m, canvas_height_m)
    loops = _loops(_graph(raster))
    nx, ny = mapping.pixel_width, mapping.pixel_height
    scale = min(Fraction(mapping.canvas_width_m) / nx, Fraction(mapping.canvas_height_m) / ny)

    @lru_cache(maxsize=4096)
    def u(column2: int) -> float:
        return float(scale * (column2 - (nx - 1)) / 2)

    @lru_cache(maxsize=4096)
    def v(row2: int) -> float:
        return float(-scale * (row2 - (ny - 1)) / 2)

    strokes = []
    used: set[UVPoint] = set()
    for loop in loops:
        points = tuple((u(x), v(y)) for y, x in loop)
        if any(not math.isfinite(x) or not math.isfinite(y)
               or abs(x) > mapping.canvas_width_m / 2 or abs(y) > mapping.canvas_height_m / 2
               for x, y in points):
            raise ContractError("INVALID_INPUT", "contour point outside active canvas")
        unique = set(points[:-1])
        if len(unique) != len(points) - 1 or used.intersection(unique):
            raise ContractError("INVALID_INPUT", "contour collapses at requested numeric scale")
        used.update(unique)
        strokes.append(points)
    return RasterContours(mapping, tuple(strokes))
