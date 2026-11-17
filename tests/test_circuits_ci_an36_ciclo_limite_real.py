# SPDX-License-Identifier: MIT
"""CI-AN-36/37: macromodelo de op-amp (polo secundario, Rin, Rcm, Ro, recuperación) — ``ciclo_limite_real``.

Oráculos independientes:

* **Ruta anterior** (``ciclo_limite_opamp``, ``v_d`` como estado y realimentación explícita): sin
  los efectos nuevos, la ruta generalizada (``v_d`` algebraica, resuelta por Newton) debe coincidir
  a 1e-8 relativo.
* **Transitorio scipy con nudos resueltos por un Newton 3×3 propio** (jacobiano analítico escrito
  aparte) desde las KCL de los tres nudos (salida,
  v₋ y el nudo interior entre Rf1 y Rf2∥D), sin las reducciones del módulo. La saturación y la
  recuperación se integran por **segmentos con eventos** de ``solve_ivp`` (Radau, rtol 1e-10):
  lineal → saturado (|x| = Vsat) → recuperando (duración t_rec) → lineal. Se arranca un 5 % fuera
  de la sección del motor y se integra hasta el régimen. Tolerancia: 1e-5 en la amplitud del
  fundamental y 1e-6 en el periodo, fijada tras corregir un sesgo de ventana del oráculo
  (antes 1e-4). Los Ro de prueba son grandes para que su efecto (+0,5 % y +0,3 %) la supere.
* **Metamórficas**: f2 → ∞, Ro → 0, Rin → ∞ y t_rec → 0 recuperan el modelo sin el efecto; un
  t_rec mayor alarga el periodo.
"""

from __future__ import annotations

import math

import numpy as np
import pytest
from scipy.integrate import solve_ivp

from academic_core.domain.circuits.circuits.ciclo_limite_opamp import ciclo_limite_desfase, ciclo_limite_wien
from academic_core.domain.circuits.circuits.ciclo_limite_real import ciclo_limite_desfase_real, ciclo_limite_wien_real
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

IS, NVT = 1e-14, 0.025852
W = ("10000", "16e-9", "10000", "15000", "10000")
WS = ("10000", "16e-9", "10000", "25000", "10000")
DF = ("10000", "10e-9", "10000", "250000", "100000")
DG = ("10000", "10e-9", "4700", "160000", "60000")
idio = lambda v: 2 * IS * math.sinh(max(-700.0, min(700.0, v / NVT)))   # acotado: fsolve explora lejos


def newton3(F, J, z0):
    """Newton 3×3 con jacobiano analítico (sustituye a fsolve). Amortigua solo lejos de la raíz;
    converge por tamaño de paso (cerca de la raíz el residuo ya no baja por redondeo)."""
    z = np.array(z0, float)
    for _ in range(50):
        f = np.array(F(z))
        n0 = np.max(np.abs(f))
        dz = np.linalg.solve(np.array(J(z)), -f)
        lam = 1.0
        if n0 > 1e-9:
            while lam > 1e-6 and np.max(np.abs(F(z + lam * dz))) >= n0:
                lam /= 2
        z = z + lam * dz
        if np.max(np.abs(lam * dz)) < 1e-14 * max(1.0, np.max(np.abs(z))):
            return z
    raise AssertionError("el oráculo nodal no converge")


def gdio(v):
    return 2 * IS * math.cosh(max(-700.0, min(700.0, v / NVT))) / NVT


