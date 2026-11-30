# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.622 (primavera 2023) Assessment #4, P1 (convertidor con inductor con toma): el MOTOR resuelve el régimen permanente y se compara con lo oficial (regla 11).

Fuente: ``mit6_622_s23_assess04_sol.pdf`` (manuscrita, páginas 3-4, leída como imagen el 2026-11-16) y ``mit6_622_s23_assessment04.pdf``.
Oficial: (b) V2/V1 = D / ((1 + N1/N2) D - N1/N2); (c) V1 > 0 y V2 < 0; (d) con N1 = N2, V2/V1 = D/(2D-1) y 0 < D < 0.5.
Topología (Fig. 1): V1 -> interruptor q(t) -> A; devanado N1 de A a la toma B (punto en A); devanado N2 de B a C (punto en B); diodo de C a masa
(ánodo en C); C y R entre B y masa; V2 = V(B). Modelo del propio enunciado (a): inductancia magnetizante Lm sobre N1 + transformador ideal (elemento ``T``
del motor, n = N2/N1) en el trazado de la solución, ya que ``T`` del motor impone V(3)-V(4) = n (V(1)-V(2)).
Motor: ``sim_transitorio.estacionario`` (disparo periódico). Valores de Lm, C, R, f y V1 elegidos aquí (el enunciado no los da).
Para (b) el diodo es un interruptor complementario (Ron = 1 mohm): es el modelo ideal en el que se deriva la fórmula. Para (c)/(d) se usa un diodo real
con V1 = 100 V (caída de ~0,7 V: 1-2 %).
Tolerancia: 3 % relativo (Ron/caída del diodo finitos, rizado y paso T/40 del trapecio; la fórmula oficial es ideal).
NO se confirma: que V1 < 0 y D > 0.5 sean INadmisibles; con diodo real el disparo falla cerrado en ambos casos (no converge), lo cual no es la respuesta oficial.
(a) es un dibujo: sin motor.
"""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import sim_transitorio as ST
from academic_core.domain.circuits.circuits.invariantes import InvarianteRota
from academic_core.domain.circuits.units import parse_quantity as q

CATALOGO = {
    "A4 P1(a) modelo equivalente (dibujo)": ("Lm + transformador ideal", "NO SOPORTADO: es un dibujo; el netlist de este fichero lo usa pero no se compara con nada impreso"),
    "A4 P1(b) V2/V1 = D/((1+N1/N2)D - N1/N2)": ("D/((1+N1/N2)D-N1/N2)", "motor: promediado_literal.regimen_promediado (literal, n = N2/N1 simbolico)"),
    "A4 P1(c) V1 > 0 y V2 < 0 permitidas": ("V1 > 0, V2 < 0", "PARCIAL: respuesta simbolica; L, C, R, f, V1 y D los elige la prueba (motor: sim_transitorio.estacionario (caso admisible))"),
    "A4 P1(c) V1 < 0 no admisible": ("solo V1 > 0", "NO SOPORTADO: con V1 < 0 el disparo con diodo falla cerrado; sin confirmacion"),
    "A4 P1(d) 0 < D < 0.5 funciona con N1 = N2": ("V2/V1 = D/(2D-1)", "motor: promediado_literal.regimen_promediado con N1 = N2"),
    "A4 P1(d) D > 0.5 no admisible": ("0 < D < 0.5", "NO SOPORTADO: con D = 0.6 el disparo con diodo falla cerrado; sin confirmacion"),
}

T = D("1e-5")
DIODO = {"Is": q("1e-14 A"), "n": q("1"), "Vt": q("25.85 mV")}


def _sw(ref, a, b, ciclo, retardo=D(0)):
    return Component(ref, "R", q("1 ohm"), {"1": a, "2": b},
                     {"interruptor": {"ron": "0.001", "roff": "1e9", "periodo": str(T),
                                      "ciclo": str(ciclo), "retardo": str(retardo)}})


def toma(d, n1_n2, v1="12 V", diodo=False):
    c = Circuit("toma")
    c.add(Component("V1", "V", q(v1), {"+": "P", "-": "0"}))
    c.add(_sw("R1", "P", "A", d))
    c.add(Component("L1", "L", q("500 uH"), {"1": "A", "2": "B"}))                      # magnetizante sobre N1
    c.add(Component("T1", "T", q(str(1 / n1_n2)), {"1": "A", "2": "B", "3": "B", "4": "K"}))   # n = N2/N1
    if diodo:
        c.add(Component("D1", "D", None, {"A": "K", "K": "0"}, dict(DIODO)))
    else:
        c.add(_sw("R2", "K", "0", 1 - d, d * T))
    c.add(Component("C1", "C", q("47 uF"), {"1": "B", "2": "0"}))                       # estado = V2
    c.add(Component("R3", "R", q("20 ohm"), {"1": "B", "2": "0"}))
    return c


def _v2(d, n1_n2, **kw):
    p = ST.estacionario(toma(D(d), D(n1_n2), **kw), T, h=T / 40, motor="exacto" if kw.get("diodo") else "rapido")
    return float(p["estado"]["C1"])


@pytest.mark.parametrize("d,r", [("0.3", "1"), ("0.4", "1"), ("0.5", "2"), ("0.3", "0.5")])
def test_p1b_relacion_de_conversion_parcial(d, r):
    dd, rr = float(d), float(r)
    assert _v2(d, r) / 12.0 == pytest.approx(dd / ((1 + rr) * dd - rr), rel=3e-2)       # oficial (b)


def test_p1c_v1_positiva_da_v2_negativa_con_diodo_real_parcial():
    v2 = _v2("0.3", "1", v1="100 V", diodo=True)
    assert v2 < 0                                                                       # oficial (c): V2 < 0 con V1 > 0
    assert v2 / 100.0 == pytest.approx(0.3 / (2 * 0.3 - 1), rel=3e-2)                   # (d) D/(2D-1)


def test_p1d_intervalo_permitido_muestra_dentro_parcial():
    assert _v2("0.4", "1") / 12.0 == pytest.approx(0.4 / (0.8 - 1), rel=3e-2)


@pytest.mark.xfail(strict=True, raises=InvarianteRota,
                   reason="NO SOPORTADO: con V1 < 0 el disparo con diodo falla cerrado (estancamiento de Newton); la respuesta oficial (c) no se confirma")
def test_p1c_v1_negativa_no_admisible():
    _v2("0.3", "1", v1="-100 V", diodo=True)


@pytest.mark.xfail(strict=True, raises=InvarianteRota,
                   reason="NO SOPORTADO: con D = 0.6 y diodo real el disparo falla cerrado; la respuesta oficial (d) D < 0.5 no se confirma")
def test_p1d_d_mayor_que_un_medio_no_admisible():
    _v2("0.6", "1", v1="100 V", diodo=True)


def _toma_literal(on: bool, n="n"):
    """Estados con conmutadores ideales (CCM): on = interruptor en corto y diodo abierto; off = al reves. Lm sobre N1 y
    transformador ideal n = N2/N1 (modelo del apartado (a))."""
    c = Circuit("on" if on else "off")
    c.add(Component("V1", "V", q("1 V"), {"+": "P", "-": "0"}))
    if on:
        c.add(Component("V2", "V", q("0 V"), {"+": "P", "-": "A"}))
    else:
        c.add(Component("V3", "V", q("0 V"), {"+": "K", "-": "0"}))
    c.add(Component("L1", "L", q("1 H"), {"1": "A", "2": "B"}))
    c.add(Component("T1", "T", q("1"), {"1": "A", "2": "B", "3": "B", "4": "K"}))
    c.add(Component("C1", "C", q("1 F"), {"1": "B", "2": "0"}))
    c.add(Component("R3", "R", q("1 ohm"), {"1": "B", "2": "0"}))
    return c


def test_p1b_literal():
    from fractions import Fraction as Fr

    from academic_core.domain.circuits.circuits.promediado_literal import regimen_promediado
    r = regimen_promediado(_toma_literal(True), _toma_literal(False), {"V1": "V1", "R3": "R", "T1": "n"})
    # oficial (b): V2 = V1·D/((1 + N1/N2)·D − N1/N2); el elemento T del modelo tiene n = N2/N1, es decir N1/N2 = 1/n
    oficial = lambda D, n, V1, **_: V1 * D / ((1 + 1 / n) * D - 1 / n)   # noqa: E731
    for vals in ({"D": Fr(3, 10), "n": Fr(1), "V1": Fr(12), "R": Fr(20)}, {"D": Fr(1, 2), "n": Fr(2), "V1": Fr(12), "R": Fr(20)},
                 {"D": Fr(3, 10), "n": Fr(1, 2), "V1": Fr(12), "R": Fr(20)}):
        assert r["v_C1"].evalua(vals) == oficial(**vals)


def test_p1d_literal_con_n1_igual_a_n2():
    from fractions import Fraction as Fr

    from academic_core.domain.circuits.circuits.promediado_literal import regimen_promediado
    r = regimen_promediado(_toma_literal(True), _toma_literal(False), {"V1": "V1", "R3": "R"})   # T1 con n = 1 numerico
    for D_ in (Fr(1, 5), Fr(2, 5)):
        oficial = lambda D, V1: V1 * D / (2 * D - 1)                    # noqa: E731  oficial (d): V2/V1 = D/(2D-1)
        assert r["v_C1"].evalua({"D": D_, "V1": Fr(1), "R": Fr(3)}) == oficial(D_, Fr(1))


def test_catalogo_cuenta_honestamente():
    ok = [k for k, v in CATALOGO.items() if v[1].startswith("motor")]
    ns = [k for k, v in CATALOGO.items() if v[1].startswith("NO SOPORTADO")]
    par = [k for k, v in CATALOGO.items() if v[1].startswith("PARCIAL")]
    assert (len(ok), len(par), len(ns)) == (2, 1, 3) and len(CATALOGO) == 6
