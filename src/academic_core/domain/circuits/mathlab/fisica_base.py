# SPDX-License-Identifier: MIT
"""Helpers y constantes compartidos, en el bloque escindido de ``fisica.py`` (§17).

Spec: MATH_LAB ML-22, §4.19 física auxiliar (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``fisica.py``; el código se mueve sin cambios.

Incluye: Helpers compartidos: _error, _no, _SinRetroceso, _Q, _f, _poli_texto, _coinciden.
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.errors import UnsupportedError, ValidationError

R_GAS = 8.31446261815324
K_B = 1.380649e-23
H_P = 6.62607015e-34
C_LUZ = 299792458.0


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


def _no(mensaje: str) -> UnsupportedError:
    return UnsupportedError(f"UNSUPPORTED: {mensaje}")


class _SinRetroceso(Exception):
    """Señal interna: el barrido no alcanzó U ≥ E en una dirección.

    No es un error de usuario: ``oscilacion`` decide si esa ausencia de
    retroceso permite un resultado de escape declarado o si debe seguir
    fallando cerrado con el ``UnsupportedError`` de siempre.
    """

    def __init__(self, dx: float) -> None:
        super().__init__(f"sin retroceso en dirección {dx:+g}")
        self.dx = dx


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


def _poli_texto(c: list[float]) -> str:
    """``x³ − x`` y no ``0.0·x^0 + -1.0·x^1 + 0.0·x^2 + 1.0·x^3``."""
    sup = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")
    partes = []
    for i in range(len(c) - 1, -1, -1):
        ci = c[i]
        if ci == 0:
            continue
        mag = f"{abs(ci):g}"
        base = "" if i == 0 else "x" if i == 1 else "x" + str(i).translate(sup)
        cuerpo = mag if i == 0 else base if mag == "1" else f"{mag}·{base}"
        signo = ("−" if ci < 0 else "") if not partes else (" − " if ci < 0 else " + ")
        partes.append(signo + cuerpo)
    return "".join(partes) or "0"


def _coinciden(que: str, a: float, b: float, rel: float = 1e-9) -> None:
    """Segundo camino: dos cálculos independientes del mismo valor."""
    if abs(a - b) > rel * max(abs(a), abs(b), 1e-300):
        raise _error("DISCREPANT", f"{que}: {a:.10g} ≠ {b:.10g}")
