# SPDX-License-Identifier: MIT
"""CI-AN-37: amplitud del oscilador de cuadratura con limitador (``amplitud_cuadratura_limitador``).

Oráculos independientes:

* **Bessel** (Rd = 0): el fundamental de ``2·I_s·sinh(A sin θ/nV_T)`` es ``4·I_s·I₁(A/nV_T)``, así
  que ``G(A) = 4·I_s·I₁(A/nV_T)/A``; la amplitud se resuelve con ``mp.findroot`` y ``mp.besseli``.
* **mp.quad** (Rd > 0) con la corriente del limitador en forma explícita parametrizada por i
  (``v = i·Rd + nV_T·asinh(i/2I_s)``), sin el Newton del módulo, y la amplitud con ``findroot``.
* **Simulación** de las dos EDO de los integradores con ``scipy.solve_ivp`` (Radau, rtol 1e-10)
  desde 1 mV hasta el régimen; amplitud del fundamental de x₂ y periodo por cruces por cero.

Criterio de la simulación fijado antes de comparar: el error relativo de la amplitud y del periodo
ha de quedar por debajo de ``(R/Rn)·THD_i``, la distorsión que el limitador inyecta en x₂ tras el
filtrado del integrador (indicador declarado, no cota demostrada).
"""

from __future__ import annotations

import mpmath as mp
import numpy as np
import pytest
from scipy.integrate import solve_ivp
from scipy.interpolate import PchipInterpolator

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.cuadratura_amplitud import (
    amplitud_cuadratura_limitador,
    corriente_limitador,
)
from academic_core.domain.circuits.circuits.wien_amplitud import amplitud_cuadratura

mp.mp.dps = 40
IS, NVT = mp.mpf("1e-14"), mp.mpf("0.025852")


@pytest.mark.parametrize("rn", ["200000", "50000", "1000000"])
def test_rd_cero_contra_bessel(rn):
    r = amplitud_cuadratura_limitador("10000", "10e-9", rn)
    assert all(v[1] for v in r["verificacion"]), r["verificacion"]
    RN = mp.mpf(rn)
    # en logaritmos: la función es casi lineal en a (la exponencial del diodo hace fallar el corchete)
    A = mp.findroot(lambda a: mp.log(4 * IS * mp.besseli(1, a / NVT) / a) + mp.log(RN), mp.mpf("0.5"))
    assert abs(mp.mpf(str(r["A"])) / A - 1) < mp.mpf("1e-25")
    a1 = 10000 / RN
    assert abs(mp.mpf(str(r["f0"])) - mp.sqrt(1 - a1 ** 2) / (2 * mp.pi * mp.mpf("1e-4"))) < mp.mpf("1e-25")
    assert abs(mp.mpf(str(r["desfase_grados"])) - mp.degrees(mp.atan2(mp.sqrt(1 - a1 ** 2), a1))) < mp.mpf("1e-25")


def i_explicita(rd):
    return lambda i: i * rd + NVT * mp.asinh(i / (2 * IS))


@pytest.mark.parametrize("rd", ["50000", "10000"])
def test_rd_positiva_contra_mp_quad(rd):
    RD, RN = mp.mpf(rd), mp.mpf(200000)
    r = amplitud_cuadratura_limitador("10000", "10e-9", "200000", rd=rd)
    vi = i_explicita(RD)
    il = lambda v: (mp.sign(v) * mp.findroot(lambda i: vi(i) - abs(v), (mp.mpf(0), abs(v) / RD), solver="illinois")
                    if v else mp.mpf(0))
    G = lambda a: 4 / (mp.pi * a) * mp.quad(lambda t: il(a * mp.sin(t)) * mp.sin(t), [0, mp.pi / 2])
    A = mp.mpf(str(r["A"]))
    assert abs(G(A) * RN - 1) < mp.mpf("1e-15"), G(A) * RN
    for i in ("1e-9", "3e-6", "-2e-5"):
        v = vi(mp.mpf(i))
        assert abs(mp.mpf(str(corriente_limitador(mp.nstr(v, 45), rd))) / mp.mpf(i) - 1) < mp.mpf("1e-30")


def simulada(R, C, Rn, Rd):
    if Rd == 0:
        il = lambda v: 2e-14 * np.sinh(v / 0.025852)
    else:
        i = np.concatenate([np.linspace(0, 1e-7, 20001), np.geomspace(1e-7, 1.5 / Rd, 40001)[1:]])
        v = i * Rd + 0.025852 * np.arcsinh(i / 2e-14)
        tab = PchipInterpolator(np.concatenate([-v[:0:-1], v]), np.concatenate([-i[:0:-1], i]))
        il = lambda x: float(tab(x))
    tau = R * C

    def f(_t, x):
        return [(x[1] + R / Rn * x[0]) / tau, (-x[0] - R * il(x[1])) / tau]
    T = 2 * np.pi * tau / np.sqrt(1 - (R / Rn) ** 2)
    sol = solve_ivp(f, (0, 300 * T), [1e-3, 0], method="Radau", rtol=1e-10, atol=1e-13,
                    max_step=T / 100, dense_output=True)
    t = np.linspace(280 * T, 300 * T, 8000, endpoint=False)
    v = sol.sol(t)[1]
    c = np.where((v[:-1] < 0) & (v[1:] >= 0))[0]
    tc = t[c] - v[c] * (t[c + 1] - t[c]) / (v[c + 1] - v[c])
    Tm = np.mean(np.diff(tc))
    ph = 2 * np.pi * t / Tm
    m = (t >= tc[0]) & (t < tc[-1])                       # número entero de periodos medidos
    return 2 * np.hypot(np.mean((v * np.sin(ph))[m]), np.mean((v * np.cos(ph))[m])), Tm


@pytest.mark.parametrize("rd", ["0", "50000"])
def test_contra_simulacion(rd):
    r = amplitud_cuadratura_limitador("10000", "10e-9", "200000", rd=rd)
    A_sim, T_sim = simulada(10000.0, 10e-9, 200000.0, float(rd))
    crit = 10000 / 200000 * float(r["THD_corriente_limitador"])
    assert abs(A_sim / float(r["A"]) - 1) <= crit, (A_sim, r["A"], crit)
    assert abs(T_sim * float(r["f0"]) - 1) <= crit, (T_sim * float(r["f0"]), crit)


@pytest.mark.parametrize("args,kw,msg", [(("1e4", "1e-8", "1e4"), {}, "no hay oscilación"),
                                         (("1e4", "1e-8", "2e5"), dict(rd="3e5"), "no limita"),
                                         (("1e4", "1e-8", "2e14"), {}, "no arranca"),
                                         (("1e4", "0", "2e5"), {}, "positivos"),
                                         (("1e4", "1e-8", "2e5"), dict(rd="-1"), "Rd ≥ 0")])
def test_entradas_invalidas(args, kw, msg):
    with pytest.raises(EntradaInvalida, match=msg):
        amplitud_cuadratura_limitador(*args, **kw)


def test_sin_control_sigue_fallando_cerrado():
    with pytest.raises(EntradaInvalida, match="no queda determinada"):
        amplitud_cuadratura("10 kohm", "10 nF", "1.05")
