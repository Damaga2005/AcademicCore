# SPDX-License-Identifier: MIT
"""UI-9: la pantalla de Física."""

from __future__ import annotations

import json

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_sim import _named as _all  # noqa: E402
from test_qml_sim import _pause, _wait  # noqa: E402
from test_qml_subjects import _click, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.application import physics_desk as P  # noqa: E402
from academic_core.ui import qml_nav  # noqa: E402
from academic_core.ui.qml_physics import PhysicsBridge, axis, scaled  # noqa: E402
from academic_core.ui.qml_physics_correct import PhysicsCorrectBridge  # noqa: E402
from academic_core.ui.qml_physics_play import PhysicsPlayBridge  # noqa: E402

RANGE = "alcance_maximo_x_max_m"


def _named(widget, name):
    return _all(widget, name)[0]


@pytest.fixture
def pair(qapp, own_state):  # noqa: F811
    nav = qml_nav.Nav(core=None)
    desk = PhysicsBridge(nav)
    play = PhysicsPlayBridge(nav, desk)
    desk.start()
    _wait(desk)
    yield desk, play
    play.leave()
    desk.leave()


@pytest.fixture
def opened(screen):  # noqa: F811
    def open_(w=1440, h=900, **theme):
        widget, nav = screen("home", w, h, **theme)
        nav.go("learn/physics")
        QTest.qWait(50)
        physics = widget.rootContext().contextProperty("physics")
        _wait(physics)
        QTest.qWait(80)
        return widget, nav, physics
    return open_


def _settle(bridge):
    """Como ``_wait``, pero deja que acabe en error."""
    for _ in range(300):
        _pause(10)
        if not bridge.busy:
            break


def _value(desk, key):
    return next(r.value for r in desk.found.rows if r.key == key)


def test_axis_units():
    assert axis("t (s)") == ("t", "s") and axis("m (kg)") == ("m (kg)", "") and axis("r") == ("r", "")
    assert scaled("θ", "°") == ("θ (°)", "")


def test_it_opens_solved(pair):
    desk, _play = pair
    v = desk.view
    assert v["ready"] and v["seal"]["id"] == "ok" and len(v["kpis"]) == 4 and v["steps"]
    assert desk.written == {"stale": False, "bad": ""}


def test_typing_marks_the_result_as_old_until_solved(pair):
    desk, _play = pair
    before = _value(desk, RANGE)
    desk.typed("v0", "144 km/h")
    assert desk.written["stale"] and _value(desk, RANGE) == before
    desk.solve()
    _wait(desk)
    assert not desk.written["stale"] and _value(desk, RANGE) == pytest.approx(before * 4)
    desk.typed("v0", "40 kg")
    assert "kg" in desk.written["bad"]
    desk.solve()
    assert desk.view["error"] and _value(desk, RANGE) == pytest.approx(before * 4)


def test_a_statement_fills_the_form_and_says_what_it_did_not_say(pair):
    desk, _play = pair
    desk.detect("Un proyectil se lanza a 72 km/h con un ángulo de 30°. Pesa 3 kg")
    g = desk.guess
    assert g["found"] and g["spare"] == "3 kg" and g["taken"][0]["from"] == "72 km/h" and "Gravedad" in "; ".join(g["missing"])
    desk.accept()
    _wait(desk)
    notes = {f["path"]: f["note"] for part in desk.ask["groups"] for f in part["fields"]}
    assert notes["v0"] == "del enunciado" and notes["g"] == "del ejemplo" and desk.ask["sampled"]
    assert not desk.guess["found"]
    desk.detect("¿Qué hay de comer?")
    assert desk.guess["missed"]


def test_changing_the_case_keeps_what_is_yours(pair):
    desk, _play = pair
    desk.typed("g", "1,62")
    desk.pickCase("caida_libre" if "caida_libre" in dict(P.casos(desk.ask["op"])) else desk.ask["cases"][3]["id"])
    _wait(desk)
    fields = {f["path"]: f["value"] for part in desk.ask["groups"] for f in part["fields"]}
    assert fields["g"] == "1,62"


