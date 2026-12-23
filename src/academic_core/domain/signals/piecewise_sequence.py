# SPDX-License-Identifier: MIT
"""Señales discretas a trozos ``Σ c·n^m·a^n`` sobre intervalos de enteros, y cómo se escriben en clase.

Caben los impulsos, los escalones, los pulsos p_L, las rampas, las exponenciales hacia los dos lados y las sinusoides, recortadas
o no. Con números racionales las cuentas son exactas. Es la pareja en n de ``piecewise_exponential``."""

from __future__ import annotations

import cmath
import math
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from fractions import Fraction

from academic_core.domain.signals.piecewise_exponential import INF, MOST, fail
from academic_core.domain.signals.system_text import _Reader, normalize

Number = Fraction | complex
#: índice más lejano en el que puede empezar o acabar un trozo
FAR = 1000
LONGEST_TEXT = 400


@dataclass(frozen=True)
class Run:
    """``c·n^m·a^n`` para ``lo ≤ n < hi``."""

    lo: float
    hi: float
    c: Number
    m: int = 0
    a: Number = Fraction(1)

    def at(self, n: int) -> Number:
        return self.c * n ** self.m * self.a ** n if self.lo <= n < self.hi else Fraction(0)


Runs = tuple[Run, ...]


def tidy(v: Number) -> Number:
    """Quita la parte que solo es redondeo."""
    if isinstance(v, Fraction):
        return v
    v = complex(v)
    size = abs(v)
    return complex(v.real if abs(v.real) > 2e-15 * size else 0.0, v.imag if abs(v.imag) > 2e-15 * size else 0.0)


def _key(a: Number):
    return a if isinstance(a, Fraction) else complex(round(a.real, 13), round(a.imag, 13))


def regions(runs) -> list[tuple[float, float, dict[tuple[int, Number], Number]]]:
    """Tramos sin solape: (lo, hi, {(m, a): c}). En un tramo de una muestra queda su valor."""
    runs = [r for r in runs if r.lo < r.hi and r.c]
    marks = sorted({e for r in runs for e in (r.lo, r.hi)})
    out: list = []
    for lo, hi in zip(marks, marks[1:], strict=False):
        inside: dict = {}
        size: dict = {}
        bases: dict = {}
        for r in runs:
            if r.lo <= lo and r.hi >= hi:
                k = (r.m, _key(r.a))
                bases.setdefault(k, r.a)
                inside[k] = inside.get(k, Fraction(0)) + r.c
                size[k] = max(size.get(k, 0.0), abs(r.c))
        inside = {(k[0], bases[k]): c for k, c in inside.items() if (c if isinstance(c, Fraction) else abs(c) > 1e-14 * size[k])}
        if hi - lo == 1 and inside:
            v = sum((c * int(lo) ** m * a ** int(lo) for (m, a), c in inside.items()), Fraction(0))
            most = max(abs(c * int(lo) ** m * a ** int(lo)) for (m, a), c in inside.items())
            inside = {(0, Fraction(1)): tidy(v)} if (v if isinstance(v, Fraction) else abs(v) > 1e-13 * most) else {}
        if not inside:
            continue
        if out and out[-1][1] == lo and out[-1][2] == inside:
            out[-1] = (out[-1][0], hi, inside)
        else:
            out.append((lo, hi, inside))
    if sum(len(i) for _l, _h, i in out) > MOST:
        raise fail("La expresión tiene demasiados trozos")
    return out


def gather(runs) -> Runs:
    return tuple(Run(lo, hi, c, m, a) for lo, hi, inside in regions(runs) for (m, a), c in inside.items())


def times(p: Runs, q: Runs) -> Runs:
    if len(p) * len(q) > 40 * MOST:
        raise fail("La expresión tiene demasiados trozos")
    return gather(Run(max(a.lo, b.lo), min(a.hi, b.hi), a.c * b.c, a.m + b.m, a.a * b.a) for a in p for b in q)


def value(runs: Runs, n: int) -> Number:
    return sum((r.at(n) for r in runs), Fraction(0))


def flipped(runs: Runs) -> Runs:
    """``x[−n]``."""
    return gather(Run(1 - r.hi, 1 - r.lo, r.c * (-1) ** r.m, r.m, 1 / r.a) for r in runs)


