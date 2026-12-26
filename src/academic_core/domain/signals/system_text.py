# SPDX-License-Identifier: MIT
"""Un sistema discreto o una señal, como se escriben en clase, a transformada Z exacta.

* ``y[n] - 0.5·y[n-1] = x[n] + x[n+1]``: ecuación en diferencias, en reposo inicial.
* ``h[n] = 0.9^n·u[n] - 2δ[n-3]``: suma de δ, u, p_L y exponenciales n^k·a^n que empiezan en algún n.
* ``H(z) = z/((z-0.5)(z+0.2))``: cociente en z o en z⁻¹.

Lo que no tiene H(z) se rechaza diciendo por qué: es justo lo que preguntan («¿es lineal?, ¿es invariante?»)."""

from __future__ import annotations

import cmath
import math
import re
from dataclasses import dataclass
from fractions import Fraction
from math import comb

from academic_core.domain.signals import rational_z as R
from academic_core.domain.signals.errors import SignalsError, SignalsStatus

_UP = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺ⁿ", "0123456789-+n")
_DOWN = str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")
_NAMES = {"δ": "delta", "π": "pi", "Π": "Pi", "Λ": "tri"}
_TOKEN = re.compile(r"(?P<num>\d+(?:\.\d*)?(?:[eE][+-]?\d+)?|\.\d+(?:[eE][+-]?\d+)?)|(?P<name>[A-Za-z]+(?:_?\d+(?:\.\d+)?)?)|(?P<op>[-+*/^()\[\]=|])")
#: potencia de n más alta que se admite en h[n]
_POWER = 6


def _bad(text: str) -> SignalsError:
    return SignalsError(SignalsStatus.INVALID, text)


def normalize(text: str) -> str:
    """Signos tipográficos, coma decimal, superíndices y letras griegas a su forma de teclado. Sin espacios."""
    t = re.sub(r"[⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺ⁿ]+", lambda m: "^(" + m[0].translate(_UP) + ")", str(text))
    t = re.sub(r"p?[₀₁₂₃₄₅₆₇₈₉]+", lambda m: m[0].translate(_DOWN), t)
    for old, new in (("−", "-"), ("–", "-"), ("·", "*"), ("×", "*"), ("÷", "/"), ("{", "("), ("}", ")"), ("**", "^")):
        t = t.replace(old, new)
    t = re.sub(r"(\d),(\d)", r"\1.\2", t)
    for old, new in _NAMES.items():
        t = t.replace(old, new)
    t = re.sub(r"(?<=[A-Za-z0-9])\s+(?=[A-Za-z0-9.])", "*", t)                     # «0.9^n u[n]»: el espacio multiplica
    t = re.sub(r"\s+", "", t)
    t = re.sub(r"(?<![A-Za-z])pi(?=[A-Za-z0-9.(])", "pi*", t)
    return re.sub(r"(?<![A-Za-z])n(?=(?:u|x|y|delta|p_?\d+)[\[(])", "n*", t)


@dataclass(frozen=True)
class Rational:
    """``z^advance · num/den``, con ``num`` y ``den`` en potencias crecientes de z⁻¹, ``den[0] = 1`` y ``num[0] ≠ 0`` si hay adelanto."""

    num: R.Poly
    den: R.Poly
    advance: int = 0


def rational(num: R.Poly, den: R.Poly, advance: int = 0) -> Rational:
    num, den = R.trim(num), R.trim(den)
    if den == R.ZERO:
        raise _bad("El denominador es 0")
    late = next(i for i, v in enumerate(den) if v)         # z⁻ᵏ en el denominador es adelanto
    den, advance = den[late:], advance + late
    first = next((i for i, v in enumerate(num) if v), 0)
    if advance > 0:                                        # lo que el numerador ya retrasa, se descuenta
        used = min(first, advance)
        num, advance = num[used:], advance - used
    if advance < 0:
        num, advance = (Fraction(0),) * -advance + num, 0
    if max(len(num), len(den)) > R.LONGEST + 1 or advance > R.LONGEST:
        raise _bad(f"El retardo pasa de {R.LONGEST} muestras")
    return Rational(R.trim(v / den[0] for v in num), R.trim(v / den[0] for v in den), advance)


@dataclass(frozen=True)
class WrittenSystem:
    """``form``: equation, impulse o transfer."""

    form: str
    h: Rational


