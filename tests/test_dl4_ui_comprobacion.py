"""DL-4: pestaña «Comprobación» y fachada (offscreen). La lógica está en el dominio."""

from __future__ import annotations

import pytest

from academic_core.application import digital_lab
from academic_core.application.digital_design import DigitalDesign
from academic_core.errors import ValidationError
from academic_core.ui.digital_check_view import DigitalCheckView


def _diseno():
    d = DigitalDesign()
    for e in "ABC":
        d.rename(d.add_input(), e)
    g = d.add_gate("AND")
    d.connect("A", g, 0)
    d.connect("B", g, 1)
    o = d.add_gate("OR")
    d.connect(g, o, 0)
    d.connect("C", o, 1)
    return d


def test_fachada():
    assert digital_lab.comprobar("(A+B)(A+C)", "A + BC", "bdd").equivalentes
    r = digital_lab.comprobar("F(A,B) = Σm(3) + d(2)", "A")
    assert r.equivalentes and r.avisos
    with pytest.raises(ValidationError):
        digital_lab.comprobar("F(A,B) = Σm(3) + d(2)", "F(B,A) = Σm(3) + d(1)")
    d = _diseno()
    assert digital_lab.comprobar_circuito(d, "AB + C").equivalentes
    assert digital_lab.comprobar_circuito(d, "A + C").fila == 4
    assert digital_lab.comprobar_circuitos(d.to_json(), d.to_json()).equivalentes
    assert digital_lab.banco_de_pruebas(d, "exhaustivo", "AB + C").pasan == 8
    assert digital_lab.banco_de_pruebas(d, "A,B,C,or1\n1,0,0,1").fallan == 1
    assert digital_lab.banco_de_pruebas(d, "aleatorio", "AB + C", 3, 10).pasan == 10
    with pytest.raises(ValidationError):
        digital_lab.banco_de_pruebas(d, "exhaustivo", "")
    a = digital_lab.asercion("si A·B entonces Y", "Y = A·B + C")
    assert a.cumple
    assert digital_lab.asercion("Y -> A", "Y = A·B + C").cumple is False
    with pytest.raises(ValidationError):
        digital_lab.asercion("A y B")
    assert "Cobertura: 100.0 %" in digital_lab.testabilidad(d)


def test_vista_equivalencia_en_los_tres_origenes(qtbot):
    d = _diseno()
    v = DigitalCheckView(diseno=lambda: d)
    qtbot.addWidget(v)
    v.a.setText("A + B")
    v.b.setText("AB")
    v.btn_eq.click()
    assert v.eq_sello.text().startswith("✘ Difiere en la combinación 01")
    v.origen.setCurrentIndex(v.origen.findData("circuito"))
    assert not v.a.isEnabled()
    v.b.setText("AB + C")
    v.metodo.setCurrentIndex(v.metodo.findData("sat"))
    v.btn_eq.click()
    assert v.eq_sello.text() == "✔ Equivalente (SAT)"
    v.origen.setCurrentIndex(v.origen.findData("diseno"))
    v.btn_eq.click()
    assert "carga antes" in v.eq_sello.text()
    otro = _diseno()
    otro.disconnect("or1", 1)
    otro.connect("A", "or1", 1)
    v.cargar_json(otro.to_json())
    v.btn_eq.click()
    assert v.eq_sello.text().startswith("✘") and "Redes del primer circuito" in v.eq_txt.toPlainText()


def test_vista_banco_asercion_testabilidad(qtbot):
    d = _diseno()
    v = DigitalCheckView(diseno=lambda: d)
    qtbot.addWidget(v)
    v.referencia.setText("A + C")
    v.btn_banco.click()
    assert v.banco_sello.text().startswith("✘ 1 de 8") and "✘" in v.banco_txt.toPlainText()
    v.vectores.setCurrentIndex(v.vectores.findData("csv"))
    v.csv.setPlainText("A,B,C,or1\n1,1,0,1\n0,0,1,1")
    v.btn_banco.click()
    assert v.banco_sello.text().startswith("✔ 2/2")
    v.asercion.setText("si A·B entonces Y")
    v.defs.setPlainText("Y = A·B + C")
    v.btn_aser.click()
    assert v.aser_sello.text().startswith("✔")
    v.btn_test.click()
    assert "Vectores de prueba" in v.test_txt.toPlainText()
    sin = DigitalCheckView()
    qtbot.addWidget(sin)
    sin.btn_test.click()
    assert sin.test_txt.toPlainText().startswith("✘")
