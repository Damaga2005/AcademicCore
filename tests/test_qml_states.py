# SPDX-License-Identifier: MIT
"""La pantalla «Control», apartado «Variables de estado»."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_sim import _named, _wait  # noqa: E402
from test_qml_subjects import _click, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.application import control_states as C  # noqa: E402
from academic_core.ui import qml_nav, state_store  # noqa: E402
from academic_core.ui.qml_states import PLOTS, StatesBridge  # noqa: E402


@pytest.fixture
def lab(qapp):
    bridge = StatesBridge(qml_nav.Nav(core=None))
    bridge.start()
    _wait(bridge)
    return bridge


@pytest.mark.parametrize("name", [e[0] for e in C.EXAMPLES])
def test_each_plot_fits_its_axes(lab, name):
    lab.put("see", "-4; -5")
    lab.example(name)
    _wait(lab)
    assert lab.view["example"] == name and lab.view["ready"] and not lab.view["error"]
    for plot in [p["id"] for p in lab.view["plots"]]:
        lab.show(plot)
        axes, lines, *_ = lab.figure
        slack = (axes.x_max - axes.x_min) / 10**6, (axes.y_max - axes.y_min) / 10**6
        assert lines and all(axes.x_min - slack[0] <= x <= axes.x_max + slack[0] and axes.y_min - slack[1] <= y <= axes.y_max + slack[1] for c in lines for x, y in c.puntos)


def test_what_is_written_is_kept(lab):
    lab.put("poles", " -5; -6 ")
    lab.put("nada", "3")
    lab.setMode("nada")
    again = StatesBridge(lab.nav)
    assert again.view["mode"] == "abcd" and next(f["value"] for f in again.view["fields"] if f["name"] == "poles") == "-5; -6" and "nada" not in again._texts
    _wait(lab)


def test_an_error_empties_the_screen(lab):
    lab.put("a", "1 2; 3")
    _wait(lab)
    assert "filas" in lab.view["error"] and not lab.view["ready"] and lab.figure is None and lab.view["parts"] == []


def test_the_other_forms_and_the_sampled_system(lab):
    assert [r["title"] for r in lab.view["forms"]] == ["Forma canónica controlable", "Forma canónica observable", "Forma modal", "La prueba de Lyapunov"] and not lab.view["sampled"]
    lab.put("ts", "0,1")
    _wait(lab)
    assert lab.view["sampled"] and lab.view["forms"][-1]["title"] == "Muestreado cada 100 ms"
    lab.put("ts", "0")
    _wait(lab)
    assert "mayor que cero" in lab.view["error"]


@pytest.mark.parametrize("saved", ["{", "[]", '{"mode": 3}', '{"mode": "nada", "texts": {}}', '{"mode": "tf", "texts": [1]}', '{"mode": "tf", "texts": {"zz": 1, "way": "??"}}'])
def test_a_spoilt_state_is_ignored(qapp, saved):
    state_store.shell_settings().setValue(StatesBridge.KEY, saved)
    bridge = StatesBridge(qml_nav.Nav(core=None))
    bridge.start()
    _wait(bridge)
    assert bridge.view["ready"]


@pytest.mark.parametrize(("width", "theme"), [(390, {"mode": "dark"}), (1440, {}), (1440, {"contrast": "high"})])
def test_the_screen(screen, width, theme):  # noqa: F811
    widget, nav = screen("home", width, 1200, **theme)
    nav.go("engineering/control")
    QTest.qWait(50)
    loop, lab = (widget.rootContext().contextProperty(n) for n in ("loop", "statelab"))
    _wait(loop)
    loop.go("states")
    QTest.qWait(50)
    for name, *_rest in C.EXAMPLES:
        lab.example(name)
        _wait(lab)
        for plot, _title in PLOTS:
            lab.show(plot)
        QTest.qWait(40)
        assert _overflowing(_page(widget)) == [], name
        for part in ("stateModel", "stateKpis", "statePlot", "statePart"):
            assert any(i.isVisible() for i in _named(widget, part)), (name, part)
        _named(widget, "stateForms")[0].setProperty("open", True)
        QTest.qWait(60)
        assert _overflowing(_page(widget)) == [], name
        _named(widget, "stateForms")[0].setProperty("open", False)
    loop.study_plant("1/(s+1)")                              # quien deja una planta en el lazo quiere ver el lazo
    assert loop.place == "loop"
    _wait(loop)
