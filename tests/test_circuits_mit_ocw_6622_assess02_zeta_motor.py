# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.622 (primavera 2023) Assessment #2, P1 (convertidor zeta): el MOTOR resuelve el régimen permanente y se compara con la solución oficial (regla 11).

Fuente: ``mit6_622_s23_assess02_sol.pdf`` (manuscrita, páginas 2 y 4, leída como imagen el 2026-11-16) y el enunciado ``mit6_622_s23_assessment02.pdf``.
Topología reconstruida de la Fig. 1: V1 entre P (arriba) y masa; L1 de P a X; MOSFET de X a masa; C1 de X (-) a Y (+); diodo con ánodo en Y y cátodo en P
(se comprobó ampliando la figura: la barra del diodo está arriba); L2 de Y a Z; C2 y R entre P y Z; V2 = V(P) - V(Z).
Oficial: (a) VC1 = -V2 (= -D/(1-D) V1); (b) V2/V1 = D/(1-D); (c) solo V1 > 0 (diodo del MOSFET y <vL1> = 0).
Motor: ``sim_transitorio.estacionario`` (disparo periódico, Newton sobre el estado de L y C) sobre el netlist; el diodo se modela con un interruptor
complementario (Ron = 1 mohm, Roff = 1 Gohm), que es el modelo ideal en el que se deriva la fórmula. Valores L, C, R, f elegidos aquí (el enunciado no los da).
Tolerancia: 1 % relativo (Ron finito, rizado y paso T/40 del trapecio; la fórmula es la ideal sin pérdidas).
(c) NO se verifica: con V1 < 0 y el diodo parásito del MOSFET el disparo falla cerrado (no converge); eso no es la respuesta oficial, es un hueco del motor.
"""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import sim_transitorio as ST
from academic_core.domain.circuits.circuits.invariantes import InvarianteRota
from academic_core.domain.circuits.units import parse_quantity as q

CATALOGO = {
    "A2 P1(a) VC1 = -V2": ("-V2 = -D/(1-D) V1", "motor: promediado_literal.regimen_promediado (literal); el disparo periodico queda como contraste"),
    "A2 P1(b) V2/V1 = D/(1-D)": ("D/(1-D)", "motor: promediado_literal.regimen_promediado (literal); el disparo periodico queda como contraste"),
    "A2 P1(c) solo V1 > 0": ("V1 > 0 only (diodo del MOSFET)", "NO SOPORTADO: con V1 < 0 el disparo con diodo parasito falla cerrado; sin confirmacion"),
}

T = D("1e-5")
DIODO = {"Is": q("1e-14 A"), "n": q("1"), "Vt": q("25.85 mV")}


def _sw(ref, a, b, ciclo, retardo=D(0)):
    return Component(ref, "R", q("1 ohm"), {"1": a, "2": b},
                     {"interruptor": {"ron": "0.001", "roff": "1e9", "periodo": str(T),
                                      "ciclo": str(ciclo), "retardo": str(retardo)}})


def zeta(d, v1="12 V", diodo_parasito=False):
    c = Circuit("zeta")
    c.add(Component("V1", "V", q(v1), {"+": "P", "-": "0"}))
    c.add(Component("L1", "L", q("470 uH"), {"1": "P", "2": "X"}))
    c.add(_sw("R1", "X", "0", d))
    c.add(_sw("R2", "Y", "P", 1 - d, d * T))
    c.add(Component("C1", "C", q("22 uF"), {"1": "Y", "2": "X"}))        # estado = V(Y) - V(X) = VC1
    c.add(Component("L2", "L", q("470 uH"), {"1": "Z", "2": "Y"}))
    c.add(Component("C2", "C", q("47 uF"), {"1": "P", "2": "Z"}))        # estado = V2
    c.add(Component("R3", "R", q("20 ohm"), {"1": "P", "2": "Z"}))
    if diodo_parasito:
        c.add(Component("D1", "D", None, {"A": "0", "K": "X"}, dict(DIODO)))
    return c


def _estado(d, **kw):
    return ST.estacionario(zeta(D(d), **kw), T, h=T / 40, motor="rapido" if not kw.get("diodo_parasito") else "exacto")["estado"]


@pytest.mark.parametrize("d", ["0.3", "0.5", "0.6"])
def test_p1b_relacion_de_conversion_parcial(d):
    e = _estado(d)
    dd = float(d)
    assert float(e["C2"]) / 12.0 == pytest.approx(dd / (1 - dd), rel=1e-2)       # oficial: V2/V1 = D/(1-D)


@pytest.mark.parametrize("d", ["0.3", "0.5", "0.6"])
def test_p1a_tension_de_c1_parcial(d):
    e = _estado(d)
    assert float(e["C1"]) == pytest.approx(-float(e["C2"]), rel=1e-2)             # oficial: VC1 = -V2
    dd = float(d)
    assert float(e["C1"]) == pytest.approx(-dd / (1 - dd) * 12.0, rel=1e-2)       # o -D/(1-D) V1


def test_p1_con_el_diodo_parasito_y_v1_positivo_sigue_valiendo_parcial():
    e = _estado("0.5", diodo_parasito=True)
    assert float(e["C2"]) / 12.0 == pytest.approx(1.0, rel=1e-2)


@pytest.mark.xfail(strict=True, raises=InvarianteRota,
                   reason="NO SOPORTADO: con V1 < 0 y el diodo del MOSFET el disparo falla cerrado (estancamiento de Newton); la respuesta oficial (c) no se confirma")
def test_p1c_v1_negativo_no_es_admisible():
    _estado("0.5", v1="-12 V", diodo_parasito=True)


def _estado_literal(on: bool):
    """Circuito de cada estado tal como queda en la Fig. 1 con los conmutadores ideales (CCM): on = MOSFET en corto y
    diodo abierto; off = MOSFET abierto y diodo en corto. Los valores de L, C son irrelevantes (se sustituyen)."""
    c = Circuit("on" if on else "off")
    c.add(Component("V1", "V", q("1 V"), {"+": "P", "-": "0"}))
    c.add(Component("L1", "L", q("1 H"), {"1": "P", "2": "X"}))
    if on:
        c.add(Component("V2", "V", q("0 V"), {"+": "X", "-": "0"}))
    else:
        c.add(Component("V3", "V", q("0 V"), {"+": "Y", "-": "P"}))
    c.add(Component("C1", "C", q("1 F"), {"1": "Y", "2": "X"}))
    c.add(Component("L2", "L", q("1 H"), {"1": "Z", "2": "Y"}))
    c.add(Component("C2", "C", q("1 F"), {"1": "P", "2": "Z"}))
    c.add(Component("R3", "R", q("1 ohm"), {"1": "P", "2": "Z"}))
    return c


def test_p1ab_literal():
    from fractions import Fraction as Fr

    from academic_core.domain.circuits.circuits.promediado_literal import regimen_promediado
    r = regimen_promediado(_estado_literal(True), _estado_literal(False), {"V1": "V1", "R3": "R"})
    oficial_b = lambda D, V1, **_: D / (1 - D) * V1            # noqa: E731  (b) V2 = D/(1-D) V1
    for vals in ({"D": Fr(3, 10), "V1": Fr(12), "R": Fr(20)}, {"D": Fr(2, 3), "V1": Fr(5), "R": Fr(7)}):
        assert r["v_C2"].evalua(vals) == oficial_b(**vals)                          # oficial: V2/V1 = D/(1-D)
        assert r["v_C1"].evalua(vals) == -oficial_b(**vals)                         # oficial: VC1 = -V2


def test_catalogo_cuenta_honestamente():
    ok = [k for k, v in CATALOGO.items() if v[1].startswith("motor")]
    ns = [k for k, v in CATALOGO.items() if v[1].startswith("NO SOPORTADO")]
    par = [k for k, v in CATALOGO.items() if v[1].startswith("PARCIAL")]
    assert (len(ok), len(par), len(ns)) == (2, 0, 1) and len(CATALOGO) == 3
