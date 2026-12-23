# SPDX-License-Identifier: MIT
"""Entrada de audio WAV y MP3 para SignalsLab (SIGNALS_LAB.md §27.1).

- WAV: delega en ``domain/signals/audio_wav_io.load_wav_with_acquisition``.
- MP3: decodifica a WAV PCM de 16 bits vía ``ffmpeg`` si está disponible en ``PATH``;
  si no hay decodificador disponible, falla cerrado con ``SignalsStatus.UNAVAILABLE``
  (sin simular datos ni depender de librerías externas obligatorias).
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Tuple

from academic_core.domain.signals.audio_wav_io import WavLoadReport, load_wav_with_acquisition
from academic_core.domain.signals.errors import SignalsError, SignalsStatus


def mp3_decoder_available() -> bool:
    """Indica si existe un decodificador MP3 utilizable en el sistema (``ffmpeg``)."""
    return shutil.which("ffmpeg") is not None


def load_audio_with_acquisition(path: str | Path) -> WavLoadReport:
    """Carga un fichero de audio ``.wav`` o ``.mp3`` preservando adquisición."""
    p = Path(path)
    if not p.exists() or not p.is_file():
        raise SignalsError(SignalsStatus.INVALID, f"Fichero de audio no encontrado: {p}")
    ext = p.suffix.lower()
    if ext == ".wav":
        return load_wav_with_acquisition(p.read_bytes(), source=p.name)
    if ext == ".mp3":
        ffmpeg = shutil.which("ffmpeg")
        if ffmpeg is None:
            raise SignalsError(
                SignalsStatus.UNAVAILABLE,
                "Decodificación MP3 no disponible: instala 'ffmpeg' en PATH o convierte el audio a WAV.",
            )
        proc = subprocess.run(
            [ffmpeg, "-v", "error", "-i", str(p), "-f", "wav", "-acodec", "pcm_s16le", "pipe:1"],
            capture_output=True,
            check=False,
            timeout=30,
        )
        if proc.returncode != 0 or not proc.stdout:
            err = proc.stderr.decode("utf-8", errors="replace").strip()
            raise SignalsError(SignalsStatus.INVALID, f"Error decodificando MP3 con ffmpeg: {err or 'salida vacía'}")
        return load_wav_with_acquisition(proc.stdout, source=p.name)
    raise SignalsError(SignalsStatus.INVALID, f"Formato de audio no soportado: {ext!r} (usa .wav o .mp3)")
