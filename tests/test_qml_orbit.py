# SPDX-License-Identifier: MIT
"""UI-13 «Órbitas»: los números salen del motor y la pantalla los enseña."""

import math
import threading
from decimal import Decimal as D

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QLocale, QObject, qInstallMessageHandler  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402

from academic_core.application import aero_coverage, aero_link, aero_maneuvers, aero_orbits  # noqa: E402
from academic_core.domain.circuits.orbital import problems as P  # noqa: E402
from academic_core.ui import qml_coverage, qml_link, qml_maneuver, qml_nav, qml_orbit  # noqa: E402

ISS = {"mode": 0, "perigee": "420", "apogee": "420", "inclination": "51.6"}


@pytest.fixture(autouse=True)
def spanish():
    old = QLocale()
    QLocale.setDefault(QLocale(QLocale.Language.Spanish, QLocale.Country.Spain))
    yield
    QLocale.setDefault(old)


def test_iss_matches_the_engine_statement_solver():
    """El mismo caso por el otro camino del motor (enunciado con unidades)."""
    out = qml_orbit.solve(ISS)
    reference = P.orbita_circular(mu="398600.4418 km^3/s^2", altitude="420 km", body_radius="6371 km")
    cards = {c["label"]: c["value"] for c in out["cards"]}
    assert cards["Periodo"] == qml_orbit.fmt(reference.period_s / 60, 2)
    assert cards["v en perigeo"] == qml_orbit.fmt(reference.v_m_s / 1000)
    assert cards["Semieje a"] == "6791" and len(out["ellipse"]) == 121


@pytest.mark.parametrize("name", list(qml_orbit.EXAMPLES))
def test_every_example_solves(name):
    out = qml_orbit.solve(dict(qml_orbit.EXAMPLES[name]))
    assert len(out["cards"]) == 5 and len(out["j2"]) == 2 and out["series"][0]


@pytest.mark.parametrize("change,message", [
    ({"perigee": "abc"}, "no es un número"), ({"perigee": "-100"}, "choca"),
    ({"apogee": "100"}, ""), ({"mode": 1, "a": "7000", "e": "1.5"}, ""),
])
def test_bad_data_is_rejected(change, message):
    with pytest.raises(Exception, match=message):
        qml_orbit.solve({**ISS, **change})


def test_moon_has_no_j2():
    assert qml_orbit.solve({**ISS, "body": 1})["j2"] == []


def test_screen_in_the_shell_computes_and_moves_in_time(qtbot):
    messages = []
    old = qInstallMessageHandler(lambda _t, _c, text: messages.append(text))
    try:
        nav = qml_nav.Nav()
        widget = qml_nav.create_shell(nav)
        qtbot.addWidget(widget)
        widget.resize(1440, 900)
        widget.show()
        nav.go("engineering/aerospace")
        bridge = widget.rootContext().contextProperty("orbit")
        qtbot.waitUntil(lambda: bool(bridge.cards) and not bridge.busy, timeout=30000)
        assert bridge.errorMessage == "" and len(bridge.now) == 9
        before = bridge.now
        bridge.setTime(0.5)
        assert bridge.now != before
        root = widget.rootObject()
        field = root.findChild(QObject, "perigee")
        field.setProperty("text", "abc")
        root.findChild(QObject, "compute").clicked.emit()
        qtbot.waitUntil(lambda: not bridge.busy, timeout=30000)
        assert bridge.errorMessage and root.findChild(QObject, "error").property("visible")
        QTest.qWait(100)
    finally:
        qInstallMessageHandler(old)
    assert not [m for m in messages if "/qml/" in m], messages


@pytest.mark.parametrize("name", list(qml_maneuver.EXAMPLES))
def test_every_maneuver_solves(name):
    out = qml_maneuver.solve({**qml_maneuver.EXAMPLES[name], "isp": "320", "m0": "2000", "mf": "900"})
    assert len(out["cards"]) == 4 and len(out["rows"]) == 2


def test_leo_geo_matches_the_mockup_figures():
    """Las cifras de la maqueta para 250 km → GEO."""
    values = {c["label"]: c["value"] for c in qml_maneuver.solve({"h1": "250", "h2": "35786"})["cards"]}
    assert (values["Δv₁"], values["Δv₂"], values["Δv total"], values["Duración"]) == (
        "2442", "1472,8", "3914,8", "5,265")


