"""Generadores, operaciones sobre señales, muestreo y multitasa, contrastados muestra a muestra."""

import cmath
import math

import pytest

np = pytest.importorskip("numpy")
signal = pytest.importorskip("scipy.signal")

from academic_core.domain.signals import library as L
from academic_core.domain.signals.backend import backend
from academic_core.domain.signals.matched import correlate_via_dft_flip
from academic_core.domain.signals.memoryless_systems import alternate_sign
from academic_core.domain.signals.model import Axis, Signal, SignalKind
from academic_core.domain.signals.multirate import resample_rational, upsample
from academic_core.domain.signals.polyphase_multirate import (characterize_multirate, resample_polyphase,
                                                              upsample_polyphase_signal)
from academic_core.domain.signals.sampling import ReconstructorKind, reconstruct_continuous
from academic_core.domain.signals.signal_expressions import evaluate_continuous_expression
from academic_core.domain.signals.spectral_model import SinusoidComponent, evaluate_windowed_sinusoids_dtft
from academic_core.domain.signals.spectral_read import solve_inverse_spectrum
from academic_core.domain.signals.spectrum import sv_trf


def seq(values, origin=0.0, step=1.0, unit="samples", kind=SignalKind.DIGITAL, fm=None):
    return Signal(kind=kind, axis=Axis(origin=origin, step=step, count=len(values), unit=unit),
                  values=tuple(values), fm=fm, name="x")


def t_of(s):
    return np.array(s.axis.points())


def test_step_impulse_and_pulse_generators():
    assert list(L.delta_n(n0=1, start=-2, count=6).values) == [0, 0, 0, 1, 0, 0]
    d = L.delta_t(t0=0.2, dt=0.1, t_start=0.0, t_end=0.5)
    assert len(d.values) == 6 and list(d.values) == pytest.approx([0, 0, 10, 0, 0, 0])
    u = L.unit_step_t(t0=0.0, dt=0.5, t_start=-1.0, t_end=1.0)
    assert list(u.values) == [0.0, 0.0, 0.5, 1.0, 1.0]
    for bilateral, causal, ref in (
            (True, True, lambda t: 2 * np.exp(-np.abs(t) / 0.5)),
            (False, False, lambda t: 2 * np.exp(-t / 0.5)),
            (False, True, lambda t: np.where(t > 1e-9, 2 * np.exp(-t / 0.5), np.where(t < -1e-9, 0.0, 1.0)))):
        e = L.exponential_t(A=2.0, tau=0.5, causal=causal, bilateral=bilateral, dt=0.25, t_start=-1.0, t_end=1.0)
        assert list(e.values) == pytest.approx(list(ref(t_of(e))))
    s = L.sinc_t(A=3.0, t0=0.5, T=0.5, dt=0.25, t_start=1.0, t_end=3.0)
    assert len(s.values) == 9 and list(s.values) == pytest.approx(list(3 * np.sinc((t_of(s) - 0.5) / 0.5)), abs=1e-12)
    tri = L.tri_pulse_t(A=2.0, t0=1.0, T=0.5, dt=0.25)
    assert list(tri.values) == pytest.approx(list(2 * np.clip(1 - np.abs(t_of(tri) - 1.0) / 0.5, 0, None)))
    sq = L.square_wave_t(A=1.0, T0=2.0, dt=0.25, duty=0.25)
    assert list(sq.values) == [0.0, 1.0, 0.0, -1.0, -1.0, -1.0, -1.0, -1.0]


def test_signal_methods():
    x = seq([1.0, 2.0, 4.0, 8.0], origin=-1.0)
    y = x.affine_time(a=-1.0, b=1.0)  # y[n] = x[1 - n]: x[2]=8, x[1]=4, x[0]=2, x[-1]=1 en n = -1..2
    pairs = dict(zip(y.axis.points(), y.values))
    assert [pairs[n] for n in (-1.0, 0.0, 1.0, 2.0)] == [8.0, 4.0, 2.0, 1.0]
    assert x.integral() == 15.0 and seq([1.0, 2.0], step=0.5, kind=SignalKind.ANALOG_MODEL, unit="s").integral() == 1.5
    total = seq([1 + 1j, 1 - 1j]).integral()
    assert total == 2.0 and type(total) is float
    assert x.is_real and seq([1 + 0j]).is_real and not seq([1 + 1j]).is_real
    jump = seq([1 + 2j, 3 + 2j]).periodic_extension_jump()
    assert jump == 2.0 and type(jump) is float
    assert seq([1j, 3 + 0j]).periodic_extension_jump() == 3 - 1j
    p = x.periodize(3)  # n = -1,0,1,2 -> módulo 3: [x0 , x1, x2 + x(-1)]
    assert list(p.values) == [2.0, 4.0, 9.0] and all(type(v) is float for v in p.values)
    assert list(seq([1j, 2.0]).periodize(2).values) == [1j, 2 + 0j]
    assert list(alternate_sign(seq([1.0, 2.0, 3.0], origin=1.0)).values) == [-1.0, 2.0, -3.0]


