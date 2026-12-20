"""Acquisition and provenance through WAV, CSV, SVG and PNG (SIG-GAP-05, 2026-12-20).

Regressions for the defects found:
* the WAV writer raised any f_s below 1000 Hz to 1000 and truncated fractional
  rates in silence: a 500 Hz file was stored as 1000 Hz (now kept, and a rate a
  RIFF header cannot hold is rejected);
* the writer scaled by 32767 and the reader by 32768 (−0.27 dB·10⁻³ gain error
  per round trip; now unity, error ≤ ½ LSB);
* normalisation gain and saturation were not reported;
* the reader dropped bit depth and channels (silent downmix);
* the audio plots clamped their f_s to ≥ 1000 Hz (wrong time/frequency axes for
  slower signals) and the sampling tab played the aliasing demo at max(1000, f_s)
  instead of the f_s on screen.

Independent oracle for the files: Python's ``wave`` module (header fields) and a
hand-built RIFF chunk walk; for PNG text chunks, Qt's own reader.
"""
from __future__ import annotations

import io
import json
import math
import struct
import wave

import pytest

from academic_core.domain.signals.audio_wav_io import (
    encode_wav,
    load_wav_bytes,
    load_wav_file_with_acquisition,
    load_wav_with_acquisition,
    read_wav_info,
    save_wav_file,
    validate_wav_sample_rate,
    write_wav_bytes,
)
from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.experiment_record import ENGINE_VERSION, ExperimentRecord, run_recorded


def _tone(n=400, fs=500.0, f=37.0, a=0.6):
    return [a * math.sin(2 * math.pi * f * k / fs) for k in range(n)]


# ---------------------------------------------------------------------------
# WAV writer
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("fs", [1, 8, 500, 999, 8000, 44100, 192000, 8000.0])
def test_low_and_integral_rates_are_kept(fs):
    data = write_wav_bytes(_tone(), sample_rate=fs, normalize=False)
    with wave.open(io.BytesIO(data)) as wf:  # independent reader
        assert wf.getframerate() == int(fs) and wf.getnframes() == 400
        assert wf.getsampwidth() == 2 and wf.getnchannels() == 1
    assert load_wav_bytes(data)[1] == int(fs)


@pytest.mark.parametrize("fs", [0, -8000, 7999.5, float("nan"), float("inf"), True, "8000", 2 ** 32])
def test_rates_a_header_cannot_hold_are_rejected(fs):
    with pytest.raises(SignalsError):
        validate_wav_sample_rate(fs)
    with pytest.raises(SignalsError):
        encode_wav([0.1, 0.2], fs)


def test_unity_gain_round_trip_within_half_lsb():
    xs = _tone(a=0.9) + [-1.0, 0.5, -0.5, 1.0 - 2 ** -15]
    data, rep = encode_wav(xs, 8000, normalize=False)
    back = load_wav_bytes(data)[0]
    assert rep.gain == 1.0 and not rep.normalized and rep.clipped_samples == 0
    assert max(abs(a - b) for a, b in zip(xs, back)) <= 0.5 / 32768 + 1e-15
    assert back[-4:-1] == [-1.0, 0.5, -0.5]  # exactly representable values come back exactly


def test_normalisation_gain_and_clipping_are_reported():
    _, rep = encode_wav([0.5, -0.25, 0.1], 8000, normalize=True, peak_level=0.95)
    assert rep.normalized and rep.gain == pytest.approx(1.9) and rep.peak_in == 0.5
    assert rep.clipped_samples == 0
    data, rep = encode_wav([1.5, -2.0, 0.2, 1.0], 8000, normalize=False)
    assert rep.clipped_samples == 3 and rep.gain == 1.0  # 1.5, −2.0 and +1.0 (= 32768 > 32767)
    assert load_wav_bytes(data)[0][:2] == [32767 / 32768, -1.0]
    _, rep = encode_wav([0.0, 1e-9], 8000, normalize=True)
    assert rep.gain == 1.0 and not rep.normalized  # silence is not blown up
    assert rep.acquisition.quantization_bits == 16 and rep.acquisition.quantization_step == 2.0 / 65536


@pytest.mark.parametrize("bad", [[], [0.1, float("nan")], [float("inf")]])
def test_empty_or_non_finite_samples_are_rejected(bad):
    with pytest.raises(SignalsError):
        encode_wav(bad, 8000)
    if not bad:
        assert write_wav_bytes(bad) == b""  # the legacy helper keeps its empty contract


