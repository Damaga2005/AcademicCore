# SPDX-License-Identifier: MIT
"""La segunda lectura en la pantalla de Física, con un modelo falso."""

from __future__ import annotations

import threading

import pytest

pytest.importorskip("PySide6")

from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_sim import _named as _all  # noqa: E402
from test_qml_sim import _wait  # noqa: E402
from test_qml_subjects import _click, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

UNREAD = "Un cachivache se precipitó y se estampó 1,2 s después. ¿De qué altura venía?"
READ = "Un gato se cae de un balcón y llega a la acera 1,2 s después. ¿A qué altura estaba el balcón?"


class Reader:
    def __init__(self, asked="Altura que cae", ready="modelo", gate=None):
        self.asked, self.model, self.gate, self.seen = asked, ready, gate, []

    def ready(self):
        return self.model

    def choose(self, system, message, schema):
        if self.gate:
            self.gate.wait(5)
        self.seen.append(message)
        if "tema" in schema["properties"]:
            return {"tema": "caida"}
        return {"dato_1": "Tiempo", "valen_cero": ["Velocidad inicial, hacia abajo"], "se_pide": self.asked}


@pytest.fixture
def opened(core, screen):  # noqa: F811
    def open_(reader, w=1440, h=900, **theme):
        core.statement_reader = reader
        widget, nav = screen("home", w, h, **theme)
        nav.go("learn/physics")
        QTest.qWait(80)
        physics = widget.rootContext().contextProperty("physics")
        _wait(physics)
        return widget, physics
    return open_


def _height(physics):
    return next(r.value for r in physics.found.rows if r.key == "altura_en_caida_m")


def _until(physics, *states):
    for _ in range(1500):
        QTest.qWait(10)
        if physics.second.view["state"] in states:
            return physics.second.view
    raise AssertionError(physics.second.view)


@pytest.mark.parametrize("w, h, mode", [(1440, 900, "light"), (390, 844, "dark")])
def test_a_statement_only_the_model_understands(opened, w, h, mode):
    widget, physics = opened(Reader(), w, h, mode=mode)
    physics.detect(UNREAD)
    assert not physics.guess["found"] and physics.second.view["state"] == "reading"
    assert "se puede equivocar" in _until(physics, "read")["text"]
    QTest.qWait(80)
    assert physics.guess["found"] and any("1,2 s" in t["from"] for t in physics.guess["taken"])
    assert _all(widget, "physSecond") and not _all(widget, "physMissed") and not _overflowing(_page(widget))
    physics.accept()
    _wait(physics)
    assert _height(physics) == pytest.approx(9.8 * 1.2**2 / 2)
    assert physics.second.view["state"] == "read"           # el aviso sigue junto al resultado


def test_it_agrees_and_does_not_make_the_answer_wait(opened):
    gate = threading.Event()
    _w, physics = opened(Reader(gate=gate))
    physics.do("say|" + READ)
    _wait(physics)
    assert _height(physics) == pytest.approx(7.056) and physics.second.view["state"] == "comparing"
    gate.set()
    assert "7,056 m" in _until(physics, "same")["text"]
    physics.choose("oscilador_amortiguado")                       # otro problema: lo que dijo era del anterior
    assert physics.second.view["state"] == ""


def test_it_disagrees_and_its_reading_can_be_seen(opened):
    widget, physics = opened(Reader(asked="Velocidad final"))
    physics.do("say|" + READ)
    assert "velocidad final = 11,76 m/s" in _until(physics, "other")["text"]
    _wait(physics)
    assert _height(physics) == pytest.approx(7.056)              # no la cambia sola
    QTest.qWait(80)
    _click(widget, _all(widget, "physSecondShow")[0])
    assert physics.guess["found"] and physics.guess["typed"] == READ
    physics.accept()
    _wait(physics)
    assert physics.found.entry["pide"] == "velocidad_final_m_s"


def test_only_the_last_statement_counts(opened):
    gate, reader = threading.Event(), Reader()
    reader.gate = gate
    _w, physics = opened(reader)
    physics.detect(UNREAD)
    physics.detect("Una cosa. ¿Qué es la inercia?")          # sin cantidades: no se le pregunta
    gate.set()
    QTest.qWait(300)
    assert physics.second.view["state"] == "" and not physics.guess["found"]
    physics.detect(UNREAD)
    physics.detect(READ)
    assert _until(physics, "same") and "gato" in reader.seen[-1]


@pytest.mark.parametrize("reader", [None, Reader(ready="")])
def test_without_a_model_the_screen_says_nothing_about_it(opened, reader):
    widget, physics = opened(reader)
    physics.detect(UNREAD)
    _until(physics, "")
    QTest.qWait(50)
    assert not _all(widget, "physSecond") and _all(widget, "physMissed")


def test_it_says_when_the_model_does_not_answer(opened):
    class Dead(Reader):
        def choose(self, *_):
            raise OSError("sin memoria")
    widget, physics = opened(Dead())
    physics.detect(UNREAD)
    assert "no ha contestado" in _until(physics, "failed")["text"]
    QTest.qWait(50)
    assert _all(widget, "physMissed")


def test_it_can_be_turned_off(opened, core):  # noqa: F811
    from academic_core.application.app_settings import AppSettings
    AppSettings(core.personal).set("ai_read", False)
    reader = Reader()
    _w, physics = opened(reader)
    physics.detect(UNREAD)
    QTest.qWait(100)
    assert physics.second.view["state"] == "" and reader.seen == []


class ToolChooser(Reader):
    def choose(self, system, message, schema):
        if "calculadora" in schema["properties"]:
            return {"calculadora": "zener"}
        return {"dato_1": "V_Z (tensión zéner)", "dato_2": "V_I (entrada)", "dato_3": "R_S (resistencia serie)", "dato_4": "R_L (carga)", "se_pide": "I_Z (zéner)"}


@pytest.mark.parametrize("w, h, mode", [(1440, 900, "light"), (390, 844, "dark")])
def test_a_circuit_only_the_model_understands_opens_its_calculator(core, screen, w, h, mode):  # noqa: F811
    core.statement_reader = ToolChooser()
    widget, nav = screen("home", w, h, mode=mode)
    nav.go("engineering/circuits")
    bench = widget.rootContext().contextProperty("bench")
    bench.interpret("Un cacharro de 6,2 V cuelga de 15 V con 220 Ω y tiene detrás 1 kΩ. ¿Cuánto se lleva?", "")
    for _ in range(1500):
        QTest.qWait(10)
        if not bench.second.view["waiting"]:
            break
    assert "I_Z = 33,8 mA" in bench.second.view["text"] and not _overflowing(_page(widget))
    bench.second.open()
    kit = widget.rootContext().contextProperty("kit")
    QTest.qWait(300)
    assert kit.tool == "zener" and nav.current != "engineering/circuits"
    bench.interpret("Una pila de 9 V con una resistencia de 100 Ω. ¿Qué corriente circula?", "")
    assert bench.second.view["text"] == ""                  # esto lo entiende la app
