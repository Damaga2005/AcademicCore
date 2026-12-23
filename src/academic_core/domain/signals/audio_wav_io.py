"""Lectura/escritura WAV de audio.

2026-12-20 (SIG-GAP-05), acquisition and provenance contract:

* the writer no longer clamps the sample rate in silence (it raised any f_s below
  1000 Hz to 1000 and truncated fractional rates): a rate that a RIFF header cannot
  hold exactly (non-integer, <= 0, > 2^32 - 1) is rejected;
* :func:`encode_wav` reports the normalisation gain, the peak and how many samples
  saturated, and uses the same full-scale convention (2^15) as the reader, so a
  write/read round trip has unity gain (it wrote ×32767 and read ÷32768);
* the file carries a LIST/INFO chunk: ISFT = engine version and, when given, ICMT =
  the JSON :class:`~academic_core.domain.signals.experiment_record.ExperimentRecord`;
* :func:`load_wav_with_acquisition` keeps the bit depth, the channel count, every
  channel, whether a downmix was applied, the INFO fields and the embedded record.
"""
from __future__ import annotations

import io
import math
import struct
import wave
from dataclasses import dataclass
from typing import Dict, List, Mapping, Optional, Sequence, Tuple

from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.experiment_record import (
    ENGINE_VERSION,
    AcquisitionInfo,
    ExperimentRecord,
    make_acquisition,
)
from .errors import engine_entry

PCM16_FULL_SCALE = 32768.0


# ---------------------------------------------------------------------------
# 1. Writer
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class WavEncodeReport:
    """What the encoder did to the data (nothing is changed in silence)."""

    sample_rate: int
    n_samples: int
    bits: int
    channels: int
    normalized: bool
    gain: float               # factor applied before quantization (1.0 when not normalised)
    peak_in: float            # max |x| of the input
    clipped_samples: int      # samples that saturated the 16-bit range
    quantization_step: float  # 1 LSB relative to full scale 1.0

    @property
    def acquisition(self) -> AcquisitionInfo:
        return make_acquisition(self.sample_rate, self.n_samples, "WAV escrito por el motor",
                                quantization_bits=self.bits, full_scale=1.0, channels=self.channels)

    def summary(self) -> str:
        return (f"{self.sample_rate} Hz, {self.n_samples} muestras, PCM {self.bits} bits "
                f"{'mono' if self.channels == 1 else f'{self.channels} canales'}; ganancia aplicada "
                f"×{self.gain:.6g}; muestras recortadas: {self.clipped_samples}")


def validate_wav_sample_rate(sample_rate: float) -> int:
    """The exact integer rate a RIFF header stores, or SignalsError (no rounding/clamping)."""
    if isinstance(sample_rate, bool) or not isinstance(sample_rate, (int, float)):
        raise SignalsError(SignalsStatus.INVALID, "sample_rate must be a number")
    if not math.isfinite(sample_rate) or sample_rate <= 0 or sample_rate != int(sample_rate) \
            or int(sample_rate) > 0xFFFFFFFF:
        raise SignalsError(SignalsStatus.INVALID,
                           f"a WAV file stores an integer sample rate in [1, 2^32-1]; got {sample_rate!r}")
    return int(sample_rate)


def _info_chunk(fields: Mapping[str, str]) -> bytes:
    body = b"INFO"
    for key, text in fields.items():
        if len(key) != 4 or not key.isascii():
            raise SignalsError(SignalsStatus.INVALID, f"INFO keys are 4 ASCII characters; got {key!r}")
        data = text.encode("utf-8") + b"\x00"
        body += key.encode("ascii") + struct.pack("<I", len(data)) + data
        if len(data) % 2:
            body += b"\x00"
    return b"LIST" + struct.pack("<I", len(body)) + body


