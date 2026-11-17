# SPDX-License-Identifier: MIT
"""CI-AN-36: amplitud del oscilador de Wien estabilizada con diodos (``wien_amplitud``).

Oráculos independientes:

* **No linealidad estática** ``g(v+)``: escrita en ``mpmath`` en forma **explícita** tomando como
  parámetro la tensión de los diodos ``v_d`` (``i = v_d/Rf2 + 2·Is·sinh(v_d/nV_T)``, ``v+ = i·Rg``,
  ``v_out = v+ + i·Rf1 + v_d``), sin la resolución de Newton del módulo.
* **Simulación del oscilador**: la EDO del puente (dos condensadores) con la ``g`` interpolada
  (PCHIP sobre 200 001 puntos de la forma explícita) e integrada con ``scipy.solve_ivp`` (Radau,
  rtol 1e-10) desde 1 mV hasta el régimen permanente (300 periodos). La amplitud del fundamental de
  ``v+`` se mide en los 20 últimos periodos, proyectando sobre el periodo medido por los cruces.

Criterio fijado antes de comparar: el balance armónico es una aproximación de primer armónico,
y su error relativo en la amplitud ha de quedar por debajo de la THD de ``g(A·sin θ)`` que
informa el propio módulo. Es un indicador declarado, no una cota demostrada.

Alcance: op-amp ideal sin saturación ni GBW, diodos de Shockley iguales, sin deriva con T.
"""

from __future__ import annotations

from decimal import Decimal

import mpmath as mp
import numpy as np
import pytest
from scipy.integrate import solve_ivp
from scipy.interpolate import PchipInterpolator

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.wien_amplitud import amplitud_wien_diodos, salida_estatica

mp.mp.dps = 40
IS, N, VT = mp.mpf("1e-14"), 1, mp.mpf("0.025852")


@pytest.mark.parametrize("rg,rf1,rf2", [("10000", "15000", "10000"), ("2200", "1800", "4700"),
                                        ("10000", "0", "30000")])
@pytest.mark.parametrize("vd", ["0", "0.05", "0.3", "0.55", "0.7", "-0.62"])
def test_salida_estatica_contra_forma_explicita(rg, rf1, rf2, vd):
    d = mp.mpf(vd)
    i = d / mp.mpf(rf2) + 2 * IS * mp.sinh(d / (N * VT))
    vp = i * mp.mpf(rg)
    vo = vp + i * mp.mpf(rf1) + d
    g = salida_estatica(mp.nstr(vp, 45), rg, rf1, rf2)
    assert abs(mp.mpf(str(g)) - vo) <= mp.mpf("1e-30") * max(1, abs(vo))


def g_explicita(Rg, Rf1, Rf2, Is=1e-14, n=1, Vt=0.025852):
    vd = np.linspace(0, 1.2, 200001)
    i = vd / Rf2 + 2 * Is * np.sinh(vd / (n * Vt))
    vp, vo = i * Rg, i * Rg + i * Rf1 + vd
    return PchipInterpolator(np.concatenate([-vp[:0:-1], vp]), np.concatenate([-vo[:0:-1], vo]))


def amplitud_simulada(R, C, Rg, Rf1, Rf2):
    g = g_explicita(Rg, Rf1, Rf2)

    def f(_t, x):
        vc1, vp = x
        i = (g(vp) - vp - vc1) / R
        return [i / C, (i - vp / R) / C]
    T = 2 * np.pi * R * C
    sol = solve_ivp(f, (0, 300 * T), [0, 1e-3], method="Radau", rtol=1e-10, atol=1e-13,
                    max_step=T / 50, dense_output=True)
    t = np.linspace(280 * T, 300 * T, 8000, endpoint=False)
    v = sol.sol(t)[1]
    c = np.where((v[:-1] < 0) & (v[1:] >= 0))[0]
    tc = t[c] - v[c] * (t[c + 1] - t[c]) / (v[c + 1] - v[c])
    Tm = np.mean(np.diff(tc))
    ph = 2 * np.pi * t / Tm
    m = (t >= tc[0]) & (t < tc[-1])                       # número entero de periodos medidos
    return 2 * np.hypot(np.mean((v * np.sin(ph))[m]), np.mean((v * np.cos(ph))[m]))


