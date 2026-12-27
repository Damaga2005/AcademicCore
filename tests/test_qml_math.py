# SPDX-License-Identifier: MIT
"""UI-8: la pantalla de Matemáticas y las fórmulas dibujadas."""

from __future__ import annotations

import json
import math

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_sim import _named as _all  # noqa: E402
from test_qml_sim import _wait  # noqa: E402
from test_qml_subjects import _click, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.application.math_text import pretty  # noqa: E402
from academic_core.application import math_catalog as K  # noqa: E402
from academic_core.application import math_solver as M  # noqa: E402
from academic_core.ui import formula, qml_nav, state_store  # noqa: E402
from academic_core.ui.qml_math import MathBridge, pieces, window  # noqa: E402


def _named(widget, name):
    return _all(widget, name)[0]


def _bridge():
    b = MathBridge(qml_nav.Nav(core=None))
    b.start()
    _wait(b)
    return b


@pytest.fixture
def opened(screen):  # noqa: F811
    def open_(w=1440, h=900, **theme):
        widget, nav = screen("home", w, h, **theme)
        nav.go("learn/math")
        QTest.qWait(50)
        maths = widget.rootContext().contextProperty("maths")
        _wait(maths)
        QTest.qWait(80)
        return widget, nav, maths
    return open_


# ---------------------------------------------------------------- fórmulas

def test_every_formula_of_the_catalog_is_drawn(qapp):
    from academic_core.application.math_entry import statement
    seen = [statement(o, e) for o in K.shown() for _n, e in K.examples(o)]
    assert sum(map(bool, seen)) > 150
    for tex in filter(None, seen):
        lay = formula.layout(tex, 20, 600)
        assert 0 < lay.width and 0 < lay.height


@pytest.mark.parametrize("op", K.shown())
def test_the_steps_are_drawn_too(qapp, op):
    for i in range(len(K.examples(op))):
        s = M.solve(op, K.examples(op)[i][1])
        for tex in [r["tex"] for r in s.rows] + [p["tex"] for p in s.steps]:
            if tex:
                formula.layout(tex, 20, 600)


def test_a_formula_leaves_ink_and_fits(qapp):
    lay = formula.layout(r"\int_{0}^{1} \frac{x^{2}}{\sqrt{x + 1}}\,\mathrm{d}x = \begin{pmatrix}1 & 2 \\ 3 & 4\end{pmatrix}", 24, 900)
    img = QImage(math.ceil(lay.width) + 40, math.ceil(lay.height) + 40, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.white)
    p = QPainter(img)
    lay.paint(p, QColor("black"), 20, 20)
    p.end()
    ink = [(x, y) for x in range(img.width()) for y in range(img.height()) if img.pixelColor(x, y).lightness() < 128]
    assert len(ink) > 200
    assert min(x for x, _y in ink) >= 17 and max(x for x, _y in ink) <= lay.width + 23 and min(y for _x, y in ink) >= 17 and max(y for _x, y in ink) <= lay.height + 23


def test_a_long_formula_breaks_and_an_unknown_one_is_refused(qapp):
    long = " + ".join(f"x^{{{k}}}" for k in range(30))
    assert formula.layout(long, 20, 300).width <= 300 < formula.layout(long, 20, 0).width
    for bad in (r"\nada{x}", r"\frac{1}", "{x"):
        with pytest.raises(ValueError):
            formula.layout(bad, 20, 0)


@pytest.mark.parametrize("text, shown", [("x^2*y", "x²·y"), ("2*pi", "2·π"), ("e^(-x)", "e⁻ˣ"), ("x^(a/b)", "x^(a/b)"), ("∫_0^1 (x + -x^2)", "∫₀¹ (x − x²)"), ("a <= b", "a ≤ b"), ("pista", "pista")])
def test_text_that_reads_as_mathematics(text, shown):
    assert pretty(text) == shown


# ---------------------------------------------------------------- puente

def test_it_opens_solved(qapp):
    b = _bridge()
    assert b.view["ready"] and b.ask["name"] == "Derivar" and b.view["seal"]["id"] == "ok" and b.steps["total"] > 1 and b.plot


