# SPDX-License-Identifier: MIT
"""Una señal x(t) escrita como en clase, a trozos exactos: ``4Π((t+T/4)/(T/2))``, ``e^(−2|t|)``, ``8cos(2πt/T)·Π(t/(T/2))``.

Π es el pulso de anchura 1 centrado en 0, Λ el triángulo de −1 a 1, sinc(x) = sen(πx)/(πx), u el escalón y δ el impulso.
Además de los trozos se guarda cómo se ha escrito cada sumando (``Item``), que es lo que permite dar la transformada con
la tabla, y una función directa para comprobar."""

from __future__ import annotations

import cmath
import math
from collections.abc import Callable
from dataclasses import dataclass, field
from fractions import Fraction

from academic_core.domain.signals import piecewise_exponential as P
from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.piecewise_exponential import INF, Bit, Real, fail
from academic_core.domain.signals.system_text import _Reader, normalize

LONGEST_TEXT = 400


@dataclass(frozen=True)
class Item:
    """``c·e^(s·t)·ventana``. Ventanas: ("rect", centro, anchura), ("tri", centro, media anchura), ("u", inicio),
    ("abs", a, centro) = e^(−a|t−centro|), ("sinc", B, centro) y ("sinc2", B, centro). ``None``: siempre."""

    c: complex
    win: tuple | None = None
    s: complex = 0j


@dataclass(frozen=True)
class Band:
    """``c·e^(j2πf₀t)·∏ sinc(B·(t−centro))``."""

    c: complex
    f0: float
    widths: tuple[Real, ...]
    centre: Real


@dataclass(frozen=True)
class Wave:
    bits: P.Bits = ()
    deltas: tuple[tuple[Real, complex], ...] = ()
    band: tuple[Band, ...] = ()
    line: tuple[Real, Real] | None = None                       # (pendiente, valor en 0) si es una recta
    items: tuple[Item, ...] | None = ()
    run: Callable[[float], float] = field(default=lambda t: 0.0, compare=False)
    code: str = "0"

    @property
    def constant(self) -> Real | None:
        return self.line[1] if self.line and not self.line[0] else None


def constant(v: Real, code: str = "") -> Wave:
    x = float(v)
    text = code or (str(v.numerator) if isinstance(v, Fraction) and v.denominator == 1 else repr(x))
    return Wave((Bit(-INF, INF, complex(x)),) if v else (), line=(Fraction(0), v), items=(Item(complex(x)),) if v else (), run=lambda t: x, code=text)


def _times(a: Item, b: Item) -> Item | None:
    if a.win and b.win:
        if a.win[0] == b.win[0] == "sinc" and a.win == b.win:
            return Item(a.c * b.c, ("sinc2", *a.win[1:]), a.s + b.s)
        return None
    return Item(a.c * b.c, a.win or b.win, a.s + b.s)


def _items(a: Wave, b: Wave) -> tuple[Item, ...] | None:
    if a.items is None or b.items is None or len(a.items) * len(b.items) > 40:
        return None
    if any(w.line and w.line[0] for w in (a, b)):
        return None                                               # con una rampa por medio no hay entrada de la tabla
    out = [_times(p, q) for p in a.items for q in b.items]
    return None if None in out else _merge(out)                   # type: ignore[arg-type]


def _merge(items: list[Item]) -> tuple[Item, ...]:
    found: dict[tuple, complex] = {}
    for i in items:
        found[(i.win, i.s)] = found.get((i.win, i.s), 0j) + i.c
    size = max(map(abs, found.values()), default=0.0)
    out = [Item(c, win, s) for (win, s), c in found.items() if abs(c) > 1e-15 * size]
    for up in [i for i in out if i.win and i.win[0] == "u" and not i.s]:      # u(t − a) − u(t − b) es un pulso
        down = next((i for i in out if i.win and i.win[0] == "u" and not i.s and i.win[1] > up.win[1] and i.c == -up.c), None)
        if up in out and down:
            a, b = up.win[1], down.win[1]
            out = [i for i in out if i not in (up, down)] + [Item(up.c, ("rect", (a + b) / 2, b - a))]
    return tuple(out)


