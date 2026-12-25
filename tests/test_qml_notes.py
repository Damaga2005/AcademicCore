# SPDX-License-Identifier: MIT
"""NX-6: lo de cada laboratorio, a un documento propio."""

from __future__ import annotations

from decimal import Decimal

import pytest

pytest.importorskip("PySide6.QtQuick")

from PySide6.QtCore import QObject, QSettings  # noqa: E402
from PySide6.QtGui import QImage  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_document_desk import png as red  # noqa: E402
from test_qml_library import _all  # noqa: E402
from test_qml_sim import _pause, _wait  # noqa: E402
from test_qml_subjects import _box, _items, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.application.document_desk import FORMATS, DocumentDesk  # noqa: E402
from academic_core.application import lab_note  # noqa: E402
from academic_core.application.lab_note import LabNote, Picture, Step, Table  # noqa: E402
from academic_core.ui import plot_picture, state_store, theme  # noqa: E402
from academic_core.ui.plot import Curva, Ejes  # noqa: E402

ROUTES = {"kit": "engineering/calculators", "engine": "engineering/comms", "logickit": "engineering/digital-logic", "comms": "engineering/comms", "samples": "engineering/samples", "maths": "learn/math",
          "physics": "learn/physics", "physdata": "learn/physics", "orbit": "engineering/aerospace", "maneuver": "engineering/aerospace", "coverage": "engineering/aerospace", "link": "engineering/aerospace",
          "fou": "engineering/fourier", "conv": "engineering/convolution", "dft": "engineering/dft", "spec": "engineering/filter-design", "mux": "engineering/multiplex", "dsys": "engineering/signals",
          "turn": "engineering/transform", "logictable": "engineering/digital-logic",
          "curves": "engineering/devices", "filters": "engineering/analog", "loop": "engineering/control", "identify": "engineering/control", "linearize": "engineering/control", "statelab": "engineering/control", "converter": "engineering/power", "gum": "engineering/measurement", "smith": "engineering/rf", "sim": "engineering/analysis", "bench": "engineering/circuits",
          "lab": "engineering/lab", "logicstates": "engineering/digital-logic", "logictimes": "engineering/digital-logic", "logiccache": "engineering/digital-logic", "logicpipe": "engineering/digital-logic",
          **{k: "engineering/digital-logic" for k in ("logicregisters", "logicmemory", "logicasmd", "logicgroup", "logiccpu", "logicirq", "logicwalk", "logicwaves", "logicserial", "logicdraw", "logiccross", "logicpower", "logicphases", "logicmemtime", "logicasync", "logicripple", "cmos", "logicfaults", "logicbridges", "logicdelay")}}
TABS = {"maneuver": 1, "coverage": 2, "link": 3}
#: parte de Lógica digital y, dentro de «Estados», qué circuito
PARTS = {"logictable": ("table", ""), "logickit": ("calcs", ""), "logicstates": ("states", "states"), "logictimes": ("times", ""), "logiccache": ("states", "cache"), "logicpipe": ("states", "pipe"),
         "logicregisters": ("states", "registers"), "logicmemory": ("states", "memory"), "logicasmd": ("states", "asmd"), "logicgroup": ("states", "group"), "logiccpu": ("states", "cpu"), "logicirq": ("states", "irq"), "logicwalk": ("states", "cache"),
         "logicwaves": ("waves", ""), "logicserial": ("waves", ""), "logicdraw": ("draw", ""), "logiccross": ("times", ""), "logicpower": ("times", ""), "logicphases": ("times", ""), "logicmemtime": ("states", "memory"), "logicasync": ("async", ""), "logicripple": ("async", ""), "cmos": ("cmos", ""),
         "logicfaults": ("table", ""), "logicbridges": ("table", ""), "logicdelay": ("draw", "")}
#: sin dibujo: solo tablas y texto
PLAIN = ("link", "maths", "kit", "engine", "logickit", "logiccache", "logicpipe", "logiccpu", "logicwalk", "logicasync", "logicfaults", "logicbridges", "logicdelay")
#: pantallas que no tienen datos aparte: van dentro del programa
BARE = ("maths", "turn", "bench", "sim", "logiccpu", "logicdraw", "logicasync", "logicfaults")


