# SPDX-License-Identifier: MIT
"""CI-AN-36/37: ciclo límite con op-amp real (GBW, A0, slew rate, saturación) — ``ciclo_limite_opamp``.

Oráculo independiente: **transitorio** largo con ``scipy.solve_ivp`` (Radau, rtol 1e-9) desde 1 mV,
con **otras variables de estado** (``v_o`` en lugar de ``v_d``; la tensión de los diodos se obtiene
de ``v_o`` invirtiendo una tabla PCHIP de la forma explícita) y la saturación y el slew como
recorte del lado derecho (no como modos híbridos con eventos, que es lo que hace el módulo). La
amplitud del fundamental de ``v_o``, el pico y el periodo se miden en los 20 últimos periodos.

El caso con saturación se integra con RK45 (explícito) durante 60 periodos (Radau aborta con el recorte
discontinuo); todo transitorio comprueba ``sol.success``.

Tolerancia fijada antes de comparar: 1e-3 relativa en amplitud y periodo (la del transitorio del
oráculo con el recorte discontinuo, no la del módulo, cuyo error estimado h/2 es < 1e-5).

Comprobaciones metamórficas: SR y Vsat holgados no cambian nada; al subir el GBW el resultado se
acerca al ideal; con GBW insuficiente el oscilador no arranca y el módulo falla cerrado.
"""

from __future__ import annotations

import math

import numpy as np
import pytest
from scipy.integrate import solve_ivp
from scipy.interpolate import PchipInterpolator

from academic_core.domain.circuits.circuits.ciclo_limite_opamp import ciclo_limite_desfase, ciclo_limite_wien
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

IS, NVT = 1e-14, 0.025852


def tabla(Rg, Rf1, Rf2):
    vd = np.linspace(0, 1.0, 100001)
    i = vd / Rf2 + 2 * IS * np.sinh(vd / NVT)
    q = i * (Rg + Rf1) + vd
    sim = lambda a: np.concatenate([-a[:0:-1], a])
    return PchipInterpolator(sim(q), sim(vd)), (lambda d: d / Rf2 + 2 * IS * math.sinh(d / NVT))


def opamp(wt, a0, sr, vsat):
    def ritmo(vdif, vo):
        r = wt * vdif if a0 is None else wt / a0 * (a0 * vdif - vo)
        if sr is not None:
            r = max(-sr, min(sr, r))
        if vsat is not None and ((vo >= vsat and r > 0) or (vo <= -vsat and r < 0)):
            r = 0.0
        return r
    return ritmo


def medir(sol, T, n_fin=20, total=None, k=None):
    t = np.linspace(total - n_fin * T, total, 20000, endpoint=False)
    v = sol.sol(t)[k]
    c = np.where((v[:-1] < 0) & (v[1:] >= 0))[0]
    tc = t[c] - v[c] * (t[c + 1] - t[c]) / (v[c + 1] - v[c])
    Tm = (tc[-1] - tc[0]) / (len(tc) - 1)
    # proyección sobre un número ENTERO de periodos medidos (entre el primer y el último cruce):
    # una ventana de periodos nominales sesga el fundamental cuando el periodo real difiere
    tt = np.linspace(tc[0], tc[-1], 40001)
    vv = sol.sol(tt)[k]
    ph = 2 * np.pi * (tt - tc[0]) / Tm
    a = np.trapezoid(vv * np.sin(ph), tt) * 2 / (tc[-1] - tc[0])
    b = np.trapezoid(vv * np.cos(ph), tt) * 2 / (tc[-1] - tc[0])
    return np.hypot(a, b), np.max(np.abs(v)), Tm


def medir_muestras(t, v):
    c = np.where((v[:-1] < 0) & (v[1:] >= 0))[0]
    tc = t[c] - v[c] * (t[c + 1] - t[c]) / (v[c + 1] - v[c])
    Tm = (tc[-1] - tc[0]) / (len(tc) - 1)
    m = (t >= tc[0]) & (t <= tc[-1])
    tt, vv = t[m], v[m]
    ph = 2 * np.pi * (tt - tc[0]) / Tm
    a = np.trapezoid(vv * np.sin(ph), tt) * 2 / (tt[-1] - tt[0])
    b = np.trapezoid(vv * np.cos(ph), tt) * 2 / (tt[-1] - tt[0])
    return np.hypot(a, b), np.max(np.abs(v)), Tm


def wien_transitorio(R, C, Rg, Rf1, Rf2, gbw, a0=None, sr=None, vsat=None, periodos=300, metodo="Radau"):
    inv, i_de = tabla(Rg, Rf1, Rf2)
    ritmo = opamp(2 * np.pi * gbw, a0, sr, vsat)

    def f(_t, x):
        u1, vp, vo = x
        vm = i_de(float(inv(vo))) * Rg
        ic = (vo - u1 - vp) / R
        return [ic / C, (ic - vp / R) / C, ritmo(vp - vm, vo)]
    T = 2 * np.pi * R * C
    tot = periodos * T
    if metodo != "Radau":                               # explícito, sin salida densa (memoria)
        a = solve_ivp(f, (0, tot - 20 * T), [0, 1e-3, 0], method=metodo, rtol=1e-9, atol=1e-12,
                      max_step=T / 200)
        assert a.success, a.message
        te = np.linspace(tot - 20 * T, tot, 400001)
        b = solve_ivp(f, (te[0], tot), a.y[:, -1], method=metodo, rtol=1e-9, atol=1e-12,
                      max_step=T / 200, t_eval=te)
        assert b.success, b.message
        return medir_muestras(te, b.y[2])
    sol = solve_ivp(f, (0, tot), [0, 1e-3, 0], method=metodo, rtol=1e-9, atol=1e-12,
                    max_step=T / 200, dense_output=True)
    assert sol.success, sol.message                     # el oráculo no puede fallar en silencio
    return medir(sol, T, total=tot, k=2)