def add(a: Wave, b: Wave, sign: int) -> Wave:
    items = None if a.items is None or b.items is None else _merge([*a.items, *(Item(sign * i.c, i.win, i.s) for i in b.items)])
    f, g = a.run, b.run
    return Wave(P.gather((*a.bits, *P.scaled(b.bits, sign))), _joined((*a.deltas, *((t, sign * c) for t, c in b.deltas))), a.band + tuple(Band(sign * q.c, q.f0, q.widths, q.centre) for q in b.band),
                (a.line[0] + sign * b.line[0], a.line[1] + sign * b.line[1]) if a.line and b.line else None, items, lambda t: f(t) + sign * g(t), f"({a.code} {'+' if sign > 0 else '-'} {b.code})")


def _joined(deltas) -> tuple[tuple[Real, complex], ...]:
    out: dict[Real, complex] = {}
    for t, c in deltas:
        out[t] = out.get(t, 0j) + c
    return tuple((t, c) for t, c in sorted(out.items()) if c)


def _sampled(w: Wave, at: Real) -> complex:
    """El valor de w donde cae un δ."""
    if any(at in (b.lo, b.hi) for b in w.bits):
        before, after = (P.value(w.bits, math.nextafter(float(at), way)) for way in (-INF, INF))
        if abs(before - after) > 1e-9 * (abs(before) + abs(after)):
            raise fail("Un δ cae justo en un salto: el producto no está definido")
        return after
    return P.value(w.bits, float(at)) + sum(q.c * cmath.exp(2j * math.pi * q.f0 * float(at)) * math.prod(sinc(float(b * (at - q.centre))) for b in q.widths) for q in w.band)


def multiply(a: Wave, b: Wave) -> Wave:
    if a.deltas and b.deltas:
        raise fail("Un δ multiplicado por otro δ no está definido")
    deltas = _joined([(t, c * _sampled(b, t)) for t, c in a.deltas] + [(t, c * _sampled(a, t)) for t, c in b.deltas])
    band: list[Band] = []
    for one, other in ((a, b), (b, a)):
        if one.band and other.bits:
            if any(not q.forever or q.m or abs(q.s.real) > 0 for q in other.bits):
                raise fail("Una sinc solo se puede multiplicar por números, cosenos y otra sinc: por un pulso o una rampa no hay forma cerrada")
            band += [Band(q.c * o.c, q.f0 + o.s.imag / (2 * math.pi), q.widths, q.centre) for q in one.band for o in other.bits]
    for p in a.band:
        for q in b.band:
            if p.centre != q.centre or len(p.widths) + len(q.widths) > 2:
                raise fail("Dos sinc multiplicadas tienen que estar centradas en el mismo instante, y no pueden ser más de dos")
            band.append(Band(p.c * q.c, p.f0 + q.f0, p.widths + q.widths, p.centre))
    line = None
    if a.line and b.line and not (a.line[0] and b.line[0]):
        k, (m, n) = (a.line[1], b.line) if not a.line[0] else (b.line[1], a.line)
        line = (k * m, k * n)
    f, g = a.run, b.run
    if deltas and not (a.bits and a.deltas or b.bits and b.deltas or a.band and a.deltas or b.band and b.deltas):
        return Wave((), deltas, (), None, tuple(Item(c, ("delta", t)) for t, c in deltas))
    ca, cb = a.constant, b.constant
    items = _items(a, b) if ca is None and cb is None else None if (b if ca is not None else a).items is None else tuple(Item(i.c * float(ca if ca is not None else cb), i.win, i.s) for i in (b if ca is not None else a).items if (ca if ca is not None else cb))   # type: ignore[union-attr,arg-type]
    return Wave(P.times(a.bits, b.bits), deltas, tuple(band), line, items, lambda t: f(t) * g(t), f"{a.code}*{b.code}")


