# SPDX-License-Identifier: MIT
"""UI-23: las ocho clases de gráfica de la lista, dibujadas en QML, sin avisos.

Forma de onda, Bode, Nyquist, lugar de raíces, órbitas (`AcPlot`), cronogramas
(`AcTiming`), espectros (`AcPlot` con tallos y `AcSpectrogram`) y 3D (`AcScene3D`).
"""

import cmath
import math
from decimal import Decimal as D
from types import SimpleNamespace as NS

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QLocale, QObject, QPoint, Qt, QUrl, qInstallMessageHandler  # noqa: E402
from PySide6.QtGui import QColor  # noqa: E402
from PySide6.QtQuick import QQuickView  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402

from academic_core.ui import qml_base  # noqa: E402
from academic_core.ui.plot import Curva, Cursor, Ejes, Flecha  # noqa: E402
from academic_core.ui.qml_plot import _marks  # noqa: E402


def _d(v):
    return D(f"{v:.6g}")


def _curve(name, pairs, **kw):
    return Curva(name, tuple((_d(x), _d(y)) for x, y in pairs), **kw)


def waveform():
    return (Ejes(unidad_x="s", unidad_izq="V"),
            (_curve("v", [(i / 100, math.sin(i / 8)) for i in range(200)]),), (Cursor(D("0.5"), "A"),)), {}


def bode():
    h = [(f, 1 / (1 + 1j * f / 159)) for f in (10 ** (1 + i / 25) for i in range(101))]
    return (Ejes(x_log=True, etiqueta_x="f", etiqueta_izq="dB", etiqueta_der="fase"),
            (_curve("módulo", [(f, 20 * math.log10(abs(z))) for f, z in h]),
             _curve("fase", [(f, math.degrees(cmath.phase(z))) for f, z in h], eje="der",
                    estilo="discontinua"))), {}


def nyquist():
    z = [1 / (1 + 1j * w) for w in (10 ** (-2 + i / 25) for i in range(101))]
    return (Ejes(), (_curve("H", [(v.real, v.imag) for v in z]),), (), (),
            (Flecha(D("0.5"), D("-0.5"), D("-0.05"), D("-0.01")),)), {"equal": True}


def root_locus():
    return (Ejes(), (_curve("polos", [(-1, 1), (-1, -1)], estilo="puntos"),
                     _curve("ceros", [(-3, 0)], estilo="puntos"),
                     _curve("rama", [(-1 - k / 10, math.sqrt(max(0, 1 - (k / 10) ** 2))) for k in range(11)]))), \
        {"equal": True, "marks": {0: "cross", 1: "circle"}}


def orbit():
    circle = lambda r: [(r * math.cos(t / 20), r * math.sin(t / 20)) for t in range(127)]  # noqa: E731
    return (Ejes(), (_curve("Tierra", circle(6378)), _curve("órbita", circle(7000)))), \
        {"equal": True, "fill": [0], "axes": False}


def spectrum():
    return (Ejes(etiqueta_x="f"), (_curve("A", [(k * 100, 1 / k) for k in range(1, 12)],
                                          estilo="puntos"),)), {"marks": {0: "stem"}}


PLOTS = [waveform, bode, nyquist, root_locus, orbit, spectrum]


def capture():
    edge = lambda t, new: NS(time=t, new=new)  # noqa: E731
    channel = NS(channel_id="ch1", net_id="clk", initial="LOW",
                 transitions=(edge("1", "HIGH"), edge("2", "LOW"), edge("3", "HIGH")))
    return NS(status="TRIGGERED", window=("0", "4"), channels=(channel,), trigger_channel="ch1",
              trigger_time="1", trigger_index=0, fired_edge="subida")


def surface():
    n = 12
    mesh = [(u / n, v / n, math.sin(u / 2) * math.cos(v / 2)) for u in range(n) for v in range(n)]
    helix = [(math.cos(t / 5), math.sin(t / 5), t / 60) for t in range(60)]
    return ([("hélice", [p[0] for p in helix], [p[1] for p in helix], [p[2] for p in helix])],
            [("superficie", n, n, mesh)])


def stft():
    times, freqs = [i / 10 for i in range(30)], [i * 100 for i in range(20)]
    return times, freqs, [[-10 if col % 20 == row else -70 for col in range(30)] for row in range(20)]