def desfase_transitorio(R, C, Rg, Rf1, Rf2, gbw, topologia="alta_impedancia", periodos=300):
    inv, i_de = tabla(Rg, Rf1, Rf2)                     # aquí la tabla da v_d desde Ψ = −U
    ritmo = opamp(2 * np.pi * gbw, None, None, None)

    def f(_t, x):
        u1, u2, u3, vo = x
        vd = float(inv(-(u1 + u2 + u3)))
        i = i_de(vd)
        v3 = vo - (u1 + u2 + u3)
        v2, v1 = v3 + u3, v3 + u3 + u2
        i3 = v3 / R if topologia == "alta_impedancia" else i
        i2 = i3 + v2 / R
        i1 = i2 + v1 / R
        vm = v3 - i * Rg
        return [i1 / C, i2 / C, i3 / C, ritmo(-vm, vo)]
    k = 1 if topologia == "alta_impedancia" else Rg / R
    T = 2 * np.pi * R * C * np.sqrt(3 * (k + 1))
    tot = periodos * T
    sol = solve_ivp(f, (0, tot), [1e-3, 0, 0, 0], method="Radau", rtol=1e-9, atol=1e-12,
                    max_step=T / 200, dense_output=True)
    assert sol.success, sol.message
    return medir(sol, T, total=tot, k=3)


W = ("10000", "16e-9", "10000", "15000", "10000")
WIEN = [dict(gbw="1e6"), dict(gbw="1e6", sr="0.02e6"), dict(gbw="3e5", a0="1e4"),
        ("10000", "16e-9", "10000", "25000", "10000", dict(gbw="1e6", vsat="3"))]


def _args(caso):
    return (W, caso) if isinstance(caso, dict) else (caso[:5], caso[5])


@pytest.mark.parametrize("caso", WIEN, ids=["gbw", "slew", "a0", "vsat"])
def test_wien_contra_transitorio_scipy(caso):
    args, kw = _args(caso)
    r = ciclo_limite_wien(*args, **kw)
    assert all(v[1] for v in r["verificacion"]), r["verificacion"]
    fl = {k: (None if v is None else float(v)) for k, v in kw.items()}
    if "vsat" in fl:     # Radau no resiste el recorte discontinuo; ciclo muy atractor (|μ| ≈ 4e-6)
        fl.update(periodos=60, metodo="RK45")
    A, pico, T = wien_transitorio(*map(float, args), fl.pop("gbw"), **fl)
    assert abs(A / r["A_fund"] - 1) < 1e-3, (A, r["A_fund"])
    assert abs(pico / r["Vout_pico"] - 1) < 1e-3, (pico, r["Vout_pico"])
    assert abs(T / r["T"] - 1) < 1e-3, (T, r["T"])


@pytest.mark.parametrize("topo,args", [("alta_impedancia", ("10000", "10e-9", "10000", "250000", "100000")),
                                       ("rg_ultima_r", ("10000", "10e-9", "4700", "160000", "60000"))])
def test_desfase_contra_transitorio_scipy(topo, args):
    r = ciclo_limite_desfase(*args, gbw="1e6", topologia=topo)
    assert all(v[1] for v in r["verificacion"]), r["verificacion"]
    A, pico, T = desfase_transitorio(*map(float, args), 1e6, topologia=topo)
    assert abs(A / r["A_fund"] - 1) < 1e-3, (A, r["A_fund"])
    assert abs(T / r["T"] - 1) < 1e-3, (T, r["T"])


def test_holguras_no_cambian_nada():
    a = ciclo_limite_wien(*W, gbw="1e6")
    b = ciclo_limite_wien(*W, gbw="1e6", sr="1e9", vsat="100")
    assert abs(b["A_fund"] / a["A_fund"] - 1) < 1e-9 and abs(b["T"] / a["T"] - 1) < 1e-9


def test_el_gbw_mayor_se_acerca_al_ideal():
    from academic_core.domain.circuits.circuits.wien_amplitud import amplitud_wien_diodos
    ideal = float(amplitud_wien_diodos(*W)["Vout_fundamental"])
    d = [abs(ciclo_limite_wien(*W, gbw=g)["A_fund"] - ideal) for g in ("2e5", "1e6", "3e6")]
    assert d[0] > d[1] > d[2], d


def test_slew_reduce_amplitud_y_frecuencia():
    a = ciclo_limite_wien(*W, gbw="1e6")
    b = ciclo_limite_wien(*W, gbw="1e6", sr="0.02e6")
    assert b["A_fund"] < a["A_fund"] and b["f"] < a["f"]


def test_gbw_insuficiente_falla_cerrado():
    with pytest.raises(EntradaInvalida, match="no oscila"):
        ciclo_limite_desfase("10000", "10e-9", "10000", "250000", "100000", gbw="1e5")


@pytest.mark.parametrize("kw,msg", [(dict(gbw="0"), "GBW positivo"), (dict(gbw="1e6", sr="-1"), "SR > 0"),
                                    (dict(gbw="1e6", a0="1"), "A0 > 1")])
def test_entradas_invalidas(kw, msg):
    with pytest.raises(EntradaInvalida, match=msg):
        ciclo_limite_wien(*W, **kw)


def test_no_limita_sin_vsat():
    with pytest.raises(EntradaInvalida, match="no limita"):
        ciclo_limite_wien("10000", "16e-9", "10000", "25000", "10000", gbw="1e6")
