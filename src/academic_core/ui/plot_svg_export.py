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

import re

from typing import List, Optional, Tuple, Type

from PySide6.QtCore import QBuffer, QEvent, QIODevice, QObject, QRect, QSize, Qt
from PySide6.QtGui import QAction, QContextMenuEvent
from PySide6.QtSvg import QSvgGenerator
from PySide6.QtWidgets import QFileDialog, QWidget

EXPORT_ACTION_TEXT = "Exportar SVG…"
PNG_ACTION_TEXT = "Exportar PNG…"
CSV_ACTION_TEXT = "Exportar CSV…"
TABLE_ACTION_TEXT = "Tabla de valores…"
#: context actions installed on every plot widget, in menu order
PLOT_ACTION_TEXTS = (EXPORT_ACTION_TEXT, PNG_ACTION_TEXT, CSV_ACTION_TEXT, TABLE_ACTION_TEXT)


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


def _AXIS_ZOOM_TYPES() -> Tuple[Type[QWidget], ...]:  # noqa: N802
    """Widgets with a real axis zoom of their own (no magnifier)."""
    from academic_core.ui.spectrogram_plots import SpectrogramPlotWidget
    from academic_core.ui.xy_curve_plots import XYCurvePlotWidget

    return (XYCurvePlotWidget, SpectrogramPlotWidget)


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
    from academic_core.ui.plot_magnifier import refresh_if_magnified

    for _ in range(3):
        refresh_if_magnified(widget)  # export what is shown (magnifier view)
        sz = widget.size()
        buf = QBuffer()
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        gen = QSvgGenerator()
        gen.setOutputDevice(buf)
        gen.setSize(sz)
        # Qt writes width/height in mm from this resolution (default 72 dpi);
        # SVG/CSS consumers map mm at 96 px/in, so 72 made every export 4/3
        # too large outside Qt (found with Cairo). 96 → 1 widget px = 1 CSS px.
        gen.setResolution(96)
        gen.setViewBox(QRect(0, 0, sz.width(), sz.height()))
        gen.setTitle(widget.accessibleName() or widget.objectName() or type(widget).__name__)
        # SIG-GAP-05: engine version and attached record (the accessible description is
        # live UI state, e.g. cursor read-outs, and is refreshed only while painting)
        from academic_core.application.signals_service import SignalsService
        from academic_core.ui.plot_data_tables import widget_record

        gen.setDescription(SignalsService.export_description(widget_record(widget)))
        widget.render(gen)  # the widget's own paintEvent, redirected to the SVG device
        buf.close()
        if widget.size() == sz:
            break
    else:
        raise RuntimeError("el widget cambia de tamaño en cada render; SVG no fiable")
    return _exact_px_size(bytes(buf.data()).decode("utf-8"), sz)


_ROOT_SIZE = re.compile(r'(<svg\b[^>]*?)\swidth="[^"]*"\s+height="[^"]*"', re.S)


def _exact_px_size(svg: str, sz: QSize) -> str:
    """Declare the root size in exact CSS px.

    QSvgGenerator writes it in mm with six significant digits (560 px →
    "148.167mm" = 560.0012 px); librsvg and Cairo round that up, so the
    export came out 1 px wider than the widget there (found with librsvg
    and the PDF consumers, 2026-12-19)."""
    out, n = _ROOT_SIZE.subn(rf'\1 width="{sz.width()}" height="{sz.height()}"', svg, count=1)
    if n != 1:
        raise RuntimeError("cabecera SVG inesperada de QSvgGenerator")
    return out


def save_widget_svg(widget: QWidget, path: str) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(widget_to_svg(widget))


def _ask_and_save(widget: QWidget) -> None:
    path, _ = QFileDialog.getSaveFileName(widget, EXPORT_ACTION_TEXT, "grafica.svg", "SVG (*.svg)")
    if path:
        if not path.lower().endswith(".svg"):
            path += ".svg"
        save_widget_svg(widget, path)


def _ask_and_save_as(widget: QWidget, title: str, default: str, filt: str, ext: str, saver) -> None:
    path, _ = QFileDialog.getSaveFileName(widget, title, default, filt)
    if path:
        if not path.lower().endswith(ext):
            path += ext
        saver(widget, path)


