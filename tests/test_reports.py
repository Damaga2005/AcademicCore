# SPDX-License-Identifier: MIT
"""UI-15, sin interfaz: enunciado, diseños, montaje del informe y lo que se guarda.

Los enunciados son inventados: comprueban las reglas del lector en estos casos, no que acierte con cualquiera.
"""

from __future__ import annotations

import csv
import json
from datetime import date

import pytest
from test_projects import TODAY, V1, _circuit, _file, app, pid  # noqa: F401 - fixtures

from academic_core.application.forms import FormError
from academic_core.application.report_html import render
from academic_core.domain import reports as R
from academic_core.domain import statement as S

NUMBERED = """Pràctica 2 - Filtre
1. Estudi previ
1.1 Calculeu la freqüència de tall del filtre amb R1 = 10 kΩ i C1 = 100 nF.
1.2 Dibuixeu el diagrama de Bode teòric.
2. Treball al laboratori
2.1 Mesureu el guany i recolliu-lo en una taula.
Lliurament
Cal lliurar un únic PDF de màxim 8 pàgines amb el nom P2_GrupXX_Cognom1_Cognom2.pdf a Atenea abans del 14 de desembre.
L'informe ha d'incloure:
- la bibliografia consultada
"""
LABELLED = """Práctica 1. Caracterización de un sensor
Cuestiones previas (antes de la sesión 1)
C1) Busque en internet el datasheet del LM35 y anote su sensibilidad.
C2) Calcule la tensión de salida a 25 °C. Use la ecuación (3).
Parte experimental. Sesión 1 (60 minutos)
P1.1) Con el multímetro y la fuente de alimentación, mida la tensión de salida y rellene la tabla.
f (Hz) V (mV)
10
100
1000
P1.2) Grafique V en función de f. Utilice los datos de P1.1.
P1.3) Haga una foto del montaje.
Importante: riesgo de quemar el componente si se invierte la alimentación.
Más información en https://example.org/lm35
"""


@pytest.fixture
def rep(app, pid):  # noqa: F811
    return app.reports.get(pid, TODAY)


def _texts(blocks):
    return ["".join(t for t, _s in b.runs) for b in blocks if b.kind in ("h", "p")]


# -- enunciado ------------------------------------------------------------------------------------
def test_numbered_statement():
    q = S.read(NUMBERED)
    assert q.mode == "numeros" and [i.number for i in q.items] == ["1", "1.1", "1.2", "2", "2.1"]
    assert (q.max_pages, q.format, q.where, q.file) == (8, "PDF", "Atenea", "P2_GrupXX_Cognom1_Cognom2.pdf")
    assert q.due == "14 de desembre" and q.include == ["la bibliografia consultada"]
    kinds = {i.number: i.kinds for i in q.items}
    assert "calculo" in kinds["1.1"] and "figura" in kinds["1.2"] and {"tabla", "medida"} <= set(kinds["2.1"])


def test_labelled_statement():
    q = S.read(LABELLED)
    assert q.mode == "etiquetas"
    by = {i.number: i for i in q.items}
    assert {"C1", "C2", "P1.1", "P1.2", "P1.3"} <= set(by)
    assert "datasheet" in by["C1"].kinds and "foto" in by["P1.3"].kinds and "figura" in by["P1.2"].kinds
    assert by["P1.2"].refs == ["P1.1"] and by["C2"].equations == ["3"]
    assert ["LM35", "datasheet"] in q.material and q.urls == ["https://example.org/lm35"] and q.warnings
    assert S.Reading.from_dict(json.loads(json.dumps(__import__("dataclasses").asdict(q)))) == q


def test_a_question_that_opens_a_page_is_not_lost():
    reading = S.read("1) Calcula la potència del senyal.\f2) Troba la convolució de x i h.")
    assert [i.number for i in reading.items] == ["1", "2"] and reading.pages == 2


@pytest.mark.parametrize("text", ["", "Hola. Esto es un texto sin apartados.", "10 kΩ\n3.3 V\n", "\f\f"])
def test_text_without_items_gives_none(text):
    assert S.read(text).items == []


