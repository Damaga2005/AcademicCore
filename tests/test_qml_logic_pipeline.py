# SPDX-License-Identifier: MIT
"""«Segmentación» en pantalla: el programa, el procesador, el diagrama, los dos de media, guardar y practicar."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_logic_timing import _type  # noqa: E402
from test_qml_sim import _named as _all  # noqa: E402
from test_qml_subjects import _click, _items, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.ui.qml_logic_calcs import ROUTE  # noqa: E402
from academic_core.ui.qml_logic_pipeline import MAX_ROWS, LogicPipelineBridge  # noqa: E402


@pytest.fixture
def pipe(screen):  # noqa: F811
    def make(w=1440, h=2600, **look):
        widget, nav = screen("home", w, h, **look)
        context = widget.rootContext()
        context.contextProperty("logic").go("states")
        context.contextProperty("logicregisters").show("pipe")
        nav.go(ROUTE)
        QTest.qWait(150)
        return widget, context.contextProperty("logicpipe")
    return make


@pytest.fixture
def alone(tmp_path, monkeypatch):
    from academic_core.ui import state_store
    store = QSettings(str(tmp_path / "s.ini"), QSettings.Format.IniFormat)
    monkeypatch.setattr(state_store, "shell_settings", lambda: store)
    return lambda: LogicPipelineBridge(None)


def _press(widget, name):
    _click(widget, _all(widget, name)[0])
    QTest.qWait(80)


def _said(widget):
    return [i.property("text") for i in _all(widget, "pipeSaid")]


def test_the_chart(pipe):
    widget, b = pipe()
    _press(widget, "pipeRow:2")
    assert _said(widget) == ["Espera 1 ciclo a $t0, que viene de lw $t0, 0($t1) (la anterior).", "$t0 se adelanta desde MEM/WB hasta EX, sin esperar a que se escriba. Viene de lw $t0, 0($t1) (la anterior)."]
    assert len(_all(widget, "pipeCell:2:1")) == 1 and b.view["rows"][2]["cells"] == ["IF", "·", "ID", "EX", "MEM", "WB"]
    _press(widget, "pipeNext")
    assert b.view["row"] == 3
    _press(widget, "pipeForward")
    assert not b.ask["forward"] and b.view["facts"][0]["value"] == "17" and _all(widget, "pipeSame")
    _press(widget, "pipeSame")
    assert b.view["facts"][0]["value"] == "21" and b.view["other"] == 0
    b.write("suma $t0")
    QTest.qWait(80)
    assert "no está la instrucción suma" in _all(widget, "pipeWrong")[0].property("text") and not b.view["ready"]


def test_a_jump(pipe):
    widget, b = pipe()
    b.example(3)
    QTest.qWait(80)
    lost = next(i for i, r in enumerate(b.view["rows"]) if r["lost"])
    _press(widget, f"pipeRow:{lost}")
    assert "Se busca de más" in _said(widget)[0] and b.view["rows"][lost]["cells"][-1] == "×"
    before = b.view["regs"]
    b.put("guess", "slot")
    assert b.view["regs"] != before and "$t1 = 9" in b.view["regs"]


def test_a_long_loop_is_cut(alone):
    b = alone()
    b.write("R4 = 50\nx: addi R4, R4, -1\nbne R4, R0, x\nnop\nnop")
    assert len(b.view["rows"]) == MAX_ROWS and "Se dibujan" in b.view["few"] and "4 ciclos para 2 instrucciones" in b.view["lap"]
    b.look(MAX_ROWS + 1)
    assert b.view["row"] == 1
    b.write("x: j x")
    assert "bucle" in b.ask["wrong"] and b.view == {"ready": False}


def test_two_of_them(pipe):
    """KFUPM COE 501, PS4, 3a y 3b: 1,745 y 1,70 veces más rápido."""
    widget, b = pipe()
    said = [i.property("text") for i in _all(widget, "pipeMean")]
    assert said[0].startswith("A: CPI 1,22") and said[1].startswith("B: CPI 1,435") and said[2] == "El B es 1,7 veces más rápido."
    _type(widget, "pipeMix:0:branch", "0")
    _type(widget, "pipeMix:1:branch", "0")
    QTest.qWait(80)
    assert _all(widget, "pipeMean")[2].property("text") == "El B es 1,745 veces más rápido."
    for text in ("x", "", "-3", "nan", "500"):
        b.mix(1, "branch", text)
        assert b.means["wrong"].startswith("B. ") and len(b.means["said"]) == 0, text


def test_it_is_remembered(alone):
    b = alone()
    b.example(1)
    b.put("where", "MEM")
    b.mix(0, "clock", "3")
    c = alone()
    assert c.ask == b.ask and c.means == b.means and c.view == b.view
    from academic_core.ui import state_store
    for bad in ("{", "[]", '{"machine": {"forward": 1}}', '{"machine": {}, "mix": [], "text": ""}'):
        state_store.shell_settings().setValue("digital/pipeline", bad)
        assert alone().view["ready"]


def test_practice(pipe):
    widget, b = pipe(h=3400)
    for kind in ("stalls", "cycles", "cpi"):
        _press(widget, f"pipeTask:{kind}")
        _type(widget, "pipeMine", b._task.slips[0][0])
        assert _all(widget, "pipeVerdict")[0].property("text") == b._task.slips[0][1]
        _type(widget, "pipeMine", b._task.answer)
        assert b.hand["good"]
    _press(widget, "pipeTask:order")
    _press(widget, "pipeJudge")
    assert "todavía espera" in b.hand["said"]
    _all(widget, "pipeWhole")[0].setProperty("text", b._task.answer)
    _press(widget, "pipeJudge")
    assert b.hand["good"]
    _press(widget, "pipeReveal")
    assert len(_all(widget, "pipeSolution")) == len(b._task.steps)
    _press(widget, "pipeOpen")
    assert b.ask["text"] == b._task.answer and b.view["facts"][2]["value"] == "0"


@pytest.mark.parametrize("w, mode", [(1440, "light"), (800, "light"), (390, "dark")])
def test_fits(pipe, w, mode):
    widget, b = pipe(w, 4600, mode=mode)
    for example, forward, kind in ((0, "1", "order"), (1, "0", "stalls"), (3, "1", "cpi")):
        b.example(example)
        b.put("forward", forward)
        b.practise(kind)
        b.reveal()
        QTest.qWait(120)
        slides = [i.property("text") for n in ("logicScreen", "pipeFilm", "pipeOthers") for box in _all(widget, n) for i in _items(box)]
        assert [x for x in _overflowing(_page(widget)) if x[1] is not None and x[1] not in slides] == [], example
