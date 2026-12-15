# SPDX-License-Identifier: MIT
"""Helpers y constantes compartidos, en el bloque escindido de ``campos.py``.

Spec: MATH_LAB ML-16 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``campos_base.py``; el código se mueve sin cambios.

Incluye: Helpers compartidos: _error, _ang, _simpson, _coinciden, _no, _Q, _f, _fmt.
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import polarizacion as PO
from academic_core.errors import UnsupportedError, ValidationError

EPS0 = PO.EPS0
MU0 = PO.MU0
C0 = PO.C0
K0 = 1 / (4 * math.pi * EPS0)


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


def _ang(x) -> float:
    """Ángulo en radianes; admite texto con π («pi/3», «2*pi»)."""
    return PO._angulo(x)[1] if isinstance(x, str) else _f(x)


def _simpson(g, a: float, b: float, n: int = 2000) -> float:
    from academic_core.domain.circuits.mathlab.calculo_extra import _simpson as S
    return S(g, a, b, n)


def _coinciden(que: str, cerrada: float, numerica: float, rel: float = 1e-6) -> None:
    """Segundo camino: la fórmula cerrada contra una integral hecha aparte."""
    if abs(cerrada - numerica) > rel * max(abs(cerrada), abs(numerica), 1e-300):
        raise _error("DISCREPANT", f"{que}: fórmula {cerrada:.6g} ≠ integral {numerica:.6g}")


def _no(mensaje: str) -> UnsupportedError:
    return UnsupportedError(f"UNSUPPORTED: {mensaje}")


def _Q(x) -> Fraction:
    if isinstance(x, Fraction):
        return x
    if isinstance(x, int):
        return Fraction(x)
    if isinstance(x, float):
        if not math.isfinite(x):
            raise _error("BAD_INPUT", f"«{x}» no es un número finito")
        return Fraction(repr(x))  # decimal exacto: 1.6e-19 no se hace 0
    s = str(x).strip().replace(",", ".")
    try:
        return Fraction(s)
    except (ValueError, ZeroDivisionError):
        try:
            return Fraction(repr(float(s)))
        except ValueError:
            raise _error("BAD_INPUT", f"«{x}» no es un número")


def _f(x) -> float:
    return float(_Q(x))


def _fmt(q: Fraction) -> str:
    return str(q.numerator) if q.denominator == 1 else f"{q.numerator}/{q.denominator}"