def test_typing_marks_it_stale_until_solved(qapp):
    b = _bridge()
    b.choose("integrar")
    _wait(b)
    assert not b.written["stale"] and b.view["rows"][0]["show"] == "1/3"
    b.typed("hasta", "2")
    assert b.written["stale"] and b.view["rows"][0]["show"] == "1/3" and "^{2}" in b.written["tex"]
    b.solve()
    _wait(b)
    assert not b.written["stale"] and b.view["rows"][0]["show"] == "8/3"
    b.restore()
    _wait(b)
    assert b.view["rows"][0]["show"] == "1/3"


def test_a_mistake_is_said_and_can_be_mended(qapp):
    b = _bridge()
    b.choose("derivar")
    _wait(b)
    b.typed("", "x^^2")
    b.solve()
    while b.busy:
        QTest.qWait(10)
    assert b.view["error"] and not b.view["ready"] and b.plot is None and b.steps["total"] == 0 and b.marks == {}
    b.typed("", "x^2")
    b.solve()
    _wait(b)
    assert b.view["error"] == "" and b.view["rows"][0]["show"] == "2·x"


def test_changing_operation_while_it_works(qapp):
    b = _bridge()
    b.choose("vectorial")
    b.example(4)
    b.choose("simplificar")
    _wait(b)
    assert b.ask["op"] == "simplificar" and b.view["rows"][0]["show"] == "1" and b.view["error"] == ""


def test_fields_and_text_say_the_same(qapp):
    b = _bridge()
    b.choose("integrar")
    b.typed("hasta", "3")
    b.asText(True)
    assert json.loads(b.ask["raw"])["hasta"] == "3"
    b.typed("", b.ask["raw"].replace('"3"', '"4"'))
    b.asText(False)
    assert {f["key"]: f["value"] for f in b.ask["fields"]}["hasta"] == "4"
    b.asText(True)
    b.typed("", "{mal")
    b.asText(False)
    assert b.ask["asText"] and "JSON" in b.view["error"]


def test_detecting_choosing_another_and_solving(qapp):
    b = _bridge()
    b.detect("∫₀¹ x² dx")
    assert b.guess["name"] == "Integral definida" and [o["text"] for o in b.guess["others"]] == ["Sumas de Riemann"]
    b.other(1)
    assert b.guess["name"] == "Sumas de Riemann"
    b.other(0)
    b.accept()
    _wait(b)
    assert b.ask["op"] == "integrar" and b.view["rows"][0]["show"] == "1/3" and not b.guess["found"]
    b.detect("hola qué tal")
    assert b.guess["missed"] and not b.guess["found"]
    b.accept()
    b.other(7)
    assert b.ask["op"] == "integrar"


def test_an_exam_statement_with_several_questions_is_done_one_by_one(qapp):
    b = _bridge()
    b.detect("Sea f(x)=x³-3x. a) Halle el dominio. b) Calcule la derivada de f(x). c) Obtenga las asíntotas")
    assert b.guess["parts"] and [o["text"][:10] for o in b.guess["others"]] == ["Apartado b", "Apartado c"]
    b.accept()
    _wait(b)
    assert b.ask["op"] == "estudio" and b.guess["why"].startswith("Apartado b")
    b.accept()
    _wait(b)
    assert b.ask["op"] == "derivar" and b.guess["why"].startswith("Apartado c") and b.guess["others"] == []
    b.accept()
    _wait(b)
    assert b.ask["op"] == "estudio" and not b.guess["found"]


def test_linear_programming_shows_the_function_and_room_around_the_vertices(qapp):
    b = _bridge()
    b.detect("maximiza 3x+2y con x+y<=4, x>=0, y>=0")
    b.accept()
    _wait(b)
    assert {"objetivo", "restricciones", "pide"} <= {f["key"] for f in b.ask["fields"]}
    axes, curves, _ = b.plot
    assert axes.x_min < 0 and axes.x_max > 4 and axes.y_min < 0 and axes.y_max > 4 and len(curves[1].puntos) + len(curves) >= 4


