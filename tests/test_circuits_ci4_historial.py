# SPDX-License-Identifier: MIT
"""CI-4 §7.2: deshacer hasta 200 pasos y rehacer vuelve a lo de antes.

Decisión del usuario (2026-10-31): el historial guarda los **200** últimos
pasos (no «ilimitado»), y tras deshacer se debe poder volver exactamente al
estado previo. Se prueba en el dominio (`editor.Historial`) y en el panel
con las teclas reales (Ctrl+Z, Ctrl+Y, Ctrl+Mayús+Z).

Convención estándar que se fija aquí también: si después de deshacer se hace
un cambio nuevo, la rama deshecha se descarta (no hay árbol de historia).
"""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import editor as E
from academic_core.domain.circuits.units import parse_quantity as q


def _base():
    c = Circuit("h")
    c.add(Component("V1", "V", q("5 V"), {"+": "a", "-": "0"}, {}, {"x": 0, "y": 0}))
    return c


def _pon(circ: Circuit, i: int) -> Circuit:
    """Añade una resistencia nueva (operación pura: no muta `circ`)."""
    n = Circuit(circ.name)
    for comp in circ.components:
        n.add(comp)
    n.add(Component(f"R{i}", "R", q(f"{i} kohm"), {"1": "a", "2": "0"}, {}, {"x": i, "y": 0}))
    return n


def _huella(c: Circuit):
    return tuple((x.ref, x.type, str(x.value), tuple(sorted(x.pins.items())),
                  tuple(sorted(x.metadata.items()))) for x in c.components)


def test_el_limite_es_200():
    assert E.LIMITE_HISTORIAL == 200
    h = E.Historial(_base())
    for i in range(1, 251):
        h.aplica(_pon, i)
    pasos = 0
    while h.deshacer():
        pasos += 1
    assert pasos == 200
    # lo más antiguo que queda: el estado tras el paso 50 (los 50 primeros se pierden)
    assert [c.ref for c in h.actual.components][-1] == "R50"


@pytest.mark.parametrize("k", [1, 2, 37, 200])
def test_rehacer_vuelve_exactamente_a_lo_de_antes(k):
    h = E.Historial(_base())
    estados = [_huella(h.actual)]
    for i in range(1, 201):
        h.aplica(_pon, i)
        estados.append(_huella(h.actual))
    for j in range(k):
        assert h.deshacer()
        assert _huella(h.actual) == estados[-2 - j]
    for j in range(k):
        assert h.rehacer()
        assert _huella(h.actual) == estados[-1 - k + 1 + j]
    assert _huella(h.actual) == estados[-1] and not h.rehacer()


def test_deshacer_y_rehacer_alternos_no_pierden_nada():
    h = E.Historial(_base())
    for i in range(1, 6):
        h.aplica(_pon, i)
    final = _huella(h.actual)
    for _ in range(20):
        h.deshacer(); h.deshacer(); h.rehacer(); h.rehacer()
    assert _huella(h.actual) == final


def test_tras_rehacer_se_puede_volver_a_deshacer_lo_mismo():
    h = E.Historial(_base())
    estados = [_huella(h.actual)]
    for i in range(1, 11):
        h.aplica(_pon, i)
        estados.append(_huella(h.actual))
    for _ in range(4):
        h.deshacer()
    for _ in range(4):
        h.rehacer()
    for j in range(10):
        assert h.deshacer()
        assert _huella(h.actual) == estados[-2 - j]
    assert not h.deshacer()


def test_un_cambio_nuevo_tras_deshacer_descarta_lo_deshecho():
    h = E.Historial(_base())
    h.aplica(_pon, 1)
    h.aplica(_pon, 2)
    h.deshacer()
    h.aplica(_pon, 3)
    assert not h.rehacer()
    assert [c.ref for c in h.actual.components] == ["V1", "R1", "R3"]


# ------------------------------------------------------------------- UI ----

@pytest.fixture()
def core(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    return app


def test_teclas_ctrl_z_y_ctrl_y_en_el_panel(qtbot, core):
    from PySide6.QtCore import Qt
    from academic_core.ui.circuits import EngineeringPanel
    c = _base()
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "0"}, {}, {"x": 10, "y": 0}))
    core.engineering.create_project("P")
    core.engineering.repo.save_circuit("P", c)
    panel = EngineeringPanel(core)
    qtbot.addWidget(panel)
    panel.resize(1300, 800)
    panel.show()
    panel.refresh_projects()
    panel.projects.setCurrentRow(0)
    panel.circuits.setCurrentRow(0)
    canvas = panel.schematic.canvas
    panel.activateWindow()
    canvas.setFocus()
    qtbot.waitUntil(canvas.hasFocus)

    def x_r1():
        return next(k for k in panel._view_circuit().components if k.ref == "R1").metadata["x"]

    canvas.selected = "R1"
    qtbot.keyClick(canvas, Qt.Key.Key_Right)          # mueve R1 un paso: 10 → 11
    movido = x_r1()
    assert movido != 10
    qtbot.keyClick(canvas, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert x_r1() == 10
    qtbot.keyClick(canvas, Qt.Key.Key_Y, Qt.KeyboardModifier.ControlModifier)
    assert x_r1() == movido
    qtbot.keyClick(canvas, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    qtbot.keyClick(canvas, Qt.Key.Key_Z,
                   Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier)
    assert x_r1() == movido
