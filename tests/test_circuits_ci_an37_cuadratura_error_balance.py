# SPDX-License-Identifier: MIT
"""CI-AN-37: tamaño del error del balance armónico de la cuadratura (``error_balance_cuadratura``).

El error del primer armónico ya no se acota con el indicador ``(R/Rn)·THD_i``: se **mide**
contra el ciclo límite exacto del mismo modelo (``ciclo_exacto_cuadratura``, disparo + RK4 con
error estimado h/2). Oráculos de ese ciclo exacto:

* **Transitorio scipy** (DOP853, rtol 1e-12) desde la sección del motor desplazada un 20 %,
  hasta el régimen (300 periodos); fundamental de x₂ sobre una ventana exacta de periodos enteros
  (cruces refinados con ``brentq`` sobre la salida densa: recortar la ventana a la malla da 5e-6).
  Tolerancia fijada antes: 1e-6 relativa (amplitud y periodo).
* **Ley de escala**: el balance de primer armónico es exacto en el límite ``R/Rn → 0``; su error
  relativo debe decrecer como ``(R/Rn)²`` (cociente entre 3 y 5 al dividir R/Rn por 2). Es una
  comprobación de orden, no una cota.

Lo que queda: el error informado es una diferencia calculada para los parámetros dados (con el
error numérico al lado), no una cota analítica válida para otros parámetros.
"""

from __future__ import annotations

import math

import numpy as np
import pytest
from scipy.integrate import solve_ivp

from academic_core.domain.circuits.circuits.ciclo_limite_opamp import (
    _i_limitador,
    ciclo_exacto_cuadratura,
    error_balance_cuadratura,
)
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

R, C = 10000.0, 10e-9


def transitorio(rn, rd, y0, periodos=300):
    tau, a1 = R * C, R / rn
    il = (lambda v: 2e-14 * math.sinh(v / 0.025852)) if rd == 0 else (
        lambda v: _i_explicita_inversa(v, rd))
    f = lambda _t, x: [(x[1] + a1 * x[0]) / tau, (-x[0] - R * il(x[1])) / tau]
    T = 2 * math.pi * tau / math.sqrt(1 - a1 * a1)
    a = solve_ivp(f, (0, (periodos - 20) * T), y0, method="DOP853", rtol=1e-12, atol=1e-14)
    assert a.success, a.message
    te = np.linspace(0, 20 * T, 200001)
    b = solve_ivp(f, (0, 20 * T), a.y[:, -1], method="DOP853", rtol=1e-12, atol=1e-14, t_eval=te,
                  dense_output=True)
    assert b.success, b.message
    v = b.y[1]
    c = np.where((v[:-1] < 0) & (v[1:] >= 0))[0]
    # cruces refinados sobre la salida densa (no por interpolación lineal de la malla)
    from scipy.optimize import brentq
    tc = np.array([brentq(lambda t: b.sol(t)[1], te[j], te[j + 1], xtol=1e-16) for j in c])
    Tm = (tc[-1] - tc[0]) / (len(tc) - 1)
    # ventana EXACTA entre el primer y el último cruce (no recortada a la malla)
    tt = np.linspace(tc[0], tc[-1], 400001)
    vv = b.sol(tt)[1]
    ph = 2 * np.pi * (tt - tc[0]) / Tm
    s = np.trapezoid(vv * np.sin(ph), tt) * 2 / (tc[-1] - tc[0])
    k = np.trapezoid(vv * np.cos(ph), tt) * 2 / (tc[-1] - tc[0])
    return math.hypot(s, k), Tm


def _i_explicita_inversa(v, rd):
    """i(v) con bisección pura sobre la forma explícita v(i) (sin el Newton del módulo)."""
    a = abs(v)
    lo, hi = 0.0, a / rd
    for _ in range(80):
        m = (lo + hi) / 2
        if m * rd + 0.025852 * math.asinh(m / 2e-14) < a:
            lo = m
        else:
            hi = m
    return math.copysign((lo + hi) / 2, v)


@pytest.mark.parametrize("rn,rd", [(200000.0, 0.0), (200000.0, 50000.0), (50000.0, 0.0)])
def test_ciclo_exacto_contra_transitorio_scipy(rn, rd):
    ex = ciclo_exacto_cuadratura(str(R), str(C), str(rn), rd=str(rd))
    assert all(v[1] for v in ex["verificacion"]), ex["verificacion"]
    y0 = [1.2 * ex["estado_seccion"][0], 0.0]
    A, T = transitorio(rn, rd, y0)
    assert abs(A / ex["A_fund"] - 1) < 1e-6, (A, ex["A_fund"])
    assert abs(T / ex["T"] - 1) < 1e-6, (T, ex["T"])


def test_error_del_balance_escala_con_el_cuadrado_del_amortiguamiento():
    e = [error_balance_cuadratura(str(R), str(C), str(rn)) for rn in ("400000", "800000")]
    assert all(all(v[1] for v in x["verificacion"]) for x in e)
    qa = e[0]["error_relativo_A"] / e[1]["error_relativo_A"]
    qf = e[0]["error_relativo_f"] / e[1]["error_relativo_f"]
    assert 3 < qa < 5 and 3 < qf < 5, (qa, qf)


def test_error_medido_y_su_signo():
    r = error_balance_cuadratura(str(R), str(C), "200000")
    assert all(v[1] for v in r["verificacion"]), r["verificacion"]
    # el balance subestima la amplitud y sobrestima la frecuencia en este modelo
    assert -1e-2 < r["error_relativo_A"] < 0 < r["error_relativo_f"] < 1e-2
    assert r["error_numerico_A"] < 1e-8


def test_fuera_de_dominio_falla_cerrado():
    with pytest.raises(EntradaInvalida, match="dominio"):
        ciclo_exacto_cuadratura("10000", "10e-9", "10000")