# -- diseños --------------------------------------------------------------------------------------------
def test_designs_are_complete_and_survive_json():
    for d in R.DESIGNS.values():
        assert R.clean_style(d.style) == (d.style, []) and set(d.style) == set(R.BASE)
        name, lang, style, bad = R.read_design(R.design_json(d.name, d.lang, d.style))
        assert (name, lang, style, bad) == (d.name, d.lang, d.style, [])


@pytest.mark.parametrize("key,value", [("hcol", "red;}body{display:none"), ("size", 400), ("font", "Comic"), ("lh", "x"),
                                       ("size", float("nan")), ("just", "sí"), ("nada", 1)])
def test_bad_style_values(key, value):
    with pytest.raises(ValueError):
        R.style_value(key, value)
    style, bad = R.clean_style({**R.BASE, key: value})
    assert style == R.BASE and bad == ([key] if key in R.BASE else [])  # las claves de más se ignoran


@pytest.mark.parametrize("text", ["", "[]", "{", "{}", '{"style": 3}'])
def test_not_a_design(text):
    with pytest.raises(ValueError):
        R.read_design(text)


def test_own_designs(app, pid, rep, tmp_path):  # noqa: F811
    s = app.reports
    s.set_style(rep, size=17)
    assert s.changed_style(rep)
    mine = s.save_design(rep, " El de  Mesures ")
    assert not s.changed_style(rep) and s.designs()[mine].name == "El de Mesures"
    for bad in ("", "El de mesures", "Lliurament"):
        with pytest.raises(FormError):
            s.save_design(rep, bad)
    s.export_design(rep, tmp_path / "d.json")
    assert s.import_design(rep, tmp_path / "d.json") == []
    assert s.designs()[rep.design].name == "El de Mesures (2)" and rep.style["size"] == 17
    s.delete_design(rep.design)
    assert rep.style["size"] == 17 and s.changed_style(rep)
    with pytest.raises(FormError):
        s.use_design(rep, "nada")
    with pytest.raises(FormError):
        s.import_design(rep, _file(tmp_path, "x.json", b"\xff\xfe"))


# -- informe ----------------------------------------------------------------------------------------------
def test_default_report_comes_from_the_project(app, pid, rep):  # noqa: F811
    assert rep.meta["title"] == "Práctica 2" and rep.meta["sub"] == "Filtro" and "Circuitos" in rep.meta["top"]
    assert [s.kind for s in rep.sections] == ["cus", "ob", "bib"] and rep.circuit == []
    _circuit(app)
    app.projects.link_lab(pid, "circuits", "lab")
    again = app.reports.get(pid, TODAY)
    assert again.circuit == ["circuits", "lab", "rc"] and "eng" in [s.kind for s in again.sections]


def test_save_and_read_back(app, pid, rep):  # noqa: F811
    rep.sections[0].parts[0].text = "Hola"
    app.reports.set_statement(rep, "pegado", LABELLED)
    app.reports.build_from_statement(pid, rep)
    app.reports.save(pid, rep)
    assert app.reports.get(pid, TODAY).to_json() == rep.to_json()
    app.projects.delete(pid)
    assert app.projects.repo.report(pid) in (None, "", {})


def test_numbers_order_and_hidden_sections(app, pid, rep):  # noqa: F811
    s = app.reports
    rep.sections[0].parts[0].text = "Uno.\n\nDos **negrita**."
    at = s.add_section(rep)
    s.add_part(pid, rep, at, "h2")
    rep.sections[at].parts[-1].text = "Detalle"
    blocks, toc = s.document(pid, rep)
    assert [e.text for e in toc][:3] == ["1. Objectiu", "2. Secció nova", "2.1 Detalle"]
    assert ("negrita", "b") in [r for b in blocks if b.kind == "p" for r in b.runs]
    rep.sections[0].on = False
    assert s.document(pid, rep)[1][0].text == "1. Secció nova"
    assert s.move(rep.sections, 0, -1) == 0 and s.move(rep.sections, 0, 1) == 1
    s.set_lang(rep, "es")
    assert {"Objetivo", "Sección nueva"} <= {x.title for x in rep.sections}
    with pytest.raises(FormError):
        s.add_section(rep, "bib")
    for kind in ("fig", "code"):
        with pytest.raises(FormError):
            s.add_part(pid, rep, 0, kind)


