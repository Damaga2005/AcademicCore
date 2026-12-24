# SPDX-License-Identifier: MIT
"""Transformada y serie de Fourier de una señal escrita (``continuous_text``), en forma cerrada.

Un ``Spectrum`` son rayas (áreas de δ(f − f₀)) más una parte continua. Una ``Periodic`` es la señal repetida: un periodo a
trozos exactos, del que salen a_k para cualquier k, la potencia y la autocorrelación."""

from __future__ import annotations

import cmath
import math
from collections.abc import Sequence
from dataclasses import dataclass, field
from fractions import Fraction

from academic_core.domain.signals import piecewise_exponential as P
from academic_core.domain.signals.continuous_text import Band, Item, Wave
from academic_core.domain.signals.piecewise_exponential import INF, Bit, Bits, Real, fail

TAU = 2 * math.pi


# --------------------------------------------------------------------------- #
# Transformada
# --------------------------------------------------------------------------- #

def _shape(q: Band) -> Bits:
    """La transformada de una sinc, o de dos, como función de f a trozos."""
    turn = -1j * TAU * float(q.centre)
    c = q.c * cmath.exp(-turn * q.f0)                                 # e^(−j2π(f−f₀)·centro)
    if len(q.widths) == 1:
        half = float(q.widths[0]) / 2
        return (Bit(q.f0 - half, q.f0 + half, c / (2 * half), 0, turn),)
    big, small = sorted(map(float, q.widths), reverse=True)           # Π∗Π: un trapecio
    out, flat, k = (big + small) / 2, (big - small) / 2, c / (big * small)
    f0 = q.f0
    bits = [Bit(f0 - out, f0 - flat, k * (out - f0), 0, turn), Bit(f0 - out, f0 - flat, k, 1, turn), Bit(f0 + flat, f0 + out, k * (out + f0), 0, turn), Bit(f0 + flat, f0 + out, -k, 1, turn)]
    return tuple([*bits, Bit(f0 - flat, f0 + flat, k * small, 0, turn)] if flat else bits)


@dataclass(frozen=True)
class Spectrum:
    lines: tuple[tuple[float, complex], ...]                          # (f₀, área)
    bits: Bits = ()                                                   # lo que se integra
    edge: tuple[tuple[Bit, bool], ...] = ()                           # medias sinusoides: ½δ + 1/(j2π(f − f₀))
    deltas: tuple[tuple[Real, complex], ...] = ()
    shape: Bits = ()                                                  # lo que viene de las sinc, en f

    def at(self, f: float) -> complex:
        """La parte continua en f."""
        out = P.transform(self.bits, f) + P.value(self.shape, f) + sum(c * cmath.exp(-1j * TAU * f * float(t)) for t, c in self.deltas)
        for b, ahead in self.edge:
            gap = f - b.s.imag / TAU
            if abs(gap) < 1e-12:
                continue                                              # ahí está la raya; la parte continua es el valor principal
            base = float(b.lo if ahead else b.hi)
            out += (1 if ahead else -1) * b.c * cmath.exp(-1j * TAU * gap * base) / (1j * TAU * gap)
        return out

    @property
    def continuous(self) -> bool:
        return bool(self.bits or self.edge or self.deltas or self.shape)


def lasting(bits: Bits) -> tuple[Bits, Bits]:
    """(lo que dura siempre, el resto): ``3 + Π(t)`` es un 3 eterno más un pulso, aunque el pulso lo parta en tres trozos."""
    whole = []
    for b in bits:
        if b.lo == -INF and not b.m and not b.s.real and (b.hi == INF or any(q.hi == INF and not q.m and q.s == b.s and abs(q.c - b.c) <= 1e-12 * abs(b.c) for q in bits)):
            whole.append(Bit(-INF, INF, b.c, 0, b.s))
    return tuple(whole), P.gather((*bits, *P.scaled(tuple(whole), -1))) if whole else bits


def spectrum(w: Wave) -> Spectrum:
    lines: dict[float, complex] = {}
    bits, edge = [], []
    always, rest = lasting(w.bits)
    for b in (*always, *rest):
        damped = (b.hi != INF or b.s.real < 0) and (b.lo != -INF or b.s.real > 0)
        if damped:
            bits.append(b)
            continue
        if b.m or b.s.real:
            raise fail("La señal crece sin límite: no tiene transformada de Fourier")
        f0 = b.s.imag / TAU
        lines[f0] = lines.get(f0, 0j) + (b.c if b.forever else b.c / 2)
        if not b.forever:
            edge.append((b, b.hi == INF))
    size = max(map(abs, lines.values()), default=0.0)
    return Spectrum(tuple(sorted((f, c) for f, c in lines.items() if abs(c) > 1e-14 * size)), tuple(bits), tuple(edge), w.deltas, tuple(b for q in w.band for b in _shape(q)))