def test_reconstructors_against_direct_formulas():
    x = seq([1.0, -2.0, 3.0], fm=4.0)
    t = None
    for kind, shape in ((ReconstructorKind.ZERO_ORDER_HOLD, lambda u: ((u >= -1e-9) & (u < 1 - 1e-9)).astype(float)),
                        (ReconstructorKind.LINEAR_TRIANGULAR, lambda u: np.clip(1 - np.abs(u), 0, None)),
                        (ReconstructorKind.IDEAL_SINC, np.sinc)):
        y = reconstruct_continuous(x, kind, dt_fine=0.05)
        t = t_of(y)
        ref = sum(v * shape(4.0 * t - n) for n, v in enumerate(x.values))
        assert list(y.values) == pytest.approx(list(ref), abs=1e-9), kind


def test_rate_changes_keep_a_slow_tone():
    n = np.arange(120)
    x = seq(list(np.cos(2 * np.pi * 0.03 * n)), fm=1000.0)
    up = upsample(x, 3)
    assert up.fm == 3000.0 and len(up.values) == 360
    assert up.values[60:300] == pytest.approx(list(np.cos(2 * np.pi * 0.01 * np.arange(60, 300))), abs=0.03)
    out = resample_rational(x, 3, 2)
    assert out.fm == 1500.0 and len(out.values) == 180
    assert out.values[30:150] == pytest.approx(list(np.cos(2 * np.pi * 0.02 * np.arange(30, 150))), abs=0.03)
    # el filtro de interpolación es un sinc enventanado: cada L muestras reproduce la original
    for factor in (2, 5):
        y = upsample(x, factor)
        assert y.values[60 * factor: 70 * factor: factor] == pytest.approx(x.values[60:70], abs=0.05)


def test_polyphase_against_scipy_upfirdn():
    x = [1.0, -1.0, 2.0, 0.5, 3.0, -2.0, 1.5]
    h = [0.5, 1.0, 0.25, -0.5, 0.125, 0.75, -0.25]
    for up, down, phase in ((3, 2, 0), (2, 3, 1), (4, 5, 2), (1, 4, 3)):
        ref = signal.upfirdn(h, x, up=up)[phase::down]
        got = resample_polyphase(x, h, up, down, phase)
        assert got[:len(ref)] == pytest.approx(list(ref)) and all(v == 0 for v in got[len(ref):])
    y = upsample_polyphase_signal(seq(x, step=0.5, unit="s", fm=2.0), h, 2)
    assert y.axis.step == 0.25 and y.fm == 4.0
    assert list(y.values) == pytest.approx(list(signal.upfirdn(h, x, up=2)[:14]))
    report = characterize_multirate("resample", 3, h, 0.1, [1.0, 2.0], [1.0, 2.5], 1.0)
    assert report.alias_or_image_attenuation_db == 0.0 and report.direct_vs_polyphase_max_abs_diff == 0.5
    with pytest.raises(Exception, match="Operacion desconocida"):
        characterize_multirate("other", 3, h, 0.1, [1.0], [1.0], 1.0)


@pytest.mark.parametrize("has_numpy", [True, False])
def test_dtft_of_a_record(monkeypatch, has_numpy):
    if not has_numpy:
        monkeypatch.setattr(type(backend), "has_numpy", False, raising=False)
        monkeypatch.setattr(backend, "has_numpy", False, raising=False)
    x, n, F = [1.0, 2.0, -1.0], [-1, 0, 3], [0.0, 0.11, -0.3]
    ref = [sum(v * cmath.exp(-2j * math.pi * f * k) for v, k in zip(x, n)) for f in F]
    assert sv_trf(x, F, n) == pytest.approx(ref)
    assert sv_trf([], F) == []


def test_windowed_sinusoid_dtft_matches_the_samples():
    L_, F = 16, [0.0, 0.13, 0.37]
    comp = SinusoidComponent(amplitude=2.0, F=0.2, phase=0.4)
    x = 2.0 * np.cos(2 * np.pi * 0.2 * np.arange(L_) + 0.4)
    ref = [np.sum(x * np.exp(-2j * np.pi * f * np.arange(L_))) for f in F]
    assert evaluate_windowed_sinusoids_dtft([comp], L_, F) == pytest.approx(ref)


@pytest.mark.parametrize("main_over_side_db,expected", [(13.0, "RECTANGULAR"), (26.0, "TRIANGULAR"),
                                                        (31.5, "HANN"), (43.0, "HAMMING")])
def test_window_identified_from_sidelobe_level(main_over_side_db, expected):
    side = 10.0 * 10 ** (-main_over_side_db / 20)
    out = solve_inverse_spectrum(64, [(8, 10.0)], sidelobes=[(10, side)])
    assert out.window_kind.value == expected


def test_uniform_grid_of_an_expression():
    res = evaluate_continuous_expression("exp(2t)", [0.25, 0.5, 0.75, 1.0])
    assert res.signal.axis.step == 0.25 and res.signal.fm == 4.0
    assert list(res.signal.values) == pytest.approx([math.exp(2 * t) for t in (0.25, 0.5, 0.75, 1.0)])


def test_correlation_by_dft_flip_is_real_for_real_records():
    x, y = [1.0, 2.0, 3.0], [1.0, 1.0]
    out = correlate_via_dft_flip(x, y, 8)
    ref = [sum(x[k] * y[(k + n) % 8] for k in range(3) if (k + n) % 8 < 2) for n in range(8)]
    assert list(out.z) == pytest.approx(ref) and all(type(v) is float for v in out.z)
    cplx = correlate_via_dft_flip([1j, 1.0], [1.0], 4)
    assert any(isinstance(v, complex) and abs(v.imag) > 0.5 for v in cplx.z)
