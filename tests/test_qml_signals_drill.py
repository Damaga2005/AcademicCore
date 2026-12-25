# SPDX-License-Identifier: MIT
"""La pantalla «Ejercicios de señales» (la misma hoja que la de Matemáticas y Física)."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_math import _named  # noqa: E402
from test_qml_sim import _wait  # noqa: E402
from test_qml_subjects import _click, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.application import error_notebook as EN  # noqa: E402
from academic_core.application import signals_drill as X  # noqa: E402


@pytest.fixture
def opened(screen):  # noqa: F811
    def open_(w=1440, h=1000, **theme):
        widget, nav = screen("home", w, h, **theme)
        nav.go("engineering/signals-drill")
        QTest.qWait(50)
        drill = widget.rootContext().contextProperty("signalex")
        _wait(drill)
        return widget, nav, drill
    return open_


def _say(b, text):
    b.typed(text)
    b.check()
    _wait(b)
    return b.view


def test_wrong_then_right_then_the_notebook(opened):
    widget, nav, b = opened()
    b.pickTopic("muestreo")
    _wait(b)
    assert b.view["ready"] and b.view["level"] == "facil"
    b.typed("3 kHz")
    assert b.preview["read"] == "= 3000 Hz"
    v = _say(b, "7 kHz")
    assert not v["right"] and "se pliega" in v["mark"]["text"] and "cuaderno" in v["mark"]["text"]
    assert _say(b, "3 kHz")["right"]
    kept = [m for m in b.core.error_notebook.all() if m.origin == EN.SIGNALS]
    assert len(kept) == 1 and kept[0].concept == "Muestreo" and "7 kHz" in kept[0].ask and kept[0].correct == "f = 3000 Hz"
    assert b.core.error_notebook.check(kept[0], {"answer": "3000"}).ok is True


@pytest.mark.parametrize(("topic", "level", "route", "bridge"), [("convolucion", "facil", "engineering/convolution", "conv"), ("sistemas", "facil", "engineering/signals", "dsys")])
def test_it_opens_the_study(opened, topic, level, route, bridge):
    widget, nav, b = opened()
    b.pickTopic(topic)
    _wait(b)
    b.reveal()
    _wait(b)
    assert b.view["canOpen"] and b.view["steps"]
    b.open()
    QTest.qWait(60)
    study = widget.rootContext().contextProperty(bridge)
    _wait(study)
    assert nav.current == route and not study.view["error"]


@pytest.mark.parametrize(("width", "theme"), [(390, {"mode": "dark"}), (1440, {})])
def test_every_topic_fits(opened, width, theme):
    widget, _nav, b = opened(width, 1400, **theme)
    for topic, _name in X.TOPICS:
        for level, _l in X.LEVELS:
            b.pickTopic(topic)
            b.pickLevel(level)
            _wait(b)
            b.hint()
            b.reveal()
            _wait(b)
            QTest.qWait(20)
            assert _overflowing(_page(widget)) == [], (topic, level)


def test_the_catalogue_makes_them(core):  # noqa: F811
    made = [g for g in core.catalogue.generators(["signals"]) if g.lab == EN.SIGNALS]
    assert len(made) == len(X.TOPICS)


def test_no_lab_says_its_name_twice(screen):  # noqa: F811
    """La cabecera de la ventana y la de la pantalla: una de las dos."""
    from academic_core.ui import routes
    widget, nav = screen("home", 1440, 900)
    for route in next(r for key, _n, r in routes.RAIL if key == "labs"):
        nav.go(route)
        QTest.qWait(30)
        big, todo = [], [widget.rootObject()]
        while todo:
            item = todo.pop()
            if item.isVisible():
                todo += item.childItems()
                if item.property("text") and item.property("font") and item.property("font").pixelSize() >= 24:
                    big.append(item.property("text"))
        assert len(big) == len(set(big)), (route, big)
