# SPDX-License-Identifier: MIT
"""UI-10: la pantalla «Convolución y correlación»."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QPointF, Qt  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_sim import _named, _wait  # noqa: E402
from test_qml_subjects import _click, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.application import convolution_study as S  # noqa: E402
from academic_core.ui import qml_nav, state_store  # noqa: E402
from academic_core.ui.qml_convolution import ConvolutionBridge  # noqa: E402


def _conv():
    bridge = ConvolutionBridge(qml_nav.Nav(core=None))
    bridge.start()
    _wait(bridge)
    return bridge


@pytest.fixture
def opened(screen):  # noqa: F811
    def open_(w=1440, h=900, **theme):
        widget, nav = screen("home", w, h, **theme)
        nav.go("engineering/convolution")
        QTest.qWait(50)
        conv = widget.rootContext().contextProperty("conv")
        _wait(conv)
        QTest.qWait(80)
        return widget, nav, conv
    return open_


def test_it_shows_what_the_study_says(qapp):
    conv = _conv()
    s = S.study(*S.EXAMPLES[0][2:])
    assert conv.view["kpi"] == s.kpi and conv.view["pieces"] == s.pieces and conv.view["steps"] == s.steps and conv.view["example"] == "echo" and conv.view["passed"] == len(s.checks)
    assert conv.both and conv.product and conv.result and conv.circular and conv.marks["y"]["marks"] == {0: "stem", 1: "circle"}


@pytest.mark.parametrize("name", [e[0] for e in S.EXAMPLES])
def test_every_example(qapp, name):
    conv = _conv()
    conv.example(name)
    _wait(conv)
    assert conv.view["example"] == name and conv.view["error"] == "" and conv.view["ready"]
    axes, curves, *_rest = conv.both
    assert len(curves) == 2 and axes.x_min < axes.x_max and axes.y_min < axes.y_max
    if conv.view["kind"] == "n":
        assert (axes.x_max - axes.x_min) % 4 == 0
    else:
        assert set(conv.marks["y"]["marks"].values()) == {"circle"}


def test_moving_along(qapp):
    conv = _conv()
    at = conv.view["now"]
    conv.step(1)
    _wait(conv)
    assert conv.view["now"] == at + 1 and f"y[{conv.view['nowText']}]" in conv.view["steps"][-1]["text"]
    conv.moveTo(-1.8)
    _wait(conv)
    assert conv.view["now"] == -2
    conv.put("at", "10000")
    _wait(conv)
    assert conv.view["now"] == conv.view["high"]
    conv.step(1)
    conv.put("at", "hola")
    _wait(conv)
    assert conv.view["ready"]


def test_modes_and_what_was_written(qapp):
    conv = _conv()
    conv.put("first", "{1, 2}")
    conv.setMode("corr")
    conv.setKind("t")
    _wait(conv)
    assert conv.view["first"] == "Π(t/4)" and conv.view["names"] == ["x(t)", "y(t)"] and not conv.view["finite"] and conv.circular is None
    conv.setKind("n")
    _wait(conv)
    assert conv.view["first"] == "{1, 2}" and conv.view["corr"]
    conv.put("points", "2")
    _wait(conv)
    assert conv.view["circular"][-1]["text"].startswith("No")
    conv.put("points", "cero")
    _wait(conv)
    assert conv.view["circularError"] and conv.view["ready"]
    for wrong in (lambda: conv.setKind("z"), lambda: conv.setMode("x"), lambda: conv.example("x"), lambda: conv.put("kind", "t")):
        wrong()
    assert (conv.view["kind"], conv.view["mode"]) == ("n", "corr")


def test_errors_and_the_code(qapp):
    conv = _conv()
    conv.copyCode()
    assert "np.convolve" in QGuiApplication.clipboard().text()
    conv.put("second", "u[−n]")
    conv.put("first", "u[n]")
    _wait(conv)
    assert "no converge" in conv.view["error"] and not conv.view["ready"] and conv.both is None and conv.result is None


def test_it_remembers(qapp):
    conv = _conv()
    conv.example("rc")
    conv.put("first", "Λ(t)")
    _wait(conv)
    again = _conv()
    assert (again.view["kind"], again.view["first"], again.view["second"]) == ("t", "Λ(t)", "2e^(−2t)·u(t)")
    good = '{"mode": "%s", "kind": "%s", "first": "δ[n]", "second": "δ[n]", "at": "", "points": ""}'
    for spoilt in ("{", "[]", '{"mode": "conv"}', "7", good % ("x", "n"), good % ("conv", "z")):
        state_store.shell_settings().setValue(ConvolutionBridge.KEY, spoilt)
        assert _conv().view["example"] == "echo"


def test_the_screen(opened):
    widget, _nav, conv = opened()
    _click(widget, _named(widget, "convExample:list")[0])
    _wait(conv)
    QTest.qWait(80)
    assert conv.view["example"] == "list" and _named(widget, "convCopies")[0].isVisible()
    at = conv.view["now"]
    _click(widget, _named(widget, "convNext")[0])
    _wait(conv)
    QTest.qWait(80)
    slide = _named(widget, "convSlide")[0]
    assert conv.view["now"] == at + 1 == slide.property("value")
    slide.forceActiveFocus()
    QTest.keyClick(widget, Qt.Key.Key_Left)
    _wait(conv)
    QTest.qWait(60)
    assert slide.property("value") == at
    field = _named(widget, "conv:first")[0]
    _click(widget, field)
    field.setProperty("text", "hola")
    QTest.keyClick(widget, "\r")
    _wait(conv)
    QTest.qWait(80)
    assert _named(widget, "convError")[0].isVisible() and not any(i.isVisible() for i in _named(widget, "convResultPlot"))


@pytest.mark.parametrize("width", [1440, 1024, 800, 640, 390])
def test_nothing_overflows(opened, width):
    widget, _nav, conv = opened(width)
    for name in ("echo", "list", "auto", "delay", "rects", "rc"):
        conv.example(name)
        _wait(conv)
        QTest.qWait(80)
        assert _overflowing(_page(widget)) == [], name
        slide, card = _named(widget, "convSlide")[0], _named(widget, "convSteps")[0]
        assert slide.mapToItem(card, QPointF(slide.width(), 0)).x() <= card.width() + 1 and slide.width() > 120, name


@pytest.mark.parametrize("name,many", [("echo", 19), ("delay", 11), ("rects", 41)])
def test_the_slide_can_be_taken_away(qapp, tmp_path, name, many):
    from PySide6.QtGui import QImageReader
    b = ConvolutionBridge(qml_nav.Nav(core=None))
    b.start()
    _wait(b)
    b.example(name)
    _wait(b)
    film, at = b.film(), b.view["now"]
    assert len(film.ms) == many
    shots = [film.frame(k, 0.5) for k in (0, many // 2, many - 1)]
    assert shots[0] != shots[1] != shots[2]
    said = []
    b.said.connect(said.append)
    b.saveTo(str(tmp_path / "c.gif"), "gif")
    assert said == ["Guardado «c.gif»"] and QImageReader(str(tmp_path / "c.gif")).imageCount() == many and b.view["now"] == at
    b.saveTo(str(tmp_path / "no" / "c.gif"), "gif")
    assert b.view["wrong"] == "No se ha podido guardar ahí."
    b.put("first", "[1 2")                              # lo que no se entiende no se guarda
    _wait(b)
    b.saveTo(str(tmp_path / "d.gif"), "gif")
    assert not (tmp_path / "d.gif").exists()


def test_a_long_signal_takes_only_some_steps(qapp):
    from academic_core.ui.qml_convolution import MOST
    b = ConvolutionBridge(qml_nav.Nav(core=None))
    b.start()
    _wait(b)
    b.put("first", "u[n] - u[n-150]")
    _wait(b)
    assert b.view["ready"] and 48 < len(b.film().ms) <= MOST
