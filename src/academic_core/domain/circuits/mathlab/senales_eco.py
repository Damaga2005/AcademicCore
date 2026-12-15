# SPDX-License-Identifier: MIT
"""Ecos y cascada de ecos, en el bloque escindido de ``senales.py``.

Spec: MATH_LAB ML-14 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``senales_eco.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: eco_h, ceros_eco, modulo_eco, inverso_eco, cascada_eco, ResultadoSenal.
"""

from __future__ import annotations

import cmath
import math
from dataclasses import dataclass, field
from fractions import Fraction

from academic_core.domain.circuits.mathlab.senales_base import _Q, _error
from academic_core.domain.circuits.mathlab.senales_cuadratura import conv_lineal
from academic_core.domain.circuits.mathlab.trace import Trace


def eco_h(a, L: int, N: int | None = None) -> list:
    """h[n] = δ[n] + a·δ[n−L]: L ceros en |z| = |a|^{1/L}, polo de orden L en 0."""
    a = _Q(a)
    if L <= 0:
        raise _error("BAD_INPUT", "eco con L ≤ 0")
    N = N or (L + 1)
    h = [Fraction(0)] * N
    h[0] = Fraction(1)
    if L < N:
        h[L] = a
    return h


def ceros_eco(a, L: int) -> list[complex]:
    """Ceros de 1 + a·z^{−L}: z^L = −a, luego |z| = |a|^{1/L}.

    Si a > 0: fases (π + 2πk)/L; si a < 0: fases 2πk/L.
    """
    af = float(_Q(a))
    if af == 0:
        raise _error("BAD_INPUT", "eco con a = 0: no hay ceros finitos")
    if L <= 0:
        raise _error("BAD_INPUT", "eco con L ≤ 0")
    mod = abs(af) ** (1 / L)
    base = math.pi if af > 0 else 0.0
    return [mod * cmath.exp(1j * (base + 2 * math.pi * k) / L) for k in range(L)]


def modulo_eco(a, L: int, F: float) -> float:
    """|H(F)|² = 1+a²+2a·cos(2πLF) para H(z) = 1 + a·z^{−L}."""
    af = float(_Q(a))
    return 1 + af * af + 2 * af * math.cos(2 * math.pi * L * F)


def inverso_eco(a, L: int, K: int = 8) -> list:
    """Inverso causal de 1 + a·z^{−L} con b = −a: h2 = Σ b^k·δ[n−kL]."""
    b = -_Q(a)
    if not abs(float(b)) < 1:
        raise _error("BAD_INPUT", "inverso causal inestable: |b| ≥ 1")
    h2: list = [Fraction(0)] * (K * L + 1)
    pot = Fraction(1)
    for k in range(K + 1):
        h2[k * L] = pot
        pot *= b
    return h2


def cascada_eco(a, L: int, x: list, K: int = 12,
                trace: Trace | None = None) -> dict:
    """La cascada eco + inverso devuelve la entrada (segundo camino, §4.15)."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.eco", "el inverso causal anula el eco: (1+a·z^{−L})·"
                 "(1/(1+a·z^{−L})) = 1 por serie geométrica",
                 why="si |b| < 1 con b = −a, la serie del inverso converge y "
                     "la cascada es la identidad (§4.15, fila 9)")
    trace.hipotesis("sen.eco_estable", f"|b| = {abs(float(_Q(a))):.4g} < 1",
                    "cumple" if abs(float(_Q(a))) < 1 else "falla")
    bb = abs(float(_Q(a)))
    if not bb < 1:
        raise _error("BAD_INPUT", "el inverso causal del eco necesita |a| < 1")
    xs_ = [abs(float(_Q(v))) for v in x] or [0.0]
    if not x:
        raise _error("BAD_INPUT", "falta la entrada x[n]")
    # K lo bastante grande: que el inverso cubra toda x y que el término truncado
    # |a|^{K+1}·max|x| quede por debajo de 10⁻⁹
    K = max(int(K), len(x) // max(1, int(L)) + 1,
            0 if bb == 0 or max(xs_) == 0 else
            int(math.ceil(math.log(1e-9 / max(xs_)) / math.log(bb))) if bb > 0 else 0)
    K = min(K, 5000)
    h1 = eco_h(a, L, L + 1)
    h2 = inverso_eco(a, L, K)
    y = conv_lineal([_Q(v) for v in x], h1)["y"]
    z = conv_lineal(y, h2)["y"][:len(x)]
    xs = [_Q(v) for v in x]
    resto = max(abs(float(z[n] - xs[n])) for n in range(len(xs)))
    cola = max(abs(float(v)) for v in conv_lineal(y, h2)["y"][len(x):]) \
        if len(conv_lineal(y, h2)["y"]) > len(x) else 0.0
    if resto > 0.1 ** 6 or cola > 1e-3:
        raise _error("DISCREPANT", f"cascada: resto {resto:.3g}, cola {cola:.3g}")
    trace.verificacion("sen.eco_cascada", f"z = x con resto {resto:.3g}")
    return {"z": z, "resto": resto}


@dataclass
class ResultadoSenal:
    texto: str
    datos: dict = field(default_factory=dict)
