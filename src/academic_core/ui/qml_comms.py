# SPDX-License-Identifier: MIT
"""UI-10: el puente de «Comunicaciones» (``comms``)."""

from __future__ import annotations

from PySide6.QtCore import Property, Signal

from academic_core.application import analog_modulation_study as analog
from academic_core.application import digital_link_study as digital
from academic_core.application import line_code_study as codes
from academic_core.application import noise_cascade_study as noise
from academic_core.domain.signals.line_codes import CODES

from .qml_study import Field, StudyBridge, Tool

_UNIT = {"fm": " (Hz)", "pm": " (rad)"}


class CommsBridge(StudyBridge):
    changed = Signal()
    figured = Signal()
    KEY = "signals/comms"
    TITLE = "Comunicaciones"
    TOOLS = (
        Tool("digital", "Digital", digital, "Banda, errores, constelación y ojo de una modulación digital, frente a las demás.",
             (Field("mod", "Modulación", options=tuple(k[:2] for k in digital.KINDS)), Field("rb", "Rb (bit/s)"), Field("alpha", "Caída α", "la que llena la banda"), Field("ebn0", "Eb/N0 (dB)", "la necesaria"), Field("target", "BER que quieres", "0,00001"),
              Field("band", "Banda disponible (Hz)", "3000, o 1000; 4000")), "mod", (8, 9, 15, 7, 7, 10, 12)),
        Tool("analog", "AM y FM", analog, "Rayas, potencias, banda y calidad con ruido, con un tono de mensaje.",
             (Field("kind", "Modulación", options=analog.KINDS), Field("ac", "Ac (V)"), Field("fc", "fc (Hz)"), Field("fm", "fm (Hz)"), Field("depth", lambda t: analog.DEPTH[t["kind"]] + _UNIT.get(t["kind"], "")), Field("load", "R (Ω)"), Field("gamma", "S/(N0·fm) (dB)", "sin ruido"))),
        Tool("codes", "Códigos de línea", codes, "De los bits a los niveles, con su espectro y su reloj.", (Field("code", "Código", options=CODES), Field("bits", "Bits", "1011 0010"), Field("rb", "Rb (bit/s)"), Field("a", "Amplitud A (V)")), "code", (14, 7, 7, 8, 16, 11)),
        Tool("noise", "Ruido por etapas", noise, "Figura de ruido de un receptor y la señal más pequeña que recibe bien.",
             (Field("stages", "Etapas: nombre, ganancia y figura de ruido en dB, separadas por ;", "LNA 20 1; Cable −6", wide=True), Field("ta", "Temperatura de antena (K)", "290"), Field("band", "Banda (Hz)"), Field("snr", "S/N que hace falta (dB)", "opcional"), Field("signal", "Señal que llega (dBm)", "opcional"))))

    def _also(self, name: str, text: str, now: dict) -> None:
        if name == "kind" and (text in _UNIT or now["kind"] in _UNIT):      # un índice de AM no vale como desviación en hercios
            now["depth"] = {"fm": now["fm"], "pm": "1"}.get(text, "0,5")

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        return self._view()

    @Property("QVariant", notify=figured)
    def marks(self) -> dict:
        return self._marks()

    @Property("QVariant", notify=figured)
    def plot(self):
        return self._plot()


__all__ = ["CommsBridge"]
