"""DL-1: pestaña «Álgebra» (vista de pasos y modo asistido) sobre application.digital_lab.

Pruebas de UI offscreen (pytest-qt). La lógica vive en el dominio y en la fachada;
aquí solo se comprueba que la vista la muestra y la navega bien.
"""

from __future__ import annotations

from academic_core.application import digital_lab
from academic_core.ui.digital_boolean_view import DigitalBooleanView


def test_fachada_reducir_con_la_notacion_del_alumno():
    r = digital_lab.reducir("¬A ∧ B ∨ A ∧ ¬B ∨ A ∧ B")
    assert r.final == "A ∨ B" and r.sello.startswith("✔ Verificado")
    assert r.minterminos == "Σm(1,2,3)" and not r.parcial
    assert all("∨" in p.despues or p.despues.isalpha() for p in r.pasos)
    assert r.pasos[0].detalle.startswith("Paso 1 de")


def test_fachada_corregir_y_leyes():
    ok, msg = digital_lab.corregir_paso("A + A'B", "A + B", "absorcion_gen_or")
    assert ok and "absorción generalizada" in msg
    ids = [k for k, _ in digital_lab.leyes_para_elegir()]
    assert "absorcion_or" in ids and "nand_not" not in ids


def test_vista_simplifica_y_navega(qtbot):
    v = DigitalBooleanView()
    qtbot.addWidget(v)
    v.entrada.setText("A'BC + AB'C + ABC' + ABC")
    v.btn.click()
    assert "F = AB + AC + BC" in v.resultado.text() and "✔ Verificado" in v.resultado.text()
    n = v.lista.count()
    assert n == len(v.reduccion.pasos) >= 3 and v.lista.currentRow() == 0
    assert v.detalle.toPlainText().startswith("Paso 1 de")
    assert not v.btn_prev.isEnabled() and v.btn_next.isEnabled()
    v.btn_next.click()
    assert v.lista.currentRow() == 1 and v.detalle.toPlainText().startswith("Paso 2 de")
    for _ in range(n):
        v.btn_next.click()
    assert v.lista.currentRow() == n - 1 and not v.btn_next.isEnabled()
    assert "no certificada como mínima" in v.estado.text()


def test_vista_pos_y_error_de_lectura(qtbot):
    v = DigitalBooleanView()
    qtbot.addWidget(v)
    v.objetivo.setCurrentIndex(v.objetivo.findData("pos"))
    v.entrada.setText("(A + B)(A' + C)(B + C)")
    v.btn.click()
    assert "F = (A' + C)·(A + B)" in v.resultado.text()
    v.entrada.setText("(A + B")
    v.btn.click()
    assert v.lista.count() == 0 and v.resultado.text() == ""
    assert "falta cerrar el paréntesis" in v.estado.text()


def test_vista_sin_pasos(qtbot):
    v = DigitalBooleanView()
    qtbot.addWidget(v)
    v.entrada.setText("AB")
    v.btn.click()
    assert v.lista.count() == 0 and "No hay ninguna ley" in v.detalle.toPlainText()


def test_vista_comprueba_el_paso_del_alumno(qtbot):
    v = DigitalBooleanView()
    qtbot.addWidget(v)
    v.paso_antes.setText("A + A'B")
    v.paso_despues.setText("A")
    v.btn_check.click()
    assert v.veredicto.text().startswith("✘ el paso no es válido: con A=0, B=1")
    v.paso_despues.setText("A + B")
    v.ley.setCurrentIndex(v.ley.findData("absorcion_gen_or"))
    v.btn_check.click()
    assert v.veredicto.text().startswith("✔ paso válido")
    v.paso_despues.setText("A +")
    v.btn_check.click()
    assert v.veredicto.text().startswith("✘ no se puede leer")


def test_nombres_accesibles_y_textos_en_espanol(qtbot):
    from PySide6.QtWidgets import (
        QComboBox,
        QLineEdit,
        QListWidget,
        QPlainTextEdit,
        QPushButton,
    )

    v = DigitalBooleanView()
    qtbot.addWidget(v)
    for cls in (QLineEdit, QComboBox, QListWidget, QPlainTextEdit):
        for w in v.findChildren(cls):
            assert w.accessibleName(), type(w).__name__
    english = ("simplify", "step", "check", "next", "previous", "result")
    for b in v.findChildren(QPushButton):
        assert not any(e in b.text().lower() for e in english), b.text()
