# SPDX-License-Identifier: MIT
"""CI-AN-37: amplitud del oscilador de desfase RC con diodos y cuadratura no determinada.

Oráculos independientes:

* **Simulación**: la escalera de tres RC de paso alto con el amplificador inversor limitado por
  diodos, integrada con ``scipy.solve_ivp`` (Radau, rtol 1e-10) desde 1 mV hasta el régimen
  permanente (400 periodos). La tensión de la última etapa, que es implícita, se obtiene
  invirtiendo una tabla construida en **forma explícita** en ``v_d``. No usa el Newton ni la
  cuadratura del módulo. La amplitud del fundamental de la entrada del amplificador se mide en
  los 20 últimos periodos.
* **Balance armónico** recalculado con ``mp.quad`` y ``findroot``.

Criterio fijado antes de comparar (el mismo que en CI-AN-36): error relativo en la amplitud por
debajo de la THD de la salida que informa el módulo. Es un indicador declarado, no una cota.

Cuadratura: con integradores ideales y una no linealidad sin memoria, la amplitud no queda
determinada; ``amplitud_cuadratura`` debe fallar cerrado (prueba en
test_circuits_ci_an37_cuadratura_limitador.py).
"""

from __future__ import annotations

import mpmath as mp
import numpy as np
import pytest
from scipy.integrate import solve_ivp
from scipy.interpolate import PchipInterpolator

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.wien_amplitud import amplitud_desfase_diodos

mp.mp.dps = 40
CASO = ("10000", "10e-9", "10000", "250000", "100000")


def amplitud_simulada(R, C, Rg, Rf1, Rf2, Is=1e-14, n=1, Vt=0.025852, R3=None, T=None):
    R3 = R if R3 is None else R3                           # resistencia a masa (real o virtual) de la 3.ª etapa
    vd = np.linspace(0, 1.2, 200001)
    i = vd / Rf2 + 2 * Is * np.sinh(vd / (n * Vt))
    v3, q = i * Rg, i * (Rg + Rf1) + vd                    # q = v3 + |v_out|(v3)
    inv = PchipInterpolator(np.concatenate([-q[:0:-1], q]), np.concatenate([-v3[:0:-1], v3]))

    def f(_t, u):                                          # u = tensiones de C1, C2, C3
        v3_ = float(inv(-(u[0] + u[1] + u[2])))            # v_out = −g(v3) = v3 + u1 + u2 + u3
        v2 = v3_ + u[2]
        v1 = v2 + u[1]
        i3 = v3_ / R3
        i2 = v2 / R + i3
        i1 = v1 / R + i2
        return [i1 / C, i2 / C, i3 / C]
    T = 2 * np.pi * R * C * np.sqrt(6) if T is None else T
    sol = solve_ivp(f, (0, 400 * T), [1e-3, 0, 0], method="Radau", rtol=1e-10, atol=1e-13,
                    max_step=T / 50, dense_output=True)
    t = np.linspace(380 * T, 400 * T, 8000, endpoint=False)
    v = np.array([float(inv(-x)) for x in sol.sol(t).sum(axis=0)])
    c = np.where((v[:-1] < 0) & (v[1:] >= 0))[0]
    tc = t[c] - v[c] * (t[c + 1] - t[c]) / (v[c + 1] - v[c])
    Tm = np.mean(np.diff(tc))
    ph = 2 * np.pi * t / Tm
    m = (t >= tc[0]) & (t < tc[-1])                       # número entero de periodos medidos
    return 2 * np.hypot(np.mean((v * np.sin(ph))[m]), np.mean((v * np.cos(ph))[m])), Tm / T


def test_amplitud_contra_simulacion_de_la_escalera():
    r = amplitud_desfase_diodos(*CASO)
    assert all(v[1] for v in r["verificacion"]), r["verificacion"]
    A = float(r["A_entrada"])
    A_sim, _ratio = amplitud_simulada(*map(float, CASO))
    assert abs(A_sim / A - 1) <= float(r["THD_salida"]), (A, A_sim, float(r["THD_salida"]))


def test_balance_armonico_con_mp_quad():
    _r, _c, rg, rf1, rf2 = (mp.mpf(x) for x in CASO)
    IS, NVT = mp.mpf("1e-14"), mp.mpf("0.025852")
    r = amplitud_desfase_diodos(*CASO)
    A = mp.mpf(str(r["A_entrada"]))

    def g(v):
        i = v / rg
        if i == 0:
            return mp.mpf(0)
        d = mp.findroot(lambda d: d / rf2 + 2 * IS * mp.sinh(d / NVT) - i,
                        mp.sign(i) * min(abs(i) * rf2, NVT * mp.log(abs(i) / (2 * IS) + 1)))
        return i * rf1 + d
    n_a = 4 / (mp.pi * A) * mp.quad(lambda th: g(A * mp.sin(th)) * mp.sin(th), [0, mp.pi / 4, mp.pi / 2])
    assert abs(n_a - 29) < mp.mpf("1e-9"), n_a
    assert abs(r["Vout_fundamental"] / r["A_entrada"] - 29) < 1e-9
    assert abs(float(r["f0"]) - 1 / (2 * np.pi * 10000 * 10e-9 * np.sqrt(6))) < 1e-9


