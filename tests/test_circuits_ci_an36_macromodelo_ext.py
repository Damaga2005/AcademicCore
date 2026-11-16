# SPDX-License-Identifier: MIT
"""CI-AN-36/37: macromodelo ampliado — polos no dominantes, Ib y Vos, límite de corriente de salida y
recuperación de integrador (retardo dependiente de la sobreexcitación). ``ciclo_limite_real``.

Comprobaciones exactas o de estructura (independientes del integrador):

* ``polos=(f2,)`` reproduce exactamente ``f2``.
* **Invariante de continua**: C1 bloquea la continua, así que en el ciclo ``⟨i_R1⟩ = 0`` y, con
  Rin = Rcm = ∞, la KCL media en v₊ da ``⟨v₊⟩ = −Ib₊·R`` exactamente.
* **Equivalencia de Thévenin**: Ib₊ con R a masa ≡ referencia en −Ib₊·R; Ib₋ con Rg ≡ referencia en
  −Ib₋·Rg; el desfase neto entre ambas actúa como un offset de entrada de ``Ib₊·R − Ib₋·Rg``. Con
  la simetría impar del circuito, la amplitud y la frecuencia coinciden con las de ``Vos`` de ese
  módulo.
* ``|i_out| ≤ Ilim`` en todo el ciclo; Ilim holgado no cambia nada; Ilim activo cambia el ciclo
  (sin imponer el signo: una primera versión suponía que la amplitud bajaba y era falso).
* Recuperación de integrador: la sobreexcitación llega a ``v_sobre`` (el tope); tras soltar, el
  ritmo de ``w`` crece linealmente con el tiempo, así que el retardo escala como ``√v_sobre``
  (cociente ≈ 2 al cuadruplicar v_sobre; aproximación de orden, tolerancia ±5 %).

Oráculo independiente: transitorio ``scipy`` (Radau, rtol 1e-10) con los nudos resueltos por un
Newton 3×3 propio desde las KCL y los modos (tope, codo |w| = Vsat, liberación) por **eventos**.
Tolerancia fijada antes: 1e-5 en la amplitud del fundamental y 1e-6 en el periodo.
"""

from __future__ import annotations

import math

import numpy as np
import pytest
from scipy.integrate import solve_ivp

from academic_core.domain.circuits.circuits.ciclo_limite_real import ciclo_limite_wien_real
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

IS, NVT = 1e-14, 0.025852
W = ("10000", "16e-9", "10000", "15000", "10000")
WS = ("10000", "16e-9", "10000", "25000", "10000")
idio = lambda v: 2 * IS * math.sinh(max(-700.0, min(700.0, v / NVT)))
gdio = lambda v: 2 * IS * math.cosh(max(-700.0, min(700.0, v / NVT))) / NVT


def newton3(F, J, z0):
    z = np.array(z0, float)
    for _ in range(60):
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