def test_peak_level_domain():
    for p in (0.0, -0.5, 1.01):
        with pytest.raises(SignalsError):
            encode_wav([0.1], 8000, peak_level=p)


def _chunks(data):
    assert data[:4] == b"RIFF" and data[8:12] == b"WAVE"
    assert struct.unpack("<I", data[4:8])[0] == len(data) - 8  # RIFF size covers every chunk
    pos, out = 12, []
    while pos < len(data):
        cid, size = data[pos:pos + 4], struct.unpack("<I", data[pos + 4:pos + 8])[0]
        out.append(cid)
        pos += 8 + size + (size % 2)
    assert pos == len(data)
    return out


def test_info_chunk_carries_engine_and_record():
    from academic_core.domain.signals.audio_synthesis import AudioSynthesizer

    noise, rec = run_recorded(AudioSynthesizer.generate_white_noise, duration_s=0.01, sample_rate=8000, seed=4)
    data, rep = encode_wav(noise, 8000, normalize=False, record=rec, info={"INAM": "ruido blanco ñ"})
    assert _chunks(data) == [b"fmt ", b"data", b"LIST"]
    info = read_wav_info(data)
    assert info["ISFT"] == ENGINE_VERSION and info["INAM"] == "ruido blanco ñ"
    wd = load_wav_with_acquisition(data)
    assert wd.record == rec  # the experiment travels with its audio
    from academic_core.domain.signals.experiment_record import replay

    assert replay(wd.record).reproduced  # and can be re-run from the file alone
    assert wd.acquisition.sample_rate_hz == 8000 and wd.acquisition.n_samples == 80
    assert wd.acquisition.duration_s == 0.01 and wd.acquisition.quantization_bits == 16
    assert ("ISFT", ENGINE_VERSION) in wd.acquisition.instrument
    with pytest.raises(SignalsError):
        encode_wav([0.1], 8000, info={"TOOLONG": "x"})


def test_odd_length_chunks_are_padded():
    data, _ = encode_wav([0.1] * 3, 8000, info={"INAM": "ab", "IART": "cde"})  # "ab\\0" → 3 bytes + pad
    _chunks(data)
    info = read_wav_info(data)
    assert info["INAM"] == "ab" and info["IART"] == "cde"  # the field after a padded one is aligned


def _pcm(n_channels, width, frames, fs=22050):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(n_channels)
        wf.setsampwidth(width)
        wf.setframerate(fs)
        wf.writeframes(frames)
    return buf.getvalue()


def test_reader_keeps_bits_channels_and_states_the_downmix():
    # 24-bit stereo: L = +0.5, R = −0.25 (exact codes)
    l, r = (1 << 22).to_bytes(3, "little", signed=True), (-(1 << 21)).to_bytes(3, "little", signed=True)
    wd = load_wav_with_acquisition(_pcm(2, 3, (l + r) * 5))
    assert wd.bits == 24 and len(wd.channels) == 2 and wd.downmixed
    assert wd.channels[0] == (0.5,) * 5 and wd.channels[1] == (-0.25,) * 5
    assert wd.samples == (0.125,) * 5
    assert wd.acquisition.channels == 2 and wd.acquisition.quantization_step == 2.0 / 2 ** 24
    assert wd.info == () and wd.record is None
    # 8-bit unsigned mono
    wd8 = load_wav_with_acquisition(_pcm(1, 1, bytes([128, 192, 0])))
    assert wd8.bits == 8 and not wd8.downmixed and wd8.samples == (0.0, 0.5, -1.0)
    # 32-bit
    wd32 = load_wav_with_acquisition(_pcm(1, 4, struct.pack("<2i", 1 << 30, -(1 << 31))))
    assert wd32.samples == (0.5, -1.0) and wd32.bits == 32


def test_foreign_comment_is_kept_but_not_taken_as_a_record():
    data, _ = encode_wav([0.1, 0.2], 8000, info={"ICMT": "grabado con otro programa"})
    wd = load_wav_with_acquisition(data)
    assert wd.record is None and ("ICMT", "grabado con otro programa") in wd.info