def test_coverage_iridium_and_geo_pointing():
    out = qml_coverage.solve({**qml_coverage.EXAMPLES["LEO 780 km (Iridium)"],
                              "lat": "41.39", "lon": "2.11", "geo": "19.2"})
    cards = {c["label"]: c["value"] for c in out["cards"]}
    assert cards["Radio de cobertura"] == "2076" and cards["Superficie cubierta"] == "2,63"
    assert out["rows"][0] == ["Elevación", "39,08°"] and out["geo_range"] == "37857"


def test_satellite_below_the_horizon_only_blanks_the_pointing():
    out = qml_coverage.solve({"h": "780", "elev": "10", "inclination": "86.4", "lat": "41", "lon": "2", "geo": "180"})
    assert out["geo_range"] == "" and len(out["cards"]) == 4


LINK = qml_link.with_defaults(qml_link.EXAMPLES["Satélite de 12/14 GHz"])


def test_link_matches_the_mockup_figures():
    """100 W = 20 dBW, plato de 0,9 m y pérdidas desglosadas: las cifras de la maqueta."""
    out = qml_link.solve(LINK)
    cards = {c["label"]: c["value"] for c in out["cards"]}
    rows = dict(out["rows"])
    assert (cards["C/N"], cards["Margen"]) == ("14,75", "3,77")
    assert rows["PIRE"] == "53 dBW" and rows["Pérdida en espacio libre"] == "205,63 dB"
    assert rows["Potencia recibida C"] == "-117,77 dBW" and rows["Ganancia rx"].startswith("38,86 dBi")


def test_link_end_to_end_is_worse_than_either_leg():
    out = qml_link.solve({**LINK, "mode": 2})
    up, down, total = (float(c["value"].replace(",", ".")) for c in out["cards"][:3])
    assert total < min(up, down)
    assert total == pytest.approx(-10 * math.log10(10 ** (-up / 10) + 10 ** (-down / 10)), abs=0.01)


def _said(text: str) -> tuple[float, float]:
    """«T = 150 K → −117,77 + 228,6 − 21,76 = 89,07 dBHz» → lo que suma la cuenta escrita y lo que pone."""
    sums, _, result = text.split("→")[-1].split(":")[-1].rpartition(" = ")
    number = lambda t: float(t.replace(" ", "").replace("−", "-").replace(",", "."))  # noqa: E731
    parts = sums.replace(" − ", " + −").replace("−−", "").split(" + ")
    return sum(map(number, parts)), number(result.split()[0])


@pytest.mark.parametrize("change", [{}, {"mode": 1}, {"mode": 2}, {"down_clear": 1}, {"scheme": 2, "down_grx_dish": 0}])
def test_the_link_steps_come_from_the_engine_trace(change):
    """AE-10: cada cuenta escrita suma lo que dice (con dos decimales por término) y acaba en la tarjeta."""
    out = qml_link.solve({**LINK, **change})
    steps = out["steps"]
    sums = [s for s in steps if " = " in s["text"].split("→")[-1] and "D = " not in s["text"]]
    assert len(sums) >= 6 and all(s["formula"] and s["text"] for s in steps)
    for s in sums:
        got, said = _said(s["text"])
        assert got == pytest.approx(said, abs=0.04), s
    checks = [s for s in steps if "ok" in s]
    assert [s["ok"] for s in checks] == [True] * (3 if change.get("mode") == 2 else 1)
    assert next(s for s in reversed(steps) if s["title"] == "Margen")["text"].endswith(f"= {out['cards'][3]['value'].replace('-', '−')} dB")


def test_a_failed_check_is_said(monkeypatch):
    from types import SimpleNamespace as Loose

    from academic_core.application import aero_link_steps
    from academic_core.domain.execution.model import CheckStatus
    real = aero_link_steps.explain_link_budget

    def broken(**statement):
        trace = real(**statement)
        return Loose(events=[Loose(title=e.title, kind=e.kind, values=e.values, check=e.check and Loose(status=CheckStatus.FAIL, actual=e.check.actual)) for e in trace.events])

    monkeypatch.setattr(aero_link_steps, "explain_link_budget", broken)
    last = qml_link.solve(LINK)["steps"][-1]
    assert last["ok"] is False and "no cuadra" in last["title"] and "distinto" in last["text"]


