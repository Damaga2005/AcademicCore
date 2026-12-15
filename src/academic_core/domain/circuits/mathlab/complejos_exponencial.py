# SPDX-License-Identifier: MIT
"""Ecuaciones exponenciales complejas, en el bloque escindido de ``numeros_complejos.py``.

Spec: MATH_LAB T-15, números complejos (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``numeros_complejos.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: SolucionExponencial, resolver_ecuacion_exponencial.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction
from typing import Any, Sequence

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.numeros_complejos_base import (
    Complejo,
    _es_cero,
    _fuerte,
    _normaliza,
    sin_refuso,
)


@dataclass(frozen=True)
class SolucionExponencial:
    """Solución completa de la ecuación compleja e^(a·w + b) = z0."""
    z0: Complejo
    a: Complejo
    b: Complejo
    modulo: mx.Expr
    argumento_principal: mx.Expr
    formula_general: str
    ramas: dict[int, Complejo]
    sello: str = "verificado"


def _a_complejo(val: Any) -> Complejo:
    if isinstance(val, Complejo):
        return val
    if isinstance(val, str):
        return Complejo.de_texto(val)
    if isinstance(val, (int, Fraction)):
        return Complejo.real_(val)
    if isinstance(val, float):
        return Complejo.real_(Fraction(str(val)))
    if isinstance(val, mx.Expr):
        return Complejo.de_expresion(val)
    raise sin_refuso(f"no sé convertir {val!r} a Complejo")


def resolver_ecuacion_exponencial(
    z: Any,
    a: Any = 1,
    b: Any = 0,
    k_rango: Sequence[int] = (-2, -1, 0, 1, 2),
) -> SolucionExponencial:
    """Resuelve exactamente en ℂ la ecuación trascendente e^(a·w + b) = z.

    Calcula la familia infinita de ramas del logaritmo complejo:
      w(k) = (ln|z| + i·(Arg(z) + 2kπ) − b) / a,  k ∈ ℤ.

    Verificación de oráculo dual:
      Para cada rama calculada w_k, evalúa e^(a·w_k + b) y comprueba
      estrictamente la coincidencia con z.
    Falla de forma cerrada (fail closed) si z = 0 o a = 0."""
    z0 = _a_complejo(z)
    coef_a = _a_complejo(a)
    const_b = _a_complejo(b)

    if _es_cero(z0.real) and _es_cero(z0.imag):
        raise sin_refuso("la ecuación exponencial e^(aw+b) = 0 no tiene solución en ℂ "
                         "(0 no pertenece a la imagen de la función exponencial)")

    if _es_cero(coef_a.real) and _es_cero(coef_a.imag):
        raise sin_refuso("el coeficiente «a» de la incógnita en el exponente no puede ser 0")

    r = z0.modulo()
    theta = z0.argumento()
    ln_r = mx.Call("ln", (r,))

    r_txt = mx.pretty(r)
    th_txt = mx.pretty(theta)
    b_txt = const_b.texto()
    a_txt = coef_a.texto()
    formula = (f"w(k) = (ln({r_txt}) + i·({th_txt} + 2kπ) - ({b_txt})) / ({a_txt}) con k ∈ ℤ"
               if b_txt != "0" or a_txt != "1" else
               f"w(k) = ln({r_txt}) + i·({th_txt} + 2kπ) con k ∈ ℤ")

    sol_ramas: dict[int, Complejo] = {}
    for k in k_rango:
        dos_k_pi = mx.Mul(mx.Num(Fraction(2 * k)), mx.PI)
        ang_k = _normaliza(mx.Add(theta, dos_k_pi))
        log_k = Complejo(ln_r, ang_k)
        num = log_k - const_b
        w_k = num / coef_a
        sol_ramas[k] = Complejo(_fuerte(w_k.real), _fuerte(w_k.imag))

        # Doble vía (Camino Dual): e^(a·w_k + b) == z0
        arg = coef_a * w_k + const_b
        u_val = complex(mx.evaluate(arg.real)).real
        v_val = complex(mx.evaluate(arg.imag)).real
        exp_u = math.exp(u_val)
        calc_re = exp_u * math.cos(v_val)
        calc_im = exp_u * math.sin(v_val)
        esp_re = complex(mx.evaluate(z0.real)).real
        esp_im = complex(mx.evaluate(z0.imag)).real
        if abs(calc_re - esp_re) > 1e-7 or abs(calc_im - esp_im) > 1e-7:
            raise sin_refuso(f"discrepancia en rama k={k}: e^(a·w_k + b) ≠ z0")

    return SolucionExponencial(
        z0=z0,
        a=coef_a,
        b=const_b,
        modulo=r,
        argumento_principal=theta,
        formula_general=formula,
        ramas=sol_ramas,
    )
