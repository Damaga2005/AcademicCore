# SPDX-License-Identifier: MIT
"""Convolución en forma cerrada, por tramos, de señales a trozos ``n^m·a^n`` o ``t^m·e^(st)``.

Cada pareja de trozos se solapa entre ``max(A, n−D)`` y ``min(B, n−C)``: según cuál manda en cada extremo salen los tramos del
resultado. Dentro de cada uno la suma (o la integral) se hace con su primitiva ``q(k)·r^k`` (o ``q(τ)·e^(στ)``), con q un
polinomio. El resultado es otra señal a trozos de la misma clase."""

from __future__ import annotations

import cmath
import math
from fractions import Fraction

from academic_core.domain.signals import piecewise_exponential as P
from academic_core.domain.signals import piecewise_sequence as Q
from academic_core.domain.signals.piecewise_exponential import INF, Bit, fail
from academic_core.domain.signals.piecewise_sequence import Run

DIVERGES = "no converge: hacia algún lado ninguna de las dos señales se apaga lo bastante"


def _sum_primitive(p: int, r) -> list:
    """q con ``q(k+1)·r^(k+1) − q(k)·r^k = k^p·r^k``."""
    if r == 1:
        q = [Fraction(0)] * (p + 2)
        left = [Fraction(0)] * (p + 1)
        left[p] = Fraction(1)
        for i in range(p, -1, -1):                                    # q(k+1) − q(k): el término i lo da el i+1 de q
            q[i + 1] = left[i] / (i + 1)
            for j in range(i + 1):
                left[j] -= q[i + 1] * math.comb(i + 1, j)
        return q
    q = [Fraction(0)] * (p + 1)
    left = [Fraction(0)] * (p + 1)
    left[p] = Fraction(1)
    for i in range(p, -1, -1):
        q[i] = left[i] / (r - 1)
        for j in range(i):
            left[j] -= r * q[i] * math.comb(i, j)
    return q


def _area_primitive(p: int, s: complex) -> list:
    """q con ``d/dt [q(t)·e^(st)] = t^p·e^(st)``."""
    if not s:
        return [0.0] * (p + 1) + [1 / (p + 1)]
    q = [0j] * (p + 1)
    q[p] = 1 / s
    for i in range(p, 0, -1):
        q[i - 1] = -i * q[i] / s
    return q


def _shifted(q: list, by) -> list:
    """Coeficientes de ``q(n + by)``."""
    out = [0 * by] * len(q)
    for i, c in enumerate(q):
        for j in range(i + 1):
            out[j] = out[j] + c * math.comb(i, j) * by ** (i - j)
    return out


def convolve_runs(x: Q.Runs, h: Q.Runs) -> Q.Runs:
    """``Σ_k x[k]·h[n−k]``."""
    out: list[Run] = []
    for p in x:
        for q in h:
            A, B, C, D = p.lo, p.hi, q.lo, q.hi
            r = p.a / q.a
            same = r == 1 if isinstance(r, Fraction) else abs(r - 1) < 1e-13
            r, base = (Fraction(1), q.a) if same else (r, q.a)
            size = abs(r)
            marks = sorted({A + C, B + D - 1, *(m for m in (A + D - 1, B + C) if abs(m) != INF and not math.isnan(m) and A + C < m < B + D - 1)})
            for lo, hi in zip(marks, marks[1:], strict=False):
                if hi - lo < 1:
                    continue
                n = lo if lo != -INF else hi - 1 if hi != INF else 0
                fixed_low, fixed_top = n - D + 1 < A, n - C >= B
                low, top = A if fixed_low else -INF if D == INF else None, B if fixed_top else INF if C == -INF else None
                if low == -INF and size <= 1 + 1e-12 or top == INF and size >= 1 - 1e-12:
                    raise fail(f"La suma {DIVERGES}")
                for j in range(q.m + 1):                               # (n−k)^m = Σ C(m,j)·n^(m−j)·(−k)^j
                    front = p.c * q.c * math.comb(q.m, j) * (-1) ** j
                    prim = _sum_primitive(p.m + j, r)
                    for sign, end, move in ((1, top, 1 - C), (-1, low, 1 - D)):
                        if end is not None and abs(end) == INF:
                            continue
                        if end is not None:
                            k = int(end)
                            v = sum((c * k ** i for i, c in enumerate(prim)), Fraction(0)) * r ** k
                            out.append(Run(lo, hi, sign * front * v, q.m - j, base))
                            continue
                        by = int(move)                                 # el extremo es n + by: r^(n+by)·base^n = r^by·(a_x)^n
                        for i, c in enumerate(_shifted(prim, Fraction(by))):
                            if c:
                                out.append(Run(lo, hi, sign * front * c * r ** by, q.m - j + i, base if same else p.a))
    return Q.gather(out)


