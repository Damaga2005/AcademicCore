# SPDX-License-Identifier: MIT
"""Lo que se pregunta de un sistema discreto a partir de su H(z) exacta: polos y ceros con su multiplicidad, h[n] en forma
cerrada, Σ|h[n]| acotada, extremos de |H(F)|, retardo de grupo y régimen permanente.

Los retardos largos se tratan por su paso: 1 − 0,8·z⁻⁵⁰ es de primer orden en z⁻⁵⁰, y sus 50 polos salen de uno."""

from __future__ import annotations

import cmath
import math
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.signals import rational_z as R
from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.system_text import Rational, rational

#: más cerca que esto de la circunferencia unidad se da por encima de ella (las raíces se afinan a precisión de máquina)
_EDGE = 1e-11
#: grado máximo, ya comprimido, del que se buscan raíces
MOST_ROOTS = 200


@dataclass(frozen=True)
class RootGroup:
    """``gap`` raíces de z^gap = ``power``, cada una ``times`` veces. Con gap = 1 es una sola."""

    power: complex
    gap: int
    times: int

    @property
    def radius(self) -> float:
        return abs(self.power) ** (1 / self.gap)

    @property
    def angle(self) -> float:
        return cmath.phase(self.power) / self.gap

    @property
    def side(self) -> int:
        """−1 dentro de la circunferencia unidad, 0 encima, 1 fuera."""
        off = abs(self.power) - 1
        return 0 if abs(off) < _EDGE else 1 if off > 0 else -1

    def points(self, most: int = 400) -> list[complex]:
        return [cmath.rect(self.radius, self.angle + 2 * math.pi * k / self.gap) for k in range(min(self.gap, most))]


def _polish(p: list[complex], z: complex) -> complex:
    """Newton con los coeficientes tal cual, por potencias decrecientes."""
    for _ in range(4):
        v = d = 0j
        for c in p:
            d = d * z + v
            v = v * z + c
        if not d or not v:
            break
        z -= v / d
    return z


def _factors(p: R.Poly) -> list[tuple[complex, int]]:
    """Raíces en z de un polinomio en z⁻¹ con término independiente, con su multiplicidad."""
    from academic_core.domain.signals.transfer_function import _group_roots_with_multiplicity, find_polynomial_roots
    if R.degree(p) == 0:
        return []
    if R.degree(p) > MOST_ROOTS:
        raise SignalsError(SignalsStatus.INVALID, f"Tiene más de {MOST_ROOTS} coeficientes: no se buscan sus raíces")
    if R.degree(p) > R.EXACT_DEGREE:
        return [(e.value, e.multiplicity) for e in _group_roots_with_multiplicity(find_polynomial_roots([float(v) for v in p]))]
    out = []
    for factor, times in R.square_free(p):
        size = max(abs(v) for v in factor)
        row = [complex(v / size) for v in factor]
        if len(row) == 2:
            out.append((complex(-factor[1] / factor[0]), times))
            continue
        for z in find_polynomial_roots(row):
            z = _polish(row, complex(z))
            re, im = (0.0 if abs(v) < 1e-13 * abs(z) else v for v in (z.real, z.imag))
            out.append((complex(re, im), times))
    return out


def root_groups(p: R.Poly) -> list[RootGroup]:
    """Raíces en z, distintas de 0, de un polinomio en potencias crecientes de z⁻¹."""
    first = next(i for i, v in enumerate(p) if v)
    p = p[first:]
    g = R.step(p)
    found = [RootGroup(z, g, m) for z, m in _factors(R.compress(p, g))]
    return sorted(found, key=lambda r: (-round(abs(r.power), 9), round(abs(cmath.phase(r.power)), 9), -r.power.imag))


@dataclass(frozen=True)
class Mode:
    """Suma en i ≥ 0 de ``coef·C(i+order−1, order−1)·qⁱ`` en n = ``offset + gap·i``."""

    offset: int
    gap: int
    q: complex
    order: int
    coef: complex