def kind(w: Wave) -> str:
    """energy, power (no se apaga), delta (lleva impulsos) o mixed (sinc con algo más: sin energía cerrada)."""
    if w.deltas:
        return "delta"
    if not P.fades(w.bits):
        return "power"
    return "mixed" if w.band and w.bits else "energy"


def energy(w: Wave) -> float:
    a = tuple(b for q in w.band for b in _shape(q)) if w.band else w.bits
    return P.inner(a, a).real


def power(w: Wave) -> float:
    """Potencia media de una señal que no se apaga: la media de lo que queda a cada lado."""
    total = 0.0
    for ahead in (True, False):
        side: dict[float, complex] = {}
        for b in w.bits:
            if (b.hi if ahead else -b.lo) == INF and not b.s.real:
                side[round(b.s.imag, 9)] = side.get(round(b.s.imag, 9), 0j) + b.c
        total += sum(abs(c) ** 2 for c in side.values()) / 2
    return total


def autocorrelation(w: Wave, tau: float) -> float:
    """``∫ x(t)·x(t+τ) dt`` de una señal de energía finita."""
    if w.band:                                                        # ∫ |X(f)|²·e^(j2πfτ) df
        a = tuple(b for q in w.band for b in _shape(q))
        return sum((P.integral(b, 1j * TAU * tau) for b in P.times(a, P.conjugate(a))), 0j).real
    return P.inner(P.moved(w.bits, -tau), w.bits).real


# --------------------------------------------------------------------------- #
# Periódicas
# --------------------------------------------------------------------------- #

@dataclass(frozen=True)
class Periodic:
    T: Real
    one: Bits                                                         # 0 ≤ t < T
    deltas: tuple[tuple[Real, complex], ...] = ()
    band: tuple[Band, ...] = ()
    _seen: dict[int, complex] = field(default_factory=dict, compare=False, repr=False)

    def coefficient(self, k: int) -> complex:
        """``a_k = (1/T)·∫_T x(t)·e^(−j2πkt/T) dt``."""
        if k not in self._seen:
            f, T = k / float(self.T), float(self.T)
            total = P.transform(self.one, f) + sum(c * cmath.exp(-1j * TAU * f * float(t)) for t, c in self.deltas) + sum(P.value(_shape(q), f) for q in self.band)
            self._seen[k] = total / T
        return self._seen[k]

    def at(self, t: float) -> float:
        t = t % float(self.T)
        out = P.value(self.one, t) + (P.value(self.one, float(self.T)) if t == 0 else 0)          # en el borde, la mitad de cada lado
        return (out + sum(self.coefficient(k) * cmath.exp(1j * TAU * k * t / float(self.T)) for k in self.reach())).real

    def reach(self) -> range:
        """Los armónicos que hay si la base es una sinc; vacío si no lo es."""
        if not self.band:
            return range(0)
        top = max(abs(q.f0) + float(sum(q.widths)) / 2 for q in self.band)
        most = math.floor(top * float(self.T) + 1e-9)
        if most > 5000:
            raise fail("La sinc tiene demasiados armónicos con ese periodo")
        return range(-most, most + 1)

    def power(self) -> float:
        """Media de x² en un periodo, integrada en el tiempo (con una sinc, por Parseval, que es una suma finita)."""
        if self.deltas:
            return INF
        if self.band:
            return sum(abs(self.coefficient(k)) ** 2 for k in self.reach())
        return P.inner(self.one, self.one).real / float(self.T)

    def correlation(self, tau: float) -> float:
        if self.band:
            return sum(abs(self.coefficient(k)) ** 2 * math.cos(TAU * k * tau / float(self.T)) for k in self.reach())
        return P.inner(P.wrapped(self.one, self.T, Fraction(tau) if isinstance(self.T, Fraction) else tau), self.one).real / float(self.T)

    def partial(self, K: int, t: float) -> float:
        """La suma de los armónicos hasta K."""
        return self.coefficient(0).real + 2 * sum((self.coefficient(k) * cmath.exp(1j * TAU * k * t / float(self.T))).real for k in range(1, K + 1))

    def within(self, K: int) -> float:
        """Potencia de los armónicos |k| ≤ K."""
        return abs(self.coefficient(0)) ** 2 + 2 * sum(abs(self.coefficient(k)) ** 2 for k in range(1, K + 1))


