# SPDX-License-Identifier: MIT
"""Vector (SVG) export of the SignalsLab plot widgets from the UI (SIG-GAP-01).

Every plot widget of the panel gets a context-menu action «Exportar SVG…»
that writes what the widget paints, at its current size and theme, as an
SVG document (``QSvgGenerator`` + ``QWidget.render``). The paint code is the
widget's own ``paintEvent``; nothing is re-drawn, so the file shows exactly
what the user sees, as vectors.

The data-fidelity exporters (``export_*_svg``) remain the programmatic,
mark-annotated route; this module is the interactive route.
"""
from __future__ import annotations

from typing import List, Optional, Tuple, Type

from PySide6.QtCore import QBuffer, QIODevice, QRect, QSize, Qt
from PySide6.QtGui import QAction
from PySide6.QtSvg import QSvgGenerator
from PySide6.QtWidgets import QFileDialog, QWidget

EXPORT_ACTION_TEXT = "Exportar SVG…"


def plot_widget_types() -> Tuple[Type[QWidget], ...]:
    """Every SignalsLab plot widget class (the 23 audited renderers)."""
    from academic_core.ui import signals_plots as sp
    from academic_core.ui.audio_oscilloscope_plots import AudioOscilloscopeWidget
    from academic_core.ui.audio_spectrum_plots import AudioSpectrumPlotWidget, HarmonicBarPlotWidget
    from academic_core.ui.convolution_regime_plots import ConvolutionRegimesPlotWidget
    from academic_core.ui.dtmf_power_plots import DTMFPowerPlotWidget
    from academic_core.ui.gibbs_oscilloscope_plots import GibbsOscilloscopeWidget
    from academic_core.ui.xy_curve_plots import XYCurvePlotWidget

    names = [
        "PoleZeroPlotWidget", "StemPlotWidget", "FrequencyResponsePlotWidget", "SamplingSpectrumPlotWidget",
        "BodePlotWidget", "WindowedSpectrumPlotWidget", "QuantizationPlotWidget", "FDMSpectrumPlotWidget",
        "CorrelationRadarPlotWidget", "SpectrogramPlotWidget", "ConstellationPlotWidget", "EyeDiagramPlotWidget",
        "BERWaterfallPlotWidget", "SmithChartPlotWidget", "SParameterPlotWidget", "LinkBudgetPlotWidget",
    ]
    return tuple(getattr(sp, n) for n in names) + (
        AudioOscilloscopeWidget, AudioSpectrumPlotWidget, HarmonicBarPlotWidget, ConvolutionRegimesPlotWidget,
        DTMFPowerPlotWidget, GibbsOscilloscopeWidget, XYCurvePlotWidget,
    )


def widget_to_svg(widget: QWidget, size: Optional[QSize] = None) -> str:
    """SVG text of ``widget`` painted at ``size`` (default: its current size)."""
    sz = size or widget.size()
    if sz.width() < 1 or sz.height() < 1:
        sz = widget.sizeHint() if widget.sizeHint().isValid() else QSize(560, 300)
    if widget.size() != sz:
        widget.resize(sz)
    # A widget inside a layout may be given another geometry when it is
    # polished/rendered: the document must declare the size it really paints
    # at, so render again until the declared and painted sizes agree.
    for _ in range(3):
        sz = widget.size()
        buf = QBuffer()
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        gen = QSvgGenerator()
        gen.setOutputDevice(buf)
        gen.setSize(sz)
        gen.setViewBox(QRect(0, 0, sz.width(), sz.height()))
        gen.setTitle(widget.accessibleName() or widget.objectName() or type(widget).__name__)
        gen.setDescription("AcademicCore · SignalsLab")
        widget.render(gen)  # the widget's own paintEvent, redirected to the SVG device
        buf.close()
        if widget.size() == sz:
            break
    else:
        raise RuntimeError("el widget cambia de tamaño en cada render; SVG no fiable")
    return bytes(buf.data()).decode("utf-8")


def save_widget_svg(widget: QWidget, path: str) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(widget_to_svg(widget))


def _ask_and_save(widget: QWidget) -> None:
    path, _ = QFileDialog.getSaveFileName(widget, EXPORT_ACTION_TEXT, "grafica.svg", "SVG (*.svg)")
    if path:
        if not path.lower().endswith(".svg"):
            path += ".svg"
        save_widget_svg(widget, path)


def install_svg_export(root: QWidget) -> List[QWidget]:
    """Add the «Exportar SVG…» context action to every plot widget under ``root``.

    Idempotent. Returns the widgets that carry the action.
    """
    types = plot_widget_types()
    found = [w for w in root.findChildren(QWidget) if isinstance(w, types)]
    for w in found:
        if any(a.text() == EXPORT_ACTION_TEXT for a in w.actions()):
            continue
        act = QAction(EXPORT_ACTION_TEXT, w)
        act.setObjectName("export_svg_action")
        act.triggered.connect(lambda _checked=False, ww=w: _ask_and_save(ww))
        w.addAction(act)
        w.setContextMenuPolicy(Qt.ContextMenuPolicy.ActionsContextMenu)
        if not w.accessibleDescription():
            w.setAccessibleDescription(f"Gráfica. Menú contextual: «{EXPORT_ACTION_TEXT}» guarda la vista como SVG.")
    return found