def test_rows_grow_and_shrink(pair):
    desk, _play = pair
    desk.choose("potencial_sistema_carregues_puntuals")
    _wait(desk)
    head = next(g for g in desk.ask["groups"] if g["path"])
    assert head["count"] == 2
    desk.more(head["path"])
    assert next(g for g in desk.ask["groups"] if g["path"])["count"] == 3 and desk.written["stale"]
    desk.fewer(head["path"], 0)
    desk.fewer(head["path"], 0)
    assert next(g for g in desk.ask["groups"] if g["path"])["count"] == 1


def test_every_operation_opens_without_core(pair):
    desk, _play = pair
    for i, op in enumerate(sorted(P.TITLES)):
        if i % 9 == 0:                                      # una de cada nueve; todas se resuelven en test_physics_desk
            desk.choose(op)
            _wait(desk)
            assert desk.view["ready"] and not desk.view["error"], op
            assert desk.ask["groups"] and desk.plotAbout is not None
            _ = desk.plot


def test_state_survives(pair, qapp):
    desk, _play = pair
    desk.typed("v0", "33")
    desk.solve()
    _wait(desk)
    other = PhysicsBridge(qml_nav.Nav(core=None))
    fields = {f["path"]: f["value"] for part in other.ask["groups"] for f in part["fields"]}
    assert fields["v0"] == "33" and len(other.recent) == 2


def test_a_link_opens_its_problem(pair):
    desk, _play = pair
    entry = P.datos(*("calculadora_cinematica_mru_mrua_parabolico", "tiro_parabolico")) | {"v0": 7.0}
    desk.do(json.dumps(["calculadora_cinematica_mru_mrua_parabolico", "tiro_parabolico", entry]))
    _wait(desk)
    assert _value(desk, "altura_maxima_y_max_m") == pytest.approx((7 * 2 ** -0.5) ** 2 / (2 * entry["g"]))


def test_playing(pair):
    desk, play = pair
    play.open(True)
    _wait(play)
    assert play.plot is not None and play.view["path"] == "v0" and play.view["note"]
    play.write("lo", "50")
    play.write("hi", "10")
    _settle(play)
    assert "menor" in play.view["error"]
    play.pick("seek")
    play.pickPath("angulo_deg")
    play.pickResult(RANGE)
    play.write("target", "30")
    _wait(play)
    assert len(play.view["answers"]) == 2
    play.write("target", "1 km")
    _wait(play)
    assert not play.view["answers"] and "no hay ningún valor" in play.view["note"]
    play.write("target", "30")
    _wait(play)
    play.use(0)
    _wait(desk)
    assert _value(desk, RANGE) == pytest.approx(30, rel=1e-9)
    play.pick("spread")
    play.write("±v0", "2 %")
    _wait(play)
    assert next(r for r in play.view["table"] if r[0] == "Alcance")[1:3] == ["30,0 ± 1,2 m", "4 %"]


def test_another_problem_forgets_the_play(pair):
    desk, play = pair
    play.open(True)
    _wait(play)
    desk.choose("potencial_sistema_carregues_puntuals")
    _wait(desk)
    _wait(play)
    assert play.view["path"] == "cargas.0.q" and not play.view["error"]


def test_correcting_by_hand(pair, qapp):
    desk, _play = pair
    fix = PhysicsCorrectBridge(desk.nav, desk)
    fix.check()                                             # sin nada escrito no hace nada
    assert not fix.busy and not fix.view["ready"]
    fix.hint()
    _wait(fix)
    assert fix.view["hint"].startswith("Calcula ") and not fix.view["lines"]
    fix.fill()
    assert "Altura máxima = " in fix.text
    fix.write("Altura máxima = 3 m")
    fix.fill()
    assert fix.text == "Altura máxima = 3 m"                # no pisa lo escrito
    fix.check()
    _wait(fix)
    assert [x["kind"] for x in fix.view["lines"]] == ["bad"] and fix.view["verdict"]["text"] == "Mal"
    again = PhysicsCorrectBridge(desk.nav, desk)            # se guarda con su problema
    assert again.text == fix.text
    desk.solve()                                            # mismos datos u otros: lo escrito sigue, la corrección no
    _wait(desk)
    assert fix.text == "Altura máxima = 3 m" and not fix.view["ready"]
    desk.choose("ciclo_carnot")
    _wait(desk)
    assert fix.text == ""


# ---------------------------------------------------------------- la pantalla

