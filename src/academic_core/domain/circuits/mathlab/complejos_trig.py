# SPDX-License-Identifier: MIT
"""Funciones trigonometricas complejas y verificaciones, en el bloque escindido de ``numeros_complejos.py``.

Spec: MATH_LAB T-15, números complejos (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``numeros_complejos.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: verifica_euler, verifica_de_moivre.
"""

from __future__ import annotations

import math

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.numeros_complejos_base import (
    Complejo,
    de_moivre,
    euler,
)

# ---------------------------------------------------------------------------
# verification by an independent route
# ---------------------------------------------------------------------------


def verifica_euler(angulo: mx.Expr, puntos=8) -> tuple[bool, str]:
    """Euler checked numerically at several angles, as a second opinion.

    Not the proof — the proof is that ``euler`` *is* the identity, written down.
    This is what catches a printer or an evaluator that disagrees with the
    definition, which is a different failure and worth catching.
    """
    z = euler(angulo)
    fallos: list[str] = []
    for k in range(1, puntos + 1):
        x = k * math.pi / (puntos + 1)
        if abs(mx.evaluate(z.real, {"x": x}) - math.cos(x)) > 1e-12 or \
                abs(mx.evaluate(z.imag, {"x": x}) - math.sin(x)) > 1e-12:
            fallos.append(f"x = {x:.4f}")
    if fallos:
        return False, "; ".join(fallos)
    return True, f"{puntos} puntos de control, todos de acuerdo"


def verifica_de_moivre(modulo, angulo, n: int) -> tuple[bool, str]:
    """Raise each root to the ``n``-th and check it lands on the original."""
    fallos: list[str] = []
    objetivo = Complejo(
        mx.Mul(modulo, mx.Call("cos", (angulo,))),
        mx.Mul(modulo, mx.Call("sin", (angulo,))))
    esperado_real = mx.evaluate(objetivo.real)
    esperado_imag = mx.evaluate(objetivo.imag)
    for raiz in de_moivre(modulo, angulo, n):
        elevado = raiz ** n
        if abs(mx.evaluate(elevado.real) - esperado_real) > 1e-9 or \
                abs(mx.evaluate(elevado.imag) - esperado_imag) > 1e-9:
            fallos.append(raiz.texto())
    if fallos:
        return False, "; ".join(fallos)
    return True, f"las {n} raíces, elevadas a {n}, vuelven al número"
