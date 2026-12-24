# SPDX-License-Identifier: MIT
"""Señales de tiempo continuo a trozos ``Σ c·t^m·e^(s·t)`` sobre intervalos, con sus integrales en forma cerrada.

La clase es cerrada para la suma, el producto, el desplazamiento y la repetición periódica, y dentro caben los pulsos, los
triángulos, las rampas, las exponenciales y las sinusoides recortadas. Por eso la transformada, la energía y la
autocorrelación salen sin muestrear. Los límites se guardan como fracciones cuando lo son: así dos trozos que se tocan
se tocan de verdad."""

from __future__ import annotations

import cmath
import math
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.signals.errors import SignalsError, SignalsStatus

Real = Fraction | float
INF = math.inf
#: trozos como mucho en una señal
MOST = 600


def fail(text: str) -> SignalsError:
    return SignalsError(SignalsStatus.INVALID, text)


@dataclass(frozen=True)
class Bit:
    """``c·t^m·e^(s·t)`` para ``lo < t < hi``; en los bordes, la mitad."""

    lo: Real
    hi: Real
    c: complex
    m: int = 0
    s: complex = 0j

    def at(self, t: float) -> complex:
        if t < self.lo or t > self.hi:
            return 0j
        half = 0.5 if t in (self.lo, self.hi) else 1.0
        return half * self.c * t ** self.m * cmath.exp(self.s * t)

    @property
    def forever(self) -> bool:
        return self.lo == -INF and self.hi == INF


Bits = tuple[Bit, ...]


def gather(bits) -> Bits:
    """Suma los que llevan el mismo ``t^m·e^(st)``, sin solapes, y quita los nulos."""
    groups: dict[tuple, list[Bit]] = {}
    for b in bits:
        if b.lo < b.hi:
            groups.setdefault((b.m, complex(round(b.s.real, 12), round(b.s.imag, 12)) if abs(b.s) < 1e3 else b.s), []).append(b)
    size = max((abs(b.c) for g in groups.values() for b in g), default=0.0)
    out: list[Bit] = []
    for g in groups.values():
        marks = sorted({e for b in g for e in (b.lo, b.hi)})
        last: Bit | None = None
        for lo, hi in zip(marks, marks[1:], strict=False):
            c = sum((b.c for b in g if b.lo <= lo and b.hi >= hi), 0j)
            if abs(c) <= 1e-15 * size:
                last = None
            elif last and last.c == c:                                # sigue igual: un solo trozo
                last = out[-1] = Bit(last.lo, hi, c, last.m, last.s)
            else:
                last = Bit(lo, hi, c, g[0].m, g[0].s)
                out.append(last)
    if len(out) > MOST:
        raise fail("La expresión tiene demasiados trozos")
    return tuple(out)


def times(a: Bits, b: Bits) -> Bits:
    if len(a) * len(b) > 40 * MOST:
        raise fail("La expresión tiene demasiados trozos")
    return gather(Bit(max(p.lo, q.lo), min(p.hi, q.hi), p.c * q.c, p.m + q.m, p.s + q.s) for p in a for q in b)


def scaled(a: Bits, k: complex) -> Bits:
    return tuple(Bit(b.lo, b.hi, b.c * k, b.m, b.s) for b in a) if k else ()


def conjugate(a: Bits) -> Bits:
    return tuple(Bit(b.lo, b.hi, b.c.conjugate(), b.m, b.s.conjugate()) for b in a)


def moved(a: Bits, by: Real) -> Bits:
    """``x(t − by)``."""
    out = []
    for b in a:
        c = b.c * cmath.exp(-b.s * float(by))
        for k in range(b.m + 1):
            out.append(Bit(b.lo + by, b.hi + by, c * math.comb(b.m, k) * (-float(by)) ** (b.m - k), k, b.s))
    return gather(out)


def cut(a: Bits, lo: Real, hi: Real) -> Bits:
    return tuple(Bit(max(b.lo, lo), min(b.hi, hi), b.c, b.m, b.s) for b in a if max(b.lo, lo) < min(b.hi, hi))


def value(a: Bits, t: float) -> complex:
    return sum((b.at(t) for b in a), 0j)


def edges(a: Bits) -> list[Real]:
    return sorted({e for b in a for e in (b.lo, b.hi) if abs(e) != INF})


def regions(a: Bits) -> list[tuple[Real, Real, list[complex]]]:
    """Coeficientes del polinomio en cada tramo, para señales sin exponenciales."""
    if any(b.s for b in a):
        raise fail("Ahí solo puede ir una recta en t, o su valor absoluto")
    marks = [-INF, *edges(a), INF]
    out = []
    for lo, hi in zip(marks, marks[1:], strict=False):
        p = [0j] * (max((b.m for b in a), default=0) + 1)
        for b in a:
            if b.lo <= lo and b.hi >= hi:
                p[b.m] += b.c
        out.append((lo, hi, p))
    return out


# --------------------------------------------------------------------------- #
# Integrales
# --------------------------------------------------------------------------- #

def _from_zero(k: int, p: complex, L: float) -> complex:
    """``∫₀ᴸ uᵏ·e^(p·u) du``."""
    z = p * L
    if abs(z) < 4 + k:
        total, term = 0j, 1 + 0j
        for i in range(200):
            add = term / (i + k + 1)
            total += add
            if abs(add) <= 1e-18 * abs(total) and i > abs(z):
                break
            term *= z / (i + 1)
        return total * L ** (k + 1)
    end = cmath.exp(z)
    out = (end - 1) / p
    for i in range(1, k + 1):
        out = (L ** i * end - i * out) / p
    return out