def _p(kw):
    g = lambda k, d=None: None if kw.get(k, d) is None else float(kw.get(k, d))
    lado = lambda k, d=None: (g(k + "_mas") if kw.get(k + "_mas") is not None else g(k, d),
                              g(k + "_menos") if kw.get(k + "_menos") is not None else g(k, d))
    vs = lado("vsat")
    return dict(wt=2 * math.pi * float(kw["gbw"]), a0=g("a0"), sr=lado("sr"),
                vsat=None if vs[0] is None else vs, trec=lado("t_rec", 0),
                gn=float(kw.get("dib_menos_dvcm", 0)),
                icm=0.0 if kw.get("cmrr_db") is None else 10 ** (-float(kw["cmrr_db"]) / 20),
                dcm=float(kw.get("ib_cruce_menos", 0)), vx=float(kw.get("vcm_cruce", 0)),
                vw=float(kw.get("vcm_ancho_cruce", 1)),
                w2=None if kw.get("f2") is None else 2 * math.pi * float(kw["f2"]), ro=float(kw.get("ro", 0)),
                gin=0.0 if kw.get("rin") is None else 1 / float(kw["rin"]),
                gcm=0.0 if kw.get("rcm") is None else 1 / float(kw["rcm"]),
                ibm=float(kw.get("ib_menos", 0)), vos=float(kw.get("vos", 0)))


def _libre(p, vdif, x):
    vdif = vdif + p["vos"]
    r = p["wt"] * vdif if p["a0"] is None else p["wt"] / p["a0"] * (p["a0"] * vdif - x)
    if p["sr"][0] is not None:
        r = max(-p["sr"][1], min(p["sr"][0], r))
    return r


def oraculo(nudos, deriv, ix, y0, T, p, periodos, salida_k):
    """Transitorio híbrido por segmentos con eventos; devuelve (A_fund, periodo) de v_o."""
    t, y, modo = 0.0, np.array(y0, float), 0
    ts, vs = [], []
    tfin = periodos * T
    while t < tfin:
        if modo == 0:
            evs = []
            if p["vsat"] is not None:                              # un evento por raíl
                for sg, vl in ((1, p["vsat"][0]), (-1, p["vsat"][1])):
                    e = lambda _t, z, sg=sg, vl=vl: sg * z[ix] - vl
                    e.terminal, e.direction = True, 1
                    evs.append(e)
        elif abs(modo) == 1:
            s = modo
            e = lambda _t, z, s=s: s * deriv(z, 0)[ix]                 # deja de empujar hacia fuera
            e.terminal, e.direction = True, -1
            evs = [e]
        fin = min(tfin, t + p["trec"][0 if modo > 0 else 1]) if abs(modo) == 2 else tfin
        sol = solve_ivp(lambda _t, z: deriv(z, modo), (t, fin), y, method="Radau", rtol=1e-10,
                        atol=1e-12, max_step=T / 100, events=evs if abs(modo) != 2 else None,
                        dense_output=True)
        assert sol.success, sol.message
        t_ini = max(t, tfin - 12 * T)                     # solo se muestrea la ventana final
        if sol.t[-1] > t_ini:
            tt = np.linspace(t_ini, sol.t[-1], max(3, int((sol.t[-1] - t_ini) / T * 4000)))
            ts.extend(tt.tolist())
            vs.extend(salida_k(sol.sol(tt)).tolist())
        y, t = sol.y[:, -1].copy(), sol.t[-1]
        if abs(modo) == 2:
            modo = 0
        elif modo == 0 and sol.status == 1:
            modo = 1 if y[ix] > 0 else -1
            y[ix] = p["vsat"][0] if modo > 0 else -p["vsat"][1]
        elif abs(modo) == 1 and sol.status == 1:
            modo = 2 * modo if p["trec"][0 if modo > 0 else 1] > 0 else 0
    ts, vs = np.array(ts), np.array(vs)
    o = np.argsort(ts)
    ts, vs = ts[o], vs[o]
    m = ts >= tfin - 10 * T
    ts, vs = ts[m], vs[m]
    c = np.where((vs[:-1] < 0) & (vs[1:] >= 0))[0]
    tc = ts[c] - vs[c] * (ts[c + 1] - ts[c]) / (vs[c + 1] - vs[c])
    Tm = (tc[-1] - tc[0]) / (len(tc) - 1)
    # ventana EXACTA entre cruces (interpolada): recortarla a las muestras sesga el fundamental
    # en ~dt/L ≈ 3e-5, que es lo que se vio antes de esta corrección
    tt = np.linspace(tc[0], tc[-1], 200001)
    vv = np.interp(tt, ts, vs)
    ph = 2 * np.pi * (tt - tc[0]) / Tm
    L = tc[-1] - tc[0]
    a = np.trapezoid(vv * np.sin(ph), tt) * 2 / L
    b = np.trapezoid(vv * np.cos(ph), tt) * 2 / L
    return math.hypot(a, b), Tm


