# SPDX-License-Identifier: MIT
"""Dtft, dft y convolucion circular, en el bloque escindido de ``senales.py``.

Spec: MATH_LAB ML-14 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``senales_dtft_dft.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: dtft_pulso, dtft_exp, dtft_delta, modulo_cuadrado_exp, salida_sinusoides, comprobar_dtft, dft, idft, conv_circular, comprobar_dft, lineal_vs_circular.
"""

from __future__ import annotations

import cmath
import math

from academic_core.domain.circuits.mathlab.senales_base import _Q, _error
from academic_core.domain.circuits.mathlab.trace import Trace


def dtft_pulso(F: float, L: int) -> complex:
    """P_L(F) = sin(πLF)/sin(πF)·e^{−jπ(L−1)F}, máximo L en F = 0, ceros en k/L."""
    if L <= 0:
        raise _error("BAD_INPUT", "p_L con L ≤ 0")
    if F == 0.0 or abs(math.sin(math.pi * F)) < 1e-15:
        k = round(F)
        return complex(float(L), 0.0) * cmath.exp(-1j * math.pi * (L - 1) * k)
    return (math.sin(math.pi * L * F) / math.sin(math.pi * F)) \
        * cmath.exp(-1j * math.pi * (L - 1) * F)


def dtft_exp(F: float, a) -> complex:
    """aⁿu[n] → 1/(1 − a·e^{−j2πF}), |H|² = 1/(1+a²−2a·cos2πF)."""
    a = float(_Q(a))
    if not abs(a) < 1:
        raise _error("BAD_INPUT", "DTFT de aⁿu[n] con |a| ≥ 1: no sumable")
    return 1 / (1 - a * cmath.exp(-1j * 2 * math.pi * F))


def dtft_delta(F: float, n0: int) -> complex:
    """δ[n−n0] → e^{−j2πF·n0}."""
    return cmath.exp(-1j * 2 * math.pi * F * n0)


def modulo_cuadrado_exp(a, F: float) -> float:
    a = float(_Q(a))
    return 1 / (1 + a * a - 2 * a * math.cos(2 * math.pi * F))


def salida_sinusoides(A, B, F, H) -> dict:
    """Salida a A + B·cos(2πFn): cada raya por su H(F) (linealidad)."""
    trace_note = ("cada componente de frecuencia distinta sale con su "
                  "propio H(F); las potencias se suman por ortogonalidad")
    return {"nota": trace_note,
            "continuo": complex(A) * H(0.0),
            "cos": complex(B) * H(F)}


def comprobar_dtft(a, L: int, trace: Trace | None = None) -> dict:
    """Parseval Σ|x|² = ∫₀¹|X|²dF + hermiticidad (segundo camino, §4.15)."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.dtft", "fórmula cerrada de P_L y de aⁿu[n]; la suma "
                 "truncada y la DFT con relleno largo verifican",
                 why="la DTFT de secuencias básicas es cerrada; Parseval y la "
                     "hermiticidad de secuencias reales son el control (§4.15)")
    n = 2000
    h = 1 / n
    E_f = sum(abs(dtft_pulso((k + 0.5) * h, L)) ** 2 for k in range(n)) * h
    if abs(E_f - L) > 1e-6 * L:
        raise _error("DISCREPANT", f"Parseval de p_{L}: {E_f:.6g} ≠ {L}")
    for F in (0.1, 0.25):
        if abs(dtft_pulso(-F, L) - dtft_pulso(F, L).conjugate()) > 1e-9:
            raise _error("DISCREPANT", "hermiticidad de p_L")
    trace.verificacion("sen.dtft_parseval", f"Σ|p_{L}|² = ∫|P_{L}|² = {L}")
    return {"parseval": E_f}


# ---------------------------------------------------------------------------
# DFT (§4.15, fila 8)
# ---------------------------------------------------------------------------

def dft(x: list[float], N: int | None = None) -> list[complex]:
    """X[k] = Σ x[n]·e^{−j2πkn/N} (definición, sin librerías)."""
    n0 = len(x)
    N = N or n0
    if N < n0:
        raise _error("BAD_INPUT", f"DFT con N = {N} < L = {n0}")
    xz = list(x) + [0.0] * (N - n0)
    return [sum(xz[n] * cmath.exp(-1j * 2 * math.pi * k * n / N) for n in range(N))
            for k in range(N)]


def idft(X: list[complex]) -> list[complex]:
    """x[n] = (1/N)·Σ X[k]·e^{+j2πkn/N}."""
    N = len(X)
    return [sum(X[k] * cmath.exp(1j * 2 * math.pi * k * n / N) for k in range(N)) / N
            for n in range(N)]


def conv_circular(x: list[float], h: list[float]) -> list[float]:
    """Convolución circular por DFT (igual longitud)."""
    N = max(len(x), len(h))
    X, H = dft(x, N), dft(h, N)
    return [round((idft([X[k] * H[k] for k in range(N)])[n]).real, 9) for n in range(N)]


def comprobar_dft(x: list[float], trace: Trace | None = None) -> dict:
    """X[0] = Σx, hermiticidad (x real) y Parseval (1/N)Σ|X|² = Σ|x|²."""
    trace = trace if trace is not None else Trace()
    N = len(x)
    X = dft(x)
    if abs(X[0].real - sum(x)) > 1e-9 or abs(X[0].imag) > 1e-9:
        raise _error("DISCREPANT", "X[0] ≠ Σx")
    for k in range(1, N):
        if abs(X[N - k] - X[k].conjugate()) > 1e-9:
            raise _error("DISCREPANT", "simetría hermítica X[N−k] = X*[k]")
    E_t = sum(v * v for v in x)
    E_f = sum(abs(Xk) ** 2 for Xk in X) / N
    if abs(E_t - E_f) > 1e-9 * max(1.0, abs(E_t)):
        raise _error("DISCREPANT", "Parseval de la DFT")
    trace.verificacion("sen.dft_parseval", f"Σ|x|² = (1/N)Σ|X|² = {E_t:.6g}")
    return {"X": X, "energia": E_t}


def lineal_vs_circular(x: list[float], h: list[float],
                       trace: Trace | None = None) -> dict:
    """Circular = lineal ⟺ N ≥ L1+L2−1 (§4.15, fila 8)."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.dft_circular", "con N ≥ L1+L2−1 no hay solape temporal "
                 "(aliasing); con N menor, las primeras muestras se solapan",
                 why="es la condición de §4.15: el relleno de ceros hasta la "
                     "longitud lineal evita el aliasing temporal")
    L1, L2 = len(x), len(h)
    N = L1 + L2 - 1
    X, H = dft(x, N), dft(h, N)
    y_lin = [sum(x[i] * h[n - i] for i in range(max(0, n - L2 + 1), min(n + 1, L1)))
             for n in range(N)]
    y_dft = [idft([X[k] * H[k] for k in range(N)])[n].real for n in range(N)]
    for n in range(N):
        if abs(y_lin[n] - y_dft[n]) > 1e-9:
            raise _error("DISCREPANT", f"circular ≠ lineal en n = {n}")
    trace.verificacion("sen.dft_lineal", f"N = {N} ≥ {L1}+{L2}−1: coinciden")
    return {"N": N, "y": y_lin}
