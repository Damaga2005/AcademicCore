# SPDX-License-Identifier: MIT
"""«Más cálculos», al pie de cada laboratorio: elegir, escribir, guardar un resultado y usarlo en otra función."""

from __future__ import annotations

import json

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QPointF  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_sim import _named, _wait  # noqa: E402
from test_qml_subjects import _click, _items, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.application import engine_run as E  # noqa: E402
from academic_core.application import palette as P  # noqa: E402
from academic_core.ui import qml_nav, state_store  # noqa: E402
from academic_core.ui.qml_engine import EngineBridge  # noqa: E402

D = "academic_core.domain."
CRC, COSINE, PARSE = D + "circuits.mathlab.codigos_correccion:crc", D + "circuits.comms.pulse:raised_cosine", D + "digital.boolean.parse:parse_expr"


#: donde hay apartados arriba, es uno de ellos; en las demás está al pie, plegado
TABS = ("learn/math", "learn/physics", "engineering/digital-logic", "engineering/aerospace")
MATHS, LOGIC, COMMS = "learn/math", "engineering/digital-logic", "engineering/comms"


def _bridge(area=MATHS, core=None):  # noqa: F811
    b = EngineBridge(qml_nav.Nav(core=core))
    b.start(area)
    _wait(b)
    return b


def _go(b, tool, **texts):
    b.pick(tool)
    for k, v in texts.items():
        b.put(k, v)
    _wait(b)
    return b


@pytest.fixture
def opened(screen):  # noqa: F811
    def open_(area, w=1440, h=900, **theme):
        widget, nav = screen("home", w, h, **theme)
        nav.go(area)
        QTest.qWait(80)
        return widget, nav, widget.rootContext().contextProperty("engine")
    return open_


@pytest.mark.parametrize("area", list(E.areas()))
def test_every_laboratory_starts_with_something_done(qapp, area):
    b = _bridge(area)
    assert b.view["tool"] and not b.result["error"] and b.catalog["count"] == E.areas()[area]["count"]
    assert b.place["module"] in {m["id"] for m in b.place["modules"]} and E.area_of(b.place["module"]) == area


def test_pick_write_and_go_back_to_the_example(qapp):
    b = _go(_bridge(), CRC)
    assert {v["name"]: v["value"] for v in b.result["values"]}["Crc"] == "0; 0; 1" and b.result["steps"]
    b.put("mensaje", "1; 0; 0; 0")
    _wait(b)
    assert b.view["touched"] and {v["name"]: v["value"] for v in b.result["values"]}["Trama"].startswith("1; 0; 0; 0")
    b.example()
    _wait(b)
    assert not b.view["touched"]
    b.put("mensaje", "")
    _wait(b)
    assert b.result["error"].startswith("Falta") and b.view["actions"] == []


def test_keep_a_result_and_use_it(qapp):
    b = _go(_bridge(LOGIC), PARSE, text="A + B")
    assert b.view["actions"][0] == "Guardar el resultado" and len(b.view["actions"]) > 1
    b.act(1)
    _wait(b)
    assert [s["id"] for s in b.saved] == [1] and b.view["tool"] != PARSE and "#1" in [f["value"] for f in b.view["fields"]]
    b.keep()
    b.forget(1)
    _wait(b)
    assert 1 not in [s["id"] for s in b.saved]
    b.act(99)
    b.forget(99)


def test_an_object_that_is_missing_says_who_makes_it(qapp):
    tool = next(f"{m}:{i[0]}" for m, x in E._modules().items() if ".control.tf" in m for i in x["items"] if i[1] == "f" and any(p[1] == "object" and p[3] is None for p in i[3]))
    b = _go(_bridge("engineering/control"), tool)
    assert b.missing and b.missing[0]["makers"] and b.result["error"].startswith("Falta")
    assert all(E.entry(m["id"]) for m in b.missing[0]["makers"])


