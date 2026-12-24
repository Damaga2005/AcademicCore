# SPDX-License-Identifier: MIT
"""UI-10: el puente de «Escuchar» (``ear``). Las cuentas son de ``audio_study``."""

from __future__ import annotations

import base64
import json
from decimal import Decimal
from pathlib import Path

import numpy as np
from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Property, Signal, Slot
from PySide6.QtGui import QColor, QGuiApplication, QImage
from PySide6.QtWidgets import QFileDialog

from academic_core.application import audio_study as A

from .save_file import save
from .plot import Curva, Ejes, limites_redondos
from .qml_devices import _Saved
from .sound import Player

MODES = (("sweep", "Barrido"), ("tone", "Tono"), ("keys", "Teclas"), ("file", "Un WAV"))
_FIELDS = {"sweep": ("lo", "hi", "seconds", "fm"), "tone": ("freq", "fm"), "keys": ("text", "each", "gap", "snr", "fm"), "file": ("path", "fm")}
_WORK = {"sweep": A.sweep, "tone": A.tone, "keys": A.keys, "file": A.recording}
_EXAMPLES = {"sweep": A.SWEEPS, "tone": A.TONES, "keys": A.KEYS}
_CHOICES = {"size": tuple((str(s), f"{s} muestras") for s in A.SIZES), "window": tuple((i, n) for i, n, _w in A.WINDOWS), "range": tuple((r, f"{r} dB") for r in A.RANGES)}


def _dec(v: float) -> Decimal:
    return Decimal(repr(float(v)))


def _first() -> dict[str, dict[str, str]]:
    return {**{m: dict(zip(_FIELDS[m], rows[0][2:], strict=True)) for m, rows in _EXAMPLES.items()}, "file": {"path": "", "fm": ""}}


