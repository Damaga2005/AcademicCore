# SPDX-License-Identifier: MIT
"""«Caché y páginas» en pantalla: elegir, escribir, recorrer los pasos, los avisos, guardar y practicar."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_logic_timing import _type  # noqa: E402
from test_qml_sim import _named as _all  # noqa: E402
from test_qml_subjects import _click, _items, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.ui.qml_logic_cache import LogicCacheBridge  # noqa: E402
from academic_core.ui.qml_logic_calcs import ROUTE  # noqa: E402


@pytest.fixture
def cache(screen):  # noqa: F811
    def make(w=1440, h=2000, **look):
        widget, nav = screen("home", w, h, **look)
        context = widget.rootContext()
        context.contextProperty("logic").go("states")
        context.contextProperty("logicregisters").show("cache")
        nav.go(ROUTE)
        QTest.qWait(150)
        return widget, context.contextProperty("logiccache")
    return make


def _item(widget, name):
    return _all(widget, name)[0]


@pytest.fixture
def alone(tmp_path, monkeypatch):
    from academic_core.ui import state_store
    store = QSettings(str(tmp_path / "s.ini"), QSettings.Format.IniFormat)
    monkeypatch.setattr(state_store, "shell_settings", lambda: store)
    return lambda: LogicCacheBridge(None)


def _press(view, name):
    _click(view, _item(view, name))
    QTest.qWait(80)


def test_cache_on_screen(cache):
    view, b = cache()
    assert _item(view, "cacheSaid").property("text") == "Leer 0x110. Le toca la línea 1. No está: es la primera vez que se pide. Se trae."
    _press(view, "cacheTurns:7")
    assert "acierto" in _item(view, "cacheSaid").property("text") and b.cache["row"] == 7
    _press(view, "cacheNext")
    assert b.cache["row"] == 8
    assert b.cache["facts"][1]["value"] == "10" and "10/13" in _item(view, "cacheAverage").property("text")
    b.put("ways", "4")
    QTest.qWait(60)
    assert b.cache["facts"][1]["value"] == "8" and _all(view, "sim:cachePolicy")
    _type(view, "cacheMiss", "100")
    assert _item(view, "cacheAverage").property("text") == "1 + 8/13 · 100 = 62,54 de media"
    _type(view, "cacheLine", "24")
    assert "potencia de dos" in _item(view, "cacheWrong").property("text") and b.cache["ready"]
    _type(view, "cacheLine", "32")
    assert b.ask["wrong"] == "" and [f["bits"] for f in b.cache["fields"]] == [7, 5]  # una sola fila de 4 vías


def test_the_victim_on_screen(cache):
    view, b = cache()
    assert not _all(view, "cacheRescued") and not _all(view, "cacheVictim:0")
    b.example(1)                                            # dos que se pisan
    b.put("victim", "1")
    QTest.qWait(80)
    b.look(2)
    QTest.qWait(80)
    assert _item(view, "cacheSaid").property("text").endswith("Pero sigue en la caché víctima: se cambia por la de etiqueta 1, sin ir a la memoria.")
    assert b.cache["rows"][2][4] == "víctima" and b.cache["victim"] == [{"tag": "4", "dirty": False, "new": True}]
    assert _all(view, "cacheVictim:0") and _item(view, "cacheAverage").property("text") == "1 + 2/6 · 20 + 4/6 · 1 = 8,33 de media"
    _type(view, "cacheSwap", "4")
    assert "4/6 · 4 = 10,33" in _item(view, "cacheAverage").property("text") and _item(view, "cacheRescued").property("now") == 1
    assert [r[1] for r in b.cache["rescued"]] == ["6", "2", "2", "2", "2", "2"]
    assert LogicCacheBridge(None).ask["cache"]["victim"] == "1"                    # se guarda


def test_paging_on_screen(cache):
    view, b = cache()
    b.go("space")
    QTest.qWait(80)
    _press(view, "spaceTurns:5")
    assert "fallo de página" in _item(view, "cacheSaid").property("text")
    b.put("table", "0→5, 0→6")
    QTest.qWait(60)
    assert "dos veces" in _item(view, "cacheWrong").property("text") and "dos veces" in b.ask["wrong"]
    b.put("table", "0→5, 2→6")
    QTest.qWait(60)
    _press(view, "spaceSwap")
    assert b.ask["part"] == "swap" and b.ask["swap"]["refs"] == "0, 1, 0, 3, 1, 2"
    b.example(1)
    QTest.qWait(60)
    _press(view, "swapStep:4")
    assert _item(view, "cacheSaid").property("text") == "Se pide la 1: no está. Se quita la 2, que es la que lleva más tiempo dentro."
    assert _item(view, "swapFaults").property("text") == "9 fallos en 12 peticiones." and "Bélády" in _item(view, "swapOdd").property("text")
    _press(view, "swapTable:3")
    assert b.ask["swap"]["frames"] == "4" and b.swap["faults"] == 10


def test_why_each_page_goes(alone):
    """La razón que se da es la de la norma: se comprueba con lo pedido antes y después."""
    b = alone()
    b.go("swap")
    refs = [int(x) for x in b.ask["swap"]["refs"].split(", ")]
    for rule in ("lru", "opt"):
        b.rule(rule)
        for k in range(len(refs)):
            b.look(k)
            said = b.swap["said"]
            if "Se quita" not in said:
                continue
            gone, tail = int(said.split("Se quita la ")[1].split(",")[0]), said.split()[-1].rstrip(".")
            if rule == "lru":
                at = int(tail) - 1
                assert refs[at] == gone and gone not in refs[at + 1:k]
            elif "ya no" in said:
                assert gone not in refs[k + 1:]
            else:
                assert refs[int(tail) - 1] == gone and gone not in refs[k + 1:int(tail) - 1]


def test_it_is_remembered(alone):
    b = alone()
    b.example(3)
    b.put("write", "through")
    b.go("swap")
    b.rule("clock")
    b.frames(5)
    c = alone()
    assert c.ask == b.ask and c.ask["part"] == "swap" and c.ask["cache"]["write"] == "through" and c.swap["clock"]
    from academic_core.ui import state_store
    for bad in ("{", "[]", '{"cache": {"size": 3}}', '{"cache": 1, "space": 2}'):
        state_store.shell_settings().setValue("digital/cache", bad)
        assert alone().cache["ready"]


def test_wrong_things_never_break(alone):
    b = alone()
    for part in ("cache", "space", "swap"):
        b.go(part)
        for text in ("", "hola", "0xFFFFFFFFFF", "1," * 300):
            b.write({"cache": "asked", "space": "wanted", "swap": "refs"}[part], text)
            _ = b.ask, b.cache, b.space, b.swap
            b.look(3)
            assert text == "0xFFFFFFFFFF" and part == "swap" or b.ask["wrong"]
        b.example(0)
        assert b.ask["wrong"] == ""
    b.go("cache")
    for what, text in (("size", "0"), ("size", "8"), ("line", "1M"), ("bits", "x"), ("tlb", "99"), ("page", "1M"), ("unit", "3")):
        b.put(what, text)
        assert b.ask["wrong"] and b.cache["ready"], what
    b.go("space")
    b.put("table", "??")
    assert "no se entiende" in b.ask["wrong"] and not b.space["ready"]
    b.go("cache")
    b.time("hit", "mucho")
    assert "Acierto" in b.ask["timesWrong"] and not b.cache["average"]


def test_practice(cache):
    view, b = cache()
    for kind in ("fields", "trace", "time", "translate", "faults", "table"):
        _press(view, f"cacheTask:{kind}")
        _type(view, "cacheMine", b._task.slips[0][0])
        assert _item(view, "cacheVerdict").property("text") == b._task.slips[0][1]
        _type(view, "cacheMine", b._task.answer)
        assert _item(view, "cacheVerdict").property("text") == "✓ Correcto."
    _press(view, "cacheReveal")
    assert len(_all(view, "cacheSolution")) == len(b._task.steps)
    _press(view, "cacheAnother")
    assert b.hand["mine"] == "" and not b.hand["shown"]


@pytest.mark.parametrize("w, mode", [(1440, "light"), (800, "light"), (390, "dark")])
def test_fits(cache, w, mode):
    widget, b = cache(w, 3800, mode=mode)
    for part, example in (("cache", 0), ("cache", 3), ("space", 0), ("space", 1), ("swap", 0), ("swap", 3)):
        b.go(part)
        b.example(example)
        b.practise("trace")
        b.reveal()
        QTest.qWait(120)
        slides = [i.property("text") for n in ("logicScreen", "cacheTurns", "cacheOthers", "spaceTurns", "swapTable", "swapFilm", "cacheRoom") for box in _all(widget, n) for i in _items(box)]
        assert [x for x in _overflowing(_page(widget)) if x[1] is not None and x[1] not in slides] == [], part