# --------------------------------------------------------------------------- #
# Lectura con precedencia de operadores, común a las tres formas
# --------------------------------------------------------------------------- #

class _Reader:
    """Cada forma dice cómo se hacen un número, un símbolo y las cuentas."""

    def __init__(self, text: str) -> None:
        self.text, self.tokens, at = text, [], 0
        while at < len(text):
            m = _TOKEN.match(text, at)
            if not m:
                raise _bad(f"No entiendo «{text[at:at + 12]}»")
            self.tokens.append((m.lastgroup, m[0]))
            at = m.end()
        self.tokens.append(("end", ""))
        self.at = 0

    def peek(self) -> tuple[str, str]:
        return self.tokens[self.at]

    def take(self) -> str:
        self.at += 1
        return self.tokens[self.at - 1][1]

    def expect(self, what: str) -> None:
        if self.peek()[1] != what:
            raise _bad(f"Falta «{what}» en «{self.text}»")
        self.at += 1

    def whole(self):
        if self.peek()[0] == "end":
            raise _bad("Falta la expresión")
        v = self.total()
        if self.peek()[0] != "end":
            raise _bad(f"No entiendo «{self.peek()[1]}» en «{self.text}»")
        return v

    def total(self):
        v = self.product()
        while self.peek()[1] in ("+", "-"):
            sign = Fraction(1 if self.take() == "+" else -1)
            v = self.add(v, self.product(), sign)
        return v

    def product(self):
        v = self.signed()
        while True:
            kind, val = self.peek()
            if val in ("*", "/"):
                self.take()
                w = self.signed()
                v = self.mul(v, w) if val == "*" else self.div(v, w)
            elif kind in ("num", "name") or val == "(":
                v = self.mul(v, self.raised())
            else:
                return v

    def signed(self):
        if self.peek()[1] in ("+", "-"):
            sign = self.take()
            v = self.signed()
            return v if sign == "+" else self.mul(self.number(Fraction(-1)), v)
        return self.raised()

    def raised(self):
        v = self.atom()
        if self.peek()[1] == "^":
            self.take()
            v = self.pow(v, self.exponent())
        return v

    def exponent(self):
        if self.peek()[1] in ("+", "-"):
            sign = -1 if self.take() == "-" else 1
            slope, base = self.exponent()
            return sign * slope, sign * base
        if self.peek()[1] == "(":
            self.take()
            v = self.affine()
            self.expect(")")
            return v
        kind, val = self.peek()
        if kind == "num" or val == "n":
            self.take()
            return (1, 0) if val == "n" else (0, _whole(val))
        raise _bad("El exponente tiene que ser un entero o una cuenta con n")

    def affine(self) -> tuple[int, int]:
        """``a·n + b`` con enteros."""
        slope = base = 0
        first = True
        while first or self.peek()[1] in ("+", "-"):
            sign = 1
            while self.peek()[1] in ("+", "-"):
                sign *= -1 if self.take() == "-" else 1
            kind, val = self.peek()
            if kind == "num":
                k = _whole(self.take())
                if self.peek()[1] == "*":
                    self.take()
                    if self.peek()[1] != "n":
                        raise _bad(f"No entiendo el índice en «{self.text}»")
                if self.peek()[1] == "n":
                    self.take()
                    slope += sign * k
                else:
                    base += sign * k
            elif val == "n":
                self.take()
                slope += sign
            else:
                raise _bad(f"No entiendo «{val or 'el final'}» en un índice de «{self.text}»")
            first = False
        return slope, base

    def atom(self):
        kind, val = self.peek()
        if kind == "num":
            return self.number(Fraction(self.take()))
        if val == "(":
            self.take()
            v = self.total()
            self.expect(")")
            return v
        if kind == "name":
            return self.symbol(self.take())
        raise _bad(f"Falta algo en «{self.text}»" if kind == "end" else f"No entiendo «{val}» en «{self.text}»")

    def index(self) -> tuple[int, int]:
        close = {"[": "]", "(": ")"}.get(self.peek()[1])
        if not close:
            raise _bad(f"Falta el índice entre corchetes en «{self.text}»")
        self.take()
        v = self.affine()
        self.expect(close)
        return v


def _whole(text: str) -> int:
    v = Fraction(text)
    if v.denominator != 1:
        raise _bad(f"{text} tiene que ser entero")
    return int(v)


