# SPDX-License-Identifier: MIT
"""Elementos DCL avanzados (§9.15.3): apoyos, restricción lisa y polea
fija como tipos editables/dibujados en LienzoDCL. Son símbolos
geométricos: no aportan fuerza por sí mismos (las reacciones se
introducen como fuerzas en la tabla)."""

from __future__ import annotations

import pytest

from academic_core.ui import physics_lab as PL


def test_lienzo_valida_tipos_y_dibuja_cada_elemento(qtbot):
    lienzo = PL.LienzoDCL()
    qtbot.addWidget(lienzo)
    lienzo.resize(420, 320)
    lienzo.show()
    qtbot.wait(60)
    for tipo in PL.TIPOS_ELEMENTO_DCL:
        lienzo.anadir_elemento(tipo)
    assert lienzo.elementos == list(PL.TIPOS_ELEMENTO_DCL)
    pix = lienzo.grab()
    assert not pix.isNull() and pix.width() > 0 and pix.height() > 0
    with pytest.raises(ValueError):
        lienzo.anadir_elemento("resorte_inventado")
    lienzo.eliminar_elemento(0)
    assert lienzo.elementos[0] == "apoyo_fijo"
    lienzo.deleteLater()


def test_panel_anade_y_elimina_elementos_desde_la_ui(qtbot):
    panel = PL.PhysicsLabPanel()
    qtbot.addWidget(panel)
    assert panel.combo_elemento.currentText() == "apoyo_simple"
    panel.combo_elemento.setCurrentText("polea_fija")
    panel.btn_anadir_elemento.click()
    panel.combo_elemento.setCurrentText("apoyo_simple")
    panel.btn_anadir_elemento.click()
    assert panel.lienzo_dcl.elementos == ["polea_fija", "apoyo_simple"]
    assert panel.lista_elementos.count() == 2
    panel.lista_elementos.setCurrentRow(1)
    panel.btn_eliminar_elemento.click()
    assert panel.lienzo_dcl.elementos == ["polea_fija"]
    assert panel.lista_elementos.count() == 1
    panel.deleteLater()


def test_los_elementos_no_alteran_la_resultante(qtbot):
    panel = PL.PhysicsLabPanel()
    qtbot.addWidget(panel)
    antes = panel.lbl_resultante_dcl.text()
    assert "en equilibrio" in antes
    for tipo in ("restriccion_lisa", "apoyo_fijo"):
        panel.lienzo_dcl.anadir_elemento(tipo)
    panel._actualizar_dcl()
    # Los elementos son geometría: ΣF solo cambia con la tabla de fuerzas
    assert panel.lbl_resultante_dcl.text() == antes
    panel.deleteLater()