@pytest.fixture
def open_chart(qapp):
    messages, views = [], []
    old = qInstallMessageHandler(lambda _t, _c, text: messages.append(text))

    def make(component, height=320):
        view = QQuickView()
        qml_base.install(view.engine())
        view.setResizeMode(QQuickView.ResizeMode.SizeRootObjectToView)
        view.setSource(QUrl.fromLocalFile(str(qml_base.QML_DIR / f"{component}.qml")))
        assert not view.errors(), view.errors()
        view.resize(560, height)
        view.show()
        QTest.qWait(50)
        views.append(view)
        return view

    yield make
    for view in views:
        view.close()
    qInstallMessageHandler(old)
    assert not [m for m in messages if "/qml/Ac" in m], messages


def _draw(view, model_name, figure, options=None):
    before = view.grabWindow()
    root = view.rootObject()
    root.setProperty("figure", figure)
    if options is not None:
        root.setProperty("options", options)
    QTest.qWait(150)
    assert view.grabWindow() != before
    return root.findChild(QObject, model_name)


@pytest.mark.parametrize("make", PLOTS, ids=lambda f: f.__name__)
def test_plot_kinds(open_chart, make):
    figure, options = make()
    model = _draw(open_chart("AcPlot"), "plotModel", figure, options)
    scene = model.scene
    assert not scene["empty"] and model.summary
    assert [c["mark"] for c in scene["curves"]] == [
        options.get("marks", {}).get(i, "") for i in range(len(scene["curves"]))]
    if options.get("equal"):  # una unidad mide lo mismo en x y en y
        x0, y0, x1, y1 = scene["rect"]
        trace = model.plot.trazo()
        px = (x1 - x0) / float(trace.eje_x[1] - trace.eje_x[0])
        py = (y1 - y0) / float(trace.eje_izq[1] - trace.eje_izq[0])
        assert px == pytest.approx(py, rel=0.02)


def test_timing(open_chart):
    model = _draw(open_chart("AcTiming"), "timingModel", capture())
    lane = model.scene["lanes"][0]
    assert len(lane["edges"]) == 3 and model.scene["trigger_x"] is not None
    assert "3 transiciones" in model.summary and model.contentHeight > 90


def test_3d_rotates_zooms_and_resets(open_chart):
    view = open_chart("AcScene3D")
    model = _draw(view, "sceneModel", surface())
    first = model.scene
    assert len(first["faces"]) == 121 and first["curves"][0]["lines"] and len(first["legend"]) == 2
    QTest.mousePress(view, Qt.MouseButton.LeftButton, pos=QPoint(250, 150))
    QTest.mouseMove(view, QPoint(330, 170))
    QTest.mouseRelease(view, Qt.MouseButton.LeftButton, pos=QPoint(330, 170))
    assert model.scene["faces"] != first["faces"]
    QTest.keyClick(view, Qt.Key.Key_Plus)
    assert model.view.zoom > 1
    QTest.keyClick(view, Qt.Key.Key_0)
    assert model.scene["faces"] == first["faces"]


def test_spectrogram_keeps_the_peaks(open_chart):
    model = _draw(open_chart("AcSpectrogram"), "spectrogramModel", stft())
    scene = model.scene
    assert len(scene["cells"]) == 20 and len(scene["cells"][0]) == 30
    assert scene["cells"][3][3] != scene["cells"][3][4] and "máximo -10 dB" in model.summary


def test_data_table_toggles_with_t(open_chart):
    view = open_chart("AcPlot")
    model = _draw(view, "plotModel", waveform()[0])
    assert model.table().rowCount() == 200
    view.rootObject().forceActiveFocus()
    QTest.keyClick(view, Qt.Key.Key_T)
    QTest.qWait(150)
    table = view.rootObject().findChild(QObject, "dataTable")
    assert table is not None and table.property("rows") == 200
    QTest.keyClick(view, Qt.Key.Key_T)
    QTest.qWait(50)
    assert not view.rootObject().property("showTable")


def test_log_ticks_show_their_real_value_and_right_axis_fits(qapp):
    from academic_core.ui.plot import layout_plot
    trace = layout_plot(*bode()[0][:2], ancho=560, alto=300)
    assert [t for _x, t in trace.marcas_x] == ["1e1", "1e2", "1e3", "1e4", "1e5"]
    assert trace.rect[2] <= 560 - 56


def test_mesh_colour_matches_its_legend(qapp):
    from academic_core.ui.lab_view import PlotView3D
    view = PlotView3D()
    view.set_datos(*surface())
    faces = view.geometria(560, 340)[0]
    legend = QColor(dict(view.leyenda())["superficie"])
    assert all(abs(QColor(c).hslHue() - legend.hslHue()) <= 3 for c, _pts in faces)