def test_from_the_statement_to_the_report(opened):
    widget, _nav, physics = opened(h=1600)
    _click(widget, _named(widget, "physTry:1"))
    assert _named(widget, "physGuess").property("visible")
    _click(widget, _named(widget, "physAccept"))
    _wait(physics)
    assert "lente" in physics.ask["name"].lower()
    _click(widget, _named(widget, "physCopy"))
    assert QGuiApplication.clipboard().text() == P.report(physics.found)


def test_a_network_is_opened_in_circuits(opened):
    widget, nav, physics = opened(h=1600)
    physics.detect("Una resistencia de 4 Ω está en serie con el paralelo de 6 Ω y 12 Ω, todo conectado a 24 V. Halla la corriente total.")
    _pause(100)
    assert not _all(widget, "physGuess") and not _all(widget, "physMissed")
    bench = widget.rootContext().contextProperty("bench")
    _click(widget, _named(widget, "physToCircuits"))
    for _ in range(100):                                    # el cálculo empieza al abrirse la pantalla
        _pause(50)
        if bench.answers:
            break
    assert nav.current == "engineering/circuits" and bench.answers[0]["text"].startswith("3 A")


def test_enter_solves_and_keeps_the_field(opened):
    widget, _nav, physics = opened(h=1200)
    field = _named(widget, "phys:v0")
    field.forceActiveFocus()
    field.setProperty("text", "")
    QTest.keyClicks(widget, "10")
    QTest.keyClick(widget, Qt.Key_Return)
    _wait(physics)
    assert field.property("activeFocus")
    assert _value(physics, RANGE) == pytest.approx(100 / P.at(physics.found.entry, "g"))


def test_the_catalogue_opens_what_you_search(opened):
    widget, _nav, physics = opened()
    _click(widget, _named(widget, "physChange"))
    QTest.qWait(50)
    QTest.keyClicks(widget, "carnot")
    assert physics.catalog["count"] >= 1
    QTest.keyClick(widget, Qt.Key_Return)
    _wait(physics)
    assert physics.view["place"] == "desk" and "carnot" in physics.ask["name"].lower()


@pytest.mark.parametrize("width", [390, 1440])
def test_correcting_on_screen(opened, width):
    widget, _nav, _physics = opened(width, 1500)
    fix = widget.rootContext().contextProperty("physfix")
    card = _named(widget, "physCorrect")
    card.setProperty("open", True)
    _named(widget, "physWork").setProperty("text", "v0y = 20·sen(45) = 14,14 m/s\nAltura máxima = 14,14²/9,8 = 20,4 m\nno sé seguir")
    assert _named(widget, "physCheck").property("enabled")
    fix.check()
    _wait(fix)
    fix.hint()
    _wait(fix)
    fix.hint()
    _wait(fix)
    QTest.qWait(50)
    assert [x["kind"] for x in fix.view["lines"]] == ["ok", "bad", "unread"]
    assert _named(widget, "physTip").property("text").startswith("Calcula ")
    assert _overflowing(_page(widget)) == []


@pytest.mark.parametrize("width", [560, 1440])
def test_nothing_overflows(opened, width):
    widget, _nav, physics = opened(width, 1500)
    _named(widget, "physPlay").setProperty("open", True)
    for op in ("potencial_sistema_carregues_puntuals", "distribucion_maxwell_boltzmann_velocidades", "equilibrio_general_3d"):
        physics.choose(op)
        _wait(physics)
        for tab in physics.view["tabs"]:
            physics.show(tab["id"])
            QTest.qWait(30)
            assert _overflowing(_page(widget)) == [], (op, tab["id"])
    physics.go("all")
    QTest.qWait(50)
    assert _overflowing(_page(widget)) == []


@pytest.mark.parametrize("theme", [{"mode": "dark"}, {"contrast": "high"}])
def test_other_themes(opened, theme):
    _widget, _nav, physics = opened(**theme)
    assert physics.view["ready"]