def support(runs: Runs) -> tuple[float, float]:
    """Primer índice y último más uno."""
    return min(r.lo for r in runs), max(r.hi for r in runs)


# --------------------------------------------------------------------------- #
# Lectura
# --------------------------------------------------------------------------- #

@dataclass(frozen=True)
class Sequence:
    runs: Runs = ()
    line: tuple[Fraction | float, Fraction | float] | None = None      # (pendiente, valor en 0) si es una recta
    run: Callable[[int], float] = field(default=lambda n: 0.0, compare=False)      # la señal tal como se ha escrito
    code: str = "0"

    @property
    def constant(self):
        return self.line[1] if self.line and not self.line[0] else None


def _number(v) -> Number:
    return v if isinstance(v, Fraction) else complex(v)


def constant(v, code: str = "") -> Sequence:
    x = float(v)
    text = code or (str(v.numerator) if isinstance(v, Fraction) and v.denominator == 1 else repr(x))
    return Sequence((Run(-INF, INF, _number(v)),) if v else (), (Fraction(0), v), lambda n: x, text)


def _add(a: Sequence, b: Sequence, sign: int) -> Sequence:
    f, g = a.run, b.run
    line = (a.line[0] + sign * b.line[0], a.line[1] + sign * b.line[1]) if a.line and b.line else None
    return Sequence(gather((*a.runs, *(Run(r.lo, r.hi, sign * r.c, r.m, r.a) for r in b.runs))), line, lambda n: f(n) + sign * g(n), f"({a.code} {'+' if sign > 0 else '-'} {b.code})")


def _mul(a: Sequence, b: Sequence) -> Sequence:
    f, g = a.run, b.run
    line = None
    if a.line and b.line and not (a.line[0] and b.line[0]):
        k, (m, v) = (a.line[1], b.line) if not a.line[0] else (b.line[1], a.line)
        line = (k * m, k * v)
    runs = times(a.runs, b.runs)
    if any(r.m > 8 for r in runs):
        raise fail("Como mucho n⁸")
    return Sequence(runs, line, lambda n: f(n) * g(n), f"{a.code}*{b.code}")


def _index(v: Sequence, name: str) -> tuple[int, int]:
    """(signo, constante) de un índice ±n + k."""
    if not v.line or v.line[0] not in (1, -1) or v.line[1] != int(v.line[1]):
        raise fail(f"Dentro de {name}[ ] va n más o menos un entero, o −n")
    if abs(v.line[1]) > FAR:
        raise fail(f"El desplazamiento pasa de {FAR} muestras")
    return int(v.line[0]), int(v.line[1])


def _step(v: Sequence) -> Sequence:
    way, k = _index(v, "u")
    f = v.run
    return Sequence((Run(-k, INF, Fraction(1)) if way > 0 else Run(-INF, k + 1, Fraction(1)),), run=lambda n: float(f(n) >= 0), code=f"u({v.code})")


def _delta(v: Sequence) -> Sequence:
    way, k = _index(v, "δ")
    f = v.run
    return Sequence((Run(-way * k, 1 - way * k, Fraction(1)),), run=lambda n: float(f(n) == 0), code=f"d({v.code})")


def _pulse(v: Sequence, length: int) -> Sequence:
    way, k = _index(v, f"p{length}")
    if not 1 <= length <= FAR:
        raise fail(f"Un pulso tiene de 1 a {FAR} muestras")
    f, first = v.run, -k if way > 0 else k - length + 1
    return Sequence((Run(first, first + length, Fraction(1)),), run=lambda n: float(0 <= f(n) < length), code=f"p({length}, {v.code})")


def _straight(v: Sequence, name: str) -> list[tuple[float, float, float | Fraction, float | Fraction]]:
    """(lo, hi, valor en 0, pendiente) de cada tramo."""
    if v.line:
        return [(-INF, INF, v.line[1], v.line[0])]
    rows = regions(v.runs)
    if not rows or rows[0][0] != -INF or rows[-1][1] != INF or any(a != 1 or m > 1 or not isinstance(c, Fraction) for _l, _h, i in rows for (m, a), c in i.items()) or any(p[1] != q[0] for p, q in zip(rows, rows[1:], strict=False)):
        raise fail(f"Dentro de {name} solo puede ir una recta en n, o su valor absoluto")
    return [(lo, hi, i.get((0, Fraction(1)), Fraction(0)), i.get((1, Fraction(1)), Fraction(0))) for lo, hi, i in rows]