def test_non_riff_bytes_are_rejected():
    with pytest.raises(SignalsError):
        read_wav_info(b"OggS" + b"\x00" * 20)


def test_save_and_load_file_with_acquisition(tmp_path):
    p = tmp_path / "x.wav"
    rep = save_wav_file(str(p), _tone(), sample_rate=500, normalize=True)
    assert rep.sample_rate == 500 and rep.normalized
    wd = load_wav_file_with_acquisition(str(p))
    assert wd.sample_rate == 500 and str(p) in wd.acquisition.source


# ---------------------------------------------------------------------------
# CSV / SVG / PNG exports
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def _xy(qapp):
    from test_signals_widget_render_audit import _cases

    factory, variants = _cases()["XYCurve"]
    w = factory()
    variants["normal"](w)
    w.setAccessibleDescription("PSD · fs 8000 Hz · semilla 42")
    w.resize(420, 260)
    return w


def test_csv_carries_engine_digest_and_detects_edits(qapp):
    from academic_core.domain.signals.experiment_record import csv_provenance
    from academic_core.ui.plot_data_tables import widget_to_csv

    text = widget_to_csv(_xy(qapp))
    head = [ln for ln in text.splitlines() if ln.startswith("#")]
    assert f"# motor: {ENGINE_VERSION}" in head and any("semilla 42" in ln for ln in head)
    prov = csv_provenance(text)
    assert prov.engine == ENGINE_VERSION and prov.digest_matches and prov.record is None
    lines = text.splitlines(keepends=True)
    i = next(k for k, ln in enumerate(lines) if not ln.startswith("#")) + 1  # first data row
    tampered = "".join(lines[:i] + [lines[i].replace("0", "1", 1)] + lines[i + 1:])
    assert tampered != text and not csv_provenance(tampered).digest_matches
    stripped = "".join(ln for ln in lines if not ln.startswith("# digest"))
    assert not csv_provenance(stripped).digest_matches  # no digest line → fail closed


def test_record_travels_in_csv_svg_and_png(qapp, tmp_path):
    from PySide6.QtGui import QImage

    from academic_core.domain.signals.stochastic_processes import generate_ar1_process
    from academic_core.domain.signals.experiment_record import csv_provenance
    from academic_core.ui.plot_data_tables import attach_record, save_widget_png, widget_to_csv
    from academic_core.ui.plot_svg_export import widget_to_svg

    w = _xy(qapp)
    _, rec = run_recorded(generate_ar1_process, a=0.5, sigma=1.0, n_samples=16, seed=9)
    attach_record(w, rec)
    assert csv_provenance(widget_to_csv(w)).record == rec
    svg = widget_to_svg(w)
    assert ENGINE_VERSION in svg and rec.output_digest in svg
    path = str(tmp_path / "p.png")
    assert save_widget_png(w, path)
    img = QImage(path)
    assert ENGINE_VERSION in img.text("Software")
    assert img.text("Description") == "PSD · fs 8000 Hz · semilla 42"
    text = img.text("ExperimentRecord")
    assert text.startswith("registro: ") and ExperimentRecord.from_json(text[len("registro: "):]) == rec
    attach_record(w, None)
    assert csv_provenance(widget_to_csv(w)).record is None
    assert rec.output_digest not in widget_to_svg(w)


def test_svg_and_png_without_record_still_carry_the_engine(qapp, tmp_path):
    from PySide6.QtGui import QImage

    from academic_core.ui.plot_data_tables import save_widget_png
    from academic_core.ui.plot_svg_export import widget_to_svg

    w = _xy(qapp)
    assert f"AcademicCore · SignalsLab · {ENGINE_VERSION}" in widget_to_svg(w)
    path = str(tmp_path / "q.png")
    save_widget_png(w, path)
    assert QImage(path).text("ExperimentRecord") == "" and ENGINE_VERSION in QImage(path).text("Software")


# ---------------------------------------------------------------------------
# UI regressions: no silent f_s clamp
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("cls_path", ["academic_core.ui.audio_spectrum_plots", "academic_core.ui.audio_oscilloscope_plots"])
def test_audio_plots_keep_low_rates_and_reject_non_positive(qapp, cls_path):
    import importlib

    mod = importlib.import_module(cls_path)
    cls = next(getattr(mod, n) for n in dir(mod)
               if isinstance(getattr(mod, n), type) and hasattr(getattr(mod, n), "set_audio")
               and getattr(mod, n).__module__ == cls_path)
    w = cls()
    w.set_audio(_tone(), sample_rate=500)
    assert w.sample_rate == 500  # was raised to 1000
    with pytest.raises(ValueError):
        w.set_audio(_tone(), sample_rate=0)


