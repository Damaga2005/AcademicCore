# SPDX-License-Identifier: MIT
"""Unit tests for SignalsService application facade."""

import math
import pytest

from academic_core.application.signals_service import (
    RadarEchoReport,
    SignalAnalysisReport,
    SignalsService,
)
from academic_core.domain.signals.library import (
    cosine_n,
    delta_n,
    exponential_n,
    pulse_pL,
    rect_pulse_t,
)
from academic_core.domain.signals.model import Axis, Signal, SignalKind
from academic_core.domain.signals.modulation import FDMChannel
from academic_core.domain.signals.template import FilterTemplate, FilterType
from academic_core.domain.signals.windows import WindowKind


def test_signals_service_signal_analysis():
    """Verify signal analysis calculation on discrete pulse."""
    sig = pulse_pL(L=10)
    report = SignalsService.analyze_signal(sig)

    assert isinstance(report, SignalAnalysisReport)
    assert report.length == 10
    assert report.energy == pytest.approx(10.0)
    assert report.average_power == pytest.approx(1.0)
    assert report.rms == pytest.approx(1.0)
    assert report.mean == pytest.approx(1.0)
    assert report.is_even is False
    assert report.peak_value == 1.0


def test_signals_service_convolutions():
    """Verify linear and circular convolution through facade."""
    x = pulse_pL(L=4)
    h = pulse_pL(L=3)

    # Linear convolution
    lin_res = SignalsService.convolve_discrete(x, h, mode="linear")
    assert lin_res.n_ini == 0
    assert lin_res.length == 4 + 3 - 1  # 6
    assert lin_res.signal.values == (1.0, 2.0, 3.0, 3.0, 2.0, 1.0)

    # Circular convolution
    circ_res = SignalsService.convolve_discrete(x, h, mode="circular", circular_N=6)
    assert tuple(circ_res.circular_values) == lin_res.signal.values


def test_signals_service_exponential_regimes():
    """Verify exponential step regimes through facade."""
    vals, regimes = SignalsService.solve_exponential_step_regimes(a=0.5, L=4, count=10)
    assert len(regimes) == 2
    assert regimes[0].name == "transient"
    assert regimes[1].name == "permanent"
    assert vals[0] == pytest.approx(1.0)
    assert vals[1] == pytest.approx(1.5)


def test_signals_service_filter_order_estimation_and_design():
    """Verify filter order estimation and FIR/IIR design through facade."""
    tmpl = FilterTemplate.from_db(
        filter_type=FilterType.LOWPASS,
        Fp=0.2,
        Fa=0.3,
        alpha_p_db=1.0,
        alpha_a_db=40.0,
    )
    orders = SignalsService.estimate_filter_orders(tmpl)
    assert orders["fir_pm_order"] > 10
    assert orders["butterworth_order"] > 0
    assert orders["chebyshev1_order"] > 0
    assert orders["cauer_order"] > 0

    # FIR window design
    fir = SignalsService.design_fir(tmpl, WindowKind.HAMMING)
    assert fir.L == orders["fir_pm_length"]
    assert len(fir.h) == fir.L

    # IIR Butterworth design
    iir = SignalsService.design_iir_butterworth(tmpl)
    assert iir.order == orders["butterworth_order"]
    assert iir.is_stable is True


def test_signals_service_fdm_and_sampling():
    """Verify FDM check and Nyquist sampling through facade."""
    ch1 = FDMChannel("ch1", bandwidth_hz=10000.0, carrier_hz=0.0)
    ch2 = FDMChannel("ch2", bandwidth_hz=10000.0, carrier_hz=25000.0)

    fdm_report = SignalsService.verify_fdm([ch1, ch2], fm_hz=80000.0)
    assert fdm_report.is_valid is True

    nyquist = SignalsService.check_sampling(f_max=20000.0, fm=50000.0)
    assert nyquist.is_clean is True
    assert nyquist.nyquist_rate_hz == 40000.0


def test_signals_service_radar_echo():
    """Verify radar delay and distance calculation."""
    tx = rect_pulse_t(A=1.0, T=5.0, dt=1.0)
    # Received signal delayed by 100 samples
    rx_vals = [0.0] * 100 + list(tx.values) + [0.0] * 20
    rx = Signal(
        axis=Axis(origin=0.0, step=1.0, count=len(rx_vals), unit="seconds"),
        values=tuple(rx_vals),
        kind=SignalKind.DIGITAL,
    )
    radar = SignalsService.estimate_radar(tx, rx, c_speed=3.0e8)
    assert radar.sample_delay == 100
    assert radar.time_delay_seconds == 100.0
    # Round-trip distance: 3e8 * 100 / 2 = 1.5e10 meters
    assert radar.distance_meters == pytest.approx(1.5e10)


