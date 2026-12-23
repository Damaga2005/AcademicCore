"""SIG-GAP-06: every admitted media profile — round trip, objective metrics,
independent oracles and the rejections the catalogue promises.

Oracles: scipy.fft.dct(norm='ortho') and Parseval for the audio DCT profile,
scipy.linalg.solve_toeplitz for LPC, Python's ``wave`` module writing the PCM
variants the WAV reader must accept, and libjpeg (Pillow) for the image profile
(the libjpeg conformance itself lives in test_signals_jpeg_baseline.py).
"""

from __future__ import annotations

import io
import math
import random
import struct
import wave

import pytest

from academic_core.domain.signals.audio_wav_io import encode_wav, load_wav_with_acquisition
from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.media_compression import (
    compress_audio_dct,
    compress_image_grayscale,
    compress_video_dct,
    jpeg_quantization_table,
    lpc_encode,
    lpc_synthesis,
)
from academic_core.domain.signals.media_profiles import PROFILES, profile
from academic_core.domain.signals.media_quality_metrics import segmental_snr_db, ssim

np = pytest.importorskip("numpy")


def _img(rows, cols, seed=1):
    rng = random.Random(seed)
    return [[int(128 + 60 * math.sin(r / 4.0) + 40 * math.cos(c / 5.0) + rng.randint(-10, 10))
             for c in range(cols)] for r in range(rows)]


# ---------------------------------------------------------------------------- catalogue

def test_catalogue_is_well_formed():
    names = [p.name for p in PROFILES]
    assert len(names) == len(set(names)) == 6
    for p in PROFILES:
        assert p.format and p.entry_points and p.parameters and p.rate and p.metrics and p.conformance
        assert p.rejected
        assert profile(p.name) is p
    with pytest.raises(KeyError):
        profile("video.h264")


def test_entry_points_exist():
    import importlib

    for p in PROFILES:
        for ep in p.entry_points:
            mod, fn = ep.split(".")
            assert callable(getattr(importlib.import_module(f"academic_core.domain.signals.{mod}"), fn)), ep


# ---------------------------------------------------------------------------- image

@pytest.mark.parametrize("rows,cols", [(1, 1), (7, 9), (8, 8), (17, 33)])
def test_image_profile_round_trip_and_metrics(rows, cols):
    img = _img(rows, cols)
    res = compress_image_grayscale(img, 80)
    assert len(res.reconstructed_u8) == rows and len(res.reconstructed_u8[0]) == cols
    assert res.coded_bytes == len(res.bitstream)
    assert res.bits_per_pixel == pytest.approx(8.0 * res.coded_bytes / (rows * cols))
    assert res.bitstream[:2] == b"\xff\xd8" and res.bitstream[-2:] == b"\xff\xd9"
    assert res.psnr_u8_db > 25


def test_image_profile_quality_trades_rate_for_ssim():
    img = _img(32, 32)
    lo, hi = compress_image_grayscale(img, 20), compress_image_grayscale(img, 95)
    assert hi.coded_bytes > lo.coded_bytes
    assert ssim(img, hi.reconstructed_u8) > ssim(img, lo.reconstructed_u8)


@pytest.mark.parametrize("q", [0, 101, 50.5, True, "75"])
def test_image_profile_rejects_quality(q):
    with pytest.raises(SignalsError):
        jpeg_quantization_table(q)


@pytest.mark.parametrize("img", [[], [[]], [[1, 2], [3]], [[256]], [[-1]], [[float("nan")]]])
def test_image_profile_rejects_images(img):
    with pytest.raises(SignalsError):
        compress_image_grayscale(img, 50)


def test_image_profile_rejects_oversize():
    with pytest.raises(SignalsError):
        compress_image_grayscale([[0] * 65536], 50)


# ---------------------------------------------------------------------------- video

