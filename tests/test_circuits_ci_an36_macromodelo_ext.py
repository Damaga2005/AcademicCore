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

from academic_core.domain.circuits.circuits.ciclo_limite_real import ciclo_limite_desfase_real, ciclo_limite_wien_real
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

IS, NVT = 1e-14, 0.025852
W = ("10000", "16e-9", "10000", "15000", "10000")
DF = ("10000", "10e-9", "10000", "250000", "100000")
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
    lado = lambda k: (g(k + "_mas") if kw.get(k + "_mas") is not None else g(k),
                      g(k + "_menos") if kw.get(k + "_menos") is not None else g(k))
    wt, ro, ilim = 2 * math.pi * float(kw["gbw"]), float(kw.get("ro", 0)), g("ilim")
    vsp, vsn = lado("vsat")                       # raíles (módulos), posiblemente asimétricos
    srp, srn = lado("sr")
    ibp, ibm, vos = float(kw.get("ib_mas", 0)), float(kw.get("ib_menos", 0)), float(kw.get("vos", 0))
    gp, gn = float(kw.get("dib_mas_dvcm", 0)), float(kw.get("dib_menos_dvcm", 0))
    icm = 0.0 if kw.get("cmrr_db") is None else 10 ** (-float(kw["cmrr_db"]) / 20)
    dcp, dcm = float(kw.get("ib_cruce_mas", 0)), float(kw.get("ib_cruce_menos", 0))
    vx, vw = float(kw.get("vcm_cruce", 0)), float(kw.get("vcm_ancho_cruce", 1))
    th = lambda vcm: math.tanh((vcm - vx) / vw)
    polos = [2 * math.pi * float(p) for p in kw.get("polos", ())]
    integ = kw.get("recuperacion") == "integrador"
    if integ:
        osp, osn = lado("v_sobre")
        topes = (vsp + osp, vsn + osn)
    else:
        topes = None if vsp is None else (vsp, vsn)
    n = len(polos)
    prev = [np.zeros(3)]
    xo = (lambda w: max(-vsn, min(vsp, w))) if integ else (lambda w: w)
    rate = lambda r: r if srp is None else max(-srn, min(srp, r))

    def nudos(u1, vp, va):
        def iout(vo):
            i = (va - vo) / ro
            return i if ilim is None else max(-ilim, min(ilim, i))

        def F(z):
            vo, vm, mm = z
            ifb = (vo - mm) / Rf1
            e0 = (va - vo) if ro == 0 else iout(vo) - ifb - (vo - u1 - vp) / R
            e1 = ifb - (mm - vm) / Rf2 - idio(mm - vm)
            e2 = (mm - vm) / Rf2 + idio(mm - vm) - vm / Rg - ibm - gn * (vp + vm) / 2 \
                - dcm * th((vp + vm) / 2)
            return [e0, e1, e2]

        def J(z):
            vo, vm, mm = z
            gd = 1 / Rf2 + gdio(mm - vm)
            if ro == 0:
                j0 = [-1.0, 0.0, 0.0]
            else:
                gi = 0.0 if (ilim is not None and abs((va - vo) / ro) >= ilim) else 1 / ro
                j0 = [-gi - 1 / Rf1 - 1 / R, 0.0, 1 / Rf1]
            sech2 = 1 - th((vp + vm) / 2) ** 2
            return [j0, [1 / Rf1, gd, -1 / Rf1 - gd], [0.0, -gd - 1 / Rg - gn / 2 - dcm * sech2 / (2 * vw), gd]]
        z = newton3(F, J, prev[0])
        prev[0] = z
        return z

    def va_de(y):
        return y[2 + n] if n else xo(y[2])

    def libre(y):
        vo, vm, _ = nudos(y[0], y[1], va_de(y))
        return wt * (y[1] - vm + vos + icm * (y[1] + vm) / 2)

    def deriv(y, modo):
        vo, vm, _ = nudos(y[0], y[1], va_de(y))
        ir1 = (vo - y[0] - y[1]) / R
        vcm = (y[1] + vm) / 2
        ib1 = ibp + gp * vcm + dcp * th(vcm)
        d = [ir1 / C, (ir1 - y[1] / R - ib1) / C, 0.0 if modo else rate(wt * (y[1] - vm + vos + icm * vcm))]
        ent = xo(y[2])
        for k, w in enumerate(polos):
            d.append(w * (ent - y[3 + k]))
            ent = y[3 + k]
        return d

    T = 2 * math.pi * R * C
    tfin = periodos * T
    t, y, modo = 0.0, np.array(y0, float), 0
    ts, vs = [], []
    dir_codo = {1: 0, -1: 0}   # tras cruzar un codo, el siguiente cruce de ese lado es al revés
    while t < tfin:
        evs = []
        if modo == 0 and topes is not None:
            for s, tp in ((1, topes[0]), (-1, topes[1])):
                e1 = lambda _t, z, s=s, tp=tp: s * z[2] - tp
                e1.terminal, e1.direction = True, 1
                evs.append(e1)
            if integ:
                for s, vc in ((1, vsp), (-1, vsn)):
                    e2 = lambda _t, z, s=s, vc=vc: s * z[2] - vc     # codo: reinicia la integración
                    e2.terminal, e2.direction = True, -dir_codo[s]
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
            s = 1 if y[2] > 0 else -1
            vc = vsp if s > 0 else vsn
            if modo == 0 and integ and abs(s * y[2] - vc) < 1e-9 * vc:
                dw = deriv(y, 0)[2]
                dir_codo[s] = 1 if s * dw > 0 else -1
            tp = None if topes is None else (topes[0] if s > 0 else topes[1])
            if modo == 0 and tp is not None and abs(s * y[2] - tp) < 1e-9 * tp:
                modo = s
                y[2] = s * tp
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
         (WS, dict(gbw="1e6", vsat="3", recuperacion="integrador", v_sobre="0.5")),
         (WS, dict(gbw="1e6", vsat_mas="2.6", vsat_menos="3.4", recuperacion="integrador",
                   v_sobre_mas="0.3", v_sobre_menos="1.2", sr_mas="0.6e6", sr_menos="0.9e6")),
         (W, dict(gbw="1e6", ib_mas="1e-6", dib_mas_dvcm="2e-6", dib_menos_dvcm="-1e-6")),
         # slew asimétrico que SÍ recorta en la parte lineal (pendiente A·ω ≈ 27 000 V/s); con
         # 0,6/0,9 V/µs no actúa y una mutación del lado de bajada sobrevivía
         (W, dict(gbw="1e6", sr_mas="1.8e4", sr_menos="2.4e4")),
         # CMRR de 40 dB (v_cm ≈ 1,4 V ⇒ ~14 mV) y cruce no lineal de Ib en ambas entradas
         (W, dict(gbw="1e6", cmrr_db="40", ib_mas="1e-6", ib_cruce_mas="2e-6", ib_cruce_menos="-1e-6",
                  vcm_cruce="0.3", vcm_ancho_cruce="0.5"))]