@pytest.mark.parametrize("args,msg", [(("1e4", "1e-8", "1e4", "200000", "80000"), "no arranca"),
                                      (("1e4", "1e-8", "1e4", "300000", "80000"), "no limita"),
                                      (("1e4", "0", "1e4", "250000", "80000"), "positivos")])
def test_entradas_invalidas(args, msg):
    with pytest.raises(EntradaInvalida, match=msg):
        amplitud_desfase_diodos(*args)


# El fallo cerrado de amplitud_cuadratura se comprueba en
# test_circuits_ci_an37_cuadratura_limitador.py::test_sin_control_sigue_fallando_cerrado.


# --- topología: la última R de la escalera (k·R) -------------------------------------------------
# Oráculo de la red: sistema nodal 3×3 complejo resuelto con mpmath y la frecuencia de fase 180°
# buscada con findroot, sin la fórmula cerrada del módulo.

def red_nodal(R, C, R3, w):
    s = 1j * w
    Y = mp.matrix([[2 * s * C + 1 / R, -s * C, 0], [-s * C, 2 * s * C + 1 / R, -s * C],
                   [0, -s * C, s * C + 1 / R3]])
    b = mp.matrix([s * C, 0, 0])                        # v_in = 1 por C1
    return mp.lu_solve(Y, b)[2]


TOPOS = [("alta_impedancia", ("10000", "10e-9", "10000", "250000", "100000"), lambda R, Rg: R),
         ("rg_ultima_r", ("10000", "10e-9", "4700", "160000", "60000"), lambda R, Rg: Rg),
         ("rg_ultima_r", ("10000", "10e-9", "22000", "400000", "300000"), lambda R, Rg: Rg),
         ("rg_carga", ("10000", "10e-9", "47000", "1300000", "300000"), lambda R, Rg: R * Rg / (R + Rg))]


@pytest.mark.parametrize("topo,args,r3", TOPOS)
def test_red_cargada_contra_nodal_mpmath(topo, args, r3):
    r = amplitud_desfase_diodos(*args, topologia=topo)
    assert all(v[1] for v in r["verificacion"]), r["verificacion"]
    R, C, Rg = (mp.mpf(x) for x in args[:3])
    R3 = r3(R, Rg)
    w0 = 1 / (R * C * mp.sqrt(6))                       # arranque: el valor sin carga
    w = mp.findroot(lambda w: mp.im(red_nodal(R, C, R3, w)), w0)
    h = red_nodal(R, C, R3, w)
    assert mp.re(h) < 0                                   # 180°: inversor + red = 360°
    assert abs(mp.mpf(str(r["f0"])) / (w / (2 * mp.pi)) - 1) < mp.mpf("1e-30")
    assert abs(mp.mpf(str(r["ganancia_necesaria"])) * abs(h) - 1) < mp.mpf("1e-30")
    assert abs(r["Vout_fundamental"] / r["A_entrada"] - r["ganancia_necesaria"]) < 1e-9


def test_rg_como_ultima_r_igual_a_r_coincide_con_alta_impedancia():
    a = amplitud_desfase_diodos(*CASO)
    b = amplitud_desfase_diodos(*CASO, topologia="rg_ultima_r")
    assert a["A_entrada"] == b["A_entrada"] and a["f0"] == b["f0"]


def test_amplitud_cargada_contra_simulacion():
    args = ("10000", "10e-9", "4700", "160000", "60000")
    r = amplitud_desfase_diodos(*args, topologia="rg_ultima_r")
    R, C, Rg, Rf1, Rf2 = map(float, args)
    A_sim, _ = amplitud_simulada(R, C, Rg, Rf1, Rf2, R3=Rg, T=1 / float(r["f0"]))
    assert abs(A_sim / float(r["A_entrada"]) - 1) <= float(r["THD_salida"]), (A_sim, r["A_entrada"])


def test_vsat_falla_cerrado_y_no_interfiere_si_sobra():
    r = amplitud_desfase_diodos(*CASO)
    pico = r["Vout_pico"]
    with pytest.raises(EntradaInvalida, match="saturaría"):
        amplitud_desfase_diodos(*CASO, vsat=str(pico * 9 / 10))
    assert amplitud_desfase_diodos(*CASO, vsat="13")["A_entrada"] == r["A_entrada"]
    with pytest.raises(EntradaInvalida, match="Vsat positiva"):
        amplitud_desfase_diodos(*CASO, vsat="0")


def test_topologia_desconocida():
    with pytest.raises(EntradaInvalida, match="topologia"):
        amplitud_desfase_diodos(*CASO, topologia="seguidor")
