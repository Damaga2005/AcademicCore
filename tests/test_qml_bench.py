# SPDX-License-Identifier: MIT
"""UI-12: puente y pantalla de «Resolver»."""

from __future__ import annotations

import uuid

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QObject, QPoint, QPointF, QSettings, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QFileDialog  # noqa: E402
from test_qml_subjects import (  # noqa: E402, F401 - fixtures
    _click, _named, _overflowing, _page, core, screen,
)

from academic_core.application import circuit_examples as X  # noqa: E402
from academic_core.ui import qml_bench, qml_nav, state_store  # noqa: E402
from academic_core.ui.qml_bench import BenchBridge  # noqa: E402

ROUTE = "engineering/circuits"


@pytest.fixture(autouse=True)
def own_state(monkeypatch, tmp_path):
    ini = str(tmp_path / f"{uuid.uuid4().hex}.ini")
    monkeypatch.setattr(state_store, "shell_settings", lambda: QSettings(ini, QSettings.Format.IniFormat))


def _wait(b) -> None:
    for _ in range(1000):
        QTest.qWait(10)
        if not b.busy and not b._stale:
            break
    assert not b.busy and not b.errorMessage
    QTest.qWait(30)


@pytest.fixture
def bench(qapp, core):  # noqa: F811
    b = BenchBridge(qml_nav.Nav(core=core))
    b.start()
    _wait(b)
    return b


@pytest.fixture
def opened(screen, qapp):  # noqa: F811
    """La pantalla de Resolver con todo calculado: ``open(ancho, alto) -> (widget, nav, bench)``."""
    def open_(w: int = 1440, h: int = 900, **theme):
        widget, nav = screen(ROUTE, w, h, **theme)
        b = widget.rootContext().contextProperty("bench")
        b.start()
        _wait(b)
        return widget, nav, b
    return open_


def _texts(b) -> dict:
    return {a["ask"]: a["text"] for a in b.answers}


# -- puente ----------------------------------------------------------------------------------------
def test_starts_with_the_mock_circuit_and_keeps_the_draft(bench, core):  # noqa: F811
    assert bench.circuit["example"] == "puente" and _texts(bench)["V(b)"] == "7,5 V" and bench.about["kind"] == "Red resistiva lineal"
    bench.setText("V1 a 0 9\nR1 a b 1k\nR2 b 0 2k")
    bench.ask("V(b)")
    _wait(bench)
    again = BenchBridge(bench.nav)
    again.start()
    _wait(again)
    assert again.text == bench.text and _texts(again) == {"V(b)": "6 V"}


def test_a_changed_value_keeps_the_drawing_and_new_connections_redraw(bench):
    at = bench.sketch.part("R4").pins
    bench.setText(bench.text.replace("R4 c 0 3k", "R4 c 0 6k"))
    _wait(bench)
    assert bench.sketch.part("R4").pins == at and bench.circuit["canReset"] and bench.circuit["example"] == ""
    assert _texts(bench)["V(b)"] != "7,5 V"
    bench.setText(bench.text + "\nR9 a c 1k")
    assert bench.sketch.part("R9") is not None
    drawn = bench.sketch
    bench.setText("R1 a")
    _wait(bench)
    assert "faltan nodos" in bench.circuit["problem"] and bench.sketch is drawn     # el dibujo espera a que se entienda
    bench.undo()
    bench.undo()
    bench.undo()
    _wait(bench)
    assert bench.circuit["example"] == "puente" and _texts(bench)["V(b)"] == "7,5 V" and bench.circuit["canRedo"]


def test_draw_from_scratch_with_the_mouse(bench):
    bench.blank()
    _wait(bench)
    assert bench.circuit["empty"] and bench.circuit["tool"] == "R" and bench.answers == []

    def put(tool: str, *points) -> None:
        bench.setTool(tool)
        for p in points:
            bench.click(*p)
    put("V", (0, 0), (0, 6))
    put("R", (0, 0), (8, 0.3))
    put("R", (8, 0), (8, 6))
    assert bench.sketch.part("R1").pins["2"] == (8, 0)            # se ajusta a la rejilla y sale recto
    assert any("masa" in w for w in bench.circuit["warnings"])
    put("W", (0, 6), (8, 6))
    put("G", (4, 6))
    bench.setTool("N")
    bench.click(8, 0)
    assert "nombre" in bench.circuit["message"]
    bench.setLabel("sal")
    bench.click(8, 0)
    bench.setTool("sel")
    bench.ask("V(sal)")
    _wait(bench)
    assert _texts(bench) == {"V(sal)": "2,5 V"} and not bench.circuit["warnings"]
    put("X", (4, 0))
    assert bench.sketch.part("R1") is None