@pytest.fixture(autouse=True)
def own_state(monkeypatch, tmp_path):
    """Cada prueba empieza con las pantallas como vienen de fábrica, y no toca lo guardado en este ordenador."""
    monkeypatch.setattr(state_store, "shell_settings", lambda: QSettings(str(tmp_path / "ui.ini"), QSettings.Format.IniFormat))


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
    if source == "linearize":
        widget.rootContext().contextProperty("loop").go("around")
    if source == "statelab":
        widget.rootContext().contextProperty("loop").go("states")
    if source == "identify":
        widget.rootContext().contextProperty("loop").go("measured")
    if source == "engine":
        _all(widget, "moreTools")[0].setProperty("open", True)
    if source in PARTS:
        place, part = PARTS[source]
        widget.rootContext().contextProperty("logic").go(place)
        if part:
            widget.rootContext().contextProperty("logicregisters").show(part)
        if part == "cache":
            widget.rootContext().contextProperty("logiccache").go("walk" if source == "logicwalk" else "cache")
        for name in ("logiccross", "logicpower", "logicphases", "logicripple"):
            widget.rootContext().contextProperty(name).show(name == source)
        widget.rootContext().contextProperty("logicmemory").go("time" if source == "logicmemtime" else "ram")
    bridge = widget.rootContext().contextProperty(source)
    if source in ("logicfaults", "logicbridges"):
        widget.rootContext().contextProperty("logictable").go("faults")
        _pause(50)
        bridge.start()
    if source == "logicdelay":
        bridge.show(True)
    if source == "physdata":
        widget.rootContext().contextProperty("physics").go("data")
        _pause(50)
        bridge.practice("pendulo")
    if source == "logicserial":
        _pause(50)
        bridge.example(3)                                   # sin nada que leer, no hay botón
    for _ in range(1500):
        _pause(10)
        if not getattr(bridge, "busy", False) and (shown := [b for b in _all(widget, f"note:{source}") if b.property("visible") and b.property("enabled")]):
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
    for strip in _items(_page(widget)):                 # y las tablas anchas, dentro de su marco, también
        if strip.isVisible() and strip.inherits("QQuickFlickable") and strip.clip() and strip.property("interactive") and strip.property("contentWidth") > strip.width() + 1:
            left, _y, across, _h = _box(_page(widget))
            assert left - 1 <= _box(strip)[0] and _box(strip)[0] + strip.width() <= left + across + 1
            rolling |= {i.property("text") for i in _items(strip)}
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
    if source not in PLAIN:
        assert "image" in inside
    if source not in BARE:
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


def _shell(*names):
    from academic_core.ui import qml_nav
    from academic_core.ui.qml_notes import NotesBridge
    widget = qml_nav.create_shell(qml_nav.Nav(core=None))
    return widget, NotesBridge.SOURCES, [widget.rootContext().contextProperty(n) for n in names]


def test_every_example_of_the_machines(qapp):
    widget, sources, [states, times] = _shell("logicstates", "logictimes")
    for b, source in ((states, "logicstates"), (times, "logictimes")):
        b.start()
        _wait(b)
        for i in range(len(b.ask["examples"])):
            b.example(i)
            _wait(b)
            for section in [s["id"] for s in b.ask["sections"]]:
                b.section(section)
                note = sources[source](b, [])
                assert note is not None and note.results and note.pictures, (source, i)
                assert ("Cronograma" in [p.title for p in note.pictures]) == (section == "run"), (source, i, section)
                _nothing_odd(note)
    times.watch("hold")
    _wait(times)
    note = sources["logictimes"](times, [])
    assert any(t.title == "Caminos, hold" for t in note.tables)
    states.names("inputs", "1 2 !")                     # lo que no vale no se lleva
    _wait(states)
    if states.ask["wrong"]:
        assert not states.view["ready"] or sources["logicstates"](states, []) is not None


def test_every_part_of_the_memory_and_the_pipeline(qapp):
    widget, sources, [cache, pipe] = _shell("logiccache", "logicpipe")
    for part in ("cache", "space", "swap"):
        cache.go(part)
        for i in range(len(cache.ask["examples"])):
            cache.example(i)
            note = sources["logiccache"](cache, [])
            assert note.data and note.results and note.tables, (part, i)
            _nothing_odd(note)
    asked = [t for t in note.tables if t.title.startswith("Paso a paso")]
    assert [p for t in asked for p in t.heads[1:]] == [c["page"] for c in cache.swap["columns"]] and sum(t.rows[-1].count("F") for t in asked) == cache.swap["faults"]
    cache.write("refs", ", ".join(str(k % 5) for k in range(47)))
    parts = [t for t in sources["logiccache"](cache, []).tables if t.title.startswith("Paso a paso")]
    assert [len(t.heads) - 1 for t in parts] == [20, 20, 7]
    cache.write("refs", "uno, dos")
    assert cache.ask["wrong"] and sources["logiccache"](cache, []) is None
    cache.go("walk")
    assert sources["logiccache"](cache, []) is None
    for i in range(len(pipe.ask["examples"])):
        pipe.example(i)
        note = sources["logicpipe"](pipe, [])
        film = dict(note.listings).get("Etapa a etapa (esp: espera; ×: anulada)", "")
        assert len(note.steps) == len(pipe.view["rows"]) and (film == "" or film.count("\n") == len(note.steps)), i
        assert all(len(line) <= 88 for line in film.split("\n")) and bool(film) != any("no cabe" in r for r in note.remarks)
        _nothing_odd(note)
    pipe.write("esto no es un programa")
    assert sources["logicpipe"](pipe, []) is None