def own_period(w: Wave) -> Fraction | float | None:
    """El periodo de una suma de sinusoides que duran siempre. ``None`` si no lo es, o no hay periodo común."""
    if w.deltas or w.band or not w.bits or any(not b.forever or b.m or b.s.real for b in w.bits):
        return None
    tones = {abs(b.s.imag) for b in w.bits} - {0.0}
    if not tones:
        return None
    base = min(tones)
    ratios = [Fraction(v / base).limit_denominator(1000) for v in tones]
    if any(abs(float(r) * base - v) > 1e-9 * v for r, v in zip(ratios, tones, strict=True)):
        return None
    step = Fraction(math.gcd(*(r.numerator for r in ratios)), math.lcm(*(r.denominator for r in ratios)))
    T = TAU / (base * float(step))
    near = Fraction(T).limit_denominator(100_000)
    return near if near and abs(float(near) - T) < 1e-11 * T else T


def periodic(w: Wave, T: Real) -> Periodic:
    """``Σ_m x_b(t − mT)``. Lo que ya dura siempre tiene que repetirse cada T, y se toma tal cual."""
    if T <= 0:
        raise fail("El periodo tiene que ser positivo")
    whole, rest = lasting(w.bits)
    for b in whole:
        turns = b.s.imag * float(T) / TAU
        if b.m or b.s.real:
            raise fail("La señal base no se acaba: recórtala con Π, Λ o u")
        if abs(turns - round(turns)) > 1e-9 * max(1.0, abs(turns)):
            raise fail("La señal base lleva una sinusoide que dura siempre y no se repite cada T: recórtala con Π o cambia T")
    deltas: dict[Real, complex] = {}
    for t, c in w.deltas:
        deltas[t % T] = deltas.get(t % T, 0j) + c
    one = P.gather((*P.repeated(rest, T), *P.cut(whole, Fraction(0), T)))
    return Periodic(T, one, tuple(sorted(deltas.items())), w.band)


def symmetry(values: Sequence[tuple[float, float, float]]) -> tuple[bool, bool, bool]:
    """(par, impar, de media onda) a partir de ternas x(t), x(−t), x(t + T/2)."""
    size = max((abs(v) for row in values for v in row), default=0.0) or 1.0
    near = 1e-9 * size
    return all(abs(a - b) < near for a, b, _c in values), all(abs(a + b) < near for a, b, _c in values), all(abs(a + c) < near for a, _b, c in values)


# --------------------------------------------------------------------------- #
# Por la tabla: el mismo resultado a partir de cómo está escrita la señal
# --------------------------------------------------------------------------- #

def by_table(items: Sequence[Item], f: float) -> complex:
    """La parte continua de la transformada, sumando entradas de la tabla con sus desplazamientos."""
    from academic_core.domain.signals.continuous_text import sinc
    out = 0j
    for i in items:
        if i.win is None:
            continue
        name, *v = i.win
        g = f - i.s.imag / TAU
        a, b = float(v[0]), float(v[1]) if len(v) > 1 else 0.0
        if name == "rect":
            out += i.c * b * sinc(b * g) * cmath.exp(-1j * TAU * g * a)
        elif name == "delta":
            out += i.c * cmath.exp(-1j * TAU * g * a)
        elif name == "tri":
            out += i.c * b * sinc(b * g) ** 2 * cmath.exp(-1j * TAU * g * a)
        elif name == "u":
            p = 1j * TAU * g - i.s.real
            out += i.c * cmath.exp(-p * a) / p if p else 0
        elif name == "abs":
            out += i.c * 2 * a / (a * a + (TAU * g) ** 2) * cmath.exp(-1j * TAU * g * b)
        elif name == "sinc":
            out += i.c / a * (1.0 if abs(g) < a / 2 else 0.5 if abs(g) == a / 2 else 0.0) * cmath.exp(-1j * TAU * g * b)
        elif name == "sinc2":
            out += i.c / a * max(0.0, 1 - abs(g) / a) * cmath.exp(-1j * TAU * g * b)
    return out


def tabled(items: Sequence[Item] | None) -> bool:
    """¿Está cada sumando en la tabla? Un pulso con una exponencial real, no."""
    return items is not None and all(not i.s.real or i.win and i.win[0] == "u" and i.s.real < 0 for i in items)


__all__ = ["Periodic", "Spectrum", "autocorrelation", "by_table", "energy", "kind", "lasting", "own_period", "periodic", "power", "spectrum", "symmetry", "tabled"]
