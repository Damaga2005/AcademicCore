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


def test_dsb_self_folding_criterion_recovers_message_and_min_fm():
    from academic_core.domain.signals.modulation import (
        FDMChannel, check_fdm_spectral_overlap, fdm_dsb_sampling_check, fdm_min_sampling_hz, pack_fdm_channels)
    # independent check of the physics: carrier at fm/2 -> x[n] = m[n] (-1)^n
    fm, fc = 100.0, 50.0
    m = [math.cos(2 * math.pi * 7.0 * n / fm) + 0.3 for n in range(64)]
    x = [m[n] * math.cos(2 * math.pi * fc * n / fm) for n in range(64)]
    assert [v * (-1) ** n for n, v in enumerate(x)] == pytest.approx(m, abs=1e-12)
    # a sine carrier at fm/2 is sampled at its zeros (assumption of the criterion)
    assert max(abs(math.sin(2 * math.pi * fc * n / fm)) for n in range(64)) < 1e-12
    chs = [FDMChannel("a", 10.0, 0.0), FDMChannel("b", 10.0, 30.0)]
    assert check_fdm_spectral_overlap(chs, 60.0).is_valid is True  # carrier exactly at fm/2: both copies coincide (see x above)
    assert check_fdm_spectral_overlap(chs, 60.0 + 1e-8).is_valid is False  # only this one has no tolerance
    assert fdm_dsb_sampling_check(chs, 60.0 + 1e-8).is_valid is True
    assert fdm_dsb_sampling_check(chs, 60.0).is_valid is True
    assert fdm_dsb_sampling_check(chs, 58.0).is_valid is False
    assert fdm_min_sampling_hz(chs) == pytest.approx(60.0)
    # overlapping neighbours are never rescued by the criterion
    bad = [FDMChannel("a", 10.0, 0.0), FDMChannel("b", 10.0, 15.0)]
    assert fdm_dsb_sampling_check(bad, 30.0).is_valid is False
    assert [c.carrier_hz for c in pack_fdm_channels([4.0, 3.0, 5.0])] == [0.0, 7.0, 15.0]
    with pytest.raises(SignalsError):
        pack_fdm_channels([])


def test_continuous_verifier_memory():
    assert verify_continuous_system_properties(lambda x: (lambda t: 2.0 * x(t) ** 3)).is_memoryless is True
    assert verify_continuous_system_properties(lambda x: (lambda t: x(t - 0.5))).is_memoryless is False


def test_asymptotic_power_mirrored_sum_and_ma1_factors():
    from academic_core.domain.signals.transfer_function import TransferFunctionZ, ma1_spectral_factors
    pulse = Signal(kind=SignalKind.ANALOG_MODEL, axis=Axis(0, 0.1, 4), values=(0.0, 1.0, 1.0, 0.0))
    assert pulse.asymptotic_average_power() == 0.0
    with pytest.raises(SignalsError):
        Signal(kind=SignalKind.ANALOG_MODEL, axis=Axis(0, 0.1, 2), values=(1.0, 1.0)).asymptotic_average_power()
    tz = TransferFunctionZ(b=[1.0, 0.4], a=[1.0, -0.3])
    for F in (0.1, 0.37):
        assert tz.mirrored_sum(F) == pytest.approx(2.0 * tz.response_at(F).value.real, abs=1e-12)
    for b0, b1 in ma1_spectral_factors(3.25, 3.0):
        tf = TransferFunctionZ(b=[b0, b1], a=[1.0])
        for W in (0.0, 1.0, 2.5):
            assert tf.response_at_omega(W).mag_squared == pytest.approx(3.25 + 3.0 * math.cos(W), abs=1e-9)
    assert ma1_spectral_factors(1.0, 3.0) == []


def test_min_sampling_fails_closed_for_overlapping_neighbours():
    from academic_core.domain.signals.modulation import FDMChannel, fdm_dsb_sampling_check, fdm_min_sampling_hz
    bad = [FDMChannel("a", 10.0, 0.0), FDMChannel("b", 10.0, 15.0)]
    with pytest.raises(SignalsError):
        fdm_min_sampling_hz(bad)
    assert fdm_dsb_sampling_check(bad, 100.0).min_required_fm == float("inf")


def test_self_folding_does_not_excuse_negative_frequency_spill():
    from academic_core.domain.signals.modulation import FDMChannel, fdm_dsb_sampling_check
    wide = [FDMChannel("w", 40.0, 30.0)]  # band [-10, 70], carrier at fm/2 = 30
    assert fdm_dsb_sampling_check(wide, 60.0).is_valid is False
