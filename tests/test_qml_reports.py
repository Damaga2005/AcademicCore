# SPDX-License-Identifier: MIT
"""UI-15: páginas, puente y pantallas de Informes y exportación."""

from __future__ import annotations

import csv
import io

import pytest

pytest.importorskip("PySide6")

from pypdf import PdfReader  # noqa: E402
from PySide6.QtCore import QObject, QPointF, QSize  # noqa: E402
from PySide6.QtGui import QImage  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QFileDialog  # noqa: E402
from test_projects import TODAY, V1, _circuit, _file  # noqa: E402
from test_qml_projects import _full, _png, pid  # noqa: E402, F401 - fixture
from test_qml_subjects import (  # noqa: E402, F401 - fixtures
    _click, _items, _named, _overflowing, _page, core, screen,
)
from test_reports import LABELLED, NUMBERED  # noqa: E402

from academic_core.domain import reports as R  # noqa: E402
from academic_core.ui import qml_nav  # noqa: E402
from academic_core.ui.qml_reports import MODES, ReportPictures, ReportsBridge  # noqa: E402
from academic_core.ui.report_pages import Pages  # noqa: E402

LONG = "Una frase bastante larga para que ocupe más de un renglón en la hoja del informe. " * 12


@pytest.fixture
def bridge(qapp, core, pid):  # noqa: F811
    nav = qml_nav.Nav(core=core)
    nav.openProject(pid)
    b = ReportsBridge(nav)
    b.told = []
    b.said.connect(b.told.append)
    b.load()
    return b


def _pages(app, pid, rep):  # noqa: F811
    return Pages(rep, *app.reports.document(pid, rep), lambda ref: QImage())


def _pdf(pages):
    return [p.extract_text() for p in PdfReader(io.BytesIO(pages.pdf("Título"))).pages]


# -- páginas ------------------------------------------------------------------------------------------
@pytest.mark.parametrize("design", list(R.DESIGNS))
def test_pdf_has_the_whole_report(qapp, core, pid, design):  # noqa: F811
    s = core.reports
    rep = s.get(pid, TODAY)
    s.use_design(rep, design)
    part = rep.sections[0].parts
    part[0].text = "\n\n".join(f"Párrafo{n} {LONG}" for n in range(12))
    part.append(R.Part("tbl", "t", caption="Medidas", head=[["f", "Hz"], ["V", "mV"]], rows=[f"r{n}" for n in range(90)]))
    pages = _pages(core, pid, rep)
    text = _pdf(pages)
    assert len(text) == len(pages.pages) >= 5
    whole = "\n".join(text)
    assert all(f"Párrafo{n}" in whole for n in range(12)) and all(f"r{n}" in whole for n in range(90))
    assert sum("mV" in t for t in text) >= 2  # la cabecera de la tabla se repite al partirse
    page = PdfReader(io.BytesIO(pages.pdf("x"))).pages[0].mediabox
    assert abs(page.width - 595) < 2 and abs(page.height - 842) < 2  # A4


def test_long_code_keeps_every_line(qapp, core, pid, tmp_path):  # noqa: F811
    s = core.reports
    rep = s.get(pid, TODAY)
    code = "\n".join(f"linea_{n} = {n}" for n in range(200))
    s.use_file(pid, rep, core.projects.add_file(pid, _file(tmp_path, "a.py", code.encode())))
    text = "\n".join(_pdf(_pages(core, pid, rep)))
    assert all(f"linea_{n}" in text for n in range(200))


def test_the_index_numbers_are_the_pages(qapp, core, pid):  # noqa: F811
    s = core.reports
    rep = s.get(pid, TODAY)
    rep.sections[0].parts[0].text = "\n\n".join([LONG] * 14)
    at = s.add_section(rep)
    rep.sections[at].title = "Tercera parte"
    pages = _pages(core, pid, rep)
    text = [" ".join(t.split()) for t in _pdf(pages)]
    index = next(t for t in text if t.startswith("Índex"))
    where = next(n for n, t in enumerate(text) if t != index and "Tercera parte" in t)
    assert where > 2 and f"Tercera parte {pages.pages[where].number} " in index


