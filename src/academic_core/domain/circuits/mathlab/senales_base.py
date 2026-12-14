# SPDX-License-Identifier: MIT
"""Helpers y constantes compartidos, en el bloque escindido de ``senales.py``.

Spec: MATH_LAB ML-14 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``senales_base.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: sinc.
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.errors import UnsupportedError, ValidationError

INF = None  # extremo infinito en un segmento


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


def _no(mensaje: str) -> UnsupportedError:
    return UnsupportedError(f"UNSUPPORTED: {mensaje}")


def _Q(x) -> Fraction:
    """Un número del enunciado como fracción exacta."""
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


def _fmt_q(q: Fraction) -> str:
    if q.denominator == 1:
        return str(q.numerator)
    return f"{q.numerator}/{q.denominator}"


def sinc(x: float) -> float:
    """sinc normalizado de §5.11: sin(πx)/(πx), con sinc(0) = 1."""
    if x == 0.0:
        return 1.0
    px = math.pi * x
    return math.sin(px) / px