class _Equation(_Reader):
    """Valores: {(variable, adelanto): coeficiente}; la constante va con la clave ``None``."""

    def number(self, v):
        return {None: v}

    def add(self, a, b, sign):
        out = dict(a)
        for k, v in b.items():
            out[k] = out.get(k, Fraction(0)) + sign * v
        return out

    def _constant(self, v):
        rest = [k for k, c in v.items() if k is not None and c]
        return None if rest else v.get(None, Fraction(0))

    def mul(self, a, b):
        ca, cb = self._constant(a), self._constant(b)
        if ca is None and cb is None:
            raise _bad("Hay muestras multiplicadas entre sí: el sistema no es lineal y no tiene H(z)")
        c, other = (ca, b) if ca is not None else (cb, a)
        return {k: c * v for k, v in other.items()}

    def div(self, a, b):
        c = self._constant(b)
        if c is None:
            raise _bad("Hay una muestra dividiendo: el sistema no es lineal y no tiene H(z)")
        if c == 0:
            raise _bad("División entre cero")
        return {k: v / c for k, v in a.items()}

    def pow(self, a, e):
        c = self._constant(a)
        if e[0]:
            raise _bad("Hay un coeficiente que depende de n: el sistema no es invariante y no tiene H(z)")
        if c is None:
            if e[1] == 1:
                return a
            raise _bad("Hay una muestra elevada a una potencia: el sistema no es lineal y no tiene H(z)")
        if c == 0 and e[1] <= 0:
            raise _bad("División entre cero")
        return {None: c ** e[1]}

    def symbol(self, name):
        if name == "n":
            raise _bad("Hay un coeficiente que depende de n: el sistema no es invariante y no tiene H(z)")
        if name not in ("x", "y"):
            raise _bad(f"No entiendo «{name}». En una ecuación van x[n−k], y[n−k] y números")
        slope, base = self.index()
        if slope != 1:
            if slope == -1:
                raise _bad(f"{name}[−n…] da la vuelta al tiempo: el sistema no es invariante y no tiene H(z)")
            raise _bad(f"{name}[{slope}n…] cambia el ritmo de las muestras: el sistema no es invariante y no tiene H(z)" if slope else f"{name}[{base}] no depende de n")
        return {(name, base): Fraction(1)}


def _equation(text: str) -> Rational:
    if text.count("=") != 1:
        raise _bad("La ecuación lleva un solo signo =")
    left, right = text.split("=")
    whole = _Equation(left)
    total = whole.add(whole.whole(), _Equation(right).whole(), Fraction(-1))
    if total.pop(None, 0):
        raise _bad("Hay un término constante: el sistema no es lineal (con entrada 0 la salida no es 0) y no tiene H(z)")
    ys = {k: v for (name, k), v in total.items() if name == "y" and v}
    xs = {k: -v for (name, k), v in total.items() if name == "x" and v}
    if not ys:
        raise _bad("Falta y[n]")
    if not xs:
        raise _bad("Falta la entrada x[n]")
    for ks in (ys, xs):
        if max(map(abs, ks)) > R.LONGEST:
            raise _bad(f"El retardo pasa de {R.LONGEST} muestras")
    (num, na), (den, da) = _delays(xs), _delays(ys)
    return rational(num, den, na - da)


def _delays(terms: dict[int, Fraction]) -> tuple[R.Poly, int]:
    """{adelanto: c} → polinomio en z⁻¹ y el adelanto que lleva fuera."""
    top = max(terms)
    out = [Fraction(0)] * (top - min(terms) + 1)
    for k, v in terms.items():
        out[top - k] = v
    return tuple(out), top


class _Transfer(_Reader):
    """Valores: (numerador, denominador) en potencias crecientes de z."""

    def number(self, v):
        return (v,), R.ONE

    def add(self, a, b, sign):
        if a[1] == b[1]:
            return R.add(a[0], b[0], sign), a[1]
        return R.add(R.mul(a[0], b[1]), R.mul(b[0], a[1]), sign), R.mul(a[1], b[1])

    def mul(self, a, b):
        return R.mul(a[0], b[0]), R.mul(a[1], b[1])

    def div(self, a, b):
        if b[0] == R.ZERO:
            raise _bad("División entre cero")
        return R.mul(a[0], b[1]), R.mul(a[1], b[0])

    def pow(self, a, e):
        if e[0]:
            raise _bad("En H(z) no va n")
        n = e[1]
        if n < 0:
            if a[0] == R.ZERO:
                raise _bad("División entre cero")
            a = (a[1], a[0])
        return R.power(a[0], abs(n)), R.power(a[1], abs(n))

    def symbol(self, name):
        if name != "z":
            raise _bad(f"No entiendo «{name}». En H(z) van z y números")
        return (Fraction(0), Fraction(1)), R.ONE


