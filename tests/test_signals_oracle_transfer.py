"""H(z), H(s), series de Fourier y propiedades de sistemas, contrastadas con scipy y fórmulas cerradas."""

import cmath
import math

import pytest

np = pytest.importorskip("numpy")
signal = pytest.importorskip("scipy.signal")

from academic_core.domain.signals.backend import backend
from academic_core.domain.signals.lti import ReverberatorIIR, verify_continuous_system_properties
from academic_core.domain.signals import transfer_function as TF

Z, S = TF.TransferFunctionZ, TF.TransferFunctionS


def no_numpy(monkeypatch):
    monkeypatch.setattr(type(backend), "has_numpy", False, raising=False)
    monkeypatch.setattr(backend, "has_numpy", False, raising=False)


@pytest.mark.parametrize("has_numpy", [True, False])
@pytest.mark.parametrize("coeffs", [[2.0, -6.0], [1.0, -1.0, -6.0], [1.0, 2.0, 5.0], [2.0, -1.0, -2.0, 1.0],
                                    [1.0, 0.0, 0.0, -1.0], [0.0, 1.0, -3.0]])
def test_polynomial_roots(monkeypatch, has_numpy, coeffs):
    if not has_numpy:
        no_numpy(monkeypatch)
    got = sorted(TF.find_polynomial_roots(coeffs), key=lambda z: (round(z.real, 5), round(z.imag, 5)))
    ref = sorted(np.roots(coeffs), key=lambda z: (round(z.real, 5), round(z.imag, 5)))
    assert got == pytest.approx(ref, abs=1e-9)


def test_difference_equation_poles_zeros_and_stability():
    h = Z([1.0, 0.5, 0.25, 0.125], [1.0, -0.9, 0.2])  # M = 3 > N = 2
    x = [1.0, -2.0, 0.5, 3.0, 0.0, 1.0]
    assert h.filter(x) == pytest.approx(list(signal.lfilter(h.b, h.a, x)))
    xc = [v * (1 + 1j) for v in x]
    assert h.filter(xc) == pytest.approx(list(signal.lfilter(h.b, h.a, xc)))
    assert sorted(p.real for p in h.poles()) == pytest.approx([0.0, 0.4, 0.5])
    assert len(h.zeros()) == 3 and h.zeros() == pytest.approx(
        sorted(np.roots([1.0, 0.5, 0.25, 0.125]), key=lambda z: (round(z.real, 6), round(z.imag, 6))))
    g = Z([1.0], [1.0, -0.9, 0.2])  # N > M: dos ceros en z = 0
    assert list(g.zeros()) == [0j, 0j]
    assert h.is_stable and not Z([1.0], [1.0, -1.0]).is_stable and Z([1.0], [1.0, -0.99999]).is_stable
    plot = h.pole_zero_plot_data(circle_points=8)
    assert len(plot.unit_circle) == 9
    for k, point in enumerate(plot.unit_circle):             # approx no admite listas de parejas desde pytest 9
        assert point == pytest.approx((math.cos(k * math.pi / 4), math.sin(k * math.pi / 4)))
    assert plot.is_stable and len(plot.poles) == 3


def test_magnitude_extrema_and_passband_character():
    w = np.linspace(0.0, math.pi, 20001)
    for b, a, kind in (([1.0], [1.0, -0.5], "lowpass"), ([1.0], [1.0, 0.5], "highpass"),
                       ([1.0, 0.0, -1.0], [1.0], "other"), ([-0.5, 1.0], [1.0, -0.5], "other"),
                       ([1.0, 1.0, 1.0], [1.0, -0.2, 0.4], None)):
        h = Z(b, a)
        ext = h.frequency_response_extrema()
        mags = np.abs(signal.freqz(b, a, worN=w)[1])
        assert ext.max_magnitude == pytest.approx(mags.max(), rel=1e-6)
        assert ext.min_magnitude == pytest.approx(mags.min(), abs=2e-4)
        if kind:
            assert h.passband_character() == kind
    peak = Z([1.0], [1.0, -1.2, 0.72])  # pico interior: la derivada anula dentro de (0, 0.5)
    mags = np.abs(signal.freqz(peak.b, peak.a, worN=w)[1])
    assert 0.0 < peak.frequency_response_extrema().max_F < 0.5
    assert peak.frequency_response_extrema().max_magnitude == pytest.approx(mags.max(), rel=1e-6)


def test_certified_absolute_impulse_sum():
    for a, exact in ((0.5, 2.0), (-0.9, 10.0), (0.999, 1000.0)):
        out = Z([1.0], [1.0, -a]).sum_abs_impulse_response_certified(tol=1e-9)
        assert out.is_stable and out.lower_bound <= exact * (1 + 1e-12) and out.upper_bound >= exact * (1 - 1e-9)
        assert out.sum_value == pytest.approx(exact, rel=1e-8) and out.tail_bound >= 0
    near = Z([1.0], [1.0, -(1.0 - 1e-9)]).sum_abs_impulse_response_certified(max_terms=600)
    assert near.upper_bound == float("inf") and near.is_stable
    assert not Z([1.0], [1.0, -1.0]).sum_abs_impulse_response_certified().is_stable