def sinc(x: float) -> float:
    return 1.0 if x == 0 else math.sin(math.pi * x) / (math.pi * x)


def _axis(v: Wave, name: str) -> tuple[Real, Real]:
    """Centro y pendiente del argumento ``a·(t − centro)``."""
    if not v.line:
        raise fail(f"Dentro de {name} va una cuenta como (t − 2)/3")
    if not v.line[0]:
        raise fail(f"Dentro de {name} falta t")
    return -v.line[1] / v.line[0], v.line[0]


def _rect(v: Wave) -> Wave:
    c, a = _axis(v, "Π")
    w, f = 1 / abs(a), v.run
    return Wave((Bit(c - w / 2, c + w / 2, 1 + 0j),), items=(Item(1 + 0j, ("rect", c, w)),), run=lambda t: 1.0 if abs(f(t)) < 0.5 else 0.5 if abs(f(t)) == 0.5 else 0.0, code=f"rect({v.code})")


def _tri(v: Wave) -> Wave:
    c, a = _axis(v, "Λ")
    w, k, f = 1 / abs(a), float(abs(a)), v.run
    up = (Bit(c - w, c, complex(1 - k * float(c))), Bit(c - w, c, complex(k), 1))
    down = (Bit(c, c + w, complex(1 + k * float(c))), Bit(c, c + w, complex(-k), 1))
    return Wave(P.gather(up + down), items=(Item(1 + 0j, ("tri", c, w)),), run=lambda t: max(0.0, 1 - abs(f(t))), code=f"tri({v.code})")


def _step(v: Wave) -> Wave:
    c, a = _axis(v, "u")
    f = v.run
    return Wave((Bit(c, INF, 1 + 0j) if a > 0 else Bit(-INF, c, 1 + 0j),), items=(Item(1 + 0j, ("u", c)),) if a > 0 else None, run=lambda t: 1.0 if f(t) > 0 else 0.5 if f(t) == 0 else 0.0, code=f"u({v.code})")


def _delta(v: Wave) -> Wave:
    c, a = _axis(v, "δ")
    return Wave((), ((c, complex(1 / float(abs(a)))),), items=(Item(complex(1 / float(abs(a))), ("delta", c)),))


def _sinc(v: Wave) -> Wave:
    c, a = _axis(v, "sinc")
    f = v.run
    return Wave((), (), (Band(1 + 0j, 0.0, (abs(a),), c),), None, (Item(1 + 0j, ("sinc", abs(a), c)),), lambda t: sinc(f(t)), f"np.sinc({v.code})")


def _straight(v: Wave, name: str) -> list[tuple[Real, Real, float, float]]:
    """(lo, hi, valor en 0, pendiente) de cada tramo, para cos, sen y exp."""
    if v.deltas or v.band:
        raise fail(f"Dentro de {name} solo puede ir una recta en t, o su valor absoluto")
    if v.line:
        return [(-INF, INF, float(v.line[1]), float(v.line[0]))]
    out = []
    for lo, hi, p in P.regions(v.bits):
        if any(abs(c) > 1e-12 for c in p[2:]):
            raise fail(f"Dentro de {name} solo puede ir una recta en t, o su valor absoluto (e^(−t²) no se admite)")
        out.append((lo, hi, p[0].real, p[1].real if len(p) > 1 else 0.0))
    return out


