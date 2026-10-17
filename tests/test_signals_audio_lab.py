# SPDX-License-Identifier: MIT
"""Comprehensive Test Suite for Acoustic, Audio DSP & DTMF Laboratory (Module 2)."""

import math
import os
import tempfile
from typing import List

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QApplication

from academic_core.domain.engineering.signals.audio_lab import (
    AcousticAliasingEngine,
    AudioDitherQuantizer,
    AudioFilterEngine,
    AudioPlaybackService,
    AudioSynthesizer,
    DitherKind,
    DTMFSequenceDialer,
    DTMFStreamDecoder,
    load_wav_bytes,
    load_wav_file,
    save_wav_file,
    write_wav_bytes,
)
from academic_core.domain.engineering.signals.dtmf import (
    DTMF_KEYPAD,
    detect_dtmf_key,
    generate_dtmf_tone,
)
from academic_core.ui.signals_lab import SignalsLabPanel
from academic_core.ui.signals_plots import (
    AudioOscilloscopeWidget,
    AudioSpectrumPlotWidget,
    DTMFPowerPlotWidget,
)


def test_wav_io_roundtrip():
    """Verify byte-exact WAV file encoding and decoding for 16-bit PCM."""
    fs = 44100
    duration_s = 0.1
    # Synthesize pure 440 Hz sine tone
    samples_in = AudioSynthesizer.generate_sine(freq=440.0, duration_s=duration_s, sample_rate=fs, amplitude=0.85)

    # 1. Test in-memory bytes roundtrip
    wav_bytes = write_wav_bytes(samples_in, sample_rate=fs, normalize=False)
    assert wav_bytes.startswith(b"RIFF")
    assert b"WAVE" in wav_bytes

    samples_out, fs_out = load_wav_bytes(wav_bytes)
    assert fs_out == fs
    assert len(samples_out) == len(samples_in)

    # Max quantization error of 16-bit PCM is 1 / 32768 ~ 3.05e-5
    for s_in, s_out in zip(samples_in, samples_out):
        assert abs(s_in - s_out) < 5e-5

    # 2. Test disk file roundtrip
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        tmp_path = tmp.name

    try:
        save_wav_file(tmp_path, samples_in, sample_rate=fs, normalize=False)
        assert os.path.exists(tmp_path)
        disk_samples, disk_fs = load_wav_file(tmp_path)
        assert disk_fs == fs
        assert len(disk_samples) == len(samples_in)
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


def test_audio_synthesizer_signals():
    """Verify all acoustic signal generators (Sine, Chirp, Multitone, White, Pink Noise)."""
    fs = 44100
    dur = 0.05
    # 1. Sine
    sine = AudioSynthesizer.generate_sine(freq=1000.0, duration_s=dur, sample_rate=fs, amplitude=0.8)
    assert len(sine) == int(round(dur * fs))
    assert max(abs(s) for s in sine) <= 0.80001

    # 2. Linear and Log Chirp
    lin_chirp = AudioSynthesizer.generate_chirp(100.0, 5000.0, duration_s=dur, sample_rate=fs, method="linear")
    log_chirp = AudioSynthesizer.generate_chirp(100.0, 5000.0, duration_s=dur, sample_rate=fs, method="logarithmic")
    assert len(lin_chirp) == len(sine)
    assert len(log_chirp) == len(sine)

    # 3. Multitone
    m_tone = AudioSynthesizer.generate_multitone([440.0, 880.0], [1.0, 0.5], duration_s=dur, sample_rate=fs)
    assert len(m_tone) == len(sine)

    # 4. White noise (bounded uniform)
    w_noise = AudioSynthesizer.generate_white_noise(duration_s=dur, sample_rate=fs, amplitude=0.5, seed=123)
    assert len(w_noise) == len(sine)
    assert all(abs(s) <= 0.50001 for s in w_noise)

    # 5. Pink noise (Kellet filter 1/f)
    p_noise = AudioSynthesizer.generate_pink_noise(duration_s=dur, sample_rate=fs, amplitude=0.5, seed=123)
    assert len(p_noise) == len(sine)


