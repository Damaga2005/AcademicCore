# SPDX-License-Identifier: MIT
"""UI-23: cronogramas en QML (``qml/AcTiming.qml``). La geometría es ``layout_waveform``."""

from __future__ import annotations

import json
from dataclasses import asdict

from PySide6.QtCore import Property, QObject, Signal, Slot
from PySide6.QtQml import qmlRegisterType

from .waveform import LEFT, RIGHT, TOP, AXIS, layout_waveform


class TimingModel(QObject):
    changed = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._figure = None
        self._inputs: list = []
        self._width = 0

    def _get_figure(self):
        return self._figure

    def _set_figure(self, figure) -> None:
        """Una ``CaptureView``, como ``WaveformWidget.set_view``."""
        self._figure = figure
        self.changed.emit()

    figure = Property("QVariant", _get_figure, _set_figure, notify=changed)

    def _get_inputs(self):
        return self._inputs

    def _set_inputs(self, inputs) -> None:
        """Los canales que son entradas; la captura no lo dice, lo sabe la pantalla."""
        if hasattr(inputs, "toVariant"):
            inputs = inputs.toVariant()
        self._inputs = list(inputs or [])
        self.changed.emit()

    inputs = Property("QVariant", _get_inputs, _set_inputs, notify=changed)

    def _layout(self):
        return layout_waveform(self._figure, max(self._width, LEFT + RIGHT + 100))

    @Property("QVariant", notify=changed)
    def scene(self) -> dict:
        data = asdict(self._layout())
        for lane in data["lanes"]:
            lane["role"] = ("" if not self._inputs else
                            "entrada" if lane["channel_id"] in self._inputs else "salida")
        data.update(top=TOP, axis=AXIS, left=LEFT)
        return json.loads(json.dumps(data))  # tuplas → listas: QML no recorre tuplas

    @Property(int, notify=changed)
    def contentHeight(self) -> int:  # noqa: N802 — nombre visto desde QML
        return self._layout().height

    @Property(str, notify=changed)
    def summary(self) -> str:
        g = self._layout()
        return g.message or "; ".join(
            f"{lane.label}: empieza en {lane.initial}, "
            f"{sum(e.count for e in lane.edges)} transiciones" for lane in g.lanes)

    @Slot(float)
    def resize(self, width: float) -> None:
        self._width = int(width)
        self.changed.emit()


qmlRegisterType(TimingModel, "AcademicCore", 1, 0, "TimingModel")
