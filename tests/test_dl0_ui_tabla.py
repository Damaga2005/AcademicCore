"""DL-0 (§5.1): pestaña «Tabla de verdad» sobre application.digital_lab (offscreen)."""

from __future__ import annotations

import pytest

from academic_core.application import digital_lab
from academic_core.application.digital_design import DigitalDesign
from academic_core.errors import ValidationError
from academic_core.ui.digital_truth_view import DigitalTruthTableView


def test_fachada_tabla_y_funcion_desde_valores():
    v = digital_lab.tabla("A xor (B C)", "gray", True)
    assert v.intermedias == ("BC", "A ⊕ BC") and v.sigma == "Σm(3,4,5,6)"
    assert v.pi == "ΠM(0,1,2,7)" and [f[0] for f in v.filas] == [0, 1, 3, 2, 6, 7, 5, 4]
    assert v.exportar("csv").startswith("fila,A,B,C,F")
    assert digital_lab.funcion_desde_valores("AB", ["0", "1", "X", "1"]) == "F(A,B) = Σm(1,3) + d(2)"
    with pytest.raises(ValidationError):
        digital_lab.funcion_desde_valores("AB", ["0", "1"])


def test_vista_genera_resalta_y_edita_con_un_clic(qtbot):
    v = DigitalTruthTableView()
    qtbot.addWidget(v)
    v.entrada.setText("A + B")
    v.btn.click()
    assert v.tabla.rowCount() == 4 and v.formas.text().startswith("Σm(1,2,3)")
    v.resalte.setCurrentIndex(v.resalte.findData("1"))
    assert v.tabla.item(1, 0).background().color().alpha() == 60
    from PySide6.QtCore import Qt
    assert v.tabla.item(0, 0).background().style() == Qt.BrushStyle.NoBrush   # no resaltada
    salida = v.tabla.columnCount() - 1
    v.tabla.cellClicked.emit(0, salida)                       # fila 0: 0 → 1
    assert v.entrada.text() == "F(A,B) = Σm(0,1,2,3)"
    v.tabla.cellClicked.emit(0, salida)                       # 1 → X
    assert v.entrada.text() == "F(A,B) = Σm(1,2,3) + d(0)" and v.tabla.item(0, salida).text() == "X"


def test_vista_intermedias_gray_exportar_y_errores(qtbot):
    v = DigitalTruthTableView()
    qtbot.addWidget(v)
    v.entrada.setText("A xor (B C)")
    v.intermedias.setChecked(True)
    v.orden.setCurrentIndex(v.orden.findData("gray"))
    v.btn.click()
    assert v.tabla.columnCount() == 1 + 3 + 2 + 1 and v.tabla.item(2, 0).text() == "3"
    v.formato.setCurrentIndex(v.formato.findData("latex"))
    assert "\\begin{tabular}" in v.exportar()
    v.entrada.setText("A +")
    v.btn.click()
    assert v.vista is None and v.estado.text()
    assert v.exportar() is None


def test_vista_desde_el_circuito(qtbot):
    d = DigitalDesign()
    a, b = d.add_input(), d.add_input()
    g = d.add_gate("AND")
    d.connect(a, g, 0)
    d.connect(b, g, 1)
    v = DigitalTruthTableView(diseno=lambda: d)
    qtbot.addWidget(v)
    v.btn_circuito.click()
    assert v.formas.text().startswith("Σm(3)")
    sin = DigitalTruthTableView()
    qtbot.addWidget(sin)
    sin.btn_circuito.click()
    assert "No hay editor" in sin.estado.text()
