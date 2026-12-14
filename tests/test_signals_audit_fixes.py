# SPDX-License-Identifier: MIT
"""Regresion de los hallazgos del §4 de SIGNALS_LAB_AUDIT_2026-12-11 e ISTFT.

Oráculos independientes: fórmulas analíticas escritas en el propio test
(Friis, pesos de líneas espectrales) y la identidad de reconstrucción
STFT->ISTFT (la señal reconstruida debe coincidir con la original).
"""

import math

import pytest

from academic_core.domain.circuits.signals.library import cosine_n
from academic_core.domain.circuits.signals.stft import (
    cola_report,
    compute_istft,
    compute_stft,
    stft_roundtrip,
)
from academic_core.domain.circuits.signals.trs_analog import generate_ssb
from academic_core.domain.circuits.signals.trs_digital import (
    LineCodeType,
    compute_line_code_psd_result,
    generate_line_code_waveform,
)
from academic_core.domain.circuits.signals.trs_noise_link import (
    LinkBudgetParameters,
    StageNoise,
    compute_friis_cascade,
    compute_link_budget,
)
from academic_core.domain.circuits.signals.windows import WindowKind


# ---------------------------------------------------------------- Friis (t0)

def test_friis_passive_stage_honors_reference_temperature():
    # Atenuador pasivo de 3 dB a Tp = 290 K. Con t0 = 580 K:
    # F = 1 + (L - 1) * Tp/t0, L = 10^(3/10). Oráculo analítico directo.
    loss = 10.0 ** 0.3
    stage = StageNoise(name="att", gain_db=-3.0, noise_figure_db=3.0, physical_temp_k=290.0)
    rep290 = compute_friis_cascade([stage], t0=290.0)
    rep580 = compute_friis_cascade([stage], t0=580.0)
    assert rep290.cascade_noise_factor == pytest.approx(loss)  # a 290 K, F = L
    assert rep580.cascade_noise_factor == pytest.approx(1.0 + (loss - 1.0) * 290.0 / 580.0)
    assert rep580.cascade_noise_factor < rep290.cascade_noise_factor
    assert rep580.reference_temp_k == 580.0
    # Consistencia Te = t0 * (F - 1) en ambos casos.
    assert rep290.cascade_equivalent_temp_k == pytest.approx(290.0 * (rep290.cascade_noise_factor - 1.0))
    assert rep580.cascade_equivalent_temp_k == pytest.approx(580.0 * (rep580.cascade_noise_factor - 1.0))


def test_friis_active_cascade_consistency_and_invalid_t0():
    stages = [
        StageNoise(name="lna", gain_db=20.0, noise_figure_db=2.0),
        StageNoise(name="mixer", gain_db=0.0, noise_figure_db=6.0),
    ]
    rep = compute_friis_cascade(stages, t0=300.0)
    f1 = 10.0 ** 0.2
    f2 = 10.0 ** 0.6
    expected_f = f1 + (f2 - 1.0) / 100.0
    assert rep.cascade_noise_factor == pytest.approx(expected_f)
    assert rep.cascade_equivalent_temp_k == pytest.approx(300.0 * (expected_f - 1.0))
    with pytest.raises(ValueError):
        compute_friis_cascade(stages, t0=0.0)


def test_link_budget_declares_assumptions_and_validates():
    params = LinkBudgetParameters(
        ptx_dbm=20.0, gtx_dbi=10.0, tx_losses_db=1.0, distance_km=10.0,
        frequency_mhz=2400.0, grx_dbi=12.0, rx_losses_db=1.0,
        bandwidth_hz=1e6, rx_noise_figure_db=3.0, required_snr_db=10.0,
    )
    rep = compute_link_budget(params)
    assert rep.assumptions  # no vacío
    joined = " ".join(rep.assumptions).lower()
    assert "espacio libre" in joined
    assert "lluvia" in joined or "fading" in joined
    bad = LinkBudgetParameters(
        ptx_dbm=20.0, gtx_dbi=10.0, tx_losses_db=1.0, distance_km=10.0,
        frequency_mhz=2400.0, grx_dbi=12.0, rx_losses_db=1.0,
        bandwidth_hz=1e6, rx_noise_figure_db=3.0, required_snr_db=10.0,
        antenna_temp_k=-5.0,
    )
    with pytest.raises(ValueError):
        compute_link_budget(bad)


# ---------------------------------------------------------------- SSB / linea

def test_generate_ssb_rejects_unknown_sideband():
    t_vals = [i * 1e-4 for i in range(16)]
    assert len(generate_ssb(2.0, 1000.0, 10000.0, t_vals, sideband="usb")) == 16
    assert len(generate_ssb(2.0, 1000.0, 10000.0, t_vals, sideband="LSB")) == 16
    with pytest.raises(ValueError):
        generate_ssb(2.0, 1000.0, 10000.0, t_vals, sideband="sb-especial")


