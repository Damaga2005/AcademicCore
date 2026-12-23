"""Piezas del motor añadidas en la auditoría de la regla 11 (2026-12-19).

``sample_tones`` (tonos en Hz con la fm del enunciado), ``SpectrumResult.bin_of_hz`` /
``magnitude_at_hz``, ``TransferFunctionS.cutoff_hz`` / ``half_power_hz`` /
``from_exponential_impulse``, ``Signal.first_time_below`` y el módulo ``periodicity``.
Evidencia independiente: formas cerradas (primer orden, decaimiento exponencial),
identidades (aliasing f y f+fm dan las mismas muestras, DFT de un tono en bin exacto),
contraejemplos y entradas inválidas que deben fallar cerrado.
"""

import cmath
import math

import pytest

from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.library import Tone, exponential_t, sample_tones
from academic_core.domain.signals.periodicity import common_fundamental_hz, fundamental_period_samples
from academic_core.domain.signals.spectrum import compute_spectrum
from academic_core.domain.signals.transfer_function import TransferFunctionS


@pytest.mark.parametrize("fm", [1000.0, 8000.0, 44100.0])
def test_sample_tones_matches_definition_and_aliases(fm):
    x = sample_tones([Tone(2.0, 300.0, 0.3), Tone(1.5, 1234.5, waveform="sin")], fm_hz=fm, count=64, n0=-3)
    assert x.fm == fm and x.axis.origin == -3.0 and len(x.values) == 64
    for i, n in enumerate(range(-3, 61)):
        ref = 2.0 * math.cos(2 * math.pi * 300.0 * n / fm + 0.3) + 1.5 * math.sin(2 * math.pi * 1234.5 * n / fm)
        assert x.values[i] == pytest.approx(ref, abs=1e-9)
    # f and f + fm give identical samples (aliasing is produced, not hidden)
    a = sample_tones([Tone(1.0, 300.0)], fm_hz=fm, count=32).values
    b = sample_tones([Tone(1.0, 300.0 + fm)], fm_hz=fm, count=32).values
    assert a == pytest.approx(b, abs=1e-6)


def test_sample_tones_gating_and_invalid():
    x = sample_tones([Tone(1.0, 100.0, n_start=5, n_end=8)], fm_hz=1000.0, count=10)
    assert [v != 0.0 for v in x.values] == [False] * 5 + [True] * 3 + [False] * 2
    for bad in (dict(fm_hz=0.0), dict(fm_hz=float("nan")), dict(count=0), dict(count=2.5)):
        kw = dict(fm_hz=1000.0, count=10)
        kw.update(bad)
        with pytest.raises(SignalsError):
            sample_tones([Tone(1.0, 100.0)], **kw)
    with pytest.raises(SignalsError):
        sample_tones([], fm_hz=1000.0, count=10)
    with pytest.raises(SignalsError):
        sample_tones([Tone(1.0, 100.0, waveform="tri")], fm_hz=1000.0, count=10)
    with pytest.raises(SignalsError):
        sample_tones([(1.0, 100.0)], fm_hz=1000.0, count=10)


def test_bin_of_hz_on_exact_bins_and_errors():
    fm, N = 8000.0, 800
    x = sample_tones([Tone(1.0, 770.0)], fm_hz=fm, count=N)
    sp = compute_spectrum(x, N=N)
    assert sp.bin_of_hz(770.0) == 77 and sp.bin_of_hz(-770.0) == N - 77
    assert sp.magnitude_at_hz(770.0) == pytest.approx(N / 2.0, abs=1e-6)
    assert sp.bin_of_hz(fm) == 0  # wraps modulo N
    sp_nofm = compute_spectrum(sample_tones([Tone(1.0, 1.0)], fm_hz=8.0, count=8).__class__(
        kind=x.kind, axis=x.axis, values=x.values), N=N)
    with pytest.raises(SignalsError):
        sp_nofm.bin_of_hz(770.0)
    with pytest.raises(SignalsError):
        sp.bin_of_hz(float("inf"))


