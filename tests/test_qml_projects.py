# SPDX-License-Identifier: MIT
"""UI-14: puente y pantallas de Proyectos."""

from __future__ import annotations

from datetime import timedelta

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QPoint, QSize, Qt, QUrl  # noqa: E402
from PySide6.QtGui import QColor, QImage  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_projects import EJERCICIO, INFORME, V1, V2, _circuit, _file  # noqa: E402
from test_qml_subjects import (  # noqa: E402, F401 - fixtures
    SID, _box, _click, _fill, _items, _named, _overflowing, _page, _top, core, screen,
)

from academic_core.ui import qml_nav  # noqa: E402
from academic_core.ui.qml_projects import FILE_KINDS, TASK_STATES, TONES, Pictures, ProjectsBridge, size_text  # noqa: E402

TABS = ("summary", "tasks", "check", "files", "circuits", "items", "edit")
LONG = "Un proyecto con un título realmente muy largo que no cabe en una sola línea ni en dos si la ventana es estrecha"


@pytest.fixture
def pid(core):
    return core.projects.create("Práctica 2", SID, "active").stable_id


@pytest.fixture
def board(qapp, core, pid):
    nav = qml_nav.Nav(core=core)
    nav.openProject(pid)
    return ProjectsBridge(nav)


def _png(tmp_path, name="osc.png", color="red"):
    image = QImage(64, 32, QImage.Format.Format_RGB32)
    image.fill(QColor(color))
    image.save(str(tmp_path / name))
    return tmp_path / name


def _full(core, pid, tmp_path):
    """Todo lleno, con textos largos."""
    from academic_core.application.digital_design import DigitalDesign
    s, today = core.projects, ProjectsBridge.today()
    s.update(pid, title=LONG, subject_id=SID, state="active", description=LONG * 3, short="Práctica con un nombre corto largo",
             due=(today + timedelta(days=5)).isoformat(), weight="15", score="8.5", today=today)
    s.set_details(pid, icon="🔌", color=3, members=("Júlia", "Un nombre de persona bastante largo"))
    for title in ("Diseño", LONG):
        s.add_milestone(pid, title)
    s.finish_milestone(pid, "Diseño", True)
    s.add_link(pid, "https://example.org/" + "a" * 90)
    s.set_notes(pid, "C1 = 98 nF")
    for title, priority, state, day, who in ((LONG, "alta", "todo", -2, "Júlia"), ("Medir", "media", "doing", 2, ""),
                                             ("Montar", "baja", "done", None, "Júlia")):
        when = (today + timedelta(days=day)).isoformat() if day is not None else ""
        s.change_task(s.add_task(pid, title, priority, when, who, today), state=state)
    s.apply_template(pid)
    s.add_check(pid, LONG)
    s.edit_check(pid, 0, done=True)
    s.set_cover(pid, s.add_file(pid, _png(tmp_path)))
    s.edit_file(pid, s.add_file(pid, _file(tmp_path, "a" * 60 + ".csv", b"f,H\n" * 9)), caption=LONG, tags=("medida",))
    s.add_file(pid, _file(tmp_path, "nota.docx", b"PK"))
    _circuit(core, netlist=V1)
    s.link_lab(pid, "circuits", "lab")
    s.save_version("circuits", "lab", "rc", LONG)
    _circuit(core, netlist=V2)
    s.save_version("circuits", "lab", "rc", "")
    _circuit(core, name="un-circuito-con-un-nombre-muy-largo-sin-espacios-que-lo-partan")
    s.digital.crea_proyecto("sumador")
    design = DigitalDesign("s")
    design.add_input()
    s.digital.guarda("sumador", "s", design)
    s.link_lab(pid, "digital", "sumador")
    s.attach(pid, "informe", _file(tmp_path, "i.md", INFORME.encode()), LONG)
    s.attach(pid, "ejercicio", _file(tmp_path, "e.json", EJERCICIO.encode()), "Diodo")


# -- puente --------------------------------------------------------------------------------