def test_the_result_goes_on_to_another_operation(qapp):
    b = _bridge()
    b.choose("derivar")
    _wait(b)                                                 # 3x² + 2
    assert "derivar" not in [s["id"] for s in b.view["send"]]
    b.send("primitiva")
    _wait(b)
    assert b.ask["op"] == "primitiva" and b.view["rows"][0]["show"] in ("x³ + 2·x", "2·x + x³")
    b.send("nada")
    assert b.ask["op"] == "primitiva"


def test_walking_the_steps(qapp):
    b = _bridge()
    b.choose("integrar")
    _wait(b)
    total = b.steps["total"]
    b.go(2)
    assert b.steps["now"]["n"] == 3
    b.go(999)
    assert b.steps["at"] == total - 1
    b.discover(True)
    assert len(b.steps["rows"]) == 1 and b.steps["total"] == total
    b.go(1)
    assert len(b.steps["rows"]) == 2
    b.whole(True)
    assert not b.steps["discover"] and len(b.steps["rows"]) == total
    b.pickLevel("resumen")
    assert 0 < b.steps["total"] < total and b.steps["now"]
    b.pickLevel("nada")
    assert b.steps["level"] == "resumen"


def test_copying(qapp):
    b = _bridge()
    b.choose("resolver")
    b.example(1)
    _wait(b)
    assert b.copy() and QGuiApplication.clipboard().text() == "x = 1\nx = 2"
    assert b.copySteps() and "discriminante" in QGuiApplication.clipboard().text() and "Verificado" in QGuiApplication.clipboard().text()


def test_recent_ones_are_kept_and_come_back(qapp):
    b = _bridge()
    for op in ("integrar", "limite", "integrar"):
        b.choose(op)
        _wait(b)
    assert [r["name"] for r in b.recent][:1] == ["Límite"] and len(b.recent) == 2
    again = _bridge()
    assert again.ask["op"] == "integrar"
    again.again(1)
    _wait(again)
    assert again.ask["op"] == "limite"
    for broken in ("{", "{}", json.dumps({"op": "nada", "level": "paso", "model": 1, "texts": {}})):
        state_store.shell_settings().setValue(MathBridge.KEY, broken)
        assert _bridge().ask["op"] == "derivar"


@pytest.mark.parametrize("op", K.shown())
def test_every_plot_stays_inside_its_axes(qapp, op):
    b = MathBridge(qml_nav.Nav(core=None))
    for _name, entry in K.examples(op):
        b._found = M.solve(op, entry)
        b.figured.emit()
        assert b.view["ready"] and b.steps["total"]
        if b._found.curves:
            axes, curves, _none = b.plot
            assert axes.x_min < axes.x_max and axes.y_min < axes.y_max and curves
            assert all(axes.y_min <= y <= axes.y_max and axes.x_min <= x <= axes.x_max for c in curves for x, y in c.puntos)
            assert all(i < len(curves) for i in b.marks.get("fill", []))
        if b.space:
            assert b.space[0] or b.space[1]


def test_a_pole_does_not_flatten_nor_join_the_curve():
    xs = [i / 50 for i in range(-200, 201)]
    ys = [1 / x if x else math.nan for x in xs]
    lo, hi = window([("", xs, ys, ())])
    assert -20 < lo < -1 and 1 < hi < 20
    runs = pieces(xs, ys, set(), lo, hi)
    assert len(runs) == 2 and all(lo <= y <= hi for r in runs for _x, y in r) and runs[0][-1][0] < 0 < runs[1][0][0]


def test_the_area_is_filled(qapp):
    b = _bridge()
    b.choose("integrar")
    _wait(b)
    i = b.marks["fill"][0]
    area = b.plot[1][i]
    assert area.nombre == "" and area.puntos[0][1] == area.puntos[-1][1] == 0


def _shoelace(points) -> float:
    return abs(sum(float(a[0]) * float(b[1]) - float(b[0]) * float(a[1]) for a, b in zip(points, points[1:] + points[:1], strict=True))) / 2


