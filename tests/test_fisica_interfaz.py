# SPDX-License-Identifier: MIT
"""Panel de Física: formulario de datos, buscador, nombres legibles y pestañas."""

from __future__ import annotations

import json

import pytest

pytest.importorskip("PySide6")

from academic_core.domain.circuits.physics import muestras
from academic_core.ui.physics_formulario import a_texto, a_valor, etiqueta_de, nombre_de, unidad_bonita
from academic_core.ui.physics_lab import PhysicsLabPanel


@pytest.fixture
def panel(qtbot):
    p = PhysicsLabPanel()
    qtbot.addWidget(p)
    p.abrir_operacion("oscilador_amortiguado")
    return p


def test_todos_los_datos_de_ejemplo_van_y_vuelven_sin_cambiar():
    for op, muestra in muestras.MUESTRAS.items():
        for clave, valor in json.loads(json.dumps(muestra)).items():
            vuelta = a_valor(a_texto(valor), valor)
            assert vuelta == valor and type(vuelta) is type(valor), (op, clave, valor, vuelta)


@pytest.mark.parametrize(("texto", "original", "esperado"), [
    ("2", 1.0, 2.0), ("0,5", 1.0, 0.5), (".5", 1.0, 0.5), ("36 km/h", 10.0, "36 km/h"),
    ("nan", 1.0, "nan"), ("abc", 1.0, "abc"), ("3", 2, 3), ("[1,2]", [0], [1, 2]), ("7", "a", "7"),
])
def test_texto_de_un_campo_a_valor(texto, original, esperado):
    valor = a_valor(texto, original)
    assert valor == esperado and type(valor) is type(esperado)


def test_etiquetas():
    assert etiqueta_de("velocidad_inicial_m_s") == ("Velocidad inicial", "m/s")
    assert unidad_bonita("m/s^2") == "m/s²"
    assert nombre_de("analisis_datos_discretos_1d").startswith("Análisis")


def test_el_formulario_sigue_al_json_y_lo_reescribe(panel, qtbot):
    assert set(panel.formulario.campos) == {"m", "k", "b"}
    campo = panel.formulario.campos["b"]
    campo.selectAll()
    qtbot.keyClicks(campo, "10")
    assert json.loads(panel.editor_entrada.toPlainText())["b"] == 10.0
    panel.editor_entrada.setPlainText('{"m": 1.5, "k": 5.0, "b": 0.8}')
    assert panel.formulario.campos["m"].text() == "1.5"
    panel.editor_entrada.setPlainText("{mal")
    assert panel.formulario.campos == {}


def test_editar_un_dato_recalcula(panel, qtbot):
    campo = panel.formulario.campos["b"]
    campo.selectAll()
    qtbot.keyClicks(campo, "10")
    campo.editingFinished.emit()
    qtbot.waitUntil(lambda: panel._resultado_actual is not None, timeout=2000)
    assert panel._resultado_actual.valores["regimen"] == "sobreamortiguado"


def test_buscador_con_y_sin_tildes(panel):
    for texto in ("amortiguado", "análisis datos discretos", "analisis datos discretos"):
        assert panel.buscador.resultados(texto), texto
    panel.buscador.setText("centro de masas discreto")
    panel.buscador.returnPressed.emit()
    assert panel.op_combo.currentText() == "centro_de_masas_discreto"


def test_las_herramientas_solo_se_ven_al_abrirlas(panel):
    tabs = panel.pestañas_resultados

    def visibles():
        return [tabs.tabText(i) for i in range(tabs.count()) if tabs.isTabVisible(i)]

    assert visibles() == [tabs.tabText(i) for i in range(tabs.count())
                          if tabs.tabText(i) in panel.PESTANAS_FIJAS]
    indice = panel._herramientas[0]
    panel.abrir_herramienta(indice)
    assert tabs.currentIndex() == indice and tabs.tabText(indice) in visibles()
    tabs.setCurrentIndex(0)
    assert tabs.tabText(indice) not in visibles()


def test_la_pildora_dice_solo_el_veredicto(panel):
    panel.ejecutar_calculo()
    assert panel.lbl_sello.text() == "✔ Verificado"
    assert ":" in panel.lbl_sello.toolTip()
    panel.editor_entrada.setPlainText("{mal")
    panel.ejecutar_calculo()
    assert "JSON" in panel.lbl_sello.toolTip()
