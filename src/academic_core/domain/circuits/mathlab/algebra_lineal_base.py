# SPDX-License-Identifier: MIT
"""Helpers y constantes compartidos, en el bloque escindido de ``algebra_lineal.py``.

Spec: MATH_LAB ML-3, álgebra lineal exacta (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``algebra_lineal.py``; el código se mueve sin cambios.

Incluye: Helpers compartidos: _error, _no, _a_frac, _cuadrada.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.errors import UnsupportedError, ValidationError


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


def _no(mensaje: str) -> UnsupportedError:
    return UnsupportedError(f"UNSUPPORTED: {mensaje}")


def _a_frac(M) -> list[list[Fraction]]:
    return [[Fraction(x) for x in fila] for fila in M]


def _cuadrada(A) -> int:
    n = len(A)
    if n == 0 or any(len(f) != n for f in A):
        raise _error("NOT_SQUARE", "se necesita una matriz cuadrada")
    return n


MAX_N = 6
