"""Reproduccion de audio del laboratorio."""
from __future__ import annotations
from typing import Sequence
from academic_core.domain.signals.audio_wav_io import write_wav_bytes
from .errors import engine_entry

# ---------------------------------------------------------------------------
# 7. Audio Playback Service
# ---------------------------------------------------------------------------

class AudioPlaybackService:
    """In-memory audio player.  Only Windows (``winsound``) is implemented: elsewhere the play methods return
    ``False`` and nothing sounds."""

    _is_playing: bool = False

    @classmethod
    def play_wav_bytes(cls, wav_bytes: bytes) -> bool:
        """Play WAV bytes asynchronously."""
        if not wav_bytes:
            return False
        try:
            import winsound

            winsound.PlaySound(wav_bytes, winsound.SND_MEMORY | winsound.SND_ASYNC)
            cls._is_playing = True
            return True
        except Exception:
            pass

        # No fallback for other platforms.
        return False

    @classmethod
    @engine_entry
    def play_samples(
        cls,
        samples: Sequence[float],
        sample_rate: int = 44100,
        normalize: bool = True,
    ) -> bool:
        """Encode float samples to WAV in memory and play."""
        wav_bytes = write_wav_bytes(samples, sample_rate=sample_rate, normalize=normalize)
        return cls.play_wav_bytes(wav_bytes)

    @classmethod
    def stop(cls) -> None:
        """Stop any ongoing audio playback."""
        try:
            import winsound

            winsound.PlaySound(None, winsound.SND_PURGE)
            cls._is_playing = False
        except Exception:
            pass