def _transfer(text: str) -> Rational:
    num, den = _Transfer(text).whole()
    if num == R.ZERO:
        raise _bad("H(z) es 0")
    return rational(tuple(reversed(num)), tuple(reversed(den)), R.degree(num) - R.degree(den))


class _Sequence(_Reader):
    """Valores: {ventana: {(j, a): c}} con c·nʲ·aⁿ dentro. La ventana es None (para todo n), ("u", k) o ("d", k)."""

    def number(self, v):
        return {None: {(0, Fraction(1)): v}}

    def add(self, a, b, sign):
        out = {w: dict(e) for w, e in a.items()}
        for w, e in b.items():
            mine = out.setdefault(w, {})
            for k, v in e.items():
                mine[k] = mine.get(k, Fraction(0)) + sign * v
        return out

    def mul(self, a, b):
        out: dict = {}
        for wa, ea in a.items():
            for wb, eb in b.items():
                w = _overlap(wa, wb)
                if w == "none":
                    continue
                inside = {}
                for (j, p), u in ea.items():
                    for (i, q), v in eb.items():
                        if j + i > _POWER:
                            raise _bad(f"Como mucho n^{_POWER}")
                        inside[(j + i, p * q)] = inside.get((j + i, p * q), Fraction(0)) + u * v
                out = self.add(out, {w: inside}, Fraction(1))
        return out

    def _constant(self, v):
        inside = {k: c for w, e in v.items() for k, c in e.items() if c}
        if any(w is not None and any(e.values()) for w, e in v.items()) or any(k != (0, Fraction(1)) for k in inside):
            return None
        return inside.get((0, Fraction(1)), Fraction(0))

    def div(self, a, b):
        c = self._constant(b)
        if c is None:
            raise _bad("Solo se puede dividir entre un número")
        if c == 0:
            raise _bad("División entre cero")
        return self.mul(a, self.number(1 / c))

    def pow(self, a, e):
        slope, base = e
        c = self._constant(a)
        if c is None:
            if slope or base < 1:
                raise _bad("Solo un número puede ir elevado a n")
            out = a
            for _ in range(base - 1):
                out = self.mul(out, a)
            return out
        if c == 0:
            raise _bad("0 elevado a n no se admite: usa δ[n]")
        if abs(slope) > 50 or abs(base) > R.LONGEST:
            raise _bad("El exponente es demasiado grande")
        return {None: {(0, c ** slope): c ** base}}

    def symbol(self, name):
        if name == "n":
            return {None: {(1, Fraction(1)): Fraction(1)}}
        low = name.replace("_", "")
        length = None
        if re.fullmatch(r"p\d+", low):
            low, length = "p", int(low[1:])
        if low in ("cos", "sin"):
            raise _bad("Un coseno que empieza en 0 se escribe con su H(z), o solo, como cos(2πFn), si dura siempre")
        if low not in ("delta", "u", "p") or (low == "p" and not length):
            raise _bad(f"No entiendo «{name}». Van δ[n−k], u[n−k], p5[n−k], n y a^n")
        slope, base = self.index()
        if slope == -1 and low == "u":
            raise _bad("u[−n…] dura hacia atrás para siempre: aquí solo van señales que empiezan en algún n")
        if slope == -1:                                      # δ[b−n] y p_L[b−n] son las mismas, puestas donde caen
            slope, base = 1, -base + (length - 1 if length else 0)
        if slope != 1:
            raise _bad(f"El índice de {name} tiene que ser n, n−k o n+k")
        if abs(base) > R.LONGEST:
            raise _bad(f"El retardo pasa de {R.LONGEST} muestras")
        one = {(0, Fraction(1)): Fraction(1)}
        if low == "delta":
            return {("d", -base): one}
        out = {("u", -base): one}
        return out if low == "u" else self.add(out, {("u", length - base): one}, Fraction(-1))


