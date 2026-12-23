# SPDX-License-Identifier: MIT
"""Hacer sonar un WAV que está en memoria: en Windows con ``winsound`` y en los demás con Qt Multimedia, si hay salida."""

from __future__ import annotations

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QObject

from academic_core.domain.signals.audio_playback import AudioPlaybackService

HEADER = 44


class Player(QObject):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._sink = self._data = None

    def play(self, wav: bytes) -> bool:
        """``False`` si el equipo no tiene salida de sonido."""
        self.stop()
        if not wav:
            return False
        if AudioPlaybackService.play_wav_bytes(wav):
            return True
        try:
            from PySide6.QtMultimedia import QAudioFormat, QAudioSink, QMediaDevices
        except ImportError:
            return False
        out = QMediaDevices.defaultAudioOutput()
        if out.isNull():
            return False
        form = QAudioFormat()
        form.setSampleRate(int.from_bytes(wav[24:28], "little"))
        form.setChannelCount(1)
        form.setSampleFormat(QAudioFormat.SampleFormat.Int16)
        if not out.isFormatSupported(form):
            return False
        self._data = QBuffer(self)
        self._data.setData(QByteArray(wav[HEADER:]))
        self._data.open(QIODevice.OpenModeFlag.ReadOnly)
        self._sink = QAudioSink(out, form, self)
        self._sink.start(self._data)
        return True

    def stop(self) -> None:
        AudioPlaybackService.stop()
        if self._sink is not None:
            self._sink.stop()
            self._sink = self._data = None


__all__ = ["Player"]
