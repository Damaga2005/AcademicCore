# SPDX-License-Identifier: MIT
"""Helpers y constantes compartidos, en el bloque escindido de ``espacios.py``.

Spec: MATH_LAB ML-3 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``espacios_base.py``; el código se mueve sin cambios.

Incluye: Helpers compartidos: _error, _no, _fracs, _K, _a_matriz.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.errors import UnsupportedError, ValidationError


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


def _no(mensaje: str) -> UnsupportedError:
    return UnsupportedError(f"UNSUPPORTED: {mensaje}")


def _fracs(vects) -> list[list[Fraction]]:
    """Vectores a Fractions; filas de igual longitud y no vacías."""
    try:
        M = [[Fraction(str(x)) for x in v] for v in vects]
    except (ValueError, ZeroDivisionError, TypeError) as exc:
        raise _error("BAD_INPUT", f"vectores con entradas no numéricas exactas: {exc}") from None
    if not M or any(len(f) != len(M[0]) for f in M) or not M[0]:
        raise _error("BAD_INPUT", "lista de vectores no vacía y todos de igual dimensión")
    return M


def _K():
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L

    return L.cuerpo("Q")


def _a_matriz(M: list[list[Fraction]]):
    K = _K()
    return [[K.de(x) for x in fila] for fila in M]
