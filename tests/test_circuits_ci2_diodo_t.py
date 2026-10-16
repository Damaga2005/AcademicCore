# SPDX-License-Identifier: MIT
"""CI-2 ola 3 (§4.7.7): el diodo cambia de estado en t* exacto.

Cada t* se comprueba contra su despeje (τ·ln del cociente) y cada
subintervalo contra el numérico de su estado; lo que no cruza dentro del
tramo no parte («el diodo no cambia nunca de estado»).
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

import pytest

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits.pasos import Traza
from academic_core.domain.engineering.circuits.transitorio import (
    EstadoInicial, Tramo, solve_con_diodos,
)
from academic_core.domain.engineering.circuits.tramos import (
    ModeloDiodo, ModeloInconsistente,
)
from academic_core.domain.engineering.units import parse_quantity as q


def comp(ref, tipo, valor, pines):
    if valor is None:
        return Component(ref, tipo, None, pines)
    return Component(ref, tipo, q(valor), pines)


def clamp():
    c = Circuit("clamp")
    c.add(comp("V1", "V", "5 V", {"+": "n1", "-": "0"}))
    c.add(comp("R1", "R", "1 kohm", {"1": "n1", "2": "n2"}))
    c.add(comp("C1", "C", "1 uF", {"1": "n2", "2": "0"}))
    c.add(comp("D1", "D", None, {"A": "n2", "K": "0"}))
    return c


def test_clamp_parte_en_t_estrella_y_clava():
    t = Traza()
    sol = solve_con_diodos(
        [Tramo(clamp(), Fraction(0), None)], "C1",
        {"D1": ModeloDiodo("D1", "VGAMMA", Fraction(7, 10))},
        EstadoInicial("valor", Fraction(0)), t)
    assert [r.estados for r in sol.tramos] == [{"D1": "OFF"}, {"D1": "ON"}]
    te = sol.tramos[0].t_fin
    # t* = ln(5/4.3) ms por despeje a mano
    with __import__("decimal").localcontext() as ctx:
        from academic_core.domain.engineering.circuits.contrato import (
            con_precision,
        )
        with con_precision():
            esperado = (-(Decimal(43) / Decimal(50)).ln()) / 1000
    assert abs(Decimal(te) - esperado) < Decimal("1e-12")
    assert sol.evalua(Fraction(10, 1000)) == Decimal("0.7")
    assert any("cruza" in p.regla for p in t.pasos)


def test_sin_cruce_no_parte():
    # el t* cae fuera del tramo: OFF hasta el final y se dice
    sol = solve_con_diodos(
        [Tramo(clamp(), Fraction(0), Fraction(1, 10000))], "C1",
        {"D1": ModeloDiodo("D1", "VGAMMA", Fraction(7, 10))},
        EstadoInicial("valor", Fraction(0)), Traza())
    assert len(sol.tramos) == 1
    assert sol.tramos[0].estados == {"D1": "OFF"}


def test_bloqueo_permanente():
    # diodo al revés: VAK siempre negativa, nunca conduce
    c = Circuit("bloq")
    c.add(comp("V1", "V", "5 V", {"+": "n1", "-": "0"}))
    c.add(comp("R1", "R", "1 kohm", {"1": "n1", "2": "n2"}))
    c.add(comp("C1", "C", "1 uF", {"1": "n2", "2": "0"}))
    c.add(comp("D1", "D", None, {"A": "0", "K": "n2"}))
    sol = solve_con_diodos(
        [Tramo(c, Fraction(0), None)], "C1",
        {"D1": ModeloDiodo("D1", "VGAMMA", Fraction(7, 10))},
        EstadoInicial("valor", Fraction(0)), Traza())
    assert len(sol.tramos) == 1
    assert sol.tramos[0].estados == {"D1": "OFF"}
    assert sol.evalua(Fraction(5, 1000)) > 4  # carga normal hacia 5


def test_on_desde_el_principio_con_rs():
    # precargado a 5 con Vγ+Rs en directo: ON todo el rato, decae a 12/11
    c = Circuit("ond")
    c.add(comp("V1", "V", "5 V", {"+": "n1", "-": "0"}))
    c.add(comp("R1", "R", "1 kohm", {"1": "n1", "2": "n2"}))
    c.add(comp("C1", "C", "1 uF", {"1": "n2", "2": "0"}))
    c.add(comp("D1", "D", None, {"A": "n2", "K": "0"}))
    sol = solve_con_diodos(
        [Tramo(c, Fraction(0), None)], "C1",
        {"D1": ModeloDiodo("D1", "VGAMMA_RS", Fraction(7, 10),
                           Fraction(100))},
        EstadoInicial("valor", Fraction(5)), Traza())
    assert [r.estados for r in sol.tramos] == [{"D1": "ON"}]
    v_inf = sol.evalua(Fraction(100, 1000))
    assert abs(v_inf - Decimal(12) / Decimal(11)) < Decimal("1e-6")


def test_ideal_en_choque_pide_impulso():
    # precargado a 5 con ideal en directo: salto imposible sin impulso
    c = Circuit("choque")
    c.add(comp("V1", "V", "5 V", {"+": "n1", "-": "0"}))
    c.add(comp("R1", "R", "1 kohm", {"1": "n1", "2": "n2"}))
    c.add(comp("C1", "C", "1 uF", {"1": "n2", "2": "0"}))
    c.add(comp("D1", "D", None, {"A": "n2", "K": "0"}))
    with pytest.raises(ModeloInconsistente):
        solve_con_diodos(
            [Tramo(c, Fraction(0), None)], "C1",
            {"D1": ModeloDiodo("D1", "IDEAL", Fraction(0))},
            EstadoInicial("valor", Fraction(5)), Traza())


def test_determinista_y_con_fases():
    def corre():
        t = Traza()
        solve_con_diodos(
            [Tramo(clamp(), Fraction(0), None)], "C1",
            {"D1": ModeloDiodo("D1", "VGAMMA", Fraction(7, 10))},
            EstadoInicial("valor", Fraction(0)), t)
        return t
    a, b = corre(), corre()
    assert a.digest() == b.digest()
    fases = [p.fase for p in a.pasos]
    for f in ("ASSUME", "SOLVE", "VERIFY"):
        assert f in fases