def test_tables_cover_the_domain():
    from academic_core.application.projects import STATES
    from academic_core.domain import projects as P
    from academic_core.domain.entities import ACTIVITY_STATES
    from academic_core.ui import theme
    assert set(TONES) == set(STATES) == set(ACTIVITY_STATES)
    assert tuple(FILE_KINDS) == ("img", "code", "data", "pdf", "other") and set(FILE_KINDS) == set(P.FILE_KINDS)
    assert tuple(TASK_STATES) == P.TASK_STATES
    assert all(len(theme.tokens_qml(m, c, v).series) == P.COLORS for m in ("light", "dark")
               for c in ("normal", "high") for v in ("normal", "daltonismo"))


@pytest.mark.parametrize("n,text", [(0, "0 B"), (1023, "1023 B"), (1536, "1,5 KB"), (5 * 1024 ** 2, "5 MB")])
def test_size_text(n, text):
    assert size_text(n) == text


def test_without_data(qapp):
    board = ProjectsBridge(qml_nav.Nav())
    assert board.cards == [] and not board.ready and board.circuits == [] and board.items == [] and board.freeLabs == []


def test_list(qapp, core, board, pid):
    core.projects.create("Otro", SID)
    done = core.projects.create("Hecho", SID, "graded").stable_id
    core.projects.update(done, title="Hecho", subject_id=SID, state="graded", score="8,5", today=board.today())
    board.load()
    assert [c["title"] for c in board.cards] == ["Práctica 2", "Otro", "Hecho"]
    assert board.cards[2]["side"] == "nota 8,5" and board.cards[0]["contents"] == []
    assert [f["value"] for f in board.figures] == ["1", "1", "1", "0 circ."] and board.figures[2]["note"] == "8,5"
    board.setFilter(3)
    assert [c["title"] for c in board.cards] == ["Hecho"] and board.total == 3


def test_create_opens_it(qapp, core, board):
    assert not board.create("", SID, "active") and board.formError == "Falta el título"
    assert not board.create("práctica 2", SID, "active") and "Ya hay" in board.formError
    assert board.create("Nueva", SID, "planned")
    assert board.info["title"] == "Nueva" and board.nav.current == "projects/summary"
    assert [c["text"] for c in board.nav.crumbs] == ["Proyectos", "Nueva", "Resumen"]


def test_sections_show_the_living_ones(qapp, core, board, pid):
    other = core.projects.create("Otro", SID).stable_id
    core.projects.set_state(other, "archived")
    board.nav.reloadProject()
    assert [(s["label"], s["active"]) for s in board.nav.sections] == [
        ("Todos", False), ("Práctica 2", True), ("Informes y exportación", False)]
    board.nav.go("projects")
    assert [s["active"] for s in board.nav.sections] == [True, False, False]
    board.nav.go("reports")
    assert [s["active"] for s in board.nav.sections] == [False, False, True]
    board.nav.go(pid)
    assert board.nav.current == "projects/summary" and not board.nav.openProject("project:nada")


def test_record_header_and_summary(qapp, core, board, pid, tmp_path):
    _full(core, pid, tmp_path)
    board.load()
    assert "peso 15 % · nota 8,5 · entrega" in board.info["line"] and board.info["milestones"] == "1/2 hitos"
    assert [t["name"] for t in board.tabs] == ["Resumen", "Tareas · 2", "Checklist · 1/9", "Archivos · 3", "Circuitos · 3",
                                               "Adjuntos · 2", "Personalizar"]
    assert [t["priority"] for t in board.pending] == ["alta", "media"] and board.pending[0]["late"]
    assert board.links[0]["web"] and len(board.recent) == 6 and board.columns[2]["tasks"][0]["title"] == "Montar"
    board.showTab("items", False)
    assert "Adjuntos · 2" not in [t["name"] for t in board.tabs] and not board.allTabs[4]["on"]


