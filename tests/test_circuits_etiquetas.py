# SPDX-License-Identifier: MIT
"""CI-4 ola 13 (§7.2): etiquetas de red (y nombrar líneas de bus).

En el modelo canónico (P8) la etiqueta de una red *es* su nombre, así que
poner una etiqueta es **nombrar** la red y dos etiquetas con el mismo nombre
**unen** las redes. El lienzo dibuja el nombre sobre cada red con nombre y el
doble clic sobre un cable pide nombrarlo. Además, nombrar una red permite ya la
sintaxis de bus (`A[3]`), que la ola 11 no dejaba crear desde la UI. La mitad son
casos malos: nombres no permitidos, redes auto (sin etiqueta), misma geometría.
"""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def comp(ref, tipo, valor, pines, md=None):
    from academic_core.domain.engineering.circuit import Component
    from academic_core.domain.engineering.units import parse_quantity as q
    return Component(ref, tipo, q(valor) if valor else None, pines, {}, md or {})


def dos():
    """R1 (in —mid— ) R2 (—out), en la rejilla, con `mid` compartida."""
    from academic_core.domain.engineering.circuit import Circuit
    c = Circuit("dos")
    c.add(comp("R1", "R", "1 kohm", {"1": "in", "2": "mid"}, {"x": 0, "y": 0}))
    c.add(comp("R2", "R", "1 kohm", {"1": "mid", "2": "out"}, {"x": 10, "y": 0}))
    return c


def dos_auto():
    """La misma geometría, pero `mid` es una red automática (sin etiqueta)."""
    from academic_core.domain.engineering.circuit import Circuit
    c = Circuit("dos")
    c.add(comp("R1", "R", "1 kohm", {"1": "in", "2": "n1"}, {"x": 0, "y": 0}))
    c.add(comp("R2", "R", "1 kohm", {"1": "n1", "2": "out"}, {"x": 10, "y": 0}))
    return c


# ---------------------------------------------------------------------------
# Nombrar una red: la etiqueta puede ser un nombre normal o una línea de bus
# ---------------------------------------------------------------------------

def test_nombrar_acepta_un_nombre_normal_y_sigue_unenido():
    from academic_core.application import schematic as S
    c = S.rename_net(dos_auto(), "n1", "mid")
    assert S.nets_of(c)["mid"] == [("R1", "2"), ("R2", "1")]


def test_nombrar_acepta_una_linea_de_bus():
    from academic_core.application import schematic as S
    c = S.rename_net(dos_auto(), "n1", "A[3]")
    assert S.nets_of(c)["A[3]"] == [("R1", "2"), ("R2", "1")]


def test_nombrar_dos_redes_como_lineas_de_bus_crea_el_bus():
    from academic_core.application import schematic as S
    from academic_core.domain.engineering.circuits import editor as E
    c = S.rename_net(S.rename_net(dos_auto(), "n1", "D[1]"), "out", "D[0]")
    b = S.buses_de(c)["D"]
    assert b.etiqueta == "D[1:0]" and b.completa
    assert not [h for h in E.drc(c) if h.codigo == "SCHEMATIC_BUS_GAP"]


@pytest.mark.parametrize("malo", ["", "a b", "a-b", "A[3:0]", "A[03]", "A[]", "1A[3]"])
def test_nombrar_rechaza_los_nombres_que_no_valen(malo):
    from academic_core.application import schematic as S
    with pytest.raises(ValueError):
        S.rename_net(dos_auto(), "n1", malo)


# ---------------------------------------------------------------------------
# El lienzo: find el cable bajo el cursor, etiquetarlo al doble clic y pintarlo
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


def test_el_cable_bajo_el_cursor_tiene_red(qtbot, core):
    v = _view(qtbot, dos())
    assert v._net_at(v.to_px(5, 0)) == "mid"          # a mitad del cable R1.2–R2.1
    assert v._net_at(v.to_px(5, 5)) is None           # lejos de cualquier cable


def test_doble_clic_sobre_un_cable_pide_etiquetar_su_red(qtbot, core):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    v = _view(qtbot, dos())
    with qtbot.waitSignal(v.rename_net_requested) as got:
        QTest.mouseDClick(v, Qt.MouseButton.LeftButton, pos=_at(v, 5, 0))
    assert got.args == ["mid"]


def test_doble_clic_sobre_un_pin_sigue_etiquetando_su_red(qtbot, core):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    v = _view(qtbot, dos())
    with qtbot.waitSignal(v.rename_net_requested) as got:
        QTest.mouseDClick(v, Qt.MouseButton.LeftButton, pos=_at(v, 2, 0))   # R1.2
    assert got.args == ["mid"]


def test_doble_clic_sobre_el_cuerpo_de_un_componente_lo_edita(qtbot, core):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    v = _view(qtbot, dos())
    with qtbot.waitSignal(v.edit_requested) as got:
        QTest.mouseDClick(v, Qt.MouseButton.LeftButton, pos=_at(v, 0, 0))   # cuerpo de R1
    assert got.args == ["R1"]


def test_las_redes_con_nombre_se_pintan_y_las_automaticas_no(qtbot, core):
    con_nombre = _view(qtbot, dos()).grab().toImage()
    automatica = _view(qtbot, dos_auto()).grab().toImage()
    assert con_nombre != automatica        # «mid» se etiqueta; «n1» no
