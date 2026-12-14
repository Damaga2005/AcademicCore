# SPDX-License-Identifier: MIT
"""Helpers y constantes compartidos, en el bloque escindido de ``convergencia_series.py``.

Spec: MATH_LAB ML-2 (T11), series numéricas y de potencias (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``convergencia_series.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: Termino, leer.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.errors import UnsupportedError, ValidationError


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


def _no(mensaje: str) -> UnsupportedError:
    return UnsupportedError(f"UNSUPPORTED: {mensaje}")


# ---------------------------------------------------------------------------
# reading a term with factorials
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Termino:
    expr: mx.Expr                       # with symbols F_k standing for factorial(arg_k)
    factoriales: tuple[mx.Expr, ...]    # arg_k
    var: str

    def valor(self, n: float) -> float | None:
        env = {self.var: n}
        for k, arg in enumerate(self.factoriales):
            a = mx.valor_real(arg, {self.var: n})
            if a is None or a < 0 or a > 170:
                return None
            env[f"F_{k}"] = math.gamma(a + 1)
        try:
            v = mx.valor_real(self.expr, env)
        except (OverflowError, ValueError, ZeroDivisionError):
            return None
        return None if v is None else float(v)


_FACT_POSTFIJO = re.compile(r"(\b[0-9A-Za-z_]+|\([^()]*\))!")


def leer(texto: str, var: str = "n") -> Termino:
    t = texto.replace("**", "^")
    while _FACT_POSTFIJO.search(t):
        t = _FACT_POSTFIJO.sub(lambda m: f"factorial({m.group(1)})", t)
    factoriales: list[mx.Expr] = []
    salida, i = "", 0
    while True:
        j = t.find("factorial(", i)
        if j < 0:
            salida += t[i:]
            break
        nivel, k = 1, j + len("factorial(")
        while k < len(t) and nivel:
            nivel += {"(": 1, ")": -1}.get(t[k], 0)
            k += 1
        arg = mx.parse(t[j + len("factorial("):k - 1])
        salida += t[i:j] + f"F_{len(factoriales)}"
        factoriales.append(arg)
        i = k
    return Termino(mx.parse(salida), tuple(factoriales), var)


def _sustituye_n(T: Termino, nuevo: mx.Expr) -> mx.Expr:
    return mx.substitute(T.expr, T.var, nuevo)
