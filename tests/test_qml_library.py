# SPDX-License-Identifier: MIT
"""UI-5: puente y pantallas de la Biblioteca, con archivos importados de verdad."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QMetaObject, QPoint, QPointF, QSize, Qt, QThreadPool, QUrl  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_library import CALC, exam, filled, folder, pdf  # noqa: E402, F401 - fixtures
from test_qml_subjects import (  # noqa: E402, F401 - fixtures
    SID, _click, _fill, _items, _named, _overflowing, _page, _top, core, screen,
)

from academic_core.domain import library as L  # noqa: E402
from academic_core.ui import qml_library, qml_nav  # noqa: E402
from academic_core.ui.qml_library import LibraryBridge, LibraryPictures, clock, marked  # noqa: E402

LONG = "Un_nombre_de_archivo_larguísimo_sin_un_solo_espacio_que_no_cabe_en_ninguna_columna_estrecha_ni_de_lejos y luego más palabras"
HERE = f"library:{SID}"


def _wait():
    for _ in range(3):
        QThreadPool.globalInstance().waitForDone(20000)
        QTest.qWait(40)


def _questions(core, f):
    ids = [core.svc.create_topic(SID, f"{n:02d}", t, "").stable_id for n, t in enumerate(("Tiempo", "Fourier"), 1)]
    core.library.set_questions(SID, f.resource_id, [
        L.Question("1", "Potencia", Decimal(6), ids[0], 1, "signals", "32 W"),
        L.Question("2", "Convolución", Decimal(4), ids[1], 1, "", "Es la salida del sistema")])


@pytest.fixture
def shelf(qapp, core, filled):  # noqa: F811
    nav = qml_nav.Nav(core=core)
    b = LibraryBridge(nav)
    b.load()
    b.heard = []
    b.said.connect(b.heard.append)
    return b


@pytest.fixture
def inside(shelf):
    shelf.nav.go(HERE)
    return shelf


def _cards(b):
    return [c for g in b.groups for c in g["cards"]]


# -- navegación ------------------------------------------------------------------------------------
def test_sections_and_crumbs(shelf):
    nav = shelf.nav
    nav.go("learn/library")
    rows = {s["label"]: s for s in nav.sections}
    assert list(rows) == ["Todas", "Favoritos", "Càlcul", "Senyals i Sistemes", *(y["name"] for y in shelf.years), "Documentos"]
    assert rows["Todas"]["active"] and rows["Senyals i Sistemes"]["count"] == str(len(shelf._mine() or [f for f in shelf._files if f.subject_id == SID]))
    nav.go(rows["Senyals i Sistemes"]["id"])
    assert [c["text"] for c in nav.crumbs] == ["Biblioteca", "Senyals i Sistemes"]
    assert [s["label"] for s in nav.sections if s["active"]] == ["Senyals i Sistemes"]
    nav.go(rows["1.º curso"]["id"])
    assert nav.crumbs[-1]["text"] == nav.title == "1.º curso" and nav.shelfYear == 1
    assert [s["label"] for s in nav.sections if s["active"]] == ["1.º curso"]
    said = []
    nav.message.connect(said.append)
    nav.go("library:subject:no-existe")
    assert said and nav.current == "library/year"


# -- portada y cursos ---------------------------------------------------------------------------------
def test_counts_come_from_the_files(shelf, core):
    files = core.library.files()
    for card in shelf.studying:
        for n, tab in zip(card["counts"], (L.EXAMS, L.NOTES, L.PROBLEMS, L.LABS)):
            assert n["n"] == sum(f.tab == tab and f.subject_id == card["id"] for f in files)
    assert sum(int(y["note"].split(" · ")[1].split()[0]) for y in shelf.years) == len(files)
    shelf.nav.go("year:1")
    rows = [r for g in shelf.yearGroups for r in g["rows"]]
    assert {r["name"] for r in rows} == {s.name for s in core.academic.all_subjects() if s.course == 1}


# -- asignatura ----------------------------------------------------------------------------------------
def test_the_exam_and_its_filters(inside, core):
    card = _cards(inside)[0]
    assert card["title"] == "Final" and {"text": "solución", "tone": "ok"} in card["tags"]
    assert inside.tabs[0]["id"] == L.EXAMS and inside.subject["name"] == "Senyals i Sistemes"
    for name, wrong in (("exam", "parcial"), ("year", "1999-00"), ("term", "P")):
        inside.setFilter(name, wrong)
        assert _cards(inside) == [] and inside.filters["any"]
        inside.clearFilters()
        assert _cards(inside)
    core.library.change(SID, card["id"], old=True)
    inside.refresh()
    inside.setFilter("current", True)
    assert _cards(inside) == []


def test_pick_rename_favourite_and_edit(inside, core):
    rid = _cards(inside)[0]["id"]
    inside.pick(rid)
    assert inside.detail["form"]["year"] == "2024-25" and {"name": "Mi intento", "value": "sin hacer"} in inside.detail["facts"]
    assert not inside.rename("  ") and inside.heard
    assert inside.rename("El final difícil") and inside.detail["name"] == "El final difícil"
    inside.favourite(SID, rid)
    assert [c["id"] for c in inside.saved] == [rid] and inside.nav.sections[1]["count"] == "1"
    form = inside.detail["form"]
    assert not inside.edit({**form, "year": "24"}) and inside.formError
    assert inside.edit({**form, "exam": "reav", "year": "2023-24", "source": "Wuolah", "old": True})
    m = core.library.file(SID, rid).meta
    assert (m.exam, m.year, m.source, m.old) == ("reav", "2023-24", "Wuolah", True)
    assert inside.edit({**inside.detail["form"], "category": "laboratorios", "practice": "4"})
    f = core.library.file(SID, rid)
    assert inside.tab == L.LABS == f.tab and (f.meta.practice, f.meta.exam, f.meta.year) == (4, "", "")
    assert [g["title"] for g in inside.groups] == ["Práctica 4"]
    assert not inside.edit({**inside.detail["form"], "practice": "cuatro"})
    assert not inside.edit({**inside.detail["form"], "subject": CALC}) and "desenlaza su solución" in inside.formError
    core.library.link_solution(SID, rid, "", L.OFFICIAL)
    assert inside.edit({**inside.detail["form"], "subject": CALC}) and rid in {f.resource_id for f in core.library.files(CALC)}
    assert inside.detail == {}


def test_topics_group_the_notes(inside, core, tmp_path, monkeypatch):
    core.svc.create_topic(SID, "01", "Tiempo", "")
    core.svc.create_topic(SID, "02", "Fourier", "")
    f = tmp_path / "apunts_solts.txt"
    f.write_text("hola")
    inside.propose([f])
    _wait()
    inside.take()
    _wait()
    inside.setTab(L.NOTES)
    assert [(g["title"], g["count"], g["addable"]) for g in inside.groups] == [("Tiempo", 0, True), ("Fourier", 0, True), ("Sin tema", 1, False)]
    more = tmp_path / "examen.txt"
    more.write_text("otro")
    monkeypatch.setattr(qml_library.QFileDialog, "getOpenFileNames", lambda *a: ([str(more)], ""))
    inside.chooseForTopic(2)
    _wait()
    assert inside.proposals[0]["category"] == "apuntes" and "tema 2" in inside.proposals[0]["note"]
    inside.take()
    _wait()
    assert [g["count"] for g in inside.groups] == [0, 1, 1]
    monkeypatch.setattr(qml_library.QFileDialog, "getOpenFileNames", lambda *a: ([], ""))
    inside.chooseForTopic(1)  # se arrepiente: no afecta a lo siguiente
    other = tmp_path / "apunts_c.txt"
    other.write_text("más")
    inside.propose([other])
    _wait()
    assert "tema" not in inside.proposals[0]["note"]


def test_remove(inside, core):
    inside.pick(_cards(inside)[0]["id"])
    solution = exam(core.library).meta.solution
    assert solution not in [c["id"] for c in _cards(inside)]
    inside.remove()  # la solución deja de estar tapada por su examen: no se pierde
    assert [f.resource_id for f in core.library.files(SID)] == [solution] and inside.detail == {}


# -- importar -----------------------------------------------------------------------------------------
def test_import_is_reviewed_first(qapp, core, folder, monkeypatch):  # noqa: F811
    b = LibraryBridge(qml_nav.Nav(core=core))
    b.load()
    said = []
    b.said.connect(said.append)
    monkeypatch.setattr(qml_library.QFileDialog, "getExistingDirectory", lambda *a: str(folder))
    b.chooseFolder()
    _wait()
    assert b.importing and core.library.files() == []  # aún no ha guardado nada
    rows = {r["name"]: r for r in b.proposals}
    assert rows["SiS_final_gen2025.pdf"]["subject"] == SID and rows["SiS_final_gen2025.pdf"]["level"] == "alta"
    assert rows["SiS_final_gen2025_sol.pdf"]["state"] == "emparejado" and rows["IMG_2031.jpg"]["state"] == "pendiente"
    photo = [r["name"] for r in b.proposals].index("IMG_2031.jpg")
    ready = b.ready
    b.setProposal(photo, "subject_id", CALC)
    assert b.ready == ready
    b.setProposal(photo, "category", "apuntes")
    assert b.ready == ready + 1 and b.proposals[photo]["level"] == "alta"
    b.chooseFolder()  # los que ya están en la lista no se repiten
    _wait()
    assert len(b.proposals) == len(rows)
    b.dropProposal([r["name"] for r in b.proposals].index("Calcul_problemes_tema2.pdf"))
    b.take()
    _wait()
    assert not b.importing and len(core.library.files()) == ready - 1 and "importados" in said[-1]
    b.chooseFolder()
    _wait()
    assert next(r for r in b.proposals if r["name"] == "SiS_final_gen2025.pdf")["state"].startswith("ya lo tienes")
    b.cancelImport()
    assert not b.importing


def test_a_file_that_looks_like_another_subjects_is_flagged(inside, tmp_path):
    f = tmp_path / "Calcul_final_gen2020.txt"
    f.write_text("x")
    inside.dropFiles([QUrl.fromLocalFile(str(f))])
    _wait()
    assert (inside.proposals[0]["subject"], inside.proposals[0]["level"]) == (SID, "media")


def _many(tmp_path, n=6):
    out = []
    for k in range(n):
        f = tmp_path / f"apunts_{k}.txt"
        f.write_text(f"texto {k}")
        out.append(f)
    return out


def test_many_files_can_be_stopped(inside, core, tmp_path, monkeypatch):
    """Lo que ya ha entrado se queda; lo demás sigue en la lista."""
    from academic_core.application import plazo
    monkeypatch.setattr(plazo, "MAX_OPERACION_S", 0.01)     # no cuenta: con muchos PDF se pasa del minuto
    seen, said, before = [], [], len(core.library.files())
    inside.stepChanged.connect(lambda: seen.append(inside.step))
    inside.said.connect(said.append)
    inside.propose(_many(tmp_path))
    inside.propose([tmp_path / "otro.txt"])
    assert said == ["Espera a que termine lo que está leyendo"]
    _wait()
    assert len(inside.proposals) == 6 and seen[0] == "Leyendo los archivos…" and seen[-1] == "Leyendo 6 de 6…"
    real = type(core.library)._take

    def two(self, p):
        if len(core.library.files()) == before + 1:
            inside.stop()
        return real(self, p)
    monkeypatch.setattr(type(core.library), "_take", two)
    inside.take()
    _wait()
    assert len(core.library.files()) == before + 2 and "4 sin importar" in said[-1]
    assert inside.importing and len(inside.proposals) == inside.ready == 4
    monkeypatch.setattr(type(core.library), "_take", real)
    inside.take()
    _wait()
    assert len(core.library.files()) == before + 6 and not inside.importing


def test_closing_while_it_reads(inside, core, tmp_path):
    inside.propose(_many(tmp_path))
    inside.cancelImport()
    _wait()
    assert not inside.importing and not inside.busy
    inside.propose(_many(tmp_path, 1))
    _wait()
    assert len(inside.proposals) == 1


# -- buscar ----------------------------------------------------------------------------------------------
def test_search(shelf):
    shelf.nav.go("learn/library")
    shelf.search("nyquist")
    hit = next(r for r in shelf.results if r["page"] == 2)
    assert "<b>Nyquist</b>" in hit["rich"] and "»" not in hit["text"] and hit["subjectName"] == "Senyals i Sistemes"
    shelf.nav.go(f"library:{CALC}")
    assert shelf.query == ""
    shelf.search("nyquist")
    assert shelf.results == []


def test_marks_do_not_let_html_through():
    assert marked("a »b« <img> & c") == "a <b>b</b> &lt;img&gt; &amp; c"


# -- visor ------------------------------------------------------------------------------------------------
def test_viewer_pages_and_reading_place(inside, core, qapp):
    f = exam(core.library)
    inside.open(SID, f.resource_id)
    v = inside.viewer
    assert len(v["document"]["pages"]) == 2 and v["side"] == "parts" and v["startPage"] == 1
    pictures = LibraryPictures(inside)
    address = v["document"]["pages"][0]["source"].removeprefix("image://library/")
    size = QSize()
    image = pictures.requestImage(address, size, QSize(400, 600))
    assert 1 < image.width() <= 400 and image.height() <= 600 and size == image.size()
    assert any(image.pixelColor(x, y).lightness() < 128 for x in range(0, image.width(), 2) for y in range(image.height() // 3))
    assert pictures.requestImage("no/1/0", size, QSize(10, 10)).width() == 1
    inside.seen(2)
    inside.close()
    assert inside.viewer == {}
    inside.open(SID, f.resource_id)
    assert inside.viewer["startPage"] == 2
    inside.open(SID, f.resource_id, 1)
    assert inside.viewer["startPage"] == 1


@pytest.mark.parametrize(("name", "raw", "what"), [
    ("nota.txt", b"hola <b>", "text"), ("roto.pdf", b"%PDF-1.4 roto", "note"), ("cosa.bin", b"\x00\x01", "note"), ("mala.png", b"\x89PNG\x00", "note")])
def test_viewer_of_other_files(inside, core, tmp_path, name, raw, what):
    (tmp_path / name).write_bytes(raw)
    p = core.library.propose([tmp_path / name], SID)[0]
    if p.error:
        pytest.fail(p.error)
    core.library.take([replace(p, guess=replace(p.guess, category="otros"))])
    inside.refresh()
    f = next(f for f in core.library.files(SID) if f.filename == name)
    inside.open(SID, f.resource_id)
    doc = inside.viewer["document"]
    assert doc[what] and doc["pages"] == [] and "parts" not in [s["id"] for s in inside.viewer["sides"]]


def test_solution_stays_covered_and_looking_is_recorded(inside, core):
    f = exam(core.library)
    _questions(core, f)
    inside.refresh()
    inside.open(SID, f.resource_id)
    first = inside.viewer["document"]["pages"][0]["source"]
    assert inside.viewer["solution"] and inside.viewer["shown"] == "file" and not inside.viewer["peeked"]
    inside.showDocument("solution")
    assert inside.viewer["document"]["pages"][0]["source"] != first
    inside.score("1", "5,5")
    inside.score("2", "x")
    assert inside.total == "—" and not inside.saveMark()
    inside.score("2", "2")
    assert inside.total == "7,5" and inside.saveMark()
    a = core.library.file(SID, f.resource_id).attempts[0]
    assert a.seen and a.total == Decimal("7.5") and a.minutes is None
    assert inside.viewer["attempts"][0]["mark"] == "7,5" and "solución a la vista" in inside.viewer["attempts"][0]["note"]
    inside.score("1", "9")
    assert not inside.saveMark()  # vale 6
    inside.removeAttempt(a.id)
    assert inside.viewer["attempts"] == []


def test_link_and_unlink_the_solution(inside, core):
    f = exam(core.library)
    sid = f.meta.solution
    inside.open(SID, f.resource_id)
    inside.linkSolution(sid, True)
    assert inside.viewer["mate"]
    inside.linkSolution("", False)
    assert not inside.viewer["solution"] and sid in [c["id"] for c in inside.viewer["candidates"]]
    inside.linkSolution(sid, False)
    assert inside.viewer["solution"] and not inside.viewer["mate"]


def test_mock_exam_counts_down_and_keeps_the_minutes(inside, core, monkeypatch):
    f = exam(core.library)
    _questions(core, f)
    inside.refresh()
    inside.open(SID, f.resource_id)
    now = datetime.now(timezone.utc)
    monkeypatch.setattr(LibraryBridge, "now", staticmethod(lambda: now))
    inside.showDocument("solution")
    inside.write("1", "32 W")
    inside.setMinutes(90)
    assert inside.remaining == ""
    inside.startMock()
    assert inside.viewer["running"] and inside.viewer["shown"] == "file" and not inside.viewer["peeked"]
    assert inside.questions[0]["answer"] == "" and inside.remaining == "1:30:00" == clock(5400)
    monkeypatch.setattr(LibraryBridge, "now", staticmethod(lambda: now + timedelta(minutes=61, seconds=1)))
    assert inside.remaining == "0:28:59"
    inside.endMock()
    assert inside.viewer["side"] == "mark"
    inside.score("1", "6")
    assert inside.saveMark() and not inside.viewer["running"]
    a = core.library.file(SID, f.resource_id).attempts[0]
    assert a.minutes == 61 and not a.seen
    inside.startMock()
    monkeypatch.setattr(LibraryBridge, "now", staticmethod(lambda: now + timedelta(hours=9)))
    assert inside.remaining == "Tiempo"


def test_questions_edit_and_check(inside, core):
    f = exam(core.library)
    inside.open(SID, f.resource_id)
    found = inside.readQuestions()
    assert found.count("\n") == 2 and inside.questions == []  # primero se enseña
    inside.keepQuestions()
    assert [q["number"] for q in inside.questions] == ["1", "2", "3"]
    form = {**inside.questions[0]["form"], "official": "32 W", "points": "2,5", "tool": "signals"}
    assert not inside.saveQuestion(0, {**form, "points": "mucho"}) and inside.formError
    assert not inside.saveQuestion(0, {**form, "number": "2"}) and inside.formError
    assert inside.saveQuestion(0, form)
    q = inside.questions[0]
    assert q["checkable"] and q["points"] == "2,5" and q["route"] == "engineering/signals"
    inside.write("1", "16 W")
    inside.check("1")
    assert inside.questions[0]["tone"] == "bad"
    book = core.error_notebook.all()
    assert [m.origin for m in book] == ["library"] and book[0].given == "16 W"
    inside.write("1", "32 W")
    inside.check("1")
    assert inside.questions[0]["tone"] == "ok"
    assert inside.saveQuestion(-1, {**form, "number": "4", "official": ""}) and len(inside.questions) == 4
    assert not inside.questions[3]["checkable"]
    inside.removeQuestion(3)
    assert len(inside.questions) == 3


def test_notes_and_errata(inside, core):
    f = exam(core.library)
    inside.open(SID, f.resource_id)
    inside.saveNotes("ojo con el signo")
    assert not inside.addErratum(" ") and inside.addErratum("2b mal")
    assert inside.viewer["notes"] == "ojo con el signo" and inside.viewer["errata"][0]["text"] == "2b mal"
    inside.removeErratum(0)
    assert inside.viewer["errata"] == []
    assert core.library.file(SID, f.resource_id).meta.notes == "ojo con el signo"


# -- preparar examen ----------------------------------------------------------------------------------------
def test_prepare(inside, core):
    f = exam(core.library)
    inside.setTab("prep")
    assert "next" not in inside.prep and inside.prep["total"] == 0
    _questions(core, f)
    core.calendar.create_task("Final", date.today() + timedelta(days=9), subject_id=SID, kind="examen_final")
    inside.refresh()
    p = inside.prep
    assert "en 9 días" in p["next"]["title"] and p["next"]["first"] == f.resource_id and p["next"]["done"] == "0 de 1 hechos"
    assert p["total"] == 1 and [t["times"] for t in p["topics"]] == [1, 1]
    assert p["topics"][0]["groups"][0]["exams"][0]["id"] == f.resource_id
    core.library.grade(SID, f.resource_id, {"1": Decimal(5)}, None, False)
    inside.refresh()
    assert inside.prep["next"]["done"] == "1 de 1 hechos" and inside.prep["next"]["first"] == ""


def test_a_failing_store_shows_an_error(qapp, core, monkeypatch):
    def broken(*_a):
        raise RuntimeError("base dañada")
    monkeypatch.setattr(core.library, "files", broken)
    nav = qml_nav.Nav()
    nav.core = core
    b = LibraryBridge(nav)
    b.load()
    assert b.errorMessage and b.saved == []


# -- pantalla -----------------------------------------------------------------------------------------------
def _all(widget, name):
    return [i for i in _items(widget.rootObject()) if i.objectName() == name and i.isVisible()]


def _popup(widget, name):
    from PySide6.QtCore import QObject
    return next(o for o in widget.rootObject().findChildren(QObject, name))


def _inner(widget, popup, name):
    return next(i for i in _items(_popup(widget, popup).property("contentItem").parentItem()) if i.objectName() == name and i.isVisible())


def _shelf(widget):
    return widget.rootContext().contextProperty("shelf")


def test_empty_screen(screen):  # noqa: F811
    widget, nav = screen("learn/library")
    assert len(_all(widget, "studying")) == 2 and not _all(widget, "noSubjects")
    nav.go("library/saved")
    QTest.qWait(60)
    assert _named(widget, "noSaved").isVisible()
    nav.go(HERE)
    QTest.qWait(60)
    assert _named(widget, "emptySubject").isVisible() and _all(widget, "libraryDrop")


def test_click_through(screen, core, filled):  # noqa: F811
    widget, nav = screen("learn/library")
    _click(widget, next(i for i in _all(widget, "studying") if i.property("text").startswith("Senyals")))
    assert nav.current == "library/subject"
    QTest.qWait(80)
    _click(widget, _all(widget, "libraryCard")[0])
    assert _named(widget, "panelTitle").property("text") == "Final · 2024-25"
    _click(widget, _named(widget, "favourite"))
    assert core.library.files(SID)[0].meta.favourite or exam(core.library).meta.favourite
    _click(widget, _named(widget, "rename"))
    _fill(widget, "newName", "Enero")
    QTest.keyClick(widget, Qt.Key_Return)
    QTest.qWait(60)
    assert exam(core.library).title == "Enero"
    _click(widget, _named(widget, "openFile"))
    QTest.qWait(300)
    assert _popup(widget, "libraryViewer").property("opened")
    QTest.keyClick(widget, Qt.Key_Escape)
    QTest.qWait(300)
    assert not _popup(widget, "libraryViewer").property("opened") and _shelf(widget).viewer == {}


def test_search_with_the_keyboard(screen, core, filled):  # noqa: F811
    widget, _nav = screen(HERE)
    _named(widget, "query").forceActiveFocus()
    QTest.keyClicks(widget, "nyquist")
    QTest.keyClick(widget, Qt.Key_Return)
    QTest.qWait(100)
    assert _all(widget, "hit") and not _all(widget, "libraryCard")
    _click(widget, _all(widget, "hit")[0])
    QTest.qWait(300)
    assert _shelf(widget).viewer["title"] == "Final 24-25"


def test_import_dialog(screen, core, folder):  # noqa: F811
    widget, _nav = screen("learn/library")
    _click(widget, _named(widget, "import"))
    QTest.qWait(300)
    form = _popup(widget, "importForm")
    assert form.property("opened")
    QTest.keyClick(widget, Qt.Key_Return)  # sin nada que importar no se cierra
    assert form.property("opened")
    b = _shelf(widget)
    b.propose(core.library.files_in(folder))
    _wait()
    assert form.property("title") == f"Importar · {len(b.proposals)} archivos" and form.property("saveText") == f"Importar {b.ready}"
    QMetaObject.invokeMethod(form, "submit")
    _wait()
    QTest.qWait(300)
    assert not form.property("opened") and len(core.library.files()) == 2  # la solución, dentro de su examen
    _click(widget, _named(widget, "import"))
    QTest.qWait(300)
    QTest.keyClick(widget, Qt.Key_Escape)
    QTest.qWait(300)
    assert not b.importing and not form.property("opened")


def test_order_with_keys_and_drag(screen, core, qapp, tmp_path):  # noqa: F811
    d = tmp_path / "orden"
    d.mkdir()
    for n in ("apunts_a", "apunts_b", "apunts_c"):
        (d / f"{n}.txt").write_text(n)
    core.library.take(core.library.propose(core.library.files_in(d), SID))
    widget, _nav = screen(HERE)

    def order():
        return [c["title"] for c in _cards(_shelf(widget))]
    assert order() == ["apunts_a", "apunts_b", "apunts_c"]
    _all(widget, "grip")[0].forceActiveFocus(Qt.TabFocusReason)
    QTest.keyClick(widget, Qt.Key_Down)
    QTest.qWait(80)
    assert order() == ["apunts_b", "apunts_a", "apunts_c"]
    QTest.keyClick(widget, Qt.Key_Down)  # el foco sigue con el archivo
    QTest.qWait(80)
    assert order() == ["apunts_b", "apunts_c", "apunts_a"]
    QTest.keyClick(widget, Qt.Key_Up)
    QTest.qWait(80)
    assert order() == ["apunts_b", "apunts_a", "apunts_c"]
    grips, cards = _all(widget, "grip"), _all(widget, "libraryCard")
    start = grips[2].mapToScene(QPointF(8, 13)).toPoint()
    end = cards[0].mapToScene(QPointF(cards[0].width() / 2, cards[0].height() / 2)).toPoint()
    QTest.mousePress(widget, Qt.LeftButton, Qt.NoModifier, start)
    for k in range(1, 11):
        QTest.mouseMove(widget, start + QPoint(round((end - start).x() * k / 10), round((end - start).y() * k / 10)))
        QTest.qWait(10)
    QTest.mouseRelease(widget, Qt.LeftButton, Qt.NoModifier, end)
    QTest.qWait(100)
    assert order() == ["apunts_c", "apunts_b", "apunts_a"]


def test_the_error_notebook_opens_the_exam(screen, core, filled):  # noqa: F811
    f = exam(core.library)
    _questions(core, f)
    core.library.answer(SID, f.resource_id, "1", "3 W")
    widget, nav = screen("errors")
    route = widget.rootContext().contextProperty("notebook").detail["route"]
    nav.go(route)
    QTest.qWait(400)
    assert nav.current == "library/subject" and _shelf(widget).viewer["id"] == f.resource_id
    assert _popup(widget, "libraryViewer").property("opened")


def _full(core, folder):  # noqa: F811
    """Todo lo que puede salir en la pantalla, con textos largos."""
    lib = core.library
    for n in ("apunts", "problemes", "practica 3", "llibre"):
        (folder / f"{n} {LONG}.txt").write_text(LONG)
    lib.take([replace(p, guess=replace(p.guess, subject_id=SID)) for p in lib.propose(lib.files_in(folder)) if p.guess.category])
    f = exam(lib)
    _questions(core, f)
    last = core.svc.create_topic(SID, "03", LONG, "").stable_id
    lib.set_questions(SID, f.resource_id, [*lib.file(SID, f.resource_id).questions,
                                           L.Question("10.b", LONG, Decimal("2.25"), last, 2, "measurement", LONG)])
    lib.change(SID, f.resource_id, favourite=True, source=LONG[:60], notes=LONG)
    lib.link_solution(SID, f.resource_id, f.meta.solution, L.MATE)
    lib.add_erratum(SID, f.resource_id, LONG)
    lib.grade(SID, f.resource_id, {"1": Decimal(5)}, 90, True)
    core.calendar.create_task(LONG[:80], date.today() + timedelta(days=9), subject_id=SID, kind="examen_final")
    return f


@pytest.mark.parametrize("theme", [{}, {"mode": "dark"}, {"mode": "dark", "contrast": "high"}], ids=["light", "dark", "contrast"])
@pytest.mark.parametrize("width", [1440, 1100, 800, 480, 390])
def test_nothing_overflows(screen, core, folder, width, theme):  # noqa: F811
    f = _full(core, folder)
    widget, nav = screen("learn/library", width, **theme)
    b = _shelf(widget)

    def look(where, root=None):
        QTest.qWait(30)
        assert not _overflowing(root or _page(widget)), (where, _overflowing(root or _page(widget)))
    look("portada")
    for place in ("library/saved", "year:2", HERE):
        nav.go(place)
        look(place)
    for tab in [t["id"] for t in b.tabs]:
        b.setTab(tab)
        b.pick(_cards(b)[0]["id"])
        look(tab)
    b.setTab("prep")
    look("prep")
    b.search("archivo")
    assert b.results
    look("buscar")
    b.search("")
    b.propose(core.library.files_in(folder))
    _wait()
    QTest.qWait(250)
    look("importar", _popup(widget, "importForm").property("contentItem"))
    b.cancelImport()
    QTest.qWait(250)
    b.open(SID, f.resource_id)
    QTest.qWait(250)
    viewer = _popup(widget, "libraryViewer")
    viewer.setProperty("panel", True)
    for side in [s["id"] for s in b.viewer["sides"]]:
        b.setSide(side)
        look(side, viewer.property("contentItem"))
    b.startMock()
    look("simulacro", viewer.property("contentItem"))


def test_the_subject_sheet_leads_to_its_library(screen, core):  # noqa: F811
    widget, nav = screen(f"learn/subject/{'summary'}")
    _click(widget, next(i for i in _items(widget.rootObject())
                        if i.isVisible() and str(i.property("text") or "").startswith("Biblioteca · ")))
    assert (nav.current, nav.shelfId) == ("library/subject", SID)


def test_each_folder_shows_its_files_and_a_damaged_one_keeps_its_name(screen, core, filled, tmp_path):  # noqa: F811
    widget, nav = screen("learn/library")
    shelf = _shelf(widget)
    broken = tmp_path / "apunts trencats.pdf"
    broken.write_bytes(b"%PDF-1.4 roto")
    filled.take(filled.propose([pdf(tmp_path / "apunts bons.pdf", "\n".join(["Tema 1. Fourier: toda señal periódica es una suma de senos"] * 6)), broken], SID))
    shelf.refresh()
    assert all(s["picture"] == "" for s in shelf.sheets[SID] if "bons" in s["title"] or "trencats" in s["title"])       # primero los nombres, sin esperar
    QTest.qWait(400)
    mine = shelf.sheets[SID]
    assert 2 <= len(mine) <= 4 and all(s["title"] and s["kind"] for s in mine)
    assert next(s for s in mine if "bons" in s["title"])["picture"].startswith("image://covers/")
    assert next(s for s in mine if "trencats" in s["title"])["picture"] == ""
    card = next(i for i in _all(widget, "studying") if i.property("text").startswith("Senyals"))
    assert card.property("note") == f"{sum(f.subject_id == SID for f in filled.files())} archivos"
    assert len([i for i in _items(card) if i.objectName() == "folderSheet"]) == len(mine)


# -- soltar en una carpeta ---------------------------------------------------------------------------------
def _own(core, subject):
    return {f.filename: f for f in core.library.files() if f.subject_id == subject}


def _drop(b, subject, *paths):
    b.dropInto(subject, [QUrl.fromLocalFile(str(p)) for p in paths])
    _wait()


def test_a_clear_file_is_saved_at_once(shelf, core, tmp_path):
    got = []
    shelf.received.connect(got.append)
    note = {c["id"]: c["note"] for c in shelf.studying}
    f = pdf(tmp_path / "Tema 4 - Fourier.pdf", "Tema 4. Fourier")
    _drop(shelf, CALC, f)
    assert _own(core, CALC)[f.name].tab == L.NOTES and f.exists() and f.name not in _own(core, SID)
    assert got == [CALC] and not shelf.importing and shelf.heard[-1] == "«Tema 4 - Fourier.pdf» guardado en Càlcul: Apuntes"
    after = {c["id"]: c["note"] for c in shelf.studying}
    assert int(after[CALC].split()[0]) == int(note[CALC].split()[0]) + 1 and after[SID] == note[SID]
    assert "Fourier" in shelf.sheets[CALC][-1]["title"]              # lo último, delante
    _drop(shelf, CALC, f)                                             # otra vez el mismo
    assert got == [CALC] and "ya lo tenías" in shelf.heard[-1] and {c["id"]: c["note"] for c in shelf.studying} == after


def test_a_doubtful_file_is_shown_before_saving(shelf, core, tmp_path):
    got, before = [], len(core.library.files())
    shelf.received.connect(got.append)
    (tmp_path / "IMG_9.txt").write_text("x")                          # no se sabe qué es
    (tmp_path / "SiS_final_gen2020.txt").write_text("y")              # parece de otra asignatura
    (tmp_path / "cosa.bin").write_bytes(b"\x00\x01")                  # no se admite
    (tmp_path / "apunts 7.txt").write_text("z")
    _drop(shelf, CALC, *(tmp_path / n for n in ("IMG_9.txt", "SiS_final_gen2020.txt", "cosa.bin", "apunts 7.txt")))
    assert len(core.library.files()) == before + 1 and got == [CALC] and "3 por revisar" in shelf.heard[-1]
    assert shelf.importing and {r["name"] for r in shelf.proposals} == {"IMG_9.txt", "SiS_final_gen2020.txt", "cosa.bin"}
    assert {r["subject"] for r in shelf.proposals if not r["error"]} == {CALC}


def test_a_folder_a_web_address_and_a_missing_file(shelf, core, tmp_path):
    before = len(core.library.files())
    shelf.dropInto(CALC, [QUrl("https://example.com/a.pdf")])
    assert "ningún archivo" in shelf.heard[-1] and not shelf.busy
    (tmp_path / "todo").mkdir()
    for n in range(3):
        (tmp_path / "todo" / f"apunts {n}.txt").write_text(f"t{n}")
    shelf.dropInto(CALC, [QUrl.fromLocalFile(str(tmp_path / "todo"))])
    assert shelf.dropTarget == CALC and shelf.busy
    shelf.dropInto(SID, [QUrl.fromLocalFile(str(tmp_path / "todo"))])
    assert shelf.heard[-1].startswith("Espera")
    _wait()
    assert len(core.library.files()) == before + 3 and "3 archivos guardados en Càlcul" in shelf.heard[-1]
    _drop(shelf, CALC, tmp_path / "no esta.pdf")
    assert shelf.importing and shelf.proposals[0]["error"] == "no se pudo leer"


def test_dropping_on_the_screen(screen, core, filled, tmp_path):  # noqa: F811
    from test_qml_folder_card import QDragEnterEvent, QDropEvent, _drag
    widget, _nav = screen("learn/library")
    card = next(i for i in _all(widget, "studying") if i.property("text") == "Càlcul")
    n = len(_own(core, CALC))
    url = QUrl.fromLocalFile(str(pdf(tmp_path / "Tema 4 - Fourier.pdf", "x"))).toString()
    at = card.mapToScene(QPointF(110, 120)).toPoint()
    _drag(widget, QDragEnterEvent, at, [url])
    _drag(widget, QDropEvent, at, [url])
    _wait()
    QTest.qWait(250)
    assert len(_own(core, CALC)) == n + 1
    assert next(i for i in _all(widget, "studying") if i.property("text") == "Càlcul") == card      # la misma, no una nueva
    assert card.property("note") == f"{n + 1} archivos" and next(i for i in _items(card) if i.objectName() == "folderDone").isVisible()


def test_a_folder_keeps_its_colour(screen, core, filled, tmp_path):  # noqa: F811
    from test_qml_folder_card import P

    def colour(widget):
        glow = next(i for i in _all(widget, "studying") if i.property("text").startswith("Senyals")).property("glow")
        return [c if isinstance(c, str) else c.name() for c in (glow.toVariant() if hasattr(glow, "toVariant") else glow)]
    board, blue = tmp_path / "apunts pissarra.png", tmp_path / "Tema 4 - Fourier.pdf"
    board.write_bytes(P.sample_picture("board"))
    blue.write_bytes(P.sample_pdf("Fourier", ["uno"], "#2B4C9B"))
    filled.take(filled.propose([board], SID))
    widget, _nav = screen("learn/library")
    shelf = _shelf(widget)
    QTest.qWait(400)
    green = colour(widget)
    assert len(green) == 3 and green == shelf.sheets[SID][-1]["colors"]
    _drop(shelf, SID, blue)
    QTest.qWait(400)
    assert "Fourier" in shelf.sheets[SID][-1]["title"] and shelf.sheets[SID][-1]["colors"] != green      # delante hay otra
    assert colour(widget) == green
    again = LibraryBridge(qml_nav.Nav(core=core))                      # al volver a abrir la app
    again.load()
    assert again.dyes[SID]["colors"] == green