@pytest.mark.parametrize("A,tau", [(1.0, 2.0), (100.0, 0.005), (3.0, 1e-4)])
def test_first_order_cutoffs_match_closed_form(A, tau):
    tf = TransferFunctionS.from_exponential_impulse(A, tau)
    assert tf.poles()[0] == pytest.approx(complex(-1.0 / tau, 0.0))
    assert tf.evaluate_s(0j) == pytest.approx(complex(A * tau, 0.0))
    # |H(f)|^2 = (A tau)^2 / (1 + (2 pi f tau)^2): -3.0103 dB at 1/(2 pi tau)
    assert tf.half_power_hz() == pytest.approx(1.0 / (2 * math.pi * tau), rel=1e-9)
    # drop d dB: 1 + x^2 = 10^(d/10)
    for d in (1.0, 20.0, 60.0):
        assert tf.cutoff_hz(d) == pytest.approx(math.sqrt(10 ** (d / 10.0) - 1.0) / (2 * math.pi * tau), rel=1e-9)


def test_cutoff_fails_closed():
    with pytest.raises(SignalsError):
        TransferFunctionS(num=[1.0, 0.0], den=[1.0, 1.0]).cutoff_hz(3.0)  # |H(0)| = 0
    with pytest.raises(SignalsError):
        TransferFunctionS(num=[1.0], den=[1.0, 0.0]).cutoff_hz(3.0)  # |H(0)| infinite
    with pytest.raises(SignalsError):
        TransferFunctionS(num=[1.0, 1.2], den=[1.0, 1.0]).cutoff_hz(3.0)  # |H| 1.2 -> 1: drops only 1.6 dB
    with pytest.raises(SignalsError):
        TransferFunctionS(num=[1.0], den=[1.0, 1.0]).cutoff_hz(-1.0)
    with pytest.raises(SignalsError):
        TransferFunctionS.from_exponential_impulse(1.0, 0.0)


@pytest.mark.parametrize("tau,frac", [(2.0, 0.01), (0.005, 0.01), (1.0, 0.5)])
def test_first_time_below_exponential(tau, frac):
    dt = tau / 5000.0
    h = exponential_t(A=7.0, tau=tau, dt=dt, t_start=0.0, t_end=10.0 * tau)
    # h(0)=A/2 (u(0)=1/2): el maximo muestreado esta en t=dt, de ahi la tolerancia 2*dt
    assert h.first_time_below(frac) == pytest.approx(-tau * math.log(frac), abs=2.0 * dt)
    with pytest.raises(SignalsError):
        h.first_time_below(1e-9)  # never reached inside the record
    for bad in (0.0, 1.0, float("nan")):
        with pytest.raises(SignalsError):
            h.first_time_below(bad)


def test_fundamental_period_samples():
    assert fundamental_period_samples([1, 2, 3] * 10, max_period=10) == 3
    assert fundamental_period_samples([cmath.exp(2j * math.pi * n / 7) for n in range(40)], max_period=20) == 7
    assert fundamental_period_samples([math.cos(0.2 * n) for n in range(100)], max_period=50) is None
    # a period equal to the bound is found; longer is reported as None (record-limited)
    seq = [math.cos(2 * math.pi * n / 25) for n in range(200)]
    assert fundamental_period_samples(seq, max_period=25) == 25
    assert fundamental_period_samples(seq, max_period=24) is None
    with pytest.raises(SignalsError):
        fundamental_period_samples([1, 2, 3], max_period=2)  # fewer than two periods
    with pytest.raises(SignalsError):
        fundamental_period_samples([1.0, float("nan")] * 5, max_period=2)


def test_common_fundamental():
    cf = common_fundamental_hz([4000.0, 2500.0])
    assert (cf.f0_hz, cf.harmonic_numbers) == (500.0, (8, 5))
    assert common_fundamental_hz([0.3, 0.5]).f0_hz == pytest.approx(0.1)
    assert common_fundamental_hz([440.0]).f0_hz == 440.0
    assert common_fundamental_hz([1.0, math.sqrt(2.0)]) is None  # inconmensurables
    for bad in ([], [0.0], [-1.0], [float("inf")]):
        with pytest.raises(SignalsError):
            common_fundamental_hz(bad)


def test_first_time_below_ignores_samples_before_the_peak():
    from academic_core.domain.signals.model import Axis, Signal, SignalKind

    # rising edge starts at 0 (below any level): the decay instant is after the peak
    s = Signal(kind=SignalKind.ANALOG_MODEL, axis=Axis(origin=-2.0, step=0.5, count=6, unit="s"),
               values=(0.0, 0.4, 1.0, 0.3, 0.05, 0.001))
    assert s.first_time_below(0.1) == pytest.approx(0.0)  # index 4 -> -2 + 4*0.5