def test_rain_warms_a_clear_sky_temperature():
    """P.618 § 3: T = 275·(1 − 10^(−A/10)) + 2,7·10^(−A/10), con lluvia menos sin ella, tras Lrx. Cuenta aparte."""
    clear, wet = qml_link.solve(LINK), qml_link.solve({**LINK, "down_clear": 1})
    sky = lambda a: 275 * (1 - 10 ** (-a / 10)) + 2.7 * 10 ** (-a / 10)  # noqa: E731
    added = (sky(3.5) - sky(0.5)) / 10 ** 0.05
    value = lambda out: float(out["cards"][0]["value"].replace(",", "."))  # noqa: E731
    assert value(clear) - value(wet) == pytest.approx(10 * math.log10((150 + added) / 150), abs=0.011)
    assert dict(wet["rows"])["Ruido que añade la lluvia"].startswith(f"{added:.1f}".replace(".", ","))
    dry = qml_link.solve({**LINK, "down_clear": 1, "down_lr": "0"})
    assert "Ruido que añade la lluvia" not in dict(dry["rows"])
    assert qml_link.solve({**LINK, "down_clear": 1, "mode": 1})["cards"] == qml_link.solve({**LINK, "mode": 1})["cards"]   # el satélite mira a la Tierra


@pytest.mark.parametrize("nf,stages", [(0, [["20", "50"], ["-6", "870"], ["30", "1500"]]),
                                       (1, [["20", "1"], ["-6", "6"]])])
def test_cascade_against_the_friis_formula(nf, stages):
    total, parts = qml_link.cascade(stages, nf)
    expected, gain = 0.0, 1.0
    for g, value in stages:
        temperature = 290 * (10 ** (float(value) / 10) - 1) if nf else float(value)
        expected += temperature / gain
        gain *= 10 ** (float(g) / 10)
    assert float(total) == pytest.approx(expected) and float(sum(parts)) == pytest.approx(expected)


def test_cascade_temperature_is_used_when_chosen():
    plain, chained = (qml_link.solve({**LINK, "down_cascade": c}) for c in (0, 1))
    assert plain["cards"][0]["value"] != chained["cards"][0]["value"]


def test_orientation_moves_the_eci_position_and_the_track():
    base = {**qml_orbit.EXAMPLES["ISS"]}
    turned = {**base, "raan": "90", "argp": "30"}
    assert aero_coverage.ground_track(base)[0] != aero_coverage.ground_track(turned)[0]
    name, mu, _r, _eq, el, i, raan, argp = aero_orbits.elements(turned)
    x, y, z = (float(v) for v in aero_orbits.state_vector(mu, el, i, raan, argp).r_vec)
    # órbita circular: u = ω; la latitud del punto cumple sin φ = sin i · sin u
    assert z / math.hypot(x, y, z) == pytest.approx(math.sin(math.radians(51.6)) * math.sin(math.radians(30)))


def test_bielliptic_is_compared_with_hohmann():
    out = qml_maneuver.solve({"h1": "300", "h2": "376000", "rb": "760000"})
    rows = dict(out["rows"])
    assert "ahorra" in rows["Bielíptica: Δv total"] and len(out["figure"][1]) == 5
    with pytest.raises(ValueError, match="por encima"):
        qml_maneuver.solve({"h1": "300", "h2": "35786", "rb": "1000"})


def test_every_tab_computes_without_qml_warnings(qtbot):
    messages = []
    old = qInstallMessageHandler(lambda _t, _c, text: messages.append(text))
    try:
        nav = qml_nav.Nav()
        widget = qml_nav.create_shell(nav)
        qtbot.addWidget(widget)
        widget.resize(1440, 900)
        widget.show()
        nav.go("engineering/aerospace")
        tabs = widget.rootObject().findChild(QObject, "aeroTabs")
        orbit = widget.rootContext().contextProperty("orbit")
        qtbot.waitUntil(lambda: bool(orbit.cards) and not orbit.busy, timeout=60000)
        names = ("maneuver", "coverage", "link")
        bridges = [widget.rootContext().contextProperty(n) for n in names]
        assert not any(b.busy or b.result.get("cards") for b in bridges)  # aún sin abrir
        for index, bridge in enumerate(bridges, 1):
            tabs.setProperty("currentIndex", index)
            qtbot.waitUntil(lambda: bool(bridge.result.get("cards")) and not bridge.busy, timeout=60000)
            assert bridge.errorMessage == ""
        link = widget.rootContext().contextProperty("link")
        mode = widget.rootObject().findChild(QObject, "linkMode")
        for index, title in ((1, "C/N0"), (2, "C/N0 subida")):
            qtbot.waitUntil(lambda: not link.busy, timeout=60000)
            mode.setProperty("currentIndex", index)
            qtbot.waitUntil(lambda: link.result["cards"][0]["label"] == title, timeout=60000)
            assert link.errorMessage == ""
    finally:
        qInstallMessageHandler(old)
    assert not [m for m in messages if "/qml/" in m], messages


