# SPDX-License-Identifier: MIT
"""«Datos medidos» en la pantalla de Física (UI-9)."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_sim import _named as _all  # noqa: E402
from test_qml_sim import _pause, _wait  # noqa: E402
from test_qml_subjects import _click, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.ui import qml_nav  # noqa: E402
from academic_core.ui.qml_physics import PhysicsBridge  # noqa: E402
from academic_core.ui.qml_physics_data import PhysicsDataBridge  # noqa: E402


@pytest.fixture
def pair(qapp, own_state):  # noqa: F811
    nav = qml_nav.Nav(core=None)
    desk = PhysicsBridge(nav)
    data = PhysicsDataBridge(nav, desk)
    data.start()
    yield desk, data
    data.leave()
    desk.leave()


def test_from_an_empty_page_to_a_result(pair):
    _desk, data = pair
    assert not data.view["ready"] and data.plot is None and not data.view["error"]
    data.write("L (m), T (s)\n0.2, 0.90\n0.4, 1.27\n0.6, 1.55\n0.8, 1.79\n1.0, 2.01")
    _wait(data)
    v = data.view
    assert v["ready"] and v["read"] == "5 medidas" and v["law"] == "raiz" and "Gravedad" in v["lines"][0]["name"]
    data.turn("y", "cuadrado")
    data.error("y", "0,01")
    _wait(data)
    assert data.view["score"] == "χ²/ν" and "Péndulo" in data.view["title"]
    assert data.plot[0].etiqueta_izq.startswith("T²") and data.rest is not None
    data.choose("recta")
    data.aim("9,81")
    _wait(data)
    assert data.view["law"] == "recta" and "aceptado" in data.view["compared"]


def test_a_practice_says_it_is_simulated_until_it_is_yours(pair):
    _desk, data = pair
    data.practice("desintegracion")
    _wait(data)
    assert data.view["truth"] and data.view["axes"][1]["error"] == "col:2"
    data.practice("pendulo")
    _wait(data)
    data.blank()
    _wait(data)
    assert not data.view["truth"] and data.view["columns"] == ["L (m)", "T (s)"] and not data.view["ready"]
    data.write(data.view["text"] + "0.2, 0.90\n0.4, 1.27\n0.6, 1.55\n0.8, 1.79")
    _wait(data)
    assert data.view["law"] == "recta" and data.view["axes"][1]["turn"] == "cuadrado"      # la práctica sigue siendo ésa


def test_errors_are_said_and_recovered(pair):
    _desk, data = pair
    data.practice("caida")
    _wait(data)
    data.error("y", "3 kg")
    for _ in range(200):
        _pause(10)
        if not data.busy:
            break
    assert "kg" in data.view["error"]
    data.error("y", "0,01")
    _wait(data)
    assert data.view["ready"] and not data.view["error"]


def test_position_and_time_go_to_the_engine(pair):
    desk, data = pair
    data.write("t (ms), x (cm)\n0, 0\n1000, 5\n2000, 20\n3000, 45\n4000, 80")
    _wait(data)
    assert data.view["motion"]
    data.motion()
    _wait(desk)
    assert desk.ask["op"] == "analisis_datos_discretos_1d" and desk.found.entry["x"][-1] == pytest.approx(0.8) and desk.found.entry["t"][1] == 1.0


def test_a_file_and_the_saved_state(pair, tmp_path):
    _desk, data = pair
    f = tmp_path / "m.csv"
    f.write_text("I (mA);V (V)\n1;1,02\n2;1,98\n3;3,01\n4;4,00\n", encoding="utf-16")
    data.open(str(f))
    _wait(data)
    assert data.view["lines"][0]["name"].startswith("Resistencia")
    data.open(str(tmp_path / "no.csv"))
    assert "abrir" in data.view["error"]
    other = PhysicsDataBridge(qml_nav.Nav(core=None), _desk)
    assert other.view["columns"] == ["I (mA)", "V (V)"]


@pytest.mark.parametrize("width, theme", [(560, {}), (1440, {"mode": "dark"})])
def test_the_page(screen, width, theme):  # noqa: F811
    widget, nav = screen("home", width, 1500, **theme)
    nav.go("learn/physics")
    QTest.qWait(80)
    context = widget.rootContext()
    physics, data = context.contextProperty("physics"), context.contextProperty("physdata")
    _wait(physics)
    physics.go("data")
    QTest.qWait(80)
    _click(widget, _all(widget, "dataLab:descarga")[0])
    _wait(data)
    assert _overflowing(_page(widget)) == []
    assert _all(widget, "dataPlot")[0].property("visible") and _all(widget, "dataFormula")[0].property("drawn")
    assert data.copy() and "Constante de tiempo" in QGuiApplication.clipboard().text()
    physics.go("desk")
    QTest.qWait(80)
    assert _overflowing(_page(widget)) == []
