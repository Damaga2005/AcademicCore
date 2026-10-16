# SPDX-License-Identifier: MIT
"""Unit tests for SignalsService application facade."""

import math
import pytest

from academic_core.application.signals_service import (
    RadarEchoReport,
    SignalAnalysisReport,
    SignalsService,
)
from academic_core.domain.engineering.signals.library import (
    cosine_n,
    delta_n,
    exponential_n,
    pulse_pL,
    rect_pulse_t,
)
from academic_core.domain.engineering.signals.model import Axis, Signal, SignalKind
from academic_core.domain.engineering.signals.modulation import FDMChannel
from academic_core.domain.engineering.signals.template import FilterTemplate, FilterType
from academic_core.domain.engineering.signals.windows import WindowKind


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
