# SPDX-License-Identifier: MIT
"""Las secciones de dentro de los laboratorios, desde Ctrl+K: cada una se abre y es la que se ve."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QThreadPool  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_sim import _wait  # noqa: E402
from test_qml_subjects import core, screen  # noqa: E402, F401 - fixtures

from academic_core.application import palette as P  # noqa: E402
from academic_core.ui import qml_palette, routes  # noqa: E402
from academic_core.ui.lab_sections import sections  # noqa: E402

ALL = sections()
#: Dónde se lee lo que está puesto en cada puente, según el método con el que se pide.
_NOW = {("loop", "go"): lambda b: b.place, ("logic", "go"): lambda b: b.place, ("logicregisters", "show"): lambda b: b.part, ("logicmemory", "go"): lambda b: b.ask["part"], ("logiccache", "go"): lambda b: b.ask["part"],
        ("logicstates", "way"): lambda b: b.ask["way"], ("logicstates", "section"): lambda b: b.ask["section"], ("logicpower", "show"): lambda b: b.on, ("logiccross", "show"): lambda b: b.on,
        ("logicphases", "show"): lambda b: b.on, ("logicripple", "show"): lambda b: b.on, ("sim", "setKind"): lambda b: b.view["kind"], ("maths", "show"): lambda b: b._place, ("physics", "go"): lambda b: b._place,
        ("maths", "choose"): lambda b: b._op, ("cable", "go"): lambda b: b.place, ("signalex", "pickTopic"): lambda b: b._topic, ("physics", "choose"): lambda b: b._op, ("comms", "choose"): lambda b: b._mode, ("samples", "choose"): lambda b: b._mode}


def _check(context, section):
    for name, method, *args in section.asks:
        read = _NOW.get((name, method), lambda b: b.view["mode"])
        assert read(context(name)) == args[0], (section.key, name)


def test_the_list():
    assert len({s.title + s.where for s in ALL.values()}) == len(ALL) and all(routes.rail_route(s.route) for s in ALL.values())
    assert all(s.title and s.where for s in ALL.values())


@pytest.mark.parametrize("key", [k for k, s in ALL.items() if s.kind == "sección"])
def test_every_section_opens(screen, key):  # noqa: F811
    widget, nav = screen("home", 1440, 900)                 # la pantalla falla si QML avisa de algo
    nav.go(f"part:{key}")
    QTest.qWait(60)
    assert nav.current == ALL[key].route
    context = widget.rootContext().contextProperty
    if key.startswith("turn/"):                             # depende del circuito que haya: o el modo, o por qué no
        turn = context("turn")
        _wait(turn)
        if key.removeprefix("turn/") not in [m["id"] for m in turn.view["modes"]]:
            assert f"«{ALL[key].title}»" in turn.view["message"]
            return
    _check(context, ALL[key])


def test_operations_open_on_the_calculator(screen):  # noqa: F811
    widget, nav = screen("home", 1440, 900)
    context = widget.rootContext().contextProperty
    for key in ("maths/laplace", "maths/derivar", "physics/calculadora_hidrostatica_arquimedes"):
        nav.go(f"part:{key}")
        QTest.qWait(60)
        assert nav.current == ALL[key].route
        _check(context, ALL[key])
    nav.go("part:no/existe")                                # una reciente de antes: no pasa nada
    assert nav.current == "learn/physics"


@pytest.mark.parametrize("words,first", [("cache", "Caché y páginas"), ("metaestabilidad", "Entre dos relojes"), ("lru", "Qué página se quita"), ("pipeline", "Segmentación"), ("fifo", "Cola FIFO"),
                                         ("setup", "Un solo reloj"), ("monte carlo", "Monte Carlo"), ("laplace", "Laplace"), ("ruido por", "Ruido por etapas"), ("arquimedes", None), ("derivada", "Derivar")])
def test_found_by_what_people_write(words, first):
    found = P.find(qml_palette.parts(), words)
    assert found and (first is None or first in [e.title for e in found]), [e.title for e in found]


def test_from_the_keyboard(screen):  # noqa: F811
    from PySide6.QtCore import Qt
    widget, nav = screen("home", 1440, 900)
    QTest.keyClick(widget, Qt.Key.Key_K, Qt.KeyboardModifier.ControlModifier)
    QThreadPool.globalInstance().waitForDone(30000)
    QTest.qWait(250)
    QTest.keyClicks(widget, "metaestabilidad")
    QTest.qWait(60)
    QTest.keyClick(widget, Qt.Key.Key_Return)
    QTest.qWait(80)
    assert nav.current == "engineering/digital-logic" and widget.rootContext().contextProperty("logiccross").on
