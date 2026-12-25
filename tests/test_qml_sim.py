# SPDX-License-Identifier: MIT
"""UI-12: puente y pantalla de «Simular y medir»."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QEventLoop, QObject, QTimer  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QFileDialog  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_subjects import _click, _items, _overflowing, _page, _top, core, screen  # noqa: E402, F401 - fixtures

from academic_core.ui import qml_nav  # noqa: E402
from academic_core.ui.qml_bench import BenchBridge  # noqa: E402
from academic_core.ui.qml_sim import KINDS, SimBridge  # noqa: E402

ROUTE = "engineering/analysis"
SWITCH = "V1 a 0 10\nS1 a b abierto cerrado\nR1 b c 1k\nC1 c 0 1u IC=2\nR2 c 0 1k"


def _pause(ms: int) -> None:
    """Como en la aplicación: ``QTest.qWait`` no suelta el intérprete y el hilo que calcula va veinte veces más lento."""
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def _wait(*bridges) -> None:
    for _ in range(3000):
        _pause(10)
        if not any(b.busy or b._stale for b in bridges):
            break
    assert not any(b.busy or b.errorMessage for b in bridges)
    QTest.qWait(30)


@pytest.fixture
def sim(qapp, core):  # noqa: F811
    nav = qml_nav.Nav(core=core)
    bench = BenchBridge(nav)
    bench.example("rc")
    s = SimBridge(nav, bench)
    s.start()
    _wait(bench, s)
    return s


@pytest.fixture
def opened(screen):  # noqa: F811
    def open_(w=1440, h=900, example="rc", kind="op", **theme):
        widget, nav = screen("home", w, h, **theme)
        b, s = (widget.rootContext().contextProperty(n) for n in ("bench", "sim"))
        b.example(example)
        _wait(b)
        s.setKind(kind)
        nav.go(ROUTE)
        QTest.qWait(50)
        _wait(b, s)
        return widget, nav, b, s
    return open_


def _named(widget, name) -> list:
    return [i for i in _items(_top(widget)) if i.objectName() == name and i.isVisible()]


def _outside(widget) -> list:
    """Lo que se sale de la página, sin contar lo que se desplaza de lado (la fila de análisis y las tablas)."""
    rolling = {t for i in _items(_page(widget)) if i.objectName() == "simTabs" for t in (i, *_items(i))}
    names = {i.property("text") for i in rolling}
    return [o for o in _overflowing(_page(widget)) if o[1] not in names and not o[0].startswith("AcSeg")]


# -- puente ---------------------------------------------------------------------------------------------
def test_measures_the_circuit_of_the_bench_and_follows_it(sim):
    assert sim.view["name"] == "Carga de un RC" and sim.data["volts"]["out"] == "10 V" and sim.view["error"] == ""
    sim.bench.setText(sim.bench.text.replace("V1 in 0 10", "V1 in 0 4"))
    _wait(sim.bench, sim)
    assert sim.data["volts"]["out"] == "4 V"


def test_choices_survive_a_new_value_and_a_restart_but_not_another_circuit(sim):
    sim.setKind("ac")
    sim.toggleProbe("V(in)")
    sim.set("to", "10k")
    _wait(sim)
    sim.bench.setText(sim.bench.text.replace("1k", "2k"))
    _wait(sim.bench, sim)
    again = SimBridge(sim.nav, sim.bench)
    again.start()
    _wait(again)
    for s in (sim, again):
        assert s.view["kind"] == "ac" and s.view["used"]["to"] == "10k" and [n["id"] for n in s.view["nodes"] if n["on"]] == ["V(out)"]
    sim.bench.example("bjt")
    _wait(sim.bench, sim)
    assert sim.view["asked"] == {} and any(n["id"] == "V(c)" and n["on"] for n in sim.view["nodes"])


def test_probes_stop_at_five_and_never_at_none(sim):
    sim.toggleProbe("V(in)")
    sim.toggleProbe("V(out)")
    assert sim.view["message"] == "Deja al menos una sonda"
    for p in ("V(in)", "I(V1)", "I(R1)", "I(C1)"):
        sim.toggleProbe(p)
    _wait(sim)
    assert sum(c["on"] for c in sim.view["nodes"] + sim.view["currents"]) == 5
    sim.bench.example("bjt")
    _wait(sim.bench, sim)
    for p in ("V(vcc)", "V(b)", "V(e)", "I(RC)"):
        sim.toggleProbe(p)
    _wait(sim)
    assert sum(c["on"] for c in sim.view["nodes"] + sim.view["currents"]) == 5


def test_every_analysis_paints_something(sim):
    for kind in [k for k in KINDS if k != "gate"]:             # la tabla de verdad, en su prueba: este circuito no conmuta
        sim.setKind(kind)
        _wait(sim)
        assert sim.view["ready"] and sim.view["error"] == "" and sim.data["kind"] == kind, kind
        assert (sim.figure is not None) == (kind in ("dc", "ac", "tr", "par", "mc")), kind
    assert sim.phase is None


def test_the_generator_does_not_touch_the_circuit(sim):
    before = sim.bench.text
    sim.setKind("tr")
    sim.setSignal("V1", "shape", "square")
    _wait(sim)
    assert sim.data["signals"][0]["shape"] == "square" and sim.spectrum is not None and sim.pair is not None and sim.bench.text == before
    sim.setCursor(0, "0")
    sim.setCursor(1, "10m")
    assert sim.cursors["dt"] == "10 ms" and sim.cursors["f"] == "100 Hz"
    sim.setCursor(1, "nada")
    assert sim.view["message"] and sim.cursors["dt"] == "10 ms"
    sim.usual()
    _wait(sim)
    assert not sim.view["touched"] and sim.data["signals"][0]["shape"] == "dc"


def test_finds_a_value_and_puts_it_in_the_circuit(sim):
    said = []
    sim.said.connect(said.append)
    sim.setKind("par")
    _wait(sim)
    sim.find("R1", "fc_high", "1k", "", "")
    _wait(sim)
    e24 = sim.found["near"][0]
    assert sim.found["value"] == "159,2 Ω" and e24["series"] == "E24"
    sim.putValue("R1", e24["write"])
    _wait(sim.bench, sim)
    assert "R1 in out 160" in sim.bench.text and said and sim.found["value"] == ""
    sim.bench.undo()
    assert "R1 in out 1k" in sim.bench.text


def test_errors_stay_on_screen_and_clear(sim):
    sim.setKind("ac")
    sim.set("from", "-3")
    _wait(sim)
    assert sim.view["error"] and sim.figure is None and sim.view["checked"] == ""
    sim.set("from", "")
    _wait(sim)
    assert sim.view["error"] == "" and sim.figure is not None
    sim.bench.setText("R1 a")
    _wait(sim.bench, sim)
    assert sim.view["error"]


def test_files_go_out_and_lab_data_goes_on_top(sim, tmp_path, monkeypatch):
    sim.setKind("tr")
    _wait(sim)
    out = tmp_path / "tr.csv"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (str(out), ""))
    sim.export()
    assert "V(out)" in out.read_text(encoding="utf-8").splitlines()[0]
    lab = tmp_path / "lab.csv"
    lab.write_bytes("tiempo;canal 1\n0;0\n0,001;6,2\n0,002;8,7\n".encode("latin-1"))
    curves = len(sim.figure[1])
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, **k: (str(lab), ""))
    sim.bring()
    assert len(sim.figure[1]) == curves + 1 and len(sim.view["measured"]) == 1
    sim.dropMeasured()
    assert len(sim.figure[1]) == curves
    lab.write_text("nada", encoding="utf-8")
    sim.bringFile(str(lab))
    assert "lab.csv" in sim.view["message"]


# -- pantalla -------------------------------------------------------------------------------------------
@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("width", [1440, 1100, 800, 480, 390])
def test_nothing_overflows(opened, kind, width):
    widget, _nav, _b, s = opened(width, 900, "nand" if kind == "gate" else "bjt", kind)
    assert s.view["error"] == "" and _outside(widget) == []


@pytest.mark.parametrize("width", [1440, 480, 390])
def test_the_class_model_goes_over_the_sweep(opened, width):
    widget, _nav, b, s = opened(width, 900, "divisor", "dc")
    assert not _named(widget, "simModel")
    b.setText("V1 vcc 0 5\nV2 vi 0 1\nR1 vi b 100k\nR3 vcc c 10k\nQ1 c b 0 QP\n.model QP NPN(Bf=100)")
    _wait(b, s)
    s.set("what", "V2")
    s.set("to", "5")
    _wait(s)
    assert len(s.figure[1]) == len(s._run.curves) and _named(widget, "simModel") and not _named(widget, "sim:beta")
    s.set("model", "1")
    _wait(s)
    assert s.view["error"] == "" and any("modelo de clase" in c.nombre for c in s.figure[1]) and _named(widget, "sim:beta") and _outside(widget) == []
    s.set("model", "")
    _wait(s)
    assert not s._run.model and not _named(widget, "sim:beta")


@pytest.mark.parametrize("width", [1440, 390])
def test_the_zones_on_the_screen(opened, width):
    widget, _nav, b, s = opened(width, 900, "nand", "dc")
    s.set("what", "VA")
    _wait(s)
    if width > 800:                                        # en estrecho queda más abajo de lo que se ve
        _click(widget, _named(widget, "simZones")[0])
    else:
        s.set("zones", "1")
    _wait(s)
    QTest.qWait(80)
    assert len(_named(widget, "simRow")) == 4 and s.data["zones"]["heads"] == ["VA", "M1", "M2", "M3", "M4"]
    assert _outside(widget) == []
    assert "zona" in str(__import__("academic_core.ui.qml_notes_circuits", fromlist=["SOURCES"]).SOURCES["sim"](s, []).tables)


def test_the_truth_table_on_the_screen(opened):
    widget, _nav, b, s = opened(example="nand", kind="gate")
    assert _named(widget, "gateName")[0].property("text") == "Una puerta NAND" and len(_named(widget, "simRow")) == 4
    assert "gate" in [k["id"] for k in s.kinds]
    s.setKind("op")
    b.example("divisor")
    _wait(b, s)
    assert "gate" not in [k["id"] for k in s.kinds]


def test_the_screen_shows_the_point_and_changes_analysis(opened):
    widget, _nav, _b, s = opened(example="puente")
    assert len(_named(widget, "simRow")) == 6 and len(_named(widget, "simCheck")) == 2
    _click(widget, _named(widget, "probe:V(b)")[0])
    _wait(s)
    assert next(n for n in s.view["nodes"] if n["id"] == "V(b)")["on"]
    s.setKind("mc")
    _wait(s)
    assert _named(widget, "simBar") and _named(widget, "share") and not _named(widget, "simCheck")
    first = s.data["cloud"]["ref"]
    assert s.figure[0].etiqueta_x == first and _named(widget, "cloudText")
    other = next(c for c in s.data["cloud"]["choices"] if c != first)
    s.set("versus", other)
    _wait(s)
    assert s.figure[0].etiqueta_x == other


def test_a_real_op_amp_on_the_screen(opened):
    widget, _nav, _b, s = opened(example="opamp")
    s.setKind("op")
    _wait(s)
    assert not _named(widget, "realTable") and _named(widget, "simReal")
    s.set("real", "1")
    _wait(s)
    assert _named(widget, "realTable")[0].property("visible") and s.view["used"]["amp"] == "741" and len(s.data["real"]["limits"]) == 1
    s.set("bottom", "-5")                                         # el ideal da −10 V
    _wait(s)
    assert s.data["real"]["table"]["rows"][0][2:4] == ["−5 V", "pegada abajo"]
    s.set("amp", "TL081")
    _wait(s)
    assert s.view["used"]["bottom"] == "-13.5"                      # el dato a mano era del otro integrado
    s.setKind("ac")
    _wait(s)
    plain = len(s.figure[1])
    s.set("real", "1")
    _wait(s)
    assert len(s.figure[1]) == 2 * plain and len(_named(widget, "realNote")) == 1 and _outside(widget) == []


def test_scope_shows_meters_and_cursor_table(opened):
    widget, _nav, _b, _s = opened(kind="tr", mode="dark")
    assert len(_named(widget, "meter")) == 2 and "de reposo" in _page(widget).findChild(QObject, "scopeTitle").property("text")


def test_a_switch_and_a_wrong_circuit_do_not_break_the_screen(opened):
    widget, _nav, b, s = opened(kind="tr")
    b.setText(SWITCH)
    _wait(b, s)
    assert s.view["error"] == ""
    b.setText("R1 a")
    _wait(b, s)
    assert _page(widget).findChild(QObject, "simError").property("visible")


def test_back_to_resolver_and_nothing_is_computed_while_closed(opened):
    widget, nav, b, s = opened()
    _click(widget, _page(widget).findChild(QObject, "back"))
    QTest.qWait(80)
    assert nav.current == "engineering/circuits"
    old = s.data
    b.setText("V1 a 0 3\nR1 a 0 1k")
    _wait(b)
    assert not s.busy and s.data == old


def test_spectrum_with_volts_and_amps(sim):
    """Las corrientes van en el eje derecho, cada magnitud con su escala."""
    sim.setKind("tr")
    sim.setSignal("V1", "shape", "square")
    _wait(sim)
    probe = next(c["id"] for c in sim.view["currents"] if c["id"].startswith("I(R") and not c["on"])
    sim.toggleProbe(probe)
    _wait(sim)
    axes, curves = sim.spectrum
    assert {c.eje for c in curves} == {"izq", "der"} and (axes.unidad_izq, axes.unidad_der) == ("V", "A") and axes.y_der_max < axes.y_max


def test_the_drift_of_resistors_is_asked_with_the_temperature(sim):
    sim.setKind("par")
    sim.set("what", "TEMP")
    sim.set("ppm", "100")
    _wait(sim)
    assert sim.view["used"]["ppm"] == "100" and sim.view["error"] == "" and any("según su coeficiente" in n for n in sim.view["notes"])
