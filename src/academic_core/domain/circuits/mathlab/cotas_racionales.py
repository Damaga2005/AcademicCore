# SPDX-License-Identifier: MIT
"""Cotas racionales rigurosas para el laboratorio de matemáticas.

Todo valor es una fracción exacta: el dominio no usa floats (MATH_LAB.md §5.3).
Los enclosures son cerrados, así que las comparaciones son válidas sin tener
que gestionar extremos abiertos. Used by the ``cotas`` and ``sup_inf``
operations (ML-24).
"""
from __future__ import annotations

import ast
from dataclasses import dataclass
from fractions import Fraction as F
from math import isqrt


@dataclass(frozen=True)
class Enclosure:
    """Intervalo cerrado [lo, hi] de fracciones exactas."""

    lo: F
    hi: F

    def __post_init__(self):
        if self.lo > self.hi:
            raise ValueError("enclosure invertido")

    @property
    def exacto(self) -> bool:
        return self.lo == self.hi

    def __add__(self, other: "Enclosure") -> "Enclosure":
        return Enclosure(self.lo + other.lo, self.hi + other.hi)

    def __neg__(self) -> "Enclosure":
        return Enclosure(-self.hi, -self.lo)

    def __sub__(self, other: "Enclosure") -> "Enclosure":
        return self + (-other)

    def __mul__(self, other: "Enclosure") -> "Enclosure":
        p = [a * b for a in (self.lo, self.hi) for b in (other.lo, other.hi)]
        return Enclosure(min(p), max(p))

    def __truediv__(self, other: "Enclosure") -> "Enclosure":
        if other.lo <= 0 <= other.hi:
            raise ValueError("división por un intervalo que contiene cero")
        return self * Enclosure(1 / other.hi, 1 / other.lo)

    def texto(self) -> str:
        return str(self.lo) if self.exacto else f"[{self.lo}, {self.hi}]"


def sqrt_bounds(q: F, orden: int = 6) -> Enclosure:
    """Cota exacta de √q para q racional positivo, por bisección entera."""
    if q <= 0:
        raise ValueError("raíz cuadrada requiere un racional positivo")
    escala = 10 ** max(1, orden)
    objetivo = q.numerator * q.denominator * escala * escala
    a = isqrt(objetivo)
    if a * a == objetivo:
        return Enclosure(F(a, escala), F(a, escala))
    return Enclosure(F(a, escala), F(a + 1, escala))


def _atan_inv(k: int, terminos: int) -> Enclosure:
    """atan(1/k) por serie alternada con cota de resto geométrica."""
    x = F(1, k)
    x2 = x * x
    s, term = F(0), x
    for i in range(terminos):
        s += term / (2 * i + 1) if i % 2 == 0 else -term / (2 * i + 1)
        term *= x2
    resto = term / (2 * terminos + 1)
    return Enclosure(s - resto, s + resto)


PI_ARQUIMEDES = Enclosure(F(223, 71), F(22, 7))


def pi_bounds(orden: int = 6) -> Enclosure:
    """223/71 < π < 22/7 por defecto; Machin para más precisión."""
    if orden <= 6:
        return PI_ARQUIMEDES
    n = max(6, 2 * orden)
    a, b = _atan_inv(5, n), _atan_inv(239, n)
    return Enclosure(16 * a.lo - 4 * b.hi, 16 * a.hi - 4 * b.lo)


def e_bounds(orden: int = 6) -> Enclosure:
    """e por suma de 1/n! con cota de cola 1/(N!·N)."""
    n = max(4, orden + 3)
    s, fact = F(0), F(1)
    for i in range(n + 1):
        if i:
            fact *= i
        s += 1 / fact
    cola = 1 / (fact * n)
    return Enclosure(s, s + cola)


def phi_bounds(orden: int = 6) -> Enclosure:
    """φ = (1+√5)/2 a partir del enclosure de √5."""
    s = sqrt_bounds(F(5), orden)
    return Enclosure((1 + s.lo) / 2, (1 + s.hi) / 2)


def ln_bounds(q: F, orden: int = 6) -> Enclosure:
    """ln(q) = 2·atanh((q-1)/(q+1)) con resto acotado."""
    if q <= 0:
        raise ValueError("ln requiere un racional positivo")
    x = (q - 1) / (q + 1)
    x2 = x * x
    if x2 >= 1:
        raise ValueError("ln fuera de dominio")
    n = max(4, orden + 4)
    s, term = F(0), x
    for k in range(n):
        s += term / (2 * k + 1)
        term *= x2
    resto = 2 * abs(term) / ((2 * n + 1) * (1 - x2))
    return Enclosure(2 * s - resto, 2 * s + resto)


#: Cota de literatura, NO derivada por el motor. ``cotas`` lo declara en un aviso.
GAMMA = Enclosure(F(5772156649, 10**10), F(577215665, 10**8))


def compara(a: Enclosure, b: Enclosure, op: str) -> bool | None:
    """Decide ``a op b`` para todos los valores posibles, o None si no decide."""
    if op == "<":
        if a.hi < b.lo:
            return True
        if a.lo >= b.hi:
            return False
    elif op == "<=":
        if a.hi <= b.lo:
            return True
        if a.lo > b.hi:
            return False
    elif op == ">":
        if a.lo > b.hi:
            return True
        if a.hi <= b.lo:
            return False
    elif op == ">=":
        if a.lo >= b.hi:
            return True
        if a.hi < b.lo:
            return False
    elif op in ("=", "!=") and a.exacto and b.exacto:
        return (a.lo == b.lo) if op == "=" else (a.lo != b.lo)
    return None


def enclosure(expr: str, orden: int = 6) -> Enclosure:
    """Evalúa una expresión acotada sobre la gramática de constantes del lab."""
    nodo = ast.parse(expr, mode="eval").body

    def ev(n):
        if isinstance(n, ast.Constant) and isinstance(n.value, int):
            return Enclosure(F(n.value), F(n.value))
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            return -ev(n.operand)
        if isinstance(n, ast.Name):
            if n.id == "gamma":
                return GAMMA
            if n.id in ("pi", "e", "phi"):
                return {"pi": pi_bounds, "e": e_bounds, "phi": phi_bounds}[n.id](orden)
            raise ValueError(f"constante no reconocida: {n.id}")
        if isinstance(n, ast.BinOp):
            a, b = ev(n.left), ev(n.right)
            if isinstance(n.op, ast.Add):
                return a + b
            if isinstance(n.op, ast.Sub):
                return a - b
            if isinstance(n.op, ast.Mult):
                return a * b
            if isinstance(n.op, ast.Div):
                return a / b
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and len(n.args) == 1:
            arg = ev(n.args[0])
            if not arg.exacto:
                raise ValueError("sqrt/ln requieren un argumento exacto")
            if n.func.id == "sqrt":
                return sqrt_bounds(arg.lo, orden)
            if n.func.id == "ln":
                return ln_bounds(arg.lo, orden)
        raise ValueError(f"forma no reconocida: {ast.dump(n, include_attributes=False)}")

    return ev(nodo)