def test_here_edits_the_part(bench):
    bench.click(8, 3)                                             # el cuerpo de R1
    assert bench.here["title"] == "R1 · Resistencia" and [x["value"] for x in bench.here["big"]] == ["4,5 V", "2,25 mA", "10,13 mW"]
    assert bench.setField("value", "4k7") and bench.sketch.part("R1").tail == "4k7"
    assert not bench.setField("value", "cuatro") and bench.sketch.part("R1").tail == "4k7" and bench.circuit["message"]
    assert bench.rename("Rserie") and bench.here["ref"] == "Rserie"
    assert not bench.rename("R2") and not bench.rename("C3")
    bench.wants("I(Rserie)")
    _wait(bench)
    assert bench.answer["ask"] == "I(Rserie)" and not bench.answer["error"] and any(c["on"] for c in bench.here["chips"])
    bench.duplicate()
    assert bench.here["ref"] == "R1"
    bench.remove()
    assert bench.here["what"] == "" and bench.sketch.part("R1") is None


def test_two_nodes_and_the_table(bench):
    bench.click(4.5, 3)
    assert bench.here["title"] == "Nodo a"
    bench.click(19.5, 3, True)                                      # la patilla de R3 que da a c
    assert bench.here["title"] == "a → c" and "Thevenin(a,c)" in [c["ask"] for c in bench.here["chips"]]
    assert bench.table["balance"].endswith("cuadra exacto.") and len(bench.table["parts"]) == 6
    bench.pick("V1", "")
    assert bench.here["big"][2]["label"] == "Potencia (entrega)"


def test_device_model_and_switch_fields(bench):
    bench.example("bjt")
    _wait(bench)
    bench.pick("Q1", "")
    assert "V_BE" in bench.here["more"] and bench.here["note"].startswith("Colector en c")
    before = bench.here["big"][1]["value"]
    assert bench.setField("model", "NPN(Bf=200)")
    _wait(bench)
    assert ".model QN NPN(Bf=200)" in bench.text and bench.here["big"][1]["value"] != before
    assert not bench.setField("model", "???")
    bench.example("opamp")
    _wait(bench)
    bench.pick("O1", "")
    assert bench.setField("gain", "1e4") and bench.here["ref"] == "E1" and "E1 out 0 0 n 1e4" in bench.text
    assert bench.setField("gain", "") and bench.here["ref"] == "O1"
    bench.setText("V1 a 0 5\nS1 a b abierto cerrado\nR1 b 0 1k")
    _wait(bench)
    bench.pick("S1", "")
    assert bench.here["big"][1]["value"] == "5 mA" and bench.setField("1", "abierto")
    _wait(bench)
    assert "S1 a b abierto abierto" in bench.text


def test_dragging_moves_and_undo_brings_back(bench):
    assert bench.press(16, 3)                                     # R3
    bench.drag(16, 1.2)
    bench.drag(16, 0.1)
    assert bench.drop() and bench.sketch.part("R3").pins["1"] == (12, 0)
    _wait(bench)
    assert _texts(bench)["V(b)"] == "7,5 V"
    bench.undo()
    assert bench.sketch.part("R3").pins["1"] == (12, 3)
    bench.press(16, 3)
    bench.drag(16.2, 3.1)
    assert not bench.drop()                                       # un clic que tiembla no es mover


def test_try_first_and_step_by_step(bench):
    bench.setFirst(True)
    assert all(a["hidden"] and not a["text"] for a in bench.answers) and bench.answer["steps"] == [] and bench.figure is None
    bench.attempt("7,5 A")
    assert not bench.answer["attempt"]["ok"] and bench.answer["hidden"]
    bench.attempt("-7,5 V")
    assert "signo" in bench.answer["attempt"]["text"] and bench.answer["hidden"]
    bench.attempt("7,5 V")
    assert bench.answer["attempt"]["ok"] and not bench.answer["hidden"] and bench.answers[1]["hidden"]
    bench.setStepped(True)
    assert len(bench.answer["steps"]) == 1
    left = bench.answer["left"]
    bench.nextStep()
    assert bench.answer["left"] == left - 1
    bench.show(1)
    bench.reveal()
    assert bench.answers[1]["text"].startswith("375 µA")