def test_engine_section_has_the_numbers_of_the_circuit(app, pid):  # noqa: F811
    _circuit(app, netlist="V1 in 0 5V\nR1 in out 10kohm\nR2 out 0 10kohm\n")
    app.projects.link_lab(pid, "circuits", "lab")
    rep = app.reports.get(pid, TODAY)
    blocks, _toc = app.reports.document(pid, rep)
    table = [["".join(t for t, _s in c) for c in r] for b in blocks if b.kind == "table" for r in b.rows]
    assert ["R", "10", "kΩ", "2", "R1, R2"] in table
    assert any(r[0] == "V(out)" and r[1].split() == ["5/2≈2.5", "V"] for r in table)  # divisor: 5 V · 10k/(10k + 10k)
    assert any(b.image == "circuit" for b in blocks if b.kind == "figure")
    rep.circuit = ["circuits", "lab", "otro"]  # ya no está: ni sección ni fallo
    assert not any(b.kind == "table" for b in app.reports.document(pid, rep)[0])


def test_build_from_numbered_statement(app, pid, rep):  # noqa: F811
    s = app.reports
    s.set_statement(rep, "pegado", NUMBERED)
    assert {state for _i, state, _w in s.coverage(pid, rep)} == {"part", "none"}
    sections, parts, checks = s.build_from_statement(pid, rep)
    assert (sections, parts) == (2, 3) and checks == len(app.projects.details(pid).checklist) > 0
    assert s.build_from_statement(pid, rep) == (0, 0, 0)  # no repite
    toc = [e.text for e in s.document(pid, rep)[1]]
    assert "1. Estudi previ" in toc and "Objectiu" in toc  # como el enunciado; las demás, sin número
    answer = next(p for x in rep.sections for p in x.parts if p.ask.startswith("Calculeu"))
    answer.text = "La freqüència de tall és 1/(2πRC) i surt de les dades."
    states = {i.number: (state, why) for i, state, why in s.coverage(pid, rep)}
    assert states["1.1"][0] == "ok" and states["1"] == ("part", "1 de 2 subapartados")
    assert "una figura" in states["1.2"][1] and "tabla" in states["2.1"][1]
    rep.sections = [x for x in rep.sections if x.origin != "1"]
    assert {i.number: st for i, st, _w in s.coverage(pid, rep)}["1.1"] == "bad"
    assert s.file_name(pid, rep) == "P2_GrupXX_Cognom1_Cognom2.pdf"
    rep.meta.update(authors="Júlia Roca, Marc Vila", group="7")
    assert "Roca_Vila" in s.file_name(pid, rep)
    s.drop_statement(rep)
    assert rep.statement is None and any(x.origin == "2" for x in rep.sections)


def test_refuses_a_text_without_items(app, pid, rep, tmp_path):  # noqa: F811
    with pytest.raises(FormError):
        app.reports.set_statement(rep, "pegado", "nada")
    assert rep.statement is None
    with pytest.raises(FormError):
        app.reports.add_statement(pid, rep, _file(tmp_path, "e.docx"))
    with pytest.raises(FormError):
        app.reports.add_statement(pid, rep, _file(tmp_path, "e.pdf", b"%PDF-1.4 roto"))