@dataclass(frozen=True)
class ClosedForm:
    spikes: tuple[tuple[int, Fraction], ...]       # valores sueltos: (n, cuánto)
    modes: tuple[Mode, ...]

    def at(self, n: int) -> float:
        v = float(sum((c for k, c in self.spikes if k == n), Fraction(0)))
        for m in self.modes:
            i, off = divmod(n - m.offset, m.gap)
            if i >= 0 and not off:
                v += (m.coef * math.comb(i + m.order - 1, m.order - 1) * m.q ** i).real
        return v


def residues_at(num, factors: list[tuple[complex, int]], which: int) -> list[complex]:
    """Coeficientes de (1 − q·v)^−1, …, ^−m para el polo ``which``: la serie de lo demás en u = 1 − q·v."""
    q, m = factors[which]
    top = [0j] * m                                          # el numerador en u, por Horner con v = (1 − u)/q
    for c in reversed(num):
        moved = [v / q for v in top]
        top = [moved[i] - (moved[i - 1] if i else 0) for i in range(m)]
        top[0] += complex(c)
    for j, (other, times) in enumerate(factors):
        if j == which:
            continue
        ratio = other / q
        for _ in range(times):                              # dividir entre (1 − r) + r·u
            for i in range(m):
                top[i] = (top[i] - (ratio * top[i - 1] if i else 0)) / (1 - ratio)
    return [top[m - j] for j in range(1, m + 1)]


def closed_form(h: Rational) -> ClosedForm:
    """h[n] como suma de δ y exponenciales. Fracciones simples en z^−gap, por separado para cada resto de n."""
    start = -h.advance
    if R.degree(h.den) == 0:
        return ClosedForm(tuple((start + k, v) for k, v in enumerate(h.num) if v), ())
    g = R.step(h.den)
    den = R.compress(h.den, g)
    factors = _factors(den)
    spikes, modes = [], []
    for rest in range(min(g, len(h.num))):
        part = h.num[rest::g]
        if not any(part):
            continue
        late = next(i for i, v in enumerate(part) if v)
        offset = start + rest + g * late
        quotient, left = R.divide(R.trim(part[late:]), den)
        spikes += [(offset + g * i, v) for i, v in enumerate(quotient) if v]
        if left == R.ZERO:
            continue
        for i, (q, _m) in enumerate(factors):
            modes += [Mode(offset, g, q, j, c) for j, c in enumerate(residues_at(left, factors, i), 1) if abs(c) > 1e-13]
    return ClosedForm(tuple(sorted(spikes)), tuple(sorted(modes, key=lambda m: (m.offset, -round(abs(m.q), 9)))))


def respond(h: Rational, x, count: int) -> list[float]:
    """Los ``count`` primeros valores de la salida por la recursión, en reposo. El primero cae en −advance."""
    bs = [(k, float(v)) for k, v in enumerate(h.num) if v]
    as_ = [(k, float(v)) for k, v in enumerate(h.den) if v and k]
    y: list[float] = []
    for n in range(count):
        v = sum(c * x[n - k] for k, c in bs if 0 <= n - k < len(x))
        y.append(v - sum(c * y[n - k] for k, c in as_ if k <= n))
    return y


@dataclass(frozen=True)
class AbsSum:
    """Σ|h[n]| entre dos cotas; ``exact`` si se ha podido sumar la serie."""

    low: float
    high: float
    exact: Fraction | None = None