def test_axes_follow_the_mockup(open_chart):
    model = _draw(open_chart("AcPlot"), "plotModel", *root_locus())
    assert model.scene["zeroLineX"] > 0 and model.scene["zeroLineY"] > 0
    model = _draw(open_chart("AcPlot"), "plotModel", *orbit())
    assert model.scene["ticksX"] == [] and model.scene["zeroLineX"] == -1


@pytest.fixture
def spanish():
    old = QLocale()
    QLocale.setDefault(QLocale(QLocale.Language.Spanish, QLocale.Country.Spain))
    yield
    QLocale.setDefault(old)


def test_ticks_use_decimal_comma_and_units(open_chart, spanish):
    model = _draw(open_chart("AcPlot"), "plotModel", waveform()[0])
    scene = model.scene
    assert all(text.endswith(" mV") for _p, text in scene["ticksLeft"])
    assert scene["labelLeft"] == "" and not any("," in text for _p, text in scene["ticksLeft"])      # marcas redondas: sin decimales que sobren
    halves = _draw(open_chart("AcPlot"), "plotModel", (Ejes(y_min=0, y_max=D("0.93")), waveform()[0][1])).scene
    assert any("," in text for _p, text in halves["ticksLeft"])
    assert "x = 500 ms" in model.readout and "," in model.readout and model.readout.endswith(" mV")
    figure = (Ejes(x_log=True, etiqueta_x="f", unidad_x="Hz"), bode()[0][1])
    model = _draw(open_chart("AcPlot"), "plotModel", figure)
    assert [t for _p, t in model.scene["ticksX"]] == ["10 Hz", "100 Hz", "1 kHz", "10 kHz", "100 kHz"]


@pytest.mark.parametrize(("lo", "hi"), [("0", "3600"), ("-1.5078", "2.4"), ("10.06", "212.3"), ("-3e-6", "4.7e-6"), ("99.9", "100.1"), ("0", "1"), ("-5", "-1")])
@pytest.mark.parametrize("room", [60, 120, 300, 700])
def test_linear_marks_are_round_and_apart(lo, hi, room):
    marks = _marks((D(lo), D(hi)), (50.0, 50.0 + room), "", False, 40)
    values = [D(t) for _p, t in marks]
    step = values[1] - values[0]
    assert len(marks) == 2 or step.normalize().as_tuple().digits in ((1,), (2,), (2, 5), (5,)) and all(v % step == 0 for v in values)
    assert all(D(lo) <= v <= D(hi) for v in values)
    for (p, t), v in zip(marks, values, strict=True):                       # cada marca, donde está su valor
        assert p == pytest.approx(50 + room * float((v - D(lo)) / (D(hi) - D(lo))))
    assert len(marks) == 2 or marks[1][0] - marks[0][0] >= 40 - 1e-6


@pytest.mark.parametrize(("lo", "hi", "room", "told"), [("10", "1e5", 500, [10, 100, 1000, 10000, 100000]), ("3", "4e4", 500, [10, 100, 1000, 10000]), ("1", "1e9", 200, [1, 100, 10**4, 10**6, 10**8]), ("20", "300", 500, [20, 50, 100, 200]), ("2.1", "4.8", 500, [])])
def test_log_marks_are_decades(lo, hi, room, told):
    assert [D(t) for _p, t in _marks((D(lo), D(hi)), (0.0, float(room)), "", True, 40)] == told


def test_many_decades_in_a_phone_keep_apart():
    """Ocho décadas en 110 px: antes salían las nueve potencias, unas encima de otras."""
    marks = _marks((D(1), D(10) ** 8), (0.0, 110.0), "Hz", True, 76)
    assert len(marks) == 2 and abs(marks[1][0] - marks[0][0]) >= 76


def test_legend_fits_under_a_short_plot(open_chart):
    model = _draw(open_chart("AcPlot", 190), "plotModel", bode()[0])
    scene = model.scene
    assert [e["style"] for e in scene["legend"]] == ["continua", "discontinua"]
    assert scene["rect"][3] < scene["legend"][0]["y"] < 190 - 18


def test_timing_inputs_and_outputs_are_told_apart(open_chart):
    view = open_chart("AcTiming")
    model = _draw(view, "timingModel", capture())
    assert model.scene["lanes"][0]["role"] == ""
    view.rootObject().setProperty("inputs", ["ch1"])
    QTest.qWait(100)
    assert model.scene["lanes"][0]["role"] == "entrada"