def oraculo_wien(args, kw, y0, periodos=40):
    R, C, Rg, Rf1, Rf2 = map(float, args)
    g = lambda k: None if kw.get(k) is None else float(kw[k])
    wt, vsat, ro, ilim = 2 * math.pi * float(kw["gbw"]), g("vsat"), float(kw.get("ro", 0)), g("ilim")
    ibp, ibm, vos = float(kw.get("ib_mas", 0)), float(kw.get("ib_menos", 0)), float(kw.get("vos", 0))
    polos = [2 * math.pi * float(p) for p in kw.get("polos", ())]
    integ = kw.get("recuperacion") == "integrador"
    tope = vsat + float(kw["v_sobre"]) if integ else vsat
    n = len(polos)
    prev = [np.zeros(3)]
    xo = (lambda w: max(-vsat, min(vsat, w))) if integ else (lambda w: w)

    def nudos(u1, vp, va):
        def iout(vo):
            i = (va - vo) / ro
            return i if ilim is None else max(-ilim, min(ilim, i))

        def F(z):
            vo, vm, mm = z
            ifb = (vo - mm) / Rf1
            e0 = (va - vo) if ro == 0 else iout(vo) - ifb - (vo - u1 - vp) / R
            e1 = ifb - (mm - vm) / Rf2 - idio(mm - vm)
            e2 = (mm - vm) / Rf2 + idio(mm - vm) - vm / Rg - ibm
            return [e0, e1, e2]

        def J(z):
            vo, vm, mm = z
            gd = 1 / Rf2 + gdio(mm - vm)
            if ro == 0:
                j0 = [-1.0, 0.0, 0.0]
            else:
                gi = 0.0 if (ilim is not None and abs((va - vo) / ro) >= ilim) else 1 / ro
                j0 = [-gi - 1 / Rf1 - 1 / R, 0.0, 1 / Rf1]
            return [j0, [1 / Rf1, gd, -1 / Rf1 - gd], [0.0, -gd - 1 / Rg, gd]]
        z = newton3(F, J, prev[0])
        prev[0] = z
        return z

    def va_de(y):
        return y[2 + n] if n else xo(y[2])

    def libre(y):
        vo, vm, _ = nudos(y[0], y[1], va_de(y))
        return wt * (y[1] - vm + vos)

    def deriv(y, modo):
        vo, vm, _ = nudos(y[0], y[1], va_de(y))
        ir1 = (vo - y[0] - y[1]) / R
        d = [ir1 / C, (ir1 - y[1] / R - ibp) / C, 0.0 if modo else wt * (y[1] - vm + vos)]
        ent = xo(y[2])
        for k, w in enumerate(polos):
            d.append(w * (ent - y[3 + k]))
            ent = y[3 + k]
        return d

    T = 2 * math.pi * R * C
    tfin = periodos * T
    t, y, modo = 0.0, np.array(y0, float), 0
    ts, vs = [], []
    dir_codo = 0          # tras cruzar el codo, el siguiente cruce es en sentido contrario
    while t < tfin:
        evs = []
        if modo == 0 and tope is not None:
            e1 = lambda _t, z: abs(z[2]) - tope
            e1.terminal, e1.direction = True, 1
            evs.append(e1)
            if integ:
                e2 = lambda _t, z: abs(z[2]) - vsat      # codo: reinicia la integración
                e2.terminal, e2.direction = True, -dir_codo
                evs.append(e2)
        elif modo != 0:
            e3 = lambda _t, z, s=modo: s * libre(z)
            e3.terminal, e3.direction = True, -1
            evs.append(e3)
        sol = solve_ivp(lambda _t, z: deriv(z, modo), (t, tfin), y, method="Radau", rtol=1e-10,
                        atol=1e-12, max_step=T / 100, events=evs or None, dense_output=True)
        assert sol.success, sol.message
        t_ini = max(t, tfin - 12 * T)
        if sol.t[-1] > t_ini:
            tt = np.linspace(t_ini, sol.t[-1], max(3, int((sol.t[-1] - t_ini) / T * 4000)))
            Y = sol.sol(tt)
            ts.extend(tt.tolist())
            vs.extend(nudos(Y[0, j], Y[1, j], va_de(Y[:, j]))[0] for j in range(len(tt)))
        y, t_new = sol.y[:, -1].copy(), sol.t[-1]
        if sol.status == 1:
            if modo == 0 and integ and abs(abs(y[2]) - vsat) < 1e-9 * vsat:
                dw = deriv(y, 0)[2]
                dir_codo = 1 if math.copysign(1.0, y[2]) * dw > 0 else -1
            if modo == 0 and abs(abs(y[2]) - tope) < 1e-9 * tope:
                modo = 1 if y[2] > 0 else -1
                y[2] = math.copysign(tope, y[2])
            elif modo != 0:
                modo = 0
            if t_new <= t:                               # evento en el arranque del segmento
                t_new = t + 1e-15 * T
        t = t_new
    ts, vs = np.array(ts), np.array(vs)
    o = np.argsort(ts)
    ts, vs = ts[o], vs[o]
    m = ts >= tfin - 10 * T
    ts, vs = ts[m], vs[m]
    c = np.where((vs[:-1] < 0) & (vs[1:] >= 0))[0]
    tc = ts[c] - vs[c] * (ts[c + 1] - ts[c]) / (vs[c + 1] - vs[c])
    Tm = (tc[-1] - tc[0]) / (len(tc) - 1)
    tt = np.linspace(tc[0], tc[-1], 200001)
    vv = np.interp(tt, ts, vs)
    ph = 2 * np.pi * (tt - tc[0]) / Tm
    L = tc[-1] - tc[0]
    a = np.trapezoid(vv * np.sin(ph), tt) * 2 / L
    b = np.trapezoid(vv * np.cos(ph), tt) * 2 / L
    return math.hypot(a, b), Tm