def open_value_table(widget: QWidget):
    """Show the navigable value table of ``widget`` (non-modal); returns the dialog."""
    from academic_core.ui.plot_data_tables import ValueTableDialog

    dlg = ValueTableDialog(widget)
    dlg.show()
    # take keyboard focus: a screen reader announces the table at once
    # (Orca on AT-SPI: without this the new window stayed unfocused)
    dlg.raise_()
    dlg.activateWindow()
    return dlg


def _plot_actions(w: QWidget):
    from academic_core.ui.plot_data_tables import save_widget_csv, save_widget_png

    return (
        (EXPORT_ACTION_TEXT, "export_svg_action", lambda: _ask_and_save(w)),
        (PNG_ACTION_TEXT, "export_png_action",
         lambda: _ask_and_save_as(w, PNG_ACTION_TEXT, "grafica.png", "PNG (*.png)", ".png", save_widget_png)),
        (CSV_ACTION_TEXT, "export_csv_action",
         lambda: _ask_and_save_as(w, CSV_ACTION_TEXT, "grafica.csv", "CSV (*.csv)", ".csv", save_widget_csv)),
        (TABLE_ACTION_TEXT, "value_table_action", lambda: open_value_table(w)),
    )


class _KeyboardContextMenu(QObject):
    """Shift+F10 opens the plot context menu, as the Menu key does.

    Qt maps only the Menu key to a keyboard ``QContextMenuEvent``; Shift+F10
    is the usual shortcut on keyboards without that key (found with Orca on
    a real AT-SPI session: Shift+F10 on a plot did nothing).
    """

    def eventFilter(self, obj, event):  # noqa: N802 (Qt API)
        if (event.type() == QEvent.Type.KeyPress and event.key() == Qt.Key.Key_F10
                and event.modifiers() == Qt.KeyboardModifier.ShiftModifier
                and isinstance(obj, QWidget)):
            centre = obj.rect().center()
            ev = QContextMenuEvent(QContextMenuEvent.Reason.Keyboard, centre, obj.mapToGlobal(centre))
            # QWidget.event dispatches the context-menu event to the
            # ActionsContextMenu policy (shows a QMenu with the actions)
            obj.event(ev)
            return True
        return False


_KEYBOARD_MENU_FILTER: Optional[_KeyboardContextMenu] = None


def _keyboard_menu_filter() -> _KeyboardContextMenu:
    global _KEYBOARD_MENU_FILTER
    if _KEYBOARD_MENU_FILTER is None:
        _KEYBOARD_MENU_FILTER = _KeyboardContextMenu()
    return _KEYBOARD_MENU_FILTER


def install_svg_export(root: QWidget) -> List[QWidget]:
    """Add the plot context actions (SVG, PNG, CSV, value table) to every
    plot widget under ``root``.

    Idempotent. Returns the widgets that carry the actions.
    """
    types = plot_widget_types()
    found = [w for w in root.findChildren(QWidget) if isinstance(w, types)]
    for w in found:
        have = {a.text() for a in w.actions()}
        for text, name, fn in _plot_actions(w):
            if text in have:
                continue
            act = QAction(text, w)
            act.setObjectName(name)
            act.triggered.connect(lambda _checked=False, f=fn: f())
            w.addAction(act)
        w.setContextMenuPolicy(Qt.ContextMenuPolicy.ActionsContextMenu)
        # keyboard users reach the context menu (Menu key / Shift+F10) only
        # on a focusable widget
        if w.focusPolicy() == Qt.FocusPolicy.NoFocus:
            w.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        if not w.property("_kbd_context_menu"):
            w.installEventFilter(_keyboard_menu_filter())
            w.setProperty("_kbd_context_menu", True)
        if not isinstance(w, _AXIS_ZOOM_TYPES()):
            # legacy painters: vector magnifier + data cursors (plot_magnifier)
            from academic_core.ui.plot_magnifier import install_magnifier

            install_magnifier(w)
        if not w.accessibleDescription():
            w.setAccessibleDescription(
                "Gráfica. Menú contextual: exportar SVG, PNG o CSV y tabla de valores navegable.")
    return found
