# SPDX-License-Identifier: MIT
"""La tabla «teoría – simulación – medida» del informe, sin interfaz."""

from __future__ import annotations

from datetime import datetime

import pytest
from test_projects import TODAY, _file, app, pid  # noqa: F401 - fixtures

from academic_core.application import circuit_breadboard as B
from academic_core.application import circuit_instruments as I
from academic_core.application import circuit_notebook as N
from academic_core.application import circuit_simulate as S
from academic_core.application import compare_table as C
from academic_core.application.forms import FormError
from academic_core.domain.reports import Part

DIV = "V1 a 0 12\nR1 a b 10k\nR2 b 0 5k"
NOW = datetime(2026, 12, 24, 10, 30)
HOW = {"tool": "meter", "mode": "vdc", "red": "b", "black": "0", "part": ""}


def _session():
    s = B.Setup()
    es = N.write_down([], [I.measure(DIV, s, "vdc", "b")], DIV, s, HOW, NOW)
    es = N.write_down(es, [I.measure(DIV, s, "vdc", "a")], DIV, s, {**HOW, "red": "a"}, NOW)
    N.set_mine(es[0], "3,9 V")
    return es


# Esperado: cuenta a mano, (medida − referencia)/|referencia|
@pytest.mark.parametrize("measured, theory, simulated, want", [
    ("3,9 V", "4 V", "3,99 V", "−2,50 %"), ("3,9", "4 V", "", "−2,50 %"), ("3900 mV", "4 V", "", "−2,50 %"), ("780", "800 µA", "", "−2,50 %"), ("0,78 mA", "800 µA", "", "−2,50 %"),
    ("780u", "800 µA", "", "−2,50 %"), ("−9,6", "−9,6 mW", "", "0 %"), ("4.4 V", "", "4 V", "+10,0 %"), ("2,2 kohm", "2 kΩ", "", "+10,0 %"), ("55 %", "50 %", "", "+10,0 %"),
    ("3 mA", "4 V", "", ""), ("3", "0 V", "", ""), ("hola", "4 V", "", ""), ("", "4 V", "", ""), ("4", "", "", ""), ("-3 dB", "−3,01 dB", "", ""), ("4", "sin lectura", "", "")])
def test_the_difference(measured, theory, simulated, want):
    assert C.difference(measured, theory, simulated) == want


def test_a_session_gives_the_three_columns_and_nothing_is_made_up():
    part = Part("tbl", "x")
    assert C.fill(part, C.of_session(_session()), "es") == (2, 0)
    assert [h[0] for h in part.head] == ["Magnitud", "Teoría", "Simulación", "Medida", "Diferencia"] and len(part.rows) == 2
    assert part.cells["0,1"] == "4 V" and part.cells["0,3"] == "3,9 V" and part.cells["0,4"] == "−2,50 %"
    assert part.cells["1,2"] and "1,3" not in part.cells and "1,4" not in part.cells     # esa no la midió


def test_a_repeated_measurement_counts_once_with_the_last_value():
    es = _session()
    es = N.write_down(es, [I.measure(DIV, B.Setup(), "vdc", "b")], DIV, B.Setup(), HOW, NOW)
    N.set_mine(es[-1], "4,1")
    found = C.of_session(es)
    assert len(found) == 2 and next(r for r in found if r.name == es[0].title).measured == "4,1 V"


def test_bringing_again_updates_and_keeps_what_was_typed():
    part, found = Part("tbl", "x"), C.of_session(_session())
    C.fill(part, found, "es")
    part.cells["1,3"] = "11,9"
    C.again(part)
    kept = dict(part.cells)
    assert C.fill(part, found, "es") == (0, 2) and part.cells == kept and part.cells["1,4"].startswith("−0,8")
    del part.cells["1,3"]
    C.again(part)
    assert "1,4" not in part.cells


@pytest.mark.parametrize("kind, name, value", [("op", "V(b)", "4 V"), ("op", "I(R1)", "800 µA"), ("tr", "V(b) · Máximo", "4 V"), ("ac", "V(b) · máximo", "−9,54 dB"), ("dc", "", "")])
def test_what_each_simulation_gives(kind, name, value):
    run = S.simulate(DIV, kind, ["V(b)"], {})
    assert not run.error
    found = {r.name: r for r in C.of_run(kind, run.data)}
    assert not any(r.theory or r.measured for r in found.values())
    assert found[name].simulated == value if name else not found


def test_from_a_file_of_the_project(app, pid, tmp_path):  # noqa: F811
    app.projects.add_file(pid, _file(tmp_path, "lab.json", N.dumps("Divisor", DIV, B.Setup(), _session()).encode()))
    app.projects.add_file(pid, _file(tmp_path, "otro.json", b'{"a": 1}'))
    app.projects.add_file(pid, _file(tmp_path, "roto.json", f'{{"format": "{N.FORMAT}", "entries": 3}}'.encode()))
    good, broken = sorted(app.reports.lab_files(pid), key=lambda f: f.name)
    rows = app.reports.lab_rows(pid, good.id)
    with pytest.raises(FormError, match="roto.json"):
        app.reports.lab_rows(pid, broken.id)
    r = app.reports.get(pid, TODAY)
    at = app.reports.add_section(r)
    assert app.reports.compare(r, at, "", rows) == (2, 0)
    part = r.sections[at].parts[-1]
    assert app.reports.compare(r, at, part.id, rows) == (0, 2) and r.sections[at].parts[-1] is part
    app.reports.save(pid, r)
    again = app.reports.get(pid, TODAY).sections[at].parts[-1]
    assert again == part
    table = next(b for b in app.reports.document(pid, r)[0] if b.kind == "table")
    assert len(table.head) == 5 and all(len(x) == 5 for x in table.rows)
    with pytest.raises(FormError):
        app.reports.compare(r, at, "", [])
    part.head.pop()
    with pytest.raises(FormError, match="columnas"):
        app.reports.compare(r, at, part.id, rows)
