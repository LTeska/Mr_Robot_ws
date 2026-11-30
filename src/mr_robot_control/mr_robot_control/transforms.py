"""Independent active rigid transforms, SI; no simulation state."""
from dataclasses import dataclass
from math import cos, isfinite, sin
from typing import Sequence

Vec = tuple[float, float, float]
Mat = tuple[Vec, Vec, Vec]
ZERO = (0., 0., 0.)
IDENTITY = ((1., 0., 0.), (0., 1., 0.), (0., 0., 1.))


def real(x: float) -> float:
    if isinstance(x, bool) or not isinstance(x, (float, int)):
        raise ValueError('expected finite real number')
    try:
        value = float(x)
    except OverflowError as exc:
        raise ValueError('expected finite real number') from exc
    if not isfinite(value):
        raise ValueError('expected finite real number')
    return value


def vec(x: Sequence[float]) -> Vec:
    if len(x) != 3:
        raise ValueError('expected three components')
    return tuple(real(a) for a in x)


def add(a: Vec, b: Vec) -> Vec:
    return tuple(x+y for x, y in zip(a, b))


def sub(a: Vec, b: Vec) -> Vec:
    return tuple(x-y for x, y in zip(a, b))


def scale(a: Vec, k: float) -> Vec:
    return tuple(x*k for x in a)


def dot(a: Vec, b: Vec) -> float:
    return sum(x*y for x, y in zip(a, b))


def cross(a: Vec, b: Vec) -> Vec:
    x, y, z = a
    u, v, w = b
    return (y*w-z*v, z*u-x*w, x*v-y*u)


def transpose(a: Mat) -> Mat:
    return tuple(zip(*a))


def mv(a: Mat, b: Vec) -> Vec:
    return tuple(dot(row, b) for row in a)


def mm(a: Mat, b: Mat) -> Mat:
    return tuple(tuple(dot(row, col) for col in transpose(b)) for row in a)


def rotation(axis: Vec, angle: float) -> Mat:
    # Apply Rodrigues to each basis vector, then assemble columns.
    c, s = cos(angle), sin(angle)
    return transpose(tuple(add(add(scale(e, c), scale(cross(axis, e), s)),
                               scale(axis, dot(axis, e)*(1-c))) for e in IDENTITY))


@dataclass(frozen=True)
class Pose:
    """Active child-to-parent transform; position in metres, rotation row-major."""
    p: Vec = ZERO
    r: Mat = IDENTITY

    def __post_init__(self) -> None:
        p = vec(self.p)
        if len(self.r) != 3:
            raise ValueError('expected 3x3 rotation')
        r = tuple(vec(row) for row in self.r)
        if max(abs(a-b) for row, ref in zip(mm(r, transpose(r)), IDENTITY)
               for a, b in zip(row, ref)) > 1e-12 or abs(dot(r[0], cross(r[1], r[2]))-1) > 1e-12:
            raise ValueError('rotation must be proper orthonormal')
        object.__setattr__(self, 'p', p)
        object.__setattr__(self, 'r', r)

    def __matmul__(self, other: 'Pose') -> 'Pose':
        return Pose(add(self.p, mv(self.r, other.p)), mm(self.r, other.r))

    def inverse(self) -> 'Pose':
        r = transpose(self.r)
        return Pose(scale(mv(r, self.p), -1), r)