@pytest.mark.parametrize("args", [("10000", "16e-9", "10000", "15000", "10000"),
                                  ("10000", "16e-9", "10000", "18000", "4000")])
def test_amplitud_contra_simulacion_del_oscilador(args):
    r = amplitud_wien_diodos(*args)
    assert all(v[1] for v in r["verificacion"]), r["verificacion"]
    A = float(r["A_vmas"])
    A_sim = amplitud_simulada(*map(float, args))
    assert abs(A_sim / A - 1) <= float(r["THD_salida"]), (A, A_sim, float(r["THD_salida"]))


def test_limites_de_n_y_frecuencia():
    r = amplitud_wien_diodos("10000", "16e-9", "10000", "15000", "10000")
    assert r["Av0"] == Decimal("3.5") and r["Av_inf"] == Decimal("2.5")
    assert abs(float(r["f0"]) - 1 / (2 * np.pi * 10000 * 16e-9)) < 1e-9
    assert r["dN_dA"] < 0
    # la salida fundamental es 3·A (balance N(A) = 3)
    assert abs(r["Vout_fundamental"] / r["A_vmas"] - 3) < Decimal("1e-12")


def test_escalar_r_y_c_solo_cambia_f0():
    a = amplitud_wien_diodos("10000", "16e-9", "10000", "15000", "10000")
    b = amplitud_wien_diodos("1000", "1.6e-9", "10000", "15000", "10000")
    assert a["A_vmas"] == b["A_vmas"]
    assert abs(b["f0"] / a["f0"] - 100) < Decimal("1e-30")


@pytest.mark.parametrize("args,msg", [(("1e4", "1e-8", "1e4", "10000", "10000"), "no arranca"),
                                      (("1e4", "1e-8", "1e4", "25000", "10000"), "no limita"),
                                      (("0", "1e-8", "1e4", "15000", "10000"), "positivos"),
                                      (("1e4", "1e-8", "1e4", "-1", "10000"), "positivos")])
def test_entradas_invalidas(args, msg):
    with pytest.raises(EntradaInvalida, match=msg):
        amplitud_wien_diodos(*args)


@pytest.mark.parametrize("args", [("10000", "16e-9", "10000", "15000", "10000"),
                                  ("1000", "100e-9", "10000", "12000", "30000")])
def test_balance_armonico_con_cuadratura_y_raiz_de_mpmath(args):
    """N(A) del módulo = 3 recalculado con mp.quad y findroot (otra cuadratura, otro resolvedor)."""
    _r, _c, rg, rf1, rf2 = (mp.mpf(x) for x in args)
    r = amplitud_wien_diodos(*args)
    A = mp.mpf(str(r["A_vmas"]))

    def g(vp):
        i = vp / rg
        vd = mp.findroot(lambda d: d / rf2 + 2 * IS * mp.sinh(d / (N * VT)) - i, mp.mpf(0) if i == 0 else
                         mp.sign(i) * min(abs(i) * rf2, N * VT * mp.log(abs(i) / (2 * IS) + 1)))
        return vp + i * rf1 + vd
    n_a = 4 / (mp.pi * A) * mp.quad(lambda th: g(A * mp.sin(th)) * mp.sin(th), [0, mp.pi / 4, mp.pi / 2])
    assert abs(n_a - 3) < mp.mpf("1e-10"), n_a
    b3 = 4 / mp.pi * mp.quad(lambda th: g(A * mp.sin(th)) * mp.sin(3 * th), [0, mp.pi / 4, mp.pi / 2])
    assert abs(mp.mpf(str(dict(r["armonicos_salida"])[3])) - b3) < mp.mpf("1e-10") * abs(b3)


def test_vsat_falla_cerrado_si_la_salida_la_alcanza():
    args = ("10000", "16e-9", "10000", "15000", "10000")
    r = amplitud_wien_diodos(*args)
    with pytest.raises(EntradaInvalida, match="saturaría"):
        amplitud_wien_diodos(*args, vsat=str(r["Vout_pico"] * Decimal("0.99")))
    assert amplitud_wien_diodos(*args, vsat="13")["A_vmas"] == r["A_vmas"]