# -- puente ----------------------------------------------------------------------------------------------
def test_without_projects(qapp, core):  # noqa: F811
    b = ReportsBridge(qml_nav.Nav(core=core))
    b.load()
    assert not b.ready and b.pageCount == 0 and b.sections == [] and b.statement == {} and b.netlist["text"] == ""
    assert ReportsBridge(qml_nav.Nav()).projects == []


def test_typing_is_saved_and_repaginated(bridge, core, pid):  # noqa: F811
    first, rev = bridge.sections[0], bridge.rev
    bridge.openSection(first["id"])
    part = bridge.sections[0]["parts"][0]
    bridge.typePart(first["id"], part["id"], "text", "Escrito")
    assert bridge.rev == rev  # aún no
    QTest.qWait(450)
    assert bridge.rev > rev and core.reports.get(pid, TODAY).sections[0].parts[0].text == "Escrito"
    bridge.typeMeta("title", "Otro")
    bridge.setKind(1)  # al cambiar de pestaña no se pierde
    assert core.reports.get(pid, TODAY).meta["title"] == "Otro"


def test_a_failure_leaves_the_report_as_it_was(bridge, core, pid):  # noqa: F811
    first = bridge.sections[0]["id"]
    bridge.addPart(first, "fig")
    assert "Sube primero una imagen" in bridge.told[-1]
    bridge.setStyle("size", 999)
    assert bridge.style["size"] == R.DESIGNS["lliurament"].style["size"]
    assert not bridge.saveDesign("") and bridge.formError


def test_statement_through_the_bridge(bridge, core, pid):  # noqa: F811
    assert not bridge.pasteStatement("nada") and "No he encontrado" in bridge.told[-1]
    assert bridge.pasteStatement(NUMBERED) and "2" not in bridge.asked[0]["mark"]
    assert bridge.statement["total"] == 3 and bridge.statement["done"] == 0 and bridge.session == {}
    bridge.buildFromStatement()
    assert "Añadidas 2 secciones y 3 subapartados" in bridge.told[-1]
    pills = {p["text"].split()[0]: p for p in bridge.statement["pills"]}
    assert pills[str(bridge.pageCount)]["tone"] == "ok"
    bridge.openOrigin("2.1")
    assert next(s for s in bridge.sections if s["open"])["name"] == "Treball al laboratori"
    item = bridge.asked[1]["id"]
    bridge.link(item, bridge.sections[0]["id"] + "|")
    assert bridge.asked[1]["section"] == bridge.sections[0]["id"]


def test_session_and_table_cells(bridge, core, pid):  # noqa: F811
    bridge.pasteStatement(LABELLED)
    bridge.buildFromStatement()
    s = bridge.session
    assert [r["time"] for r in s["plan"]] == ["antes", "60 min"] and s["total"].startswith("En el laboratorio: 60 min")
    bridge.setSession(s["days"][0]["name"], "31/02/2027")
    assert bridge.session["days"][0]["day"] == "" and bridge.told[-1]
    bridge.setSession(s["days"][0]["name"], "14/12/2026")
    assert bridge.session["days"][0]["day"] == "14/12/2026" and all(t["dated"] for t in bridge.session["tasks"])
    bridge.haveMaterial("LM35", True)
    assert next(m for m in bridge.session["material"] if m["name"] == "LM35")["on"]
    bridge.openOrigin("P1.1")
    section = next(x for x in bridge.sections if x["open"])
    table = next(p for p in section["parts"] if p["kind"] == "tbl")
    bridge.typeCell(section["id"], table["id"], 0, 1, "7")
    bridge.growTable(section["id"], table["id"], True)
    bridge.shrinkTable(section["id"], table["id"], False)  # con dos columnas no deja
    again = next(p for x in bridge.sections if x["open"] for p in x["parts"] if p["kind"] == "tbl")
    assert again["cells"] == {"0,1": "7"} and len(again["rows"]) == len(table["rows"]) + 1
    assert len(again["head"]) == len(table["head"])


