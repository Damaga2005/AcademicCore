# SPDX-License-Identifier: MIT
"""El lugar de las raíces para dibujarlo: cada punto se busca desde el anterior, así que las ramas salen ya seguidas.

``plots.sample_locus`` halla las raíces de cada ganancia desde cero, con 50 cifras; con un polo doble tarda segundos.
Aquí bastan 20 cifras. Lo que no converge se le pide a ``locus_point``."""

from __future__ import annotations

from decimal import Decimal, localcontext

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.control.locus import locus_point
from academic_core.domain.circuits.control.tf import TransferFunctionTF

PREC = 20
_CLOSE = Decimal("1e-11")
_KICK = Decimal("1e-6")
Point = tuple[Decimal, Decimal]


def _roots_from(coeffs: list[Decimal], start: list[Point]) -> list[Point] | None:
    """Weierstrass (Durand-Kerner) sobre un polinomio mónico, desde ``start``."""
    now = list(start)
    for _ in range(80):
        worst = Decimal(0)
        for i, (x, y) in enumerate(now):
            a, b = coeffs[0], Decimal(0)
            for c in coeffs[1:]:
                a, b = a * x - b * y + c, a * y + b * x
            p, q = Decimal(1), Decimal(0)
            for j, (u, v) in enumerate(now):
                if j != i:
                    du, dv = x - u, y - v
                    p, q = p * du - q * dv, p * dv + q * du
            size = p * p + q * q
            if not size:
                return None
            du, dv = (a * p + b * q) / size, (b * p - a * q) / size
            now[i] = (x - du, y - dv)
            worst = max(worst, (abs(du) + abs(dv)) / (1 + abs(x) + abs(y)))
        if worst < _CLOSE:
            return now
    return None


def _follow(old: list[Point], new: list[Point]) -> list[Point]:
    pairs = sorted(((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2, i, j) for i, a in enumerate(old) for j, b in enumerate(new))
    out: dict[int, Point] = {}
    used: set[int] = set()
    for _d, i, j in pairs:
        if i not in out and j not in used:
            out[i] = new[j]
            used.add(j)
    return [out[i] for i in range(len(old))]


def track(loop: TransferFunctionTF, points: int = 160, decades: int = 3) -> tuple[tuple[Point, ...], ...]:
    """Las ramas de ``den + k·num = 0`` con ``k`` de 10^−decades a 10^decades, en progresión geométrica."""
    def exact(k: Decimal) -> list[Point]:
        found = locus_point(loop, k)
        if not found.ok:
            raise ControlError(ControlStatus.NUMERIC_ERROR, "las raíces no cumplen la ecuación del lazo")
        return [(+z.re, +z.im) for z in found.poles]
    n = loop.den.degree
    with localcontext() as ctx:
        ctx.prec = PREC
        num = [Decimal(0)] * (n + 1 - len(loop.num.coeffs)) + [+c for c in loop.num.coeffs]
        den = [+c for c in loop.den.coeffs]
        ratio = Decimal(10) ** (Decimal(2 * decades) / (points - 1))
        k = Decimal(10) ** -decades
        now = exact(k)
        out = [now]
        for _ in range(points - 1):
            k *= ratio
            lead = den[0] + k * num[0]
            if abs(lead) <= _CLOSE * abs(den[0]):
                raise ControlError(ControlStatus.SINGULAR, "una raíz se va al infinito con esa ganancia")
            coeffs = [(d + k * m) / lead for d, m in zip(den, num, strict=True)]
            # el empujón saca del eje real a las que tienen que separarse de él
            start = [(x, y + (_KICK if i % 2 else -_KICK) * (1 + abs(x) + abs(y)) * (i + 1)) for i, (x, y) in enumerate(now)]
            found = _roots_from(coeffs, start)
            now = _follow(now, found if found else exact(k))
            out.append(now)
    return tuple(tuple(step[i] for step in out) for i in range(n))


__all__ = ["track"]