def _exp(v: Wave) -> Wave:
    rows, f = _straight(v, "la exponencial"), v.run
    if any(abs(b) > 600 for _lo, _hi, b, _a in rows):
        raise fail("La exponencial se sale de lo que se puede calcular")
    items: tuple[Item, ...] | None = None
    if len(rows) == 1:
        items = (Item(cmath.exp(rows[0][2]), None, complex(rows[0][3])),)
    elif len(rows) == 2 and rows[0][3] == -rows[1][3] > 0 and rows[0][3] > 0:
        c = rows[0][1]
        items = (Item(cmath.exp(rows[0][2] + rows[0][3] * float(c)), ("abs", rows[0][3], c)),)
    return Wave(P.gather(Bit(lo, hi, cmath.exp(b), 0, complex(a)) for lo, hi, b, a in rows), items=items, run=lambda t: math.exp(f(t)), code=f"np.exp({v.code})")


def _cos(v: Wave, back: float = 0.0) -> Wave:
    """cos(v − back)."""
    name, f = ("el seno" if back else "el coseno"), v.run
    rows = _straight(v, name)
    out = [Bit(lo, hi, 0.5 * cmath.exp(1j * way * (b - back)), 0, 1j * way * a) for lo, hi, b, a in rows for way in (1, -1)]
    wave = math.sin if back else math.cos
    if len(rows) == 1 and not rows[0][3]:
        return constant(wave(rows[0][2]), f"np.{'sin' if back else 'cos'}({v.code})")
    items = tuple(Item(b.c, None, b.s) for b in out) if len(rows) == 1 else None
    return Wave(P.gather(out), items=items, run=lambda t: wave(f(t)), code=f"np.{'sin' if back else 'cos'}({v.code})")


def _abs(v: Wave) -> Wave:
    f = v.run
    if v.constant is not None:
        return constant(abs(v.constant), f"abs({v.code})")
    if not v.line:
        raise fail("El valor absoluto solo se admite de una recta en t. Para |cos(πt/T)|, escribe un arco: cos(πt/T)·Π(t/T)")
    c, a = _axis(v, "| |")
    k = float(abs(a))
    bits = [Bit(c, INF, complex(-k * float(c))), Bit(c, INF, complex(k), 1), Bit(-INF, c, complex(k * float(c))), Bit(-INF, c, complex(-k), 1)]
    return Wave(tuple(b for b in bits if b.c), items=None, run=lambda t: abs(f(t)), code=f"abs({v.code})")


def _sign(v: Wave) -> Wave:
    return add(multiply(constant(Fraction(2)), _step(v)), constant(Fraction(1)), -1)


_FUNCTIONS: dict[str, Callable[[Wave], Wave]] = {
    "Pi": _rect, "rect": _rect, "tri": _tri, "u": _step, "delta": _delta, "sinc": _sinc, "exp": _exp, "cos": _cos, "sin": lambda v: _cos(v, math.pi / 2),
    "sen": lambda v: _cos(v, math.pi / 2), "abs": _abs, "sign": _sign, "sgn": _sign,
}


