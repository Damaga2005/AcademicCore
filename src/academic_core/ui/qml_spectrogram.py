# SPDX-License-Identifier: MIT
"""UI-23: espectrograma en QML (``qml/AcSpectrogram.qml``).

Datos y mapa de color de ``SpectrogramPlotWidget``; aquí solo se reparte la matriz en
celdas de al menos un píxel. Cuando varias caen en la misma, manda la mayor (los picos
no desaparecen).
"""

from __future__ import annotations

from decimal import Decimal

from PySide6.QtCore import Property, QObject, Signal, Slot
from PySide6.QtQml import qmlRegisterType

from .regional import numero
from .signals_plot_common import _colormap_inferno
from .spectrogram_plots import SpectrogramPlotWidget

MIN_DB, MAX_DB = -80.0, 0.0  # la misma escala que el widget
MAX_COLUMNS, MAX_ROWS = 400, 128


def _color(db: float) -> str:
    return _colormap_inferno((db - MIN_DB) / (MAX_DB - MIN_DB)).name()


class SpectrogramModel(QObject):
    changed = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.view = SpectrogramPlotWidget()  # normaliza la matriz; no se muestra
        self._figure = None

    def _get_figure(self):
        return self._figure

    def _set_figure(self, figure) -> None:
        """``(tiempos, frecuencias, matriz_dB)``, como ``set_spectrogram``."""
        self._figure = figure
        self.view.set_spectrogram(*(figure or ([], [], [])))
        self.changed.emit()

    figure = Property("QVariant", _get_figure, _set_figure, notify=changed)

    @Property(str, notify=changed)
    def summary(self) -> str:
        v = self.view
        if not (v.matrix_db and v.times and v.freqs):
            return "Sin datos de espectrograma"
        peak, row, col = max((db, r, c) for r, line in enumerate(v.matrix_db)
                             for c, db in enumerate(line))
        return (f"Espectrograma de {min(v.times):.3g} a {max(v.times):.3g} s y de "
                f"{min(v.freqs):.4g} a {max(v.freqs):.4g} Hz; máximo {peak:.3g} dB en "
                f"{v.freqs[row]:.4g} Hz, {v.times[col]:.3g} s.")

    @Property("QVariant", notify=changed)
    def scene(self) -> dict:
        v = self.view
        if not (v.matrix_db and v.matrix_db[0] and v.times and v.freqs):
            return {"empty": True}
        n_rows, n_cols = len(v.matrix_db), len(v.matrix_db[0])
        rows, cols = min(n_rows, MAX_ROWS), min(n_cols, MAX_COLUMNS)

        def span(i, n, total):
            return range(i * total // n, max((i + 1) * total // n, i * total // n + 1))

        cells = [[_color(max(v.matrix_db[a][b] for a in span(r, rows, n_rows)
                             for b in span(c, cols, n_cols))) for c in range(cols)]
                 for r in range(rows)]  # fila 0 = frecuencia más baja
        f0, f1, t0, t1 = min(v.freqs), max(v.freqs), min(v.times), max(v.times)
        return {
            "empty": False, "cells": cells,
            "freqs": [f"{numero(f'{f / 1000:.1f}')} kHz" if f1 >= 1000 else f"{int(f)} Hz"
                      for f in (f0 + i * (f1 - f0) / 4 for i in range(5))],
            "times": [f"{numero(Decimal(f'{t0 + i * (t1 - t0) / 4:.2g}'))} s" for i in range(5)],
            "bar": [_color(MIN_DB + (MAX_DB - MIN_DB) * i / 63) for i in range(64)],
        }


qmlRegisterType(SpectrogramModel, "AcademicCore", 1, 0, "SpectrogramModel")
