# SPDX-License-Identifier: MIT
"""CI-2 ola 2 (§4.6): diodos a tramos con estados comprobados.

Cada estado se resuelve lineal sellado y se comprueba con números; el OFF
va por Vth del puerto (quitar la rama flota y flotar no confirma nada). La
frontera exacta (v == Vγ) sale consistente por los dos lados y se avisa en
vez de elegirse en silencio.
"""

from __future__ import annotations

from fractions import Fraction

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.pasos import Traza
from academic_core.domain.circuits.circuits.tramos import (
    ModeloDiodo, ModeloInconsistente, solve_piecewise,
)
from academic_core.domain.circuits.units import parse_quantity as q


def comp(ref, tipo, valor, pines):
    if valor is None:
        return Component(ref, tipo, None, pines)
    return Component(ref, tipo, q(valor), pines)


def rect(v="10 V"):
    c = Circuit("rect")
    c.add(comp("V1", "V", v, {"+": "n1", "-": "0"}))
    c.add(comp("R1", "R", "1 kohm", {"1": "n1", "2": "n2"}))
    c.add(comp("D1", "D", None, {"A": "n2", "K": "0"}))
    return c


def test_directo_conduce():
    t = Traza()
    sol = solve_piecewise(rect(), {"D1": ModeloDiodo("D1")}, t)
    assert sol.estados == {"D1": "ON"} and sol.alternativas == 0
    assert sol.solucion.corrientes["D1"] == Fraction(93, 10000)
    assert sol.solucion.tensiones["n2"] == Fraction(7, 10)
    assert any("REFUTADA" in p.despues for p in t.pasos)


def test_inverso_bloquea():
    sol = solve_piecewise(rect("-10 V"), {"D1": ModeloDiodo("D1")}, Traza())
    assert sol.estados == {"D1": "OFF"}
    assert sol.solucion.corrientes["D1"] == 0
    assert len(sol.refutados) == 1 and "al revés" in sol.refutados[0][1]


def test_ideal_sin_umbral():
    c = Circuit("id")
    c.add(comp("V1", "V", "5 V", {"+": "n1", "-": "0"}))
    c.add(comp("R1", "R", "10 ohm", {"1": "n1", "2": "n2"}))
    c.add(comp("D1", "D", None, {"A": "n2", "K": "0"}))
    sol = solve_piecewise(c, {"D1": ModeloDiodo("D1", "IDEAL",
                                               Fraction(0))}, Traza())
    assert sol.estados == {"D1": "ON"}
    assert sol.solucion.corrientes["D1"] == Fraction(1, 2)


def test_or_gana_el_mayor():
    c = Circuit("or")
    c.add(comp("V1", "V", "5 V", {"+": "a", "-": "0"}))
    c.add(comp("V2", "V", "3 V", {"+": "b", "-": "0"}))
    c.add(comp("D1", "D", None, {"A": "a", "K": "o"}))
    c.add(comp("D2", "D", None, {"A": "b", "K": "o"}))
    c.add(comp("R1", "R", "1 kohm", {"1": "o", "2": "0"}))
    sol = solve_piecewise(c, {"D1": ModeloDiodo("D1"), "D2": ModeloDiodo("D2")},
                          Traza())
    assert sol.estados == {"D1": "ON", "D2": "OFF"}
    assert sol.solucion.tensiones["o"] == Fraction(43, 10)  # 5 − 0.7


def test_vgamma_mas_rs():
    c = Circuit("rs")
    c.add(comp("V1", "V", "10 V", {"+": "n1", "-": "0"}))
    c.add(comp("R1", "R", "1 kohm", {"1": "n1", "2": "n2"}))
    c.add(comp("D1", "D", None, {"A": "n2", "K": "0"}))
    sol = solve_piecewise(c, {"D1": ModeloDiodo("D1", "VGAMMA_RS",
                                                Fraction(7, 10),
                                                Fraction(100))}, Traza())
    assert sol.estados == {"D1": "ON"}
    # (10 − 0.7)/(1000 + 100)
    assert sol.solucion.corrientes["D1"] == Fraction(93, 11000)