def test_files_are_written(bridge, core, pid, tmp_path, monkeypatch):  # noqa: F811
    _circuit(core, netlist=V1)
    core.projects.link_lab(pid, "circuits", "lab")
    bridge.load()
    if not any(s["kind"] == "eng" for s in bridge.sections):
        bridge.addSection("eng")
    bridge.chooseEngine(0)
    names = iter(("i.pdf", "i.html", "d.json", "n.cir", "m.csv"))
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (str(tmp_path / next(names)), ""))
    bridge.savePdf()
    bridge.saveHtml()
    bridge.exportDesign()
    bridge.setKind(2)
    bridge.saveNetlist(False)
    bridge.saveNetlist(True)
    assert len(bridge.told) == 5 and all(t.startswith("Guardado") for t in bridge.told), bridge.told
    assert (tmp_path / "i.pdf").read_bytes().startswith(b"%PDF")
    assert "data:image/png;base64," in (tmp_path / "i.html").read_text(encoding="utf-8")
    assert "R1 in out" in (tmp_path / "n.cir").read_text()
    assert len(list(csv.reader((tmp_path / "m.csv").open(encoding="utf-8-sig")))) == 4
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (str(tmp_path), ""))
    bridge.setKind(0)
    bridge.savePdf()
    assert "No se pudo guardar" in bridge.told[-1]


def test_circuit_picture_is_on_white_in_dark_theme(qapp, core, pid):  # noqa: F811
    _circuit(core)
    core.projects.link_lab(pid, "circuits", "lab")
    nav = qml_nav.Nav(core=core)
    nav.openProject(pid)
    widget = qml_nav.create_shell(nav, mode="dark")
    b = widget.rootContext().contextProperty("report")
    b.load()
    image = b._picture("circuit")
    assert image.pixelColor(1, 1).lightness() > 240 and image.width() < 1600  # claro y recortado


@pytest.mark.parametrize("mode", list(MODES))
def test_every_step_mode_gives_steps_or_says_why(bridge, core, pid, mode):  # noqa: F811
    _circuit(core, netlist=V1)
    core.projects.link_lab(pid, "circuits", "lab")
    bridge.load()
    bridge.setKind(1)
    bridge.chooseMode(mode)
    assert bridge.steps["count"] == len(bridge.frames) > 0 or bridge.steps["error"]
    assert "Traceback" not in bridge.steps["error"]


def test_export_steps(bridge, core, pid, tmp_path):  # noqa: F811
    _circuit(core, netlist=V1)
    core.projects.link_lab(pid, "circuits", "lab")
    bridge.load()
    bridge.setKind(1)
    asked = []
    bridge.overwrite.connect(asked.append)
    bridge.save_steps(str(tmp_path / "x.svg"), False)
    count = bridge.steps["count"]
    assert count > 1 and len(list(tmp_path.glob("x_*.svg"))) == count and not asked
    bridge.save_steps(str(tmp_path / "x.svg"), False)
    assert asked
    bridge.confirmOverwrite()
    assert bridge.told[-1].startswith(f"Guardados {count}")
    bridge.save_steps(str(tmp_path / "x.pdf"), True)
    bridge.save_steps(str(tmp_path / "x.gif"), True)
    assert len(PdfReader(tmp_path / "x.pdf").pages) == count and (tmp_path / "x.gif").read_bytes()[:3] == b"GIF"
    if bridge.steps["ffmpeg"]:
        bridge.save_steps(str(tmp_path / "x.mp4"), True)
        assert (tmp_path / "x.mp4").read_bytes()[4:8] == b"ftyp", bridge.told[-1]