def test_parts_and_search_stay_in_the_laboratory(qapp):
    b = _bridge(LOGIC)
    other = b.place["modules"][3]["id"]
    b.enter(other)
    _wait(b)
    assert b.place["module"] == other and b.view["tool"].startswith(other + ":")
    b.search("tabla")
    assert b.catalog["found"] >= b.catalog["shown"] > 0 and all(E.area_of(t["id"].partition(":")[0]) == LOGIC for g in b.catalog["groups"] for t in g["tools"])
    b.search("")
    before = b.view["tool"]
    b.pick("nada:nada")
    b.start("nada")
    b.enter("nada")
    b.put("nada", "3")
    _wait(b)
    assert b.view["tool"] == before
    b.start(MATHS)
    _wait(b)
    assert E.area_of(b.view["tool"].partition(":")[0]) == MATHS
    b.start(LOGIC)                                          # cada uno se acuerda de lo suyo
    _wait(b)
    assert b.view["tool"] == before


@pytest.mark.parametrize("saved", ["{", '{"tools": {"learn/math": "nada:nada"}, "texts": {"nada:nada": {"a": "1"}}}', '{"tools": 3, "texts": []}', "[]"])
def test_odd_saved_state(qapp, saved):
    state_store.shell_settings().setValue(EngineBridge.KEY, saved)
    assert _bridge().view["tool"]


def test_what_was_written_is_there_next_time_but_not_the_objects(qapp):
    b = _go(_bridge(COMMS), COSINE, time_s="0,5", rolloff="#1")
    again = _bridge(COMMS)
    assert again.view["tool"] == COSINE and {f["name"]: f["value"] for f in again.view["fields"]}["time_s"] == "0,5"
    assert "#1" not in json.dumps(again.view["fields"]) and b.result["error"]


def test_the_picture(qapp):
    tool = next(k for k in E._file()["examples"] if k.startswith(D + "signals.") and E.run(k, E.example(k), {}).points)
    b = _go(_bridge(E.area_of(tool.partition(":")[0])), tool)
    axes, curves = b.figure
    assert len(curves[0].puntos) >= 3 and axes.x_min < axes.x_max


def test_found_from_anywhere(qapp):
    found = P.in_the_engine("raised cosine")
    assert found and found[0].go.startswith("engine:") and E.entry(found[0].go.partition(":")[2])
    assert P.in_the_engine("") == []


@pytest.mark.parametrize("w,h,mode", [(1440, 900, "light"), (390, 844, "dark")])
def test_it_fits_in_every_laboratory(opened, w, h, mode):
    """Plegado al entrar; abierto, con algo hecho y sin salirse. La página baja hasta ahí."""
    widget, nav, b = opened("home", w, h, mode=mode)
    for area in E.areas():
        nav.go(area)
        QTest.qWait(60)
        assert len(_named(widget, "moreTools")) == (area not in TABS), area
        tool = f"{E.first_module(area)}:"
        tool = next(k for k in E._file()["examples"] if k.startswith(tool))
        nav.go("engine:" + tool)
        _wait(b)
        QTest.qWait(120)
        assert nav.current == area and b.view["tool"] == tool and not b.result["error"], area
        page, form = _page(widget), _named(widget, "engineTool")[0]
        if area != "engineering/aerospace":
            QTest.qWait(300)                                # lo de arriba puede llegar después
            assert -10 <= form.mapToItem(page, QPointF(0, 0)).y() < page.height() * (0.7 if w > 900 else 3), area
        slides = {i.property("text") for r in _named(widget, "turnModes") + _named(widget, "simTabs") for i in (r, *_items(r))}      # esas tiras se deslizan
        assert _named(widget, "engineTool")[0].property("visible") and [o for o in _overflowing(_page(widget)) if o[1] not in slides] == [], area


def test_saved_from_one_laboratory_to_another(opened):
    widget, nav, b = opened(LOGIC)
    nav.go("engine:" + PARSE)
    _wait(b)
    b.keep()
    QTest.qWait(60)
    assert _named(widget, "engineSaved")[0].property("visible")
    b.pick(CRC)                                             # es de Matemáticas
    _wait(b)
    QTest.qWait(120)
    assert nav.current == MATHS and b.view["tool"] == CRC and [s["id"] for s in b.saved] == [1] and _named(widget, "engineSaved")[0].property("visible")


def test_with_the_mouse(opened):
    widget, _nav, b = opened("engineering/power")
    assert not _named(widget, "engineTool")
    page = _page(widget)
    page.setProperty("contentY", page.property("contentHeight") - page.height())
    QTest.qWait(60)
    _click(widget, _named(widget, "moreToolsHead")[0])
    _wait(b)
    QTest.qWait(80)
    assert _named(widget, "engineTool") and E.area_of(b.view["tool"].partition(":")[0]) == "engineering/power"