def test_signals_service_facade_aliases_and_methods():
    """Verify newly exposed facade methods match domain specifications."""
    # 1. linear_convolve and circular_convolve
    s1 = pulse_pL(L=3)
    s2 = pulse_pL(L=2)
    lin = SignalsService.linear_convolve(s1, s2)
    assert lin.signal.values == (1.0, 2.0, 2.0, 1.0)
    assert lin.sum_product_check is True

    circ = SignalsService.circular_convolve(s1, s2, N=4)
    assert circ.has_aliasing is False
    assert tuple(circ.circular_values) == (1.0, 2.0, 2.0, 1.0)

    # 2. evaluate_regimes (supporting both (a, L) and (L, a))
    vals1, reg1 = SignalsService.evaluate_regimes(0.5, 4, count=8)
    vals2, reg2 = SignalsService.evaluate_regimes(4, 0.5, count=8)
    assert vals1 == pytest.approx(vals2)
    assert len(reg1) == 2

    # 3. evaluate_sampling and reconstruct
    verdict = SignalsService.evaluate_sampling([100.0, 250.0], fm=600.0)
    assert verdict.is_clean is True
    assert verdict.nyquist_rate_hz == 500.0

    dig_sig = cosine_n(A=1.0, F=0.1, count=20, fm=100.0)
    rec_sig = SignalsService.reconstruct(dig_sig, dt_fine=0.001)
    assert rec_sig.kind == SignalKind.ANALOG_MODEL
    assert len(rec_sig.values) > 0

    # 4. Filter design methods
    tmpl = FilterTemplate.from_db(
        filter_type=FilterType.LOWPASS,
        Fp=0.15,
        Fa=0.25,
        alpha_p_db=0.5,
        alpha_a_db=30.0,
    )
    M_pm, L_pm = SignalsService.estimate_firpm_order(tmpl)
    assert M_pm > 0 and L_pm == M_pm + 1

    fir_w = SignalsService.design_fir_window(cutoff_F=0.2, L=21, window_kind=WindowKind.HAMMING)
    assert fir_w.L == 21

    fir_fs = SignalsService.design_fir_frequency_sampling(cutoff_F=0.2, N=25)
    assert fir_fs.L == 25

    iir_b = SignalsService.design_butterworth(tmpl)
    assert iir_b.is_stable is True

    m_butt = SignalsService.estimate_iir_order(tmpl, "butterworth")
    m_cheb = SignalsService.estimate_iir_order(tmpl, "chebyshev")
    m_cauer = SignalsService.estimate_iir_order(tmpl, "cauer")
    assert m_butt >= m_cheb >= m_cauer

    # 5. AM modulation and demodulation
    msg = cosine_n(A=1.0, F=0.05, count=50, fm=1000.0)
    mod = SignalsService.modulate_am(msg, f0_hz=200.0)
    assert len(mod.values) == len(msg.values)
    demod = SignalsService.demodulate_am(mod, f0_hz=200.0, cutoff_hz=100.0)
    assert len(demod.values) == len(msg.values)

    # 6. Matched filter & channel delay
    pulse = pulse_pL(L=5)
    rx = Signal(
        axis=Axis(0.0, 1.0, 20, "samples"),
        values=tuple([0.0] * 7 + list(pulse.values) + [0.0] * 8),
        kind=SignalKind.DIGITAL,
    )
    dec = SignalsService.matched_filter_detect(rx, pulse)
    assert dec.decision_index == 4
    assert dec.energy_symbol == pytest.approx(5.0)
    delay_rep = SignalsService.estimate_channel_delay(pulse, rx)
    assert delay_rep.delay_samples == 7


def test_signals_service_spectrum_with_window_and_centering():
    """Verify compute_spectrum supports windowing, zero-padding, and shift_zero_to_center."""
    sig = cosine_n(A=2.0, F=0.1, count=32)
    spec_normal = SignalsService.compute_spectrum(sig, N=64, window=WindowKind.HAMMING, zero_padding=2)
    assert spec_normal.N == 64
    assert spec_normal.k_bins[0] == 0

    spec_centered = SignalsService.compute_spectrum(
        sig, N=64, window=WindowKind.HANN, zero_padding=1, shift_zero_to_center=True
    )
    assert spec_centered.N == 64
    assert spec_centered.k_bins[0] == -32
    assert spec_centered.F_frequencies[0] == pytest.approx(-0.5)


