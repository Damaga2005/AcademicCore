# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""Parciales resueltos de Anàlisi de Circuits (ETSETB) y el Final 23-24 como oráculos.

Material aportado por el usuario el 2026-11-01 (fuera del repositorio; se cita por
SHA-256 —16 primeras cifras— y se transcriben los datos):

======================  ================  ==========================================
examen                  SHA-256           qué trae
======================  ================  ==========================================
Parcial 18-19 (4/4/19)  611a9aa5adf19704  P1–P2 MOS en pequeña señal (simbólico),
                                          P3 dos transitorios (L y C) resueltos
Parcial 20-21 (26/3/21) 9eab276921bd7aba  P1 MOS (Q, ganancias, r_in, r_out, MD),
                                          P2 RC con dos conmutaciones, P3 diodo
Parcial 21-22 (24/3/22) 9cab02a0f74527bb  P1 MOS (Q, diseño R_B/R_A, MD), P2 diodo
Parcial 22-23 (29/3/23) 4d743bd18a07d4bd  P1 diodo, P2 MOS (Q, recta ac, MD)
Parcial 23-24 (4/4/24)  5458fbdf6d84a33c  P1 diodo + interruptor, P2 MOS
Final 23-24 (5/7/24)    f1606d0d73d15505  págs. 1–11: el mismo examen y resolución
                                          que la Reavaluació 24 (``test_r24_*`` en
                                          ``test_circuits_examenes_tc_resueltos``);
                                          págs. 12–19: resoluciones de OTRA
                                          variante sin enunciado (P1 diodo, P2 recta
                                          ac, P3 BJT, P4–P6 filtros)
======================  ================  ==========================================

Oráculos (ninguno usa las fórmulas de la resolución):

* Punto Q del MOS con ``R_S``: ``calc_mos_q_rs`` (cuadrática en ``I_D`` con la raíz
  espuria descartada); diseño del divisor: ``calc_mos_diseno``.
* Recta de carga ac y margen dinámico: ``calc_margen_dinamico_mos`` (intersección
  exacta recta–parábola, con bisección como segundo camino).
* Pequeña señal: MNA exacto en fracciones (``tests._cce_red.resuelve``) con ``g_m·v_gs``
  o ``r_π + g_m·v_be``; valores sembrados, igualdad exacta con la expresión oficial.
* Transitorios: ``solve_transitorio`` / ``solve_con_diodos`` (estados de los diodos y
  el instante de cambio exactos, x(t0+) del permanente previo).
* Filtros con op-amp: MNA simbólico (``transferencia_mna``) o ``MnaS`` a 50 cifras.