def test_save_and_errors(qapp, core, board, pid):
    v = {"title": "P2", "short": "p", "description": "d", "subject": SID, "state": "graded", "due": "1/2/2027",
         "weight": "10", "score": "7,5"}
    assert not board.save({**v, "score": "70"}) and "Nota" in board.formError
    assert board.save(v) and board.formError == "" and board.info["due"] == "01/02/2027"
    assert board.nav.crumbs[1]["text"] == "p" and board.info["line"].startswith("peso 10 % · nota 7,5 · entregado")
    board.archive()
    assert board.info["state"] == "archived"
    board.remove()
    assert not board.ready and board.nav.current == "projects" and core.projects.all() == []


def test_files_filter_and_messages(qapp, core, board, pid, tmp_path):
    said = []
    board.said.connect(said.append)
    core.personal.set_setting("projects.max_mb", "1")
    board.dropFiles([QUrl.fromLocalFile(str(p)) for p in (
        _png(tmp_path), _file(tmp_path, "a.csv", b"1"), _file(tmp_path, "g.bin", b"a" * 1024 * 1025))]
        + [QUrl("https://example.org/x.png")])
    assert said == ["2 archivos añadidos · g.bin: pasa de 1 MB"] and board.fileCount == 2
    img, csv = (next(f for f in board.files if f["kind"] == k) for k in ("img", "data"))
    assert csv["text"] == "1" and img["picture"].endswith(f"/{img['id']}/0")
    board.tagFile(csv["id"], "Medida", True)
    board.filterFiles("", "medida", "")
    assert [f["name"] for f in board.files] == ["a.csv"]
    board.filterFiles("img", "", "OSC")
    assert [f["name"] for f in board.files] == ["osc.png"]
    board.setCover(img["id"])
    assert board.info["cover"] == img["picture"]
    core.blobs.delete(next(f.sha for f in core.projects.files(pid) if f.kind == "data"))
    core.projects._text.cache_clear()
    board.filterFiles("", "", "")
    assert "No se puede leer" in next(f for f in board.files if f["kind"] == "data")["text"]


def test_pictures(qapp, core, board, pid, tmp_path):
    from PySide6.QtGui import QPainter, QPdfWriter
    writer = QPdfWriter(str(tmp_path / "g.pdf"))
    painter = QPainter(writer)
    painter.fillRect(0, 0, 9000, 9000, QColor("blue"))
    writer.newPage()
    painter.end()
    s = core.projects
    img, pdf = s.add_file(pid, _png(tmp_path)), s.add_file(pid, tmp_path / "g.pdf")
    bad = s.add_file(pid, _file(tmp_path, "mala.png", b"no es una imagen"))
    _full(core, pid, tmp_path / "x") if (tmp_path / "x").mkdir() else None
    _circuit(core)
    s.link_lab(pid, "circuits", "lab")
    board.load()
    provider = Pictures(board)

    def get(address, w=300, h=200):
        return provider.requestImage(address, QSize(), QSize(w, h))
    got = get(f"file/{img}/0", 32, 32)
    assert (got.width(), got.height()) == (32, 16) and got.pixelColor(5, 5) == QColor("red")
    assert board.pages(pdf) == 2 and board.pages(bad) == 0
    first, second = get(f"file/{pdf}/0"), get(f"file/{pdf}/1")
    assert first.height() == 200 and first.pixelColor(70, 100) == QColor("blue")
    assert second.pixelColor(70, 100) == QColor("white")
    circuit = get("circuit/0/1")
    colors = {circuit.pixelColor(x, y).name() for x in range(0, 300, 1) for y in range(0, 200, 2)}
    assert circuit.size() == QSize(300, 200) and len(colors) > 3  # hay dibujo, no un fondo liso
    for address in (f"file/{bad}/0", "file/999/0", f"file/{pdf}/9", "circuit/9/1"):
        assert get(address).size() == QSize(1, 1)


