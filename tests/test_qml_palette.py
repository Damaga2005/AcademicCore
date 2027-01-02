# SPDX-License-Identifier: MIT
"""UI-18: puente y pantalla de la paleta Ctrl+K."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QObject, QPointF, Qt, QThreadPool  # noqa: E402
from PySide6.QtQuick import QQuickItem  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_library import filled, folder  # noqa: E402, F401 - fixtures
from test_qml_subjects import (  # noqa: E402, F401 - fixtures
    SID, _box, _click, _items, _named, _page, _top, core, screen,
)

from academic_core.application import palette as P  # noqa: E402
from academic_core.application.app_settings import AppSettings  # noqa: E402
from academic_core.ui import qml_nav, qml_palette, routes, state_store  # noqa: E402
from academic_core.ui.qml_palette import PaletteBridge  # noqa: E402


@pytest.fixture
def finder(qapp, core):  # noqa: F811
    bridge = PaletteBridge(qml_nav.Nav(core=core))
    bridge._calculators = [P.Entry(P.CALCULATOR, "Divisor", "Calculadora", "calculator:x", "calculadora")]
    return bridge


def _titles(finder):
    return [e.title for _g, e in finder._rows]


def _pick(finder, query, title=None):
    finder.toggle()
    finder.search(query)
    finder.choose(_titles(finder).index(title) if title else 0)


def _open(widget, query=""):
    QTest.keyClick(widget, Qt.Key_K, Qt.ControlModifier)
    QThreadPool.globalInstance().waitForDone(20000)
    QTest.qWait(250)
    QTest.keyClicks(widget, query)
    QTest.qWait(60)


def _shown(widget):
    return widget.rootObject().findChild(QObject, "palette").property("visible")


# -- puente --------------------------------------------------------------------------------------------
def test_starts_with_actions_and_areas(finder):
    finder.toggle()
    heads = [r["head"] for r in finder.rows if r["head"]]
    assert heads == ["Acciones", "Ir a"] and finder.count == ""
    assert _titles(finder)[len(qml_palette.ACTIONS):] == [label for _k, label, _i in routes.RAIL]
    finder.search("senyals")
    assert finder.rows[0]["title"] == "<b>Senyals</b> i Sistemes" and finder.rows[0]["head"] == "Asignaturas"
    finder.search("zzzz")
    assert finder.rows == [] and finder.count == "0 resultados"
    finder.toggle()
    assert not finder.isOpen and finder.rows == []
    finder.search("senyals")
    assert finder.rows == []


def test_every_place_and_action_exists(finder, core):  # noqa: F811
    nav = finder.nav
    offered = {e.go for e in qml_palette.places(nav)}
    assert not {i for i in offered if i.startswith(("learn/subject/", "projects/")) or i in ("library/subject", "library/year")}
    nav.openSubject(SID)
    nav.openProject(core.projects.create("Mío", SID).stable_id)
    inside = {e.go: e.note for e in qml_palette.places(nav)}
    assert inside["learn/subject/grades"] == "Senyals i Sistemes" and inside["projects/files"] == "Mío"
    asked = []
    nav.asked.connect(lambda where, what: asked.append((where, what)))
    for go in [*inside, *(a[2] for a in qml_palette.ACTIONS)]:
        nav.go(go)
        assert nav.current == go.removeprefix("do:").partition("|")[0], go
    assert len(asked) == len(qml_palette.ACTIONS) + len(qml_palette.AERO) + len(qml_palette.CIRCUITS)


def test_text_is_never_markup(finder, core):  # noqa: F811
    core.projects.create("<img src=x> & <b>uno</b>", SID)
    finder.toggle()
    finder.search("uno")
    assert finder.rows[0]["title"] == "&lt;img src=x&gt; &amp; &lt;b&gt;<b>uno</b>&lt;/b&gt;"


def test_recents(finder, core):  # noqa: F811
    nav = finder.nav
    pid = core.projects.create("Mi proyecto", SID).stable_id
    _pick(finder, "mi proyecto")
    assert nav.current == "projects/summary" and nav.projectId == pid and not finder.isOpen
    _pick(finder, "física", "Física")
    _pick(finder, "mi proyecto")
    finder.toggle()
    assert _titles(finder)[:2] == ["Mi proyecto", "Física"] and finder.rows[0]["head"] == "Recientes"
    finder.close()
    core.projects.delete(pid)
    finder.toggle()
    assert _titles(finder)[0] == "Física"  # el proyecto ya no existe
    finder.close()
    AppSettings(core.personal).set("recents", False)
    before = state_store.search_recents()
    _pick(finder, "senyals")
    finder.toggle()
    assert state_store.search_recents() == before and finder.rows[0]["head"] == "Acciones"
    state_store.shell_settings().setValue(state_store.SEARCH_RECENTS_KEY, '[1, {"kind": "route"}, {"kind": 1, "ref": "a", "label": "b"}]')
    assert state_store.search_recents() == []


def test_one_broken_source_does_not_hide_the_rest(finder, core, monkeypatch):  # noqa: F811
    def broken():
        raise RuntimeError("tabla dañada")
    monkeypatch.setattr(core.error_notebook, "all", broken)
    finder.toggle()
    assert finder.errorMessage and "tabla" not in finder.errorMessage
    finder.search("senyals")
    assert _titles(finder)[0] == "Senyals i Sistemes"


def test_calculators_arrive_later(qapp, core, monkeypatch):  # noqa: F811
    monkeypatch.setattr(P, "calculators", lambda: [P.Entry(P.CALCULATOR, "Divisor cargado", "", "calculator:x", "calculadora")])
    bridge = PaletteBridge(qml_nav.Nav(core=core))
    bridge.toggle()
    bridge.search("divisor cargado")
    QThreadPool.globalInstance().waitForDone(20000)
    QTest.qWait(50)
    assert _titles(bridge)[0] == "Divisor cargado"      # detrás, lo del motor que se parece
    bridge.choose(0)
    assert bridge.nav.current == "engineering/calculators"
    bridge.choose(5)  # ya cerrada


def test_without_a_core(qapp, monkeypatch):
    monkeypatch.setattr(P, "calculators", list)
    bridge = PaletteBridge(qml_nav.Nav())
    bridge.toggle()
    bridge.search("ajustes")
    bridge.choose(0)
    assert bridge.nav.current == "settings"


# -- pantalla ------------------------------------------------------------------------------------------
def test_keyboard(screen):  # noqa: F811
    widget, nav = screen("home")
    _open(widget)
    assert _shown(widget) and _named(widget, "paletteInput").property("activeFocus")
    rows = _named(widget, "paletteList")
    QTest.keyClick(widget, Qt.Key_Up)  # da la vuelta
    assert rows.property("currentIndex") == rows.property("count") - 1
    QTest.keyClick(widget, Qt.Key_Down)
    assert rows.property("currentIndex") == 0
    QTest.keyClick(widget, Qt.Key_Down)
    QTest.keyClicks(widget, "senyals")
    assert rows.property("currentIndex") == 0
    QTest.keyClick(widget, Qt.Key_Return)
    QTest.qWait(200)
    assert nav.current == "learn/subject/summary" and not _shown(widget)
    for close in (Qt.Key_Escape, None):
        _open(widget)
        assert _shown(widget) and _named(widget, "paletteInput").property("text") == ""
        if close:
            QTest.keyClick(widget, close)
        else:
            QTest.keyClick(widget, Qt.Key_K, Qt.ControlModifier)
        QTest.qWait(200)
        assert not _shown(widget) and not widget.rootContext().contextProperty("finder").isOpen


def test_mouse(screen):  # noqa: F811
    widget, nav = screen("home")
    _click(widget, _named(widget, "search"))
    QTest.qWait(200)
    _click(widget, [i for i in _items(_top(widget)) if i.objectName() == "paletteRow" and i.property("text").startswith("Repasar")][0])
    assert nav.current == "errors"
    _open(widget, "zzzz")
    assert _named(widget, "paletteEmpty").property("text").startswith("Sin resultados")
    QTest.mouseClick(widget, Qt.LeftButton, Qt.NoModifier, widget.rect().bottomRight() * 0.98)
    QTest.qWait(200)
    assert not _shown(widget)


def test_actions_do_what_they_say(screen, core):  # noqa: F811
    widget, nav = screen("home")
    _open(widget, "nuevo proyecto")
    QTest.keyClick(widget, Qt.Key_Return)
    QTest.qWait(200)
    assert nav.current == "projects" and _named(widget, "newForm")
    for query, tab in (("importar calendario", 0), ("atenea", 2)):
        _open(widget, query)
        QTest.keyClick(widget, Qt.Key_Return)
        QTest.qWait(200)
        assert nav.current == "calendar" and _named(widget, "setupTabs").property("currentIndex") == tab
        QTest.keyClick(widget, Qt.Key_Escape)
        QTest.qWait(200)
    for query, kind in (("paso a paso", 1), ("netlist", 2), ("exportar informe", 0)):
        _open(widget, query)
        QTest.keyClick(widget, Qt.Key_Return)
        QTest.qWait(200)
        assert nav.current == "reports" and widget.rootContext().contextProperty("report").kind == kind
    _open(widget, "balance de enlace")
    QTest.keyClick(widget, Qt.Key_Return)
    QTest.qWait(200)
    assert _named(widget, "aeroTabs").property("currentIndex") == 3


def test_results_open_what_they_say(screen, core, tmp_path):  # noqa: F811
    from academic_core.domain.entities import Task
    pid = core.projects.create("Mi proyecto", SID).stable_id
    path = tmp_path / "osciloscopi.csv"
    path.write_text("t,v\n0,1\n")
    fid = core.projects.add_file(pid, path)
    day = date.today() + timedelta(days=40)
    core.planning.add_task(Task("task:x:task:00001", SID, "Entrega final", day=day))
    widget, nav = screen("home")
    context = widget.rootContext().contextProperty
    _open(widget, "oscilo")
    QTest.keyClick(widget, Qt.Key_Return)
    QTest.qWait(150)
    assert nav.current == "projects/files" and nav.projectId == pid
    assert [i.property("opened") for i in _items(_page(widget)) if i.metaObject().className().startswith("ProjectFiles")] == [fid]
    QTest.keyClick(widget, Qt.Key_Escape)  # la vista previa del archivo
    QTest.qWait(150)
    _open(widget, "entrega final")
    QTest.keyClick(widget, Qt.Key_Return)
    QTest.qWait(150)
    assert nav.current == "calendar" and context("agenda")._day == day and context("agenda")._view == "day"


def test_a_document_opens_by_its_page_and_a_mistake_by_itself(screen, core, filled):  # noqa: F811
    from test_qml_library import _questions
    exam = next(f for f in core.library.files(SID) if f.tab == "ex" or f.label.startswith(("Final", "Parcial")))
    _questions(core, exam)
    core.library.answer(SID, exam.resource_id, "1", "31 W")
    mistake, = core.error_notebook.all()
    widget, nav = screen("home")
    context = widget.rootContext().contextProperty
    _open(widget, "potencia")
    finder = context("finder")
    finder.choose([e.go for _g, e in finder._rows].index(f"mistake:{mistake.key}"))
    assert nav.current == "errors" and context("notebook")._key == mistake.key
    f, page, text = next((f, n, text) for f in core.library.files(SID) for n, text in core.library.pages(f.resource_id, f.kind) if len(text.split()) > 2)
    word = max(text.split(), key=lambda w: w.isalpha() and len(w))
    hit = next(e for e in P.inside_documents(core, word) if e.go.startswith(f"library:{SID}|{f.resource_id}"))
    nav.go(hit.go)
    QTest.qWait(100)
    assert context("shelf")._open == (SID, f.resource_id) and context("shelf")._page == int(hit.go.split("|")[2])


@pytest.mark.parametrize("width", [1440, 800, 480, 390])
@pytest.mark.parametrize("look", [{}, {"mode": "dark"}, {"contrast": "high"}])
def test_nothing_overflows(screen, core, width, look):  # noqa: F811
    core.projects.create("Un_título_larguísimo_sin_espacios_" * 6, SID)
    widget, _nav = screen("home", width=width, height=700, **look)
    _open(widget, "un")
    box = widget.rootObject().findChild(QObject, "palette").property("contentItem")
    x, y, w, h = _box(box)
    assert x >= 0 and x + w <= width and y + h <= 700
    inner = [i for i in _items(box) if i.isVisible() and i.width() and i.metaObject().className().startswith(("AcText", "Finder"))]
    assert len(inner) > 6 and all(_box(i)[0] >= x - 1 and _box(i)[0] + i.width() <= x + w + 1 for i in inner)


def test_geometry_matches_the_mockup(screen):  # noqa: F811
    """Caja de la maqueta (`nxPalOpen`) a 1440×900, y filas con las medidas de su primera regla `.nxpr`."""
    widget, _nav = screen("home")
    _open(widget)
    x, y, w, _h = _box(widget.rootObject().findChild(QObject, "palette").property("contentItem"))
    assert (x, y, w) == pytest.approx((400, 81, 640), abs=3)
    rows = [i for i in _items(_top(widget)) if i.objectName() == "paletteRow"]
    assert _box(rows[0])[0] == pytest.approx(406, abs=3) and _box(rows[0])[2] == pytest.approx(628, abs=3)
    assert _box(rows[0])[3] == pytest.approx(48, abs=4)


# -- un enunciado escrito en el buscador ---------------------------------------------------------------
NETWORK = "Una resistencia de 4 Ω está en serie con el paralelo de 6 Ω y 12 Ω, todo conectado a 24 V. Halla la corriente total."


def _heard(finder, text):
    import time
    from PySide6.QtCore import QCoreApplication

    finder.toggle()
    finder.search(text)
    want = {" ".join(text.split()), text}
    deadline = time.monotonic() + 30.0
    while time.monotonic() < deadline and finder._read[0] not in want:
        time.sleep(0.05)
        QCoreApplication.processEvents()
    return [(e.title, e.note.rpartition(" · ")[2]) for g, e in finder._rows if g == P.SOLVE]


@pytest.mark.parametrize("text, places", [
    ("Un coche acelera de 0 a 100 km/h en 8 s. ¿Qué aceleración lleva?", ["Física"]),
    ("deriva x^2 sin(x)", ["Matemáticas"]),
    ("Dos resistencias de 3 Ω y 6 Ω en paralelo a 12 V. ¿Qué corriente circula?", ["Física", "Circuitos"]),
    (NETWORK, ["Circuitos"]),
    ("tema 3", []), ("examen 2023", []), ("ley de ohm", []), ("ajustes", []),
])
def test_a_statement_says_where_it_is_solved(finder, text, places):
    assert [where for _t, where in _heard(finder, text)] == places


def test_few_rows_are_not_cut(screen):  # noqa: F811
    widget, _nav = screen("home")
    finder = widget.rootContext().contextProperty("finder")
    _heard(finder, NETWORK)
    QTest.qWait(50)
    view = widget.rootObject().findChild(QObject, "paletteList")
    assert view.property("count") == 1 and view.property("height") >= view.property("contentHeight") + 12
    assert "<b>" not in finder.rows[0]["title"] + finder.rows[0]["note"]


def test_what_is_called_like_that_goes_first(finder):
    finder._calculators = [P.Entry(P.CALCULATOR, "Línea 3/2", "Calculadora", "calculator:x", "calculadora")]
    _heard(finder, "3/2")
    groups = [g for g, _e in finder._rows]
    assert groups[0] == P.CALCULATOR and P.SOLVE in groups


def test_only_the_last_thing_written_is_read(finder):
    finder.toggle()
    for text in ("2+", "2+2", NETWORK):
        finder.search(text)
    QThreadPool.globalInstance().waitForDone(20000)
    for _ in range(200):
        QTest.qWait(10)
        if finder._read[0] == NETWORK:
            break
    assert [e.go for g, e in finder._rows if g == P.SOLVE] == [f"do:engineering/circuits|say|{NETWORK}"]


@pytest.mark.parametrize("text, page, bridge, good", [
    ("Se deja caer una piedra desde 45 m. ¿Cuánto tarda en llegar al suelo?", "learn/physics", "physics", lambda b: b.found and "caída" in b.ask["name"].lower()),
    ("deriva x^2 sin(x)", "learn/math", "maths", lambda b: b._op == "derivar" and "x^2 sin(x)" in str(b._entry)),
    (NETWORK, "engineering/circuits", "bench", lambda b: b.answers and b.answers[0]["text"].startswith("3 A")),
])
def test_it_opens_there_already_solved(screen, text, page, bridge, good):  # noqa: F811
    widget, nav = screen("home")
    context = widget.rootContext()
    finder = context.contextProperty("finder")
    _heard(finder, text)
    finder.choose(next(i for i, (g, _e) in enumerate(finder._rows) if g == P.SOLVE))
    b = context.contextProperty(bridge)
    for _ in range(400):
        QTest.qWait(20)
        if good(b):
            break
    assert nav.current == page and good(b)


@pytest.mark.parametrize("text, page, good", [
    ("F = A·B + A'·C", "engineering/digital-logic", lambda c: c("logic")._place == "table" and c("logictable")._found and c("logictable")._table.outs == (("F", "01010011"),)),
    ("simplifica Σm(1,3,5)", "engineering/digital-logic", lambda c: c("logictable")._found and c("logictable")._table.outs[0][1] == "01010100"),
    ("y[n] = 0.5 y[n-1] + x[n]", "engineering/signals", lambda c: c("dsys")._texts["system"] == "y[n] = 0.5 y[n-1] + x[n]" and not c("dsys")._found.error),
    ("convolución de {1,2,3} y {1,1}", "engineering/convolution", lambda c: [c("conv")._texts[k] for k in ("mode", "kind", "first", "second")] == ["conv", "n", "{1,2,3}", "{1,1}"]),
    ("convolución de Π(t) y 2Π(t/3)", "engineering/convolution", lambda c: [c("conv")._texts[k] for k in ("mode", "kind", "first", "second")] == ["conv", "t", "Π(t)", "2Π(t/3)"]),
    ("DFT de 8 puntos de {1,2,3,4}", "engineering/dft", lambda c: c("dft")._mode == "make" and [c("dft")._texts["make"][k] for k in ("text", "L", "N")] == ["{1,2,3,4}", "4", "8"]),
    ("transformada de Fourier de rect(t)", "engineering/fourier", lambda c: c("fou")._texts["signal"] == "rect(t)" and c("fou")._texts["period"] == ""),
    ("Un LED de 2 V y 20 mA se alimenta con 5 V. ¿Qué resistencia hace falta?", "engineering/devices", lambda c: c("kit").tool == "led-serie" and any(v["value"] == "150 Ω" for v in c("kit").result["values"])),
    ("Pasa a estrella un triángulo de 30, 60 y 90 Ω", "engineering/calculators", lambda c: c("kit").tool == "delta-y" and [v["value"] for v in c("kit").result["values"]][:3] == ["15 Ω", "10 Ω", "30 Ω"]),
    ("Escribe -5 en complemento a dos con 8 bits", "engineering/digital-logic", lambda c: c("logic")._place == "calcs" and c("logickit")._tool == "codificar" and c("logickit").result["headline"] == "1111 1011"),
    ("Diseña un contador módulo 10", "engineering/digital-logic", lambda c: c("logic")._place == "states" and c("logicstates")._way == "counter" and len(c("logicstates")._machine.estados) == 10),
    ("Detecta 1001 con una máquina de Mealy sin solapamiento", "engineering/digital-logic", lambda c: c("logicstates")._way == "detector" and c("logicstates")._det == {"pattern": "1001", "overlap": False, "kind": "mealy"}),
    ("Una señal de 7 kHz se muestrea a 10 kHz, ¿qué alias aparece?", "engineering/multiplex", lambda c: c("mux")._mode == "tones" and any("3 kHz" in cell for row in c("mux")._found.table for cell in row)),
    ("¿A qué frecuencia hay que muestrear una señal de 3,4 kHz?", "engineering/multiplex", lambda c: c("mux")._mode == "band" and any("6,8 kHz" in k["value"] for k in c("mux")._found.kpi)),
    ("Tasa de bits de audio a 44,1 kHz, 16 bits y 2 canales", "engineering/multiplex", lambda c: c("mux")._mode == "turns" and any(k["value"].startswith("1411,2 kbit/s") for k in c("mux")._found.kpi)),
    ("FM con desviación de 75 kHz y moduladora de 15 kHz, ¿ancho de banda por Carson?", "engineering/comms", lambda c: any(k["value"] == "180 kHz" for k in c("comms")._found.kpi)),
    ("Diseña un filtro paso bajo Butterworth de orden 4 a 1 kHz", "engineering/analog", lambda c: any(k["name"] == "Corte a −3 dB" and k["value"] == "1 kHz" for k in c("filters")._found.kpi) and any(k["value"] == "4" for k in c("filters")._found.kpi)),
    ("Relación señal ruido de un cuantificador de 12 bits", "engineering/analog", lambda c: c("kit").tool == "adc" and any(v["value"].startswith("74") for v in c("kit").result["values"])),
    ("G(s) = 10/(s(s+2))", "engineering/control", lambda c: c("loop")._mode == "tf" and c("loop")._texts == {"g": "10/(s(s+2))", "kind": "none"}),
])
def test_it_goes_to_its_own_laboratory(screen, text, page, good):  # noqa: F811
    widget, nav = screen("home")
    context = widget.rootContext().contextProperty
    finder = context("finder")
    _heard(finder, text)
    assert finder._rows[0][0] == P.SOLVE
    finder.choose(0)
    for _ in range(300):
        QTest.qWait(20)
        if good(context):
            break
    assert nav.current == page and good(context)


@pytest.mark.parametrize("text", ["S = v·t", "x' = 2", "f(x) = x^2", "45 en binario"])
def test_mathematics_keeps_what_is_its_own(finder, text):
    assert [where for _t, where in _heard(finder, text)] == ["Matemáticas"]


def test_an_unknown_order_does_nothing(screen):  # noqa: F811
    _widget, nav = screen("home")
    nav.go('tell:otra|["x"]')
    assert nav.current == "home"


@pytest.mark.parametrize("bridge, page, text, note, lab, there", [
    ("maths", "learn/math", "Una lente de 20 cm de focal y un objeto a 30 cm. ¿Dónde se forma la imagen?", "mathElsewhere", "Física", "learn/physics"),
    ("maths", "learn/math", NETWORK, "mathElsewhere", "Circuitos", "engineering/circuits"),
    ("physics", "learn/physics", "deriva x^2 sin(x)", "physElsewhere", "Matemáticas", "learn/math"),
    ("physics", "learn/physics", "G(s) = 10/(s(s+2))", "physElsewhere", "Control", "engineering/control"),
])
def test_a_laboratory_says_whose_it_is(screen, bridge, page, text, note, lab, there):  # noqa: F811
    widget, nav = screen("home", 1440, 1400)
    nav.go(page)
    b = widget.rootContext().contextProperty(bridge)
    b.detect(text)
    QTest.qWait(80)
    assert not b.guess["found"] and b.guess["elsewhere"]["lab"] == lab
    seen = widget.rootObject().findChild(QObject, note)
    assert seen.property("visible") and seen.property("height") > 0
    _click(widget, next(i for i in seen.childItems() if i.objectName() == "elsewhereOpen"))
    assert nav.current == there


def test_circuits_says_whose_it_is(screen):  # noqa: F811
    widget, nav = screen("home", 1440, 800)
    nav.go("engineering/circuits")
    b = widget.rootContext().contextProperty("bench")
    b.interpret("Un LED de 2 V y 20 mA se alimenta con 5 V. ¿Qué resistencia hace falta?", "")
    assert b.statement["error"] and b.statement["elsewhere"]["lab"] == "Calculadoras"
    nav.go(b.statement["elsewhere"]["go"])
    assert nav.current == "engineering/devices" and widget.rootContext().contextProperty("kit").tool == "led-serie"
    form = None
    for _ in range(100):                                          # y la página baja hasta ella: arriba hay un banco entero
        QTest.qWait(40)
        form = form or widget.rootObject().findChild(QQuickItem, "tool")
        if form is not None and 0 <= form.mapToScene(QPointF(0, 0)).y() < 400:
            break
    assert 0 <= form.mapToScene(QPointF(0, 0)).y() < 400


def test_what_nobody_knows_is_still_said(screen):  # noqa: F811
    widget, nav = screen("home", 1440, 1400)
    nav.go("learn/physics")
    b = widget.rootContext().contextProperty("physics")
    b.detect("Un pato verde de 3 patas")
    assert b.guess["missed"] and b.guess["elsewhere"] == {}