@pytest.mark.parametrize("args,kw", CASOS, ids=["polos", "ib_vos", "ilim", "integrador", "asimetrico",
                                                 "ib_vcm", "slew_asimetrico", "cmrr_cruce"])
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


# ----------------------------------------------------------------- raíles y recuperación asimétricos

def test_lados_iguales_son_el_caso_simetrico():
    """Dar los dos lados con el mismo valor es, bit a bit, el parámetro simétrico."""
    a = ciclo_limite_wien_real(*WS, gbw="1e6", vsat="3", recuperacion="integrador", v_sobre="0.5", sr="0.7e6")
    b = ciclo_limite_wien_real(*WS, gbw="1e6", vsat_mas="3", vsat_menos="3", recuperacion="integrador",
                               v_sobre_mas="0.5", v_sobre_menos="0.5", sr_mas="0.7e6", sr_menos="0.7e6")
    assert a["A_fund"] == b["A_fund"] and a["T"] == b["T"]


ASIM = dict(gbw="1e6", vsat_mas="2.6", vsat_menos="3.4", t_rec_mas="5e-6", t_rec_menos="20e-6",
            sr_mas="0.6e6", sr_menos="0.9e6", vos="1e-3")
ESPEJO = dict(gbw="1e6", vsat_mas="3.4", vsat_menos="2.6", t_rec_mas="20e-6", t_rec_menos="5e-6",
              sr_mas="0.9e6", sr_menos="0.6e6", vos="-1e-3")