def test_circuit_card(qapp, core, board, pid):
    _circuit(core)
    assert board.linkLab("circuits", "lab") and board.freeLabs == []
    card, = board.circuits
    assert card["unsaved"] and card["versions"] == [] and card["changes"] == []
    assert board.saveVersion(0, "primera")
    _circuit(core, netlist=V2)
    board.load()
    card, = board.circuits
    assert (card["a"], card["b"]) == (1, 0) and [c["op"] for c in card["changes"]] == ["+", "~"]
    board.compare(0, 0, 1)
    assert [c["op"] for c in board.circuits[0]["changes"]] == ["-", "~"]
    rev = board.rev
    board.restoreVersion(0, 1)
    card, = board.circuits
    assert card["badge"] == "v3 actual" and board.rev > rev and [v["current"] for v in card["versions"]] == [True, False, False]
    board.unlinkLab("circuits", "lab")
    assert board.circuits == [] and len(board.freeLabs) == 1


def test_items(qapp, core, board, pid, tmp_path):
    assert not board.attach("informe", "", "") and board.formError == "Elige el fichero"
    assert board.attach("informe", str(_file(tmp_path, "i.md", INFORME.encode())), "")
    assert board.attach("ejercicio", str(_file(tmp_path, "e.json", EJERCICIO.encode())), "Diodo")
    assert not board.attach("cuaderno", str(tmp_path / "i.md"), "") and "i.md" in board.formError
    board.filterItems("informe")
    item, = board.items
    assert board.itemText(item["index"]) == INFORME and [c["count"] for c in board.itemCounts] == [1, 1]
    board.removeItem(item["index"])
    assert board.items == []
    board.filterItems("")
    assert "Ecuación del diodo" in board.items[0]["note"]


def test_export_uses_the_chosen_path(qapp, core, board, tmp_path, monkeypatch):
    from academic_core.ui import qml_projects
    asked = []

    def ask(_parent, _title, name, _filter=""):
        asked.append(name)
        return str(tmp_path / "p.zip"), ""
    monkeypatch.setattr(qml_projects.QFileDialog, "getSaveFileName", ask)
    board.export()
    assert asked == ["Práctica 2.zip"] and (tmp_path / "p.zip").read_bytes()[:2] == b"PK"


def test_search_result_opens_the_project(qapp, core, board, pid):
    hit = next(h for h in core.unified_search.search("práctica") if h.kind == "project")
    board.nav.go("home")
    board.nav.go(hit.ref)
    assert board.nav.current == "projects/summary" and board.nav.projectId == pid


# -- pantallas -----------------------------------------------------------------------------

@pytest.fixture
def show(screen, core, pid):  # noqa: F811
    def build(tab, *args, **kw):
        widget, nav = screen("home", *args, **kw)
        nav.openProject(pid)
        nav.go("projects/" + tab)
        QTest.qWait(150)
        return widget, nav
    return build


def _all(widget, name):
    return [i for i in _items(_top(widget)) if i.objectName() == name and i.isVisible()]


def _drag(widget, item, to, at=None):
    start = item.mapToScene(at or item.boundingRect().center()).toPoint()
    QTest.mousePress(widget, Qt.LeftButton, Qt.NoModifier, start)
    for n in range(1, 11):
        QTest.mouseMove(widget, start + (to - start) * n / 10)
        QTest.qWait(15)
    QTest.mouseRelease(widget, Qt.LeftButton, Qt.NoModifier, to)
    QTest.qWait(80)


def test_new_project_by_hand(screen, core):  # noqa: F811
    widget, nav = screen("projects")
    assert _named(widget, "noProjects")
    _click(widget, _named(widget, "newProject"))
    _click(widget, _named(widget, "createProject"))
    assert _named(widget, "newError").property("text") == "Falta el título"
    _fill(widget, "newTitle", "Oscilador")
    QTest.keyClick(widget, Qt.Key_Return)
    QTest.qWait(150)
    assert nav.current == "projects/summary" and core.projects.all()[0].title == "Oscilador"
    assert _named(widget, "projectTitle").property("text") == "Oscilador"


def test_cards_open_and_filter(screen, core, pid):  # noqa: F811
    core.projects.create("Otro", SID)
    widget, nav = screen("projects")
    cards = _all(widget, "projectCard")
    assert len(cards) == 2 and _box(cards[0])[1] == _box(cards[1])[1]
    _click(widget, cards[0])
    assert nav.projectId == pid and nav.current == "projects/summary"


