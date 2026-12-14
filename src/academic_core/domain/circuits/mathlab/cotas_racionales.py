# SPDX-License-Identifier: MIT
"""Cotas racionales rigurosas para el laboratorio de matemáticas.

Todo valor es una fracción exacta: el dominio no usa floats (MATH_LAB.md §5.3).
Los enclosures son cerrados, así que las comparaciones son válidas sin tener
que gestionar extremos abiertos. Used by the ``cotas`` and ``sup_inf``
operations (ML-24).

Spec: MATH_LAB §5.3 (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: Enclosure, sqrt_bounds, pi_bounds, e_bounds, phi_bounds, ln_bounds, exp_bounds, potencia, compara, enclosure.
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
    # √(n/d) = √(n·d)/d. Hasta el 2026-12-07 faltaba dividir por d: √(1/4) salía 2
    # y `cotas` llegó a «demostrar» √(1/4) > 1.
    escala = 10 ** max(1, orden)
    objetivo = q.numerator * q.denominator * escala * escala
    a = isqrt(objetivo)
    den = escala * q.denominator
    if a * a == objetivo:
        return Enclosure(F(a, den), F(a, den))
    return Enclosure(F(a, den), F(a + 1, den))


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


def _fuera(enc: Enclosure, digitos: int) -> Enclosure:
    """Redondea hacia fuera a denominador 10^digitos (sigue siendo una cota)."""
    d = 10 ** digitos
    lo = F((enc.lo.numerator * d) // enc.lo.denominator, d)
    hi = F(-((-enc.hi.numerator * d) // enc.hi.denominator), d)
    return Enclosure(lo, hi)


def _exp_racional(q: F, orden: int) -> Enclosure:
    """e^q para q racional (2026-12-07): reducción q/2^m con |q/2^m| ≤ 1/2, Taylor
    con resto |x|^N/N!·e^|x| ≤ 2·|x|^N/N!, y m cuadrados de intervalos positivos.
    Se redondea hacia fuera en cada paso para no arrastrar fracciones enormes."""
    digitos = orden + 12
    m = 0
    while abs(q) / 2 ** m > F(1, 2):
        m += 1
    x = q / 2 ** m
    n = orden + 8
    s, term = F(0), F(1)
    for i in range(n):
        s += term
        term = term * x / (i + 1)
    resto = 2 * abs(term)
    enc = _fuera(Enclosure(s - resto, s + resto), digitos)
    for _ in range(m):
        enc = _fuera(enc * enc, digitos)
    return enc


def exp_bounds(a: Enclosure, orden: int = 6) -> Enclosure:
    """e^x para x en un intervalo: exp es creciente."""
    return Enclosure(_exp_racional(a.lo, orden).lo, _exp_racional(a.hi, orden).hi)


def _monotona(f, a: Enclosure, orden: int, nombre: str) -> Enclosure:
    if a.lo <= 0:
        raise ValueError(f"{nombre} requiere un argumento positivo")
    if a.exacto:
        return f(a.lo, orden)
    return _fuera(Enclosure(f(a.lo, orden).lo, f(a.hi, orden).hi), orden + 12)


def potencia(a: Enclosure, b: Enclosure, orden: int = 6) -> Enclosure:
    """a^b: exponente entero exacto por productos; si no, e^(b·ln a) con a > 0."""
    if b.exacto and b.lo.denominator == 1:
        k = int(b.lo)
        r = Enclosure(F(1), F(1))
        base = a if k >= 0 else Enclosure(F(1), F(1)) / a
        for _ in range(abs(k)):
            r = r * base
        return r
    if a.lo <= 0:
        raise ValueError("potencia de exponente no entero requiere base positiva")
    return exp_bounds(_fuera(b * _monotona(ln_bounds, a, orden, "ln"), orden + 12), orden)


#: Cota de literatura, NO derivada por el motor. ``cotas`` lo declara en un aviso.
GAMMA = Enclosure(F(5772156649, 10**10), F(577215665, 10**9))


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
    nodo = ast.parse(expr.replace("^", "**"), mode="eval").body

    def ev(n):
        if isinstance(n, ast.Constant) and isinstance(n.value, int):
            return Enclosure(F(n.value), F(n.value))
        if isinstance(n, ast.Constant) and isinstance(n.value, float):
            # literal decimal: su valor exacto es el decimal escrito (repr lo reproduce)
            q = F(repr(n.value))
            return Enclosure(q, q)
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
            if isinstance(n.op, ast.Pow):
                return potencia(a, b, orden)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and len(n.args) == 1:
            arg = ev(n.args[0])
            if n.func.id == "sqrt":
                return _monotona(sqrt_bounds, arg, orden, "sqrt")
            if n.func.id in ("ln", "log"):
                return _monotona(ln_bounds, arg, orden, "ln")
            if n.func.id == "exp":
                return exp_bounds(arg, orden)
        raise ValueError(f"forma no reconocida: {ast.dump(n, include_attributes=False)}")

    return ev(nodo)