def wien_oraculo(args, kw, y0, periodos=40):
    R, C, Rg, Rf1, Rf2 = map(float, args)
    p = _p(kw)
    con2 = p["w2"] is not None
    prev = [np.array([0.0, 0.0, 0.0])]

    def nudos(u1, vp, va):
        go = 0.0 if p["ro"] == 0 else 1 / p["ro"]

        def F(z):
            vo, vm, mm = z
            ifb = (vo - mm) / Rf1
            e0 = (va - vo) if p["ro"] == 0 else (va - vo) * go - ifb - (vo - u1 - vp) / R
            e1 = ifb - (mm - vm) / Rf2 - idio(mm - vm)
            e2 = (mm - vm) / Rf2 + idio(mm - vm) + (vp - vm) * p["gin"] - vm / Rg - vm * p["gcm"]
            return [e0, e1, e2]

        def J(z):
            vo, vm, mm = z
            gd = 1 / Rf2 + gdio(mm - vm)
            j0 = [-1.0, 0.0, 0.0] if p["ro"] == 0 else [-go - 1 / Rf1 - 1 / R, 0.0, 1 / Rf1]
            return [j0, [1 / Rf1, gd, -1 / Rf1 - gd], [0.0, -gd - p["gin"] - 1 / Rg - p["gcm"], gd]]
        z = newton3(F, J, prev[0])
        prev[0] = z
        return z

    def deriv(y, modo):
        u1, vp, x = y[0], y[1], y[2]
        va = y[3] if con2 else x
        vo, vm, _mm = nudos(u1, vp, va)
        ir1 = (vo - u1 - vp) / R
        d = [ir1 / C, (ir1 - vp / R - (vp - vm) * p["gin"] - vp * p["gcm"]) / C,
             0.0 if modo else _libre(p, vp - vm, x)]
        if con2:
            d.append(p["w2"] * (x - va))
        return d

    salida = lambda Y: np.array([nudos(Y[0, j], Y[1, j], Y[3, j] if con2 else Y[2, j])[0] for j in range(Y.shape[1])])
    return oraculo(nudos, deriv, 2, y0, 2 * math.pi * R * C, p, periodos, salida)