def test_espejo_de_la_asimetria():
    """El circuito es impar (diodos iguales): intercambiar los lados de todo (raíles, retardo, slew)
    y cambiar el signo de Vos da el ciclo reflejado: misma amplitud y periodo, continua opuesta.
    (Aquí el slew no llega a recortar en la parte lineal: lo prueba el caso slew_asimetrico.)"""
    a = ciclo_limite_wien_real(*WS, **ASIM)
    b = ciclo_limite_wien_real(*WS, **ESPEJO)
    assert abs(a["A_fund"] / b["A_fund"] - 1) < 1e-6 and abs(a["T"] / b["T"] - 1) < 1e-6
    assert abs(a["componente_continua_vo"] + b["componente_continua_vo"]) < 1e-6 * a["A_fund"]
    # recorta más arriba (raíl + más bajo): la salida queda con continua negativa
    assert a["componente_continua_vo"] < -1e-3


def test_espejo_con_retardo_en_un_solo_lado():
    """Retardo solo en un lado: el espejo exige que cada lado mire SU t_rec también al entrar en la
    recuperación (con los dos lados > 0 una mutación que miraba siempre t_rec_mas sobrevivía)."""
    a = ciclo_limite_wien_real(*WS, gbw="1e6", vsat_mas="2.6", vsat_menos="3.4", t_rec_mas="0",
                               t_rec_menos="20e-6")
    b = ciclo_limite_wien_real(*WS, gbw="1e6", vsat_mas="3.4", vsat_menos="2.6", t_rec_mas="20e-6",
                               t_rec_menos="0")
    assert abs(a["A_fund"] / b["A_fund"] - 1) < 1e-6 and abs(a["T"] / b["T"] - 1) < 1e-6
    c = ciclo_limite_wien_real(*WS, gbw="1e6", vsat_mas="2.6", vsat_menos="3.4")
    assert a["T"] > c["T"] * (1 + 1e-4)          # el retardo del lado − sí actúa


def test_retardo_asimetrico_con_integrador():
    """Con recuperación de integrador, cada lado tiene su sobreexcitación y su retardo; el de más
    sobreexcitación tarda más en volver (retardo ∝ √v_sobre a ritmo constante)."""
    r = ciclo_limite_wien_real(*WS, gbw="1e6", vsat="3", recuperacion="integrador",
                               v_sobre_mas="0.5", v_sobre_menos="2")
    assert abs(r["sobre_max_mas"] - 0.5) < 1e-9 and abs(r["sobre_max_menos"] - 2) < 1e-9
    q = r["retardo_recuperacion_menos"] / r["retardo_recuperacion_mas"]
    assert 1.8 < q < 2.2, q


@pytest.mark.parametrize("kw,msg", [(dict(gbw="1e6", vsat_mas="3"), "los dos lados"),
                                    (dict(gbw="1e6", vsat="3", sr_menos="1e6"), "los dos lados"),
                                    (dict(gbw="1e6", vsat_mas="3", vsat_menos="-1"), "Vsat"),
                                    (dict(gbw="1e6", vsat="3", t_rec_mas="1e-6", t_rec_menos="2e-4"), "T/8"),
                                    (dict(gbw="1e6", vsat="3", recuperacion="integrador",
                                          v_sobre_mas="1"), "los dos lados")])
def test_entradas_invalidas_asimetricas(kw, msg):
    with pytest.raises(EntradaInvalida, match=msg):
        ciclo_limite_wien_real(*WS, **kw)


# ----------------------------------------------------------------- Ib dependiente del modo común

