"""Original geometric single-line lettering; no imported font outlines."""
from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache
import math
from types import MappingProxyType

from mr_robot_interfaces import ContractError

from .mapping import _positive_dimension

LETTERING_VERSION = "geometric-lettering-0.1.0"
MAX_TEXT_CHARACTERS = 4096
MAX_TEXT_LINES = 128
# Original 4-by-6 integer glyph cell, y increases down. Each tuple is one
# uninterrupted pen-down polyline, with no implicit connections between paths.
# Punctuation dots are intentional short line segments, not point-only marks.
_GLYPHS = MappingProxyType({
    "A": (((0, 6), (2, 0), (4, 6)), ((1, 3), (3, 3))),
    "B": (((0, 6), (0, 0), (3, 0), (4, 1), (4, 2), (3, 3), (0, 3)),
          ((3, 3), (4, 4), (4, 5), (3, 6), (0, 6))),
    "C": (((4, 0), (1, 0), (0, 1), (0, 5), (1, 6), (4, 6)),),
    "D": (((0, 6), (0, 0), (2, 0), (4, 2), (4, 4), (2, 6), (0, 6)),),
    "E": (((4, 0), (0, 0), (0, 6), (4, 6)), ((0, 3), (3, 3))),
    "F": (((0, 6), (0, 0), (4, 0)), ((0, 3), (3, 3))),
    "G": (((4, 0), (1, 0), (0, 1), (0, 5), (1, 6), (4, 6), (4, 3), (2, 3)),),
    "H": (((0, 0), (0, 6)), ((0, 3), (4, 3)), ((4, 0), (4, 6))),
    "I": (((0, 0), (4, 0)), ((2, 0), (2, 6)), ((0, 6), (4, 6))),
    "J": (((0, 0), (4, 0), (4, 5), (3, 6), (1, 6), (0, 5), (0, 4)),),
    "K": (((0, 0), (0, 6)), ((4, 0), (0, 3), (4, 6))),
    "L": (((0, 0), (0, 6), (4, 6)),),
    "M": (((0, 6), (0, 0), (2, 3), (4, 0), (4, 6)),),
    "N": (((0, 6), (0, 0), (4, 6), (4, 0)),),
    "O": (((1, 0), (3, 0), (4, 1), (4, 5), (3, 6), (1, 6), (0, 5), (0, 1), (1, 0)),),
    "P": (((0, 6), (0, 0), (3, 0), (4, 1), (4, 2), (3, 3), (0, 3)),),
    "Q": (((1, 0), (3, 0), (4, 1), (4, 5), (3, 6), (1, 6), (0, 5), (0, 1), (1, 0)),
          ((2, 4), (4, 6))),
    "R": (((0, 6), (0, 0), (3, 0), (4, 1), (4, 2), (3, 3), (0, 3)), ((2, 3), (4, 6))),
    "S": (((4, 0), (1, 0), (0, 1), (0, 2), (1, 3), (3, 3), (4, 4), (4, 5), (3, 6), (0, 6)),),
    "T": (((0, 0), (4, 0)), ((2, 0), (2, 6))),
    "U": (((0, 0), (0, 5), (1, 6), (3, 6), (4, 5), (4, 0)),),
    "V": (((0, 0), (2, 6), (4, 0)),),
    "W": (((0, 0), (1, 6), (2, 3), (3, 6), (4, 0)),),
    "X": (((0, 0), (4, 6)), ((4, 0), (0, 6))),
    "Y": (((0, 0), (2, 3), (4, 0)), ((2, 3), (2, 6))),
    "Z": (((0, 0), (4, 0), (0, 6), (4, 6)),),
    "0": (((1, 0), (3, 0), (4, 1), (4, 5), (3, 6), (1, 6), (0, 5), (0, 1), (1, 0)),
          ((0, 5), (4, 1))),
    "1": (((0, 2), (2, 0), (2, 6)), ((0, 6), (4, 6))),
    "2": (((0, 1), (1, 0), (3, 0), (4, 1), (4, 2), (0, 6), (4, 6)),),
    "3": (((0, 0), (3, 0), (4, 1), (4, 2), (3, 3), (1, 3)),
          ((3, 3), (4, 4), (4, 5), (3, 6), (0, 6))),
    "4": (((3, 0), (0, 4), (4, 4)), ((3, 0), (3, 6))),
    "5": (((4, 0), (0, 0), (0, 3), (3, 3), (4, 4), (4, 5), (3, 6), (0, 6)),),
    "6": (((4, 0), (1, 0), (0, 1), (0, 5), (1, 6), (3, 6), (4, 5), (4, 4),
           (3, 3), (0, 3)),),
    "7": (((0, 0), (4, 0), (1, 6)),),
    "8": (((1, 3), (0, 2), (0, 1), (1, 0), (3, 0), (4, 1), (4, 2), (3, 3),
           (1, 3), (0, 4), (0, 5), (1, 6), (3, 6), (4, 5), (4, 4), (3, 3)),),
    "9": (((4, 3), (1, 3), (0, 2), (0, 1), (1, 0), (3, 0), (4, 1), (4, 5),
           (3, 6), (0, 6)),),
    ".": (((2, 5), (2, 6)),),
    ",": (((3, 5), (2, 6)),),
    "!": (((2, 0), (2, 4)), ((2, 5), (2, 6))),
    "?": (((0, 1), (1, 0), (3, 0), (4, 1), (4, 2), (2, 3), (2, 4)), ((2, 5), (2, 6))),
    "-": (((0, 3), (4, 3)),),
    ":": (((2, 1), (2, 2)), ((2, 4), (2, 5))),
    "'": (((3, 0), (2, 1)),),
})
SUPPORTED_CHARACTERS = "".join(_GLYPHS) + " \n"