def desfase_oraculo(args, kw, y0, topologia="alta_impedancia", periodos=80):
    R, C, Rg, Rf1, Rf2 = map(float, args)
    p = _p(kw)
    con2 = p["w2"] is not None
    prev = [np.array([0.0, 0.0, 0.0])]

    def nudos(u1, u2, u3, va):
        U = u1 + u2 + u3
        alta = topologia == "alta_impedancia"

        def F(z):
            vo, vm, mm = z
            v3 = vo - U
            v2, v1 = v3 + u3, v3 + u3 + u2
            i3 = v3 / R if alta else (v3 - vm) / Rg
            i1 = i3 + v2 / R + v1 / R
            ifb = (mm - vo) / Rf1                                    # de mm a vo
            e0 = (va - vo) if p["ro"] == 0 else (va - vo) / p["ro"] + ifb - i1
            e1 = (vm - mm) / Rf2 + idio(vm - mm) - ifb
            e2 = (v3 - vm) / Rg - (vm - mm) / Rf2 - idio(vm - mm) - vm * (p["gin"] + p["gcm"]) - p["ibm"] \
                - p["gn"] * vm / 2 - p["dcm"] * math.tanh((vm / 2 - p["vx"]) / p["vw"])   # Ib₋(v_cm)
            return [e0, e1, e2]

        def J(z):
            vo, vm, mm = z
            gd = 1 / Rf2 + gdio(vm - mm)
            di1_dvo = (1 / R if alta else 1 / Rg) + 2 / R          # ∂i1/∂vo
            di1_dvm = 0.0 if alta else -1 / Rg
            if p["ro"] == 0:
                j0 = [-1.0, 0.0, 0.0]
            else:
                j0 = [-1 / p["ro"] - 1 / Rf1 - di1_dvo, -di1_dvm, 1 / Rf1]
            return [j0, [1 / Rf1, gd, -gd - 1 / Rf1],
                    [1 / Rg, -1 / Rg - gd - (p["gin"] + p["gcm"]) - p["gn"] / 2
                     - p["dcm"] * (1 - math.tanh((vm / 2 - p["vx"]) / p["vw"]) ** 2) / (2 * p["vw"]), gd]]
        z = newton3(F, J, prev[0])
        prev[0] = z
        return z

    def deriv(y, modo):
        u1, u2, u3, x = y[0], y[1], y[2], y[3]
        va = y[4] if con2 else x
        vo, vm, _mm = nudos(u1, u2, u3, va)
        v3 = vo - (u1 + u2 + u3)
        v2, v1 = v3 + u3, v3 + u3 + u2
        i3 = v3 / R if topologia == "alta_impedancia" else (v3 - vm) / Rg
        i2 = i3 + v2 / R
        i1 = i2 + v1 / R
        d = [i1 / C, i2 / C, i3 / C, 0.0 if modo else _libre(p, -vm + p["icm"] * vm / 2, x)]
        if con2:
            d.append(p["w2"] * (x - va))
        return d

    k = 1.0 if topologia == "alta_impedancia" else Rg / R
    salida = lambda Y: np.array([nudos(Y[0, j], Y[1, j], Y[2, j], Y[4, j] if con2 else Y[3, j])[0]
                                 for j in range(Y.shape[1])])
    return oraculo(nudos, deriv, 3, y0, 2 * math.pi * R * C * math.sqrt(3 * (k + 1)), p, periodos, salida)


def test_sin_efectos_nuevos_coincide_con_la_ruta_anterior():
    a, b = ciclo_limite_wien(*W, gbw="1e6"), ciclo_limite_wien_real(*W, gbw="1e6")
    assert abs(b["A_fund"] / a["A_fund"] - 1) < 1e-8 and abs(b["T"] / a["T"] - 1) < 1e-8
    a, b = ciclo_limite_desfase(*DF, gbw="1e6"), ciclo_limite_desfase_real(*DF, gbw="1e6")
    assert abs(b["A_fund"] / a["A_fund"] - 1) < 1e-8 and abs(b["T"] / a["T"] - 1) < 1e-8


WCASOS = [(W, dict(gbw="1e6", f2="3e6")), (W, dict(gbw="1e6", ro="10000")),
          (W, dict(gbw="1e6", rin="20000", rcm="1e6")), (WS, dict(gbw="1e6", vsat="3", t_rec="20e-6")),
          (WS, dict(gbw="1e6", vsat_mas="2.7", vsat_menos="3.4", t_rec_mas="10e-6", t_rec_menos="25e-6",
                    sr_mas="0.6e6", sr_menos="0.9e6"))]


@pytest.mark.parametrize("args,kw", WCASOS, ids=["f2", "ro", "rin_rcm", "t_rec", "asimetrico"])
def test_wien_contra_oraculo_nodal(args, kw):
    r = ciclo_limite_wien_real(*args, **kw)
    assert all(v[1] for v in r["verificacion"]), r["verificacion"]
    y0 = [1.05 * v for v in r["estado_seccion"][:-1]]
    A, T = wien_oraculo(args, kw, y0)
    assert abs(A / r["A_fund"] - 1) < 1e-5, (A, r["A_fund"])
    assert abs(T / r["T"] - 1) < 1e-6, (T, r["T"])