def _power(base, e: Sequence, code: str) -> Sequence:
    """``base^e``, con e una recta en n o su valor absoluto."""
    if base == 0:
        raise fail("0 elevado a n no se admite: usa δ[n]")
    out = []
    for lo, hi, k, slope in _straight(e, "el exponente"):
        if slope != int(slope) or k != int(k):
            if base < 0:
                raise fail("Una base negativa solo se eleva a enteros")
            a, c = complex(float(base) ** float(slope)), complex(float(base) ** float(k))
        elif abs(slope) > 50 or abs(k) > FAR:
            raise fail("El exponente es demasiado grande")
        else:
            a, c = _number(base ** int(slope)), _number(base ** int(k))
        out.append(Run(lo, hi, c, 0, a))
    f, b = e.run, float(base)
    return Sequence(gather(out), run=lambda n: b ** f(n), code=code)


def _wave(v: Sequence, name: str) -> Sequence:
    sine = name != "cos"
    out = []
    for lo, hi, k, slope in _straight(v, "el coseno" if not sine else "el seno"):
        a = cmath.exp(1j * float(slope))
        a = complex(*(round(x) if abs(x - round(x)) < 1e-15 else x for x in (a.real, a.imag)))
        half = cmath.exp(1j * (float(k) - (math.pi / 2 if sine else 0))) / 2
        half = complex(*(round(2 * x) / 2 if abs(2 * x - round(2 * x)) < 1e-15 else x for x in (half.real, half.imag)))
        out += [Run(lo, hi, half, 0, a), Run(lo, hi, half.conjugate(), 0, a.conjugate())] if a.imag else [Run(lo, hi, complex(2 * half.real), 0, Fraction(int(a.real)))]
    f, wave = v.run, math.sin if sine else math.cos
    if v.constant is not None:
        return constant(wave(float(v.constant)))
    return Sequence(gather(out), run=lambda n: wave(f(n)), code=f"np.{'sin' if sine else 'cos'}({v.code})")


def _abs(v: Sequence) -> Sequence:
    if v.constant is not None:
        return constant(abs(v.constant))
    if not v.line or not all(isinstance(x, Fraction) for x in v.line):
        raise fail("El valor absoluto solo se admite de una recta en n")
    slope, k = v.line
    if slope < 0:
        slope, k = -slope, -k
    turn, f = math.ceil(-k / slope), v.run
    return Sequence(gather([Run(turn, INF, slope, 1), Run(turn, INF, k), Run(-INF, turn, -slope, 1), Run(-INF, turn, -k)]), run=lambda n: abs(f(n)), code=f"abs({v.code})")