def test_parallel_equals_sum_of_outputs_and_closed_form():
    from academic_core.domain.signals.transfer_function import TransferFunctionZ

    h1 = TransferFunctionZ(b=[1.0], a=[1.0, -0.5])
    h2 = TransferFunctionZ(b=[2.0, 1.0], a=[1.0, 0.25])
    hp = h1.parallel(h2)
    x = [math.sin(0.3 * n) + (1.0 if n == 0 else 0.0) for n in range(60)]
    ys = [a + b for a, b in zip(h1.filter(x), h2.filter(x))]
    assert hp.filter(x) == pytest.approx(ys, abs=1e-12)
    for F in (0.0, 0.1, 0.37):
        assert hp.response_at(F).value == pytest.approx(h1.response_at(F).value + h2.response_at(F).value, abs=1e-12)
    with pytest.raises(SignalsError):
        h1.parallel([1.0])


def test_power_in_band_matches_closed_form_square_wave():
    from academic_core.domain.signals.transfer_function import FourierSeriesAnalyzer

    # onda cuadrada +-1, periodo 1: |c_k| = 2/(pi k) (k impar) => potencia k=+-1: 8/pi^2
    rep = FourierSeriesAnalyzer(1.0).analyze_function(lambda t: 1.0 if (t % 1.0) < 0.5 else -1.0, max_harmonic_K=5)
    assert rep.power_in_band(1, 1) == pytest.approx(8.0 / math.pi ** 2, abs=2e-3)
    assert rep.power_in_band(0, 0) == pytest.approx(0.0, abs=1e-6)
    assert rep.power_in_band(1, 5) == pytest.approx(8.0 / math.pi ** 2 * (1 + 1 / 9 + 1 / 25), abs=3e-3)
    for bad in ((-1, 1), (2, 1), (0, 6), (0.5, 1)):
        with pytest.raises(SignalsError):
            rep.power_in_band(*bad)


def test_filter_template_from_hz_normalizes_and_validates():
    from academic_core.domain.signals.template import FilterTemplate, FilterType

    t = FilterTemplate.from_hz(filter_type=FilterType.LOWPASS, fp_hz=3000.0, fa_hz=4000.0, fm_hz=12000.0,
                               alpha_p_db=3.0, alpha_a_db=40.0)
    ref = FilterTemplate.from_db(filter_type=FilterType.LOWPASS, Fp=0.25, Fa=1.0 / 3.0, alpha_p_db=3.0, alpha_a_db=40.0)
    assert (t.Fp, t.Fa, t.delta_p, t.delta_a) == pytest.approx((ref.Fp, ref.Fa, ref.delta_p, ref.delta_a))
    for kw in (dict(fm_hz=0.0), dict(fm_hz=float("nan")), dict(fa_hz=float("inf")), dict(fa_hz=7000.0)):
        args = dict(filter_type=FilterType.LOWPASS, fp_hz=3000.0, fa_hz=4000.0, fm_hz=12000.0, alpha_p_db=3.0, alpha_a_db=40.0)
        args.update(kw)
        with pytest.raises(SignalsError):
            FilterTemplate.from_hz(**args)


def test_fourier_t_start_uses_the_stated_period_and_keeps_phase_reference():
    from academic_core.domain.signals.transfer_function import FourierSeriesAnalyzer

    an = FourierSeriesAnalyzer(2.0 * math.pi)
    # f(x)=x en [-pi, pi): c_k = j(-1)^k / k (k != 0), c_0 = 0 (forma cerrada)
    c = dict(an.analyze_function(lambda x: x, max_harmonic_K=3, t_start=-math.pi, quad_points=20000).c_k)
    for k in (1, 2, 3):
        assert c[k] == pytest.approx(1j * (-1) ** k / k, abs=2e-3)
    # una funcion periodica bien definida da los mismos c_k con cualquier t_start
    g = lambda t: math.cos(t) + 0.5 * math.sin(2 * t)  # noqa: E731
    c0 = dict(an.analyze_function(g, max_harmonic_K=2).c_k)
    c1 = dict(an.analyze_function(g, max_harmonic_K=2, t_start=-1.234).c_k)
    for k in range(-2, 3):
        assert c1[k] == pytest.approx(c0[k], abs=1e-9)
    with pytest.raises(SignalsError):
        an.analyze_function(g, t_start=float("nan"))