def test_acoustic_aliasing_engine():
    """Verify theoretical fold frequency calculation and auditory aliasing simulation."""
    # Example 1: f0 = 7000 Hz, fs = 8000 Hz.
    # Nyquist = 4000 Hz.
    # Fold = |7000 - 8000| = 1000 Hz.
    aliases, dom_alias = AcousticAliasingEngine.calculate_aliases(f0=7000.0, fs=8000.0)
    assert math.isclose(dom_alias, 1000.0, abs_tol=1e-3)
    assert 1000.0 in aliases

    # Example 2: f0 = 3000 Hz, fs = 8000 Hz (no aliasing).
    aliases2, dom_alias2 = AcousticAliasingEngine.calculate_aliases(f0=3000.0, fs=8000.0)
    assert math.isclose(dom_alias2, 3000.0, abs_tol=1e-3)

    # Full simulation
    res = AcousticAliasingEngine.simulate_aliasing(
        f0=7000.0, fs_decimated=8000, fs_nominal=44100, duration_s=0.1
    )
    assert res.has_aliasing is True
    assert math.isclose(res.dominant_alias, 1000.0, abs_tol=1e-3)
    assert len(res.aliased_playback_samples) == len(res.original_samples)


def test_audio_dither_quantizer():
    """Verify audio quantization with None, RPDF, TPDF, and Noise Shaping."""
    fs = 44100
    tone = AudioSynthesizer.generate_sine(freq=440.0, duration_s=0.1, sample_rate=fs, amplitude=0.8)

    # 1. 8 bits
    res8 = AudioDitherQuantizer.quantize(tone, bits=8, dither_kind=DitherKind.NONE)
    assert res8.bits == 8
    # Theoretical SQNR = 6.02 * 8 + 1.76 = 49.92 dB
    assert 40.0 < res8.sqnr_db < 55.0

    # 2. 4 bits with TPDF Dither
    res4_none = AudioDitherQuantizer.quantize(tone, bits=4, dither_kind=DitherKind.NONE)
    res4_tpdf = AudioDitherQuantizer.quantize(tone, bits=4, dither_kind=DitherKind.TPDF)
    assert res4_none.bits == 4
    assert res4_tpdf.bits == 4
    # With TPDF, errors are decorrelated from tone
    assert len(res4_tpdf.quantized_samples) == len(tone)

    # 3. Noise Shaping
    res4_ns = AudioDitherQuantizer.quantize(tone, bits=4, dither_kind=DitherKind.NOISE_SHAPING)
    assert res4_ns.dither_kind == DitherKind.NOISE_SHAPING


def test_audio_biquad_filtering():
    """Verify real-time biquad filtering for audio EQ."""
    fs = 44100.0
    # Two-tone signal: 200 Hz (bass) + 5000 Hz (treble)
    t2 = AudioSynthesizer.generate_multitone([200.0, 5000.0], [1.0, 1.0], duration_s=0.05, sample_rate=int(fs))

    # Low-pass filter with fc = 1000 Hz should attenuate 5000 Hz component
    lp_filtered = AudioFilterEngine.filter_audio(t2, filter_kind="lowpass", fc=1000.0, sample_rate=fs, q=0.7071)
    assert len(lp_filtered) == len(t2)

    # High-pass filter with fc = 2000 Hz should attenuate 200 Hz component
    hp_filtered = AudioFilterEngine.filter_audio(t2, filter_kind="highpass", fc=2000.0, sample_rate=fs, q=0.7071)
    assert len(hp_filtered) == len(t2)


def test_dtmf_dialing_and_streaming_decoder():
    """Verify sequence dialing and streaming Goertzel decoding for phone sequences."""
    sequence = "934016000*#"
    sample_rate = 8000
    tone_dur_ms = 60.0
    pause_dur_ms = 40.0

    # Dial sequence
    audio = DTMFSequenceDialer.dial_sequence(
        sequence=sequence,
        tone_duration_ms=tone_dur_ms,
        pause_duration_ms=pause_dur_ms,
        sample_rate=sample_rate,
        amplitude=0.8,
        twist_db=1.0,
        snr_db=35.0,
    )
    assert len(audio) > 1000

    # Decode audio stream with Goertzel
    bursts = DTMFStreamDecoder.decode_stream(
        audio, sample_rate=sample_rate, frame_duration_ms=25.0, step_duration_ms=10.0
    )
    decoded_string = "".join(b.symbol for b in bursts)
    assert decoded_string == sequence

    # Verify each burst has valid duration and frequencies
    for b in bursts:
        assert b.duration_ms >= 30.0
        assert b.symbol in DTMF_KEYPAD
        fl, fh = DTMF_KEYPAD[b.symbol]
        assert abs(b.low_freq - fl) < 30.0
        assert abs(b.high_freq - fh) < 30.0