def test_pictures(bridge, core, pid):  # noqa: F811
    p, size = ReportPictures(bridge), QSize()
    assert p.requestImage("page/0/1", size, QSize(300, -1)).width() == 300 and size.width() == 300
    for bad in ("page/99/1", "step/5/0", "file/77/0"):
        assert p.requestImage(bad, size, QSize(300, -1)).width() == 1


@pytest.mark.parametrize("make", ["informe", "documento"])
def test_a_failure_while_painting_closes_the_painter(qapp, core, pid, monkeypatch, make):  # noqa: F811
    """Un pintor abierto sobre una imagen que desaparece cierra el programa de golpe."""
    from academic_core.documents import ast as A
    from academic_core.ui.document_pages import DocumentPages
    pages = _pages(core, pid, core.reports.get(pid, TODAY)) if make == "informe" else DocumentPages(A.Document(children=(A.paragraph([A.text("hola")]),)), lambda ref: None)
    painters = []

    def broken(painter, _n):
        painters.append(painter)
        raise ValueError("a medias")
    monkeypatch.setattr(pages, "paint", broken)
    for work in (lambda: pages.image(0, 200), lambda: pages.pdf("x") if make == "informe" else pages.pdf()):
        with pytest.raises(ValueError, match="a medias"):
            work()
    assert len(painters) == 2 and not any(p.isActive() for p in painters)


def test_use_file_from_the_project(bridge, core, pid, tmp_path):  # noqa: F811
    assert bridge.useFile(core.projects.add_file(pid, _png(tmp_path))) and "«Objectiu»" in bridge.told[-1]
    assert [p.kind for p in core.reports.get(pid, TODAY).sections[0].parts] == ["p", "fig"]
    assert not bridge.useFile(core.projects.add_file(pid, _file(tmp_path, "n.docx", b"PK")))


# -- pantallas --------------------------------------------------------------------------------------------------
def _open(screen, core, pid, width=1440, **theme):  # noqa: F811
    s, nav = screen("projects", width, **theme)
    nav.openProject(pid)
    nav.go("reports")
    QTest.qWait(250)
    return s, s.rootContext().contextProperty("report")


def _reach(s, item):
    """Lo sube a la vista en la columna de los mandos."""
    column = _named(s, "controls")
    column.setProperty("contentY", max(0, item.mapToItem(column.property("contentItem"), QPointF(0, 0)).y() - 100))
    QTest.qWait(50)
    return item


@pytest.mark.parametrize("width,theme", [(1440, {}), (800, {"mode": "dark"}), (480, {"contrast": "high"}), (390, {})])
@pytest.mark.parametrize("statement", [NUMBERED, LABELLED], ids=("numeros", "etiquetas"))
def test_nothing_overflows(screen, core, pid, tmp_path, width, theme, statement):  # noqa: F811
    _full(core, pid, tmp_path)
    s, r = _open(screen, core, pid, width, **theme)
    assert not _overflowing(_page(s))
    r.pasteStatement(statement)
    r.buildFromStatement()
    for card in ("styleCard", "metaCard"):
        _named(s, card).setProperty("open", True)
    for part in (x for x in _items(_page(s)) if x.property("open") is False and x.property("count") is not None):
        part.setProperty("open", True)
    for kind in ("fig", "code", "tbl"):
        r.addPart(r.sections[0]["id"], kind)
    for item in r.sections:
        if not item["open"]:
            r.openSection(item["id"])
        QTest.qWait(60)
        assert not _overflowing(_page(s)), item["name"]
    for kind in (1, 2):
        r.setKind(kind)
        for fmt in (0, 2) if kind == 1 else ():
            r.setStep("format", fmt)
        QTest.qWait(120)
        assert not _overflowing(_page(s)), kind