DCASOS = [(DF, dict(gbw="1e6", ro="5000"), "alta_impedancia"),
          (DG, dict(gbw="1e6", rin="50000", f2="2e6"), "rg_ultima_r"),
          (DF, dict(gbw="1e6", ib_menos="1e-6", dib_menos_dvcm="2e-6"), "alta_impedancia"),
          (DG, dict(gbw="1e6", cmrr_db="30", vos="2e-3", ib_menos="1e-6", ib_cruce_menos="2e-6",
                    vcm_cruce="0.002", vcm_ancho_cruce="0.005"), "rg_ultima_r")]


@pytest.mark.parametrize("args,kw,topo", DCASOS, ids=["ro", "rg_rin_f2", "ib_vcm", "cmrr_cruce"])
def test_desfase_contra_oraculo_nodal(args, kw, topo):
    r = ciclo_limite_desfase_real(*args, topologia=topo, **kw)
    assert all(v[1] for v in r["verificacion"]), r["verificacion"]
    y0 = [1.05 * v for v in r["estado_seccion"][:-1]]
    A, T = desfase_oraculo(args, kw, y0, topologia=topo)
    assert abs(A / r["A_fund"] - 1) < 1e-5, (A, r["A_fund"])
    assert abs(T / r["T"] - 1) < 1e-6, (T, r["T"])


def test_limites_recuperan_el_modelo_sin_efecto():
    base = ciclo_limite_wien_real(*W, gbw="1e6")
    # f2 alto encarece el paso (h ≤ 1/ω₂): 20·GBW basta para que el efecto sea < 1e-3
    for kw, tol in ((dict(f2="2e7"), 1e-3), (dict(ro="1e-6"), 1e-5), (dict(rin="1e15", rcm="1e15"), 1e-5)):
        r = ciclo_limite_wien_real(*W, gbw="1e6", **kw)
        assert abs(r["A_fund"] / base["A_fund"] - 1) < tol, (kw, r["A_fund"], base["A_fund"])


def test_recuperacion_alarga_el_periodo_y_t_rec_cero_es_sin_retardo():
    s0 = ciclo_limite_wien_real(*WS, gbw="1e6", vsat="3")
    s1 = ciclo_limite_wien_real(*WS, gbw="1e6", vsat="3", t_rec="20e-6")
    ref = ciclo_limite_wien(*WS, gbw="1e6", vsat="3")
    assert abs(s0["T"] / ref["T"] - 1) < 1e-8
    assert s1["T"] > s0["T"]


@pytest.mark.parametrize("kw,msg", [(dict(gbw="1e6", t_rec="1e-5"), "dé Vsat"),
                                    (dict(gbw="1e6", vsat="3", t_rec="2e-4"), "T/8"),
                                    (dict(gbw="1e6", ro="-1"), "Ro, t_rec ≥ 0"),
                                    (dict(gbw="1e6", f2="0"), "f2")])
def test_entradas_invalidas(kw, msg):
    with pytest.raises(EntradaInvalida, match=msg):
        ciclo_limite_wien_real(*WS, **kw)


def test_desfase_con_ib_menos_y_vos_contra_oraculo_nodal():
    """En el desfase, v₊ está a masa: actúan Ib₋ (sale de v₋) y Vos; Ib₊ no."""
    kw = dict(gbw="1e6", ib_menos="1e-6", vos="3e-3")
    r = ciclo_limite_desfase_real(*DF, **kw)
    assert all(v[1] for v in r["verificacion"]), r["verificacion"]
    assert abs(r["componente_continua_vo"]) > 0.1          # el offset se amplifica en continua
    A, T = desfase_oraculo(DF, kw, [1.05 * v for v in r["estado_seccion"][:-1]])
    assert abs(A / r["A_fund"] - 1) < 1e-5, (A, r["A_fund"])
    assert abs(T / r["T"] - 1) < 1e-6, (T, r["T"])
    b = ciclo_limite_desfase_real(*DF, gbw="1e6", ib_menos="1e-6", vos="3e-3", ib_mas="5e-6")
    assert b["A_fund"] == r["A_fund"]                       # Ib₊ no actúa con v₊ a masa
