"""Un modo desconocido falla cerrado.

Hasta 2026-12-22 estas entradas sustituían en silencio un valor por otro; la más visible: el
simulador de Monte Carlo ejecutaba QPSK al pedir BPSK, 8-PSK o BFSK desde la interfaz.
"""

import math

import pytest

from academic_core.application.signals_service import SignalsService
from academic_core.domain.signals.advanced_constellations import MappingScheme
from academic_core.domain.signals.audio_filtering import AudioFilterEngine
from academic_core.domain.signals.audio_synthesis import AudioSynthesizer
from academic_core.domain.signals.channel_impairments import ChannelImpairments
from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.monte_carlo_ber import simulate_monte_carlo_ber
from academic_core.domain.signals.touchstone_io import export_touchstone_s2p, parse_touchstone_s2p
from academic_core.domain.signals.trs_digital import ModulationKind, generate_eye_diagram_traces

CLEAN = ChannelImpairments(eb_n0_db=6.0)


def _q(x):
    return 0.5 * math.erfc(x / math.sqrt(2.0))


#: BER teórica a 6 dB, escrita aquí aparte del motor (Proakis, cap. 4): BPSK/QPSK Q(sqrt(2 g)),
#: BFSK coherente ortogonal Q(sqrt(g)), 8-PSK Gray (2/3) Q(sqrt(6 g) sin(pi/8)).
_G = 10.0 ** 0.6
THEORY = {
    "BPSK": (1, _q(math.sqrt(2 * _G))),
    "QPSK": (2, _q(math.sqrt(2 * _G))),
    "BFSK": (1, _q(math.sqrt(_G))),
    "8-PSK": (3, 2.0 / 3.0 * _q(math.sqrt(6 * _G) * math.sin(math.pi / 8))),
}


@pytest.mark.parametrize("name", sorted(THEORY))
def test_monte_carlo_simulates_the_requested_modulation(name):
    bits, theory = THEORY[name]
    res = simulate_monte_carlo_ber(name, CLEAN, num_symbols=100000, seed=7)
    assert res.num_bits == bits * res.num_symbols
    sigma = math.sqrt(theory * (1 - theory) / res.num_bits)
    assert abs(res.ber_emp - theory) < 4 * sigma + 0.03 * theory  # 3 %: aproximación de 8-PSK


def test_every_modulation_offered_by_the_service_runs():
    for name in ("QPSK", "BPSK", "8-PSK", "16-QAM", "64-QAM", "256-QAM", "16-APSK", "BFSK"):
        res = SignalsService.advanced_monte_carlo_ber(name, CLEAN, MappingScheme.NATURAL, 600, 1)
        assert res.num_bits == res.num_symbols * SignalsService.bits_per_symbol_by_name(name), name
    assert {k.value for k in ModulationKind} >= {"BPSK", "8-PSK", "BFSK"}


@pytest.mark.parametrize("call", [
    lambda: simulate_monte_carlo_ber("QPSk?", CLEAN, num_symbols=500),
    lambda: simulate_monte_carlo_ber("QPSK", CLEAN, mapping="graycode", num_symbols=500),
    lambda: AudioFilterEngine.filter_audio([0.0, 1.0], "low-pass"),
    lambda: AudioSynthesizer.generate_chirp(duration_s=0.01, method="exponential"),
    lambda: AudioSynthesizer.generate_chirp(0.0, 100.0, duration_s=0.01, method="logarithmic"),
    lambda: AudioSynthesizer.generate_chirp(100.0, 100.0, duration_s=0.01, method="logarithmic"),
    lambda: generate_eye_diagram_traces(pulse_type="gauss"),
])
def test_unknown_mode_is_refused(call):
    with pytest.raises(SignalsError):
        call()


@pytest.mark.parametrize("kwargs", [{"format_type": "XY"}, {"freq_unit": "THZ"}])
def test_touchstone_export_refuses_unknown_format(kwargs):
    sweep = parse_touchstone_s2p("# GHZ S RI R 50\n1 0.1 0 0.9 0 0.9 0 0.2 0\n")
    with pytest.raises(ValueError):
        export_touchstone_s2p(sweep, **kwargs)


