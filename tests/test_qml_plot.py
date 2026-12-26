# SPDX-License-Identifier: MIT
"""UI-23: gráfica 2D dibujada en QML (`qml/AcPlot.qml` + `ui/qml_plot.py`)."""

from decimal import Decimal

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QObject, QPoint, QPointF, Qt, QUrl, qInstallMessageHandler  # noqa: E402
from PySide6.QtGui import QWheelEvent  # noqa: E402
from PySide6.QtQuick import QQuickView  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from academic_core.ui import qml_base  # noqa: E402
from academic_core.ui.plot import Curva, Cursor, Ejes, Flecha, Marcador  # noqa: E402


def _points(n=200, k=37):
    return tuple((Decimal(x), Decimal(x * x % k)) for x in range(1, n))


def _figure(log=False):
    return (Ejes(x_log=log, etiqueta_x="f", etiqueta_izq="G"),
            (Curva("v1", _points()), Curva("v2", _points(k=11), estilo="discontinua"),
             Curva("v3", _points(k=5), estilo="puntos")),
            (Cursor(Decimal(50), "c1"),), (Marcador(Decimal(100), Decimal(3), "P"),),
            (Flecha(Decimal(60), Decimal(10), Decimal(1), Decimal(1)),))


@pytest.fixture
def view(qapp):
    from academic_core.ui import qml_plot  # noqa: F401 — registra «PlotModel»
    messages = []
    old = qInstallMessageHandler(lambda _t, _c, text: messages.append(text))
    view = QQuickView()
    qml_base.install(view.engine())
    view.setSource(QUrl.fromLocalFile(str(qml_base.QML_DIR / "AcPlot.qml")))
    assert not view.errors(), view.errors()
    view.resize(560, 300)
    view.show()
    QTest.qWait(50)
    yield view
    view.close()
    qInstallMessageHandler(old)
    assert not [m for m in messages if "AcPlot" in m], messages


def _model(view):
    return view.rootObject().findChild(QObject, "plotModel")


@pytest.mark.parametrize("log", [False, True])
def test_figure_is_drawn_with_every_element(view, log):
    blank = view.grabWindow()
    view.rootObject().setProperty("figure", _figure(log))
    QTest.qWait(200)
    model = _model(view)
    scene = model.scene
    assert view.grabWindow() != blank
    assert [c["style"] for c in scene["curves"]] == ["continua", "discontinua", "puntos"]
    assert scene["curves"][0]["lines"] and scene["curves"][2]["points"]
    assert scene["cursors"] and scene["markers"] and scene["arrows"] and len(scene["legend"]) == 3
    assert "v1" in model.summary and model.readout.startswith("x = 50")


def test_large_curve_is_decimated_into_columns(view):
    view.rootObject().setProperty("figure", (Ejes(), (Curva("g", _points(20000, 97)),)))
    QTest.qWait(100)
    columns = _model(view).scene["curves"][0]["columns"]
    assert 0 < len(columns) <= 560


def test_wheel_keys_drag_and_reset_change_the_view(view):
    view.rootObject().setProperty("figure", _figure())
    QTest.qWait(50)
    model = _model(view)
    full = model.plot.vista_x()
    pos = QPointF(280, 140)
    QApplication.sendEvent(view, QWheelEvent(pos, pos, QPoint(), QPoint(0, 120), Qt.MouseButton.NoButton,
                                             Qt.KeyboardModifier.NoModifier,
                                             Qt.ScrollPhase.NoScrollPhase, False))
    zoomed = model.plot.vista_x()
    assert zoomed[1] - zoomed[0] < full[1] - full[0]
    QTest.mousePress(view, Qt.MouseButton.LeftButton, pos=QPoint(280, 140))
    QTest.mouseMove(view, QPoint(200, 140))
    QTest.mouseRelease(view, Qt.MouseButton.LeftButton, pos=QPoint(200, 140))
    assert model.plot.vista_x() != zoomed
    model.resetView()
    assert model.plot.vista_x() == full
    QTest.keyClick(view, Qt.Key.Key_Plus)
    assert model.plot.vista_x() != full
    QTest.keyClick(view, Qt.Key.Key_0)
    assert model.plot.vista_x() == full


def test_shift_drag_frames_the_rectangle(view):
    view.rootObject().setProperty("figure", _figure())
    QTest.qWait(50)
    model = _model(view)
    shift = Qt.KeyboardModifier.ShiftModifier.value
    model.mouse("press", 150, 80, shift)
    model.mouse("move", 350, 180, shift)
    assert model.scene["zoomRect"]
    model.mouse("release", 350, 180, shift)
    assert model.plot.zoom > 1 and model.plot.zoom_y > 1 and not model.scene["zoomRect"]


def test_empty_figure_clears(view):
    view.rootObject().setProperty("figure", _figure())
    view.rootObject().setProperty("figure", None)
    assert _model(view).scene == {"empty": True}