def test_methods_letters_and_tolerances(bench):
    bench.compare()
    _wait(bench)
    assert sum(r["usable"] for r in bench.comparison) >= 3
    bench.setMethod("MALLAS")
    _wait(bench)
    assert bench.answers[0]["method"] == "Método de mallas" and bench.answers[0]["text"] == "7,5 V" and bench.comparison == []
    bench.spread("5")
    _wait(bench)
    assert bench.tolerance["rows"][0]["ref"] == "R1" and bench.tolerance["low"]
    bench.spread("mucho")
    assert bench.tolerance["error"]
    bench.setMethod("")
    bench.setLetters(True)
    _wait(bench)
    assert "R1" in bench.answers[0]["text"]


def test_curves_become_figures(bench):
    bench.example("rc")
    _wait(bench)
    axes, curves, cursors = bench.figure
    assert axes.unidad_x == "s" and len(curves[0].puntos) == 241 and cursors[0].etiqueta == "τ = 1 ms"
    bench.show(3)
    axes, curves, cursors = bench.figure
    assert axes.x_log and [c.eje for c in curves] == ["izq", "der"] and cursors[0].etiqueta == "f_c = 159,2 Hz"


def test_statement(bench):
    bench.interpret(*qml_bench.STATEMENT)
    _wait(bench)
    assert set(_texts(bench)) == {"V(b)", "I(R3)"} and bench.statement["read"] and bench.sketch.part("R3") is not None
    bench.interpret("Nada que calcular", "R1 a b")
    assert bench.statement["error"]


def test_the_wiring_of_the_example_is_not_the_one_of_another_statement(bench):
    bench.interpret("Una pila de 9 V alimenta dos resistencias de 100 Ω y 200 Ω en serie. Calcula la intensidad.", qml_bench.STATEMENT[1])
    _wait(bench)
    assert bench.statement["wiring"] == "" and not bench.statement["error"] and bench.answers[0]["text"].startswith("30 mA")
    assert bench.sketch.part("R2") is not None and bench.statement["read"][-1].startswith("Unión: R1 + R2")


def test_files(bench, monkeypatch, tmp_path):
    source = tmp_path / "filtro.cir"
    source.write_text("Filtro\nV1 in 0 AC 1\nR1 in out 1k\nC1 out 0 1u\n.end\n", encoding="utf-8")
    bench.bringFile(str(source))
    _wait(bench)
    assert "3 elementos y 2 nodos" in bench.circuit["message"] and bench.sketch.part("C1") is not None
    bad = tmp_path / "malo.cir"
    bad.write_text("no es un circuito\n", encoding="utf-8")
    before = bench.text
    bench.bringFile(str(bad))
    assert "No se ha podido leer" in bench.circuit["message"] and bench.text == before
    for kind, _title, end in qml_bench.EXPORTS:
        out = tmp_path / f"x.{end}"
        monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, _o=str(out): (_o, ""))
        bench.export(kind)
        assert out.stat().st_size > 20
    bench.blank()
    bench.export("table")
    assert "No se ha podido exportar" in bench.circuit["message"]


def test_save_open_and_replace(bench, core):  # noqa: F811
    assert not bench.save("", "x", "") and bench.formError
    assert bench.save("Prácticas", "Puente", "v inicial") and bench.circuit["saved"] == "Prácticas · Puente"
    assert core.engineering.repo.circuits_of("Prácticas") == ["Puente"]
    drawn = bench.sketch.copy()
    bench.example("rc")
    assert bench.exists("Prácticas", "Puente") and not bench.exists("Prácticas", "Otro")
    bench.do("open|Prácticas|Puente")
    _wait(bench)
    assert bench.sketch == drawn and _texts(bench)["V(b)"] == "7,5 V" and not bench.exists("Prácticas", "Puente")
    assert not bench.openSaved("Prácticas", "nada") and "no hay" in bench.circuit["message"]


def test_without_data_the_screen_still_solves(qapp):
    b = BenchBridge(qml_nav.Nav())
    b.start()
    _wait(b)
    assert _texts(b)["V(b)"] == "7,5 V" and not b.store["can"]


