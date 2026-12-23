# SPDX-License-Identifier: MIT
"""Complejo mínimo en ``Decimal`` para los cálculos de magnéticos y EMC (sin dependencias externas)."""

from __future__ import annotations

from decimal import Decimal

from academic_core.domain.circuits.math.trig import decimal_cos, decimal_sin, decimal_sqrt


class Z:
    __slots__ = ("r", "i")

    def __init__(self, r=0, i=0):
        self.r, self.i = Decimal(r), Decimal(i)

    @staticmethod
    def _c(o):
        return o if isinstance(o, Z) else Z(o)

    def __add__(s, o): o = Z._c(o); return Z(s.r + o.r, s.i + o.i)
    __radd__ = __add__
    def __sub__(s, o): o = Z._c(o); return Z(s.r - o.r, s.i - o.i)
    def __rsub__(s, o): return Z._c(o) - s
    def __neg__(s): return Z(-s.r, -s.i)
    def __mul__(s, o): o = Z._c(o); return Z(s.r * o.r - s.i * o.i, s.r * o.i + s.i * o.r)
    __rmul__ = __mul__

    def __truediv__(s, o):
        o = Z._c(o)
        d = o.r * o.r + o.i * o.i
        return Z((s.r * o.r + s.i * o.i) / d, (s.i * o.r - s.r * o.i) / d)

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
        return Z(m * decimal_cos(s.i), m * decimal_sin(s.i))

    def sqrt(s):
        m = s.abs()
        re = decimal_sqrt((m + s.r) / 2)
        im = decimal_sqrt((m - s.r) / 2)
        return Z(re, -im if s.i < 0 else im)


J = Z(0, 1)
