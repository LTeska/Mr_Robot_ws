"""Exact-rational interval reference FK for COL-DEC-002/003 review.

This is a real-arithmetic reference of the eight-coordinate affine path using
stored fixed matrices and ideal trigonometry for changing revolute joints.
It does not certify platform libm or rounded FK placements. Constant revolute
matrices use their actual stored construction. Outward dyadic enclosure is
arithmetic bookkeeping, never a permitted geometric residual.
"""
from dataclasses import dataclass
from fractions import Fraction as F
from math import factorial

from .transforms import IDENTITY, ZERO, cross, rotation

GRID = 2**80


@dataclass(frozen=True)
class Interval:
    lo: F
    hi: F

    @classmethod
    def point(cls, value):
        return cls(F(value), F(value))

    @classmethod
    def hull(cls, a, b):
        return cls(min(F(a), F(b)), max(F(a), F(b)))

    @classmethod
    def outward(cls, lo, hi):
        # Preserve exact constants; only widen non-singleton arithmetic.
        if lo == hi:
            return cls.point(lo)
        return cls(F(lo*GRID//1, GRID), -F((-hi*GRID)//1, GRID))

    def __add__(self, other):
        return Interval.outward(self.lo+other.lo, self.hi+other.hi)

    def __neg__(self):
        return Interval(-self.hi, -self.lo)

    def __sub__(self, other):
        return self+-other

    def __mul__(self, other):
        products = (self.lo*other.lo, self.lo*other.hi, self.hi*other.lo, self.hi*other.hi)
        return Interval.outward(min(products), max(products))

    def square(self):
        return Interval.outward(F(0) if self.lo <= 0 <= self.hi else
                                min(self.lo**2, self.hi**2), max(self.lo**2, self.hi**2))

    @property
    def bounds(self):
        return self.lo, self.hi


@dataclass(frozen=True)
class Jet:
    value: Interval
    rate: Interval

    @classmethod
    def constant(cls, value):
        return cls(Interval.point(value), Interval.point(0))

    def __add__(self, other):
        return Jet(self.value+other.value, self.rate+other.rate)

    def __neg__(self):
        return Jet(-self.value, -self.rate)

    def __sub__(self, other):
        return self+-other

    def __mul__(self, other):
        return Jet(self.value*other.value, self.rate*other.value+self.value*other.rate)


def trig_bounds(x):
    """Taylor at the rational midpoint plus unit Lipschitz enclosure.

    The degree-35 sine / degree-34 cosine remainders use the next
    derivative bounded by one on the entire real line. No libm values
    are used to bound a varying angle. Grid rounding is outward.
    """
    mid = (x.lo+x.hi)/2
    rad = (x.hi-x.lo)/2
    sine = sum(((-1)**k*mid**(2*k+1)/factorial(2*k+1) for k in range(18)), F(0))
    cosine = sum(((-1)**k*mid**(2*k)/factorial(2*k) for k in range(18)), F(0))
    se = abs(mid)**36/factorial(36)+rad
    ce = abs(mid)**35/factorial(35)+rad
    return (Interval.outward(max(F(-1), sine-se), min(F(1), sine+se)),
            Interval.outward(max(F(-1), cosine-ce), min(F(1), cosine+ce)))


def _v(values):
    return tuple(Jet.constant(x) for x in values)


def _matrix(rows):
    return tuple(_v(row) for row in rows)


def _dot(a, b):
    return sum((x*y for x, y in zip(a, b)), Jet.constant(0))


def _mv(a, b):
    return tuple(_dot(row, b) for row in a)


def _compose(a, b):
    p, r = a
    q, s = b
    return (tuple(x+y for x, y in zip(p, _mv(r, q))),
            tuple(tuple(_dot(row, col) for col in zip(*s)) for row in r))


def _rotation(axis, q, start, end):
    if start == end:
        return _matrix(rotation(axis, start))
    sine, cosine = trig_bounds(q.value)
    s, c = Jet(sine, cosine*q.rate), Jet(cosine, -sine*q.rate)
    one = Jet.constant(1)
    # Rodrigues using exact stored axis coefficients.
    columns = []
    for e in IDENTITY:
        ae = sum(F(a)*F(b) for a, b in zip(axis, e))
        columns.append(tuple(Jet.constant(x)*c+Jet.constant(y)*s+
                             Jet.constant(F(z)*ae)*(one-c)
                             for x, y, z in zip(e, cross(axis, e), axis)))
    return tuple(zip(*columns))


def reference_frames(scene, start, end, lo=F(0), hi=F(1)):
    """Value and d/dt interval jets for every affine path coordinate/frame."""
    if not 0 <= lo <= hi <= 1:
        raise ValueError('invalid reference interval')
    coordinates = tuple(Jet(Interval.hull(F(a)+(F(b)-F(a))*lo,
                                          F(a)+(F(b)-F(a))*hi),
                            Interval.point(F(b)-F(a))) for a, b in zip(start, end))
    frames = {'world': (_v(ZERO), _matrix(IDENTITY))}
    idx = 0
    for e in scene.mechanical.model.edges:
        zero = _compose(frames[e.parent], (_v(e.origin.p), _matrix(e.origin.r)))
        if e.kind == 'fixed':
            frames[e.child] = zero
        else:
            q = coordinates[idx]
            if e.kind == 'prismatic':
                motion = (tuple(Jet.constant(x)*q for x in e.axis), _matrix(IDENTITY))
            elif e.kind == 'revolute':
                motion = (_v(ZERO), _rotation(e.axis, q, start[idx], end[idx]))
            else:
                raise ValueError('unsupported reference joint')
            frames[e.child] = _compose(zero, motion)
            idx += 1
    if idx != 7:
        raise ValueError('unsupported coordinate register')
    slider = tuple(Jet.constant(a)+Jet.constant(b)*coordinates[7]
                   for a, b in zip(scene.unloaded_slider, scene.slider_axis))
    frames['pen_slider'] = _compose(frames['attachment_face'], (slider, _matrix(IDENTITY)))
    frames['actual_tcp'] = _compose(frames['pen_slider'], (_v(scene.apex_in_slider), _matrix(IDENTITY)))
    return frames


def project_reference(row, origin, point, offset=F(0)):
    """Project jets into an exact stored-frame dual basis."""
    return _dot(_v(row), tuple(x-Jet.constant(y) for x, y in zip(point, origin)))+Jet.constant(offset)
