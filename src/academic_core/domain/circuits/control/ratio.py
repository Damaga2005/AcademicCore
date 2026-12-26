# SPDX-License-Identifier: MIT
"""Funciones racionales en ``s`` con coeficientes exactos, y cómo se escriben.

Todo en ``Fraction``. Los polinomios van en orden **descendente**, como en el resto del paquete."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus

MAX_DEGREE = 16
Poly = tuple[Fraction, ...]
_ONE: Poly = (Fraction(1),)


def _trim(p) -> Poly:
    p = tuple(p)
    k = next((i for i, c in enumerate(p) if c != 0), len(p) - 1)
    return p[k:]


def add(a: Poly, b: Poly) -> Poly:
    n = max(len(a), len(b))
    a, b = (Fraction(0),) * (n - len(a)) + a, (Fraction(0),) * (n - len(b)) + b
    return _trim(x + y for x, y in zip(a, b, strict=True))


def mul(*factors: Poly) -> Poly:
    out = _ONE
    for f in factors:
        new = [Fraction(0)] * (len(out) + len(f) - 1)
        for i, x in enumerate(out):
            for j, y in enumerate(f):
                new[i + j] += x * y
        out = _trim(new)
    return out


def _mod(a: Poly, b: Poly) -> Poly:
    a = list(a)
    while len(a) >= len(b):
        q = a[0] / b[0]
        for i, c in enumerate(b):
            a[i] -= q * c
        a.pop(0)
    return _trim(a) if a else (Fraction(0),)


def _quotient(a: Poly, b: Poly) -> Poly:
    a, out = list(a), []
    while len(a) >= len(b):
        q = a[0] / b[0]
        out.append(q)
        for i, c in enumerate(b):
            a[i] -= q * c
        a.pop(0)
    return tuple(out)


def _gcd(a: Poly, b: Poly) -> Poly:
    while any(b):
        a, b = b, _mod(a, b)
    return tuple(c / a[0] for c in a)


@dataclass(frozen=True)
class Ratio:
    """``num/den`` sin simplificar: una cancelación entre polo y cero cambia lo que hay dentro del lazo."""

    num: Poly
    den: Poly = _ONE

    def __post_init__(self) -> None:
        if not any(self.den):
            raise ControlError(ControlStatus.INVALID, "se divide por cero")
        if max(len(self.num), len(self.den)) - 1 > MAX_DEGREE:
            raise ControlError(ControlStatus.INVALID, f"grado mayor que {MAX_DEGREE}")

    def __mul__(self, other: Ratio) -> Ratio:
        return Ratio(mul(self.num, other.num), mul(self.den, other.den))

    def __add__(self, other: Ratio) -> Ratio:
        """Al sumar solo se quita el factor común de los denominadores, que lo mete la propia suma."""
        common = _gcd(self.den, other.den)
        a, b = _quotient(self.den, common), _quotient(other.den, common)
        return Ratio(add(mul(self.num, b), mul(other.num, a)), mul(a, other.den))

    def inverse(self) -> Ratio:
        return Ratio(self.den, self.num)

    def scaled(self, w: Fraction) -> Ratio:
        """La misma función con ``s = w·p``: para trabajar con números cercanos a la unidad."""
        return Ratio(*(tuple(c * w ** (len(p) - 1 - i) for i, c in enumerate(p)) for p in (self.num, self.den)))

    @property
    def proper(self) -> bool:
        return len(self.num) <= len(self.den)

    @property
    def static(self) -> bool:
        return len(self.num) == len(self.den) == 1


UNIT = Ratio(_ONE)


def raised(k: int) -> str:
    """Un exponente entero con cifras pequeñas."""
    return str(k).translate(str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹"))


def _number(c: Fraction) -> str:
    text = f"{Decimal(c.numerator) / Decimal(c.denominator):.4g}"
    if "." in text and "e" not in text:
        text = text.rstrip("0").rstrip(".")
    if "e" in text:
        digits, exp = text.split("e")
        return f"{digits}·10{raised(int(exp))}".replace(".", ",")
    return text.replace(".", ",")


def poly_text(p: Poly, var: str = "s") -> str:
    parts = []
    for i, c in enumerate(p):
        k = len(p) - 1 - i
        if c == 0 and len(p) > 1:
            continue
        power = "" if k == 0 else var if k == 1 else f"{var}{raised(k)}"
        size = _number(abs(c))
        body = power if size == "1" and power else f"{size}{'·' if '·' in size and power else ''}{power}"
        parts.append(("− " if c < 0 else "+ ") + body)
    text = " ".join(parts) or "0"
    return text[2:] if text.startswith("+ ") else "−" + text[2:] if text.startswith("− ") else text


def ratio_text(r: Ratio) -> str:
    if r.den == _ONE:
        return poly_text(r.num)
    top, bottom = poly_text(r.num), poly_text(r.den)
    return f"{'(' + top + ')' if ' ' in top else top}/({bottom})"


__all__ = ["MAX_DEGREE", "Poly", "Ratio", "UNIT", "add", "mul", "poly_text", "raised", "ratio_text"]