class _Written(_Reader):
    def __init__(self, text: str) -> None:
        super().__init__(text)
        self.bar = False

    def number(self, v):
        return constant(v)

    def add(self, a, b, sign):
        return _add(a, b, int(sign))

    def mul(self, a, b):
        return _mul(a, b)

    def div(self, a, b):
        if b.constant is None:
            raise fail("Solo se puede dividir entre un número")
        if not b.constant:
            raise fail("División entre cero")
        v = _mul(a, constant(1 / b.constant))
        return Sequence(v.runs, v.line, v.run, f"{a.code}/({b.code})")

    def product(self):
        v = super().product()
        while self.peek()[1] == "|" and not self.bar:
            v = _mul(v, super().product())
        return v

    def raised(self):
        v = self.atom()
        if self.peek()[1] == "^":
            self.take()
            v = self.power(v, self.top())
        return v

    def top(self) -> Sequence:
        if self.peek()[1] in ("+", "-"):
            sign = Fraction(1 if self.take() == "+" else -1)
            return _mul(constant(sign), self.top())
        return self.atom()

    def power(self, v: Sequence, e: Sequence) -> Sequence:
        k = e.constant
        if v.constant is None:
            if k is None or k != int(k) or not 1 <= k <= 8:
                raise fail("Una señal solo se puede elevar a un entero de 1 a 8")
            out = v
            for _ in range(int(k) - 1):
                out = _mul(out, v)
            return Sequence(out.runs, out.line, out.run, f"({v.code})**{int(k)}")
        if k is None:
            return _power(v.constant, e, f"({v.code})**({e.code})")
        if v.constant == 0 and k <= 0 or v.constant < 0 and k != int(k) or abs(k) > 300:
            raise fail("Esa potencia no se puede calcular")
        return constant(v.constant ** int(k) if k == int(k) else float(v.constant) ** float(k))

    def atom(self):
        before = self.bar
        if self.peek()[1] == "|":
            self.take()
            self.bar = True
            v = _abs(self.total())
            self.expect("|")
        else:
            self.bar = False if self.peek()[1] == "(" else before
            v = super().atom()
        self.bar = before
        return v

    def symbol(self, name):
        if name == "n":
            return Sequence((Run(-INF, INF, Fraction(1), 1),), (Fraction(1), Fraction(0)), lambda n: n, "n")
        if name == "pi":
            return constant(math.pi, "np.pi")
        if name == "e":
            return constant(math.e, "np.e")
        pulse = re.fullmatch(r"p_?(\d+)", name)
        if not pulse and name not in ("delta", "u", "cos", "sin", "sen", "exp"):
            raise fail({"t": "En tiempo discreto se escribe con n, no con t", "p": "Al pulso le falta la longitud: p5[n]", "j": "Solo señales reales: escribe cos y sen en vez de e^(j…)"}.get(name, f"No entiendo «{name}». Van δ[n], u[n], p5[n], a^n, n, cos, sen, | | y listas como {{1, 2, 3}}"))
        if self.peek()[1] not in ("(", "["):
            raise fail(f"Detrás de «{name}» va un corchete")
        close = ")" if self.take() == "(" else "]"
        before, self.bar = self.bar, False
        inside = self.total()
        self.bar = before
        self.expect(close)
        if pulse:
            return _pulse(inside, int(pulse[1]))
        if name == "exp":
            return _power(math.e, inside, f"np.exp({inside.code})")
        return _step(inside) if name == "u" else _delta(inside) if name == "delta" else _wave(inside, "cos" if name == "cos" else "sin")


_LIST = re.compile(r"\{([^{}]*)\}(\s*\[\s*n\s*(?:([-+−–])\s*(\d+))?\s*\])?")


def _listed(m: re.Match) -> str:
    """``{1, ↑2, 3}``: las muestras desde n = 0, o con ↑ en la de n = 0."""
    inside = m[1]
    parts = [p.strip() for p in (inside.split(";") if ";" in inside else re.split(r",\s+", inside.strip()) if re.search(r",\s", inside) else inside.split(","))]
    if not all(parts):
        raise fail("Falta un valor en la lista")
    if len(parts) > 200:
        raise fail("La lista pasa de 200 muestras")
    here = [i for i, p in enumerate(parts) if p.startswith("↑")]
    if len(here) > 1:
        raise fail("En la lista solo puede haber una flecha ↑, en la muestra de n = 0")
    start = -here[0] if here else 0
    if m[4]:
        start += int(m[4]) * (1 if m[3] != "+" else -1)
    rows = [f"({p.lstrip('↑') or '0'})*delta[n{-(start + i):+d}]" for i, p in enumerate(parts)]
    return "(" + "+".join(rows) + ")"


def read_run(text: str) -> Sequence:
    if len(text) > LONGEST_TEXT:
        raise fail(f"La expresión pasa de {LONGEST_TEXT} letras")
    clean = re.sub(r"^\s*[a-z]\s*[\[(]\s*n\s*[\])]\s*=", "", text)
    clean = normalize(_LIST.sub(_listed, clean))
    if not clean:
        raise fail("Escribe la señal")
    if "=" in clean:
        raise fail("Escribe solo la señal: x[n] = …")
    try:
        out = _Written(clean).whole()
        out.runs and [abs(complex(r.c)) for r in out.runs]
    except RecursionError:
        raise fail("La expresión tiene demasiados paréntesis") from None
    except (OverflowError, ZeroDivisionError):
        raise fail("Algún número se sale de lo que se puede calcular") from None
    if not out.runs:
        raise fail("La señal es 0")
    if any(abs(e) > 2 * FAR for r in out.runs for e in (r.lo, r.hi) if abs(e) != INF):
        raise fail(f"La señal llega a más de {2 * FAR} muestras del origen")
    return out


__all__ = ["FAR", "Run", "Runs", "Sequence", "flipped", "gather", "read_run", "regions", "support", "tidy", "times", "value"]
