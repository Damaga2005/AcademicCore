# SPDX-License-Identifier: MIT
"""2026-11-29: el circuito de pequeña señal que monta el motor (``modelo_pequena_senal``), la
magnitud dual y la amplitud de un tramo de transitorio, la corriente de la fuente del punto Q del
MOS y el corte de la recta ac con el eje i_D.

Oráculos: fórmulas de libro de las tres configuraciones (fuente común con R_S, drenador común,
emisor común con r_π) evaluadas en puntos sembrados; ``ac.small_signal`` no se usa porque necesita
el punto de trabajo y aquí los parámetros son datos. Límites: frecuencia media, sin capacidades
del transistor."""

from __future__ import annotations

from fractions import Fraction as F

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import mna_simbolico as MS
from academic_core.domain.circuits.circuits import simbolico as SB
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.dispositivos_ext import calc_mos_q_rs
from academic_core.domain.circuits.circuits.etapas import calc_margen_dinamico_mos
from academic_core.domain.circuits.circuits.pequena_senal_literal import modelo_pequena_senal
from academic_core.domain.circuits.circuits.transitorio import EstadoInicial, Tramo, solve_transitorio
from academic_core.domain.circuits.units import parse_quantity as q

PUNTOS = [{"RD": F(3), "RS": F(1, 2), "gm": F(7), "RL": F(5), "rpi": F(2), "ro": F(11)},
          {"RD": F(40), "RS": F(9), "gm": F(1, 3), "RL": F(1, 4), "rpi": F(13), "ro": F(2, 7)}]


def _c(*els):
    c = Circuit("t")
    for ref, tipo, valor, pines in els:
        c.add(Component(ref, tipo, q(valor) if valor else None, pines))
    return c


def _amp(tipo="M", con_cs=False, ro=False):
    dev = (("M1", "M", None, {"D": "d", "G": "g", "S": "s", "B": "0"}) if tipo == "M"
           else ("Q1", "Q", None, {"C": "d", "B": "g", "E": "s"}))
    els = [("V1", "V", "12 V", {"+": "vdd", "-": "0"}), ("V2", "V", "1 V", {"+": "x", "-": "0"}),
           ("C1", "C", "1 uF", {"1": "x", "2": "g"}), ("R1", "R", "100 kohm", {"1": "vdd", "2": "g"}),
           ("R2", "R", "50 kohm", {"1": "g", "2": "0"}), ("R3", "R", "1 kohm", {"1": "vdd", "2": "d"}),
           ("R4", "R", "1 kohm", {"1": "s", "2": "0"}), ("L1", "L", "1 mH", {"1": "d", "2": "y"}),
           ("I1", "I", "1 mA", {"+": "y", "-": "0"}), dev]
    if con_cs:
        els.append(("C2", "C", "1 uF", {"1": "s", "2": "0"}))
    p = {"gm": "gm"}
    if tipo == "Q":
        p["rpi"] = "rpi"
    if ro:
        p["ro"] = "ro"
    return modelo_pequena_senal(_c(*els), "V2", {dev[0]: p})


def _h(ps, salida, simb):
    r = MS.transferencia_mna(ps.circuito, "x", salida, "0", {**ps.simbolos, **simb})
    assert r is not None and r.estado == "SOLVED", r and r.linea()
    return r.expresion


def _igual(expr, f):
    for v in PUNTOS:
        assert SB.evalua(expr, {**v, "s": F(1)}) == f(v), v


def test_fuente_comun_con_rs():
    ps = _amp()
    _igual(_h(ps, "d", {"R3": "RD", "R4": "RS"}), lambda v: -v["gm"] * v["RD"] / (1 + v["gm"] * v["RS"]))
    assert any("C1 → cortocircuito" in t for t in ps.sustituciones)
    assert any("V1 → cortocircuito" in t for t in ps.sustituciones)
    assert any("L1 → circuito abierto" in t for t in ps.sustituciones)
    assert any("I1 → circuito abierto" in t for t in ps.sustituciones)


def test_fuente_comun_desacoplada_y_con_ro():
    ps = _amp(con_cs=True, ro=True)
    _igual(_h(ps, "d", {"R3": "RD", "R4": "RS"}), lambda v: -v["gm"] * v["RD"] * v["ro"] / (v["RD"] + v["ro"]))


def test_drenador_comun():
    _igual(_h(_amp(), "s", {"R3": "RD", "R4": "RS"}), lambda v: v["gm"] * v["RS"] / (1 + v["gm"] * v["RS"]))


