# SPDX-License-Identifier: MIT
"""NX-6: lo de cada laboratorio, a un documento propio."""

from __future__ import annotations

from decimal import Decimal

import pytest

pytest.importorskip("PySide6.QtQuick")

from PySide6.QtCore import QObject  # noqa: E402
from PySide6.QtGui import QImage  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_document_desk import png as red  # noqa: E402
from test_qml_library import _all  # noqa: E402
from test_qml_sim import _pause, _wait  # noqa: E402
from test_qml_subjects import _items, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.application.document_desk import FORMATS, DocumentDesk  # noqa: E402
from academic_core.application import lab_note  # noqa: E402
from academic_core.application.lab_note import LabNote, Picture, Step, Table  # noqa: E402
from academic_core.ui import plot_picture, theme  # noqa: E402
from academic_core.ui.plot import Curva, Ejes  # noqa: E402

ROUTES = {"kit": "engineering/calculators", "logickit": "engineering/digital-logic", "comms": "engineering/comms", "samples": "engineering/samples", "maths": "learn/math",
          "physics": "learn/physics", "physdata": "learn/physics", "orbit": "engineering/aerospace", "maneuver": "engineering/aerospace", "coverage": "engineering/aerospace", "link": "engineering/aerospace",
          "fou": "engineering/fourier", "conv": "engineering/convolution", "dft": "engineering/dft", "spec": "engineering/filter-design", "mux": "engineering/multiplex", "dsys": "engineering/signals",
          "turn": "engineering/transform", "logictable": "engineering/digital-logic",
          "curves": "engineering/devices", "filters": "engineering/analog", "loop": "engineering/control", "converter": "engineering/power", "gum": "engineering/measurement", "smith": "engineering/rf", "sim": "engineering/analysis", "bench": "engineering/circuits"}
TABS = {"maneuver": 1, "coverage": 2, "link": 3}


def _kinds(doc) -> list[str]:
    return [n.kind for n in doc.children]


def _deep(node) -> list[str]:
    return [k for n in node.children for k in (n.kind, *_deep(n))]


def _plain(node) -> str:
    attrs = getattr(node, "attrs", {})
    return " ".join([*(str(attrs[k]) for k in ("value", "code", "source") if k in attrs), *map(_plain, node.children)])


NOTE = LabNote("Divisor | con *cosas* <raras>", "calculadoras", "Para qué sirve", r"\frac{1}{2}", (("V_in", "12 V"), ("vacío", " ")), (("a|b", "1_2_3"),), (("x", "x^{2}"),), "v = i·r",
               (Table("Tabla", ("a", "b"), (("1", ""),)),), (Step("Uno", ("dicho", ""), ("a", "", "b"), (r"\pi",)),), ((True, "bien"), (False, "mal"), (None, "a saber")), ("aviso", ""), (Picture("Gráfica", red(40, 20)),))


# -- el servicio -----------------------------------------------------------------------------------
def test_a_note_becomes_a_document_and_every_format(core, tmp_path):  # noqa: F811
    desk = DocumentDesk(core)
    made = desk.write_down(NOTE, title="Mi práctica")
    sheet, draft = desk.open(made)
    said = _plain(sheet.doc)
    assert not draft and _deep(sheet.doc).count("image") == 1 and _deep(sheet.doc).count("equation") == 3 and {"image", "equation"}.isdisjoint(_kinds(sheet.doc)) and "vacío" not in said and "≈ a saber" in said and "✗ mal" in said and "a|b" in said
    for kind in FORMATS:
        if kind != "pdf":                               # el PDF lo hace la interfaz con sus páginas
            assert len(desk.export(sheet, kind)) > 200
    text = sheet.text                                   # lo que se ve al abrirlo se vuelve a leer igual
    sheet.write(text + "\n\nmás")
    assert _plain(sheet.doc).split() == [*said.split(), "más"]


def test_it_goes_after_what_was_there(core):  # noqa: F811
    desk = DocumentDesk(core)
    made = desk.write_down(LabNote("Uno", "x", data=(("a", "1"),)))
    before = desk.open(made)[0].doc.children
    assert desk.write_down(NOTE, made) == made
    sheet, draft = desk.open(made)
    assert draft and sheet.doc.children[:len(before)] == before and len(sheet.doc.children) > len(before)


