"""Contraste con oráculos independientes: biquads, FIR/IIR, ventanas, audio y WAV."""

import cmath
import math

import pytest

np = pytest.importorskip("numpy")
signal = pytest.importorskip("scipy.signal")
special = pytest.importorskip("scipy.special")

from academic_core.domain.signals.audio_filtering import AudioFilterEngine as Audio
from academic_core.domain.signals.audio_wav_io import duration_seconds, validate_wav_sample_rate
from academic_core.domain.signals.biquad_sos import (BiquadCascade, CodeGenerator, FixedPointQuantizer,
                                                     polynomial_group_delay)
from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.fir_window_template import WindowTemplateDesign, measure_template_errors
from academic_core.domain.signals.iir_prototypes import elliptic_f_incomplete
from academic_core.domain.signals.template import FilterTemplate, FilterType, require_single_band
from academic_core.domain.signals.windows import (WindowKind, analyze_window, bessel_i0, get_window_samples,
                                                  make_window_signal)

FS = 8000.0


def _response(section, f):
    z = cmath.exp(-2j * math.pi * f / FS)
    return abs((section.b0 + section.b1 * z + section.b2 * z * z) / (1 + section.a1 * z + section.a2 * z * z))


@pytest.mark.parametrize("fc,q", [(400.0, 0.7071), (1000.0, 2.0), (2500.0, 10.0)])
def test_rbj_biquads_meet_their_defining_gains(fc, q):
    hp = Audio.design_highpass_biquad(fc, FS, q)
    assert _response(hp, 0.0) == pytest.approx(0.0, abs=1e-12)
    assert _response(hp, FS / 2) == pytest.approx(1.0, rel=1e-12)
    assert _response(hp, fc) == pytest.approx(q, rel=1e-9)  # |H(w0)| = Q
    bp = Audio.design_bandpass_biquad(fc, FS, q)
    assert _response(bp, fc) == pytest.approx(1.0, rel=1e-9)
    assert _response(bp, 0.0) == pytest.approx(0.0, abs=1e-12)
    notch = Audio.design_notch_biquad(fc, FS, q)
    assert _response(notch, fc) == pytest.approx(0.0, abs=1e-9)
    assert _response(notch, 0.0) == pytest.approx(1.0, rel=1e-12)


@pytest.mark.parametrize("kind,design", [("lowpass", Audio.design_lowpass_biquad),
                                         ("highpass", Audio.design_highpass_biquad),
                                         ("bandpass", Audio.design_bandpass_biquad),
                                         ("notch", Audio.design_notch_biquad)])
def test_filter_audio_equals_scipy_lfilter(kind, design):
    x = np.random.default_rng(1).normal(size=200)
    s = design(700.0, FS, 1.3)
    expected = signal.lfilter([s.b0, s.b1, s.b2], [1.0, s.a1, s.a2], x)
    assert np.allclose(Audio.filter_audio(list(x), kind, 700.0, FS, 1.3), expected, atol=1e-10)


@pytest.mark.parametrize("fc,fs,q", [(0.0, FS, 1.0), (4000.0, FS, 1.0), (5000.0, FS, 1.0), (500.0, FS, 0.0),
                                     (500.0, FS, -2.0), (500.0, 0.0, 1.0), (float("nan"), FS, 1.0)])
@pytest.mark.parametrize("name", ["lowpass", "highpass", "bandpass", "notch"])
def test_biquad_design_refuses_impossible_parameters(name, fc, fs, q):
    with pytest.raises(SignalsError):
        getattr(Audio, f"design_{name}_biquad")(fc, fs, q)


def test_wav_rate_and_duration():
    assert validate_wav_sample_rate(44100.0) == 44100 and isinstance(validate_wav_sample_rate(8000), int)
    assert duration_seconds(22050, 44100) == 0.5
    for bad in (0, -1, 44100.5, float("inf"), True, 2 ** 32):
        with pytest.raises(SignalsError):
            validate_wav_sample_rate(bad)
    with pytest.raises(SignalsError):
        duration_seconds(-1, 8000)


def test_group_delay_matches_scipy_and_linear_phase():
    b = [1.0, -0.4, 0.25, 0.1]
    w = [0.1, 0.9, 2.2]
    _, expected = signal.group_delay((b, [1.0]), w=np.array(w))
    assert [polynomial_group_delay(b, x) for x in w] == pytest.approx(list(expected), rel=1e-9)
    assert polynomial_group_delay([1.0, 2.0, 3.0, 2.0, 1.0], 0.7) == pytest.approx(2.0)


