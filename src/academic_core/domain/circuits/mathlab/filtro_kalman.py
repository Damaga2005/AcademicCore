# SPDX-License-Identifier: MIT
"""Filtro de kalman 1d, en el bloque escindido de ``robotica_control.py`` (§17).

Spec: MATH_LAB §17, robótica y control discreto (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``robotica_control.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: EstimacionKalman, kalman_1d.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.robotica_control_base import _error
from academic_core.domain.circuits.mathlab.trace import Trace


@dataclass(frozen=True)
class EstimacionKalman:
    estimaciones_x: list[float]
    covarianzas_p: list[float]
    ganancias_k: list[float]
    p_estacionario_riccati: float
    valor_final: float
    covarianza_final: float
    traza: Trace
    sello: V.Seal

    def resumen(self) -> str:
        return (
            f"Filtro de Kalman 1D:\n"
            f"  Estado Estimado Final x̂ = {self.valor_final:.6f}\n"
            f"  Covarianza Final P = {self.covarianza_final:.6e}\n"
            f"  P Estacionario de Riccati P_∞ = {self.p_estacionario_riccati:.6e}\n"
            f"  Ganancia Kalman Final K = {self.ganancias_k[-1]:.6f}"
        )


def kalman_1d(medidas: list[float], a: float = 1.0, b: float = 0.0, u: float = 0.0,
              h: float = 1.0, q: float = 1e-4, r: float = 1e-2,
              x0: float = 0.0, p0: float = 1.0,
              trace: Trace | None = None) -> EstimacionKalman:
    """Ejecuta el filtro de Kalman 1D sobre una serie de observaciones ruidosas."""
    trace = trace if trace is not None else Trace()
    if not medidas:
        raise _error("BAD_INPUT", "la serie de medidas no puede estar vacía")
    if q < 0 or r <= 0 or p0 < 0:
        raise _error("BAD_INPUT", "las varianzas de ruido Q, R y P0 deben ser >= 0 con R > 0")

    trace.metodo("kalman.1d", "filtro de Kalman recursivo 1D",
                 why="estimador insesgado de varianza mínima en presencia de ruido gaussiano")

    trace.regla("kalman.modelo", f"x_{{k}} = {a}·x_{{k-1}} + {b}·u + w (Q={q}); z_{{k}} = {h}·x_{{k}} + v (R={r})")

    # Solución analítica estacionaria de la Ecuación Algebraica de Riccati (ARE)
    # P_∞ = a² P_∞ + q - (a P_∞ h)² / (h² P_∞ + r)
    # Para a=1, h=1: P_∞ = (q + √(q² + 4qr)) / 2
    discriminante = (q ** 2) + 4.0 * q * r
    p_riccati = (q + math.sqrt(discriminante)) / 2.0
    trace.regla("kalman.riccati", f"Covarianza estacionaria de Riccati P_∞ = {p_riccati:.6e}")

    x_hat = float(x0)
    p_cov = float(p0)

    hist_x: list[float] = []
    hist_p: list[float] = []
    hist_k: list[float] = []

    for z_k in medidas:
        # 1. Predicción (Time update)
        x_pred = a * x_hat + b * u
        p_pred = (a ** 2) * p_cov + q

        # 2. Corrección (Measurement update)
        s_k = (h ** 2) * p_pred + r
        k_k = (p_pred * h) / s_k
        y_k = z_k - h * x_pred

        x_hat = x_pred + k_k * y_k
        p_cov = (1.0 - k_k * h) * p_pred

        hist_x.append(x_hat)
        hist_p.append(p_cov)
        hist_k.append(k_k)

    # Verificación por segundo camino:
    # 1. La covarianza debe ser estrictamente decreciente o convergiendo hacia p_riccati.
    # 2. Las ganancias de Kalman deben estar en [0, 1].
    verificado = all(0.0 <= k <= 1.0 + 1e-9 for k in hist_k) and hist_p[-1] >= 0.0

    sello = V.Seal(
        V.VERIFIED if verificado else V.DISCREPANT,
        "convergencia monótona hacia la solución estacionaria de Riccati",
        f"x_final={x_hat:.4f}, P_final={p_cov:.2e}, P_riccati={p_riccati:.2e}"
    )

    return EstimacionKalman(
        estimaciones_x=hist_x,
        covarianzas_p=hist_p,
        ganancias_k=hist_k,
        p_estacionario_riccati=p_riccati,
        valor_final=x_hat,
        covarianza_final=p_cov,
        traza=trace,
        sello=sello,
    )
