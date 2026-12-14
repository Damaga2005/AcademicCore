# SPDX-License-Identifier: MIT
"""Helpers y constantes compartidos, en el bloque escindido de ``aprende.py`` (§17).

Spec: MATH_LAB ML-19, bloque 13 (§8.2 O) (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``aprende.py``; el código se mueve sin cambios.

Incluye: Helpers compartidos: _error, _no, _Q, _f.
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.errors import UnsupportedError, ValidationError


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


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