def absolute_sum(h: Rational, form: ClosedForm) -> AbsSum | None:
    """Suma con cota de lo que falta. ``None`` si no converge."""
    if not form.modes:
        total = sum((abs(v) for v in h.num), Fraction(0))
        return AbsSum(float(total), float(total), total)
    if any(abs(m.q) >= 1 - _EDGE for m in form.modes):
        return None
    g = R.step(h.den)
    den = R.compress(h.den, g)
    if R.degree(den) == 1:
        q, total = -den[1], Fraction(0)
        for rest in range(min(g, len(h.num))):
            part = h.num[rest::g]
            level = Fraction(0)
            for v in part:                                  # hasta donde llega el numerador, valor a valor
                level = level * q + v
                total += abs(level)
            total += abs(level) * abs(q) / (1 - abs(q))
        return AbsSum(float(total), float(total), total)
    slowest = max(abs(m.q) for m in form.modes)
    turns = min(20000, 40 + int(40 / -math.log(slowest)))
    last = max([m.offset for m in form.modes] + [n for n, _v in form.spikes]) + h.advance + g * turns
    tail, first = 0.0, last - h.advance + 1
    for m in form.modes:
        i = max(0, math.ceil((first - m.offset) / m.gap))
        ratio = abs(m.q) * (i + m.order) / (i + 1)          # de ahí en adelante, cada término es menor que este por el anterior
        if ratio >= 1:
            return AbsSum(0.0, math.inf)
        tail += abs(m.coef) * math.comb(i + m.order - 1, m.order - 1) * abs(m.q) ** i / (1 - ratio)
    if last > 400000:
        return AbsSum(0.0, math.inf)
    low = math.fsum(abs(v) for v in respond(h, [1.0], last + 1))
    return AbsSum(low * (1 - 1e-12), low * (1 + 1e-12) + tail)


# --------------------------------------------------------------------------- #
# Respuesta en frecuencia
# --------------------------------------------------------------------------- #

def _value(p: list[tuple[int, float]], F: float) -> complex:
    return sum((c * cmath.exp(-2j * math.pi * math.fmod(k * F, 1.0)) for k, c in p), 0j)


@dataclass(frozen=True)
class Extreme:
    """``value`` en F = ±``F`` + l·``every``. ``exact`` cuando cae donde e^(j2πF) es ±1."""

    value: float
    F: float
    every: float
    exact: Fraction | None = None


