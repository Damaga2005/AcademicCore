"""Pruebas Qt offscreen de las vistas dedicadas DL-14 A/B/C y DL-15…DL-23."""

from __future__ import annotations

import pytest


def test_digital_avanzado_view_todas_las_hojas(qtbot):
    """Recorre y ejecuta las 10 sub-pestañas de DigitalAvanzadoView (DL-14 A/B/C y DL-15..22)."""
    from academic_core.ui.digital_avanzado_view import DigitalAvanzadoView

    v = DigitalAvanzadoView()
    qtbot.addWidget(v)
    assert v.hojas.count() == 10

    v.btn_dl14_ab.click()
    assert "MEALY" in v.out_dl14_ab.toPlainText()
    assert "0010001" in v.out_dl14_ab.toPlainText()

    v.btn_dl14_c.click()
    assert "MUX 4:1" in v.out_dl14_c.toPlainText()
    assert "total 5" in v.out_dl14_c.toPlainText()

    v.btn_dl15.click()
    assert "8 transistores" in v.out_dl15.toPlainText()
    assert "Holgura setup" in v.out_dl15.toPlainText()

    v.btn_dl16.click()
    assert "11 × 13 = 143" in v.out_dl16.toPlainText()

    v.btn_dl17.click()
    assert "8 chips" in v.out_dl17.toPlainText()
    assert "3 LUT" in v.out_dl17.toPlainText()

    v.btn_dl18.click()
    assert "Tema 2" in v.out_dl18.toPlainText()

    v.btn_dl19.click()
    assert "firma MISR" in v.out_dl19.toPlainText()

    v.btn_dl20.click()
    assert "CORDIC" in v.out_dl20.toPlainText()
    assert "0xA5" in v.out_dl20.toPlainText()

    v.btn_dl21.click()
    assert "R0=15" in v.out_dl21.toPlainText()
    assert "COINCIDE 100 %" in v.out_dl21.toPlainText()

    v.btn_dl22.click()
    assert "recuperados=1011" in v.out_dl22.toPlainText()
    assert "GF(2)=OK" in v.out_dl22.toPlainText()


def test_digital_de2_view_todas_las_practicas(qtbot):
    """Recorre y verifica la placa DE2 virtual (Prácticas 0, 1, 2, 3 y cronograma Quartus)."""
    from academic_core.ui.digital_de2_view import DigitalDE2View

    v = DigitalDE2View()
    qtbot.addWidget(v)
    assert v.hojas.count() == 5

    # Práctica 0: activar SW[14] (A=1) y comprobar salida A=1
    v.sw_checks[14].setChecked(True)
    assert "A = 1" in v.out_p0.toPlainText()

    # Práctica 1: jugada (2,3)->(4,6) alfil -> MOK=0 y verificación exhaustiva 8 192
    v.btn_p1_eval.click()
    assert "MOK = 0" in v.out_p1.toPlainText()
    v.btn_p1_all.click()
    assert "COINCIDE en 8192" in v.out_p1.toPlainText()

    # Práctica 2: secuencia *, 5, 3, # -> resultado=15
    for k in ("*", "5", "3", "#"):
        v.calc_btns[k].click()
    assert "resultado=15" in v.out_p2.toPlainText()

    # Práctica 3: acertar el número secreto determinista
    v.p3_num.setValue(v._juego.secreto)
    v.btn_p3_try.click()
    assert "ACERTADO" in v.out_p3.toPlainText()

    # Cronograma estilo Quartus
    v.btn_quartus.click()
    assert "Combinaciones cubiertas: 8/8" in v.out_quartus.toPlainText()