def _overlap(a, b):
    if a is None or b is None:
        return a or b
    (ka, na), (kb, nb) = a, b
    if ka == kb == "u":
        return "u", max(na, nb)
    if ka == kb == "d":
        return a if na == nb else "none"
    spike, edge = (na, nb) if ka == "d" else (nb, na)
    return ("d", spike) if spike >= edge else "none"


def _powers(j: int, a: Fraction) -> tuple[R.Poly, R.Poly]:
    """Z{nʲ·aⁿ·u[n]} como cociente en z⁻¹. Cada n multiplica por w·d/dw, con w = a·z⁻¹."""
    num: R.Poly = R.ONE
    for p in range(1, j + 1):
        inner = R.add(R.mul(R.derivative(num), (Fraction(1), Fraction(-1))), num, Fraction(p))
        num = (Fraction(0), *inner)
    return tuple(v * a ** i for i, v in enumerate(num)), R.power((Fraction(1), -a), j + 1)


def _sequence(text: str) -> Rational:
    found = _Sequence(text).whole()
    if any(found.get(None, {}).values()):
        raise _bad("Dura desde siempre: falta u[n] para decir dónde empieza")
    pieces: list[tuple[R.Poly, R.Poly, int]] = []           # num, den, dónde empieza
    for w, inside in found.items():
        if w is None:
            continue
        kind, k = w
        for (j, a), c in inside.items():
            if not c:
                continue
            if kind == "d":
                pieces.append(((c * Fraction(k) ** j * a ** k,), R.ONE, k))
                continue
            for i in range(j + 1):                           # (m + k)ʲ·a^(m+k), con m desde 0
                share = c * comb(j, i) * Fraction(k) ** (j - i) * a ** k
                if share:
                    num, den = _powers(i, a)
                    pieces.append((tuple(share * v for v in num), den, k))
    if not pieces:
        raise _bad("La señal es 0")
    start = min(k for _n, _d, k in pieces)
    num, den = R.ZERO, R.ONE
    for n, d, k in pieces:
        n = (Fraction(0),) * (k - start) + n
        shared = R.common(den, d) if R.degree(d) and R.degree(den) else R.ONE
        rest = R.divide(d, shared)[0]
        num, den = R.add(R.mul(num, rest), R.mul(n, R.divide(den, shared)[0])), R.mul(den, rest)
    if num == R.ZERO:
        raise _bad("La señal es 0")
    num, den, _gone = R.reduce(num, den)
    return rational(num, den, -start)


@dataclass(frozen=True)
class Tone:
    """``size·cos(2π·F·n + phase)``, con F de 0 a 1/2. ``F`` es exacta si se ha escrito con π."""

    size: float
    F: Fraction | float
    phase: float