# -- la gráfica ------------------------------------------------------------------------------------
def test_the_picture_is_light_and_has_the_curve(qapp, monkeypatch):
    points = tuple((Decimal(x), Decimal(x * x)) for x in range(-5, 6))
    figure = Ejes("t", "v", unidad_x="s", unidad_izq="V"), (Curva("uno", points, color="series0"), Curva("dos", points, estilo="puntos", color="series1"))
    seen = {}
    for mode in ("light", "dark"):
        monkeypatch.setattr(theme, "ajustes_guardados", lambda m=mode: (m, "normal", "normal"))
        seen[mode] = plot_picture.png(figure)
    assert seen["light"] == seen["dark"]
    image = QImage.fromData(seen["light"])
    colors = {image.pixelColor(x, y).name() for x in range(0, image.width(), 2) for y in range(0, image.height(), 2)}
    tokens = theme.tokens_de("light")
    assert image.pixelColor(0, 0).name() == tokens.card.lower() and {tokens.series[0].lower(), tokens.series[1].lower()} <= colors
    assert plot_picture.png(None) == b"" and plot_picture.png((Ejes(), ())) == b""


# -- las pantallas ---------------------------------------------------------------------------------
def _ready(widget, source, nav):
    root = widget.rootObject()
    if source in TABS:
        _all(widget, "aeroTabs")[0].setProperty("currentIndex", TABS[source])
    if source == "logictable":
        widget.rootContext().contextProperty("logic").go("table")
    if source == "logickit":
        widget.rootContext().contextProperty("logic").go("calcs")
    bridge = widget.rootContext().contextProperty(source)
    if source == "physdata":
        widget.rootContext().contextProperty("physics").go("data")
        _pause(50)
        bridge.practice("pendulo")
    for _ in range(1500):
        _pause(10)
        if not bridge.busy and (shown := [b for b in _all(widget, f"note:{source}") if b.property("visible") and b.property("enabled")]):
            return root, bridge, shown[0]
    raise AssertionError(f"{source}: no aparece el botón")


@pytest.mark.parametrize("source", ROUTES)
@pytest.mark.parametrize("width", [1440, 390])
def test_every_laboratory_can_write_it_down(screen, source, width):  # noqa: F811
    widget, nav = screen(ROUTES[source], width, 900, mode="light" if width > 900 else "dark")
    root, _bridge, button = _ready(widget, source, nav)
    said = []
    nav.message.connect(said.append)
    rolling = {i.property("text") for r in _items(_page(widget)) if r.objectName() in ("turnModes", "simTabs") for i in (r, *_items(r))}      # esa tira se desliza
    assert [o for o in _overflowing(_page(widget)) if o[1] not in rolling] == []
    button.clicked.emit()
    QTest.qWait(80)
    dialog = button.findChild(QObject, "noteDialog")
    assert dialog.property("opened"), said
    dialog.findChild(QObject, "formSave").clicked.emit()
    QTest.qWait(80)
    desk = widget.rootContext().contextProperty("desk")
    assert not dialog.property("visible") and len(said) == 1 and said[0].startswith("Creado «")
    desk.refresh()
    [made] = desk._items
    sheet, _draft = desk._desk.open(made.id)
    kinds, inside, text = _kinds(sheet.doc), _deep(sheet.doc), _plain(sheet.doc)
    assert "Resultados" in text and ("equation" if source == "maths" else "table") in inside and "Calculado con AcademicCore" in text
    assert "None" not in text and "undefined" not in text and "[object" not in text
    if source not in ("link", "maths", "kit", "logickit"):
        assert "image" in inside
    if source not in ("maths", "turn", "bench", "sim"):
        assert "Datos" in text
    if source == "physdata":
        assert "simulados" in text
    button.clicked.emit()                               # otra vez, al mismo y abriéndolo
    QTest.qWait(80)
    assert dialog.property("place") == made.id
    dialog.findChild(QObject, "noteGo").setProperty("checked", True)
    dialog.findChild(QObject, "formSave").clicked.emit()
    QTest.qWait(150)
    assert desk.opened and desk._id == made.id and len(desk._sheet.doc.children) == 2 * len(kinds) + 1 and desk.pageCount >= 1