def test_emisor_comun_con_re():
    beta = lambda v: v["gm"] * v["rpi"]
    _igual(_h(_amp("Q"), "d", {"R3": "RD", "R4": "RS"}),
           lambda v: -beta(v) * v["RD"] / (v["rpi"] + (1 + beta(v)) * v["RS"]))


def test_parametros_numericos():
    ps = modelo_pequena_senal(_c(("V2", "V", "1 V", {"+": "g", "-": "0"}), ("R3", "R", "2 kohm", {"1": "d", "2": "0"}),
                                 ("M1", "M", None, {"D": "d", "G": "g", "S": "0", "B": "0"})), "V2",
                              {"M1": {"gm": F(1, 100)}})
    assert SB.evalua(_h_g(ps), {}) == -20


def _h_g(ps):
    return MS.transferencia_mna(ps.circuito, "g", "d", "0", ps.simbolos).expresion


@pytest.mark.parametrize("params", [{}, {"M1": {}}, {"M1": {"rpi": "r"}}])
def test_faltan_parametros(params):
    c = _c(("V2", "V", "1 V", {"+": "g", "-": "0"}), ("M1", "M", None, {"D": "d", "G": "g", "S": "0", "B": "0"}))
    with pytest.raises(EntradaInvalida):
        modelo_pequena_senal(c, "V2", params)


def test_bjt_sin_rpi_y_senal_desconocida():
    c = _c(("V2", "V", "1 V", {"+": "g", "-": "0"}), ("Q1", "Q", None, {"C": "d", "B": "g", "E": "0"}))
    with pytest.raises(EntradaInvalida, match="rpi"):
        modelo_pequena_senal(c, "V2", {"Q1": {"gm": "gm"}})
    with pytest.raises(EntradaInvalida):
        modelo_pequena_senal(c, "V9", {"Q1": {"gm": "gm", "rpi": "r"}})


def _rc():
    c = _c(("V1", "V", "10 V", {"+": "a", "-": "0"}), ("R1", "R", "1 kohm", {"1": "a", "2": "b"}),
           ("C1", "C", "1 uF", {"1": "b", "2": "0"}))
    sin = _c(("R1", "R", "1 kohm", {"1": "b", "2": "0"}), ("C1", "C", "1 uF", {"1": "b", "2": "0"}))
    return solve_transitorio([Tramo(c, F(0), F(1, 1000)), Tramo(sin, F(1, 1000), None)], "C1",
                             EstadoInicial("valor", F(0)))


def test_dual_y_amplitud_del_rc():
    s = _rc()
    assert s.dual(0) == F(10, 1000)                     # i_C(0+) = 10 V / 1 kΩ
    assert s.amplitud(0) == 10
    vfin = F(s.evalua(F(1, 1000)))                      # v_C(1 ms) = 10(1 − e^−1)
    assert abs(s.dual(0, "fin") - (10 - vfin) / 1000) < F(1, 10 ** 40)
    assert abs(s.dual(1) - (-vfin / 1000)) < F(1, 10 ** 40)    # descarga por R1
    with pytest.raises(EntradaInvalida):
        s.dual(1, "fin")
    with pytest.raises(EntradaInvalida):
        s.dual(0, "medio")


def test_dual_de_una_bobina_es_una_tension():
    c = _c(("V1", "V", "5 V", {"+": "a", "-": "0"}), ("R1", "R", "10 ohm", {"1": "a", "2": "b"}),
           ("L1", "L", "1 mH", {"1": "b", "2": "0"}))
    s = solve_transitorio([Tramo(c, F(0), None)], "L1", EstadoInicial("valor", F(0)))
    assert s.dual(0) == 5                                # v_L(0+) = 5 V


def test_corriente_de_la_fuente_y_corte_con_el_eje():
    r = calc_mos_q_rs("15 V", "100 kohm", "200 kohm", "500 ohm", "800 ohm", "0.01", "1 V")
    assert F(r.valor["I_fuente"]) == F(15, 300000) + F(r.valor["ID"])
    m = calc_margen_dinamico_mos("10 mA", "5 V", "2 V", "1 V", "1000 ohm", "5000 ohm", "50 ohm")
    rac = F(m.valor["R_ac"])
    assert F(m.valor["puntos"]["eje_iD"][1]) == pytest.approx(F(1, 100) + 5 / rac, rel=1e-25)