def test_first_page_is_shown_and_controls_work(screen, core, pid):  # noqa: F811
    s, r = _open(screen, core, pid)
    sheets = _named(s, "sheets")
    assert sheets.property("contentY") <= 0 and sheets.property("count") == r.pageCount
    _click(s, _reach(s, _named(s, "option_cover")))
    assert r.options["cover"] is False
    _click(s, _reach(s, _named(s, "addSection")))
    title = _named(s, "sectionTitle")
    QTest.qWait(100)
    assert r.sections[1]["open"] and title.isVisible()
    _click(s, _named(s, "backToProject"))
    assert r.nav.current == "projects/summary"


def test_typing_keeps_the_focus(screen, core, pid):  # noqa: F811
    s, r = _open(screen, core, pid)
    _named(s, "metaCard").setProperty("open", True)
    QTest.qWait(100)
    field = next(i for i in _items(_named(s, "meta_title")) if i.metaObject().indexOfProperty("cursorPosition") >= 0)
    field.forceActiveFocus()
    field.setProperty("text", "")
    for part in ("Filtro", " nuevo"):
        QTest.keyClicks(s, part)
        QTest.qWait(450)
    assert field.hasActiveFocus() and field.property("text") == "Filtro nuevo"
    assert core.reports.get(pid, TODAY).meta["title"] == "Filtro nuevo"


def test_table_editor_writes_names_units_and_cells(screen, core, pid):  # noqa: F811
    s, r = _open(screen, core, pid)
    r.pasteStatement(LABELLED)
    r.buildFromStatement()
    r.openOrigin("P1.1")
    QTest.qWait(100)
    heads = [i.property("value") for i in _items(_page(s)) if i.objectName() == "head"]
    assert heads == ["f", "V", "Hz", "mV"]

    def write(name, index, text):
        field = _reach(s, [i for i in _items(_page(s)) if i.objectName() == name][index])
        inner = next(i for i in _items(field) if i.metaObject().indexOfProperty("cursorPosition") >= 0)
        inner.forceActiveFocus()
        inner.setProperty("text", "")
        QTest.keyClicks(s, text)
        QTest.qWait(400)
    write("head", 3, "V")
    write("cell", 3, "2")
    table = core.reports.tables(core.reports.get(pid, TODAY))[0]
    assert table.head == [["f", "Hz"], ["V", "V"]] and table.cells == {"1,1": "2"}


def test_paste_a_statement(screen, core, pid):  # noqa: F811
    s, r = _open(screen, core, pid)
    _click(s, _named(s, "paste"))
    inner = next(i for i in _items(_named(s, "pasted")) if i.metaObject().indexOfProperty("cursorPosition") >= 0)
    inner.setProperty("text", NUMBERED)
    _click(s, _reach(s, _named(s, "readPasted")))
    assert r.statement["total"] == 3 and _named(s, "covered").property("text") == "0 de 3 puntos"


def test_step_fields_recompute(screen, core, pid):  # noqa: F811
    _circuit(core, netlist=V1)
    core.projects.link_lab(pid, "circuits", "lab")
    s, r = _open(screen, core, pid)
    r.setKind(1)
    r.chooseMode("fasores")
    QTest.qWait(100)
    before = r.steps["count"]
    field = _reach(s, _named(s, "param"))
    inner = next(i for i in _items(field) if i.metaObject().indexOfProperty("cursorPosition") >= 0)
    inner.forceActiveFocus()
    inner.setProperty("text", "")
    QTest.keyClicks(s, "nada\r")
    QTest.qWait(100)
    assert before and r.steps["count"] == 0 and r.steps["error"]
    assert _named(s, "stepsError").isVisible()


def test_changing_an_edited_design_asks_first(screen, core, pid):  # noqa: F811
    s, r = _open(screen, core, pid)
    r.setStyle("size", 17)
    _click(s, _reach(s, [i for i in _items(_page(s)) if i.objectName() == "design"][1]))
    dialog = s.rootObject().findChild(object, "changeDesign")
    assert dialog.property("visible") and r.style["size"] == 17
    dialog.accept()
    assert not r.design["changed"] and r.design["name"] == "Memòria"


