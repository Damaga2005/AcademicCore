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

Motor (regla 11 de AGENTS.md, revisada el 2026-11-29: el motor resuelve, la prueba solo
transcribe y compara; lo que la prueba aún hace se nombra en ``PARCIALES``):

* Punto Q del MOS con ``R_S``: ``calc_mos_q_rs`` (cuadrática en ``I_D`` con la raíz
  espuria descartada; también la corriente de la fuente); diseño del divisor: ``calc_mos_diseno``.
* Recta de carga ac y margen dinámico: ``calc_margen_dinamico_mos`` (intersección
  exacta recta–parábola, con bisección como segundo camino; cortes con los ejes).
* Pequeña señal: ``pequena_senal_literal.modelo_pequena_senal`` (el motor sustituye el
  MOS por ``g_m·v_gs`` y el BJT por ``r_π`` + ``g_m·v_be``) y el MNA simbólico
  (``transferencia_mna``, ``equivalente_mna``) con ``g_m``, ``R_A``… como símbolos; la
  expresión oficial se compara evaluándola en puntos sembrados. Antes lo hacía un MNA
  propio de las pruebas (``tests._cce_red``): ya no se usa aquí.
* Transitorios: ``solve_transitorio`` / ``solve_con_diodos`` (estados de los diodos y
  el instante de cambio exactos, x(t0+) del permanente previo); ``i_C``/``v_L`` en los
  extremos de cada tramo y la amplitud, del motor (``SolucionTransitorio.dual``/``amplitud``).
* Filtros con op-amp: MNA simbólico (``transferencia_mna``) o ``MnaS`` a 50 cifras.

Los enunciados originales no están en el repositorio (son del usuario): donde la prueba
heredada transcribía un circuito **ya reducido** (pequeña señal con las fuentes de
continua anuladas, o un Thévenin tomado de la resolución), se mantiene esa transcripción y
el apartado queda **PARCIAL** hasta volver a transcribir la figura original.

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
from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import mna_simbolico as MS
from academic_core.domain.circuits.circuits.calc_dispositivos import calc_bjt_q, calc_mos_ps
from academic_core.domain.circuits.circuits.pequena_senal_literal import modelo_pequena_senal
from academic_core.domain.circuits.units import parse_quantity as _pq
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

