# SPDX-License-Identifier: MIT
"""«Al documento» en Averías, los cables que se tocan, lo que tarda el logigrama y «Desde una foto»."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtGui import QImage  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_logic_photo import _blank, _have, _open  # noqa: E402
from test_qml_notes import _nothing_odd, _shell, _wait  # noqa: E402
from test_qml_subjects import _named, core, screen  # noqa: E402, F401 - fixtures

from academic_core.application import lab_note  # noqa: E402
from academic_core.application import logic_faults as F  # noqa: E402


def test_faults_and_bridges(qapp):
    _widget, sources, [faults, bridges] = _shell("logicfaults", "logicbridges")
    faults.start()
    bridges.start()
    for i in range(len(F.EXAMPLES)):
        faults.example(i)
        _wait(faults)
        _wait(bridges)
        note = sources["logicfaults"](faults, [])
        assert [t.title for t in note.tables] == ["Pruebas que bastan", "Una a una"] and len(note.results) == 3
        _nothing_odd(note)
        if bridges.view["ready"]:
            for which in ("missed", "hidden", "seen"):
                bridges.show(which)
                _nothing_odd(sources["logicbridges"](bridges, []))
    assert bridges.view["ready"] or bridges.view["wrong"]
    faults.write("F = (")
    _wait(faults)
    assert sources["logicfaults"](faults, []) is None


def test_the_hidden_fault_is_not_given_away(qapp):
    _widget, sources, [b] = _shell("logicfaults")
    b.start()
    _wait(b)
    b.hide()
    b.add(b._found.circuit.bits(b._found.tests[0]))
    note = sources["logicfaults"](b, [])
    assert note.tables[-1].title == "Lo medido" and not any(t.startswith("Era ") for t in note.remarks)
    b.tell()
    assert f"Era {b._secret}." in sources["logicfaults"](b, []).remarks


def test_the_delay(qapp):
    _widget, sources, [draw, delay] = _shell("logicdraw", "logicdelay")
    assert sources["logicdelay"](delay, []) is None         # sin abrir
    draw.write("F = A·B + C'")
    delay.show(True)
    delay.put(delay.view["kinds"][0]["id"], False, "3")
    note = sources["logicdelay"](delay, [])
    assert note.tables[0].rows[0][0] == "F" and any(v.startswith("3") for _k, v in note.data)
    _nothing_odd(note)
    delay.put(delay.view["kinds"][0]["id"], False, "mucho")
    assert sources["logicdelay"](delay, []) is None


def test_a_photo(screen, tmp_path):  # noqa: F811
    from academic_core.ui.qml_notes_faults import SOURCES
    widget, b = _open(screen)
    note = SOURCES["logicphoto"]
    assert note(b, []) is None
    b.open(_blank(tmp_path, w=2400, h=400))
    assert note(b, []) is None                              # abierta, sin leer
    _have(b, "expresion", "F = A·B + C")
    got = note(b, [])
    assert ("Lo leído, ya corregido", b.view["text"]) in got.listings and "Una duda." in got.remarks
    assert QImage.fromData(got.pictures[0].png).width() == 1600
    b.compare("F = C + B·A")
    assert [good for good, _t in note(b, []).checks] == [True]
    _have(b, "tabla", grid=(("A", "F"), ("0", "1"), ("1", "0")))
    got = note(b, [])
    assert got.tables[0].heads == ("A", "F") and got.tables[0].rows == (("0", "1"), ("1", "0"))
    assert lab_note.blocks(got, lambda _png: "cas:" + "0" * 64)
    _named(widget, "note:logicphoto")