class Frequency:
    """H(F) de una H(z), con F en ciclos por muestra."""

    def __init__(self, h: Rational) -> None:
        self.h = h
        self._b = [(k, float(v)) for k, v in enumerate(h.num) if v]
        self._a = [(k, float(v)) for k, v in enumerate(h.den) if v]
        first = self._b[0][0]
        self.gap = R.step(h.num[first:], h.den)
        self._num, self._den = R.compress(h.num[first:], self.gap), R.compress(h.den, self.gap)
        self._bs, self._as = ([(k, float(v)) for k, v in enumerate(p) if v] for p in (self._num, self._den))

    def at(self, F: float) -> complex:
        below = _value(self._a, F)
        if abs(below) < 1e-13 * sum(abs(c) for _k, c in self._a):
            return complex(math.inf)
        return _value(self._b, F) / below * cmath.exp(2j * math.pi * math.fmod(self.h.advance * F, 1.0))

    def size(self, F: float) -> float:
        """|H(F)| sin el retardo ni el paso: ``F`` ya va multiplicada por ``gap``."""
        below = abs(_value(self._as, F))
        return math.inf if below < 1e-13 * sum(abs(c) for _k, c in self._as) else abs(_value(self._bs, F)) / below

    def delay(self, F: float) -> float | None:
        """Retardo de grupo, en muestras. ``None`` donde H es 0 o infinita."""
        out = -float(self.h.advance)
        for sign, p in ((1, self._b), (-1, self._a)):
            v = _value(p, F)
            if abs(v) < 1e-9 * sum(abs(c) for _k, c in p):
                return None
            out += sign * (_value([(k, k * c) for k, c in p], F) / v).real
        return out

    def _exact(self, F: float) -> Fraction | None:
        if F not in (0.0, 0.5):
            return None
        sign = 1 if F == 0 else -1
        top, below = (abs(sum((v * sign ** k for k, v in enumerate(p)), Fraction(0))) for p in (self._num, self._den))
        return top / below if below else None

    def extremes(self) -> tuple[Extreme, Extreme]:
        """Mínimo y máximo de |H(F)|: rejilla fina y afinado de cada extremo local."""
        count = max(1024, 64 * max(len(self._num), len(self._den)))
        grid = [i / (2 * count) for i in range(count + 1)]
        sizes = [self.size(F) for F in grid]
        found = []
        for sign, roots in ((1, self._num), (-1, self._den)):
            place = min if sign == 1 else max
            on = [abs(cmath.phase(z)) / (2 * math.pi) for z, _m in _factors(roots) if abs(abs(z) - 1) < _EDGE] if len(roots) <= R.EXACT_DEGREE + 1 else []
            if on:
                found.append(Extreme(0.0 if sign == 1 else math.inf, min(on) / self.gap, 1 / self.gap, Fraction(0) if sign == 1 else None))
                continue
            best = place(range(count + 1), key=lambda i: sizes[i])
            near = sorted(range(count + 1), key=lambda i: sign * sizes[i])[:1]
            turns = [i for i in range(1, count) if sign * sizes[i] <= sign * sizes[i - 1] and sign * sizes[i] <= sign * sizes[i + 1] and abs(sizes[i] - sizes[best]) <= 0.01 * abs(sizes[best])]
            top = [(sizes[i], grid[i]) for i in (0, count)] + [self._refine(grid[i - 1], grid[i + 1], sign) for i in {*turns, *(i for i in near if 0 < i < count)}]
            value, F = place(top, key=lambda t: (t[0], sign * t[1]))
            for edge in (0.0, 0.5):                         # el borde gana si empata: es donde el valor es exacto
                if abs(self.size(edge) - value) <= 1e-12 * abs(value):
                    F = edge
                    break
            found.append(Extreme(value, F / self.gap, 1 / self.gap, self._exact(F)))
        return found[0], found[1]

    def _refine(self, a: float, b: float, sign: int) -> tuple[float, float]:
        """Sección áurea entre dos puntos de la rejilla."""
        k = (math.sqrt(5) - 1) / 2
        c, d = b - k * (b - a), a + k * (b - a)
        fc, fd = sign * self.size(c), sign * self.size(d)
        while b - a > 1e-10:
            if fc < fd:
                b, d, fd = d, c, fc
                c = b - k * (b - a)
                fc = sign * self.size(c)
            else:
                a, c, fc = c, d, fd
                d = a + k * (b - a)
                fd = sign * self.size(d)
        F = (a + b) / 2
        return self.size(F), F

    def crossings(self, level: float) -> list[float]:
        """Dónde |H(F)| pasa por ``level``, con F de 0 a medio periodo del dibujo."""
        count = max(1024, 64 * max(len(self._num), len(self._den)))
        out, last = [], self.size(0.0) - level
        for i in range(1, count + 1):
            a, b = (i - 1) / (2 * count), i / (2 * count)
            now = self.size(b) - level
            if (last > 0) != (now > 0):
                for _ in range(50):
                    m = (a + b) / 2
                    if (self.size(m) - level > 0) == (last > 0):
                        a = m
                    else:
                        b = m
                out.append((a + b) / 2 / self.gap)
            last = now
        return out


def linear_phase(h: Rational) -> tuple[str, Fraction] | None:
    """Tipo I a IV de un FIR con fase lineal y su retardo en muestras."""
    if R.degree(h.den):
        return None
    first = next(i for i, v in enumerate(h.num) if v)
    p = h.num[first:]
    back = tuple(reversed(p))
    even = R.degree(p) % 2 == 0
    if p == back:
        kind = "I" if even else "II"
    elif p == tuple(-v for v in back):
        kind = "III" if even else "IV"
    else:
        return None
    return kind, Fraction(R.degree(p), 2) + first - h.advance


# --------------------------------------------------------------------------- #
# Cuentas entre sistemas
# --------------------------------------------------------------------------- #

def cascade(a: Rational, b: Rational) -> Rational:
    num, den, _gone = R.reduce(R.mul(a.num, b.num), R.mul(a.den, b.den))
    return rational(num, den, a.advance + b.advance)


def inverse(h: Rational) -> Rational:
    return rational(h.den, h.num, -h.advance)


__all__ = ["AbsSum", "ClosedForm", "Extreme", "Frequency", "Mode", "RootGroup", "absolute_sum", "cascade", "closed_form", "inverse", "linear_phase", "residues_at", "respond", "root_groups"]
