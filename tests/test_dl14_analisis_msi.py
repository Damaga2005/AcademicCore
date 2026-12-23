"""DL-14 Partes B y C (§22.3-B y §22.3-C): análisis circuito → FSM y diseño guiado con MSI."""

from __future__ import annotations

import pytest

from academic_core.domain.digital.boolean.parse import parse_expr
from academic_core.domain.digital.boolean.truth import truth_table
from academic_core.domain.digital.msi_diseno import (
    comparar_alternativas_msi,
    expandir_decodificador,
    expandir_mux,
    sintetizar_con_decodificador,
    sintetizar_con_mux,
    sintetizar_con_rom,
)
from academic_core.domain.digital.seq import circuito as C
from academic_core.domain.digital.seq import fsm as F
from academic_core.domain.digital.seq.analisis_circuito import (
    analizar_circuito_secuencial,
    cronograma_verificado,
    verificar_equivalencia_con_fsm,
)
from academic_core.errors import ValidationError


def test_dl14_b_analisis_mealy_etsetb_t3_20():
    """Circuito Mealy oficial (ETSETB Tema 3, T3-20: detector de 3 ceros con 2 DFF)."""
    # D1 = (Q1 + Q0) * x', D0 = Q1' * Q0' * x', Z = Q1 * x'
    circ = C.crear(
        entradas=("X",),
        registros=[
            ("Q1", "D", {"D": "(Q1 + Q0) * X'"}, 0),
            ("Q0", "D", {"D": "Q1' * Q0' * X'"}, 0),
        ],
        salidas={"Z": "Q1 * X'"},
    )
    an = analizar_circuito_secuencial(circ)
    assert an.tipo == "mealy"
    assert len(an.tabla_transicion) == 8
    assert an.alcanzables == ("00", "01", "10")
    assert an.inalcanzables == ("11",)

    # Cronograma verificado por doble camino (circuito vs FSM extraída)
    # Secuencia X = 0, 0, 0, 1, 0, 0, 0 -> Z = 0, 0, 1, 0, 0, 0, 1
    sec = [{"X": b} for b in (0, 0, 0, 1, 0, 0, 0)]
    traza = cronograma_verificado(circ, sec)
    assert [p.salidas[0][1] for p in traza] == [0, 0, 1, 0, 0, 0, 1]


def test_dl14_b_analisis_moore_jk_y_equivalencia():
    """Contador módulo 4 con biestables JK y T: extracción de Moore + equivalencia con FSM."""
    # Q1: J1=Q0, K1=Q0; Q0: T0=1 -> cuenta 00 -> 01 -> 10 -> 11 -> 00
    circ = C.crear(
        entradas=("X",),
        registros=[
            ("Q1", "JK", {"J": "Q0", "K": "Q0"}, 0),
            ("Q0", "T", {"T": "1"}, 0),
        ],
        salidas={"Z": "Q1 * Q0"},
    )
    an = analizar_circuito_secuencial(circ)
    assert an.tipo == "moore"
    assert an.inalcanzables == ()

    # FSM de referencia independiente
    ref = F.FSM(
        tipo="moore",
        entradas=("X",),
        salidas=("Z",),
        estados=("S0", "S1", "S2", "S3"),
        inicial="S0",
        siguiente={
            ("S0", 0): "S1", ("S0", 1): "S1",
            ("S1", 0): "S2", ("S1", 1): "S2",
            ("S2", 0): "S3", ("S2", 1): "S3",
            ("S3", 0): "S0", ("S3", 1): "S0",
        },
        salida={"S0": "0", "S1": "0", "S2": "0", "S3": "1"},
    )
    eq, dist = verificar_equivalencia_con_fsm(circ, ref)
    assert eq is True and dist is None

    # FSM distinta (salida invertida en S3): debe devolver secuencia distintiva
    ref_mal = F.FSM(
        tipo="moore",
        entradas=("X",),
        salidas=("Z",),
        estados=("S0", "S1", "S2", "S3"),
        inicial="S0",
        siguiente=ref.siguiente,
        salida={"S0": "0", "S1": "0", "S2": "0", "S3": "0"},
    )
    eq2, dist2 = verificar_equivalencia_con_fsm(circ, ref_mal)
    assert eq2 is False and dist2 is not None


def test_dl14_c_sintesis_msi_mux_dec_rom_y_comparativa():
    """Función f(A,B,C) = A'B'C' + A'BC' + ABC' + ABC (ETSETB Tema 2 p. 4)."""
    tt = truth_table(parse_expr("A'B'C' + A'BC' + ABC' + ABC"), ("A", "B", "C"))
    comp = comparar_alternativas_msi(tt, variables_control=("A", "B"))
    assert comp.mux.verificada is True
    assert comp.mux.tamano_mux == 4
    assert comp.decodificador_or.verificada is True
    assert comp.decodificador_or.miniterminos == (0, 2, 6, 7)
    assert comp.decodificador_or.puerta_final == "OR"
    assert comp.decodificador_nand.verificada is True
    assert comp.decodificador_nand.puerta_final == "NAND"
    assert comp.rom.verificada is True
    assert comp.rom.palabras == 8 and comp.rom.total_bits == 8

    # Control distinto (1 variable de control -> MUX 2:1 con subexpresión)
    mux2 = sintetizar_con_mux(tt, ("A",))
    assert mux2.verificada is True and mux2.tamano_mux == 2


def test_dl14_c_expansion_modulos_mux_y_decodificador():
    """Expansión 16:1 con MUX 4:1 (5 bloques, 2 niveles) y DEC 4→16 con 3→8 (2 bloques)."""
    exp_mux = expandir_mux(16, 4)
    assert exp_mux.verificada is True
    assert exp_mux.niveles == 2
    assert exp_mux.bloques_por_nivel == (4, 1)
    assert exp_mux.total_bloques == 5

    exp_dec = expandir_decodificador(4, 3)
    assert exp_dec.verificada is True
    assert exp_dec.bloques_por_nivel == (2,)
    assert exp_dec.total_bloques == 2

    exp_dec_24 = expandir_decodificador(4, 2)
    assert exp_dec_24.verificada is True
    assert exp_dec_24.total_bloques == 5  # 1 habilitador 2->4 + 4 hojas 2->4

    with pytest.raises(ValidationError):
        expandir_mux(12, 4)
    with pytest.raises(ValidationError):
        expandir_decodificador(3, 3)


def test_dl14_c_constantes_y_bordes():
    """Funciones constantes 0 y 1 en DEC y validación de don't-care."""
    tt0 = truth_table(parse_expr("0"), ("A", "B"))
    tt1 = truth_table(parse_expr("1"), ("A", "B"))
    assert sintetizar_con_decodificador(tt0).puerta_final == "CONST_0"
    assert sintetizar_con_decodificador(tt1).puerta_final == "CONST_1"
    assert sintetizar_con_rom(tt1).contenido == (1, 1, 1, 1)