@dataclass(frozen=True)
class LetteringStrokes:
    """Ordered pen-down paths in centered canvas metres, not a wire record."""

    canvas_width_m: float
    canvas_height_m: float
    strokes: tuple[tuple[tuple[float, float], ...], ...]
    planner_version: str = LETTERING_VERSION


def plan_lettering(text: str, canvas_width_m: float, canvas_height_m: float) -> LetteringStrokes:
    """Fit exact ASCII text into the canvas, preserving explicit spaces/newlines.

    Cell width 4, height 6, advance 6, line advance 9, in dimensionless units.
    Fit the nominal text block (including whitespace), center every line, and
    invert its down-positive y into canvas +v. No wrapping or case conversion.
    """
    if type(text) is not str or not 1 <= len(text) <= MAX_TEXT_CHARACTERS:
        raise ContractError("INVALID_INPUT", "expected nonempty text within local character limit")
    if any(char not in SUPPORTED_CHARACTERS for char in text):
        raise ContractError("INVALID_INPUT", "unsupported lettering character")
    lines = text.split("\n")
    if len(lines) > MAX_TEXT_LINES or not any(char in _GLYPHS for char in text):
        raise ContractError("INVALID_INPUT", "blank text or local line limit exceeded")
    width = _positive_dimension(canvas_width_m, "canvas_width_m")
    height = _positive_dimension(canvas_height_m, "canvas_height_m")
    block_width = 6 * max(map(len, lines)) - 2
    block_height = 9 * len(lines) - 3
    scale = min(Fraction(width) / block_width, Fraction(height) / block_height)
    # Doubled centered coordinates allow exact half-cell offsets.
    used: dict[tuple[float, float], tuple[int, int]] = {}

    @lru_cache(maxsize=4096)
    def point(x2: int, y2: int) -> tuple[float, float]:
        uv = (float(scale * x2 / 2), float(scale * y2 / 2))
        u, v = uv
        if not math.isfinite(u) or not math.isfinite(v) or abs(u) > width / 2 or abs(v) > height / 2:
            raise ContractError("INVALID_INPUT", "lettering point outside active canvas")
        if used.setdefault(uv, (x2, y2)) != (x2, y2):
            raise ContractError("INVALID_INPUT", "lettering collapses at requested numeric scale")
        return uv

    strokes = []
    for row, line in enumerate(lines):
        line_width = 6 * len(line) - 2
        for col, char in enumerate(line):
            if char == " ":
                continue
            paths = _GLYPHS[char]
            if not paths:
                raise ContractError("INTERNAL", "missing internal glyph geometry")
            for path in paths:
                if (len(path) < 2 or any(a == b for a, b in zip(path, path[1:]))
                        or any(not (0 <= x <= 4 and 0 <= y <= 6) for x, y in path)):
                    raise ContractError("INTERNAL", "invalid internal glyph geometry")
                points = tuple(point(2 * (6 * col + x) - line_width,
                                     block_height - 2 * (9 * row + y)) for x, y in path)
                if any(a == b for a, b in zip(points, points[1:])):
                    raise ContractError("INVALID_INPUT", "collapsed lettering segment")
                strokes.append(points)
    if not strokes:
        raise ContractError("INTERNAL", "no strokes generated for drawable text")
    return LetteringStrokes(width, height, tuple(strokes))