@pytest.mark.parametrize("width, theme", [(560, {}), (1440, {"mode": "dark"})])
def test_the_drawing_labels_are_all_readable(screen, width, theme):  # noqa: F811
    """Cada rótulo del dibujo cabe entero, sin pisar a otro."""
    from academic_core.application.physics_desk import datos
    from academic_core.application.physics_sketches import OPS

    widget, _nav = screen("learn/physics", width, 1200, **theme)
    physics = widget.rootContext().contextProperty("physics")
    drawn = [(op, case) for op in OPS for case in [v for v, _t in P.casos(op)] or [""] if P.solve(op, datos(op, case), case).sketch]
    assert len(drawn) == 523 and {op for op, _case in drawn} == set(OPS)
    for op, case in drawn:
        physics.take(op, case, datos(op, case))
        _wait(physics)
        QTest.qWait(60)
        widget.grab()
        item = _named(widget, "physSketch")
        wanted = [i.text for i in physics.sketch.items if i.text]
        assert item.property("visible") and sorted(t for t, _b in item.labels) == sorted(wanted), (op, case)
        for k, (text, box) in enumerate(item.labels):
            assert box.left() >= 0 and box.right() <= item.width() + 1 and box.top() >= 0 and box.bottom() <= item.height() + 1, (op, case, text)
            assert not any(box.intersects(o.adjusted(2, 3, -2, -3)) for _t, o in item.labels[:k]), (op, case, text)
    assert _overflowing(_page(widget)) == []


def test_every_formula_of_every_case_can_be_drawn(qapp):
    """Con una orden que el dibujante no conoce, la línea del desarrollo saldría en blanco."""
    from academic_core.application.physics_catalog import TITLES
    from academic_core.ui.formula import layout

    seen = 0
    for op in TITLES:
        for case in [v for v, _t in P.casos(op)] or [""]:
            for step in P.solve(op, P.datos(op, case), case).steps:
                for line in step["lines"]:
                    assert layout(line, 18, 600).width > 5, (op, case, line)
                    seen += 1
    assert seen > 500


def test_the_result_says_first_what_is_asked(pair):
    bridge = pair[0]
    bridge.take("calculadora_dinamica_newton_general", "", P.datos("calculadora_dinamica_newton_general", ""))
    _wait(bridge)
    assert [k["name"] for k in bridge.view["kpis"]] == ["Sentido del movimiento", "Aceleración", "Fuerza normal", "Fuerza de rozamiento real"]
    bridge.take("colision_dos_cuerpos_1d", "", P.datos("colision_dos_cuerpos_1d", ""))
    _wait(bridge)
    assert [k["name"] for k in bridge.view["kpis"]][:2] == ["Velocidad final v₁", "Velocidad final v₂"] and bridge.view["kpis"][3]["value"] == "0 J"


def test_a_question_about_a_datum_shows_the_answer_and_where_it_comes_from(pair):
    desk, _play = pair
    desk.detect("Un péndulo tiene un periodo de 2 s. ¿Qué longitud tiene?")
    g = desk.guess
    assert g["answer"].endswith("= 0,993621 m") and "«Periodo» sale 2 s" in g["since"] and g["leans"] == ""
    desk.accept()
    _wait(desk)
    notes = {f["path"]: f["note"] for part in desk.ask["groups"] for f in part["fields"]}
    assert notes["longitud_pendulo_L_m"] == "hallado" and notes["t_s"] == "del ejemplo"
    desk.detect("Un proyectil se lanza a 72 km/h con un ángulo de 30°")
    assert desk.guess["answer"] == ""


def test_a_whole_exercise_is_solved_part_by_part(pair):
    desk, _play = pair
    desk.detect("Un coche que va a 90 km/h frena con una aceleración de 5 m/s². Calcule:\n a) La distancia que recorre hasta pararse.\n b) El tiempo que tarda en pararse.\n c) ¿De qué color es?")
    g = desk.guess
    assert [(p["label"], p["on"], p["done"]) for p in g["parts"]] == [("a", True, False), ("b", False, False), ("c", False, False)] and g["found"]
    desk.accept()
    _wait(desk)
    assert desk.view["kpis"][0]["value"].startswith("62,5")
    g = desk.guess
    assert g["parts"][0]["done"] and not g["found"] and not g["missed"] and g["typed"]       # el enunciado se queda
    desk.part(1)
    desk.accept()
    _wait(desk)
    assert desk.view["kpis"][0]["value"].startswith("5 s")
    desk.forget()
    assert not desk.guess["parts"] and not desk.guess["typed"]
    desk.detect("Un péndulo tiene un periodo de 2 s. ¿Qué longitud tiene?")
    assert not desk.guess["parts"] and desk.guess["found"]