def test_the_laboratory_keeps_its_secret(qapp):
    """Con una avería escondida se dice que la hay, y no cuál."""
    from academic_core.application import circuit_examples as X
    widget, sources, [bench, lab] = _shell("bench", "lab")
    lab.start()

    def settled():
        for _ in range(3000):
            _pause(10)
            if not lab.view["doing"] and lab.meter["ready"] and lab.scope["ready"] and lab.board["ready"]:
                return
        raise AssertionError("no termina de medir")
    lab.clear()
    for example in ("divisor", "rc", "bjt"):
        lab.example(example)
        settled()
        note = sources["lab"](lab, [])
        assert note.title == f"{X.TITLES[example]}: medidas" and note.results and len(note.pictures) == 2
        _nothing_odd(note)
    lab.record()
    lab.setMine(lab.notebook["rows"][0]["n"], "5")
    lab.setNote(lab.notebook["rows"][0]["n"], "con el polímetro viejo")
    [log] = [t for t in sources["lab"](lab, []).tables if t.title == "Registro de medidas"]
    assert log.heads[-3:] == ("En mi laboratorio", "Diferencia", "Nota") and log.rows[0][-1] == "con el polímetro viejo" and log.rows[0][-3].startswith("5")
    lab.example("divisor")
    settled()
    lab.breakPart("R1", "open")
    settled()
    shown = " ".join(_plain(b) for b in lab_note.blocks(sources["lab"](lab, []), lambda _d: "cas:1"))
    assert "Avería puesta" in shown and "R1: abierta" in shown
    lab.repair()
    lab.hide()
    settled()
    assert lab.view["game"]["hidden"]
    hidden = " ".join(_plain(b) for b in lab_note.blocks(sources["lab"](lab, []), lambda _d: "cas:1"))
    assert "avería escondida" in hidden and "Avería puesta" not in hidden and lab._setup.fault["ref"] not in hidden.split("El circuito, en texto")[0].split("Resultados")[0]


def test_the_scope_on_paper_is_white(qapp):
    from academic_core.ui.qml_notes_lab import screen as paper
    shot = {"traces": [{"id": "1", "points": [0.0, 1.0, 10.0, 1.0]}, {"id": "2", "points": [0.0, 9.0, 10.0, 9.0]}]}      # la segunda se sale por arriba
    image = QImage.fromData(paper(shot))
    seen = {image.pixelColor(x, y).name() for x in range(0, image.width(), 7) for y in range(image.height())}
    t = theme.LIGHT
    assert image.pixelColor(30, 30).name() == t.card.lower() and t.series[0].lower() in seen and t.series[1].lower() not in seen
    assert paper({"traces": []}) == b""


def test_every_example_of_what_remembers(qapp):
    names = ("logicregisters", "logicasmd", "logicgroup", "logiccpu", "logicirq", "logicwalk")
    widget, sources, bridges = _shell(*names)
    for source, b in zip(names, bridges, strict=True):
        if hasattr(b, "start"):
            b.start()
        assert len(b.ask["examples"]) >= 3
        for i in range(len(b.ask["examples"])):
            b.example(i)
            if source == "logicregisters":
                _wait(b)
            note = sources[source](b, [])
            assert note is not None and note.results and note.tables, (source, i)
            assert bool(note.pictures) == (source not in ("logiccpu", "logicwalk")), (source, i)
            _nothing_odd(note)
    cpu = bridges[3]
    cpu.write("bucle: JMP bucle")                       # no para nunca: se lleva el principio y se dice
    note = sources["logiccpu"](cpu, [])
    past = next(t for t in note.tables if t.title.startswith("Paso a paso"))
    assert len(past.rows) == 64 and past.rows[0][0] == "1" and cpu.view["total"] > 64 and f"64 de {cpu.view['total']} pasos" in note.remarks[0]
    cpu.write("ESTO NO EXISTE")
    assert sources["logiccpu"](cpu, []) is None