def test_video_profile_quality_monotonic_and_metrics():
    frames = [_img(16, 16, s) for s in (1, 2, 3)]
    lo, hi = compress_video_dct(frames, 20), compress_video_dct(frames, 90)
    assert hi.psnr_db > lo.psnr_db and hi.estimated_bytes > lo.estimated_bytes
    assert len(hi.frame_psnr_db) == 3
    se = sum((f[r][c] - g[r][c]) ** 2 for f, g in zip(frames, hi.reconstructed_frames)
             for r in range(16) for c in range(16))
    assert hi.mse == pytest.approx(se / (3 * 256))
    for f, g in zip(frames, hi.reconstructed_frames):
        assert ssim(f, g) > 0.8


def test_video_profile_first_frame_is_the_intra_image_codec():
    f = _img(16, 16)
    v = compress_video_dct([f], 75)
    im = compress_image_grayscale(f, 75)
    assert [[round(x) for x in r] for r in v.reconstructed_frames[0]] == im.reconstructed_u8


@pytest.mark.parametrize("frames", [[], [_img(8, 8), _img(8, 9)], [[[300] * 8] * 8]])
def test_video_profile_rejects(frames):
    with pytest.raises(SignalsError):
        compress_video_dct(frames, 75)


# ---------------------------------------------------------------------------- audio DCT

