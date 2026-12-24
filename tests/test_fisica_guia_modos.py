# SPDX-License-Identifier: MIT
"""Guía rectangular en cualquier modo TEmn/TMmn, contra una integración numérica del vector de Poynting.

El oráculo no usa las fórmulas del motor para la potencia ni para los campos transversales: parte solo del
campo longitudinal y saca los demás con derivadas numéricas (ecuaciones de Maxwell en la guía).
Vale para los ocho modos y la guía de abajo; no prueba otros medios ni frecuencias bajo el corte.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

from academic_core.application import physics_desk as P

OP = "calculadora_guia_ones_rectangular_i_slab"


@pytest.mark.parametrize("modo", ["TE10", "TE20", "TE01", "TE11", "TE21", "TM11", "TM21", "TM12"])
def test_potencia_y_campos_del_modo(modo):
    f = 2.5e10
    entrada = dict(P.datos(OP, "TE10"), modo_operacion=modo, frecuencia_hz=f)
    r = P._run(OP, entrada)
    assert r.ok
    v = r.valores
    a, b, m, n = 0.05, 0.02, int(modo[2]), int(modo[3])
    c, mu = 3e8, 4e-7 * math.pi
    eps, w = 1 / (mu * c * c), 2 * math.pi * f
    x, y = np.linspace(0, a, 801), np.linspace(0, b, 801)
    gx_, gy_ = np.meshgrid(x, y, indexing="ij")
    kc2 = (m * math.pi / a) ** 2 + (n * math.pi / b) ** 2
    beta = math.sqrt((w / c) ** 2 - kc2)
    if modo.startswith("TE"):
        largo = v["Hz_pico_A_m"] * np.cos(m * np.pi * gx_ / a) * np.cos(n * np.pi * gy_ / b)
        dx, dy = np.gradient(largo, x, y, edge_order=2)
        ex, ey, hx, hy = w * mu / kc2 * dy, -w * mu / kc2 * dx, -beta / kc2 * dx, -beta / kc2 * dy
    else:
        largo = v["Ez_pico_V_m"] * np.sin(m * np.pi * gx_ / a) * np.sin(n * np.pi * gy_ / b)
        dx, dy = np.gradient(largo, x, y, edge_order=2)
        ex, ey, hx, hy = -beta / kc2 * dx, -beta / kc2 * dy, w * eps / kc2 * dy, -w * eps / kc2 * dx
    s = ex * hy - ey * hx
    potencia = (((s[1:, 1:] + s[:-1, 1:] + s[1:, :-1] + s[:-1, :-1]) / 4).sum() * (x[1] - x[0]) * (y[1] - y[0])) / 2
    # 1e-3: error de las derivadas y la suma con 801 puntos por lado
    assert abs(potencia) == pytest.approx(v["potencia_W"], rel=1e-3)
    assert np.hypot(ex, ey).max() == pytest.approx(v["E0_pico_V_m"], rel=1e-3)
    escala = max(abs(hx).max(), abs(hy).max())
    assert abs(hx).max() == pytest.approx(v["Hx_pico_A_m"], abs=1e-3 * escala)
    assert abs(hy).max() == pytest.approx(v["Hy_pico_A_m"], abs=1e-3 * escala)