@pytest.mark.parametrize("source,modes", [("dft", ["make", "read", "echo"]), ("mux", ["many", "tones", "band", "turns"]), ("comms", None), ("samples", None)])
def test_every_mode_of_a_screen(qapp, source, modes):
    from academic_core.ui import qml_nav
    from academic_core.ui.qml_notes import NotesBridge
    widget = qml_nav.create_shell(qml_nav.Nav(core=None))
    b = widget.rootContext().contextProperty(source)
    b.start()
    _wait(b)
    for mode in modes or [m["id"] for m in b.view["modes"]]:
        (b.setMode if modes else b.choose)(mode)
        _wait(b)
        for example in b.view["examples"]:
            b.example(example["id"])
            _wait(b)
            note = NotesBridge.SOURCES[source](b, [])
            assert note.data and note.results and note.steps and note.pictures and all(len(row) == len(t.heads) for t in note.tables for row in t.rows), (mode, example)
            assert len(lab_note.blocks(note, lambda _data: "cas:1")) > 8
    b.leave()


@pytest.mark.parametrize("source", ["fou", "conv", "dsys", "spec"])
def test_every_example_of_signals(qapp, source):
    from academic_core.ui import qml_nav
    from academic_core.ui.qml_notes import NotesBridge
    widget = qml_nav.create_shell(qml_nav.Nav(core=None))
    b = widget.rootContext().contextProperty(source)
    b.start()
    _wait(b)
    for example in b.view["examples"]:
        b.example(example["id"])
        _wait(b)
        note = NotesBridge.SOURCES[source](b, [])
        assert note.data and note.results and note.steps and note.pictures, example
        if source == "dsys":
            assert any(step.title.startswith("Frecuencia. H(F)") for step in note.steps) or not b.view["frequency"]
        assert all(len(row) == len(t.heads) for t in note.tables for row in t.rows), example
        assert len(lab_note.blocks(note, lambda _data: "cas:1")) > 8
    b.leave()


def test_every_transformation(qapp, core):  # noqa: F811
    from academic_core.application import circuit_examples as X
    from academic_core.ui import qml_nav
    from academic_core.ui.qml_notes import NotesBridge
    widget = qml_nav.create_shell(qml_nav.Nav(core=core))
    bench, b = (widget.rootContext().contextProperty(k) for k in ("bench", "turn"))
    seen = set()
    for example in X.TITLES:
        b.example(example)
        b.start()
        _wait(bench, b)
        for mode in [m["id"] for m in b.view["modes"]]:
            b.setMode(mode)
            _wait(bench, b)
            note = NotesBridge.SOURCES["turn"](b, [])
            if note is None:
                assert b.view["error"], (example, mode)
                continue
            seen.add(mode)
            assert all(v is not None for _k, v in note.data) and (mode != "fasores" or note.data == (("Frecuencia (Hz)", "1k"),))
            assert note.steps and note.pictures and note.listings[0][1].strip(), (example, mode)
            assert lab_note.blocks(note, lambda _data: "cas:1")
    assert len(seen) >= 6
    b.leave()


def _nothing_odd(note):
    said = " ".join(_plain(b) for b in lab_note.blocks(note, lambda _data: "cas:1"))
    assert not any(x in said for x in ("None", "{'", "[(", "True", "undefined")), said
    assert all(len(r) == len(t.heads) for t in note.tables for r in t.rows)


@pytest.mark.parametrize("source", ["curves", "filters", "loop", "converter", "gum", "smith"])
def test_every_mode_and_example_of_a_bench(qapp, source):
    from academic_core.ui import qml_nav
    from academic_core.ui.qml_notes import NotesBridge
    widget = qml_nav.create_shell(qml_nav.Nav(core=None))
    b = widget.rootContext().contextProperty(source)
    b.start()
    _wait(b)
    ways = [(b.setMode, m["id"]) for m in b.modes] if source in ("curves", "filters") else [(b.example, e["id"]) for e in b.view["examples"]]
    assert len(ways) >= 5
    for go, way in ways:
        go(way)
        _wait(b)
        note = NotesBridge.SOURCES[source](b, [])
        assert (note is None) == bool(b.view["error"] or not b.view["ready"]), way
        if note is not None:
            assert note.data and note.results and note.pictures, way
            _nothing_odd(note)


