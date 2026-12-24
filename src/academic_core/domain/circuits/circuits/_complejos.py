# SPDX-License-Identifier: MIT
"""Complejo mínimo en ``Decimal`` para los cálculos de magnéticos y EMC (sin dependencias externas)."""

from __future__ import annotations

from decimal import Decimal

from academic_core.domain.circuits.math.trig import decimal_sincos, decimal_sqrt

_ZERO_D = Decimal(0)


def _mkz(r: Decimal, i: Decimal) -> "Z":
    z = object.__new__(Z)
    z.r = r
    z.i = i
    return z


class Z:
    __slots__ = ("r", "i")

    def __init__(self, r=0, i=0):
        self.r = r if type(r) is Decimal else Decimal(r)
        self.i = i if type(i) is Decimal else Decimal(i)

    @staticmethod
    def _c(o):
        return o if type(o) is Z else Z(o)

    def __add__(s, o):
        if type(o) is Z:
            return _mkz(s.r + o.r, s.i + o.i)
        if type(o) is Decimal:
            return _mkz(s.r + o, s.i)
        o = Z._c(o)
        return _mkz(s.r + o.r, s.i + o.i)

    __radd__ = __add__

    def __sub__(s, o):
        if type(o) is Z:
            return _mkz(s.r - o.r, s.i - o.i)
        if type(o) is Decimal:
            return _mkz(s.r - o, s.i)
        o = Z._c(o)
        return _mkz(s.r - o.r, s.i - o.i)

    def __rsub__(s, o):
        if type(o) is Decimal:
            return _mkz(o - s.r, -s.i)
        return Z._c(o) - s

    def __neg__(s):
        return _mkz(-s.r, -s.i)

    def __mul__(s, o):
        if type(o) is Z:
            return _mkz(s.r * o.r - s.i * o.i, s.r * o.i + s.i * o.r)
        if type(o) is Decimal:
            return _mkz(s.r * o, s.i * o)
        o = Z._c(o)
        return _mkz(s.r * o.r - s.i * o.i, s.r * o.i + s.i * o.r)

    __rmul__ = __mul__

    def __truediv__(s, o):
        if type(o) is Decimal:
            return _mkz(s.r / o, s.i / o)
        o = Z._c(o)
        d = o.r * o.r + o.i * o.i
        return _mkz((s.r * o.r + s.i * o.i) / d, (s.i * o.r - s.r * o.i) / d)

    def __rtruediv__(s, o): return Z._c(o) / s
    def __str__(s): return format(s, ".6g")
    def __repr__(s): return format(s, ".6g")

    def __format__(s, forma):
        """``a + jb``, cada parte con el formato que se pida (``.6g`` si no se pide). Un cero es «0», no «0e-47»."""
        forma = forma or ".6g"
        re, im = (x or type(x)(0) for x in (s.r, abs(s.i)))
        return f"{format(re, forma)} {'-' if s.i < 0 else '+'} j{format(im, forma)}"

    def mod2(s): return s.r * s.r + s.i * s.i
    def abs(s): return decimal_sqrt(s.mod2())

    def exp(s):
        m = s.r.exp()
        si, ci = decimal_sincos(s.i)
        return _mkz(m * ci, m * si)

    def sqrt(s):
        m = s.abs()
        re = decimal_sqrt((m + s.r) / 2)
        im = decimal_sqrt((m - s.r) / 2)
        return _mkz(re, -im if s.i < 0 else im)


J = Z(_ZERO_D, Decimal(1))
