# SPDX-License-Identifier: MIT
"""Control, «De una medida»."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_sim import _named, _wait  # noqa: E402
from test_qml_subjects import _click, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.application import control_identify as C  # noqa: E402
from academic_core.ui import qml_nav  # noqa: E402
from academic_core.ui.qml_control import ControlBridge  # noqa: E402
from academic_core.ui.qml_identify import IdentifyBridge  # noqa: E402


@pytest.fixture
def lab(qapp, core):  # noqa: F811
    nav = qml_nav.Nav(core=core)
    bridge = IdentifyBridge(nav, ControlBridge(nav))
    bridge.start()
    _wait(bridge)
    return bridge


@pytest.fixture
def opened(screen):  # noqa: F811
    def open_(w=1440, h=900, example="oven", **theme):
        widget, nav = screen("home", w, h, **theme)
        loop, lab = (widget.rootContext().contextProperty(n) for n in ("loop", "identify"))
        loop.go("measured")
        lab.example(example)
        nav.go("engineering/control")
        QTest.qWait(50)
        _wait(lab)
        QTest.qWait(80)
        return widget, loop, lab
    return open_


def test_what_is_pasted_is_kept_and_solved(lab):
    assert lab.view["truth"] and lab.view["shape"] == "first_late"
    text = "t (s), v (V)\n" + "\n".join(f"{t}, {5 * (1 - 0.5 ** t):.6f}" for t in range(16))
    lab.write(text)
    _wait(lab)
    assert lab.view["shape"] == "first" and lab.view["truth"] == "" and lab.view["amp"] == "1"      # el escalón del horno no se queda
    assert lab.view["kpi"][1]["value"].startswith("1,442")                                          # 1/ln 2
    lab.put("amp", "2,5")
    lab.put("shape", "two_poles")
    lab.put("shape", "nada")
    lab.put("nada", "1")
    _wait(lab)
    assert lab.view["kpi"][0]["value"].startswith("2") and lab.view["shape"] == "two_poles"
    again = IdentifyBridge(lab.nav, lab._loop)
    assert again.view["text"] == text and again.view["asked"] == "two_poles" and again.view["amp"] == "2,5"
    lab.blank()
    assert not lab.view["ready"] and lab.view["error"] == "" and lab.figure is None


def test_a_file_and_one_that_is_not(lab, tmp_path):
    good = tmp_path / "m.csv"
    good.write_text(C.EXAMPLES[1][2], encoding="utf-8")
    lab.open(str(good))
    _wait(lab)
    assert lab.view["shape"] == "first" and lab.view["example"] == "motor"
    lab.open(str(tmp_path / "no.csv"))
    assert lab.view["error"]


def test_the_model_goes_to_the_loop(opened):
    widget, loop, lab = opened()
    _click(widget, _named(widget, "measuredToLoop")[0])
    _wait(loop)
    QTest.qWait(80)
    assert loop.place == "loop" and loop.view["error"] == "" and loop.view["choice"]["kind"] == "PI"
    assert loop.view["verdict"] == "stable"
    loop.go("measured")
    lab.example("mass")
    _wait(lab)
    lab.toLoop()
    _wait(loop)
    assert loop.view["choice"]["kind"] == "none" and loop.view["error"] == ""


def test_both_plots(opened):
    widget, _loop, lab = opened()
    assert lab.figure is not None and len(lab.figure[1]) == 2 and _named(widget, "measuredTuning")
    lab.show("rest")
    lab.show("nada")
    assert lab.view["plot"] == "rest" and lab.figure[1][0].estilo == "discontinua"


@pytest.mark.parametrize(("w", "theme"), [(1440, {}), (800, {"mode": "dark"}), (390, {"mode": "dark"})])
@pytest.mark.parametrize("example", [e[0] for e in C.EXAMPLES])
def test_nothing_overflows(opened, w, theme, example):
    widget, _loop, lab = opened(w, 900, example, **theme)
    assert lab.view["ready"] and not _overflowing(_page(widget))