class _Tones(_Reader):
    """Valores: (plano, tonos). El plano es {(lleva n, lleva π): coeficiente}."""

    def number(self, v):
        return {(0, 0): v}, ()

    def add(self, a, b, sign):
        flat = dict(a[0])
        for k, v in b[0].items():
            flat[k] = flat.get(k, Fraction(0)) + sign * v
        return flat, a[1] + tuple((float(sign) * size, w, p) for size, w, p in b[1])

    @staticmethod
    def _level(v) -> float | None:
        flat, tones = v
        if tones or any(n and c for (n, _p), c in flat.items()):
            return None
        return float(sum(float(c) * math.pi ** p for (_n, p), c in flat.items()))

    def mul(self, a, b):
        if a[1] or b[1]:
            k, other = (self._level(a), b) if b[1] else (self._level(b), a)
            if k is None:
                raise _bad("Un producto de cosenos, o de n por un coseno, no va aquí: escríbelo como suma")
            if any(other[0].values()):
                return {key: Fraction(k) * c for key, c in other[0].items()}, tuple((k * s, w, p) for s, w, p in other[1])
            return {}, tuple((k * s, w, p) for s, w, p in other[1])
        out: dict = {}
        for (na, pa), u in a[0].items():
            for (nb, pb), v in b[0].items():
                if u and v:
                    if na + nb > 1:
                        raise _bad("El argumento del coseno tiene que ser de la forma ω·n + φ")
                    out[(na + nb, pa + pb)] = out.get((na + nb, pa + pb), Fraction(0)) + u * v
        return out, ()

    def div(self, a, b):
        flat = {k: c for k, c in b[0].items() if c}
        if b[1] or len(flat) != 1 or next(iter(flat))[0]:
            raise _bad("Solo se puede dividir entre un número" if flat or b[1] else "División entre cero")
        (_n, p), c = next(iter(flat.items()))
        return {(n, q - p): v / c for (n, q), v in a[0].items()}, tuple((s / (float(c) * math.pi ** p), w, f) for s, w, f in a[1])

    def pow(self, a, e):
        k = self._level(a)
        if e == (1, 0) and k == -1:
            return {}, ((1.0, (Fraction(1), 0.0), 0.0),)     # (−1)ⁿ = cos(πn)
        if e[0] or k is None or a[0].get((0, 1)):
            raise _bad("Una exponencial tiene que empezar en algún n: añade u[n]")
        if k == 0 and e[1] < 0:
            raise _bad("División entre cero")
        return {(0, 0): a[0].get((0, 0), Fraction(0)) ** e[1]}, ()

    def symbol(self, name):
        if name == "n":
            return {(1, 0): Fraction(1)}, ()
        if name == "pi":
            return {(0, 1): Fraction(1)}, ()
        if name not in ("cos", "sin", "sen"):
            raise _bad(f"No entiendo «{name}». Van cosenos y senos que duran siempre, o una señal que empieza en algún n")
        self.expect("(")
        flat, tones = self.total()
        self.expect(")")
        if tones:
            raise _bad("Hay un coseno dentro de otro")
        turns = flat.get((1, 1), Fraction(0))
        rest = sum(float(c) * math.pi ** p for (n, p), c in flat.items() if n and p != 1)
        phase = sum(float(c) * math.pi ** p for (n, p), c in flat.items() if not n)
        return {}, ((1.0, (turns, rest), phase - (0 if name == "cos" else math.pi / 2)),)


def read_tones(text: str) -> tuple[float, tuple[Tone, ...]]:
    """``3 + 2cos(2π·0.25·n)``: la continua y los tonos, juntando los de la misma frecuencia."""
    found = _Tones(re.sub(r"^[a-z][\[(]n[\])]=", "", normalize(text))).whole()
    if any(n and c for (n, _p), c in found[0].items()):
        raise _bad("Hay un término que crece con n: tiene que empezar en algún n, con u[n]")
    level = sum(float(c) * math.pi ** p for (_n, p), c in found[0].items())
    sums: dict = {}
    for size, (turns, rest), phase in found[1]:
        F = turns / 2 if not rest else float(turns) / 2 + rest / (2 * math.pi)
        F -= math.floor(F)
        if F > Fraction(1, 2):
            F, phase = 1 - F, -phase
        sums[F] = sums.get(F, 0j) + cmath.rect(size, phase)
    tones = []
    for F, v in sorted(sums.items()):
        if F == 0:
            level += v.real
        elif F == Fraction(1, 2):
            tones.append(Tone(abs(v.real), F, 0.0 if v.real >= 0 else math.pi))   # sin(πn) es 0
        else:
            tones.append(Tone(abs(v), F, cmath.phase(v)))
    return level, tuple(t for t in tones if t.size > 1e-12)


def read_system(text: str) -> WrittenSystem:
    t = normalize(text)
    if not t:
        raise _bad("Escribe el sistema")
    head = re.match(r"([hH])[\[(]([nz])[\])]=", t)
    if head and head[2] == "n":
        return WrittenSystem("impulse", _sequence(t[head.end():]))
    if head:
        return WrittenSystem("transfer", _transfer(t[head.end():]))
    if "=" in t:
        return WrittenSystem("equation", _equation(t))
    if re.search(r"z", t):
        return WrittenSystem("transfer", _transfer(t))
    raise _bad("Escribe «y[n] = …», «h[n] = …» o «H(z) = …»")


def read_sequence(text: str) -> Rational:
    """Una señal que empieza en algún n, con o sin ``x[n] =`` delante."""
    t = re.sub(r"^[a-z][\[(]n[\])]=", "", normalize(text))
    if not t:
        raise _bad("Escribe la señal")
    return _sequence(t)


__all__ = ["Rational", "Tone", "WrittenSystem", "normalize", "rational", "read_sequence", "read_system", "read_tones"]
