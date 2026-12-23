# SPDX-License-Identifier: MIT
"""Las formas alternativas de dar los datos calculan y la interfaz permite elegirlas."""

from __future__ import annotations

import json

import pytest

from academic_core.domain.circuits.physics import calculadoras
from academic_core.domain.circuits.physics.muestras import VARIANTES

_CASOS = [(op, nombre, datos) for op, lista in VARIANTES.items() for nombre, datos in lista]


@pytest.mark.parametrize("op,nombre,datos", _CASOS, ids=[c[0] for c in _CASOS])
def test_cada_variante_calcula(op, nombre, datos):
    r = calculadoras.calcular({"operacion": op, "entrada": dict(datos)})
    assert r.valores and r.sello.verdict != "discrepa"


def test_la_interfaz_ofrece_la_variante():
    from PySide6.QtWidgets import QApplication

    from academic_core.ui.physics_lab import PhysicsLabPanel

    QApplication.instance() or QApplication([])
    w = PhysicsLabPanel()
    op = "decaimiento_cascada_tres_cuerpos"
    for i in range(w.bloque_combo.count()):
        w.bloque_combo.setCurrentIndex(i)
        if w.op_combo.findText(op) >= 0:
            break
    w.op_combo.setCurrentIndex(w.op_combo.findText(op))
    assert not w.variante_combo.isHidden() and w.variante_combo.count() == 2
    w.variante_combo.setCurrentIndex(1)
    w._al_cambiar_variante(1)
    assert "masa_padre_MeV" in json.loads(w.editor_entrada.toPlainText())
    assert "masa_padre_MeV" in w.formulario.campos
    w.close()
