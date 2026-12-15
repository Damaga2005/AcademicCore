# SPDX-License-Identifier: MIT
"""Helpers y constantes compartidos, en el bloque escindido de ``va_continua.py``.

Spec: MATH_LAB ML-9 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``va_continua_base.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: Tramo.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import probabilidad_base
from academic_core.errors import UnsupportedError, ValidationError


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


def _no(mensaje: str) -> UnsupportedError:
    return UnsupportedError(f"UNSUPPORTED: {mensaje}")


INF = None  # un extremo infinito se guarda como None


def _extremo(v) -> Fraction | None:
    t = str(v).strip().replace("−", "-").replace(" ", "")
    if t in ("oo", "+oo", "inf", "+inf", "∞", "+∞", "-oo", "-inf", "-∞"):
        return None
    return probabilidad_base.fraccion(v, "un extremo")


def _signo_inf(v) -> int:
    t = str(v).strip().replace("−", "-").replace(" ", "")
    return -1 if t.startswith("-") and t.lstrip("-") in ("oo", "inf", "∞") else 1


@dataclass(frozen=True)
class Tramo:
    expr: mx.Expr
    a: Fraction | None     # None = −∞
    b: Fraction | None     # None = +∞

    def contiene(self, x: float) -> bool:
        return (self.a is None or x >= self.a) and (self.b is None or x <= self.b)


def _txt_ext(v: Fraction | None, signo: int) -> str:
    if v is None:
        return "oo" if signo > 0 else "-oo"
    return str(v)
