"""Public entry points fail closed: a bad input is a :class:`SignalsError`, never a bare crash, a silent NaN,
an endless loop or an out-of-memory.  Named cases found by feeding adversarial values to valid calls."""

from __future__ import annotations

import math

import pytest

from academic_core.domain.signals import errors
from academic_core.domain.signals.audio_dither import AudioDitherQuantizer
from academic_core.domain.signals.audio_synthesis import AcousticAliasingEngine, AudioSynthesizer
from academic_core.domain.signals.backend import BackendAdapter
from academic_core.domain.signals.biquad_sos import polynomial_group_delay
from academic_core.domain.signals.dtmf_sequences import DTMFSequenceDialer, DTMFStreamDecoder
from academic_core.domain.signals.errors import SignalsError, SignalsStatus, engine_entry, fail_closed, require_size
from academic_core.domain.signals.experiment_record import data_digest
from academic_core.domain.signals.fourier_synth import FourierSeriesSynthesizer
from academic_core.domain.signals.transmission_lines import load_reflection_summary


@engine_entry
def _probe(x, num_points=4, samples=()):
    return x


@pytest.mark.parametrize("kwargs", [
    {"x": math.nan}, {"x": math.inf}, {"x": 1e308}, {"x": -1.5e307}, {"x": 1e-320}, {"x": -1e-320}, {"x": complex(math.nan, 0)},
    {"x": 1.0, "num_points": 10**9}, {"x": 1.0, "samples": [0.0, math.nan]}, {"x": 1.0, "samples": [[1e308]]},
])
def test_the_entry_guard_refuses_unusable_values(kwargs):
    with pytest.raises(SignalsError) as caught:
        _probe(**kwargs)
    assert caught.value.status is SignalsStatus.INVALID


@pytest.mark.parametrize("value", [0.0, -1.0, 1e-299, 1e306, 10**12, 2 + 3j])
def test_the_entry_guard_lets_ordinary_values_through(value):
    assert _probe(value) == value  # a large int is only refused for parameters that set the amount of work


def test_the_size_cap_is_inclusive():
    require_size("probe", 10_000_000)
    for too_long in (10_000_001, 1.5e7, math.inf, math.nan):
        with pytest.raises(SignalsError, match="la longitud pedida"):
            require_size("probe", too_long)


@pytest.mark.parametrize("raised,status", [
    (ZeroDivisionError, SignalsStatus.NUMERICAL_ERROR), (OverflowError, SignalsStatus.NUMERICAL_ERROR),
    (IndexError, SignalsStatus.INVALID), (KeyError, SignalsStatus.INVALID), (ValueError, SignalsStatus.INVALID),
    (MemoryError, SignalsStatus.INVALID),
])
def test_a_built_in_failure_becomes_a_signals_error_and_keeps_its_class(raised, status):
    @fail_closed
    def boom():
        raise raised("x")

    with pytest.raises(SignalsError) as caught:
        boom()
    assert isinstance(caught.value, raised) and caught.value.status is status
    assert isinstance(caught.value.__cause__, raised)


def test_other_errors_are_not_rewritten():
    original = SignalsError(SignalsStatus.UNSTABLE, "as is")

    @fail_closed
    def refuses():
        raise original

    @fail_closed
    def programming_mistake():
        raise TypeError("x")

    with pytest.raises(SignalsError) as caught:
        refuses()
    assert caught.value is original
    with pytest.raises(TypeError):
        programming_mistake()


@pytest.mark.parametrize("call", [
    lambda: AudioSynthesizer.generate_sine(440.0, 1.0, 10**9),
    lambda: AudioSynthesizer.generate_chirp(100.0, 200.0, 1e290, 48000),
    lambda: BackendAdapter().ones(-1),
    lambda: polynomial_group_delay([1e308], 0.1),
    lambda: FourierSeriesSynthesizer.period_grid(1.0, 2.0, 10**9),
    lambda: FourierSeriesSynthesizer.period_grid(1e-320, 2.0, 4),
    lambda: FourierSeriesSynthesizer.period_grid(1.0, math.inf, 4),
    lambda: DTMFSequenceDialer.dial_sequence("1", twist_db=math.inf),
])
def test_named_engine_cases(call):
    with pytest.raises(SignalsError):
        call()


@pytest.mark.parametrize("call", [
    lambda: AudioSynthesizer.generate_white_noise(duration_s=1500.0, sample_rate=8000),
    lambda: AcousticAliasingEngine.simulate_aliasing(f0=100.0, fs_decimated=1.1e7, fs_nominal=8000, duration_s=1.0),
    lambda: DTMFStreamDecoder.decode_stream([0.0] * 400, sample_rate=8000, step_duration_ms=2.0e6),
])
def test_a_derived_length_over_the_cap_is_refused_before_working(call):
    with pytest.raises(SignalsError, match="la longitud pedida"):
        call()


def test_a_result_with_an_undefined_figure_can_still_be_digested():
    silent = AudioDitherQuantizer.quantize([0.0, 0.0])  # no signal: the SQNR is undefined (NaN) by design
    assert math.isnan(silent.sqnr_db)
    assert data_digest(silent) == data_digest(AudioDitherQuantizer.quantize([0.0, 0.0]))


def test_a_non_finite_input_with_a_meaning_is_still_answered():
    assert load_reflection_summary(complex(math.nan, 0.0)) is not None
    assert errors._INF_HAS_MEANING