@engine_entry
def encode_wav(
    samples: Sequence[float],
    sample_rate: float = 44100,
    normalize: bool = True,
    peak_level: float = 0.95,
    record: Optional[ExperimentRecord] = None,
    info: Optional[Mapping[str, str]] = None,
) -> Tuple[bytes, WavEncodeReport]:
    """Encode mono float samples (full scale ±1.0) as 16-bit PCM RIFF WAV bytes.

    Returns the bytes and a :class:`WavEncodeReport`.  With ``normalize`` the peak
    is scaled to ``peak_level`` (silence below 1e-6 is left as is, gain 1)."""
    fs = validate_wav_sample_rate(sample_rate)
    vals = [float(s) for s in samples]
    if not vals:
        raise SignalsError(SignalsStatus.EMPTY, "no samples to encode")
    if not all(math.isfinite(v) for v in vals):
        raise SignalsError(SignalsStatus.INVALID, "samples must be finite")
    if not 0.0 < peak_level <= 1.0:
        raise SignalsError(SignalsStatus.INVALID, "peak_level must be in (0, 1]")
    peak = max(abs(v) for v in vals)
    gain = 1.0
    if normalize and peak > 1e-6:
        gain = peak_level / peak
    ints: List[int] = []
    clipped = 0
    for v in vals:
        q = int(round(v * gain * PCM16_FULL_SCALE))
        if q > 32767 or q < -32768:
            clipped += 1
            q = 32767 if q > 0 else -32768
        ints.append(q)
    pcm = struct.pack(f"<{len(ints)}h", *ints)
    fmt = struct.pack("<HHIIHH", 1, 1, fs, fs * 2, 2, 16)
    fields: Dict[str, str] = {"ISFT": ENGINE_VERSION}
    if info:
        fields.update(info)
    if record is not None:
        fields["ICMT"] = record.to_json()
    data_chunk = b"data" + struct.pack("<I", len(pcm)) + pcm + (b"\x00" if len(pcm) % 2 else b"")
    body = b"WAVE" + b"fmt " + struct.pack("<I", len(fmt)) + fmt + data_chunk + _info_chunk(fields)
    out = b"RIFF" + struct.pack("<I", len(body)) + body
    report = WavEncodeReport(fs, len(ints), 16, 1, normalize and gain != 1.0, gain, peak, clipped,
                             1.0 / PCM16_FULL_SCALE)
    return out, report


@engine_entry
def write_wav_bytes(
    samples: Sequence[float],
    sample_rate: float = 44100,
    normalize: bool = True,
    peak_level: float = 0.95,
) -> bytes:
    """Bytes of :func:`encode_wav` (``b""`` for an empty buffer, as before)."""
    if not samples:
        return b""
    return encode_wav(samples, sample_rate, normalize, peak_level)[0]


@engine_entry
def save_wav_file(
    file_path: str,
    samples: Sequence[float],
    sample_rate: float = 44100,
    normalize: bool = True,
    record: Optional[ExperimentRecord] = None,
) -> WavEncodeReport:
    """Save audio samples to a 16-bit PCM WAV file and return the encode report."""
    wav_bytes, report = encode_wav(samples, sample_rate=sample_rate, normalize=normalize, record=record)
    with open(file_path, "wb") as f:
        f.write(wav_bytes)
    return report


# ---------------------------------------------------------------------------
# 2. Reader
# ---------------------------------------------------------------------------

def _decode_frames(raw: bytes, sampwidth: int, n_values: int) -> List[float]:
    if sampwidth == 1:  # 8-bit unsigned PCM [0, 255]
        return [(v - 128) / 128.0 for v in struct.unpack(f"{n_values}B", raw[:n_values])]
    if sampwidth == 2:
        return [v / 32768.0 for v in struct.unpack(f"<{n_values}h", raw[:2 * n_values])]
    if sampwidth == 3:
        return [int.from_bytes(raw[i:i + 3], "little", signed=True) / 8388608.0
                for i in range(0, 3 * n_values, 3)]
    if sampwidth == 4:
        return [v / 2147483648.0 for v in struct.unpack(f"<{n_values}i", raw[:4 * n_values])]
    raise SignalsError(SignalsStatus.INVALID, f"Unsupported WAV sample width: {sampwidth * 8} bits")


def read_wav_info(wav_bytes: bytes) -> Dict[str, str]:
    """The LIST/INFO fields of a RIFF WAV ({} when there are none)."""
    if len(wav_bytes) < 12 or wav_bytes[:4] != b"RIFF" or wav_bytes[8:12] != b"WAVE":
        raise SignalsError(SignalsStatus.INVALID, "not a RIFF/WAVE file")
    out: Dict[str, str] = {}
    pos, end = 12, min(len(wav_bytes), 8 + struct.unpack("<I", wav_bytes[4:8])[0])
    while pos + 8 <= end:
        cid = wav_bytes[pos:pos + 4]
        size = struct.unpack("<I", wav_bytes[pos + 4:pos + 8])[0]
        body = wav_bytes[pos + 8:pos + 8 + size]
        if cid == b"LIST" and body[:4] == b"INFO":
            p = 4
            while p + 8 <= len(body):
                key = body[p:p + 4].decode("ascii", "replace")
                n = struct.unpack("<I", body[p + 4:p + 8])[0]
                out[key] = body[p + 8:p + 8 + n].split(b"\x00", 1)[0].decode("utf-8", "replace")
                p += 8 + n + (n % 2)
        pos += 8 + size + (size % 2)
    return out