def test_ib_de_modo_comun_cumple_la_kcl_media_en_v_mas():
    """Con Rin = Rcm = ∞, ⟨i_R1⟩ = 0 (C1 bloquea la continua) y la KCL media en v₊ es
    ``⟨v₊⟩/R + Ib₊₀ + g₊·(⟨v₊⟩ + ⟨v₋⟩)/2 = 0`` exactamente."""
    gp = 2e-6
    r = ciclo_limite_wien_real(*W, gbw="1e6", ib_mas="1e-6", dib_mas_dvcm=repr(gp), dib_menos_dvcm="-1e-6")
    kcl = r["media_vmas"] / 10000 + 1e-6 + gp * (r["media_vmas"] + r["media_vmenos"]) / 2
    assert abs(kcl) < 1e-8 * 1e-6, kcl
    # y el término de modo común cuenta: sin él, la media de v₊ es otra
    s = ciclo_limite_wien_real(*W, gbw="1e6", ib_mas="1e-6")
    assert abs(r["media_vmas"] - s["media_vmas"]) > 1e-4


def test_desfase_ib_menos_de_modo_comun_es_una_conductancia():
    """En el desfase v₊ = 0, así que ``Ib₋ = Ib₋₀ + g·v₋/2``: equivale exactamente a una Rcm de
    2/g de v₋ a masa; y ``dib_mas_dvcm`` no actúa."""
    a = ciclo_limite_desfase_real(*DF, gbw="1e6", ib_menos="1e-6", dib_menos_dvcm="2e-6")
    b = ciclo_limite_desfase_real(*DF, gbw="1e6", ib_menos="1e-6", rcm="1e6")
    assert abs(a["A_fund"] / b["A_fund"] - 1) < 1e-9 and abs(a["T"] / b["T"] - 1) < 1e-9
    c = ciclo_limite_desfase_real(*DF, gbw="1e6", ib_menos="1e-6", dib_menos_dvcm="2e-6", dib_mas_dvcm="5e-6")
    assert c["A_fund"] == a["A_fund"] and c["T"] == a["T"]


def test_ib_de_modo_comun_demasiado_negativa_falla():
    with pytest.raises(EntradaInvalida, match="dIb−/dVcm"):
        ciclo_limite_wien_real(*W, gbw="1e6", dib_menos_dvcm="-1")


# ----------------------------------------------------------------- CMRR y cruce no lineal de Ib

def test_desfase_cmrr_equivale_a_reescalar_gbw_y_vos():
    """En el desfase v₊ = 0 y v_cm = v₋/2: ``ω_t·(−v₋ + V_os + v₋/(2·CMRR))`` es exactamente el
    integrador con ``GBW·(1 − ε)`` y ``V_os/(1 − ε)``, ε = 1/(2·CMRR)."""
    eps = 10 ** (-20 / 20) / 2
    a = ciclo_limite_desfase_real(*DF, gbw="1e6", vos="1e-3", cmrr_db="20")
    b = ciclo_limite_desfase_real(*DF, gbw=repr(1e6 * (1 - eps)), vos=repr(1e-3 / (1 - eps)))
    assert abs(a["A_fund"] / b["A_fund"] - 1) < 1e-8 and abs(a["T"] / b["T"] - 1) < 1e-8
    c = ciclo_limite_desfase_real(*DF, gbw="1e6", vos="1e-3")
    assert abs(a["T"] / c["T"] - 1) > 1e-5                  # y el CMRR cuenta


def test_cruce_de_ib_nulo_es_el_modelo_sin_cruce():
    a = ciclo_limite_wien_real(*W, gbw="1e6", ib_mas="1e-6")
    b = ciclo_limite_wien_real(*W, gbw="1e6", ib_mas="1e-6", ib_cruce_mas="0", vcm_cruce="0.3",
                               vcm_ancho_cruce="0.5")
    assert a["A_fund"] == b["A_fund"] and a["T"] == b["T"]


@pytest.mark.parametrize("kw,msg", [(dict(ib_cruce_mas="1e-6"), "vcm_ancho_cruce"),
                                    (dict(ib_cruce_menos="1e-6", vcm_ancho_cruce="0"), "vcm_ancho_cruce > 0"),
                                    (dict(ib_cruce_menos="1", vcm_ancho_cruce="0.1"), "solución única")])
def test_cruce_de_ib_entradas_invalidas(kw, msg):
    with pytest.raises(EntradaInvalida, match=msg):
        ciclo_limite_wien_real(*W, gbw="1e6", **kw)
