# SPDX-License-Identifier: MIT
"""CI-16 A14 (§17.7): las filas de resultado de Circuitos se recorren con el teclado.

La lista «clave … valor» (`workspace.KeyValueList`) es común a todos los laboratorios. Por
decisión del usuario (2026-11-25) se activa **solo en Circuitos** con `navegable=True`: en la
página «Circuitos» (datos del circuito, Thévenin/Norton y la vista en s) y en «Laboratorio».

Qué comprueba:
- con un circuito elegido, cada fila de «datos del circuito» toma el foco, su nombre accesible es
  «clave: valor» y Tab llega a ella desde el control anterior;
- las flechas abajo y arriba pasan de fila y no salen de la lista por los extremos;
- Ctrl+C copia «clave: valor» al portapapeles;
- sin `navegable`, la lista es la de siempre (Tab no llega a las filas): los demás laboratorios
  no cambian; y las listas de otros laboratorios se construyen sin la opción.

Qué **no** demuestra: cómo lo lee un lector de pantalla real (A16); el orden de Tab de toda la
página (lo mira `test_circuits_ci16_flujo_teclado.py`).
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QLabel
from test_ux_engineering import _eng, _with_circuit


@pytest.fixture()
def pagina(qtbot, tmp_path):
    core, p = _eng(qtbot, tmp_path)
    _with_circuit(core, p)
    p.resize(1300, 850)
    p.show()
    qtbot.waitExposed(p)
    p.window().activateWindow()
    return p


def _valores(lista):
    return [w for w in lista.findChildren(QLabel) if w.property("role") == "value"]


def test_cada_fila_toma_el_foco_y_dice_clave_y_valor(pagina):
    filas = _valores(pagina.facts)
    assert len(filas) == len(pagina.facts.rows) >= 3
    for w, (clave, valor, *_r) in zip(filas, pagina.facts.rows):
        assert w.focusPolicy() == Qt.FocusPolicy.StrongFocus
        assert w.accessibleName() == f"{clave}: {valor}"
    assert "Componentes: 3" in [w.accessibleName() for w in filas]


def test_tab_llega_a_la_primera_fila(pagina, qtbot):
    filas = _valores(pagina.facts)
    anterior = filas[0].previousInFocusChain()
    while anterior.focusPolicy() == Qt.FocusPolicy.NoFocus or not anterior.isVisible():
        anterior = anterior.previousInFocusChain()
    anterior.setFocus()
    qtbot.waitUntil(anterior.hasFocus, timeout=2000)
    qtbot.keyClick(anterior, Qt.Key.Key_Tab)
    qtbot.waitUntil(lambda: filas[0].hasFocus(), timeout=2000)


def test_las_flechas_pasan_de_fila_sin_salirse(pagina, qtbot):
    filas = _valores(pagina.facts)
    filas[0].setFocus()
    qtbot.waitUntil(filas[0].hasFocus, timeout=2000)
    qtbot.keyClick(filas[0], Qt.Key.Key_Up)                 # arriba en la primera: se queda
    assert filas[0].hasFocus()
    for i in range(1, len(filas)):
        qtbot.keyClick(filas[i - 1], Qt.Key.Key_Down)
        qtbot.waitUntil(filas[i].hasFocus, timeout=2000)
    qtbot.keyClick(filas[-1], Qt.Key.Key_Down)              # abajo en la última: se queda
    assert filas[-1].hasFocus()
    qtbot.keyClick(filas[-1], Qt.Key.Key_Up)
    qtbot.waitUntil(filas[-2].hasFocus, timeout=2000)


def test_ctrl_c_copia_la_fila(pagina, qtbot):
    fila = _valores(pagina.facts)[0]
    fila.setFocus()
    qtbot.waitUntil(fila.hasFocus, timeout=2000)
    QGuiApplication.clipboard().setText("")
    qtbot.keyClick(fila, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
    assert QGuiApplication.clipboard().text() == fila.accessibleName() != ""


def test_las_otras_listas_de_circuitos_tambien(pagina):
    assert pagina.equiv.navegable and pagina.en_s.navegable


def test_sin_la_opcion_la_lista_no_cambia(qtbot):
    from academic_core.ui.workspace import KeyValueList
    lista = KeyValueList()
    qtbot.addWidget(lista)
    lista.set_rows([("Ganancia", "10"), ("Fase", "−90°")])
    assert not lista.navegable
    for w in _valores(lista):
        # como siempre: el clic la deja seleccionable, pero Tab no la alcanza
        assert not (w.focusPolicy().value & Qt.FocusPolicy.TabFocus.value)
        assert w.accessibleName() == ""


def test_los_otros_laboratorios_no_la_activan():
    from pathlib import Path

    from academic_core import ui
    carpeta = Path(ui.__file__).parent
    for modulo in ("aerospace.py", "exercises.py"):
        assert "navegable=True" not in (carpeta / modulo).read_text(encoding="utf-8")
