"""DL-17 (§22.3-I y §22.3-J): pruebas de memorias, decodificación, temporización y PLA/LUT."""

from __future__ import annotations

from decimal import Decimal

import pytest

from academic_core.domain.digital.boolean.parse import parse_expr
from academic_core.domain.digital.boolean.truth import TruthTable, truth_table
from academic_core.domain.digital.memorias_pld import (
    BloqueDireccion,
    analizar_mapa_direcciones,
    expandir_memoria,
    mapear_a_luts,
    programar_pla,
    verificar_temporizacion_memoria,
)
from academic_core.errors import ValidationError


def test_dl17_expansion_memoria_ancho_y_profundidad():
    # 16K x 16 bits con chips de 4K x 8 bits -> 2 en ancho * 4 bancos = 8 chips
    exp = expandir_memoria(16384, 16, 4096, 8)
    assert exp.chips_ancho == 2
    assert exp.bancos_profundidad == 4
    assert exp.total_chips == 8
    assert exp.bits_direccion_total == 14
    assert exp.bits_direccion_chip == 12
    assert exp.bits_seleccion_banco == 2

    with pytest.raises(ValidationError):
        expandir_memoria(12000, 8, 4096, 8)


def test_dl17_mapa_direcciones_total_parcial_solapes_y_huecos():
    # Bus de 8 bits (0x00..0xFF): ROM en 0x00..0x3F (A7=0, A6=0), RAM en 0x80..0xBF (A7=1, A6=0)
    # Huecos en 0x40..0x7F y 0xC0..0xFF (128 direcciones libres)
    rom = BloqueDireccion("ROM", mascara=0b11000000, patron=0b00000000, tamano_palabras=64)
    ram = BloqueDireccion("RAM", mascara=0b11000000, patron=0b10000000, tamano_palabras=64)
    an = analizar_mapa_direcciones(8, (rom, ram))
    assert an.solapamientos == ()
    assert an.total_direcciones_libres == 128
    assert an.decodificacion_parcial == ()
    assert dict(an.ecuaciones_cs)["ROM"] == "A7' · A6'"
    assert dict(an.ecuaciones_cs)["RAM"] == "A7 · A6'"

    # Bloque con decodificación parcial que solapa con RAM (solo decodifica A7=1 para 64 palabras)
    io_parcial = BloqueDireccion("IO", mascara=0b10000000, patron=0b10000000, tamano_palabras=64)
    an2 = analizar_mapa_direcciones(8, (rom, ram, io_parcial))
    assert "IO" in an2.decodificacion_parcial
    assert len(an2.solapamientos) == 1
    assert an2.solapamientos[0][:2] == ("RAM", "IO")


def test_dl17_temporizacion_memoria_y_estados_espera():
    ok = verificar_temporizacion_memoria("50", "35", "10", "25", "30")
    assert ok.compatible_sin_espera is True
    assert ok.estados_espera_lectura == 0
    assert ok.margen_lectura == Decimal("5")

    lenta = verificar_temporizacion_memoria("20", "45", "5", "25", "15")
    assert lenta.compatible_sin_espera is False
    assert lenta.estados_espera_lectura == 2  # 20*(1+2)=60 >= 50
    assert len(lenta.avisos) == 2


def test_dl17_pla_multisalida_y_mapeo_4lut():
    # Sumador completo (S y Cout) en PLA: comparte términos si existen, verificado en las 8 filas
    tt_s = truth_table(parse_expr("A ^ B ^ C"), ("A", "B", "C"))
    tt_c = truth_table(parse_expr("A*B + A*C + B*C"), ("A", "B", "C"))
    tt_fa = TruthTable(("A", "B", "C"), ("S", "Cout"), (tt_s.ones[0], tt_c.ones[0]), (0, 0))
    pla = programar_pla(tt_fa)
    assert pla.verificada is True
    assert len(pla.terminos_producto) == 7  # 4 minitérminos de XOR + 3 pares de Cout

    # Función de 4 variables -> 1 sola 4-LUT, nivel 1
    tt4 = truth_table(parse_expr("A*B + C*D"), ("A", "B", "C", "D"))
    lut4 = mapear_a_luts(tt4, k=4)
    assert lut4.verificada is True and lut4.total_luts == 1 and lut4.niveles == 1

    # Función de 5 variables -> 2 hojas 4-LUT + 1 LUT MUX = 3 LUTs, 2 niveles
    tt5 = truth_table(parse_expr("A*B + C*D + E"), ("A", "B", "C", "D", "E"))
    lut5 = mapear_a_luts(tt5, k=4)
    assert lut5.verificada is True and lut5.total_luts == 3 and lut5.niveles == 2