def test_every_part_of_the_memories(qapp):
    widget, sources, [memory] = _shell("logicmemory")
    for part in ("ram", "queue", "bus"):
        memory.go(part)
        for i in range(len(memory.ask["examples"])):
            memory.example(i)
            note = sources["logicmemory"](memory, [])
            assert note.data and note.results and note.tables and bool(note.pictures) == (part != "bus"), (part, i)
            _nothing_odd(note)
    memory.go("queue")
    memory.burst("burst", "nada")
    note = sources["logicmemory"](memory, [])
    assert not note.steps and "Cola que hace falta para la ráfaga" not in dict(note.results)      # lo mal escrito no se lleva
    memory.go("time")
    assert sources["logicmemory"](memory, []) is None


def test_the_lanes_of_the_interrupts(qapp):
    from academic_core.ui.qml_notes_recall import lanes
    view = {"marks": [{"at": 0.0, "text": "0"}, {"at": 1.0, "text": "9"}],
            "lanes": [{"name": "teclado & <ratón>", "prio": 1, "on": True, "runs": [[0.1, 0.5]], "waits": [[0.05, 0.5]], "asks": [0.05], "lost": [0.3]}, {"name": "programa", "prio": -1, "on": True, "runs": [[0.5, 1.0]], "waits": [], "asks": [], "lost": []}]}
    image = QImage.fromData(lanes(view))
    k, t = image.width() / 640, theme.LIGHT
    assert image.pixelColor(round((130 + 0.2 * 494) * k), round(20 * k)).name() == t.series[0].lower()
    assert image.pixelColor(round((130 + 0.8 * 494) * k), round(20 * k)).name() == t.card.lower()


def test_every_example_of_the_clocks(qapp):
    names = ("logiccross", "logicmemtime", "logicphases", "logicripple", "logicwaves", "logicpower")
    widget, sources, bridges = _shell(*names)
    for source, b in zip(names, bridges, strict=True):
        if hasattr(b, "start"):
            b.start()
        for i in range(len(b.ask.get("examples", [0]))):
            if "examples" in b.ask:
                b.example(i)
            _wait(b) if hasattr(b, "busy") else None
            for section in [s["id"] for s in b.ask.get("sections", [])] or [""]:
                if section:
                    b.section(section)
                note = sources[source](b, [])
                assert note is not None and note.tables and note.pictures, (source, i, section)
                _nothing_odd(note)


def test_what_is_drawn_by_hand_does_not_give_the_answer(qapp):
    widget, sources, [waves] = _shell("logicwaves")
    waves.start()
    _wait(waves)
    waves.mode("draw")
    note = sources["logicwaves"](waves, [])
    assert waves.ask["mode"] == "draw" and note.title == "Cronograma dibujado" and not note.results and not note.tables and not note.checks
    waves.grade()                                       # sin nada dibujado no hay nota, pero la hoja se puede llevar
    assert waves.ask["error"] and not sources["logicwaves"](waves, []).checks
    name = waves.view["outs"][0]
    waves.solve(name)
    [(good, said)] = sources["logicwaves"](waves, []).checks
    assert good and said.startswith(name)


def test_every_example_without_a_clock_and_of_the_transistors(qapp):
    widget, sources, [asyn, cmos] = _shell("logicasync", "cmos")
    asyn.start()
    for way in ("circuit", "table"):
        asyn.way(way)
        _wait(asyn)
        for i in range(len(asyn.ask["examples"])):
            asyn.example(i)
            _wait(asyn)
            note = sources["logicasync"](asyn, [])
            assert note is not None and note.results and note.tables, (way, i)
            _nothing_odd(note)
    cmos.start()
    for i in range(len(cmos.ask["examples"])):
        cmos.example(i)
        _wait(cmos)
        for section in ("see", "delay", "power", "size", "waves"):
            cmos.section(section)
            note = sources["cmos"](cmos, [])
            assert note is not None and note.results and note.pictures, (i, section)
            _nothing_odd(note)
        cmos.section("hand")
        assert sources["cmos"](cmos, []) is None        # ahí está la solución del ejercicio


def test_every_example_of_the_drawing(qapp):
    widget, sources, [draw] = _shell("logicdraw")
    draw.start() if hasattr(draw, "start") else None
    for i in range(len(draw.parts["examples"])):
        draw.example(i)
        _wait(draw)
        note = sources["logicdraw"](draw, [])
        assert note is not None and note.pictures and QImage.fromData(note.pictures[0].png).width() <= 3300, i
        _nothing_odd(note)