@pytest.mark.parametrize(("text", "area"), [
    ("maximiza 3x+2y sujeto a x+y<=4; x<=3; x>=0; y>=0", 7.5),       # 8 menos el triángulo de lado 1
    ("área entre x^2 y 2x", 4 / 3),
    ("área de r = 1+cos(θ)", 1.5 * math.pi),
])
def test_the_region_is_shaded(qapp, text, area):
    b = _bridge()
    b.detect(text)
    b.accept()
    _wait(b)
    figure = b.plot[1]
    (i,) = b.marks["shade"]
    assert "fill" not in b.marks and figure[i].nombre == ""          # sin nombre no sale en la leyenda
    assert _shoelace(figure[i].puntos) == pytest.approx(area, rel=1e-3)


def test_no_region_is_invented(qapp):
    b = _bridge()
    b.detect("derivada de x^5")
    b.accept()
    _wait(b)
    assert "shade" not in b.marks


# ---------------------------------------------------------------- pantalla

def test_from_the_keyboard(opened):
    widget, _nav, maths = opened()
    ask = _named(widget, "mathAsk")
    ask.forceActiveFocus()
    QTest.keyClicks(widget, "derivada de x^5")
    QTest.keyClick(widget, Qt.Key.Key_Return)
    QTest.qWait(80)
    assert maths.guess["found"] and _named(widget, "mathGuess").isVisible()
    _click(widget, _named(widget, "mathAccept"))
    _wait(maths)
    QTest.qWait(50)
    assert maths.view["rows"][0]["show"] == "5·x⁴" and ask.property("text") == ""
    field = _named(widget, "math:expr")
    field.forceActiveFocus()
    QTest.keyClick(widget, Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
    QTest.keyClicks(widget, "x^6")
    assert _named(widget, "mathStale").isVisible()
    QTest.keyClick(widget, Qt.Key.Key_Return)
    _wait(maths)
    QTest.qWait(50)
    assert maths.view["rows"][0]["show"] == "6·x⁵" and not _all(widget, "mathStale")
    assert _named(widget, "math:expr").property("activeFocus")  # se puede seguir escribiendo


def test_enter_twice_detects_and_solves(opened):
    widget, _nav, maths = opened()
    _named(widget, "mathAsk").forceActiveFocus()
    QTest.keyClicks(widget, "derivada de x^5")
    QTest.keyClick(widget, Qt.Key.Key_Return)
    assert maths.guess["found"] and maths.view["rows"][0]["show"] != "5·x⁴"
    QTest.keyClick(widget, Qt.Key.Key_Return)
    _wait(maths)
    assert maths.view["rows"][0]["show"] == "5·x⁴"


def test_the_catalog_opens_an_operation(opened):
    widget, _nav, maths = opened()
    _click(widget, _named(widget, "mathChange"))
    QTest.qWait(50)
    assert maths.view["place"] == "all" and maths.catalog["count"] == len(K.shown())
    QTest.keyClicks(widget, "jordan")
    QTest.qWait(50)
    assert 0 < maths.catalog["count"] < 10
    QTest.keyClick(widget, Qt.Key.Key_Return)
    _wait(maths)
    assert maths.view["place"] == "desk" and maths.ask["op"] == "algebra"


def test_the_arrows_walk_the_steps(opened):
    widget, _nav, maths = opened()
    _named(widget, "mathFocus").forceActiveFocus()
    QTest.keyClick(widget, Qt.Key.Key_Right)
    assert maths.steps["at"] == 1
    QTest.keyClick(widget, Qt.Key.Key_End)
    assert maths.steps["at"] == maths.steps["total"] - 1
    QTest.keyClick(widget, Qt.Key.Key_Left)
    assert maths.steps["at"] == maths.steps["total"] - 2


@pytest.mark.parametrize("w", [640, 820, 1024, 1440])
@pytest.mark.parametrize("op", ["integrar", "vectorial", "matlab", "estudio", "campos"])
def test_nothing_overflows(opened, w, op):
    widget, _nav, maths = opened(w, 900)
    maths.choose(op)
    _wait(maths)
    maths.whole(True)
    QTest.qWait(80)
    assert _overflowing(_page(widget)) == []
    maths.show("all")
    QTest.qWait(80)
    assert _overflowing(_page(widget)) == []


@pytest.mark.parametrize("theme", [{"mode": "dark"}, {"contrast": "high"}])
def test_other_themes(opened, theme):
    _widget, _nav, maths = opened(**theme)
    assert maths.view["ready"]


def test_a_table_too_wide_is_made_smaller(qapp):
    from academic_core.ui.qml_formula import Formula
    f = Formula()
    f.setProperty("pixelSize", 18)
    f.setProperty("source", r"\begin{matrix} & 1 & -6 & 11 & -6 & 120 \\ 1 & & 1 & -5 & 6 & 0 \\ & 1 & -5 & 6 & 0 & 120 \end{matrix}")
    full = f.implicitWidth()
    f.setProperty("room", full * 0.8)
    assert f.implicitWidth() <= full * 0.8 + 1
    f.setProperty("room", full * 2)
    assert f.implicitWidth() == full
    f.setProperty("room", 20)                               # hasta donde aún se lee
    assert f.implicitWidth() > full * 0.5


def test_a_wide_matrix_and_a_long_title_on_a_narrow_screen(opened):
    """A 390 px el título pisaba «Cambiar» y la matriz se salía de la tarjeta: ahora el botón va debajo y la matriz se arrastra."""
    widget, _nav, maths = opened(390, 1600)
    maths.detect("e^([11/7 -513/11; 127/13 -119/17]*t)")
    maths.accept()
    maths.solve()
    _wait(maths)
    QTest.qWait(300)
    title, button = _named(widget, "mathTitle"), _named(widget, "mathChange")
    a, b = (i.mapRectToScene(i.boundingRect()) for i in (title, button))
    assert title.property("contentWidth") <= title.width() + 0.5 and not a.intersects(b)
    slides = [s for s in _all(widget, "mathSlide") if s.isVisible()]
    wide = [s for s in slides if s.property("contentWidth") > s.width() + 1]
    assert wide and all(s.property("interactive") and s.clip() for s in wide)


def test_a_limit_at_a_letter_is_not_marked_as_at_infinity():
    from academic_core.ui.qml_math import MathBridge

    m = MathBridge.__new__(MathBridge)
    m._op, m._texts = "limite", {}
    for point, chip in (("a", 0), ("0", 0), ("oo", 1), ("-oo", 1)):
        m._model = {"expr": "1/(x-7)", "var": "x", "punto": point}
        assert m._variant() == chip


def test_the_question_and_how_it_was_read_stay_with_the_answer(own_state):  # noqa: F811
    """«20» a secas no dice de qué: se queda el enunciado y la cuenta que se ha hecho, hasta que cambien los datos."""
    b = _bridge()
    b.detect("¿Cuántos segundos son 2 horas y 15 minutos?")
    b.accept()
    _wait(b)
    v = b.view
    assert v["rows"][0]["text"] == "8100"
    assert v["asked"] == "¿Cuántos segundos son 2 horas y 15 minutos?" and "1 hora = 3600 segundos" in v["read"]
    assert b._recent[0]["q"] == v["asked"]

    b.choose("derivar")                                       # otra cosa: ya no es de ese enunciado
    _wait(b)
    assert (b.view["asked"], b.view["read"]) == ("", "")
    b.again(next(i for i, r in enumerate(b._recent) if r.get("q")))
    _wait(b)
    assert b.view["asked"].startswith("¿Cuántos segundos")
    b.typed(b.ask["fields"][0]["key"], "5*3600")
    b.solve()
    _wait(b)
    assert b.view["rows"][0]["text"] == "18000" and b.view["asked"] == ""


def test_a_bare_formula_does_not_repeat_itself(own_state):  # noqa: F811
    b = _bridge()
    b.detect("x^2 - 4 = 0")
    b.accept()
    _wait(b)
    assert b.view["rows"] and b.view["asked"] == ""


def test_the_question_is_on_the_screen(opened):
    for w, h in ((1440, 900), (390, 844)):
        widget, _nav, maths = opened(w, h)
        maths.detect("¿Cuántos segundos son 2 horas y 15 minutos?")
        maths.accept()
        _wait(maths)
        QTest.qWait(80)
        assert _named(widget, "mathAsked").property("visible") and _named(widget, "mathRead").property("visible")
        assert _overflowing(_page(widget)) == []
