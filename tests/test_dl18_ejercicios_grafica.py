"""DL-18 (§22.8 y §22.9): pruebas de plantilla de ejercicios con gráfica y corrector por eventos."""

from __future__ import annotations

from decimal import Decimal

import pytest

from academic_core.domain.digital.ejercicios_grafica import (
    EventoGrafica,
    corregir_grafica_por_eventos,
    generar_ejercicio_tema,
)
from academic_core.errors import ValidationError


@pytest.mark.parametrize("tema", (1, 2, 3, 4))
def test_dl18_generador_sembrado_determinista_y_plantilla(tema):
    e1 = generar_ejercicio_tema(tema, 42)
    e2 = generar_ejercicio_tema(tema, 42)
    assert e1 == e2
    assert e1.tema == tema
    assert e1.enunciado and e1.solucion_pasos and e1.grafica_esperada and e1.competencias

    # Autoverificación: la gráfica esperada obtiene 100 % en el corrector por eventos
    res = corregir_grafica_por_eventos(e1.grafica_esperada, e1.grafica_esperada)
    assert res.correcto is True
    assert res.coincidencias == len(e1.grafica_esperada)


def test_dl18_corrector_por_eventos_con_tolerancia_y_errores():
    esp = (
        EventoGrafica(Decimal("0"), "Q", "0"),
        EventoGrafica(Decimal("10"), "Q", "1"),
        EventoGrafica(Decimal("20"), "Q", "0"),
    )
    # Con desplazamiento de 0.5 ns: falla con tol=0, pasa con tol=0.5
    alu_tol = (
        EventoGrafica(Decimal("0"), "Q", "0"),
        EventoGrafica(Decimal("10.5"), "Q", "1"),
        EventoGrafica(Decimal("19.5"), "Q", "0"),
    )
    assert corregir_grafica_por_eventos(esp, alu_tol, tolerancia_tiempo="0").correcto is False
    assert corregir_grafica_por_eventos(esp, alu_tol, tolerancia_tiempo="0.5").correcto is True

    # Valor incorrecto + evento sobrante
    alu_mal = (
        EventoGrafica(Decimal("0"), "Q", "0"),
        EventoGrafica(Decimal("10"), "Q", "0"),
        EventoGrafica(Decimal("20"), "Q", "0"),
        EventoGrafica(Decimal("30"), "Q", "1"),
    )
    res = corregir_grafica_por_eventos(esp, alu_mal)
    assert res.correcto is False
    assert len(res.sobrantes) == 1
    assert len(res.discrepancias) == 2

    with pytest.raises(ValidationError):
        generar_ejercicio_tema(9, 1)