def test_mathematical_edge_cases():
    """Verify P2 mathematical edge cases: complex filter, residuez, multirate origin, DC spectral read."""
    from academic_core.domain.signals.errors import SignalsError, SignalsStatus
    from academic_core.domain.signals.iir_design import sv_iir_d2, design_butterworth_iir
    from academic_core.domain.signals.lti import EchoFIR
    from academic_core.domain.signals.multirate import downsample, upsample
    from academic_core.domain.signals.spectral_read import solve_inverse_spectrum
    from academic_core.domain.signals.transfer_function import TransferFunctionZ, residuez

    # 1. SignalsStatus.EMPTY enum exists
    assert SignalsStatus.EMPTY.value == "EMPTY"
    with pytest.raises(SignalsError) as exc_info:
        empty_sig = Signal(kind=SignalKind.DIGITAL, axis=Axis(0.0, 1.0, 0, "samples"), values=())
        SignalsService.compute_spectrum(empty_sig)
    assert exc_info.value.status == SignalsStatus.EMPTY

    # 2. TransferFunctionZ.filter with complex input and complex coefficients
    tf_complex = TransferFunctionZ(b=[1.0, 0.5j], a=[1.0, -0.2])
    out_c = tf_complex.filter([1.0 + 1.0j, 2.0, 0.0])
    assert any(isinstance(v, complex) and abs(v.imag) > 1e-6 for v in out_c)

    # 3. residuez with multiple / repeated poles
    # A(z) = (1 - 0.5 z^-1)^2 = 1 - 1.0 z^-1 + 0.25 z^-2
    res = residuez(b=[1.0], a=[1.0, -1.0, 0.25])
    assert len(res.poles) == 2
    assert all(abs(p - 0.5) < 1e-4 for p in res.poles)
    assert len(res.residues) == 2
    # 1/(1 - 0.5 z^-1)^2 ya es una fracción simple: 0 en primer orden y 1 en segundo (igual que scipy.signal.residuez),
    # y h[n] = (n + 1)·0,5^n. Antes salían dos coeficientes de ±1,9e7 que se cancelaban.
    assert res.residues == pytest.approx([0.0, 1.0], abs=1e-9)
    assert res.formula_text == "h[n] = 1.0000 * (n + 1) * (0.5000)^n * u[n]"

    # 4. downsample and upsample aligned with n = 0
    # Axis starts at -4: [-4, -3, -2, -1, 0, 1, 2, 3, 4]
    sym_vals = tuple(float(n) for n in range(-4, 5))
    sym_sig = Signal(
        kind=SignalKind.DIGITAL,
        axis=Axis(origin=-4.0, step=1.0, count=len(sym_vals), unit="samples"),
        values=sym_vals,
    )
    down = downsample(sym_sig, factor_M=2, anti_alias=False)
    # The sample corresponding to n = 0 (value 0.0) must be present in the downsampled output!
    assert 0.0 in down.values
    # Origin of downsampled signal must align with m = -2
    assert down.axis.origin == -2.0

    up = upsample(sym_sig, factor_L=2, anti_image=False)
    assert up.axis.origin == -8.0

    # 5. solve_inverse_spectrum with DC tone (k = 0) vs AC tone
    # DC tone of amplitude 3.0 windowed by rectangular window of length L = 10 -> peak at k = 0 of height 30.0
    res_dc = solve_inverse_spectrum(N=32, peaks=[(0, 30.0)], window_hint=WindowKind.RECTANGULAR, L_hint=10)
    assert res_dc.tones[0].amplitude == pytest.approx(3.0)

    # AC tone of amplitude 3.0 at k = 5 windowed by rectangular window of length L = 10 -> peak at k = 5 of height 15.0
    res_ac = solve_inverse_spectrum(N=32, peaks=[(5, 15.0)], window_hint=WindowKind.RECTANGULAR, L_hint=10)
    assert res_ac.tones[0].amplitude == pytest.approx(3.0)

    # 6. EchoFIR.zeros with a = 0 returns []
    echo_zero = EchoFIR(a=0.0, L=4)
    assert echo_zero.zeros() == []

    # 7. sv_iir_d2 with Q = 0 does not grow state list
    y_q0, v_q0 = sv_iir_d2(x=[1.0, 2.0, 3.0], b=[2.0], a=[1.0])
    assert y_q0 == [2.0, 4.0, 6.0]
    assert v_q0 == []

    # 8. design_butterworth_iir scales sos_list[0] by k_dc
    tmpl_b = FilterTemplate.from_db(
        filter_type=FilterType.LOWPASS,
        Fp=0.1,
        Fa=0.3,
        alpha_p_db=1.0,
        alpha_a_db=30.0,
    )
    res_b = design_butterworth_iir(tmpl_b)
    assert len(res_b.sos) > 0
    # First SOS b coefficients should be scaled
    assert res_b.sos[0].b[0] != 1.0 or res_b.order_M == 0

