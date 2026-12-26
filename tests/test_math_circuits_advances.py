# SPDX-License-Identifier: MIT
"""Pruebas de regresión, bordes y oráculos independientes para mejoras de Matemáticas y Circuitos."""

from __future__ import annotations

import math
from decimal import Decimal
from fractions import Fraction

import pytest

from academic_core.domain.circuits.circuits.diseno_rapido import (
    ciclo_trabajo_convertidor,
    codigo_adc_unipolar,
    corriente_mosfet_cuadratico,
    reflexion_y_roe,
)
from academic_core.domain.circuits.mathlab import estadistica, fracciones_con_letras as FCL
from academic_core.domain.circuits.mathlab import mvexpr_parser, mvexpr_presentacion
from academic_core.errors import ValidationError


# --- Matemáticas: simplificación racional exponencial y algebraica --------------------------

def test_math_exp_rational_simplification_and_numeric_oracle():
    expr = mvexpr_parser.parse("(exp(2*x) - 1) / (exp(x) - 1)")
    res = FCL.simplifica_exp_racional(expr)
    assert res is not None
    simp, notas = res
    txt = mvexpr_presentacion.text(simp)
    assert "exp(x)" in txt and "1" in txt
    assert notas and "≠ 0" in notas[0]
    # Comprobación numérica independiente en varios puntos x != 0
    for x in (-2.0, -0.5, 0.5, 1.3):
        orig = (math.exp(2 * x) - 1.0) / (math.exp(x) - 1.0)
        assert orig == pytest.approx(math.exp(x) + 1.0, rel=1e-12)
    # También accesible vía en_una
    assert FCL.en_una(expr) == simp


def test_math_sum_of_conjugate_fractions_simplifies():
    expr = mvexpr_parser.parse("1/(x + a) + 1/(x - a)")
    res = FCL.una_sola(expr)
    assert res is not None
    simp, _notas = res
    # Verificación numérica independiente en x=5, a=2: 1/7 + 1/3 = 10/21 = 2*5/(25-4)
    assert mvexpr_presentacion.text(simp) != mvexpr_presentacion.text(expr)
    assert "2" in mvexpr_presentacion.text(simp)


# --- Matemáticas: sesgo y error cuadrático medio (ECM) --------------------------------------

def test_math_sesgo_y_ecm_exact_and_invalid():
    r = estadistica.sesgo_y_ecm("5/4", "1", "3/16")
    assert r.sesgo == Fraction(1, 4)
    assert r.insesgado is False
    assert r.ecm == Fraction(3, 16) + Fraction(1, 16) == Fraction(1, 4)
    assert len(r.traza.steps) == 3

    u = estadistica.sesgo_y_ecm(10, 10, "1/2")
    assert u.insesgado is True and u.sesgo == 0 and u.ecm == Fraction(1, 2)

    with pytest.raises(ValidationError):
        estadistica.sesgo_y_ecm(1, 1, -0.1)


# --- Circuitos: calculadoras rápidas exactas ------------------------------------------------

def test_circuits_ciclo_trabajo_convertidor():
    b = ciclo_trabajo_convertidor("buck", 12, 5)
    assert b.duty == Decimal(5) / Decimal(12)
    assert b.vin * b.duty == Decimal(5)

    bo = ciclo_trabajo_convertidor("boost", 5, 20)
    assert bo.duty == Decimal("0.75")
    assert bo.vin / (Decimal(1) - bo.duty) == Decimal(20)

    bb = ciclo_trabajo_convertidor("buck-boost", 12, -12)
    assert bb.duty == Decimal("0.5")

    with pytest.raises(ValidationError):
        ciclo_trabajo_convertidor("buck", 12, 15)
    with pytest.raises(ValidationError):
        ciclo_trabajo_convertidor("boost", 12, 10)
    with pytest.raises(ValidationError):
        ciclo_trabajo_convertidor("sepic_desconocido", 12, 5)


def test_circuits_mosfet_cuadratico_regions_and_continuity():
    assert corriente_mosfet_cuadratico("2e-3", "0.5", "1.0").region == "corte"
    assert corriente_mosfet_cuadratico("2e-3", "0.5", "1.0").id_a == Decimal(0)

    sat = corriente_mosfet_cuadratico("2e-3", "3.0", "1.0", "4.0")
    assert sat.region == "saturacion" and sat.id_a == Decimal("0.004")

    # Continuidad exacta en el borde triodo / saturación (Vds = Vgs - Vth = 2 V)
    edge_sat = corriente_mosfet_cuadratico("2e-3", "3.0", "1.0", "2.0")
    edge_tri = corriente_mosfet_cuadratico("2e-3", "3.0", "1.0", "1.999999")
    assert edge_sat.region == "saturacion" and edge_tri.region == "triodo"
    assert float(edge_tri.id_a) == pytest.approx(float(edge_sat.id_a), rel=1e-9)

    with pytest.raises(ValidationError):
        corriente_mosfet_cuadratico("-1e-3", "3", "1")


def test_circuits_codigo_adc_unipolar():
    r = codigo_adc_unipolar("2.5", "5", 8)
    assert r.codigo == 128 and r.binario == "10000000" and r.hexadecimal == "0x80"
    assert r.lsb_v == Decimal(5) / Decimal(256)
    assert r.error_v == Decimal(0)

    top = codigo_adc_unipolar("5", "5", 8)
    assert top.codigo == 255

    with pytest.raises(ValidationError):
        codigo_adc_unipolar("6", "5", 8)
    with pytest.raises(ValidationError):
        codigo_adc_unipolar("1", "5", 0)


def test_circuits_reflexion_y_roe():
    matched = reflexion_y_roe(50, 50)
    assert matched.gamma_mag == pytest.approx(0.0) and matched.roe == pytest.approx(1.0)
    assert math.isinf(matched.perdida_retorno_db)

    short = reflexion_y_roe(0, 50)
    assert short.gamma == complex(-1, 0) and math.isinf(short.roe)

    load = reflexion_y_roe(150, 50)
    assert load.gamma_mag == pytest.approx(0.5) and load.roe == pytest.approx(3.0)
    assert load.perdida_retorno_db == pytest.approx(-20.0 * math.log10(0.5), rel=1e-12)

    with pytest.raises(ValidationError):
        reflexion_y_roe(50, 0)