def test_bielliptic_with_plane_change_turns_at_the_far_apoapsis():
    """Con Δi el segundo impulso es la ley de los cosenos en rb; los otros dos no cambian."""
    flat, turned = (qml_maneuver.solve({"h1": "300", "h2": "35786", "rb": "200000", "di": d}) for d in ("0", "28.5"))
    def burns(out):
        text = dict(out["rows"])["Bielíptica: Δv₁ · Δv₂ · Δv₃"].removesuffix(" m/s")
        return [float(v.replace(".", "").replace(",", ".")) for v in text.split(" · ")]

    (a1, a2, a3), (b1, b2, b3) = burns(flat), burns(turned)
    mu, r1, r2, rb = 3.986004418e14, 6671e3, 42157e3, 206371e3
    v1 = math.sqrt(mu * (2 / rb - 2 / (r1 + rb)))
    v2 = math.sqrt(mu * (2 / rb - 2 / (r2 + rb)))
    assert (a1, a3) == (b1, b3) and b2 > a2
    assert b2 == pytest.approx(math.sqrt(v1**2 + v2**2 - 2 * v1 * v2 * math.cos(math.radians(28.5))), abs=0.2)


def test_coverage_distance_reaches_the_link_tab(qtbot):
    nav = qml_nav.Nav()
    widget = qml_nav.create_shell(nav)
    qtbot.addWidget(widget)
    widget.show()
    nav.go("engineering/aerospace")
    coverage = widget.rootContext().contextProperty("coverage")
    link = widget.rootContext().contextProperty("link")
    tabs = widget.rootObject().findChild(QObject, "aeroTabs")
    tabs.setProperty("currentIndex", 2)
    qtbot.waitUntil(lambda: bool(coverage.result.get("cards")), timeout=60000)
    screen = widget.rootObject().findChild(QObject, "coverageScreen")
    screen.useDistance.emit("40000")
    qtbot.waitUntil(lambda: bool(link.result.get("cards")) and not link.busy, timeout=60000)
    assert dict(link.result["rows"])["Pérdida en espacio libre"] != "205,63 dB"  # 38 000 km del ejemplo


@pytest.mark.parametrize("width, mode", [(1440, "light"), (390, "dark")])
def test_rain_and_gases_go_into_the_link(qtbot, width, mode):
    from test_qml_subjects import _overflowing, _page
    messages = []
    old = qInstallMessageHandler(lambda _t, _c, text: messages.append(text))
    try:
        nav = qml_nav.Nav()
        widget = qml_nav.create_shell(nav, mode=mode)
        qtbot.addWidget(widget)
        widget.resize(width, 3200)
        widget.show()
        nav.go("engineering/aerospace")
        link = widget.rootContext().contextProperty("link")
        find = lambda name: widget.rootObject().findChild(QObject, name)  # noqa: E731
        find("aeroTabs").setProperty("currentIndex", 3)
        qtbot.waitUntil(lambda: bool(link.result.get("air")) and not link.busy, timeout=60000)
        before = link.result["cards"]
        find("airUse").clicked.emit()
        qtbot.waitUntil(lambda: not link.busy and link.result["cards"] != before, timeout=60000)
        for tab, bridge in enumerate(("orbit", "maneuver", "coverage", "link")):   # nada se sale en ninguna pestaña
            find("aeroTabs").setProperty("currentIndex", tab)
            this = widget.rootContext().contextProperty(bridge)
            qtbot.waitUntil(lambda: not this.busy and bool(this.cards if bridge == "orbit" else this.result.get("cards")), timeout=60000)
            QTest.qWait(80)
            assert _overflowing(_page(widget)) == [], bridge
        assert len(link.result["steps"]) == 10
        dry = link.result["cards"]
        find("linkSky").setProperty("currentIndex", 1)
        widget.rootObject().findChild(QObject, "airUse").clicked.emit()
        qtbot.waitUntil(lambda: not link.busy and link.result["cards"] != dry, timeout=60000)
        find("airAvail").setProperty("text", "50")
        find("airPol").setProperty("currentIndex", 2)    # cambiar la polarización recalcula
        qtbot.waitUntil(lambda: not link.busy and "error" in link.result["air"], timeout=60000)
        assert find("airError").property("visible") and link.result["cards"]
        QTest.qWait(50)
    finally:
        qInstallMessageHandler(old)
    assert not [m for m in messages if "/qml/" in m], messages