class AudioBridge(_Saved):
    changed = Signal()
    figured = Signal()
    KEY = "signals/audio"

    def __init__(self, nav, parent=None) -> None:
        self._mode, self._texts = "sweep", _first()
        self._look = {"size": "256", "window": "hann", "range": "60"}
        self._share = 0.5
        self._found = A.Study()
        self._heard = ""
        self._stamp = 0
        super().__init__(nav, parent)
        self._player = Player(self)

    def _load(self, d: dict) -> None:
        texts = {m: {k: str(d["texts"][m][k]) for k in keys} for m, keys in _FIELDS.items()}
        look = {k: str(d["look"][k]) for k in _CHOICES}
        if d["mode"] in _FIELDS and all(v in dict(_CHOICES[k]) for k, v in look.items()):
            self._mode, self._texts, self._look = d["mode"], texts, look

    def _job(self) -> tuple:
        t = self._texts[self._mode]
        size, window = self._look["size"], self._look["window"]
        return (self._mode, json.dumps(t), size, window), _WORK[self._mode], *(t[k] for k in _FIELDS[self._mode]), size, window

    def _put(self, found) -> None:
        self._found = found
        self._stamp += 1

    def _go(self) -> None:
        self._heard = ""
        self._keep({"mode": self._mode, "texts": self._texts, "look": self._look})
        self._again()

    @Slot()
    def start(self) -> None:
        self._open = True
        self._again()

    @Slot()
    def leave(self) -> None:
        self._player.stop()
        super().leave()

    @Slot(str)
    def setMode(self, mode: str) -> None:  # noqa: N802
        if mode in _FIELDS and mode != self._mode:
            self._player.stop()
            self._mode, self._found = mode, A.Study()
            self.figured.emit()
            self._go()

    @Slot(str, str)
    def put(self, name: str, text: str) -> None:
        where = self._look if name in _CHOICES else self._texts[self._mode]
        text = text.strip()
        if name not in where or text == where[name] or name == "path" or name in _CHOICES and text not in dict(_CHOICES[name]):
            return
        where[name] = text
        if name == "range":                                                  # solo cambia cómo se pinta
            self._keep({"mode": self._mode, "texts": self._texts, "look": self._look})
            self.changed.emit()
            self.figured.emit()
        else:
            self._go()

    @Slot(str)
    def press(self, key: str) -> None:
        """Una tecla del teclado dibujado: se añade, y «<» quita la última."""
        t = self._texts["keys"]
        if self._mode == "keys" and (key == "<" or key in A.DTMF_KEYPAD):
            text = t["text"].rstrip()[:-1].rstrip() if key == "<" else t["text"] + key
            if text != t["text"] and len(text) <= 60:
                t["text"] = text
                self._go()

    @Slot(str)
    def example(self, name: str) -> None:
        e = next((e for e in _EXAMPLES.get(self._mode, ()) if e[0] == name), None)
        if e is not None:
            self._texts[self._mode] = dict(zip(_FIELDS[self._mode], e[2:], strict=True))
            self._go()

    @Slot()
    def pickFile(self) -> None:  # noqa: N802
        path, _filter = QFileDialog.getOpenFileName(None, "Abrir una grabación", "", "Sonido WAV (*.wav);;Todos (*)")
        if path and self._mode == "file":
            self._texts["file"]["path"] = path
            self._go()

    @Slot(float)
    def look(self, share: float) -> None:
        """El instante del que se dibuja el espectro: 0, el principio del dibujo; 1, el final."""
        share = min(1.0, max(0.0, share))
        if share != self._share:
            self._share = share
            self.changed.emit()
            self.figured.emit()

    @Slot(bool)
    def play(self, before: bool) -> None:
        wav = A.sound(self._found, before)
        self._heard = "" if self._player.play(wav) else "Este equipo no tiene salida de sonido. Puedes guardarlo como WAV."
        self.changed.emit()

    @Slot()
    def stop(self) -> None:
        self._player.stop()

    @Slot()
    def save(self) -> None:
        wav = A.sound(self._found)
        if not wav:
            return
        path, _filter = QFileDialog.getSaveFileName(None, "Guardar el sonido", "sonido.wav", "Sonido (*.wav)")
        if path:
            try:
                save(path, wav)
                self._heard = ""
            except OSError as e:
                self._heard = f"No se ha podido guardar: {e.strerror}."
            self.changed.emit()

    @Slot()
    def copyCode(self) -> None:  # noqa: N802
        if self._found.code:
            QGuiApplication.clipboard().setText(self._found.code)

    @Slot("QVariant", "QVariant", "QVariant", int, result=str)
    def picture(self, low, middle, high, _stamp: int) -> str:
        """El espectrograma como imagen, con los tres colores del tema: nada, medio y el máximo."""
        if self._found.map is None:
            return ""
        level = np.clip(A.picture(self._found) / float(self._look["range"]) + 1, 0, 1)
        stops = np.array([[c.red(), c.green(), c.blue()] for c in map(QColor, (low, middle, high))], dtype=float)
        ramp = np.stack([np.interp(np.linspace(0, 1, 256), (0, 0.6, 1), stops[:, i]) for i in range(3)], axis=1).round().astype(np.uint8)
        rgb = np.ascontiguousarray(ramp[(level * 255).round().astype(int)])
        rows, columns, _three = rgb.shape
        data = QByteArray()
        buffer = QBuffer(data)
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        QImage(rgb.data, columns, rows, 3 * columns, QImage.Format.Format_RGB888).save(buffer, "PNG")
        return "data:image/png;base64," + base64.b64encode(data.data()).decode()

    def _moment(self) -> A.Moment | None:
        return A.moment(self._found, self._share) if self._found.map is not None else None

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        f, t = self._found, self._texts[self._mode]
        m = f.map
        now = self._moment()
        examples = _EXAMPLES.get(self._mode, ())
        nothing = self._mode == "file" and not t["path"]
        return {"mode": self._mode, "modes": [{"id": i, "text": n} for i, n in MODES], "texts": t, "look": self._look, "choices": {k: [{"id": i, "text": n} for i, n in rows] for k, rows in _CHOICES.items()},
                "file": Path(self._texts["file"]["path"]).name, "empty": nothing, "error": "" if nothing else self._message or f.error, "ready": m is not None and not f.error, "kpi": f.kpi, "heads": f.heads, "table": f.table, "steps": f.steps, "notes": f.notes,
                "checks": f.checks, "passed": len([c for c in f.checks if c["ok"]]), "code": f.code, "before": f.before is not None, "heard": self._heard, "stamp": self._stamp,
                "from": float(m.times[0]) if m else 0.0, "to": float(m.times[-1]) if m else 1.0, "top": float(m.freqs[-1]) if m else 1.0,
                "times": [A._time(float(m.times[0] + (m.times[-1] - m.times[0]) * i / 4)) for i in range(5)] if m else [], "freqs": [A._hz(float(m.freqs[-1]) * i / 4) for i in range(5)] if m else [],
                "share": self._share, "at": A._time(now.at) if now else "", "peaks": now.peaks if now else [],
                "example": next((e[0] for e in examples if tuple(t.values()) == tuple(e[2:])), ""), "examples": [{"id": e[0], "text": e[1]} for e in examples]}

    @Property("QVariant", notify=figured)
    def wave(self):
        lines = self._found.wave
        if not lines or not self.view["ready"]:
            return None
        ys = lines[0].y
        size = max(map(abs, ys)) or 1.0
        lo, hi = limites_redondos([_dec(-1.05 * size), _dec(1.05 * size)])
        return Ejes("t (s)", "", x_min=_dec(0), x_max=_dec(lines[0].x[-1]), y_min=lo, y_max=hi), (Curva("x[n]", tuple((_dec(a), _dec(b)) for a, b in zip(lines[0].x, ys, strict=True)), estilo="continua", color="series0"),), ()

    @Property("QVariant", notify=figured)
    def slice(self):
        now = self._moment()
        if now is None:
            return None
        line = now.line
        top = max(line.y)
        lo, hi = limites_redondos([_dec(max(-100.0, top - float(self._look["range"]))), _dec(top + 2)])
        floor = float(lo)
        return Ejes("f (Hz)", "dB", x_min=_dec(0), x_max=_dec(line.x[-1]), y_min=lo, y_max=hi), (Curva(line.name, tuple((_dec(a), _dec(max(b, floor))) for a, b in zip(line.x, line.y, strict=True)), estilo="continua", color="series0"),), ()


__all__ = ["MODES", "AudioBridge"]