# -- pantalla --------------------------------------------------------------------------------------
@pytest.mark.parametrize(("w", "h", "theme"), [(1440, 900, {}), (1100, 800, {"mode": "dark"}), (800, 900, {}), (480, 800, {"contrast": "high"}), (390, 800, {})])
def test_fits_with_every_card_open(opened, w, h, theme):
    widget, _nav, b = opened(w, h, **theme)
    for key in ("puente", "bjt", "rc"):
        b.example(key)
        _wait(b)
        b.pick(b.sketch.parts[-1].ref, "")
        if b.answer["canCompare"]:
            b.compare()
            _wait(b)
            b.spread("5")
            _wait(b)
        for tab in range(3):
            b.setTab(tab)
            QTest.qWait(30)
            assert not _overflowing(_page(widget))


def _on_sheet(widget, b, x: float, y: float) -> QPoint:
    """El píxel de la ventana de un punto de la rejilla."""
    page = _named(widget, "sheetMouse").parentItem()
    k, step = page.property("k"), b.drawing["step"]
    return page.mapToScene(QPointF(page.property("ox") + x * step * k, page.property("oy") + y * step * k)).toPoint()


def test_mouse_and_keyboard_on_the_drawing(opened):
    widget, _nav, b = opened()
    QTest.mouseClick(widget, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, _on_sheet(widget, b, 16.5, 3))
    assert b.here["ref"] == "R3" and _named(widget, "sheet").hasActiveFocus()
    QTest.keyClick(widget, Qt.Key.Key_Up)
    assert b.sketch.part("R3").pins["1"] == (12, 2)
    QTest.keyClick(widget, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert b.sketch.part("R3").pins["1"] == (12, 3)
    QTest.keyClick(widget, Qt.Key.Key_C)
    assert b.circuit["tool"] == "C"
    for p in ((14, 6), (19, 6)):
        QTest.mouseClick(widget, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, _on_sheet(widget, b, *p))
    assert b.sketch.part("C1").pins == {"1": (14, 6), "2": (19, 6)}
    QTest.keyClick(widget, Qt.Key.Key_Escape)
    QTest.keyClick(widget, Qt.Key.Key_Delete)
    assert b.circuit["tool"] == "sel" and b.sketch.part("C1") is None
    _wait(b)


def test_typing_an_answer_and_a_question(opened):
    widget, _nav, b = opened(1440, 2600)
    given = _named(widget, "given")
    given.forceActiveFocus()
    QTest.keyClicks(widget, "7.5")
    QTest.keyClick(widget, Qt.Key.Key_Return)
    assert b.answer["attempt"]["ok"] and _named(widget, "verdict").property("text") == "✓ Correcto."
    line = _named(widget, "askLine")
    line.forceActiveFocus()
    line.setProperty("text", "V(c)")
    QTest.keyClick(widget, Qt.Key.Key_Return)
    _wait(b)
    assert _texts(b) == {"V(c)": "7,125 V"} or list(_texts(b)) == ["V(c)"]
    _click(widget, _named(widget, "example:rc"))
    _wait(b)
    assert b.circuit["example"] == "rc" and _named(widget, "answerPlot").property("visible")


def test_editing_a_field_keeps_the_focus(opened):
    widget, _nav, b = opened(1440, 1600)
    b.pick("R1", "")
    QTest.qWait(30)
    value = _named(widget, "field:value")
    value.forceActiveFocus()
    QTest.keyClick(widget, Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
    QTest.keyClicks(widget, "5k")
    QTest.keyClick(widget, Qt.Key.Key_Return)
    _wait(b)
    assert b.sketch.part("R1").tail == "5k" and _named(widget, "field:value").hasActiveFocus()


def test_save_from_the_dialog(opened, core):  # noqa: F811
    widget, _nav, b = opened()
    _named(widget, "circuitCard").metaObject().invokeMethod(_named(widget, "circuitCard"), "saving")
    QTest.qWait(300)
    dialog = _page(widget).findChild(QObject, "saveDialog")
    assert dialog.property("opened")
    _named(widget, "saveName").setProperty("text", "Puente")
    _named(widget, "saveNew").setProperty("text", "Prácticas")
    _click(widget, _named(widget, "formSave"))
    QTest.qWait(300)
    assert not dialog.property("opened") and core.engineering.repo.circuits_of("Prácticas") == ["Puente"]


def test_opened_from_the_palette_and_a_project(opened):
    _widget, nav, b = opened()
    nav.go("home")
    nav.go("do:engineering/circuits|example|rlc")
    _wait(b)
    assert nav.current == ROUTE and b.circuit["example"] == "rlc"
    nav.go("do:engineering/circuits|blank")
    _wait(b)
    assert b.circuit["empty"]
    assert {f"do:{ROUTE}|blank"} <= {a[2] for a in __import__("academic_core.ui.qml_palette", fromlist=["ACTIONS"]).ACTIONS}
    assert len(X.TITLES) == 17


def test_a_failed_check_goes_to_the_error_notebook(bench):
    from academic_core.ui.qml_errors import ErrorsBridge
    before = bench.text
    bench.attempt("no sé")
    assert bench.core.error_notebook.all() == []
    bench.attempt("-7,5 V")
    assert "Cuaderno de errores" in bench.answer["attempt"]["text"]
    book = ErrorsBridge(bench.nav)
    book.load()
    book.open(bench.core.error_notebook.all()[0].key)
    route = book.detail["route"]
    assert book.detail["opens"] == "Abrir en Resolver" and book.detail["method"]
    bench.blank()
    bench.do(route.partition("|")[2])
    _wait(bench)
    assert bench.text == before and bench.asks == ["V(b)"] and _texts(bench)["V(b)"] == "7,5 V"


def test_ac_with_a_transistor_from_the_screen(bench):
    bench.example("bjt")
    bench.asks = []
    bench.ask("V(c)@1kHz")
    _wait(bench)
    assert not bench.answers[-1]["error"] and "V" in bench.answers[-1]["text"]


def test_continue_says_which_circuit(bench):
    from academic_core.application import circuit_examples as X
    from academic_core.ui import state_store
    bench.example("bjt")
    _wait(bench)
    said = state_store.work_of("engineering/circuits")
    assert said.startswith(X.TITLES["bjt"])
    assert bench.asks[0] in said and state_store.work_of("engineering/lab") == said and state_store.work_of("engineering/signals") == ""
    bench.blank()
    assert state_store.work_of("engineering/circuits") == ""


def test_drawing_without_a_mouse(opened):
    """Todo lo que se hace con clics, solo con teclas: elegir una pieza, poner otra y tirar un cable."""
    widget, _nav, b = opened()
    canvas, sheet = _named(widget, "canvas"), _named(widget, "sheet")
    sheet.forceActiveFocus()

    def go(x, y):
        if not canvas.property("keyed"):
            QTest.keyClick(widget, Qt.Key.Key_Right)        # la primera señala el centro
        at = canvas.property("cell")
        for n, less, more in ((x - at.x(), Qt.Key.Key_Left, Qt.Key.Key_Right), (y - at.y(), Qt.Key.Key_Up, Qt.Key.Key_Down)):
            for _ in range(int(abs(n))):
                QTest.keyClick(widget, more if n > 0 else less)
        assert (canvas.property("cell").x(), canvas.property("cell").y()) == (x, y)

    go(16, 3)
    assert "R3" in canvas.property("under")["tip"]
    QTest.keyClick(widget, Qt.Key.Key_Return)
    assert b.here["ref"] == "R3"
    QTest.keyClick(widget, Qt.Key.Key_Up)                   # elegida, las flechas la mueven
    assert b.sketch.part("R3").pins["1"] == (12, 2)
    QTest.keyClick(widget, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    QTest.keyClick(widget, Qt.Key.Key_Escape)
    QTest.keyClick(widget, Qt.Key.Key_C)
    go(14, 6)
    QTest.keyClick(widget, Qt.Key.Key_Return)
    QTest.keyClick(widget, Qt.Key.Key_Right, Qt.KeyboardModifier.ShiftModifier)
    QTest.keyClick(widget, Qt.Key.Key_Space)
    assert b.sketch.part("C1").pins == {"1": (14, 6), "2": (19, 6)}
    for _ in range(400):                                    # ampliado, lo señalado no se sale de la vista ni del dibujo
        QTest.keyClick(widget, Qt.Key.Key_Right)
    canvas.zoomBy(3)
    QTest.keyClick(widget, Qt.Key.Key_Down)
    at = _on_sheet(widget, b, canvas.property("cell").x(), canvas.property("cell").y())
    left = canvas.mapToScene(QPointF(0, 0))
    assert left.x() <= at.x() <= left.x() + canvas.width() and left.y() <= at.y() <= left.y() + canvas.height()
    _wait(b)
