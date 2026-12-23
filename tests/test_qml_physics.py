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