def _enum_entry_points():
    from academic_core.domain.signals import audio_dither, biquad_sos, calculators, fourier_synth, sampling, spectral_read
    from academic_core.domain.signals import trs_digital
    from academic_core.domain.signals.audio_filtering import AudioFilterEngine

    synth = fourier_synth.FourierSeriesSynthesizer
    section = AudioFilterEngine.design_lowpass_biquad(1000.0, 44100.0, 0.7)
    return {
        "dither": lambda b: audio_dither.AudioDitherQuantizer.quantize([0.1, 0.2], 8, b),
        "biquad": lambda b: biquad_sos.BiquadCascade(gain=1.0, sections=[section], fm_hz=44100.0).filter([1.0], b),
        "da": lambda b: calculators.da_reconstruction_compensation(100.0, 1000.0, b),
        "preset": lambda b: synth.get_preset_harmonics(b),
        "ideal": lambda b: synth.ideal_waveform(b, 100.0, [0.0]),
        "smoothing": lambda b: synth.get_smoothing_weight(1, 4, b),
        "reconstruct": lambda b: sampling.reconstruct_continuous(None, b),
        "psd": lambda b: trs_digital.compute_line_code_psd(b, [0.0]),
        "wave": lambda b: trs_digital.generate_line_code_waveform([1, 0], b),
        "ber": lambda b: trs_digital.compute_ber(b, 5.0),
        "spectrum": lambda b: spectral_read.solve_inverse_spectrum(64, [(4, 1.0)], window_hint=b, L_hint=16),
    }


@pytest.mark.parametrize("name", sorted(_enum_entry_points()))
def test_unknown_enum_value_is_refused(name):
    with pytest.raises(SignalsError):
        _enum_entry_points()[name]("zzz")


@pytest.mark.parametrize("k", [0, 65, 3.5])
def test_harmonic_count_out_of_range_is_refused(k):
    from academic_core.domain.signals.fourier_synth import FourierSeriesSynthesizer, WaveformPreset

    with pytest.raises(SignalsError):
        FourierSeriesSynthesizer.get_preset_harmonics(WaveformPreset.SQUARE, max_harmonics_K=k)


def test_dither_distortion_is_not_clamped():
    from academic_core.domain.signals.audio_dither import AudioDitherQuantizer

    tone = [0.9 * math.sin(2 * math.pi * 440 * n / 44100) for n in range(4410)]
    res = AudioDitherQuantizer.quantize(tone, 16)
    # ruido de cuantificación uniforme: rms = q/sqrt(12) frente a 0.9/sqrt(2)
    expected = 100.0 * (2.0 / 2 ** 16 / math.sqrt(12.0)) / (0.9 / math.sqrt(2.0))
    assert res.thd_pct == pytest.approx(expected, rel=0.1) and res.thd_pct < 0.01
    silent = AudioDitherQuantizer.quantize([0.0] * 16, 8)
    assert math.isnan(silent.sqnr_db) and math.isnan(silent.thd_pct)


def _bad_inputs():
    from academic_core.domain.signals import audio_synthesis, conv, library, parameter_estimation
    from academic_core.domain.signals import experiment_record, quantize, template, trs_analog, windows

    synth = audio_synthesis.AudioSynthesizer
    return {
        "nan frequency": lambda: conv.f_to_F(math.nan, 8000.0),
        "inf rate": lambda: conv.apparent_frequency(100.0, math.inf),
        "nan sample": lambda: parameter_estimation.estimate_amplitude_ml([math.nan, 1.0], [1.0, 1.0], 1.0),
        "nan window beta": lambda: windows.get_window_samples(windows.WindowKind.KAISER, 8, beta=math.nan),
        "zero sample rate": lambda: synth.generate_sine(sample_rate=0),
        "zero duration": lambda: synth.generate_chirp(duration_s=0.0),
        "infinite interval": lambda: library.rect_pulse_t(t_end=math.inf),
        "bessel order": lambda: trs_analog.bessel_j(10 ** 5, 1.0),
        "staircase bits": lambda: quantize.uniform_quantizer_staircase(10 ** 5),
        "record text": lambda: experiment_record.ExperimentRecord.from_json("zzz"),
        "filter type": lambda: template.FilterTemplate.from_tolerances("zzz", 0.1, 0.2, 0.05, 0.01),
    }


@pytest.mark.parametrize("name", sorted(_bad_inputs()))
def test_bad_input_is_refused_with_a_domain_error(name):
    with pytest.raises(SignalsError):
        _bad_inputs()[name]()


def test_infinity_is_accepted_where_it_has_a_meaning():
    res = simulate_monte_carlo_ber("QPSK", ChannelImpairments(eb_n0_db=math.inf), num_symbols=500)
    assert res.bit_errors == 0