@pytest.mark.parametrize("n,frame,keep", [(1000, 256, 0.25), (512, 64, 0.5), (300, 300, 1.0), (257, 16, 0.1)])
def test_audio_dct_profile_against_scipy_and_parseval(n, frame, keep):
    fft = pytest.importorskip("scipy.fft")
    rng = random.Random(n)
    x = [math.sin(0.03 * k) + 0.3 * math.sin(0.4 * k) + 0.05 * rng.gauss(0, 1) for k in range(n)]
    res = compress_audio_dct(x, frame, keep)
    K = max(1, int(round(keep * frame)))
    padded = np.zeros(((n + frame - 1) // frame) * frame)
    padded[:n] = x
    discarded, rec = 0.0, []
    for s in range(0, len(padded), frame):
        c = fft.dct(padded[s:s + frame], norm="ortho")
        order = np.argsort(-np.abs(c), kind="stable")
        kept = np.zeros_like(c)
        kept[order[:K]] = c[order[:K]]
        discarded += float((c ** 2).sum() - (kept ** 2).sum())
        rec.extend(fft.idct(kept, norm="ortho"))
    assert res.reconstructed == pytest.approx(rec[:n], abs=1e-9)
    err = float(((np.asarray(x) - np.asarray(res.reconstructed)) ** 2).sum())
    tail = float((np.asarray(rec[n:]) ** 2).sum())
    assert err + tail == pytest.approx(discarded, rel=1e-9, abs=1e-9)  # Parseval per frame
    assert res.compression_ratio == pytest.approx(1 / keep)
    if keep < 1:
        assert segmental_snr_db(x, res.reconstructed, 128) < 35.0
    else:
        assert res.snr_db > 200 or res.snr_db == float("inf")


@pytest.mark.parametrize("args", [([], 256, 0.25), ([1.0] * 8, 1, 0.5), ([1.0] * 8, 4, 0.0), ([1.0] * 8, 4, 1.5),
                                  ([1.0, float("inf")], 2, 0.5), ([1.0] * 8, 4.0, 0.5)])
def test_audio_dct_profile_rejects(args):
    with pytest.raises(SignalsError):
        compress_audio_dct(*args)


# ---------------------------------------------------------------------------- LPC

@pytest.mark.parametrize("order,seed", [(1, 1), (4, 2), (10, 3)])
def test_lpc_profile_against_solve_toeplitz(order, seed):
    linalg = pytest.importorskip("scipy.linalg")
    rng = random.Random(seed)
    x = [0.0, 0.0]
    for _ in range(600):
        x.append(1.3 * x[-1] - 0.6 * x[-2] + rng.gauss(0, 1))
    x = x[2:]
    res = lpc_encode(x, order)
    xa = np.asarray(x)
    r = np.array([float(xa[:len(xa) - k] @ xa[k:]) / len(xa) for k in range(order + 1)])
    a = linalg.solve_toeplitz(r[:order], r[1:order + 1])
    assert res.predictor_coeffs == pytest.approx(list(a), abs=1e-9)
    assert res.is_stable
    assert lpc_synthesis(res.predictor_coeffs, res.residual) == pytest.approx(x, abs=1e-9)
    gain = float(np.var(xa) / res.residual_variance)
    assert gain > 1.0


@pytest.mark.parametrize("sig,order", [([1.0, 2.0], 2), ([1.0] * 5, 0), ([1.0] * 5, 2.0), ([1.0, float("nan"), 2.0], 1)])
def test_lpc_profile_rejects(sig, order):
    with pytest.raises(SignalsError):
        lpc_encode(sig, order)


# ---------------------------------------------------------------------------- WAV PCM

def _wave_bytes(sampwidth, channels, frames):
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(sampwidth)
        w.setframerate(8000)
        w.writeframes(frames)
    return b.getvalue()


@pytest.mark.parametrize("width,raw,expected", [
    (1, bytes([0, 128, 255]), [-1.0, 0.0, 127 / 128]),
    (2, struct.pack("<3h", -32768, 0, 16384), [-1.0, 0.0, 0.5]),
    (3, b"\x00\x00\x80" + b"\x00\x00\x00" + b"\x00\x00\x40", [-1.0, 0.0, 0.5]),
    (4, struct.pack("<3i", -2 ** 31, 0, 2 ** 30), [-1.0, 0.0, 0.5]),
])
def test_wav_profile_reads_every_pcm_width(width, raw, expected):
    d = load_wav_with_acquisition(_wave_bytes(width, 1, raw))
    assert list(d.samples) == expected and d.bits == 8 * width and d.sample_rate == 8000


def test_wav_profile_keeps_channels_and_round_trips():
    d = load_wav_with_acquisition(_wave_bytes(2, 2, struct.pack("<4h", 100, -100, 200, 0)))
    assert d.downmixed and d.channels == ((100 / 32768, 200 / 32768), (-100 / 32768, 0.0))
    x = [0.5 * math.sin(0.1 * k) for k in range(200)]
    data, rep = encode_wav(x, 8000, normalize=False)
    back = load_wav_with_acquisition(data)
    assert max(abs(a - b) for a, b in zip(x, back.samples)) <= 0.5 / 32768 + 1e-12


def _float_wav():
    payload = struct.pack("<2f", 0.1, -0.1)
    fmt = struct.pack("<HHIIHH", 3, 1, 8000, 32000, 4, 32)
    body = b"WAVE" + b"fmt " + struct.pack("<I", len(fmt)) + fmt + b"data" + struct.pack("<I", len(payload)) + payload
    return b"RIFF" + struct.pack("<I", len(body)) + body


@pytest.mark.parametrize("blob", [_float_wav(), b"RIFF\x04\x00\x00\x00WAVE", b"not a wav"])
def test_wav_profile_rejects_float_and_malformed(blob):
    with pytest.raises(SignalsError):
        load_wav_with_acquisition(blob)


@pytest.mark.parametrize("fs", [0, 44100.5, float("nan")])
def test_wav_profile_rejects_non_integer_rates(fs):
    with pytest.raises(SignalsError):
        encode_wav([0.0, 0.1], fs)


# ---------------------------------------------------------------------------- service facade

def test_service_exposes_the_media_profiles():
    from academic_core.application.signals_service import SignalsService as S

    f = _img(16, 16)
    g = [row[1:] + row[-1:] for row in f]
    assert S.compress_video_dct([f, g], 75, motion_search=2).motion_search == 2
    res = S.compress_image_grayscale(f, 75)
    assert S.decode_jpeg_gray(res.bitstream).samples == res.reconstructed_u8
    assert S.estimate_motion(g, f, 8, 2).vectors[0] == (0, 1)
    assert S.image_ssim(f, f) == pytest.approx(1.0)
    assert S.segmental_snr_db([1.0, 2.0], [1.0, 2.0], 2) == 35.0
    assert S.media_profiles() is PROFILES