def test_line_code_waveform_validates_bits_and_samples():
    with pytest.raises(ValueError):
        generate_line_code_waveform([1, 0, 2], samples_per_bit=16)
    with pytest.raises(ValueError):
        generate_line_code_waveform([1, 0, -1], samples_per_bit=16)
    with pytest.raises(ValueError):
        generate_line_code_waveform([1, 0], samples_per_bit=1)
    t_vals, v_vals = generate_line_code_waveform([1, 0], samples_per_bit=8)
    assert len(t_vals) == len(v_vals) == 16


def test_line_code_psd_separates_dc_line_from_continuous():
    f_vals = [k * 10.0 for k in range(51)]
    amp = 2.0
    rb = 1000.0
    # NRZ unipolar: media A/2 -> línea en 0 de peso A^2/4 = 1.0;
    # continua en DC: A^2*Tb/4 (sin pico arbitrario añadido).
    res = compute_line_code_psd_result(LineCodeType.NRZ_UNIPOLAR, f_vals, rb=rb, amplitude=amp)
    assert res.spectral_lines == [(0.0, pytest.approx(amp ** 2 / 4.0))]
    assert res.continuous_psd[0] == pytest.approx(amp ** 2 * (1.0 / rb) / 4.0)
    # RZ unipolar: media A/4 -> peso A^2/16.
    res_rz = compute_line_code_psd_result(LineCodeType.RZ_UNIPOLAR, f_vals, rb=rb, amplitude=amp)
    assert res_rz.spectral_lines == [(0.0, pytest.approx(amp ** 2 / 16.0))]
    # Bipolares: media cero, sin líneas; Manchester continua nula en DC.
    for code in (LineCodeType.NRZ_POLAR, LineCodeType.MANCHESTER, LineCodeType.AMI):
        r = compute_line_code_psd_result(code, f_vals, rb=rb, amplitude=amp)
        assert r.spectral_lines == []
    r_m = compute_line_code_psd_result(LineCodeType.MANCHESTER, f_vals, rb=rb, amplitude=amp)
    assert r_m.continuous_psd[0] == pytest.approx(0.0)


# ---------------------------------------------------------------- STFT / ISTFT

def test_stft_roundtrip_rectangular_is_exact():
    sig = cosine_n(A=1.5, F=0.07, count=256, fm=1000.0)
    rep = stft_roundtrip(sig, window_length=64, hop_size=16, window_kind=WindowKind.RECTANGULAR)
    assert rep.max_abs_error < 1e-9
    assert rep.covered_samples > 0
    assert rep.result.uncovered_samples == 0


def test_stft_roundtrip_hann_interior_is_exact():
    sig = cosine_n(A=1.0, F=0.05, count=256, fm=1000.0)
    rep = stft_roundtrip(sig, window_length=64, hop_size=16, window_kind=WindowKind.HANN)
    # Hann simétrica se anula en los extremos: el interior cubierto es exacto.
    assert rep.max_abs_error < 1e-9
    assert rep.result.signal.axis.count == 256
    # La reconstrucción conserva la muestra 1 (cubierta por las tramas 0 y 1).
    assert float(rep.result.signal.values[1]) == pytest.approx(float(sig.values[1]), abs=1e-9)


def test_cola_report_rectangular_and_validation():
    rep = cola_report(WindowKind.RECTANGULAR, 64, 16)
    assert rep.is_constant
    assert rep.min_sum == pytest.approx(4.0)  # 64/16 solapes de w^2=1
    assert rep.max_sum == pytest.approx(4.0)
    with pytest.raises(Exception):
        cola_report(WindowKind.HANN, 64, 0)


def test_compute_istft_rejects_wrong_bins():
    sig = cosine_n(A=1.0, F=0.1, count=128, fm=1000.0)
    stft = compute_stft(sig, window_length=64, hop_size=32)
    # Rebanada truncada -> bins != n_fft/2+1 debe fallar.
    import dataclasses
    bad = dataclasses.replace(stft, stft_matrix=[row[:5] for row in stft.stft_matrix])
    with pytest.raises(Exception):
        compute_istft(bad)
    ok = compute_istft(stft, signal_length=200)
    assert ok.signal.axis.count == 200


def test_friis_default_reference_is_290k():
    stage = StageNoise(name="lna", gain_db=10.0, noise_figure_db=3.0)
    rep = compute_friis_cascade([stage])
    assert rep.reference_temp_k == 290.0
    assert rep.cascade_equivalent_temp_k == pytest.approx(290.0 * (10.0 ** 0.3 - 1.0))
    assert math.isfinite(rep.total_gain_db)
