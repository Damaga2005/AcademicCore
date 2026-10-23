# SPDX-License-Identifier: MIT
"""CI-4 ola 12 (§7.2): reconectar arrastrando un cable.

El modelo sigue siendo canónico (P8): no hay objetos «cable» que mover, así que
**reconectar** es mover el **extremo** —el pin que arrastras deja su red y pasa a
la del pin donde sueltas— sin fundir las dos redes enteras (eso es `connect`).
La mitad son casos malos: mismo pin, misma red, red inexistente, soltar en vacío.
"""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def comp(ref, tipo, valor, pines, md=None):
    from academic_core.domain.engineering.circuit import Component
    from academic_core.domain.engineering.units import parse_quantity as q
    return Component(ref, tipo, q(valor) if valor else None, pines, {}, md or {})


def tres_en_cadena():
    """R1 —mid— R2, más R3 fuera; ``mid`` tiene dos pines (R1.2 y R2.1)."""
    from academic_core.domain.engineering.circuit import Circuit
    c = Circuit("cadena")
    c.add(comp("R1", "R", "1 kohm", {"1": "in", "2": "mid"}, {"x": 0, "y": 0}))
    c.add(comp("R2", "R", "1 kohm", {"1": "mid", "2": "out"}, {"x": 10, "y": 0}))
    c.add(comp("R3", "R", "1 kohm", {"1": "otro", "2": "0"}, {"x": 20, "y": 0}))
    return c


# ---------------------------------------------------------------------------
# Operación: reconectar mueve el extremo, no funde las redes
# ---------------------------------------------------------------------------

def test_reconectar_mueve_el_extremo_y_no_funde_las_redes():
    from academic_core.application import schematic as S
    c = S.reconecta(tres_en_cadena(), ("R2", "1"), ("R3", "1"))
    nets = S.nets_of(c)
    # R2.1 pasó a la red de R3.1...
    assert nets["otro"] == [("R2", "1"), ("R3", "1")]
    # ...y el resto de la red «mid» se queda junto (R1.2), no se va detrás
    assert nets["mid"] == [("R1", "2")]


def test_connect_funde_las_redes_enteras_y_reconecta_no():
    from academic_core.application import schematic as S
    fundido = S.connect(tres_en_cadena(), ("R2", "1"), ("R3", "1"))
    assert S.nets_of(fundido)["mid"] == [("R1", "2"), ("R2", "1"), ("R3", "1")]
    movido = S.reconecta(tres_en_cadena(), ("R2", "1"), ("R3", "1"))
    assert S.nets_of(movido)["mid"] == [("R1", "2")]


def test_reconectar_sobre_la_misma_red_o_el_mismo_pin_no_cambia_nada():
    from academic_core.application import schematic as S
    c = tres_en_cadena()
    assert S.reconecta(c, ("R1", "2"), ("R2", "1")).to_storage() == c.to_storage()
    assert S.reconecta(c, ("R1", "2"), ("R1", "2")).to_storage() == c.to_storage()


def test_reconectar_a_tierra_y_desde_tierra():
    from academic_core.application import schematic as S
    a_tierra = S.reconecta(tres_en_cadena(), ("R1", "1"), ("R3", "2"))
    assert S.nets_of(a_tierra)["0"] == [("R1", "1"), ("R3", "2")]
    assert "in" not in a_tierra.nets
    desd = S.reconecta(tres_en_cadena(), ("R3", "2"), ("R1", "1"))
    assert "0" not in desd.nets
    assert S.nets_of(desd)["in"] == [("R1", "1"), ("R3", "2")]


def test_reconectar_un_ref_o_un_pin_que_no_existe_es_un_error():
    from academic_core.application import schematic as S
    with pytest.raises(ValueError):
        S.reconecta(tres_en_cadena(), ("RX", "1"), ("R1", "1"))
    with pytest.raises(KeyError):        # como `connect`/`detach`: el pin no está
        S.reconecta(tres_en_cadena(), ("R1", "1"), ("R1", "9"))


# ---------------------------------------------------------------------------
# Gesto: arrastrar desde un pin pide reconectar; soltar en vacío no hace nada
# ---------------------------------------------------------------------------

@pytest.fixture()
def core(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    return app


def _view(qtbot, circuit):
    from PySide6.QtCore import QPointF
    from academic_core.ui.schematic import SchematicView
    v = SchematicView()
    qtbot.addWidget(v)
    v.resize(700, 500)
    v.show()
    v.set_circuit(circuit)
    v._auto_fit, v._zoom = False, 1.0
    v._pan = QPointF(v.width() / 2, v.height() / 2)
    return v


def _at(v, gx, gy):
    return v.to_px(gx, gy).toPoint()


def test_arrastrar_de_un_pin_pide_reconectar_el_cable(qtbot, core):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    v = _view(qtbot, tres_en_cadena())
    QTest.mousePress(v, Qt.MouseButton.LeftButton, pos=_at(v, 2, 0))    # R1.2
    QTest.mouseMove(v, _at(v, 5, 0))
    with qtbot.waitSignal(v.reconnect_requested) as got:
        QTest.mouseRelease(v, Qt.MouseButton.LeftButton, pos=_at(v, 8, 0))  # R2.1
    assert got.args == [("R1", "2"), ("R2", "1")]


def test_soltar_en_vacio_cancela_la_reconexion(qtbot, core):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    v = _view(qtbot, tres_en_cadena())
    QTest.mousePress(v, Qt.MouseButton.LeftButton, pos=_at(v, 2, 0))    # R1.2
    QTest.mouseMove(v, _at(v, 5, 5))
    with qtbot.assertNotEmitted(v.reconnect_requested):
        QTest.mouseRelease(v, Qt.MouseButton.LeftButton, pos=_at(v, 5, 5))  # vacío
    assert v._wire_from is None


def test_la_herramienta_de_cable_sigue_fundiendo_redes(qtbot, core):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    v = _view(qtbot, tres_en_cadena())
    v.set_tool("wire")
    QTest.mouseClick(v, Qt.MouseButton.LeftButton, pos=_at(v, 2, 0))    # R1.2
    with qtbot.waitSignal(v.connect_requested) as got:
        QTest.mouseClick(v, Qt.MouseButton.LeftButton, pos=_at(v, 8, 0))  # R2.1
    assert got.args == [("R1", "2"), ("R2", "1")]
