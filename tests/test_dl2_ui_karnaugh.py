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


def test_grupos_con_el_raton_y_otras_realizaciones(qtbot):
    v = DigitalKarnaughView()
    qtbot.addWidget(v)
    v.entrada.setText(F4)
    v.btn.click()
    v.btn_anadir.click()
    assert "Selecciona" in v.veredicto.text()
    # celdas 4 y 12: fila CD=00, columnas AB=01 y AB=11
    v.tabla.item(0, 1).setSelected(True)
    v.tabla.item(0, 2).setSelected(True)
    v.btn_anadir.click()
    assert v.grupos.text() == "4,12" and not v.tabla.selectedItems()
    for f, c in ((0, 3), (1, 3), (2, 3), (3, 3)):       # columna AB=10: 8, 9, 11, 10
        v.tabla.item(f, c).setSelected(True)
    v.btn_anadir.click()
    assert v.grupos.text() == "4,12; 8,9,10,11"
    v.btn_limpiar.click()
    assert v.grupos.text() == ""
    for tipo in ("mux", "decodificador", "rom", "multinivel", "espresso"):
        v.real_tipo.setCurrentIndex(v.real_tipo.findData(tipo))
        v.btn_real.click()
        assert not v.real_txt.toPlainText().startswith("✘"), tipo
    v.real_tipo.setCurrentIndex(v.real_tipo.findData("mux"))
    v.real_sel.setText("Z")
    v.btn_real.click()
    assert v.real_txt.toPlainText().startswith("✘")


def test_sintesis_aoi_y_mapas_paralelos(qtbot):
    v = DigitalKarnaughView()
    qtbot.addWidget(v)
    v.entrada.setText("A xor B")
    v.objetivo.setCurrentIndex(v.objetivo.findData("aoi"))
    v.btn_sint.click()
    assert "AND-OR-INVERT" in v.sint_txt.toPlainText()
    v.multi_in.setPlainText("F(A,B,C)=Σm(0,3,4,5,7)\nG(A,B,C)=Σm(3,5,7)")
    v.btn_multi.click()
    t = v.multi_out.toPlainText()
    assert "Mapas en paralelo" in t and "1BC" in t and "Multinivel" in t