def test_the_bridges_only_paint_what_the_service_computes():
    """AE-11: ningún puente de Aeroespacial llama al motor, y sin pantalla el servicio da lo mismo con punto decimal."""
    from pathlib import Path

    for bridge in (qml_orbit, qml_maneuver, qml_coverage, qml_link):
        assert "academic_core.domain" not in Path(bridge.__file__).read_text(encoding="utf-8"), bridge.__name__
    assert aero_orbits.solve(ISS)["cards"][0]["value"] == "92.82"
    assert aero_maneuvers.solve({"h1": "250", "h2": "35786"})["cards"][1]["value"] == "1472.8"
    assert aero_coverage.solve({"h": "780", "elev": "10", "lat": "41.39", "lon": "2.11", "geo": "19.2"})["rows"][0][1] == "39.08°"
    assert aero_link.solve(LINK)["cards"][3]["value"] == "3.77"


@pytest.mark.parametrize("width, mode", [(1440, "light"), (390, "dark")])
def test_the_maps_are_downloaded_from_the_screen(qtbot, monkeypatch, width, mode):
    from test_qml_subjects import _overflowing, _page

    from academic_core.application import aero_maps
    from academic_core.ui import qml_maps
    have, go, tries = {"mb": 820}, threading.Event(), []

    def fetch(progress, stopped):
        tries.append(1)
        if len(tries) == 1:
            raise aero_maps.MapsMissing("No hay conexión")
        progress(205_000_000)
        while not go.wait(0.02):
            if stopped():
                return False
        have["mb"] = 0
        return True
    monkeypatch.setattr(qml_maps.service, "pending_mb", lambda: have["mb"])
    monkeypatch.setattr(qml_maps.service, "fetch", fetch)
    monkeypatch.setattr(aero_maps, "ready", lambda: have["mb"] == 0)
    monkeypatch.setattr(aero_maps, "path_loss", lambda site, f, d, e: aero_maps.MapLoss(f, D(26), D(2), D(1), D(1), D(3), D(3), D(6), D(90)) if have["mb"] == 0
                        else (_ for _ in ()).throw(aero_maps.MapsMissing("Faltan")))
    messages = []
    old = qInstallMessageHandler(lambda _t, _c, text: messages.append(text))
    try:
        nav = qml_nav.Nav()
        widget = qml_nav.create_shell(nav, mode=mode)
        qtbot.addWidget(widget)
        widget.resize(width, 3200)
        widget.show()
        nav.go("engineering/aerospace")
        link = widget.rootContext().contextProperty("link")
        find = lambda name: widget.rootObject().findChild(QObject, name)  # noqa: E731
        find("aeroTabs").setProperty("currentIndex", 3)
        qtbot.waitUntil(lambda: bool(link.result.get("air")) and not link.busy, timeout=60000)
        assert not find("airMaps").property("visible")
        find("airSource").setProperty("currentIndex", 1)
        qtbot.waitUntil(lambda: "error" in link.result["air"] and not link.busy, timeout=60000)
        assert find("airMaps").property("visible") and not find("airError").property("visible")
        find("airFetch").clicked.emit()
        qtbot.waitUntil(lambda: link.maps.state["error"] == "No hay conexión")
        assert find("airMapsError").property("visible")
        find("airFetch").clicked.emit()
        qtbot.waitUntil(lambda: link.maps.state["text"] == "205 de unos 820 MB")
        assert link.maps.state["share"] == 0.25 and not link.maps.state["error"] and find("airFetch").property("text") == "Parar"
        QTest.qWait(50)
        assert _overflowing(_page(widget)) == []
        find("airFetch").clicked.emit()                       # parar
        qtbot.waitUntil(lambda: not link.maps.state["busy"])
        assert find("airMaps").property("visible") and find("airFetch").property("text") == "Descargar los mapas"
        go.set()
        find("airFetch").clicked.emit()                       # al llegar, calcula sola
        qtbot.waitUntil(lambda: link.result["air"].get("mapped") is True and not link.busy, timeout=60000)
        QTest.qWait(50)
        assert not find("airMaps").property("visible") and find("airUse").property("enabled")
        assert _overflowing(_page(widget)) == []
        find("airSource").setProperty("currentIndex", 0)      # y al volver, con la opción nueva
        qtbot.waitUntil(lambda: link.result["air"].get("mapped") is False, timeout=60000)
        horizontal = link.result["air"]["fill"]
        qtbot.waitUntil(lambda: not link.busy)
        find("airPol").setProperty("currentIndex", 1)
        qtbot.waitUntil(lambda: not link.busy and link.result["air"]["fill"] != horizontal, timeout=60000)
    finally:
        qInstallMessageHandler(old)
    assert not [m for m in messages if "/qml/" in m], messages
