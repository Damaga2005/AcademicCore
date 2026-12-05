# SPDX-License-Identifier: MIT
"""DL-10: pestaña «Importar / Exportar» (offscreen).

Lo que se comprueba: importar BLIF manda el circuito al editor; PLA y CSV dan su tabla y
«Al editor» un circuito que la cumple en las filas especificadas (simulado, no leído); los
errores se muestran y no mandan nada; cada formato de exportación sale y se puede volver a
leer o abrir (BLIF, PLA y CSV con sus lectores; SVG con XML; PNG y PDF por su firma); guardar
no sobrescribe sin confirmación; la pestaña está en el panel del laboratorio y lo importado
llega al lienzo del editor.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET

import pytest

from academic_core.application.digital_design import DigitalDesign
from academic_core.domain.digital.formatos import blif as B
from academic_core.domain.digital.formatos.pla import leer_pla
from academic_core.domain.digital.formatos.tabla_csv import leer_tabla_csv
from academic_core.ui.digital_intercambio_view import EXPORTAR, DigitalIntercambioView


def _diseno():
    d = DigitalDesign("prueba")
    a, b, c = d.add_input(), d.add_input(), d.add_input()
    g = d.add_gate("AND")
    d.connect(a, g, 0)
    d.connect(b, g, 1)
    o = d.add_gate("OR")
    d.connect(g, o, 0)
    d.connect(c, o, 1)
    d.connect(o, d.add_output(), 0)
    return d


@pytest.fixture
def vista(qtbot):
    d = _diseno()
    v = DigitalIntercambioView(diseno=lambda: d)
    qtbot.addWidget(v)
    v.recibidos = []
    v.abrir_en_editor.connect(v.recibidos.append)
    return v


def test_importar_blif_manda_el_circuito(vista):
    vista.importar(".model m\n.inputs a b\n.outputs y\n.names a b y\n10 1\n.end\n", "blif")
    assert len(vista.recibidos) == 1
    d = vista.recibidos[0]
    assert [d.evaluar({"a": a, "b": b})["y"] for a in (0, 1) for b in (0, 1)] == [0, 0, 1, 0]
    assert vista.estado_in.text().startswith("✔")


def test_importar_con_error_no_manda_nada(vista):
    assert vista.importar(".model m\n.gate x\n.end\n", "blif") is None
    assert vista.recibidos == [] and vista.estado_in.text().startswith("✘")
    assert vista.importar(".i 2\n.o 1\n.mv 3\n", "pla") is None
    assert not vista.btn_al_editor.isEnabled()


@pytest.mark.parametrize("formato, texto", [
    ("pla", ".i 3\n.o 1\n.ilb a b c\n.ob f\n.type fd\n11- 1\n001 -\n.e\n"),
    ("csv", "fila,A,B,F\n0,0,0,1\n1,0,1,X\n2,1,0,0\n3,1,1,1\n"),
])
def test_pla_y_csv_a_tabla_y_al_editor(vista, formato, texto):
    t = vista.importar(texto, formato)
    assert t is not None and vista.btn_al_editor.isEnabled()
    imp = vista.tabla_al_editor()
    d = vista.recibidos[-1]
    o = t.outputs[0]
    for m in range(1 << t.n):
        if m in t.dont_cares(o):
            continue
        x = {imp.nombres[v]: (m >> (t.n - 1 - i)) & 1 for i, v in enumerate(t.variables)}
        assert d.evaluar(x)[imp.nombres[o]] == int(m in t.minterms(o))


def test_cada_formato_de_exportacion_se_puede_leer(vista, qapp):
    d = vista._diseno()
    salidas = {k: vista.exportar(k) for k, _t, _e in EXPORTAR}
    red = B.leer_blif(salidas["blif"])
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1):
                x = {"in1": a, "in2": b, "in3": c}
                assert B.evaluar(red, x)["out1"] == d.evaluar(x)["out1"]
    assert leer_pla(salidas["pla"]).tabla == d.tabla_de_verdad()
    assert leer_tabla_csv(salidas["csv"]) == d.tabla_de_verdad()
    ET.fromstring(salidas["svg"])
    assert salidas["png"][:8] == b"\x89PNG\r\n\x1a\n"
    assert salidas["pdf"].startswith(b"%PDF-") and salidas["informe_pdf"].startswith(b"%PDF-")
    assert salidas["md"].startswith("# Informe") and "\\documentclass" in salidas["tex"]
    assert "<svg" in salidas["html"]


def test_vista_previa_y_error_de_exportacion(qtbot):
    d = DigitalDesign("roto")
    g = d.add_gate("AND")
    d.connect(d.add_input(), g, 0)
    v = DigitalIntercambioView(diseno=lambda: d)
    qtbot.addWidget(v)
    v.fmt_out.setCurrentIndex(v.fmt_out.findData("blif"))
    v.vista_previa()
    assert v.estado_out.text().startswith("✘") and v.salida.toPlainText() == ""
    v2 = DigitalIntercambioView(diseno=_diseno)
    qtbot.addWidget(v2)
    v2.fmt_out.setCurrentIndex(v2.fmt_out.findData("png"))
    v2.vista_previa()
    assert "bytes de PNG" in v2.salida.toPlainText()


def test_guardar_no_sobrescribe_sin_confirmar(vista, tmp_path):
    ruta = tmp_path / "c.blif"
    vista.guardar_en(ruta, "blif")
    assert ruta.read_text(encoding="utf-8").startswith(".model")
    with pytest.raises(FileExistsError):
        vista.guardar_en(ruta, "csv")
    vista.guardar_en(ruta, "csv", sobrescribir=True)
    assert ruta.read_text(encoding="utf-8").startswith("fila,")


def test_la_pestana_esta_en_el_panel_y_lleva_al_editor(qtbot, tmp_path):
    from test_ux_engineering import _core

    from academic_core.ui.logic_analyzer import LogicAnalyzerPanel
    p = LogicAnalyzerPanel(_core(tmp_path))
    qtbot.addWidget(p)
    titulos = [p.tabs.tabText(i) for i in range(p.tabs.count())]
    assert "Importar / Exportar" in titulos
    p.intercambio.importar(".model m\n.inputs a\n.outputs y\n.names a y\n0 1\n.end\n", "blif")
    assert p.tabs.currentWidget() is p.editor
    assert p.editor.canvas.design.evaluar({"a": 0})["y"] == 1


def test_reloj_global_solo_si_se_marca(vista):
    texto = ".inputs d\n.outputs q\n.latch d q 0\n.end\n"
    assert vista.importar(texto, "blif") is None
    assert vista.recibidos == [] and "reloj global" in vista.estado_in.text()
    vista.reloj_global.setChecked(True)
    imp = vista.importar(texto, "blif")
    assert imp is not None and len(vista.recibidos) == 1
    assert "⚠" in vista.estado_in.text() and "reloj" in vista.estado_in.text()