def test_summary_by_hand(show, core, pid):
    widget, _nav = show("summary")
    _fill(widget, "newMilestone", "Montaje")
    QTest.keyClick(widget, Qt.Key_Return)
    QTest.qWait(80)
    line = _named(widget, "milestone")
    _click(widget, line, dx=9)
    assert core.projects.details(pid).done_milestones == ("Montaje",)
    _fill(widget, "notes", "C1 real 98 nF")
    _named(widget, "newMilestone").metaObject().invokeMethod(_named(widget, "newMilestone"), "focusInput")
    QTest.qWait(80)
    assert core.projects.get(pid).notes == "C1 real 98 nF"


def test_notes_are_kept_when_leaving(show, core, pid):
    widget, nav = show("summary")
    _fill(widget, "notes", "a medias")
    nav.go("projects/tasks")
    QTest.qWait(100)
    assert core.projects.get(pid).notes == "a medias"


def test_task_board_by_hand(show, core, pid):
    widget, _nav = show("tasks")
    _fill(widget, "taskTitle", "Medir")
    QTest.keyClick(widget, Qt.Key_Return)
    QTest.qWait(80)
    lanes = _all(widget, "lane")

    def state():
        return core.projects.tasks(pid)[0].state
    x, y, w, _h = _box(lanes[1])
    _drag(widget, _named(widget, "taskCard"), QPoint(int(x + w / 2), int(y + 60)), QPoint(150, 62))
    assert state() == "doing"
    _click(widget, _named(widget, "taskForward"))
    assert state() == "done"
    _drag(widget, _named(widget, "taskCard"), QPoint(int(x + w / 2), int(y + 500)), QPoint(150, 62))
    assert state() == "done"  # soltar fuera no la mueve
    _click(widget, _named(widget, "taskText"))
    QTest.keyClick(widget, Qt.Key_A, Qt.ControlModifier)
    QTest.keyClicks(widget, "Medir otra vez")
    QTest.keyClick(widget, Qt.Key_Return)
    assert core.projects.tasks(pid)[0].title == "Medir otra vez"
    _click(widget, _named(widget, "taskText"))
    QTest.keyClicks(widget, "nada")
    QTest.keyClick(widget, Qt.Key_Escape)
    assert core.projects.tasks(pid)[0].title == "Medir otra vez"


@pytest.mark.parametrize("width", [1440, 800, 480, 390])
def test_task_buttons_stay_inside_the_card(show, core, pid, width):
    today = ProjectsBridge.today()
    core.projects.change_task(core.projects.add_task(pid, "Medir", "media", today.isoformat(), "Júlia", today), state="doing")
    widget, _nav = show("tasks", width)
    x, _y, w, _h = _box(_named(widget, "taskCard"))
    bx, _by, bw, _bh = _box(_named(widget, "taskRemove"))
    assert bx + bw <= x + w - 4


def test_task_list_keeps_the_focus(show, core, pid):
    for title in ("Uno", "Dos"):
        core.projects.add_task(pid, title, "alta", "", "", ProjectsBridge.today())
    core.personal.set_setting("projects.tasks_as_list", "1")
    widget, _nav = show("tasks")
    box = _all(widget, "taskDone")[1]
    box.forceActiveFocus()
    QTest.keyClick(widget, Qt.Key_Space)
    QTest.qWait(80)
    assert [t.state for t in core.projects.tasks(pid)] == ["todo", "done"] and box.hasActiveFocus()


def test_checklist_reorder(show, core, pid):
    for text in ("Uno", "Dos", "Tres"):
        core.projects.add_check(pid, text)
    widget, _nav = show("check")

    def now():
        return [c.text for c in core.projects.details(pid).checklist]
    grips = _all(widget, "grip")
    x, y, w, h = _box(grips[2])
    _drag(widget, grips[0], QPoint(int(x + w / 2), int(y + h / 2)))
    assert now() == ["Dos", "Tres", "Uno"]
    _all(widget, "grip")[2].forceActiveFocus()
    QTest.keyClick(widget, Qt.Key_Up)
    QTest.qWait(60)
    assert now() == ["Dos", "Uno", "Tres"] and _all(widget, "grip")[1].hasActiveFocus()
    _click(widget, _all(widget, "checkDone")[0])
    _click(widget, _named(widget, "dropChecked"))
    assert now() == ["Uno", "Tres"]
    _click(widget, _named(widget, "applyTemplate"))
    assert len(now()) == 2 + len(core.projects.template())


