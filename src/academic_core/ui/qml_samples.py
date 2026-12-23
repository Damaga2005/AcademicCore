# SPDX-License-Identifier: MIT
"""UI-10: el puente de «Procesar muestras» (``samples``)."""

from __future__ import annotations

from PySide6.QtCore import Property, Signal

from academic_core.application import noise_spectrum_study as noise
from academic_core.application import pulse_detection_study as echo
from academic_core.application import quantization_study as quantize
from academic_core.application import rate_change_study as rate
from academic_core.application import window_study as windows
from academic_core.domain.signals.pcm import LAWS
from academic_core.domain.signals.pulse_compression import PULSES
from academic_core.domain.signals.window_measure import WINDOWS

from .qml_study import Field, StudyBridge, Tool


class SamplesBridge(StudyBridge):
    changed = Signal()
    figured = Signal()
    KEY = "signals/samples"
    TITLE = "Procesar muestras"
    TOOLS = (
        Tool("quantize", "Cuantificar", quantize, "El ruido que deja un conversor de B bits, con escalón uniforme o con las leyes de telefonía.",
             (Field("law", "Escalón", options=LAWS), Field("source", "Señal", options=quantize.SOURCES), Field("bits", "Bits"), Field("span", "Margen (V)", "1, o 0; 5"), Field("level", lambda t: quantize.LEVEL[t["source"]]), Field("fm", "fm (Hz)")), "bits"),
        Tool("rate", "Cambiar fm", rate, "Pasar de una velocidad de muestreo a otra: L/M, el filtro que hace falta y qué le pasa a cada tono.",
             (Field("old", "fm de ahora (Hz)"), Field("new", "fm nueva (Hz)"), Field("keep", "Banda que se conserva (Hz)"), Field("atten", "Atenuación (dB)"), Field("tones", "Tonos (Hz), separados por ;", "1000; 5000", wide=True)), shares=(8, 16, 9, 9)),
        Tool("windows", "Ventanas", windows, "Qué ventana conviene para ver dos tonos, con cada una medida.",
             (Field("window", "Ventana", options=WINDOWS), Field("size", "Muestras L"), Field("fm", "fm (Hz)"), Field("f1", "f1 (Hz)"), Field("f2", "f2 (Hz)"), Field("below", "El segundo, más bajo (dB)", "0"), Field("beta", "β de Kaiser", "6")), "window", (13, 11, 9, 9, 9, 9, 7)),
        Tool("noise", "Ruido", noise, "Densidad espectral de un tono con ruido (Welch): cuánto promediar y qué resolución se pierde.",
             (Field("window", "Ventana", options=noise.WINDOWS), Field("fm", "fm (Hz)"), Field("count", "Muestras"), Field("segment", "Tramo"), Field("overlap", "Solape (%)"), Field("tone", "Tono (Hz)", "sin tono"), Field("amp", "Amplitud del tono (V)", "0"), Field("sigma", "Ruido σ (V)")), "segment", (7, 7, 9, 15, 7, 12)),
        Tool("echo", "Detectar un eco", echo, "Medir una distancia por el eco de un pulso, con el filtro adaptado.",
             (Field("pulse", "Pulso", options=PULSES), Field("size", "Muestras del pulso"), Field("fm", "fm (Hz)"), Field("distance", "Distancia (m)"), Field("speed", "Velocidad (m/s)"), Field("snr", "S/N de cada muestra (dB)")), "pulse", (14, 8, 8, 9, 10, 8, 8)))

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        return self._view()

    @Property("QVariant", notify=figured)
    def marks(self) -> dict:
        return self._marks()

    @Property("QVariant", notify=figured)
    def plot(self):
        return self._plot()


__all__ = ["SamplesBridge"]