def test_labelled_tables_tasks_and_dates(app, pid, rep, tmp_path):  # noqa: F811
    s = app.reports
    q = s.set_statement(rep, "pegado", LABELLED)
    s.build_from_statement(pid, rep)
    needs = [(p.kind, p.need) for x in rep.sections for p in x.parts if p.origin.startswith("P1") and p.kind != "h2"]
    assert needs == [("tbl", ""), ("fig", "gráfica"), ("fig", "foto")]
    tasks = app.projects.tasks(pid)
    assert {t.title for t in tasks} == {"Estudio previo C1–C2", "Hacer foto del montaje (P1.3)"}
    session = s.sessions(q)[0]
    s.set_session(pid, rep, session, "14/12/2026", TODAY)
    days = {t.title[:5]: t.day for t in app.projects.tasks(pid)}
    assert days == {"Estud": date(2026, 12, 13), "Hacer": date(2026, 12, 14)}
    app.projects.delete_task(tasks[0].id)
    s.set_session(pid, rep, session, "", TODAY)
    left = app.projects.tasks(pid)
    assert len(left) == 1 and left[0].day is None  # la borrada no vuelve
    table = s.tables(rep)[0]
    table.cells["0,1"] = "-3,5"
    table.rows[1] = "=1+1"
    s.save_measures(rep, tmp_path / "m.csv")
    rows = list(csv.reader((tmp_path / "m.csv").open(encoding="utf-8-sig", newline=""), delimiter=";"))
    assert rows[2][1] == "-3,5" and not rows[3][0].startswith("=")  # no se ejecuta como fórmula


def test_use_file(app, pid, rep, tmp_path):  # noqa: F811
    s = app.reports
    code = app.projects.add_file(pid, _file(tmp_path, "a.py", b"print(1)\n"))
    s.use_file(pid, rep, code)
    assert any(b.kind == "code" and "print(1)" in "".join(t for t, _s in b.runs) for b in s.document(pid, rep)[0])
    with pytest.raises(FormError):
        s.use_file(pid, rep, app.projects.add_file(pid, _file(tmp_path, "n.docx", b"PK")))


def test_export_and_import_keep_the_report(app, pid, rep, tmp_path):  # noqa: F811
    s = app.reports
    for n in range(3):
        app.projects.add_file(pid, _file(tmp_path, f"x{n}.py", b"x = %d\n" % n))
    app.projects.delete_file(pid, app.projects.files(pid)[0].id)  # que los números no coincidan
    used = app.projects.files(pid)[0]
    s.use_file(pid, rep, used.id)
    s.set_statement(rep, "pegado", LABELLED)
    s.build_from_statement(pid, rep)
    s.save(pid, rep)
    snap = json.loads(json.dumps(app.projects.snapshot(pid)))
    app.projects.add_file(pid, _file(tmp_path, "z.py", b"z"))
    app.projects.restore_snapshot(pid, snap)
    back = s.get(pid, TODAY)
    part = next(p for x in back.sections for p in x.parts if p.kind == "code")
    now = {f.id: f.name for f in app.projects.files(pid)}
    assert now.get(part.file) == used.name
    assert {row[0] for row in back.statement.tasks.values()} == {t.id for t in app.projects.tasks(pid)}


def test_netlist_and_materials(app, pid):  # noqa: F811
    _circuit(app, netlist=V1)
    circuit = ("circuits", "lab", "rc")
    for variant in ("ngspice", "ltspice", "pspice"):
        text, warnings = app.reports.netlist(circuit, variant)
        assert "R1 in out" in text and warnings == []
    assert {r.tipo: r.cantidad for r in app.reports.materials(circuit)} == {"R": 1, "C": 1, "V": 1}


# -- HTML ------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("design", list(R.DESIGNS))
def test_html_has_everything_and_escapes(app, pid, rep, design):  # noqa: F811
    s = app.reports
    s.use_design(rep, design)
    rep.meta["title"] = "<script>alert(1)</script>"
    rep.sections[0].parts[0].text = "a < b & <img src=x onerror=alert(1)>"
    rep.sections[0].parts.append(R.Part("tbl", "t", caption="Cap", head=[["f", "Hz"], ["V", ""]], rows=["10"],
                                        cells={"0,1": "<b>3</b>"}))
    s.set_statement(rep, "pegado", NUMBERED)
    s.build_from_statement(pid, rep)
    blocks, toc = s.document(pid, rep)
    html = render(rep, blocks, toc, lambda ref: "", "<t>")
    assert "<script" not in html and "<img" not in html and "&lt;b&gt;3" in html and "<title>&lt;t&gt;" in html
    for e in toc:
        assert f'href="#{e.anchor}"' in html and f'id="{e.anchor}"' in html