Lo que la resolución redondea, trunca o tiene mal se nombra en ``DISCREPANCIAS`` y el
test lo acota. Lo que solo es cualitativo o no tiene resolución queda en ``FUERA``.
"""

from __future__ import annotations

import math
import random
from decimal import Decimal
from fractions import Fraction as F

import pytest

from academic_core.domain.circuits.circuits import simbolico as SB
from academic_core.domain.circuits.circuits.dispositivos_ext import (
    calc_mos_diseno, calc_mos_q_rs,
)
from academic_core.domain.circuits.circuits.etapas import (
    calc_efecto_desacoplo, calc_margen_dinamico_mos,
)
from academic_core.domain.circuits.circuits.pasos import Traza
from academic_core.domain.circuits.circuits.tramos import ModeloDiodo
from academic_core.domain.circuits.circuits.transitorio import (
    EstadoInicial, Tramo, solve_con_diodos, solve_transitorio,
)
from tests._cce_red import resuelve
from tests.test_circuits_examenes_tc_resueltos import (
    _cerca, _dec, _h, _misma, _misma_num, _redondeo, _trunca, red,
)

k = 1000

DISCREPANCIAS = {
    "P2122-P1i": "Δi_D hasta tríodo: exacto 6,61 mA (recta ac con R_D∥R_L + R_S1 = 526 Ω); "
                 "la resolución da 6,5 mA",
    "P2223-P2a": "V_G = 20·100/286 = 6,993 V: la resolución redondea a 7 V (I_DQ = 9,987 mA, "
                 "V_DSQ = 5,019 V; escribe 10 mA y 5 V)",
    "P2223-P2f": "corte de la recta ac con el eje V_DS: V_DSQ + I_DQ·R_ac = 13,83 V; escribe "
                 "13,88 (y 13,9 en el parcial 23-24)",
    "P2324-P1": "i_C(t0+) = 6,6/(2/3 kΩ) = 9,9 mA: escribe 9,85 (R∥R∥R redondeada a 0,67 kΩ); "
                "para t > t1 toma v_C(t1) = 9 V, pero por continuidad es 8,4 V: la amplitud "
                "es −3,6 V (no −3) e i_C(t1+) = 3,6 mA",
    "P2324-P2e": "con V_DS,po redondeada a 1,2 V da i_D,po = 14,4 mA y Δi_D = 4,4 mA; exacto "
                 "14,31 y 4,31 mA, y el margen 3,59 V (escribe 3,7)",
    "P2021-P3": "t_y − t_x = 10 ms·ln 4 = 13,86 ms: escribe 13,8 (trunca)",
    "F2324v-P1": "v_C(∞) = 5,85 V pero la expresión usa 5,8: v_C = 5,8 − 4,1e^… (exacto "
                 "5,85 − 4,15e^…), t1 − t0 = 5,4 ms (exacto 10 ms·ln(4,15/2,45) = 5,27 ms) e "
                 "i_C(t1) = 2,2 mA (exacto 2,45 mA, continua en t1)",
    "F2324v-P2": "la recta ac usa Q = (7 V, 1 mA); el punto Q de la página 6 (mismo circuito "
                 "del enunciado) es (7,74 V, 0,94 mA): es otra variante",
}

FUERA = {
    "P1819-P1a/P2a, P2122-P1e (texto)": "tipo de amplificador: clasificación cualitativa",
    "P1819-P3c, P2021-P2b, P2223-P1d, P2324-P1d, F2324v-P1 (gráfica)": "dibujos de las "
                                                                       "señales ya calculadas",
    "P2122-P1b (valores)": "«propón valores»: cualquier par con R_B/R_A = 9/11 vale",
    "F2324v-P3": "sin enunciado: solo se comprueban las expresiones simbólicas",
    "F2324v-P4c, F2324v-P5b": "diagramas de Bode a mano",
    "F2324-págs. 1–11": "duplican la Reavaluació 24: cubiertas por test_r24_*",
}


def _gm_mos(K, vgs, vt):
    """g_m = 2K(V_GS − V_T) con i_D = K(V_GS − V_T)² (K = K'/2)."""
    return 2 * K * (vgs - vt)


def _vals(semilla, n=3):
    rnd = random.Random(semilla)
    for _ in range(n):
        yield {x: F(rnd.randint(1, 40), rnd.choice((1, 2, 4, 5))) for x in
               ("RA", "RB", "RD", "RS1", "RL", "gm", "Rg")}


def _ic0(tramo):
    """i_C(t_ini+) = C·dv/dt = (x∞ − x0)/R_th."""
    return (tramo.xinf - F(tramo.x0)) / tramo.rth


def _modelo(vd):
    return {"D1": ModeloDiodo("D1", "VGAMMA", F(vd))}


# ---------------------------------------------------------------------------
# Parcial 18-19: MOS en pequeña señal (simbólico) y dos transitorios
# ---------------------------------------------------------------------------

def _cs(v, salida_en_s=False, rl=None):
    el = [("R", "RA", "g", "0", v["RA"]), ("R", "RB", "g", "0", v["RB"]),
          ("M", "M1", "g", "d", "s"), ("R", "RD", "d", "0", v["RD"]),
          ("R", "RS1", "s", "0", v["RS1"]), ("S", "vs", "g", "0")]
    if rl is not None:
        el.append(("R", "RL", "s" if salida_en_s else "d", "0", rl))
    return el


def test_p1819_p1_fuente_comun_ganancia_rin_rout():
    for v in _vals(1819):
        ps = {"M1": v["gm"]}
        p = resuelve(_cs(v), "ps", ps=ps)
        gv = -v["gm"] * v["RD"] / (1 + v["RS1"] * v["gm"])
        _cerca(p.v["d"], gv)
        _cerca(-1 / p.i("vs"), v["RA"] * v["RB"] / (v["RA"] + v["RB"]))       # R_in = RA∥RB
        ro = -1 / resuelve(_cs(v), "ps", ps=ps, prueba="d").i("prueba")
        _cerca(ro, v["RD"])                                                  # R_out = RD
        # e) v_o = R_L/(R_L+R_out)·G_v·R_in/(R_in+R_g)·Δv_s
        el = _cs(v, rl=v["RL"]) + [("R", "Rg", "x", "g", v["Rg"])]
        el = [e if e[0] != "S" else ("S", "vs", "x", "0") for e in el]
        rin = v["RA"] * v["RB"] / (v["RA"] + v["RB"])
        _cerca(resuelve(el, "ps", ps=ps).v["d"],
               v["RL"] / (v["RL"] + v["RD"]) * gv * rin / (rin + v["Rg"]))


def test_p1819_p2_drenador_comun():
    for v in _vals(1920):
        ps = {"M1": v["gm"]}
        p = resuelve(_cs(v), "ps", ps=ps)
        _cerca(p.v["s"], v["gm"] * v["RS1"] / (1 + v["RS1"] * v["gm"]))
        ro = -1 / resuelve(_cs(v), "ps", ps=ps, prueba="s").i("prueba")
        _cerca(ro, v["RS1"] / (v["RS1"] * v["gm"] + 1))
        _cerca(-1 / p.i("vs"), v["RA"] * v["RB"] / (v["RA"] + v["RB"]))


def test_p1819_p3_bobina_y_condensador():
    antes = red("VA va 0 DC 2\nR2 va x 1k\nR1 x 0 1k\nL1 x 0 20m\n")
    despues = red("R1 x 0 1k\nL1 x 0 20m\n")
    s = solve_transitorio([Tramo(despues, F(0), None)], "L1",
                          EstadoInicial("permanente", circuito_previo=antes))
    (a,) = s.tramos
    assert F(a.x0) == F(2, 1000) and a.xinf == 0 and a.tau == F(20, 10 ** 6)  # 2 mA, 20 µs
    assert a.rth * (a.xinf - F(a.x0)) == -2                                     # v_L(t0+) = −2 V
    previo = red("C1 y 0 0.1u\nR5 y 0 1k\nI9 0 y DC 1m\n")
    tras = red("VA va 0 DC 2\nR3 va y 2k\nI8 y 0 DC 4m\nR4 y 0 2k\nC1 y 0 0.1u\nR5 y 0 1k\n"
               "I9 0 y DC 1m\n")
    s = solve_transitorio([Tramo(tras, F(0), None)], "C1",
                          EstadoInicial("permanente", circuito_previo=previo))
    (b,) = s.tramos
    assert F(b.x0) == 1 and b.xinf == -1 and b.tau == F(50, 10 ** 6)          # 1 V → −1 V, 50 µs
    assert b.rth == 500 and _ic0(b) == F(-4, 1000)                            # −4 mA


# ---------------------------------------------------------------------------
# Parcial 20-21
# ---------------------------------------------------------------------------

def test_p2021_p1_punto_q_y_ganancias():
    r = calc_mos_q_rs("15 V", "100 kohm", "200 kohm", "500 ohm", "800 ohm", "0.01", "1 V")
    assert r.sello.veredicto == "verificado" and r.valor["region"] == "saturación"
    assert F(r.valor["VGS"]) == 2 and F(r.valor["ID"]) == F(1, 100) and F(r.valor["VDS"]) == 2
    _cerca(F(r.valor["gm"]), F(2, 100))                                       # 20 mA/V
    _cerca(F(15, 300 * k) + F(r.valor["ID"]), F(1005, 100 * k))               # I_font = 10,05 mA
    gm, rab = F(2, 100), F(100 * k * 200 * k, 300 * k)
    el = [("R", "RG", "g", "0", rab), ("M", "M1", "g", "d", "0"), ("R", "RD", "d", "0", 500),
          ("S", "vs", "g", "0")]
    assert resuelve(el, "ps", ps={"M1": gm}).v["d"] == -10                    # C_S en B
    _redondeo(rab / k, "66.7")
    con = [("R", "Rg", "x", "g", 10)] + el[:3] + [("R", "RL", "d", "0", 2000), ("S", "vs", "x", "0")]
    g = resuelve(con, "ps", ps={"M1": gm}).v["d"]
    _cerca(g, -gm * F(400) * rab / (rab + 10))
    _redondeo(g, "-8")


def test_p2021_p1i_margen_dinamico():
    r = calc_margen_dinamico_mos("10 mA", "2 V", "2 V", "1 V", "500 ohm", "2000 ohm", "0 ohm")
    assert r.sello.veredicto == "verificado" and r.valor["limita"] == "tríode"
    vds_po = 2 - F(r.valor["dID_triodo_exacto"]) * 400
    _redondeo(vds_po, "1.1")
    _redondeo(2 - vds_po, "0.9")                                              # MD = 2 − 1,1


def test_p2021_p2_dos_conmutaciones():
    R, C = 2 * k, F(15, 10 ** 6)
    base = "R2 c 0 2k\nR3 c vb 2k\nVB vb 0 DC 6\nC1 c 0 15u\n"
    abierto, cerrado = red(base), red("VA va 0 DC 15\nR1 va c 2k\n" + base)
    t1 = F(10, 1000)
    s = solve_transitorio([Tramo(cerrado, F(0), t1), Tramo(abierto, t1, None)], "C1",
                          EstadoInicial("permanente", circuito_previo=abierto))
    a, b = s.tramos
    assert F(a.x0) == 3 and a.xinf == 7 and a.tau == R * C / 3                # 10 ms
    assert _ic0(a) == F(6, 1000)
    _redondeo(F(b.x0), "5.5")
    _cerca(F(b.x0), 7 - 4 / F(Decimal(1).exp()))
    _redondeo((a.xinf - F(b.x0)) / a.rth * 1000, "2.2")                        # i_C(t1−)
    assert b.xinf == 3 and b.tau == F(15, 1000)
    _redondeo(_ic0(b) * 1000, "-2.5")


def test_p2021_p3_diodo_cambia_a_off():
    base = "R2 c 0 2k\nC1 c 0 15u\nR3 c d 2k\nD1 vb d DF\nVB vb 0 DC 6.7\n"
    s = solve_con_diodos([Tramo(red("VA va 0 DC 15\nR1 va c 2k\n" + base), F(0), None)], "C1",
                         _modelo(F(7, 10)), EstadoInicial("permanente", circuito_previo=red(base)),
                         Traza())
    a, b = s.tramos
    assert a.estados == {"D1": "ON"} and b.estados == {"D1": "OFF"}
    assert F(a.x0) == 3 and a.xinf == 7 and a.tau == F(10, 1000)
    _cerca(F(b.t_ini), F(Decimal("0.01") * Decimal(4).ln()))
    _trunca(F(b.t_ini) * 1000, "13.8")                                        # DISCREPANCIAS P2021-P3
    _cerca(F(b.x0), 6, rel=F(1, 10 ** 15))


# ---------------------------------------------------------------------------
# Parcial 21-22
# ---------------------------------------------------------------------------

def test_p2122_p1_diseno_q_ganancias():
    r = calc_mos_diseno("5 mA", "10 V", "500 ohm", "500 ohm", "0.005", "1 V", "182 kohm")
    assert r.sello.veredicto == "verificado"
    assert F(r.valor["VGSQ"]) == 2 and F(r.valor["VDSQ"]) == 5
    _cerca(F(r.valor["RB_RA"]), F(9, 11))                                     # 0,82
    gm = _gm_mos(F(5, 1000), 2, 1)
    assert gm == F(1, 100)                                                    # 10 mA/V
    d = calc_efecto_desacoplo("0.01", "500 ohm", "50 ohm", "450 ohm")
    _redondeo(F(d.valor["Av0_A"]), "-3.3")
    assert F(d.valor["Av0_B"]) == -5
    assert d.valor["gm_cambia"] is False and d.valor["Q_cambia"] is False


def test_p2122_p1ij_margen_dinamico():
    r = calc_margen_dinamico_mos("5 mA", "5 V", "2 V", "1 V", "500 ohm", "10000 ohm", "50 ohm")
    assert r.sello.veredicto == "verificado" and r.valor["limita"] == "corte"
    tri = F(r.valor["dID_triodo_exacto"]) * 1000
    _redondeo(tri, "6.61")
    assert abs(tri - F("6.5")) > F(1, 20)                                     # DISCREPANCIAS P2122-P1i
    assert F(r.valor["dID_corte"]) == F(-5, 1000)
    _redondeo(F(r.valor["Vo_pico"]), "2.4")                                   # R_D∥R_L·5 mA


def test_p2122_p2_diodo_se_corta():
    base = "C1 c 0 10u\nR2 c 0 1k\nD1 c d DF\nR3 d vb 1k\nVB vb 0 DC 4.3\n"
    s = solve_con_diodos([Tramo(red(base), F(0), None)], "C1", _modelo(F(7, 10)),
                         EstadoInicial("permanente",
                                       circuito_previo=red("VA va 0 DC 16\nR1 va c 1k\n" + base)),
                         Traza())
    a, b = s.tramos
    assert a.estados == {"D1": "ON"} and b.estados == {"D1": "OFF"}
    assert F(a.x0) == 7 and a.xinf == F(5, 2) and a.tau == F(5, 1000)
    assert _ic0(a) == F(-9, 1000)
    _redondeo(F(b.t_ini) * 1000, "2.94")                                      # 5 ms·ln 1,8
    _cerca(F(b.x0), 5, rel=F(1, 10 ** 15))
    assert b.xinf == 0 and b.tau == F(10, 1000)
    _cerca(_ic0(b), F(-5, 1000), rel=F(1, 10 ** 15))


# ---------------------------------------------------------------------------
# Parcial 22-23
# ---------------------------------------------------------------------------

def test_p2223_p1_diodo_entra_en_conduccion():
    base = "C1 c 0 10u\nR2 c 0 1k\nD1 d c DF\nR3 d vb 1k\nVB vb 0 DC 5\n"
    s = solve_con_diodos([Tramo(red(base), F(0), None)], "C1", _modelo(F(6, 10)),
                         EstadoInicial("permanente",
                                       circuito_previo=red("VA va 0 DC 16\nR1 va c 1k\n" + base)),
                         Traza())
    a, b = s.tramos
    assert a.estados == {"D1": "OFF"} and b.estados == {"D1": "ON"}
    assert F(a.x0) == 8 and a.xinf == 0 and a.tau == F(10, 1000) and _ic0(a) == F(-8, 1000)
    _redondeo(F(b.t_ini) * 1000, "5.98")
    _redondeo(F(b.t_ini) * 1000, "6")
    _cerca(F(b.x0), F(22, 5), rel=F(1, 10 ** 15))
    assert b.xinf == F(11, 5) and b.tau == F(5, 1000)
    _cerca(_ic0(b), F(-44, 10 ** 4), rel=F(1, 10 ** 15))                      # −4,4 mA


def _q2223():
    return calc_mos_q_rs("20 V", "186 kohm", "100 kohm", "1000 ohm", "500 ohm", "0.01", "1 V")


def test_p2223_y_p2324_p2_punto_q_ganancias():
    r = _q2223()
    assert r.sello.veredicto == "verificado" and r.valor["region"] == "saturación"
    _cerca(F(r.valor["VG"]), F(2000, 286))
    assert F(r.valor["VG"]) != 7                                              # DISCREPANCIAS P2223-P2a
    _redondeo(F(r.valor["ID"]) * 1000, "10")
    _redondeo(F(r.valor["VDS"]), "5")
    _redondeo(F(r.valor["gm"]) * 1000, "20")
    d = calc_efecto_desacoplo("0.02", "1000 ohm", "50 ohm", "450 ohm")
    assert F(d.valor["Av0_A"]) == -10 and F(d.valor["Av0_B"]) == -20
    el = [("R", "RG", "g", "0", F(186 * 100, 286) * k), ("M", "M1", "g", "d", "s"),
          ("R", "RD", "d", "0", k), ("R", "RS1", "s", "0", 50), ("S", "vs", "g", "0")]
    _cerca(-1 / resuelve(el, "ps", ps={"M1": F(2, 100)}, prueba="d").i("prueba"), k)


def test_p2223_y_p2324_p2_recta_ac_y_margen():
    r = calc_margen_dinamico_mos("10 mA", "5 V", "2 V", "1 V", "1000 ohm", "5000 ohm", "50 ohm")
    assert r.sello.veredicto == "verificado" and r.valor["limita"] == "tríode"
    rac = F(r.valor["R_ac"])
    _cerca(rac, F(5, 6) * k + 50)
    _redondeo((F(1, 100) + 5 / rac) * 1000, "15.7")                          # corte con el eje i_D
    _redondeo(5 + rac / 100, "13.83")                                         # DISCREPANCIAS P2223-P2f
    u = F(r.valor["puntos"]["triodo"][0])
    _redondeo(u, "1.2")                                                       # V_DS,po
    tri = F(r.valor["dID_triodo_exacto"]) * 1000
    _redondeo(tri + 10, "14.3")
    _redondeo(tri, "4.3")                                                     # parcial 22-23
    assert abs(tri - F("4.4")) > F(5, 100)                                    # DISCREPANCIAS P2324-P2e
    assert F(r.valor["dID_corte"]) == F(-1, 100)
    _redondeo(F(r.valor["Vo_pico"]), "3.6")
    _redondeo(F(5, 6) * F("4.4"), "3.7")                                      # su cadena de redondeos


# ---------------------------------------------------------------------------
# Parcial 23-24
# ---------------------------------------------------------------------------

def test_p2324_p1_interruptor_y_diodo():
    base = "VA va 0 DC 9\nRA va a 2k\nD1 a c DF\nRB c 0 2k\nC1 c 0 10u\n"
    s = solve_con_diodos([Tramo(red(base + "RC c e 2k\nVE e 0 DC 24\n"), F(0), None)], "C1",
                         _modelo(F(6, 10)), EstadoInicial("permanente", circuito_previo=red(base)),
                         Traza())
    a, b = s.tramos
    assert a.estados == {"D1": "ON"} and b.estados == {"D1": "OFF"}
    assert F(a.x0) == F(21, 5) and a.xinf == F(54, 5) and a.tau == F(2, 300)  # 4,2 → 10,8; 6,7 ms
    ic0 = _ic0(a) * 1000
    _redondeo(ic0, "9.9")
    _redondeo(F("6.6") / F("0.67"), "9.85")                                  # DISCREPANCIAS P2324-P1
    _redondeo(F(b.t_ini) * 1000, "6.7")
    _cerca(F(b.x0), F(42, 5), rel=F(1, 10 ** 15))                             # 8,4 V, no 9 V
    assert b.xinf == 12 and b.tau == F(10, 1000)
    _cerca(_ic0(b) * 1000, F(36, 10), rel=F(1, 10 ** 15))


# ---------------------------------------------------------------------------
# Final 23-24, págs. 12–19: otra variante (sin enunciado; datos de la resolución)
# ---------------------------------------------------------------------------

def test_f2324v_p1_diodo_se_corta():
    """Izquierda ya reducida a su Thévenin (10 V, 2 kΩ); R4 = R5 = 4 kΩ, I3 = 1 mA."""
    base = "R4 c 0 4k\nC1 c 0 10u\nD1 d c DF\nR5 d 0 4k\nI3 0 d DC 1m\n"
    s = solve_con_diodos([Tramo(red("VT t 0 DC 10\nRT t c 2k\n" + base), F(0), None)], "C1",
                         _modelo(F(6, 10)), EstadoInicial("permanente", circuito_previo=red(base)),
                         Traza())
    a, b = s.tramos
    assert a.estados == {"D1": "ON"} and b.estados == {"D1": "OFF"}
    assert F(a.x0) == F(17, 10) and a.tau == F(10, 1000)
    _redondeo(F(a.xinf), "5.85")
    t1 = F(b.t_ini) * 1000
    _redondeo(t1, "5.27")
    assert abs(t1 - F("5.4")) > F(1, 10)                                      # DISCREPANCIAS F2324v-P1
    _cerca(F(b.x0), F(17, 5), rel=F(1, 10 ** 15))
    assert b.xinf == F(20, 3) and b.tau == F(40, 3000)                        # 6,67 V; 13,3 ms
    _redondeo(b.xinf - F(b.x0), "3.27")
    _redondeo(_ic0(b) * 1000, "2.45")


def test_f2324v_p2_recta_ac():
    vgs = 1 + Decimal(5).sqrt()                                              # K = 0,2 mA/V², 1 mA
    r = calc_margen_dinamico_mos("1 mA", "7 V", f"{vgs} V", "1 V", "10000 ohm", "2500 ohm",
                                 "1000 ohm")
    assert r.sello.veredicto == "verificado" and r.valor["limita"] == "corte"
    assert F(r.valor["R_ac"]) == 3 * k
    _redondeo(F(r.valor["puntos"]["triodo"][0]), "3.3")
    _redondeo(F(r.valor["dID_triodo_exacto"]) * 1000, "1.22")
    assert F(r.valor["dID_corte"]) == F(-1, 1000)
    _redondeo(F(r.valor["Vo_pico"]), "2")
    q = calc_mos_q_rs("20 V", "1.4 Mohm", "600 kohm", "10 kohm", "3 kohm", "0.0002", "1 V")
    assert abs(F(q.valor["VDS"]) - 7) > F(1, 2)                               # DISCREPANCIAS F2324v-P2


def test_f2324v_p3_bjt_seguidor_simbolico():
    rnd = random.Random(2324)
    for _ in range(3):
        RA, RB, RC, RE1, RE2 = (F(rnd.randint(1, 30)) * k for _ in range(5))
        VCC, beta, vbe = F(rnd.randint(10, 30)), F(rnd.randint(50, 200)), F(7, 10)
        el = [("V", "VCC", "vcc", "0", VCC), ("R", "RA", "vcc", "b", RA), ("R", "RB", "b", "0", RB),
              ("Q", "Q1", "b", "c", "e", beta, vbe), ("R", "RC", "vcc", "c", RC),
              ("R", "RE1", "e", "x", RE1), ("R", "RE2", "x", "0", RE2)]
        ib = resuelve(el, "dc").ib("Q1")
        rab = RA * RB / (RA + RB)
        _cerca(ib, (RB / (RA + RB) * VCC - vbe) / (rab + (1 + beta) * (RE1 + RE2)))
        rpi, RL = F(rnd.randint(1, 9)) * k, F(rnd.randint(1, 9)) * k
        ps = {"Q1": (rpi, beta / rpi)}
        sen = [("R", "RAB", "b", "0", rab), ("Q", "Q1", "b", "c", "e", beta, vbe),
               ("R", "RC", "c", "0", RC), ("R", "RE1", "e", "0", RE1), ("S", "vs", "b", "0")]
        _cerca(resuelve(sen, "ps", ps=ps).v["e"], RE1 * (1 + beta) / (rpi + RE1 * (1 + beta)))
        rel = RE1 * RL / (RE1 + RL)
        _cerca(resuelve(sen + [("R", "RL", "e", "0", RL)], "ps", ps=ps).v["e"],
               (1 + beta) * rel / (rpi + rel * (1 + beta)))


def test_f2324v_p4_seguidor_rc_y_sallen_key():
    c = red("V1 in 0 1\nR1 in p 1k\nC1 p 0 1u\n", [("O1", "p", "out", "out")])
    _misma(_h(c, {"R1": "R", "C1": "C"}), lambda R, C, s: 1 / (R * C * s + 1), ("R", "C"))
    c = red("V1 in 0 1\nR1 in x 1k\nR2 x p 1k\nC1 x out 1u\nC2 p 0 1u\n",
            [("O1", "p", "out", "out")])
    _misma(_h(c, {"R1": "R", "R2": "R", "C1": "C", "C2": "C"}),
           lambda R, C, s: 1 / (R * C * s + 1) ** 2, ("R", "C"))


def test_f2324v_p5_cascada_tres_polos():
    _misma_num("V1 in 0 1\nR1 in p {R1}\nC1 p 0 {C1}\nR2 o1 x {R2}\nR3 x q {R2}\nC2 x out {C2}\n"
               "C3 q 0 {C2}\n", [("O1", "p", "o1", "o1"), ("O2", "q", "out", "out")],
               lambda R1, C1, R2, C2, s: 1 / ((R1 * C1 * s + 1) * (R2 * C2 * s + 1) ** 2))
    w0, w1 = 2 * math.pi * 10, 2 * math.pi * 1000
    H = lambda w: w0 * w1 ** 2 / ((1j * w + w0) * (1j * w + w1) ** 2)
    assert abs(abs(H(0)) - 1) < 1e-12 and abs(H(1e7)) < 1e-9                  # paso bajo, 0 dB


@pytest.mark.parametrize("cuerpo, h0, hinf", [
    ("R1 in out 1k\nL1 out m 1m\nC1 m 0 1u\n", 1, 1),        # A: notch (no es paso alto)
    ("L1 in m 1m\nC1 m out 1u\nR1 out 0 1k\n", 0, 0),        # B: paso banda
    ("R1 in m 1k\nC1 m out 1u\nL1 out 0 1m\n", 0, 1),        # C: paso alto
])
def test_f2324v_p6_limites_de_los_tres_filtros(cuerpo, h0, hinf):
    h = _h(red("V1 in 0 1\n" + cuerpo), {"R1": "R", "L1": "L", "C1": "C"})
    v = {"R": F(3), "L": F(2), "C": F(1, 5)}
    assert SB.evalua(h, {**v, "s": F(0)}) == h0
    assert abs(SB.evalua(h, {**v, "s": F(10 ** 12)}) - hinf) < F(1, 10 ** 9)


def test_inventario_de_discrepancias_y_fuera():
    assert len(DISCREPANCIAS) == 8 and len(FUERA) == 6