def test_file_preview(show, core, pid, tmp_path):
    core.projects.add_file(pid, _png(tmp_path))
    widget, _nav = show("files")
    _click(widget, _named(widget, "fileTile"))
    QTest.qWait(200)
    _fill(widget, "fileTag", "medida")
    QTest.keyClick(widget, Qt.Key_Return)
    _fill(widget, "fileCaption", "Barrido")
    _click(widget, _named(widget, "fileCover"))
    f = core.projects.files(pid)[0]
    assert (f.tags, f.caption, core.projects.details(pid).cover) == (("medida",), "Barrido", f.id)
    _click(widget, _named(widget, "formSave"))
    QTest.qWait(200)
    assert _named(widget, "cover").property("paintedWidth") > 100  # se ve


def test_caption_is_kept_when_the_preview_is_closed(show, core, pid, tmp_path):
    core.projects.add_file(pid, _png(tmp_path))
    widget, _nav = show("files")
    _click(widget, _named(widget, "fileTile"))
    QTest.qWait(200)
    _fill(widget, "fileCaption", "Barrido")
    QTest.keyClick(widget, Qt.Key_Escape)
    QTest.qWait(200)
    assert core.projects.files(pid)[0].caption == "Barrido"


def test_restore_asks_first(show, core, pid):
    _circuit(core)
    core.projects.link_lab(pid, "circuits", "lab")
    core.projects.save_version("circuits", "lab", "rc", "")
    _circuit(core, netlist=V2)
    core.projects.save_version("circuits", "lab", "rc", "")
    widget, _nav = show("circuits")
    assert _named(widget, "schematic").property("paintedWidth") > 100
    assert len(_all(widget, "change")) == 2
    _click(widget, _named(widget, "restoreVersion"))
    QTest.qWait(150)
    assert len(core.projects.circuits(pid)[0].versions) == 2
    _click(widget, next(i for i in _items(_top(widget)) if i.isVisible() and i.property("text") == "Hacer actual"
                        and i.metaObject().className().startswith("AcButton")))
    assert core.projects.circuits(pid)[0].size == 3


def test_each_version_says_what_it_brought(show, core, pid):
    _circuit(core)
    core.projects.link_lab(pid, "circuits", "lab")
    core.projects.save_version("circuits", "lab", "rc", "")
    _circuit(core, netlist=V2)
    core.projects.save_version("circuits", "lab", "rc", "")
    widget, _nav = show("circuits")
    new, old = widget.rootContext().contextProperty("board").circuits[0]["versions"]
    changes = core.projects.changes("circuits", "lab", "rc", 1, 2)
    assert changes and changes[0][1] in new["note"] and old["note"].count(" · ") == 1


def test_a_circuit_opens_in_transform(show, core, pid):
    """El botón de la tarjeta lleva a Transformar con ese circuito, no con el que hubiera a medias."""
    _circuit(core)
    core.projects.link_lab(pid, "circuits", "lab")
    core.projects.save_version("circuits", "lab", "rc", "")
    widget, nav = show("circuits")
    bench, turn = (widget.rootContext().contextProperty(n) for n in ("bench", "turn"))
    assert bench.circuit["saved"] == ""
    _click(widget, _named(widget, "transformCircuit"))
    for _ in range(200):
        QTest.qWait(25)
        if not (bench.busy or turn.busy):
            break
    assert nav.current == "engineering/transform" and bench.circuit["saved"] == "lab · rc"
    assert _named(widget, "turnPage") and not turn.view.get("error")