def test_every_analysis_and_every_circuit(qapp):
    from academic_core.application import circuit_examples as X
    from academic_core.ui import qml_nav
    from academic_core.ui.qml_notes import NotesBridge
    widget = qml_nav.create_shell(qml_nav.Nav(core=None))
    bench, sim = (widget.rootContext().contextProperty(k) for k in ("bench", "sim"))
    sim.start()
    seen = set()
    for example in ("divisor", "rc", "bjt"):
        bench.setText(X.example(example)[0])
        for kind in [k["id"] for k in sim.kinds]:
            sim.setKind(kind)
            _wait(bench, sim)
            note = NotesBridge.SOURCES["sim"](sim, [])
            assert (note is None) == bool(sim.view["error"]), (example, kind)
            if note is not None:
                seen.add(kind)
                assert note.results or note.tables, (example, kind)
                _nothing_odd(note)
    assert seen == {"op", "dc", "ac", "tr", "mc", "par"}


def test_covered_answers_stay_covered(qapp):
    """Con «primero lo intento yo», el documento no enseña lo que aún está tapado."""
    from academic_core.ui import qml_nav
    from academic_core.ui.qml_notes import NotesBridge
    widget = qml_nav.create_shell(qml_nav.Nav(core=None))
    b = widget.rootContext().contextProperty("bench")
    b.setText("V1 a 0 12\nR1 a b 10k\nR2 b 0 5k")
    b.ask("V(b), I(R1)")
    _wait(b)
    make = NotesBridge.SOURCES["bench"]
    note = make(b, [])
    assert dict(note.results)["V(b)"].startswith("4 V") and len(note.tables) == 2 and note.steps and note.pictures
    _nothing_odd(note)
    b.setFirst(True)
    assert make(b, []) is None
    b.show(1)
    b.reveal()
    note = make(b, [])
    assert [k for k, _v in note.results] == ["I(R1)"] and note.tables == () and note.steps      # los pasos de la destapada, como en la pantalla


@pytest.mark.parametrize("text", ["A'·B + A·C", "A ⊕ B ⊕ C ⊕ D ⊕ E", "A·B·C·D·E·G", "A + A'", "A"])
def test_a_truth_table(qapp, text):
    from academic_core.ui import qml_nav
    from academic_core.ui.qml_notes import NotesBridge
    widget = qml_nav.create_shell(qml_nav.Nav(core=None))
    b = widget.rootContext().contextProperty("logictable")
    b.start()
    b.write(text)
    _wait(b)
    note = NotesBridge.SOURCES["logictable"](b, [])
    names = b.table["names"]
    by_title = {t.title.split(",")[0]: t for t in note.tables}
    assert ("Tabla de verdad" in by_title) == (len(names) <= 5) and all(len(r) == len(t.heads) for t in note.tables for r in t.rows)
    maps = [t for t in note.tables if t.title.startswith("Mapa")]
    ones = sum(v == "1" for t in maps for r in t.rows for v in r[1:])
    assert not maps or ones == sum(r["values"][0] == "1" for r in b.table["rows"])       # el mapa tiene los mismos unos que la tabla
    assert lab_note.blocks(note, lambda _data: "cas:1")
    b.leave()


def test_nothing_to_write_down_and_what_is_half_written(screen):  # noqa: F811
    widget, nav = screen("learn/documents")
    context = widget.rootContext().contextProperty
    notes, desk, said = context("notes"), context("desk"), []
    nav.message.connect(said.append)
    assert not notes.ask("link", []) and said == ["Aún no hay ningún resultado que llevar"] and not notes.put("", "x", "", False)
    made = desk._desk.write_down(LabNote("Uno", "x"))
    desk.openDocument(made)
    desk.type("Lo que estaba escribiendo")
    notes._note = NOTE
    assert notes.put(made, "", "", False)
    assert desk.text.startswith("Lo que estaba escribiendo") and "Divisor" in desk.text and "«Uno»" in said[-1]
    notes._note = NOTE
    assert not notes.put("no-existe", "", "", False) and notes.view["error"]