def test_residues_of_conjugate_and_unrelated_poles():
    b, a = [1.0, 0.3], list(np.real(np.poly([0.5 + 0.4j, 0.5 - 0.4j, -0.25])))
    out = TF.residuez(b, a)
    n = np.arange(12)
    h = sum(r * p ** n for r, p in zip(out.residues, out.poles))
    assert h == pytest.approx(signal.lfilter(b, a, (n == 0).astype(float)), abs=1e-9)
    assert "cos(" in out.formula_text and out.formula_text.count("u[n]") == 2


def test_analog_bode_and_partial_fractions():
    h = S([1.0], [1.0, 3.0, 2.0])
    bode = h.frequency_response(omega_min=0.1, omega_max=100.0, num_points=7)
    w = np.logspace(-1, 2, 7)
    ref = signal.freqs([1.0], [1.0, 3.0, 2.0], worN=w)[1]
    assert bode.freqs_hz == pytest.approx(list(w / (2 * math.pi)))
    assert bode.mag_db == pytest.approx(list(20 * np.log10(np.abs(ref))))
    assert bode.phase_rad == pytest.approx(list(np.angle(ref)))
    terms = {round(p.real): c for p, _j, c in h.partial_fractions()}
    assert terms[-1] == pytest.approx(1.0) and terms[-2] == pytest.approx(-1.0)
    repeated = S([1.0, 0.0], [1.0, 4.0, 4.0]).partial_fractions()  # s/(s+2)^2 = 1/(s+2) - 2/(s+2)^2
    assert [complex(c).real for _p, _j, c in sorted(repeated, key=lambda t: t[1])] == pytest.approx([1.0, -2.0])


@pytest.mark.parametrize("has_numpy", [True, False])
def test_fourier_analysis_and_synthesis(monkeypatch, has_numpy):
    if not has_numpy:
        no_numpy(monkeypatch)
    an = TF.FourierSeriesAnalyzer(T0=2.0)

    def f(t):
        return 1.0 + 2.0 * math.cos(math.pi * t) + math.sin(3 * math.pi * t)

    rep = an.analyze_function(f, max_harmonic_K=3, quad_points=64, t_start=0.3)
    ck = dict(rep.c_k)
    assert ck[0] == pytest.approx(1.0) and ck[1] == pytest.approx(1.0) and ck[-1] == pytest.approx(1.0)
    assert ck[3] == pytest.approx(-0.5j) and ck[2] == pytest.approx(0.0, abs=1e-12)
    assert rep.total_power_parseval == pytest.approx(1 + 2 + 0.5)
    t = [0.0, 0.17, 1.4]
    assert an.synthesize(rep, t) == pytest.approx([f(v) for v in t])


def test_fourier_series_through_a_system():
    an = TF.FourierSeriesAnalyzer(T0=2.0)
    rep = an.analyze_function(lambda t: 1.0 + 2.0 * math.cos(math.pi * t), max_harmonic_K=1, quad_points=64)

    class Half:
        def fourier_transform_at_hz(self, f):
            return 0.5 + 1j * f

    out = rep.through_impulse_response(Half())
    assert dict(out.c_k)[1] == pytest.approx(0.5 + 0.5j)
    assert out.total_power_parseval == pytest.approx(0.25 + 2 * 0.5) and out.dc_component == pytest.approx(0.5)
    train = rep.through_impulse_train([(1.0, 0.0), (1.0, 0.5)])  # H = 1 + e^{-jω/2}
    assert dict(train.c_k)[1] == pytest.approx(1 - 1j)
    assert train.total_power_parseval == pytest.approx(4.0 + 2 * 2.0)
    assert train.harmonic_powers[0][1] == pytest.approx(2.0)


def test_reverberator_poles_and_magnitude():
    r = ReverberatorIIR(L=4, a=0.5)
    ref = np.roots([1, 0, 0, 0, -0.5])
    key = lambda z: (round(z.real, 6), round(z.imag, 6))  # noqa: E731
    assert sorted(r.poles(), key=key) == pytest.approx(sorted(ref, key=key))
    for F in (0.0, 0.03, 0.21):
        assert r.mag_squared(F) == pytest.approx(1 / abs(1 - 0.5 * cmath.exp(-2j * math.pi * 4 * F)) ** 2)


def test_continuous_system_properties_of_known_systems():
    identity = verify_continuous_system_properties(lambda x: (lambda t: 3.0 * x(t)))
    assert identity.is_linear and identity.is_time_invariant and identity.is_causal and identity.is_memoryless
    ahead = verify_continuous_system_properties(lambda x: (lambda t: x(t + 0.5)))
    assert ahead.is_linear and ahead.is_time_invariant and not ahead.is_causal and not ahead.is_memoryless
    delayed = verify_continuous_system_properties(lambda x: (lambda t: x(t - 0.5)))
    assert delayed.is_causal and not delayed.is_memoryless
    # los errores son relativos: con un sistema de ganancia enorme siguen en torno a 1
    huge = verify_continuous_system_properties(lambda x: (lambda t: 1e6 * x(t + 0.5)))
    assert 0 < huge.causality_error < 1e4 and 0 < huge.memory_error < 1e4
    square = verify_continuous_system_properties(lambda x: (lambda t: x(t) ** 2))
    assert not square.is_linear and square.is_time_invariant