def correlate_runs(x: Q.Runs, y: Q.Runs) -> Q.Runs:
    """``Σ_k x[k]·y[k−n]``, con señales reales."""
    return convolve_runs(x, Q.flipped(y))


def convolve_bits(x: P.Bits, h: P.Bits) -> P.Bits:
    """``∫ x(τ)·h(t−τ) dτ``."""
    out: list[Bit] = []
    for p in x:
        for q in h:
            A, B, C, D = p.lo, p.hi, q.lo, q.hi
            s = p.s - q.s
            same = abs(s) <= 1e-12 * max(1.0, abs(p.s))
            s = 0j if same else s
            marks = sorted({A + C, B + D, *(m for m in (A + D, B + C) if abs(m) != INF and not math.isnan(m) and A + C < m < B + D)})
            for lo, hi in zip(marks, marks[1:], strict=False):
                t = (lo + hi) / 2 if abs(lo) != INF and abs(hi) != INF else lo + 1 if lo != -INF else hi - 1 if hi != INF else 0
                fixed_low, fixed_top = t - D <= A, t - C >= B
                low, top = A if fixed_low else -INF if D == INF else None, B if fixed_top else INF if C == -INF else None
                if low == -INF and s.real <= 1e-12 or top == INF and s.real >= -1e-12:
                    raise fail(f"La integral {DIVERGES}")
                for j in range(q.m + 1):
                    front = p.c * q.c * math.comb(q.m, j) * (-1) ** j
                    prim = _area_primitive(p.m + j, s)
                    for sign, end, move in ((1, top, C), (-1, low, D)):
                        if end is not None and abs(end) == INF:
                            continue
                        if end is not None:
                            k = float(end)
                            out.append(Bit(lo, hi, sign * front * sum(c * k ** i for i, c in enumerate(prim)) * cmath.exp(s * k), q.m - j, q.s))
                            continue
                        by = -float(move)
                        for i, c in enumerate(_shifted(prim, by)):
                            if c:
                                out.append(Bit(lo, hi, sign * front * c * cmath.exp(s * by), q.m - j + i, q.s if same else p.s))
    return _clean(P.gather(out))


def _clean(bits: P.Bits) -> P.Bits:
    """Fuera lo que en su tramo no pesa frente al resto: es redondeo de restas que deberían dar 0."""
    marks = [-INF, *P.edges(bits), INF]
    out: list[Bit] = []
    for lo, hi in zip(marks, marks[1:], strict=False):
        inside = [b for b in bits if b.lo <= lo and b.hi >= hi]
        if not inside:
            continue
        ends = [float(e) for e in (lo, hi) if abs(e) != INF] or [0.0]
        spot = [*ends, sum(ends) / len(ends)] + ([ends[0] + 1] if hi == INF else []) + ([ends[0] - 1] if lo == -INF else [])
        weigh = {b: max(abs(b.c) * abs(t) ** b.m * math.exp(min(600.0, b.s.real * t)) for t in spot) for b in inside}
        most = max(max(abs(b.c) for b in bits) * 1e-3, *weigh.values())
        out += [Bit(lo, hi, b.c, b.m, b.s) for b in inside if weigh[b] > 1e-13 * most]
    return P.gather(out)


def flipped_bits(bits: P.Bits) -> P.Bits:
    """``x(−t)``."""
    return tuple(Bit(-b.hi, -b.lo, b.c * (-1) ** b.m, b.m, -b.s) for b in bits)


def convolve_spikes(spikes, bits: P.Bits) -> P.Bits:
    """``Σ c·x(t − t₀)``."""
    return P.gather(b for t0, c in spikes for b in P.scaled(P.moved(bits, t0), c))


__all__ = ["convolve_bits", "convolve_runs", "convolve_spikes", "correlate_runs", "flipped_bits"]