def test_edit_by_hand(show, core, pid):
    core.projects.update(pid, title="Práctica 2", subject_id=SID, state="active", description="Texto", today=ProjectsBridge.today())
    widget, _nav = show("edit")
    assert _named(widget, "editDescription").property("text") == "Texto"
    _fill(widget, "editWeight", "200")
    _click(widget, _named(widget, "saveProject"))
    assert "Peso" in _named(widget, "editError").property("text")
    _fill(widget, "editWeight", "20")
    _click(widget, _named(widget, "saveProject"))
    p = core.projects.get(pid)
    assert (p.weight, p.description, p.title) == ("20", "Texto", "Práctica 2")
    _click(widget, _all(widget, "color")[2])
    _click(widget, _all(widget, "icon")[0])
    d = core.projects.details(pid)
    assert (d.color, d.icon) == (2, "📐")
    assert _named(widget, "editWeight").property("text") == "20"


def test_unsaved_form_survives_a_change_of_look(show, core):
    widget, _nav = show("edit")
    _fill(widget, "editShort", "a medias")
    _click(widget, _all(widget, "color")[1])
    assert _named(widget, "editShort").property("text") == "a medias"


def test_no_project_open(screen):  # noqa: F811
    widget, _nav = screen("projects/tasks")
    assert _named(widget, "noProject")


def test_hidden_tab_says_so(show, core, pid):
    core.projects.show_tab(pid, "tasks", False)
    widget, _nav = show("tasks")
    assert any("escondida" in str(i.property("text")) for i in _items(_page(widget)) if i.isVisible())


@pytest.mark.parametrize("width", [1440, 800, 480, 390])
@pytest.mark.parametrize("theme", [{}, {"mode": "dark"}, {"contrast": "high"}], ids=["light", "dark", "high"])
def test_nothing_overflows(show, core, pid, tmp_path, width, theme):
    _full(core, pid, tmp_path)
    widget, nav = show("summary", width, 900, **theme)
    for tab in TABS:
        nav.go("projects/" + tab)
        QTest.qWait(120)
        assert _overflowing(_page(widget)) == [], tab
    core.personal.set_setting("projects.tasks_as_list", "1")
    nav.go("projects/tasks")
    QTest.qWait(120)
    assert _overflowing(_page(widget)) == []
    nav.go("projects")
    QTest.qWait(120)
    assert _overflowing(_page(widget)) == []


def test_like_the_mockup(show, core, pid, tmp_path, screen):  # noqa: F811
    """Medidas de la maqueta a 1440: contenido de 328 a 1408, tarjetas 1,5 : 1 y tres columnas."""
    _full(core, pid, tmp_path)
    core.projects.set_cover(pid, 0)
    widget, nav = show("tasks")
    x, _y, w, h = _box(_named(widget, "band"))
    assert (x, w, h) == (328, 1080, 6)
    lanes = [_box(i) for i in _all(widget, "lane")]
    assert [round(b[0]) for b in lanes] == [328, 693, 1059] and {round(b[2]) for b in lanes} <= {349, 350}
    nav.go("projects")
    QTest.qWait(120)
    assert [round(_box(i)[0]) for i in _all(widget, "figure")] == [328, 602, 875, 1149]
    assert round(_box(_named(widget, "projectCard"))[2]) == 531


def test_calendar_and_subject_open_the_project(screen, core, pid):  # noqa: F811
    today = ProjectsBridge.today()
    task = core.projects.add_task(pid, "Medir", "alta", today.isoformat(), "", today)
    widget, nav = screen("learn/subject/activities")
    _click(widget, _named(widget, "finish"))
    assert core.projects.task(task).state == "done"
    _click(widget, _named(widget, "openProject"))
    assert nav.current == "projects/summary"
    nav.go("calendar")
    QTest.qWait(150)
    agenda = widget.rootContext().contextProperty("agenda")
    item = next(i for d in agenda.days for i in d["allday"] if i["title"] == "Medir")
    assert item["project"] == pid and item["state"] == "hecha"
    agenda.finish(item["id"], False)
    assert core.projects.task(task).state == "todo"
