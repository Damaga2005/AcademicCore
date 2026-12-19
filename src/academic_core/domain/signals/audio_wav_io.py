"""Lectura/escritura WAV de audio."""
from __future__ import annotations
import io
import struct
import wave
from typing import List, Sequence, Tuple
from academic_core.domain.signals.errors import SignalsError, SignalsStatus

# ---------------------------------------------------------------------------
# 1. Pure-Python WAV File I/O Engine
# ---------------------------------------------------------------------------

def write_wav_bytes(
    samples: Sequence[float],
    sample_rate: int = 44100,
    normalize: bool = True,
    peak_level: float = 0.95,
) -> bytes:
    """Encode 1D floating-point audio samples into valid 16-bit PCM RIFF WAV bytes.

    Samples are assumed to be in [-1.0, 1.0].
    """
    if not samples:
        return b""
    sample_rate = max(1000, int(sample_rate))

    # Optional normalization to prevent clipping while maximizing dynamic range
    vals = list(samples)
    if normalize:
        max_abs = max(abs(s) for s in vals)
        if max_abs > 1e-6:
            scale = peak_level / max_abs
            vals = [s * scale for s in vals]

    # Convert to 16-bit signed integer [-32768, 32767]
    int_samples: List[int] = []
    for s in vals:
        clamped = max(-1.0, min(1.0, s))
        int_val = int(round(clamped * 32767.0))
        int_samples.append(max(-32768, min(32767, int_val)))

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)  # Mono
        wf.setsampwidth(2)  # 16-bit
        wf.setframerate(sample_rate)
        packed = struct.pack(f"<{len(int_samples)}h", *int_samples)
        wf.writeframes(packed)

    return buf.getvalue()


def save_wav_file(
    file_path: str,
    samples: Sequence[float],
    sample_rate: int = 44100,
    normalize: bool = True,
) -> None:
    """Save audio samples to a 16-bit PCM WAV file on disk."""
    wav_bytes = write_wav_bytes(samples, sample_rate=sample_rate, normalize=normalize)
    with open(file_path, "wb") as f:
        f.write(wav_bytes)


def load_wav_bytes(wav_bytes: bytes) -> Tuple[List[float], int]:
    """Parse RIFF WAV bytes and return normalized floating-point samples in [-1.0, 1.0] and sample rate."""
    buf = io.BytesIO(wav_bytes)
    with wave.open(buf, "rb") as wf:
        n_channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        sample_rate = wf.getframerate()
        n_frames = wf.getnframes()
        raw_frames = wf.readframes(n_frames)

    if sampwidth == 1:
        # 8-bit unsigned PCM [0, 255]
        fmt = f"{n_frames * n_channels}B"
        unpacked = struct.unpack(fmt, raw_frames)
        samples = [(v - 128) / 128.0 for v in unpacked]
    elif sampwidth == 2:
        # 16-bit signed PCM [-32768, 32767]
        fmt = f"<{n_frames * n_channels}h"
        unpacked = struct.unpack(fmt, raw_frames)
        samples = [v / 32768.0 for v in unpacked]
    elif sampwidth == 3:
        # 24-bit signed PCM
        samples = []
        for i in range(0, len(raw_frames), 3):
            val = int.from_bytes(raw_frames[i : i + 3], byteorder="little", signed=True)
            samples.append(val / 8388608.0)
    elif sampwidth == 4:
        # 32-bit signed PCM
        fmt = f"<{n_frames * n_channels}i"
        unpacked = struct.unpack(fmt, raw_frames)
        samples = [v / 2147483648.0 for v in unpacked]
    else:
        raise SignalsError(SignalsStatus.INVALID, f"Unsupported WAV sample width: {sampwidth * 8} bits")

    # If stereo or multichannel, downmix to mono by averaging channels
    if n_channels > 1:
        mono_samples = []
        for i in range(0, len(samples), n_channels):
            mono_samples.append(sum(samples[i : i + n_channels]) / float(n_channels))
        samples = mono_samples

    return samples, sample_rate


def duration_seconds(n_samples: int, sample_rate: int) -> float:
    """Duration N/fs of a buffer (2026-12-19, SIG-GAP-03: the audio tab computed it)."""
    if n_samples < 0 or not sample_rate or sample_rate <= 0:
        raise SignalsError(SignalsStatus.INVALID, "n_samples >= 0 and sample_rate > 0 required")
    return n_samples / float(sample_rate)


def load_wav_file(file_path: str) -> Tuple[List[float], int]:
    """Load WAV file from disk and return mono samples and sample rate."""
    with open(file_path, "rb") as f:
        return load_wav_bytes(f.read())