def test_empty_screens(screen, core):  # noqa: F811
    s, _nav = screen("reports")
    assert _named(s, "noProjects").isVisible()


def test_project_without_circuits(screen, core, pid):  # noqa: F811
    s, r = _open(screen, core, pid)
    for kind in (1, 2):
        r.setKind(kind)
        QTest.qWait(100)
        assert _named(s, "noCircuit").isVisible()


def test_equation_opens_the_statement_page(screen, core, pid, tmp_path):  # noqa: F811
    s, r = _open(screen, core, pid)
    r.pasteStatement(LABELLED)
    said = []
    r.said.connect(said.append)
    r.openEquation("99")
    assert "No sé" in said[-1]
    got = []
    r.nav.fileRequested.connect(lambda *a: got.append(a))
    st = r._report.statement
    st.file = core.projects.add_file(pid, _file(tmp_path, "e.pdf", _pages(core, pid, r._report).pdf("e")))
    st.reading.equations = {"3": 2}
    r.refresh = lambda: None
    r._files = core.projects.files(pid)
    core.reports.save(pid, r._report)
    r.openEquation("3")
    QTest.qWait(200)
    assert got == [(st.file, 1)] and r.nav.current == "projects/files"
    preview = s.rootObject().findChild(object, "filePreview")
    assert preview.property("visible") and preview.property("page") == 1


@pytest.mark.parametrize("width, theme", [(1440, {}), (480, {"mode": "dark"}), (390, {})])
def test_theory_simulation_and_measurement(screen, core, pid, width, theme):  # noqa: F811
    from test_compare_table import _session
    s, r = _open(screen, core, pid, width, **theme)
    section = r.sections[0]["id"]
    if not r.sections[0]["open"]:
        r.openSection(section)
    QTest.qWait(80)
    button = _named(s, "addCompare")
    r.lab._entries = []
    button.clicked.emit()
    dialog = button.findChild(QObject, "compareDialog")
    assert dialog.property("opened") or dialog.property("visible")
    assert dialog.property("none") and r.compareFrom == []
    dialog.close()
    r.lab._entries = _session()
    button.clicked.emit()
    QTest.qWait(150)
    assert [o["id"] for o in r.compareFrom] == ["lab"] and not dialog.property("none") and _overflowing(_page(s)) == []
    names = [x["name"] for x in r.compareFrom[0]["rows"]]
    dialog.setProperty("off", names[1:])
    dialog.metaObject().invokeMethod(dialog, "submit")
    QTest.qWait(150)
    part = r.sections[0]["parts"][-1]
    assert part["rows"] == names[:1] and part["cells"]["0,3"] == "3,9 V" and part["cells"]["0,4"] == "−2,50 %" and part["compare"]
    cell = next(i for i in _items(_page(s)) if i.objectName() == "cell" and i.property("value") == "3,9 V")
    entry = next(i for i in _items(cell) if i.metaObject().indexOfProperty("cursorPosition") >= 0)
    entry.forceActiveFocus()
    entry.setProperty("text", "")
    QTest.keyClicks(s, "4,2")
    QTest.qWait(80)
    assert entry.hasActiveFocus() and entry.property("text") == "4,2" and r.sections[0]["parts"][-1]["cells"]["0,4"] == "+5,00 %"
    assert any(i.objectName() == "cell" and i.property("value") == "+5,00 %" for i in _items(_page(s)))
    more = _named(s, "moreCompare")
    more.clicked.emit()
    QTest.qWait(100)
    assert r.compare(section, more.property("part"), "lab", names) and r.sections[0]["parts"][-1]["rows"] == names
    assert not r.compare(section, more.property("part"), "lab", []) and r.formError
