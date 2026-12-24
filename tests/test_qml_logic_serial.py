# SPDX-License-Identifier: MIT
"""Leer un bus serie en «Cronogramas»: la lectura, los textos, los ejercicios y la tarjeta."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QPointF  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_sim import _wait  # noqa: E402
from test_qml_subjects import _click, _named, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.application import logic_waves as W  # noqa: E402
from academic_core.application import serial_bus as B  # noqa: E402
from academic_core.errors import ValidationError  # noqa: E402


# -- las cuentas
def test_samples_say_what_they_say():
    got = [B.read(W.capture(wave), given) for _n, wave, given in B.samples()]
    assert [r.text for r in got[:2]] == ["Hola, mundo", "OK ⏎"] and got[0].facts[1][1] == "9600 baudios" and got[1].facts[1][1] == "115200 baudios"
    assert [r[2][1] for r in got[2].rows] == ["9F", "00", "00", "00"] and [r[2][4] for r in got[2].rows] == ["00", "20", "40", "15"]
    assert [r[2][1:3] for r in got[3].rows] == [("Escribir en", "0x68"), ("Va", "3B"), ("Leer de", "0x68"), ("Llega", "0A"), ("Llega", "F4")]
    assert "nadie contesta" in got[4].rows[0][2][-1] and not got[4].rows[0][3]
    assert all(not r.wrong and not r.notes for r in got)


def test_which_wire_is_which():
    usual = B.USUAL
    assert B.guess(["D0", "uart_tx"], usual) == {"line": "uart_tx"}
    assert B.guess(["SDA", "SCL"], usual | {"proto": "i2c"}) == {"scl": "SCL", "sda": "SDA"}
    assert B.guess(["D0", "D1"], usual | {"proto": "i2c"}) == {"scl": "D0", "sda": "D1"}
    assert B.guess(["cs_n", "top.miso", "mosi", "sclk"], usual | {"proto": "spi"}) == {"cs": "cs_n", "miso": "top.miso", "mosi": "mosi", "clk": "sclk"}
    assert B.guess(["cs", "miso", "mosi", "clk"], usual | {"proto": "spi", "cs": B.NONE})["cs"] == ""


def test_what_cannot_be_read_is_said():
    one = W.capture(B.samples()[0][1])
    assert "dos señales" in B.read(one, {"proto": "i2c"}).wrong and "baudios" in B.read(one, {"proto": "uart", "bauds": "rápido"}).wrong
    two = W.capture(B.samples()[3][1])
    assert "a la vez" in B.read(two, {"proto": "i2c", "scl": "SCL", "sda": "SCL"}).wrong
    swapped = B.read(two, {"proto": "i2c", "scl": "SDA", "sda": "SCL"})
    assert swapped.notes                                    # algo dice: no se lee como si nada
    half = B.read(one, {"proto": "uart", "bauds": "19200"})
    assert int(half.facts[-1][1]) > 0 or half.notes


@pytest.mark.parametrize("kind", [k for k, _t in B.TASKS])
def test_tasks_agree_with_the_reader(kind):
    for seed in range(40):
        t = B.task(kind, seed)
        assert B.judge(t.answer, t)[0]
        r = B.read(W.capture(t.wave), t.given)
        cols = r.rows[0][2]
        assert {"uart": cols[1], "spi": cols[1], "i2c": f"{cols[2][2:]} {'R' if 'Leer' in cols[1] else 'W'}", "rate": r.facts[1][1].split()[0] if len(r.facts) > 1 else ""}[kind] == t.answer


def test_the_usual_mistakes():
    t = next(t for t in (B.task("uart", s) for s in range(50)) if t.answer != f"{int(f'{int(t.answer, 16):08b}'[::-1], 2):02X}")
    assert "al revés" in B.judge(f"{int(f'{int(t.answer, 16):08b}'[::-1], 2):02X}", t)[1]
    t = B.task("i2c", 3)
    where, way = t.answer.split()
    assert "7 primeros" in B.judge(f"{(int(where, 16) << 1) | (way == 'R'):X} {way}", t)[1]
    assert "octavo" in B.judge(f"{where} {'W' if way == 'R' else 'R'}", t)[1]
    for text in ("", "3C", "hola"):
        with pytest.raises(ValidationError):
            B.judge(text, t)


# -- la tarjeta
@pytest.fixture
def opened(screen):  # noqa: F811
    def make(width=1440, mode="light"):
        widget, nav = screen("home", width, 1700, mode=mode)
        nav.go("part:logic/waves")
        context = widget.rootContext().contextProperty
        QTest.qWait(80)
        _wait(context("logicwaves"))
        return widget, context("logicwaves"), context("logicserial")
    return make


def _settle(waves, b):
    _wait(waves)
    QTest.qWait(40)
    _wait(b)
    QTest.qWait(40)


def _read_rows(waves):
    return [r["name"] for r in waves.plot["rows"] if r["tone"] == "read"]


def test_example_row_and_drawing(opened):
    widget, waves, b = opened()
    _click(widget, _named(widget, "serialTry:0"))
    _settle(waves, b)
    assert b.view["text"] == "Hola, mundo" and _read_rows(waves) == ["Lee TX"] and len(b.view["rows"]) == 11
    b.look(2)
    a, z, *_ = b._found.rows[2]
    assert b.view["row"] == 2 and waves._marks == [a, z] and waves.plot["start"] < float(a) < float(z) < waves.plot["end"]
    b.put("bauds", "19200")
    _settle(waves, b)
    assert b.view["facts"][1]["value"] == "19200 baudios" and b.view["text"] != "Hola, mundo"
    b.put("bauds", "muy")
    _settle(waves, b)
    assert "baudios" in b.view["wrong"] and _read_rows(waves) == []
    b.turn(False)
    assert _read_rows(waves) == [] and not b.view["ready"]


def test_it_follows_the_waves(opened):
    _w, waves, b = opened()
    b.example(3)
    _settle(waves, b)
    assert len(b.view["rows"]) == 5
    waves.take(B.samples()[4][1], "otra")
    _settle(waves, b)
    assert len(b.view["rows"]) == 1
    waves.closeFile()                                       # vuelve el circuito: se lee eso
    _settle(waves, b)
    assert {w["id"] for w in b.ask["wires"]} == {"scl", "sda"} and b.ask["wires"][0]["options"][0]["id"] in waves.found.tracks


@pytest.mark.parametrize("kind", [k for k, _t in B.TASKS])
def test_practice_hides_the_answer(opened, kind):
    _w, waves, b = opened()
    b.practise(kind)
    _settle(waves, b)
    assert b.hand["text"] and not b.view["ready"] and b.view["hidden"] and _read_rows(waves) == []
    b.answer("??")
    assert b.hand["said"] and not b.hand["good"] and b.view["hidden"]
    b.answer(b._task.answer)
    assert b.hand["good"] and b.view["ready"] and _read_rows(waves)
    b.another()
    _settle(waves, b)
    assert b.view["hidden"] and b.hand["said"] == ""
    b.reveal()
    assert b.hand["steps"] and _read_rows(waves)
    waves.closeFile()
    _settle(waves, b)
    assert b.hand["text"] == ""                             # sin su onda, el ejercicio se quita


def test_a_vcd_from_disk(opened, tmp_path):
    _w, waves, b = opened()
    b.example(2)
    _settle(waves, b)
    before = b.view["rows"]
    path = tmp_path / "x.vcd"
    waves.saveTo(str(path), "vcd")
    waves.open(str(path))
    _settle(waves, b)
    assert waves.ask["file"] == "x.vcd" and waves.ask["unit"] == "" and b.view["rows"] == before
    path.write_text("$timescale 1 ns $end $enddefinitions $end\n#0\n", encoding="utf-8")
    waves.open(str(path))
    assert "ninguna señal" in waves.ask["error"]


@pytest.mark.parametrize("width", [1440, 800, 390])
def test_nothing_overflows(opened, width):
    widget, waves, b = opened(width, "dark" if width == 390 else "light")
    for i in (0, 2, 3):
        b.example(i)
        _settle(waves, b)
        assert _overflowing(_page(widget)) == []
        card = _named(widget, "logicSerial")
        right = card.mapToScene(QPointF(card.width(), 0)).x()
        for name in ("serialOn", "sim:waveUnit"):
            item = _named(widget, name)
            assert item.mapToScene(QPointF(item.implicitWidth() if name == "serialOn" else item.width(), 0)).x() <= right, name


def test_to_a_document(opened):
    from academic_core.ui.qml_notes_clocks import SOURCES
    _w, waves, b = opened()
    for i in range(5):
        b.example(i)
        _settle(waves, b)
        note = SOURCES["logicserial"](b, [])
        assert note.tables[0].rows and note.pictures and dict(note.data)["Bus"] in ("UART", "SPI", "I²C")
    b.practise("uart")
    _settle(waves, b)
    assert SOURCES["logicserial"](b, []) is None            # daría la respuesta