# polos: oscilador de ~91 kHz con GBW 5 MHz para que los polos (10 y 20 MHz) pesen (+0,42 % en A);
# a 1 kHz su efecto es ~2e-5 y una prueba con él no distingue un polo un 5 % desplazado
W100 = ("1000", "1.6e-9", "10000", "15000", "10000")
CASOS = [(W100, dict(gbw="5e6", polos=("10e6", "20e6"))),
         (W, dict(gbw="1e6", ib_mas="1e-6", ib_menos="0.5e-6", vos="2e-3")),
         (W, dict(gbw="1e6", ro="100", ilim="0.25e-3")),
         (WS, dict(gbw="1e6", vsat="3", recuperacion="integrador", v_sobre="0.5"))]


@pytest.mark.parametrize("args,kw", CASOS, ids=["polos", "ib_vos", "ilim", "integrador"])
def test_contra_oraculo_nodal(args, kw):
    r = ciclo_limite_wien_real(*args, **kw)
    assert all(v[1] for v in r["verificacion"]), r["verificacion"]
    y0 = [1.02 * v for v in r["estado_seccion"][:-1]]
    A, T = oraculo_wien(args, kw, y0)
    assert abs(A / r["A_fund"] - 1) < 1e-5, (A, r["A_fund"])
    assert abs(T / r["T"] - 1) < 1e-6, (T, r["T"])


def test_un_polo_en_lista_es_f2():
    a = ciclo_limite_wien_real(*W, gbw="1e6", f2="3e6")
    b = ciclo_limite_wien_real(*W, gbw="1e6", polos=("3e6",))
    assert a["A_fund"] == b["A_fund"] and a["T"] == b["T"]


def test_media_de_vmas_es_menos_ib_por_r():
    r = ciclo_limite_wien_real(*W, gbw="1e6", ib_mas="1e-6", ib_menos="0.5e-6")
    assert abs(r["media_vmas"] / (-1e-6 * 10000) - 1) < 1e-8, r["media_vmas"]


def test_ib_equivale_a_un_offset_por_thevenin():
    a = ciclo_limite_wien_real(*W, gbw="1e6", ib_mas="1e-6", ib_menos="0.5e-6")   # 10 mV − 5 mV
    b = ciclo_limite_wien_real(*W, gbw="1e6", vos="5e-3")
    assert abs(a["A_fund"] / b["A_fund"] - 1) < 1e-9 and abs(a["T"] / b["T"] - 1) < 1e-9


def test_limite_de_corriente():
    libre = ciclo_limite_wien_real(*W, gbw="1e6", ro="100")
    holgado = ciclo_limite_wien_real(*W, gbw="1e6", ro="100", ilim="1")
    assert abs(holgado["A_fund"] / libre["A_fund"] - 1) < 1e-12
    r = ciclo_limite_wien_real(*W, gbw="1e6", ro="100", ilim="0.25e-3")
    assert libre["Iout_max"] > 0.25e-3 >= r["Iout_max"] * (1 - 1e-9)
    # el límite cambia el ciclo; el signo del efecto no se impone (aquí la amplitud del fundamental
    # SUBE: con la corriente recortada, v_o queda forzada por corriente y deja de seguir a v_a); la
    # corrección del valor la da el oráculo nodal
    assert abs(r["A_fund"] / libre["A_fund"] - 1) > 1e-3


def test_recuperacion_de_integrador_depende_de_la_sobreexcitacion():
    a = ciclo_limite_wien_real(*WS, gbw="1e6", vsat="3", recuperacion="integrador", v_sobre="0.5")
    b = ciclo_limite_wien_real(*WS, gbw="1e6", vsat="3", recuperacion="integrador", v_sobre="2")
    assert abs(a["sobre_max"] - 0.5) < 1e-9 and abs(b["sobre_max"] - 2) < 1e-9
    q = b["retardo_recuperacion"] / a["retardo_recuperacion"]
    assert 1.9 < q < 2.1, q                       # √(2/0.5) = 2
    assert b["T"] > a["T"]


@pytest.mark.parametrize("kw,msg", [(dict(gbw="1e6", ilim="1e-3"), "Ro > 0"),
                                    (dict(gbw="1e6", vsat="3", recuperacion="integrador"), "v_sobre"),
                                    (dict(gbw="1e6", vsat="3", recuperacion="integrador", v_sobre="1", t_rec="1e-6"), "t_rec = 0"),
                                    (dict(gbw="1e6", f2="1e6", polos=("2e6",)), "f2 o polos"),
                                    (dict(gbw="1e6", recuperacion="otra"), "recuperacion"),
                                    (dict(gbw="1e6", vsat="3", v_sobre="1"), "v_sobre solo")])
def test_entradas_invalidas(kw, msg):
    with pytest.raises(EntradaInvalida, match=msg):
        ciclo_limite_wien_real(*WS, **kw)
