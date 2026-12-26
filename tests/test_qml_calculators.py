# SPDX-License-Identifier: MIT
"""UI-12: la pantalla «Calculadoras», con todas las del motor."""

from __future__ import annotations

import json

import pytest

pytest.importorskip("PySide6")

from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_sim import _named, _wait  # noqa: E402
from test_qml_subjects import _click, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.application import circuit_tools as T  # noqa: E402
from academic_core.ui import qml_nav, state_store  # noqa: E402
from academic_core.ui.qml_devices import ToolsBridge  # noqa: E402

ROUTE = "engineering/calculators"


def _kit(core):  # noqa: F811
    bridge = ToolsBridge(qml_nav.Nav(core=core))
    bridge.start("calculators")
    _wait(bridge)
    return bridge


@pytest.fixture
def opened(screen):  # noqa: F811
    def open_(w=1440, h=900, **theme):
        widget, nav = screen("home", w, h, **theme)
        nav.go(ROUTE)
        QTest.qWait(50)
        kit = widget.rootContext().contextProperty("kit")
        _wait(kit)
        QTest.qWait(80)
        return widget, nav, kit
    return open_


def _shown(kit) -> list[str]:
    return [t["id"] for g in kit.catalog["groups"] for t in g["tools"]]


# Las que trajo main el 2026-12-23 y aún no tienen ejemplo ni nombres en la app nueva: hueco apuntado en
# docs/ux/ESTADO_APP_QML.md, § 5. Al añadir una se quita de aquí; si el motor gana otra, la prueba falla.
PENDING = {"aislado-no-ideal", "balance-flujo", "calibracion-patron", "caracteristica-fet", "compensador-dcdc", "convencion-rms-pico",
           "cuk-sepic-real", "diseno-adc-dac", "guia-dispersion", "limites-soa", "maximo-algebraico-filtro", "microstrip-dispersion",
           "pll-sintesis", "reciprocidad", "regiones-fet", "saturacion-suave", "sc-no-ideal", "serie-e-optimo-global", "teoremas",
           "trazabilidad-metrologica"}


def test_it_has_them_all(qapp, core):  # noqa: F811
    kit = _kit(core)
    here = {tool for area in T.AREAS.values() for tool in area.examples}
    assert {k.removeprefix("CI-CALC-") for k in T._engine()[0]} - here == PENDING
    assert len(_shown(kit)) == kit.catalog["count"] == len(here) == len(T._engine()[0]) - len(PENDING) and kit.view["tool"] == "ohm-potencia" and kit.view["screen"] == ""
    assert [v["value"] for v in kit.result["values"]] == [v["value"] for v in T.run("ohm-potencia", {"v": "12", "r": "4.7k"}).values]


def test_one_from_another_screen(qapp, core):  # noqa: F811
    kit = _kit(core)
    kit.pick("plasma")
    _wait(kit)
    assert kit.view["screen"] == "Alta frecuencia" and kit.view["group"] == "Guías y ondas" and kit.result["checked"]
    kit.put("ne", "4e12")
    _wait(kit)
    kit.start("rf")                                     # lo escrito es lo mismo en su pantalla
    kit.pick("plasma")
    _wait(kit)
    assert next(f["value"] for f in kit.view["fields"] if f["name"] == "ne") == "4e12" and kit.view["screen"] == "" and kit.catalog["shelves"] == []
    kit.pick("divisor")                                 # no es de «Alta frecuencia»
    assert kit.view["tool"] == "plasma"
    kit.pick("nada")
    assert kit.view["tool"] == "plasma"


def test_shelves_and_recent(qapp, core):  # noqa: F811
    kit = _kit(core)
    assert "recent" not in [s["id"] for s in kit.catalog["shelves"]]
    kit.show("recent")                                  # todavía no hay
    assert kit.catalog["shelf"] == ""
    for tool in ("divisor", "plasma", "divisor", "rlc"):
        kit.pick(tool)
    kit.show("recent")
    assert _shown(kit) == ["rlc", "divisor", "plasma"]
    kit.pick("plasma")                                  # la lista no baila al elegir de ella
    assert _shown(kit) == ["rlc", "divisor", "plasma"] and kit.view["tool"] == "plasma"
    kit.pick("dcdc")
    assert _shown(kit)[0] == "dcdc"
    kit.show("power")
    kit.search("buck")
    assert "dcdc" not in _shown(kit) or all(T.home(t) == "power" for t in _shown(kit))
    kit.search("")
    assert len(_shown(kit)) == len(T.AREAS["power"].examples)
    _wait(kit)
    again = _kit(core)
    assert again.catalog["shelf"] == "power" and again.view["tool"] == "dcdc" and again._recent == ["dcdc", "rlc", "divisor", "plasma"]


@pytest.mark.parametrize("saved", ["{", '{"tools": {"calculators": "nada"}, "texts": {}, "recent": ["nada", "rlc"], "shelf": "nada"}', '{"tools": {}, "texts": {}}'])
def test_a_spoilt_state_is_ignored(qapp, core, saved):  # noqa: F811
    state_store.shell_settings().setValue(ToolsBridge.KEY, saved)
    kit = _kit(core)
    assert kit.view["tool"] == "ohm-potencia" and kit.catalog["shelf"] == "" and "nada" not in kit._recent


def test_what_is_kept_is_text(qapp, core):  # noqa: F811
    kit = _kit(core)
    kit.put("v", "24")
    _wait(kit)
    kept = json.loads(state_store.shell_settings().value(ToolsBridge.KEY))
    assert kept["texts"]["ohm-potencia"] == {"v": "24"} and kept["recent"] == ["ohm-potencia"]


def test_the_screen(opened):
    widget, nav, kit = opened()
    assert _named(widget, "toolCount") == [] or not _named(widget, "toolCount")[0].isVisible()
    assert f"Las {len(T._engine()[0]) - len(PENDING)} calculadoras" in _named(widget, "calculatorsAbout")[0].property("text")
    _click(widget, _named(widget, "shelf:rf")[0])
    QTest.qWait(60)
    assert kit.catalog["shelf"] == "rf"
    _click(widget, _named(widget, "tool:pulso-linea")[0])
    _wait(kit)
    QTest.qWait(80)
    go = _named(widget, "toolScreen")[0]
    assert go.isVisible() and go.property("text") == "Ir a «Alta frecuencia»"
    _click(widget, go)
    QTest.qWait(80)
    _wait(kit)
    assert nav.current == "engineering/rf" and kit.view["tool"] == "pulso-linea"


def test_a_basic_calculator_opens_here_from_the_search(opened):
    widget, nav, kit = opened()
    nav.go("home")
    nav.go("calculator:CI-CALC-rlc-2")
    _wait(kit)
    assert nav.current == ROUTE and kit.view["tool"] == "rlc-2"


@pytest.mark.parametrize("width", [1440, 1024, 800, 640])
def test_nothing_overflows(opened, width):
    widget, _nav, kit = opened(width)
    for tool in ("puente-galgas", "excitacion-general", "guia-onda"):
        kit.pick(tool)
        _wait(kit)
        QTest.qWait(80)
        listed = {t["title"] for g in kit.catalog["groups"] for t in g["tools"]}
        assert [o for o in _overflowing(_page(widget)) if o[1] not in listed] == []