def test_cascade_from_poles_zeros_matches_scipy_zpk():
    zeros = [complex(-1, 0), complex(-1, 0), 1j, -1j]
    poles = [0.5 + 0.3j, 0.5 - 0.3j, 0.2 + 0j, -0.4 + 0j]
    cascade = BiquadCascade.from_poles_zeros(poles, zeros, gain=0.7, fm_hz=FS)
    assert cascade.total_order == 4
    x = np.zeros(64)
    x[0] = 1.0
    b, a = signal.zpk2tf(zeros, poles, 0.7)
    assert np.allclose(cascade.filter(list(x)), signal.lfilter(b.real, a.real, x), atol=1e-10)


def test_generated_sources_carry_the_coefficients():
    cascade = BiquadCascade(gain=0.5, sections=[Audio.design_lowpass_biquad(500.0, FS, 0.8)], fm_hz=FS)
    namespace = {}
    exec(CodeGenerator.generate_python_scipy(cascade).split("# Frequency")[0].split("w, h")[0], namespace)
    s = cascade.sections[0]
    assert namespace["gain"] == pytest.approx(0.5)
    assert list(namespace["sos"][0]) == pytest.approx([s.b0, s.b1, s.b2, 1.0, s.a1, s.a2], rel=1e-8)
    matlab = CodeGenerator.generate_matlab(cascade)
    row = next(line for line in matlab.splitlines() if " 1.0 " in line)
    assert [float(v) for v in row.strip(" ;").split()] == pytest.approx([s.b0, s.b1, s.b2, 1.0, s.a1, s.a2], rel=1e-8)


def test_zero_input_limit_cycle_detects_rounding_oscillation():
    # y[n] = -0.9 y[n-1] redondeado a Q?.3: el redondeo sostiene ±0.375 (Proakis, 9.7); en doble precisión decae.
    from academic_core.domain.signals.biquad_sos import BiquadSection

    cascade = BiquadCascade(gain=1.0, sections=[BiquadSection(1.0, 0.0, 0.0, 0.9, 0.0)])
    assert FixedPointQuantizer(8, 3).simulate_zero_input_limit_cycle(cascade)[0]
    assert not FixedPointQuantizer(32, 28).simulate_zero_input_limit_cycle(cascade, num_steps=400)[0]


def test_template_errors_and_attenuation():
    template = FilterTemplate.from_tolerances(FilterType.LOWPASS, 0.1, 0.2, 0.05, 0.01)
    assert template.transition_band_F == pytest.approx(0.1)
    b = list(signal.firwin(31, 0.3, window="hamming"))
    ripple, stop = measure_template_errors(b, template)[:2]
    f = np.linspace(0, 0.5, 20001)
    _, h = signal.freqz(b, worN=2 * np.pi * f)
    assert stop == pytest.approx(np.abs(h[f >= 0.2]).max(), rel=2e-2)
    assert ripple == pytest.approx(np.abs(np.abs(h[f <= 0.1]) - 1).max(), rel=2e-2)
    fake = WindowTemplateDesign.stopband_attenuation_db.fget
    assert fake(type("D", (), {"stopband_level": 0.01})()) == pytest.approx(40.0)
    with pytest.raises(SignalsError):
        require_single_band(FilterTemplate.from_tolerances(FilterType.BANDPASS, 0.1, 0.2, 0.05, 0.01))
    require_single_band(template)


@pytest.mark.parametrize("x", [0.0, 0.5, 5.0, 12.0, 20.0, 40.0, 100.0])
def test_bessel_i0_matches_scipy(x):
    assert bessel_i0(x) == pytest.approx(float(special.i0(x)), rel=1e-13)


@pytest.mark.parametrize("kind,name", [(WindowKind.RECTANGULAR, "boxcar"), (WindowKind.HANN, "hann"),
                                       (WindowKind.HAMMING, "hamming"), (WindowKind.BLACKMAN, "blackman")])
def test_window_analysis_matches_scipy(kind, name):
    ref = signal.get_window(name, 33, fftbins=False)
    assert get_window_samples(kind, 33) == pytest.approx(list(ref), abs=1e-12)
    spec = analyze_window(kind, 33)
    assert spec.coherent_gain == pytest.approx(ref.sum() / 33)
    assert spec.enbw == pytest.approx(33 * (ref ** 2).sum() / ref.sum() ** 2)
    sig = make_window_signal(kind, 33)
    assert sig.axis.origin == -16 and list(sig.values) == pytest.approx(list(ref), abs=1e-12)


def test_incomplete_elliptic_integral_matches_scipy():
    for phi, m in ((0.3, 0.5), (1.2, 0.9), (1.5, 0.99), (-0.7, 0.2)):
        assert elliptic_f_incomplete(phi, m) == pytest.approx(float(special.ellipkinc(phi, m)), rel=1e-8)