class _Signal(_Reader):
    def __init__(self, text: str, T: Real | None) -> None:
        super().__init__(text)
        self.T = T
        self.bar = False                                              # dentro de | |, la siguiente barra cierra

    def number(self, v):
        return constant(v)

    def add(self, a, b, sign):
        return add(a, b, int(sign))

    def mul(self, a, b):
        return multiply(a, b)

    def div(self, a, b):
        if b.constant is None:
            raise fail("Solo se puede dividir por números. Para sen(πt)/(πt), escribe sinc(t)")
        if not b.constant:
            raise fail("División entre cero")
        inverse = 1 / b.constant
        w = multiply(a, constant(inverse))
        return Wave(w.bits, w.deltas, w.band, w.line, w.items, w.run, f"{a.code}/{b.code if b.code.isidentifier() or b.code.isdigit() else f'({b.code})'}")

    def raised(self):
        v = self.atom()
        if self.peek()[1] == "^":
            self.take()
            v = self.power(v, self.top())
        return v

    def top(self) -> Wave:
        if self.peek()[1] in ("+", "-"):
            sign = Fraction(1 if self.take() == "+" else -1)
            return multiply(constant(sign), self.top())
        return self.atom()

    def power(self, v: Wave, e: Wave) -> Wave:
        k = e.constant
        if v.constant is not None:
            base = v.constant
            if k is not None:
                if base == 0 and k <= 0 or base < 0 and k != int(k) or abs(float(k)) > 300:
                    raise fail("Esa potencia no se puede calcular")
                return constant(base ** int(k) if k == int(k) else float(base) ** float(k), f"{v.code}**({e.code})")
            if v.code == "np.e":
                return _exp(e)
            if base <= 0:
                raise fail("Una base negativa o nula elevada a t no está definida")
            return _exp(multiply(constant(math.log(float(base)), f"np.log({v.code})"), e))
        if k is None or k != int(k) or not 0 <= k <= 8:
            raise fail("Una señal solo se puede elevar a un entero de 0 a 8")
        out = constant(Fraction(1))
        for _ in range(int(k)):
            out = multiply(out, v)
        f = v.run
        return Wave(out.bits, out.deltas, out.band, out.line, out.items, lambda t: f(t) ** int(k), f"({v.code})**{int(k)}")

    def product(self):
        v = super().product()
        while self.peek()[1] == "[" or self.peek()[1] == "|" and not self.bar:        # «2|t|» y «2[t + 1]» multiplican
            v = multiply(v, super().product())
        return v

    def atom(self):
        before = self.bar
        if self.peek()[1] == "|":
            self.take()
            self.bar = True
            v = _abs(self.total())
            self.expect("|")
        elif self.peek()[1] == "[":
            self.take()
            self.bar = False
            v = self.total()
            self.expect("]")
        else:
            self.bar = False if self.peek()[1] == "(" else before
            v = super().atom()
        self.bar = before
        return v

    def symbol(self, name):
        if name == "t":
            return Wave((Bit(-INF, INF, 1 + 0j, 1),), line=(Fraction(1), Fraction(0)), items=None, run=lambda t: t, code="t")
        if name == "T":
            if self.T is None:
                raise fail("Sale T en la expresión: escribe cuánto vale")
            return constant(self.T, "T")
        if name == "pi":
            return constant(math.pi, "np.pi")
        if name == "e":
            return constant(math.e, "np.e")
        if name not in _FUNCTIONS:
            raise fail("En tiempo continuo se escribe con t, no con n" if name == "n" else "Solo señales reales: escribe cos y sen en vez de e^(j…)" if name == "j" else f"No entiendo «{name}». Se admiten Π, Λ, u, δ, sinc, cos, sen, e^( ), | |, t, T y π")
        k = None
        if self.peek()[1] == "^":                                     # sinc²(t), cos²(t)
            self.take()
            k = self.top()
        if self.peek()[1] not in ("(", "["):
            raise fail(f"Detrás de «{name}» va un paréntesis")
        close = ")" if self.take() == "(" else "]"
        before, self.bar = self.bar, False
        inside = self.total()
        self.bar = before
        self.expect(close)
        v = _FUNCTIONS[name](inside)
        return self.power(v, k) if k is not None else v


def read_wave(text: str, T: Real | None = None) -> Wave:
    if len(text) > LONGEST_TEXT:
        raise fail(f"La expresión pasa de {LONGEST_TEXT} letras")
    clean = normalize(text)
    head, eq, rest = clean.partition("=")
    if eq:
        if not head.endswith("(t)") or "=" in rest:
            raise fail("Escribe solo la señal: x(t) = …")
        clean = rest
    try:
        out = _Signal(clean, T).whole()
    except RecursionError:
        raise fail("La expresión tiene demasiados paréntesis") from None
    except (OverflowError, ZeroDivisionError):
        raise fail("Algún número se sale de lo que se puede calcular") from None
    if not (out.bits or out.deltas or out.band):
        raise fail("La señal es 0")
    return out


__all__ = ["Band", "Item", "Wave", "add", "constant", "multiply", "read_wave", "sinc", "SignalsError"]