#: 2026-11-29 (regla 11 revisada): apartados en los que la prueba aún hace parte del trabajo.
PARCIALES = {
    "P1819-P1 (fuente común)": "circuito transcrito ya en pequeña señal (R_A a masa, sin V_DD): falta la figura original",
    "P1819-P2 (drenador común)": "circuito transcrito ya en pequeña señal (R_A a masa, sin V_DD): falta la figura original",
    "P2021-P1 (ganancias)": "ganancias sobre el circuito ya en pequeña señal (C_S en B transcrito como fuente a masa)",
    "P2223-P2 (R_out)": "R_out sobre el circuito ya en pequeña señal",
    "F2324v-P1": "variante sin enunciado: la izquierda se transcribe ya reducida a su Thévenin (10 V, 2 kΩ) de la resolución",
    "F2324v-P3": "variante sin enunciado: circuitos ya en pequeña señal y R_E1 + R_E2 sumadas en la prueba",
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


def _vals(semilla, n=3):
    rnd = random.Random(semilla)
    for _ in range(n):
        yield {x: F(rnd.randint(1, 40), rnd.choice((1, 2, 4, 5))) for x in
               ("RA", "RB", "RD", "RS1", "RL", "gm", "Rg")}


def _modelo(vd):
    return {"D1": ModeloDiodo("D1", "VGAMMA", F(vd))}


def oficial(x):
    """Marca una expresión como **la que imprime la solución** (no es una cuenta de la prueba)."""
    return x


def _circ(*els):
    """``(ref, tipo, valor, pines)``; valores de texto con unidad (o ``None``)."""
    c = Circuit("ps")
    for ref, tipo, valor, pines in els:
        c.add(Component(ref, tipo, _pq(valor) if valor else None, pines))
    return c


def _comp(expr, oficial, valores):
    """La expresión literal del motor contra la oficial (función), en puntos sembrados."""
    for v in valores:
        assert SB.evalua(expr, {**v, "s": F(1)}) == oficial(v), v


def _gv(ps, entrada, salida, simb):
    r = MS.transferencia_mna(ps.circuito, entrada, salida, "0", {**ps.simbolos, **simb})
    assert r is not None and r.estado == "SOLVED", r and r.linea()
    return r.expresion


def _zps(ps, a, simb, sin=()):
    c = Circuit("z")
    for x in ps.circuito.components:
        if x.ref not in sin:
            c.add(x)
    r = MS.equivalente_mna(c, a, "0", {**ps.simbolos, **simb})
    assert r is not None and r.estado == "SOLVED", r and r.linea()
    return r.expresion


# ---------------------------------------------------------------------------
# Parcial 18-19: MOS en pequeña señal (simbólico) y dos transitorios
# ---------------------------------------------------------------------------

_SIMB = {"R1": "RA", "R2": "RB", "R3": "RD", "R4": "RS1"}


def _cs(rl_en=None, rg=False):
    """Fuente común tal como la transcribía la prueba heredada (ya en pequeña señal; PARCIALES)."""
    els = [("R1", "R", "1 ohm", {"1": "g", "2": "0"}), ("R2", "R", "1 ohm", {"1": "g", "2": "0"}),
           ("M1", "M", None, {"D": "d", "G": "g", "S": "s", "B": "0"}),
           ("R3", "R", "1 ohm", {"1": "d", "2": "0"}), ("R4", "R", "1 ohm", {"1": "s", "2": "0"})]
    if rg:
        els += [("R6", "R", "1 ohm", {"1": "x", "2": "g"}), ("V1", "V", "1 V", {"+": "x", "-": "0"})]
    else:
        els += [("V1", "V", "1 V", {"+": "g", "-": "0"})]
    if rl_en:
        els.append(("R5", "R", "1 ohm", {"1": rl_en, "2": "0"}))
    return modelo_pequena_senal(_circ(*els), "V1", {"M1": {"gm": "gm"}})


def test_p1819_p1_fuente_comun_ganancia_rin_rout():
    vals = list(_vals(1819))
    ps = _cs()
    gv = lambda v: -v["gm"] * v["RD"] / (1 + v["RS1"] * v["gm"])
    _comp(_gv(ps, "g", "d", _SIMB), gv, vals)
    _comp(_zps(ps, "g", _SIMB, sin=("V1",)), lambda v: v["RA"] * v["RB"] / (v["RA"] + v["RB"]), vals)   # R_in = RA∥RB
    _comp(_zps(ps, "d", _SIMB), lambda v: v["RD"], vals)                                                # R_out = RD
    # e) v_o = R_L/(R_L+R_out)·G_v·R_in/(R_in+R_g)·Δv_s
    ps = _cs(rl_en="d", rg=True)
    rin = lambda v: v["RA"] * v["RB"] / (v["RA"] + v["RB"])
    _comp(_gv(ps, "x", "d", {**_SIMB, "R5": "RL", "R6": "Rg"}),
          lambda v: v["RL"] / (v["RL"] + v["RD"]) * gv(v) * rin(v) / (rin(v) + v["Rg"]), vals)


def test_p1819_p2_drenador_comun():
    vals = list(_vals(1920))
    ps = _cs()
    _comp(_gv(ps, "g", "s", _SIMB), lambda v: v["gm"] * v["RS1"] / (1 + v["RS1"] * v["gm"]), vals)
    _comp(_zps(ps, "s", _SIMB), lambda v: v["RS1"] / (v["RS1"] * v["gm"] + 1), vals)
    _comp(_zps(ps, "g", _SIMB, sin=("V1",)), lambda v: v["RA"] * v["RB"] / (v["RA"] + v["RB"]), vals)


def test_p1819_p3_bobina_y_condensador():
    antes = red("VA va 0 DC 2\nR2 va x 1k\nR1 x 0 1k\nL1 x 0 20m\n")
    despues = red("R1 x 0 1k\nL1 x 0 20m\n")
    s = solve_transitorio([Tramo(despues, F(0), None)], "L1",
                          EstadoInicial("permanente", circuito_previo=antes))
    (a,) = s.tramos
    assert F(a.x0) == F(2, 1000) and a.xinf == 0 and a.tau == F(20, 10 ** 6)  # 2 mA, 20 µs
    assert s.dual(0) == -2                                                    # v_L(t0+) = −2 V
    previo = red("C1 y 0 0.1u\nR5 y 0 1k\nI9 0 y DC 1m\n")
    tras = red("VA va 0 DC 2\nR3 va y 2k\nI8 y 0 DC 4m\nR4 y 0 2k\nC1 y 0 0.1u\nR5 y 0 1k\n"
               "I9 0 y DC 1m\n")
    s = solve_transitorio([Tramo(tras, F(0), None)], "C1",
                          EstadoInicial("permanente", circuito_previo=previo))
    (b,) = s.tramos
    assert F(b.x0) == 1 and b.xinf == -1 and b.tau == F(50, 10 ** 6)          # 1 V → −1 V, 50 µs
    assert b.rth == 500 and s.dual(0) == F(-4, 1000)                          # −4 mA


# ---------------------------------------------------------------------------
# Parcial 20-21
# ---------------------------------------------------------------------------

def test_p2021_p1_punto_q():
    r = calc_mos_q_rs("15 V", "100 kohm", "200 kohm", "500 ohm", "800 ohm", "0.01", "1 V")
    assert r.sello.veredicto == "verificado" and r.valor["region"] == "saturación"
    assert F(r.valor["VGS"]) == 2 and F(r.valor["ID"]) == F(1, 100) and F(r.valor["VDS"]) == 2
    _cerca(F(r.valor["gm"]), F(2, 100))                                       # 20 mA/V
    _cerca(F(r.valor["I_fuente"]), F(1005, 100 * k))                          # I_font = 10,05 mA


def test_p2021_p1_ganancias_parcial():
    """PARCIAL: circuito ya en pequeña señal (C_S en B: fuente a masa)."""
    r = calc_mos_q_rs("15 V", "100 kohm", "200 kohm", "500 ohm", "800 ohm", "0.01", "1 V")
    gm = F(r.valor["gm"])
    base = [("R1", "R", "100 kohm", {"1": "g", "2": "0"}), ("R2", "R", "200 kohm", {"1": "g", "2": "0"}),
            ("M1", "M", None, {"D": "d", "G": "g", "S": "0", "B": "0"}), ("R3", "R", "500 ohm", {"1": "d", "2": "0"})]
    ps = modelo_pequena_senal(_circ(*base, ("V1", "V", "1 V", {"+": "g", "-": "0"})), "V1", {"M1": {"gm": gm}})
    assert SB.evalua(_gv(ps, "g", "d", {}), {}) == -10                        # C_S en B
    _redondeo(SB.evalua(_zps(ps, "g", {}, sin=("V1",)), {}) / k, "66.7")      # R_in = R_A∥R_B (kΩ)
    ps = modelo_pequena_senal(_circ(*base, ("R4", "R", "10 ohm", {"1": "x", "2": "g"}),
                                    ("R5", "R", "2 kohm", {"1": "d", "2": "0"}),
                                    ("V1", "V", "1 V", {"+": "x", "-": "0"})), "V1", {"M1": {"gm": gm}})
    _redondeo(SB.evalua(_gv(ps, "x", "d", {}), {}), "-8")


def test_p2021_p1i_margen_dinamico():
    r = calc_margen_dinamico_mos("10 mA", "2 V", "2 V", "1 V", "500 ohm", "2000 ohm", "0 ohm")
    assert r.sello.veredicto == "verificado" and r.valor["limita"] == "tríode"
    _redondeo(F(r.valor["puntos"]["triodo"][0]), "1.1")                       # V_DS,po
    _redondeo(F(r.valor["Vo_pico"]), "0.9")                                   # MD = 2 − 1,1


def _p2021_p2():
    base = "R2 c 0 2k\nR3 c vb 2k\nVB vb 0 DC 6\nC1 c 0 15u\n"
    abierto, cerrado = red(base), red("VA va 0 DC 15\nR1 va c 2k\n" + base)
    t1 = F(10, 1000)
    return solve_transitorio([Tramo(cerrado, F(0), t1), Tramo(abierto, t1, None)], "C1",
                             EstadoInicial("permanente", circuito_previo=abierto))


def test_p2021_p2_dos_conmutaciones():
    s = _p2021_p2()
    a, b = s.tramos
    assert F(a.x0) == 3 and a.xinf == 7 and a.tau == F(10, 1000)              # 10 ms
    assert s.dual(0) == F(6, 1000)
    _redondeo(F(b.x0), "5.5")
    _redondeo(s.dual(0, "fin") * 1000, "2.2")                                 # i_C(t1−)
    assert b.xinf == 3 and b.tau == F(15, 1000)
    _redondeo(s.dual(1) * 1000, "-2.5")


def test_p2021_p2_oraculo_forma_cerrada():
    """No es la comparación oficial: v_C(t1) contra la forma cerrada 7 − 4/e (comprobación independiente)."""
    _cerca(F(_p2021_p2().tramos[1].x0), 7 - 4 / F(Decimal(1).exp()))


def _p2021_p3():
    base = "R2 c 0 2k\nC1 c 0 15u\nR3 c d 2k\nD1 vb d DF\nVB vb 0 DC 6.7\n"
    return solve_con_diodos([Tramo(red("VA va 0 DC 15\nR1 va c 2k\n" + base), F(0), None)], "C1",
                            _modelo(F(7, 10)), EstadoInicial("permanente", circuito_previo=red(base)),
                            Traza())


def test_p2021_p3_diodo_cambia_a_off():
    s = _p2021_p3()
    a, b = s.tramos
    assert a.estados == {"D1": "ON"} and b.estados == {"D1": "OFF"}
    assert F(a.x0) == 3 and a.xinf == 7 and a.tau == F(10, 1000)
    _trunca(F(b.t_ini) * 1000, "13.8")                                        # DISCREPANCIAS P2021-P3
    _cerca(F(b.x0), 6, rel=F(1, 10 ** 15))


def test_p2021_p3_oraculo_forma_cerrada():
    """No es la comparación oficial: t = 10 ms·ln 4 (forma cerrada, comprobación independiente)."""
    _cerca(F(_p2021_p3().tramos[1].t_ini), F(Decimal("0.01") * Decimal(4).ln()))


# ---------------------------------------------------------------------------
# Parcial 21-22
# ---------------------------------------------------------------------------

def test_p2122_p1_diseno_q_ganancias():
    r = calc_mos_diseno("5 mA", "10 V", "500 ohm", "500 ohm", "0.005", "1 V", "182 kohm")
    assert r.sello.veredicto == "verificado"
    assert F(r.valor["VGSQ"]) == 2 and F(r.valor["VDSQ"]) == 5
    _cerca(F(r.valor["RB_RA"]), F(9, 11))                                     # 0,82
    g = calc_mos_ps("5 mA", "0.005", "1 V")
    assert F(g.valor["gm"]) == F(1, 100)                                      # 10 mA/V
    d = calc_efecto_desacoplo("0.01", "500 ohm", "50 ohm", "450 ohm")
    _redondeo(F(d.valor["Av0_A"]), "-3.3")
    assert F(d.valor["Av0_B"]) == -5
    assert d.valor["gm_cambia"] is False and d.valor["Q_cambia"] is False


def test_p2122_p1ij_margen_dinamico():
    r = calc_margen_dinamico_mos("5 mA", "5 V", "2 V", "1 V", "500 ohm", "10000 ohm", "50 ohm")
    assert r.sello.veredicto == "verificado" and r.valor["limita"] == "corte"
    tri = F(r.valor["dID_triodo_exacto"]) * 1000
    _redondeo(tri, "6.61")
    with pytest.raises(AssertionError):
        _redondeo(tri, "6.5")                                                 # DISCREPANCIAS P2122-P1i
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
    assert s.dual(0) == F(-9, 1000)
    _redondeo(F(b.t_ini) * 1000, "2.94")                                      # 5 ms·ln 1,8
    _cerca(F(b.x0), 5, rel=F(1, 10 ** 15))
    assert b.xinf == 0 and b.tau == F(10, 1000)
    _cerca(s.dual(1), F(-5, 1000), rel=F(1, 10 ** 15))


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
    assert F(a.x0) == 8 and a.xinf == 0 and a.tau == F(10, 1000) and s.dual(0) == F(-8, 1000)
    _redondeo(F(b.t_ini) * 1000, "5.98")
    _redondeo(F(b.t_ini) * 1000, "6")
    _cerca(F(b.x0), F(22, 5), rel=F(1, 10 ** 15))
    assert b.xinf == F(11, 5) and b.tau == F(5, 1000)
    _cerca(s.dual(1), F(-44, 10 ** 4), rel=F(1, 10 ** 15))                    # −4,4 mA


def _q2223():
    return calc_mos_q_rs("20 V", "186 kohm", "100 kohm", "1000 ohm", "500 ohm", "0.01", "1 V")


def test_p2223_y_p2324_p2_punto_q_ganancias():
    r = _q2223()
    assert r.sello.veredicto == "verificado" and r.valor["region"] == "saturación"
    _cerca(F(r.valor["VG"]), F(2000, 286))                                    # impreso: 20·100/286
    assert F(r.valor["VG"]) != 7                                              # DISCREPANCIAS P2223-P2a
    _redondeo(F(r.valor["ID"]) * 1000, "10")
    _redondeo(F(r.valor["VDS"]), "5")
    _redondeo(F(r.valor["gm"]) * 1000, "20")
    d = calc_efecto_desacoplo("0.02", "1000 ohm", "50 ohm", "450 ohm")
    assert F(d.valor["Av0_A"]) == -10 and F(d.valor["Av0_B"]) == -20


def test_p2223_y_p2324_p2_rout_parcial():
    """PARCIAL: R_out sobre el circuito ya en pequeña señal."""
    els = [("R1", "R", "186 kohm", {"1": "g", "2": "0"}), ("R2", "R", "100 kohm", {"1": "g", "2": "0"}),
           ("M1", "M", None, {"D": "d", "G": "g", "S": "s", "B": "0"}), ("R3", "R", "1 kohm", {"1": "d", "2": "0"}),
           ("R4", "R", "50 ohm", {"1": "s", "2": "0"}), ("V1", "V", "1 V", {"+": "g", "-": "0"})]
    ps = modelo_pequena_senal(_circ(*els), "V1", {"M1": {"gm": F(2, 100)}})
    _cerca(SB.evalua(_zps(ps, "d", {}), {}), k)


def test_p2223_y_p2324_p2_recta_ac_y_margen():
    r = calc_margen_dinamico_mos("10 mA", "5 V", "2 V", "1 V", "1000 ohm", "5000 ohm", "50 ohm")
    assert r.sello.veredicto == "verificado" and r.valor["limita"] == "tríode"
    _cerca(F(r.valor["R_ac"]), oficial(F(5, 6) * k + 50))                     # impreso: R_D∥R_L + R_S1
    _redondeo(F(r.valor["puntos"]["eje_iD"][1]) * 1000, "15.7")               # corte con el eje i_D
    _redondeo(F(r.valor["puntos"]["corte"][0]), "13.83")                      # DISCREPANCIAS P2223-P2f
    _redondeo(F(r.valor["puntos"]["triodo"][0]), "1.2")                       # V_DS,po
    _redondeo(F(r.valor["puntos"]["triodo"][1]) * 1000, "14.3")               # i_D,po
    tri = F(r.valor["dID_triodo_exacto"]) * 1000
    _redondeo(tri, "4.3")                                                     # parcial 22-23
    with pytest.raises(AssertionError):
        _redondeo(tri, "4.4")                                                 # DISCREPANCIAS P2324-P2e
    assert F(r.valor["dID_corte"]) == F(-1, 100)
    _redondeo(F(r.valor["Vo_pico"]), "3.6")


def test_p2324_p2e_cadena_de_redondeos_de_la_resolucion_oraculo():
    """No es del motor: reproduce la cadena de redondeos de la resolución (5/6·4,4 → 3,7)."""
    _redondeo(F(5, 6) * F("4.4"), "3.7")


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
    _redondeo(s.dual(0) * 1000, "9.9")
    _redondeo(F(b.t_ini) * 1000, "6.7")
    _cerca(F(b.x0), F(42, 5), rel=F(1, 10 ** 15))                             # 8,4 V, no 9 V
    assert b.xinf == 12 and b.tau == F(10, 1000)
    _cerca(s.dual(1) * 1000, F(36, 10), rel=F(1, 10 ** 15))


def test_p2324_p1_cadena_de_redondeos_de_la_resolucion_oraculo():
    """No es del motor: 6,6 V / 0,67 kΩ = 9,85 mA (la R∥R∥R redondeada de la resolución)."""
    _redondeo(F("6.6") / F("0.67"), "9.85")                                  # DISCREPANCIAS P2324-P1


# ---------------------------------------------------------------------------
# Final 23-24, págs. 12–19: otra variante (sin enunciado; datos de la resolución)
# ---------------------------------------------------------------------------

def test_f2324v_p1_diodo_se_corta_parcial():
    """PARCIAL: izquierda ya reducida a su Thévenin (10 V, 2 kΩ) de la resolución; R4 = R5 = 4 kΩ, I3 = 1 mA."""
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
    with pytest.raises(AssertionError):
        _redondeo(t1, "5.4")                                                  # DISCREPANCIAS F2324v-P1
    _cerca(F(b.x0), F(17, 5), rel=F(1, 10 ** 15))
    assert b.xinf == F(20, 3) and b.tau == F(40, 3000)                        # 6,67 V; 13,3 ms
    _redondeo(s.amplitud(1), "3.27")
    _redondeo(s.dual(1) * 1000, "2.45")


def test_f2324v_p2_recta_ac():
    g = calc_mos_ps("1 mA", "0.0002", "1 V")                                 # K = 0,2 mA/V², 1 mA: V_GS del motor
    r = calc_margen_dinamico_mos("1 mA", "7 V", f"{g.valor['Vgs']} V", "1 V", "10000 ohm", "2500 ohm",
                                 "1000 ohm")
    assert r.sello.veredicto == "verificado" and r.valor["limita"] == "corte"
    assert F(r.valor["R_ac"]) == 3 * k
    _redondeo(F(r.valor["puntos"]["triodo"][0]), "3.3")
    _redondeo(F(r.valor["dID_triodo_exacto"]) * 1000, "1.22")
    assert F(r.valor["dID_corte"]) == F(-1, 1000)
    _redondeo(F(r.valor["Vo_pico"]), "2")
    q = calc_mos_q_rs("20 V", "1.4 Mohm", "600 kohm", "10 kohm", "3 kohm", "0.0002", "1 V")
    with pytest.raises(AssertionError):
        _redondeo(F(q.valor["VDS"]), "7")                                     # DISCREPANCIAS F2324v-P2


def test_f2324v_p3_bjt_seguidor_simbolico_parcial():
    """PARCIAL: variante sin enunciado; R_E1 + R_E2 se suman aquí y los circuitos de señal están ya reducidos."""
    rnd = random.Random(2324)
    for _ in range(3):
        RA, RB, RC, RE1, RE2 = (F(rnd.randint(1, 30)) * k for _ in range(5))
        VCC, beta = F(rnd.randint(10, 30)), F(rnd.randint(50, 200))
        r = calc_bjt_q(f"{VCC} V", f"{RA} ohm", f"{RB} ohm", f"{RC} ohm", f"{RE1 + RE2} ohm", beta=f"{beta}")
        ib = (F(r.valor["IE"]) - F(r.valor["IC"]))
        rab = RA * RB / (RA + RB)
        _cerca(ib, (RB / (RA + RB) * VCC - F(7, 10)) / (rab + (1 + beta) * (RE1 + RE2)), rel=F(1, 10 ** 15))
    vals = [{"RAB": F(a), "RE1": F(b), "RL": F(c), "rpi": F(d), "gm": F(e, d)}
            for a, b, c, d, e in ((3, 2, 7, 5, 100), (11, 4, 1, 2, 60), (6, 9, 3, 8, 150))]
    base = [("R1", "R", "1 ohm", {"1": "b", "2": "0"}), ("Q1", "Q", None, {"B": "b", "C": "c", "E": "e"}),
            ("R2", "R", "1 ohm", {"1": "c", "2": "0"}), ("R3", "R", "1 ohm", {"1": "e", "2": "0"}),
            ("V1", "V", "1 V", {"+": "b", "-": "0"})]
    simb = {"R1": "RAB", "R2": "RC", "R3": "RE1", "R4": "RL"}
    ps = modelo_pequena_senal(_circ(*base), "V1", {"Q1": {"gm": "gm", "rpi": "rpi"}})
    beta = lambda v: v["gm"] * v["rpi"]
    _comp(_gv(ps, "b", "e", simb), lambda v: v["RE1"] * (1 + beta(v)) / (v["rpi"] + v["RE1"] * (1 + beta(v))),
          [{**v, "RC": F(1)} for v in vals])
    ps = modelo_pequena_senal(_circ(*base, ("R4", "R", "1 ohm", {"1": "e", "2": "0"})), "V1",
                              {"Q1": {"gm": "gm", "rpi": "rpi"}})
    rel = lambda v: v["RE1"] * v["RL"] / (v["RE1"] + v["RL"])
    _comp(_gv(ps, "b", "e", simb), lambda v: (1 + beta(v)) * rel(v) / (v["rpi"] + rel(v) * (1 + beta(v))),
          [{**v, "RC": F(1)} for v in vals])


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


@pytest.mark.parametrize("cuerpo, h0, hinf", [
    ("R1 in out 1k\nL1 out m 1m\nC1 m 0 1u\n", 1, 1),        # A: notch (no es paso alto)
    ("L1 in m 1m\nC1 m out 1u\nR1 out 0 1k\n", 0, 0),        # B: paso banda
    ("R1 in m 1k\nC1 m out 1u\nL1 out 0 1m\n", 0, 1),        # C: paso alto
])
def test_f2324v_p6_limites_de_los_tres_filtros(cuerpo, h0, hinf):
    h = _h(red("V1 in 0 1\n" + cuerpo), {"R1": "R", "L1": "L", "C1": "C"})
    v = {"R": F(3), "L": F(2), "C": F(1, 5)}
    assert SB.evalua(h, {**v, "s": F(0)}) == h0
    assert SB.evalua(h, {**v, "s": F(10 ** 12)}) == pytest.approx(hinf, abs=1e-9)


def test_inventario_de_discrepancias_y_fuera():
    assert len(DISCREPANCIAS) == 8 and len(FUERA) == 6 and len(PARCIALES) == 6
