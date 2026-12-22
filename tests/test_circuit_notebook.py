# SPDX-License-Identifier: MIT
"""El registro del Laboratorio virtual y sus ficheros."""

from __future__ import annotations

import json
from datetime import datetime

import pytest

from academic_core.application import circuit_breadboard as B
from academic_core.application import circuit_instruments as I
from academic_core.application import circuit_notebook as N
from academic_core.application.circuit_files import circuit_of

DIV = "V1 a 0 12\nR1 a b 10k\nR2 b 0 5k"
NOW = datetime(2026, 5, 4, 10, 30)
HOW = {"tool": "meter", "mode": "vdc", "red": "b", "black": "0", "part": ""}


@pytest.fixture
def entries():
    s = B.Setup()
    es = N.write_down([], [I.measure(DIV, s, "vdc", "b")], DIV, s, HOW, NOW)
    return N.write_down(es, I.note_scope(DIV, s, "a", "b"), DIV, s, {"tool": "scope", "one": "a", "two": "b", "probe": "x10"}, NOW)


def test_a_session_comes_back_the_same_and_still_measures_the_same(entries):
    N.set_mine(entries[0], "3,98 V")
    name, text, setup, got, note = N.loads(N.dumps("Divisor", DIV, B.Setup(), entries))
    assert (name, text, setup, got, note) == ("Divisor", DIV, B.Setup(), entries, "") and [e.n for e in got] == [1, 2, 3] and N.check(got) == []


def test_a_tampered_reading_is_found(entries):
    d = json.loads(N.dumps("x", DIV, B.Setup(), entries))
    d["entries"][0] |= {"value": 5.0, "shown": "5,000 V"}
    bad = N.check(N.loads(json.dumps(d))[3])
    assert len(bad) == 1 and "n.º 1" in bad[0] and "5,000 V" in bad[0]


@pytest.mark.parametrize("change", [
    {"entries": 3}, {"circuit": None}, {"setup": []}, {"circuit": "R1 a"}, {"entries": [{}]}, {"entries": ["x"]}, {"format": "otra/1"}])
def test_a_broken_file_is_refused(entries, change):
    d = json.loads(N.dumps("x", DIV, B.Setup(), entries)) | change
    with pytest.raises(ValueError):
        N.loads(json.dumps(d))


@pytest.mark.parametrize("change", [{"value": True}, {"value": "4"}, {"how": {"tool": "martillo"}}, {"when": "ayer"}, {"mine": "hola"}, {"zzz": 1}, {"n": "1"}])
def test_a_broken_entry_is_refused(entries, change):
    d = json.loads(N.dumps("x", DIV, B.Setup(), entries))
    d["entries"][0] |= change
    with pytest.raises((ValueError, TypeError)):
        N.loads(json.dumps(d))


def test_not_json():
    with pytest.raises(ValueError, match="no es una sesión"):
        N.loads("hola")


def test_a_session_of_the_old_lab_brings_its_circuit():
    from academic_core.application.lab_service import LabService
    lab = LabService()
    name, text, _s, got, note = N.loads(lab.save_text(lab.create_session("viejo", circuit_of(DIV))))
    assert name == "viejo" and got == [] and "laboratorio anterior" in note
    assert I.measure(text, B.Setup(parts=0, load=False), "vdc", "b").value == pytest.approx(4)


def test_my_own_reading_is_compared_with_the_paper(entries):
    N.set_mine(entries[0], "4,2 V")
    row = N.rows(entries)[0]
    assert row["mine"] == "4,2 V" and row["mineOff"] == "+5,00 %"
    with pytest.raises(ValueError):
        N.set_mine(entries[0], "mucho")
    N.set_mine(entries[0], "")
    assert N.rows(entries)[0]["mine"] == ""


def test_the_table_opens_in_a_spreadsheet_and_a_note_is_never_a_formula(entries):
    entries[0].note = "=HYPERLINK(1)"
    lines = N.to_csv(entries).splitlines()
    assert lines[0].startswith("\ufeffn;fecha;medida") and lines[1].endswith("'=HYPERLINK(1)") and ";4,1" in lines[1] and len(lines) == 4


def test_errors_are_not_written_down_and_the_register_has_a_limit(entries):
    assert N.write_down(entries, [I.Reading(error="no")], DIV, B.Setup(), HOW, NOW) == entries
    with pytest.raises(ValueError, match="guarda la sesión"):
        N.write_down([entries[0]] * N.MOST, [I.Reading("a", "V", "1", 1.0)], DIV, B.Setup(), HOW, NOW)