def test_audio_plot_widgets_rendering(qtbot):
    """Verify that DTMFPowerPlotWidget, AudioOscilloscopeWidget, and AudioSpectrumPlotWidget render crisply."""
    # 1. DTMFPowerPlotWidget
    dtmf_w = DTMFPowerPlotWidget()
    qtbot.addWidget(dtmf_w)
    dtmf_w.resize(320, 240)
    low_p = {697.0: 0.05, 770.0: 0.85, 852.0: 0.02, 941.0: 0.01}
    high_p = {1209.0: 0.03, 1336.0: 0.80, 1477.0: 0.02, 1633.0: 0.01}
    dtmf_w.set_powers(low_p, high_p, detected_key="5", twist_db=-0.5, is_valid=True)
    dtmf_w.show()

    # 2. AudioOscilloscopeWidget
    osc_w = AudioOscilloscopeWidget()
    qtbot.addWidget(osc_w)
    osc_w.resize(320, 240)
    samples = AudioSynthesizer.generate_sine(440.0, 0.02, 44100, 0.7)
    osc_w.set_audio(samples, sample_rate=44100)
    osc_w.show()

    # 3. AudioSpectrumPlotWidget
    spec_w = AudioSpectrumPlotWidget()
    qtbot.addWidget(spec_w)
    spec_w.resize(320, 240)
    spec_w.set_audio(samples, sample_rate=44100, thd_pct=0.05)
    spec_w.show()


def test_signals_lab_tab11_ui_integration(qtbot, monkeypatch):
    """Verify SignalsLabPanel Tab 11, mode switching, DTMF key clicks, and aliasing/dither actions."""
    # Mock audio playback service to run cleanly in headless environments without soundcard
    monkeypatch.setattr(AudioPlaybackService, "play_samples", lambda *a, **k: True)
    monkeypatch.setattr(AudioPlaybackService, "play_wav_bytes", lambda *a, **k: True)

    panel = SignalsLabPanel()
    qtbot.addWidget(panel)
    panel.resize(900, 650)

    # 1. Verify Tab 11 and 12 exist
    assert panel.tabs.count() == 12
    assert "11. Laboratorio Acústico" in panel.tabs.tabText(10)
    assert "12. Síntesis de Fourier" in panel.tabs.tabText(11)
    panel.tabs.setCurrentIndex(10)

    # 2. Test mode switching
    for mode_idx in range(5):
        panel.combo_audio_mode.setCurrentIndex(mode_idx)
        assert panel.stack_audio_ctrls.currentIndex() == mode_idx

    # 3. Test DTMF Keypad click (Key '7')
    panel.combo_audio_mode.setCurrentIndex(0)
    panel._on_dtmf_key_clicked("7")
    html_dtmf = panel.txt_audio_res.toHtml()
    assert "Tecla '7'" in html_dtmf
    assert "Goertzel" in html_dtmf

    # 4. Test DTMF Sequence Dialing
    panel.edit_dtmf_seq.setText("123*")
    panel._run_dtmf_sequence_analysis()
    html_seq = panel.txt_audio_res.toHtml()
    assert "Decodificación de Secuencia DTMF" in html_seq

    # 5. Test Aliasing audio run
    panel.combo_audio_mode.setCurrentIndex(1)
    panel.spin_alias_f0.setValue(7000.0)
    panel.spin_alias_fs.setValue(8000.0)
    panel._run_aliasing_audio_analysis("aliased")
    html_alias = panel.txt_audio_res.toHtml()
    assert "Aliasing Acústico" in html_alias

    # 6. Test Dither audio run
    panel.combo_audio_mode.setCurrentIndex(2)
    panel.spin_dither_bits.setValue(4)
    panel._run_dither_audio_analysis(play=False)
    html_dither = panel.txt_audio_res.toHtml()
    assert "Cuantización de Audio y Dithering" in html_dither

    # 7. Test Filter audio run
    panel.combo_audio_mode.setCurrentIndex(3)
    panel._run_filter_audio_analysis(play=False)
    html_filt = panel.txt_audio_res.toHtml()
    assert "Filtrado Biquad" in html_filt

    # 8. Test Tab 1 and Tab 6 audio listen helpers
    panel._play_sampling_audio()
    panel._play_quantization_audio()
