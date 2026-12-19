"""Pointwise systems, continuous-time property verifier, phasors, Doppler,
FDM spacing, Nyquist plans and delay conversions (2026-12-19).

Independent evidence: algebraic identities, known textbook classifications,
counterexample semantics and fail-closed inputs.
"""
import math

import pytest

from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.lti import (
    EchoFIR,
    ReverberatorIIR,
    delay_in_samples,
    verify_continuous_system_properties,
    verify_discrete_system_properties,
)
from academic_core.domain.signals.matched import delay_estimation_plan
from academic_core.domain.signals.memoryless_systems import (
    alternate_sign,
    half_wave_rectify,
    power_law,
    signum,
    square_law,
)
from academic_core.domain.signals.model import Axis, Signal, SignalKind
from academic_core.domain.signals.modulation import allocate_fdm_carriers, fdm_min_carrier_spacing_hz
from academic_core.domain.signals.phasors import cosine_form
from academic_core.domain.signals.radar_doppler import doppler_shift_hz, radial_velocity_from_doppler
from academic_core.domain.signals.sampling import nyquist_max_period_s, nyquist_min_rate_hz


def test_pointwise_operators_on_sequences_and_signals():
    assert half_wave_rectify([-1.0, 0.0, 2.0]) == [0.0, 0.0, 2.0]
    assert square_law([-2.0, 3.0]) == [4.0, 9.0]
    assert power_law([-2.0, 0.5], 3) == [-8.0, 0.125]
    assert signum([-0.1, 0.0, 4.0]) == [-1.0, 0.0, 1.0]
    s = Signal(kind=SignalKind.DIGITAL, axis=Axis(-1, 1, 3), values=(1.0, 1.0, 1.0))
    assert list(alternate_sign(s).values) == [-1.0, 1.0, -1.0]  # n = -1, 0, 1
    with pytest.raises(SignalsError):
        power_law([1.0], 0)
    with pytest.raises(SignalsError):
        half_wave_rectify([1j])
    with pytest.raises(SignalsError):
        alternate_sign(Signal(kind=SignalKind.ANALOG_MODEL, axis=Axis(0, 0.5, 2), values=(1.0, 1.0)))


def test_discrete_verifier_on_pointwise_operators():
    assert verify_discrete_system_properties(half_wave_rectify).is_linear is False
    r = verify_discrete_system_properties(alternate_sign)
    assert (r.is_linear, r.is_time_invariant) == (True, False)


@pytest.mark.parametrize("system, expected", [
    (lambda x: (lambda t: 3.0 * x(t - 0.7)), (True, True, True)),
    (lambda x: (lambda t: x(t + 0.2)), (True, True, False)),
    (lambda x: (lambda t: t * x(t)), (True, False, True)),
    (lambda x: (lambda t: x(t) + 1.0), (False, True, True)),
    (lambda x: (lambda t: x(-t)), (True, False, False)),
    (lambda x: (lambda t: x(t / 2.0)), (True, False, False)),
])
def test_continuous_verifier_textbook_classifications(system, expected):
    r = verify_continuous_system_properties(system)
    assert (r.is_linear, r.is_time_invariant, r.is_causal) == expected


def test_continuous_verifier_rejects_bad_trials():
    with pytest.raises(SignalsError):
        verify_continuous_system_properties(lambda x: x, trials=0)


def test_cosine_form_identities():
    f = cosine_form([("sin", 2.0, 0.0)])
    assert (f.amplitude, f.phase_rad) == pytest.approx((2.0, -math.pi / 2.0))
    g = cosine_form([("cos", 3.0, 0.4), ("cos", 4.0, 0.4 + math.pi / 2.0)])
    assert g.amplitude == pytest.approx(5.0)
    with pytest.raises(SignalsError):
        cosine_form([("cos", 1.0, 0.0), ("cos", 1.0, math.pi)])
    with pytest.raises(SignalsError):
        cosine_form([("tan", 1.0, 0.0)])


def test_doppler_round_trip_and_limits():
    for v in (-300.0, 0.0, 12.5, 4000.0):
        fd = doppler_shift_hz(v, 2.4e9)
        assert radial_velocity_from_doppler(fd, 2.4e9) == pytest.approx(v)
    assert doppler_shift_hz(100.0, 1e9, c_mps=1.0e8) == pytest.approx(2000.0)
    with pytest.raises(SignalsError):
        doppler_shift_hz(3.0e8, 1e9)
    with pytest.raises(SignalsError):
        doppler_shift_hz(1.0, 0.0)


def test_fdm_spacing_and_allocation():
    assert fdm_min_carrier_spacing_hz(5000.0) == 10000.0
    assert allocate_fdm_carriers(20000.0, 3, 5000.0, 1000.0) == [20000.0, 31000.0, 42000.0]
    with pytest.raises(SignalsError):
        allocate_fdm_carriers(1000.0, 2, 5000.0)
    with pytest.raises(SignalsError):
        fdm_min_carrier_spacing_hz(0.0)


def test_nyquist_plans_and_delay_conversion():
    assert nyquist_max_period_s([3.0, 7.0]) == pytest.approx(1.0 / 14.0)
    assert nyquist_min_rate_hz([2.0 * math.pi * 5.0], unit="rad/s") == pytest.approx(10.0)
    with pytest.raises(SignalsError):
        nyquist_max_period_s([0.0])
    p = delay_estimation_plan(0.5, 0.25, 400.0, fm_hz=1000.0)
    assert (p.transmitted_samples, p.received_samples, p.min_dft_N) == (500, 750, 1249)
    assert delay_in_samples(0.25, 400.0) == 100
    with pytest.raises(SignalsError):
        delay_in_samples(0.0012, 1000.0)
    assert EchoFIR.from_delay(0.5, 0.01, 1000.0).L == 10
    assert ReverberatorIIR.from_delay(0.5, 0.01, 1000.0).L == 10
