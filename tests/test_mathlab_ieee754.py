# SPDX-License-Identifier: MIT
"""Pruebas unitarias para el Emulador IEEE 754 de Bajo Nivel (§17)."""

import math
import pytest
from academic_core.domain.engineering.mathlab import ieee754 as IE
from academic_core.domain.engineering.mathlab import verify as V
from academic_core.domain.engineering.mathlab.calculators import C


def test_ieee754_single_valores_clasicos():
    # 1.0 en single precision: 0x3F800000
    b_uno = IE.a_ieee754(1.0, precision="single")
    assert b_uno.hex_str.upper() == "3F800000"
    assert b_uno.signo == 0
    assert b_uno.exponente_sesgado == 127
    assert b_uno.exponente_real == 0
    assert b_uno.tipo == "normal"
    assert b_uno.sello.verdict == V.VERIFIED

    # -1.0 en single precision: 0xBF800000
    b_menos_uno = IE.a_ieee754(-1.0, precision="single")
    assert b_menos_uno.hex_str.upper() == "BF800000"
    assert b_menos_uno.signo == 1

    # Cero positivo y negativo
    b_cero = IE.a_ieee754(0.0, precision="single")
    assert b_cero.hex_str.upper() == "00000000"
    assert b_cero.tipo == "cero"

    b_menos_cero = IE.a_ieee754(-0.0, precision="single")
    assert b_menos_cero.hex_str.upper() == "80000000"
    assert b_menos_cero.signo == 1
    assert b_menos_cero.tipo == "cero"

    # Infinito positivo y negativo
    b_inf = IE.a_ieee754(float("inf"), precision="single")
    assert b_inf.hex_str.upper() == "7F800000"
    assert b_inf.tipo == "infinito"

    b_ninf = IE.a_ieee754(float("-inf"), precision="single")
    assert b_ninf.hex_str.upper() == "FF800000"
    assert b_ninf.tipo == "infinito"


def test_ieee754_half_y_double():
    # 1.0 en half (16-bit): 0x3C00
    b_half = IE.a_ieee754(1.0, precision="half")
    assert b_half.hex_str.upper() == "3C00"
    assert b_half.exponente_sesgado == 15
    assert b_half.sello.verdict == V.VERIFIED

    # 1.0 en double (64-bit): 0x3FF0000000000000
    b_double = IE.a_ieee754(1.0, precision="double")
    assert b_double.hex_str.upper() == "3FF0000000000000"
    assert b_double.exponente_sesgado == 1023
    assert b_double.sello.verdict == V.VERIFIED


def test_ieee754_subnormal():
    # Número subnormal en single precision: 0x00000001
    val_sub = IE.desde_ieee754("0x00000001", precision="single")
    assert val_sub > 0
    assert val_sub < 1e-40

    b_sub = IE.a_ieee754(val_sub, precision="single")
    assert b_sub.tipo == "subnormal"
    assert b_sub.exponente_sesgado == 0
    assert b_sub.hex_str.upper() == "00000001"
    assert b_sub.sello.verdict == V.VERIFIED


def test_ieee754_desde_bits():
    val = IE.desde_ieee754("0x3F800000", precision="single")
    assert abs(val - 1.0) < 1e-9

    bits_1 = "00111111100000000000000000000000"
    val_bits = IE.desde_ieee754(bits_1, precision="single")
    assert abs(val_bits - 1.0) < 1e-9


def test_ieee754_operaciones_y_banderas():
    # División por cero
    r_div0 = IE.operacion_ieee754(1.0, 0.0, "/", precision="single")
    assert r_div0.bandera_div_by_zero
    assert math.isinf(r_div0.resultado)

    # Operación inválida (0/0)
    r_inv = IE.operacion_ieee754(0.0, 0.0, "/", precision="single")
    assert r_inv.bandera_invalid_op
    assert math.isnan(r_inv.resultado)

    # Inexacto (1/3)
    r_inex = IE.operacion_ieee754(1.0, 3.0, "/", precision="single")
    assert r_inex.bandera_inexact

    # Overflow en half precision: 60000 * 2 = 120000 > 65504
    r_ovf = IE.operacion_ieee754(60000.0, 2.0, "*", precision="half")
    assert r_ovf.bandera_overflow
    assert math.isinf(r_ovf.resultado)


def test_calculadora_ieee754_dispatch():
    res1 = C.calcular(C.Peticion(operacion="ieee754", entrada={"numero": 1.0, "precision": "single"}))
    assert res1.sello.verdict == V.VERIFIED
    assert "3F800000" in res1.exacto

    res2 = C.calcular(C.Peticion(operacion="ieee754_operacion", entrada={"a": 1.0, "b": 0.0, "op": "/"}))
    assert res2.sello.verdict == V.VERIFIED
    assert "DIVISION_BY_ZERO" in res2.exacto