def test_frontera_exacta_avisa_no_elige():
    # divisor que deja justo Vγ en el nudo: ON (i=0) y OFF cuadran
    c = Circuit("borde")
    c.add(comp("V1", "V", "8 V", {"+": "n1", "-": "0"}))
    c.add(comp("R1", "R", "1 kohm", {"1": "n1", "2": "n2"}))
    c.add(comp("R2", "R", "1 kohm", {"1": "n2", "2": "0"}))
    c.add(comp("D1", "D", None, {"A": "n2", "K": "0"}))
    sol = solve_piecewise(c, {"D1": ModeloDiodo("D1", "VGAMMA",
                                                Fraction(4))}, Traza())
    assert sol.alternativas == 1


def test_mas_de_ocho_en_circuito_va_por_lcp():
    # 2026-11-07: antes se rehusaba («va por Newton»); ahora va por Lemke
    # (tramos_lcp) y se compara con la forma cerrada de cada rama
    c = Circuit("ocho")
    c.add(comp("V1", "V", "5 V", {"+": "n1", "-": "0"}))
    modelos = {}
    for k in range(9):
        ref = f"D{k}"
        nudo = f"m{k}"
        c.add(comp(ref, "D", None, {"A": "n1", "K": nudo}))
        c.add(comp(f"R{k}", "R", "1 kohm", {"1": nudo, "2": "0"}))
        modelos[ref] = ModeloDiodo(ref)
    sol = solve_piecewise(c, modelos, Traza())
    assert sol.metodo == "lcp"
    assert set(sol.estados.values()) == {"ON"}
    for k in range(9):
        assert sol.solucion.corrientes[f"D{k}"] == (5 - ModeloDiodo("X").vgamma) / 1000


def test_ref_que_no_existe_falla():
    with pytest.raises(EntradaInvalida):
        solve_piecewise(rect(), {"D9": ModeloDiodo("D9")}, Traza())


def test_no_diodo_falla():
    with pytest.raises(EntradaInvalida):
        solve_piecewise(rect(), {"R1": ModeloDiodo("R1")}, Traza())


def test_modelo_malo_falla():
    with pytest.raises(EntradaInvalida):
        ModeloDiodo("D1", "CUADRATICO")


def test_circuito_inconsistente_no_lo_salva_ningun_estado():
    # V1=5 y V2=3 en paralelo directo: el circuito es imposible y ningún
    # estado a tramos lo arregla; los 4 intentos quedan listados
    c = Circuit("lucha")
    c.add(comp("V1", "V", "5 V", {"+": "n1", "-": "0"}))
    c.add(comp("V2", "V", "3 V", {"+": "n1", "-": "0"}))
    c.add(comp("D1", "D", None, {"A": "n1", "K": "0"}))
    c.add(comp("D2", "D", None, {"A": "n1", "K": "0"}))
    try:
        solve_piecewise(c, {"D1": ModeloDiodo("D1", "IDEAL", Fraction(0)),
                            "D2": ModeloDiodo("D2", "IDEAL", Fraction(0))},
                        Traza())
        estado_final = "cuadra"
    except Exception as exc:
        from academic_core.domain.circuits.circuits.tramos import (
            ModeloInconsistente,
        )
        assert isinstance(exc, ModeloInconsistente)
        assert len(exc.refutados) == 4
        estado_final = "no cuadra"
    assert estado_final == "no cuadra"


def test_determinista():
    a = solve_piecewise(rect(), {"D1": ModeloDiodo("D1")}, Traza())
    b = solve_piecewise(rect(), {"D1": ModeloDiodo("D1")}, Traza())
    assert a.estados == b.estados
    assert a.solucion.corrientes == b.solucion.corrientes