def integral(b: Bit, spin: complex = 0j) -> complex:
    """``∫ bit(t)·e^(spin·t) dt``. Falla si no converge."""
    p = b.s + spin
    if b.hi == INF or b.lo == -INF:
        ahead = b.hi == INF
        if b.lo == -INF and ahead or (p.real >= 0 if ahead else p.real <= 0):
            raise fail("La integral no converge")
        base = float(b.lo if ahead else b.hi)
        total = 0j
        for k in range(b.m + 1):                                     # ∫₀^∞ uᵏ e^(pu) du = k!/(−p)^(k+1); hacia atrás, con u → −u
            piece = math.factorial(k) / (-p) ** (k + 1) if ahead else (-1) ** k * math.factorial(k) / p ** (k + 1)
            total += math.comb(b.m, k) * base ** (b.m - k) * piece
        return b.c * cmath.exp(p * base) * total
    base, L = float(b.lo), float(b.hi - b.lo)
    if (p * L).real > 0:                                              # desde el extremo grande, para no desbordar ni cancelar
        base, L = float(b.hi), -L
        return -b.c * cmath.exp(p * base) * sum(math.comb(b.m, k) * base ** (b.m - k) * _from_zero(k, p, L) for k in range(b.m + 1))
    return b.c * cmath.exp(p * base) * sum(math.comb(b.m, k) * base ** (b.m - k) * _from_zero(k, p, L) for k in range(b.m + 1))


def inner(a: Bits, b: Bits) -> complex:
    """``∫ a(t)·b*(t) dt``."""
    return sum((integral(q) for q in times(a, conjugate(b))), 0j)


def transform(a: Bits, f: float) -> complex:
    return sum((integral(b, -2j * math.pi * f) for b in a), 0j)


def fades(a: Bits) -> bool:
    """¿Se apaga en los dos sentidos? (energía finita)"""
    return all((b.hi != INF or b.s.real < 0) and (b.lo != -INF or b.s.real > 0) for b in a)


# --------------------------------------------------------------------------- #
# Repetición periódica
# --------------------------------------------------------------------------- #

def _moments(q: complex, first: int, most: int) -> list[complex]:
    """``Σ_{i ≥ first} iᵏ·qⁱ`` para k = 0…most, con |q| < 1."""
    out = [0j] * (most + 1)
    out[0] = q ** first / (1 - q)
    if most:
        steps = math.log(1e-22) / math.log(abs(q)) if q else 1
        if steps > 200_000:
            raise fail("La señal se apaga demasiado despacio para repetirla cada T")
        power = q ** first
        for i in range(first, first + int(steps * (1 + most)) + 40):
            for k in range(1, most + 1):
                out[k] += i ** k * power
            power *= q
    return out


def repeated(a: Bits, T: Real) -> Bits:
    """``Σ_m x(t − mT)`` en ``0 ≤ t < T``."""
    out: list[Bit] = []
    for b in a:
        if b.forever:
            raise fail("La señal base no se acaba: repetirla cada T no converge")
        ahead, back = b.hi == INF, b.lo == -INF
        if ahead or back:
            q = cmath.exp(b.s * float(T)) if ahead else cmath.exp(-b.s * float(T))
            if abs(q) >= 1:
                raise fail("La señal base no se apaga: repetirla cada T no converge")
            edge = b.lo if ahead else b.hi
            turn = math.floor(edge / T)                               # el borde cae en t = edge − turn·T
            split = edge - turn * T
            # para t en la parte que alcanza el periodo ``turn``, y el resto desde el siguiente
            for lo, hi, first in (((split, T, turn), (0, split, turn + 1)) if ahead else ((0, split, turn), (split, T, turn - 1))):
                if not lo < hi:
                    continue
                m = _moments(q, 0, b.m)                                # t + (first ± i)·T
                start = float(first * T)
                step = float(T) if ahead else -float(T)
                front = b.c * cmath.exp(b.s * start)
                for k in range(b.m + 1):                               # (t + start + i·step)^m, por el binomio dos veces
                    rest = b.m - k
                    total = sum(math.comb(rest, j) * start ** (rest - j) * step ** j * m[j] for j in range(rest + 1))
                    out.append(Bit(lo, hi, front * math.comb(b.m, k) * total, k, b.s))
            continue
        first, last = math.floor(b.lo / T), math.ceil(b.hi / T) - 1
        if last - first > 4 * MOST:
            raise fail("La señal base dura demasiados periodos")
        for turn in range(first, last + 1):
            out += cut(moved((b,), -turn * T), 0, T)
    return gather(out)


def wrapped(one: Bits, T: Real, by: Real) -> Bits:
    """``x(t + by)`` en ``0 ≤ t < T``, si ``one`` es un periodo de x."""
    by = by % T
    return gather([*cut(moved(one, -by), 0, T), *cut(moved(one, T - by), 0, T)])


__all__ = ["INF", "Bit", "Bits", "Real", "conjugate", "cut", "edges", "fades", "fail", "gather", "inner", "integral", "moved", "regions", "repeated", "scaled", "times", "transform", "value", "wrapped"]
