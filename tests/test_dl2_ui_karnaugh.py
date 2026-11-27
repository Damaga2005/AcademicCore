"""DL-2: pestaña «Karnaugh y síntesis» y fachada ``application.digital_lab``.

Pruebas de UI offscreen (pytest-qt). La lógica vive en el dominio; aquí se comprueba
que la vista la muestra, que los errores van a la línea de estado y que la red
sintetizada llega al editor de circuito.
"""

from __future__ import annotations

import pytest

from academic_core.application import digital_lab
from academic_core.errors import ValidationError
from academic_core.ui.digital_karnaugh_view import DigitalKarnaughView

F4 = "F(A,B,C,D) = Σm(4,8,10,11,12,15) + d(9,14)"


def test_fachada_karnaugh_revisar_sintesis_multisalida():
    v = digital_lab.karnaugh(F4)
    assert v.soluciones == ("AB' + AC + BC'D'", "AC + AD' + BC'D'")
    assert v.sello.startswith("✔ Mínima certificada") and len(v.primos) == 4
    assert v.grupos[0][0].startswith("Grupo 1: celdas 4, 12 → BC'D'")
    r = digital_lab.revisar(F4, "4,12; 8,9,10,11; 10,11,14,15")
    assert r.correcta and r.minima
    s = digital_lab.sintesis("A'B + AB'", "nand")
    assert s.diseno is not None and "5 puertas (5 NAND)" in s.informe
    assert "Coste con compartición" in digital_lab.multisalida(
        "S(A,B,C)=Σm(1,2,4,7)\nC(A,B,C)=Σm(3,5,6,7)")


def test_fachada_errores():
    with pytest.raises(ValidationError):
        digital_lab.parse_grupos("0,1; a,b")
    with pytest.raises(ValidationError):
        digital_lab.parse_grupos(" ; ")
    with pytest.raises(ValidationError):
        digital_lab.multisalida("F(A,B)=Σm(1)\nG(A,B,C)=Σm(1)")
    with pytest.raises(ValidationError):
        digital_lab.karnaugh("A")          # 1 variable: el mapa empieza en 2


def test_vista_resuelve_pinta_y_cambia_de_solucion(qtbot):
    v = DigitalKarnaughView()
    qtbot.addWidget(v)
    v.entrada.setText(F4)
    v.btn.click()
    assert v.sello.text().startswith("✔ Mínima certificada")
    assert v.tabla.rowCount() == 4 and v.tabla.columnCount() == 4
    assert v.solucion.count() == 2
    # celda 4 = A'BC'D': columna AB=01, fila CD=00
    assert v.tabla.item(0, 1).text().startswith("1 ")
    assert v.tabla.item(0, 0).text() == "0"
    assert "Grupo 1" in v.detalle.toPlainText() and "Petrick" in v.detalle.toPlainText()
    v.solucion.setCurrentIndex(1)
    assert "AD'" in v.detalle.toPlainText().splitlines()[1]


def test_vista_5_variables_apiladas_y_errores(qtbot):
    v = DigitalKarnaughView()
    qtbot.addWidget(v)
    v.entrada.setText("F(A,B,C,D,E) = Σm(0,16,5,21)")
    v.btn.click()
    assert v.tabla.rowCount() == 8 and "apilados" in v.estado.text()
    v.entrada.setText("A +")
    v.btn.click()
    assert v.vista is None and v.estado.text() and v.tabla.rowCount() == 0


def test_vista_revisa_grupos_y_sintetiza(qtbot):
    v = DigitalKarnaughView()
    qtbot.addWidget(v)
    v.entrada.setText(F4)
    v.grupos.setText("4,12; 8,10; 11,15")
    v.btn_revisar.click()
    assert "no es maximal" in v.veredicto.text() and "no mínima" in v.veredicto.text()
    v.grupos.setText("x")
    v.btn_revisar.click()
    assert v.veredicto.text().startswith("✘")
    v.objetivo.setCurrentIndex(v.objetivo.findData("nor"))
    v.fan_in.setValue(2)
    v.btn_sint.click()
    assert "solo NOR" in v.sint_txt.toPlainText() and v.btn_editor.isEnabled()
    recibido = []
    v.abrir_en_editor.connect(recibido.append)
    v.btn_editor.click()
    assert recibido and all(e["type"] in ("INPUT", "NOR") for e in recibido[0].elements.values())


def test_multisalida_en_la_vista(qtbot):
    v = DigitalKarnaughView()
    qtbot.addWidget(v)
    v.multi_in.setPlainText("F(A,B,C)=Σm(0,3,4,5,7)\nG(A,B,C)=Σm(3,5,7)")
    v.btn_multi.click()
    assert "Términos compartidos" in v.multi_out.toPlainText()
    v.multi_in.setPlainText("")
    v.btn_multi.click()
    assert v.multi_out.toPlainText().startswith("✘")