def test_sampling_tab_plays_the_rate_on_screen(qapp, monkeypatch):
    from academic_core.application.signals_service import SignalsService
    from academic_core.ui.sampling_tab import SamplingTabMixin

    seen = {}

    class Spin:
        def __init__(self, v):
            self.v = v

        def value(self):
            return self.v

    class Host(SamplingTabMixin):
        svc = SignalsService

    h = Host()
    h.spin_f1, h.spin_fs = Spin(300.0), Spin(400.0)
    real = SignalsService.simulate_acoustic_aliasing

    def spy(**kw):
        seen.update(kw)
        return real(**kw)

    monkeypatch.setattr(SignalsService, "simulate_acoustic_aliasing", staticmethod(spy))
    monkeypatch.setattr(SignalsService, "play_audio", staticmethod(lambda *a, **k: True))
    h._play_sampling_audio()
    assert seen["fs_decimated"] == 400.0  # was int(max(1000, fs)) = 1000


def test_service_wav_round_trip_reports(tmp_path):
    from academic_core.application.signals_service import SignalsService

    p = str(tmp_path / "s.wav")
    rep = SignalsService.save_wav(p, _tone(), sample_rate=500)
    data = SignalsService.load_wav(p)
    assert rep.sample_rate == data.sample_rate == 500 and data.bits == 16 and not data.downmixed
    assert json.loads(json.dumps(dict(data.info)))["ISFT"] == ENGINE_VERSION


# ---------------------------------------------------------------------------
# Records attached by the real panel
# ---------------------------------------------------------------------------

def test_panel_plots_carry_replayable_records(qapp):
    """The stochastic and constellation plots of the real panel carry the record of
    the seeded engine call that produced them; replay reproduces it bit for bit."""
    from academic_core.domain.signals.experiment_record import replay
    from academic_core.domain.signals.experiment_record import csv_provenance
    from academic_core.ui.plot_data_tables import widget_record, widget_to_csv
    from academic_core.ui.signals_lab import SignalsLabPanel

    panel = SignalsLabPanel()
    try:
        panel._run_stochastic()
        panel._run_trs_constellation()
        for name, func in (("plot_stochastic", "generate_ar1_process"),
                           ("plot_stochastic_hist", "generate_ar1_process"),
                           ("plot_trs_constellation", "apply_channel_impairments")):
            w = getattr(panel, name)
            rec = widget_record(w)
            assert rec is not None and rec.function.endswith(":" + func), name
            assert rec.seed in (12345, 42)
            rep = replay(rec)
            assert rep.reproduced, (name, rep.reasons)
            prov = csv_provenance(widget_to_csv(w))
            assert prov.record == rec and prov.digest_matches
    finally:
        panel.deleteLater()


def test_panel_runs_are_bit_identical(qapp):
    """Every plot of two independently built panels (each runs its primary actions,
    seeded with the fixed seeds its descriptions state) holds bit-identical data:
    the CSV data digests agree plot by plot.  This covers the plots built from
    several calls (sweeps) or from the tabs' own seeded generators, which carry the
    seed in their description but no single replayable record."""
    from academic_core.domain.signals.experiment_record import csv_provenance
    from academic_core.ui.plot_data_tables import widget_to_csv
    from academic_core.ui.plot_svg_export import plot_widget_types
    from PySide6.QtWidgets import QWidget

    from academic_core.ui.signals_lab import SignalsLabPanel

    def digests():
        panel = SignalsLabPanel()
        try:
            out = {}
            types = plot_widget_types()
            for w in (c for c in panel.findChildren(QWidget) if isinstance(c, types)):
                key = w.objectName() or w.accessibleName()
                prov = csv_provenance(widget_to_csv(w))
                assert prov.digest_matches and prov.engine == ENGINE_VERSION
                out.setdefault(key, []).append(prov.digest_declared)
            return out
        finally:
            panel.deleteLater()

    first, second = digests(), digests()
    assert len(first) >= 40, len(first)
    assert first == second
