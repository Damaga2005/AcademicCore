# SPDX-License-Identifier: MIT
"""Cuadraturas, ventana movil y salida exponencial, en el bloque escindido de ``senales.py``.

Spec: MATH_LAB ML-14 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``senales_cuadratura.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: ventana_movil, conv_lineal, salida_exp.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab.senales_base import _Q, _error, _fmt_q
from academic_core.domain.circuits.mathlab.senales_biblioteca import Segmento
from academic_core.domain.circuits.mathlab.senales_convolucion import convolucion
from academic_core.domain.circuits.mathlab.senales_dtft_dft import dft
from academic_core.domain.circuits.mathlab.trace import Trace


def ventana_movil(senal: list[Segmento], T, trace: Trace | None = None) -> dict:
    """Ventana móvil: y = x ∗ (1/T)·Π_T (media en ventana de ancho T)."""
    trace = trace if trace is not None else Trace()
    T = _Q(T)
    if not T > 0:
        raise _error("BAD_INPUT", "ventana móvil con T ≤ 0")
    trace.metodo("sen.ventana", "la media en ventana es una convolución con "
                 "un rectangular normalizado",
                 why="§4.15 fila 2: la ventana móvil es el caso de h más "
                     "sencillo, y su integral es la de x")
    h = [Segmento(-T / 2, T / 2, Fraction(1, 1) / T, Fraction(0), None)]
    return convolucion(senal, h, trace)


# ---------------------------------------------------------------------------
# convolución digital y regímenes (§4.15, fila 3)
# ---------------------------------------------------------------------------

def conv_lineal(x: list, h: list, trace: Trace | None = None) -> dict:
    """y[n] = Σ x[k]·h[n−k], longitud L1+L2−1, con sus tres tramos."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.conv_digital", "tabla de solapes: longitud L1+L2−1 con "
                 "transitorio de subida, régimen y transitorio de bajada",
                 why="la definición discreta es finita y exacta en ℚ; la vía z "
                     "y la DFT con N ≥ L1+L2−1 son los segundos caminos")
    xs = [_Q(v) for v in x]
    hs = [_Q(v) for v in h]
    if not xs or not hs:
        raise _error("BAD_INPUT", "convolución digital con una secuencia vacía")
    trace.hipotesis("sen.dig_longitud", f"L1 = {len(xs)}, L2 = {len(hs)}",
                    "cumple")
    y = [Fraction(0)] * (len(xs) + len(hs) - 1)
    for i, a in enumerate(xs):
        for j, b in enumerate(hs):
            y[i + j] += a * b
    L1, L2 = len(xs), len(hs)
    m = min(L1, L2)
    tramos = {"subida": y[:m - 1] if m > 1 else [],
              "regimen": y[m - 1:len(y) - m + 1],
              "bajada": y[len(y) - m + 1:] if m > 1 else []}
    # segundo camino: Σy = Σx·Σh + DFT con N ≥ L1+L2−1
    if sum(y) != sum(xs) * sum(hs):
        raise _error("DISCREPANT", "Σy ≠ Σx·Σh")
    N = len(y)
    X = dft([float(v) for v in xs], N)
    H = dft([float(v) for v in hs], N)
    Y = dft([float(v) for v in y], N)
    for k in range(N):
        if abs(Y[k] - X[k] * H[k]) > 1e-6 * max(1.0, abs(Y[k])):
            raise _error("DISCREPANT", f"DFT: Y[{k}] ≠ X[{k}]·H[{k}]")
    trace.verificacion("sen.dig_dft", f"Σy = {_fmt_q(sum(y))}; DFT con N = {N} conforme")
    return {"y": y, "tramos": tramos}


def salida_exp(a, x: list, trace: Trace | None = None) -> dict:
    """Régimen de y[n] = a·y[n−1] + x[n] con |a| < 1 (suma geométrica)."""
    trace = trace if trace is not None else Trace()
    a = _Q(a)
    trace.hipotesis("sen.regimen_a", f"|a| = {abs(float(a)):.4g} < 1",
                    "cumple" if abs(float(a)) < 1 else "falla")
    if not abs(float(a)) < 1:
        raise _error("BAD_INPUT", "régimen con |a| ≥ 1: la suma infinita no converge")
    trace.metodo("sen.regimen", "tres tramos con sumas geométricas: antes, "
                 "transitorio y régimen",
                 why="la recursión de primer orden se cierra con la suma "
                     "geométrica cuando |a| < 1 (§4.15, fila 3)")
    xs = [_Q(v) for v in x]
    if not xs:
        raise _error("BAD_INPUT", "falta la entrada x[n]")
    y, estado = [], Fraction(0)
    for v in xs:
        estado = a * estado + v
        y.append(estado)
    # segundo camino (exacto): la convolución con la respuesta al impulso aⁿ
    if any(y[n] != sum(a ** (n - k) * xs[k] for k in range(n + 1)) for n in range(len(xs))):
        raise _error("DISCREPANT", "la recursión no coincide con y = h * x, h[n] = aⁿ")
    trace.verificacion("sen.regimen_recurrencia",
                       f"último: y = a·y + x = {_fmt_q(y[-1])}")
    return {"y": y}