def test_fundamental_period_checks_the_whole_record():
    # periodic with N=2 at the start only: the whole record must agree
    assert fundamental_period_samples([1, 2, 1, 2, 1, 2, 7, 7], max_period=3) is None


def _analog(vals, origin=0.0, dt=1e-3):
    from academic_core.domain.signals.model import Axis, Signal, SignalKind

    return Signal(kind=SignalKind.ANALOG_MODEL, axis=Axis(origin, dt, len(vals)), values=tuple(vals))


def test_integral_support_inner_product_closed_forms():
    from academic_core.domain.signals.model import Axis, Signal, SignalKind

    dt = 1e-4
    t = [i * dt for i in range(10000)]  # [0, 1)
    s = _analog([math.sin(math.pi * x) for x in t], dt=dt)
    assert s.integral() == pytest.approx(2.0 / math.pi, abs=1e-4)
    d = Signal(kind=SignalKind.DIGITAL, axis=Axis(0.0, 1.0, 4), values=(1.0, 2.0, 3.0, 4.0))
    assert d.integral() == 10.0
    c = _analog([math.cos(2 * math.pi * x) for x in t], dt=dt)
    c2 = _analog([math.cos(4 * math.pi * x) for x in t], dt=dt)
    assert c.inner_product(c) == pytest.approx(0.5, abs=1e-4)
    assert c.inner_product(c2) == pytest.approx(0.0, abs=1e-9)
    z = _analog([1j * math.cos(2 * math.pi * x) for x in t], dt=dt)
    assert z.inner_product(c) == pytest.approx(0.5j, abs=1e-4)  # x conj(y)
    assert c.inner_product(z) == pytest.approx(-0.5j, abs=1e-4)  # conjugates the second argument
    with pytest.raises(SignalsError):
        c.inner_product(_analog([1.0] * 5, dt=dt))
    p = _analog([0.0, 0.0, 1.0, 0.5, 0.0], origin=-1.0, dt=0.5)
    assert p.support() == (0.0, 0.5)
    with pytest.raises(SignalsError):
        _analog([0.0, 1e-12]).support()


def test_relative_magnitude_gate_train():
    from academic_core.domain.signals.transfer_function import FourierSeriesAnalyzer

    # puerta de anchura 1 y periodo N: |c1|/|c0| = |sinc(1/N)|
    for N in (2.0, 3.0, 5.0):
        rep = FourierSeriesAnalyzer(N).analyze_function(lambda t: 1.0 if 0.0 <= t < 1.0 else 0.0,
                                                         max_harmonic_K=2, quad_points=50000)
        assert rep.relative_magnitude(1) == pytest.approx(math.sin(math.pi / N) / (math.pi / N), abs=1e-3)
    sq = FourierSeriesAnalyzer(1.0).analyze_function(lambda t: 1.0 if (t % 1.0) < 0.5 else -1.0, max_harmonic_K=3)
    with pytest.raises(SignalsError):
        sq.relative_magnitude(1, 0)  # c0 = 0
    with pytest.raises(SignalsError):
        sq.relative_magnitude(9, 1)


def test_energy_bandwidth_closed_form_and_validation():
    from academic_core.domain.signals.spectrum import energy_bandwidth_hz

    # x = e^{-a t} u(t): fraccion bajo B = (2/pi) atan(2 pi B / a)
    a, dt, n = 2.0, 1e-3, 8192
    x = _analog([math.exp(-a * i * dt) for i in range(n)], dt=dt)
    for fr in (0.5, 0.9, 0.99):
        B = energy_bandwidth_hz(x, fr)
        assert B == pytest.approx(a * math.tan(fr * math.pi / 2) / (2 * math.pi), abs=0.05 + 0.002 * B)
    from academic_core.domain.signals.model import Axis, Signal, SignalKind

    with pytest.raises(SignalsError):
        energy_bandwidth_hz(Signal(kind=SignalKind.DIGITAL, axis=Axis(0, 1, 3), values=(1.0, 2.0, 3.0)), 0.9)
    for bad in (0.0, 1.0):
        with pytest.raises(SignalsError):
            energy_bandwidth_hz(x, bad)
    with pytest.raises(SignalsError):
        energy_bandwidth_hz(x, 0.9, n_fft=10)