@dataclass(frozen=True)
class WavData:
    """A WAV file with its acquisition: every channel is kept; ``samples`` is the mono
    mix (the mean of the channels) and ``downmixed`` says whether it was computed."""

    samples: Tuple[float, ...]
    sample_rate: int
    channels: Tuple[Tuple[float, ...], ...]
    bits: int
    downmixed: bool
    acquisition: AcquisitionInfo
    info: Tuple[Tuple[str, str], ...] = ()
    record: Optional[ExperimentRecord] = None

    def summary(self) -> str:
        """One-line Spanish description: rate, length, quantization, channels, provenance."""
        text = (f"{self.sample_rate} Hz, {len(self.samples)} muestras, {self.acquisition.duration_s:.6g} s, "
                f"{self.bits} bits, " + (f"mezcla a mono de {len(self.channels)} canales" if self.downmixed
                                         else "mono"))
        if self.record is not None:
            text += (f"; registro embebido: {self.record.function}, {self.record.engine_version}, "
                     f"semilla {self.record.seed}")
        elif self.info:
            text += "; metadatos INFO: " + ", ".join(f"{k}={v}" for k, v in self.info)
        return text


def load_wav_with_acquisition(wav_bytes: bytes, source: str = "fichero WAV") -> WavData:
    """Parse RIFF WAV bytes keeping bit depth, channels, INFO and the embedded record.

    An ICMT field that does not parse as an engine record is kept in ``info`` and
    ``record`` is None (a comment written by another program is not an error)."""
    try:
        with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
            n_channels = wf.getnchannels()
            sampwidth = wf.getsampwidth()
            sample_rate = wf.getframerate()
            n_frames = wf.getnframes()
            raw = wf.readframes(n_frames)
    except (wave.Error, EOFError) as exc:  # float/compressed formats, truncated headers (SIG-GAP-06)
        raise SignalsError(SignalsStatus.INVALID, f"WAV outside the PCM-integer profile: {exc}") from exc
    flat = _decode_frames(raw, sampwidth, n_frames * n_channels)
    chans = tuple(tuple(flat[c::n_channels]) for c in range(n_channels))
    mono = chans[0] if n_channels == 1 else tuple(
        sum(flat[i:i + n_channels]) / float(n_channels) for i in range(0, len(flat), n_channels))
    info = read_wav_info(wav_bytes)
    record = None
    if "ICMT" in info:
        try:
            record = ExperimentRecord.from_json(info["ICMT"])
        except (ValueError, KeyError, TypeError, SignalsError):
            record = None
    acq = make_acquisition(sample_rate, n_frames, source, quantization_bits=8 * sampwidth, full_scale=1.0,
                           channels=n_channels,
                           instrument={k: v for k, v in info.items() if k != "ICMT"})
    return WavData(mono, sample_rate, chans, 8 * sampwidth, n_channels > 1, acq,
                   tuple(sorted(info.items())), record)


def load_wav_bytes(wav_bytes: bytes) -> Tuple[List[float], int]:
    """Mono samples in [-1, 1] and sample rate (see :func:`load_wav_with_acquisition`
    for bit depth, channels and provenance)."""
    data = load_wav_with_acquisition(wav_bytes)
    return list(data.samples), data.sample_rate


def duration_seconds(n_samples: int, sample_rate: int) -> float:
    """Duration N/fs of a buffer (2026-12-19, SIG-GAP-03: the audio tab computed it)."""
    if n_samples < 0 or not sample_rate or sample_rate <= 0:
        raise SignalsError(SignalsStatus.INVALID, "n_samples >= 0 and sample_rate > 0 required")
    return n_samples / float(sample_rate)


def load_wav_file(file_path: str) -> Tuple[List[float], int]:
    """Load WAV file from disk and return mono samples and sample rate."""
    with open(file_path, "rb") as f:
        return load_wav_bytes(f.read())


def load_wav_file_with_acquisition(file_path: str) -> WavData:
    """:func:`load_wav_with_acquisition` of a file on disk (source = its path)."""
    with open(file_path, "rb") as f:
        return load_wav_with_acquisition(f.read(), source=f"fichero WAV {file_path}")
