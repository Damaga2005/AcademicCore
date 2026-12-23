# SPDX-License-Identifier: MIT
"""Tests de la suite completa de 25 calculadoras C1–C25 y del formato signals-lab/1."""

from __future__ import annotations

import math
import pytest

from academic_core.domain.signals.calculators_suite import (
    CATALOG_C1_C25,
    calc_c1_frequencies,
    calc_c2_aliasing_nyquist,
    calc_c3_sinusoid_sum_period,
    calc_c4_decibels,
    calc_c5_spectral_resolution,
    calc_c6_inverse_spectrum,
    calc_c7_windowed_peak_amplitude,
    calc_c8_dft_size,
    calc_c9_discrete_convolution,
    calc_c10_filter_tolerances,
    calc_c11_iir_min_order,
    calc_c12_fir_length_estimate,
    calc_c13_bilinear_prewarp,
    calc_c14_echo_reverb,
    calc_c15_da_compensator,
    calc_c16_fdm_tdm_planner,
    calc_c17_modulation,
    calc_c18_quantization,
    calc_c19_multirate,
    calc_c20_correlation_delay,
    calc_c21_note_dtmf,
    calc_c22_energy_power_parseval,
    calc_c23_effective_duration,
    calc_c24_matlab_python_equivalence,
    calc_c25_system_gain_db,
)
from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.project_document import (
    ENGINE_VERSION,
    SCHEMA,
    SignalsDocument,
    compare_signals_documents,
)
from academic_core.domain.signals.sampling import ReconstructorKind
from academic_core.domain.signals.windows import WindowKind


def test_catalog_has_all_25_calculators():
    assert len(CATALOG_C1_C25) == 25
    assert [cid for cid, _ in CATALOG_C1_C25] == [f"C{i}" for i in range(1, 26)]


def test_c1_to_c8_golden_exam_values():
    # C1 & ES-05: F = 0.52 -> folded 0.48
    r1 = calc_c1_frequencies(520.0, 1000.0, N=1000)
    assert r1.values["F_folded"] == pytest.approx(0.48)
    assert r1.warnings

    # C2: Nyquist verdict
    r2 = calc_c2_aliasing_nyquist([1000.0, 4500.0], fm_hz=8000.0)
    assert r2.values["nyquist_rate_hz"] == pytest.approx(9000.0)
    assert r2.values["aliased_count"] == 1

    # C3: Period of sum (analog & digital)
    r3a = calc_c3_sinusoid_sum_period([2.0, 3.0], digital=False)
    assert r3a.values["T0_s"] == pytest.approx(1.0)
    r3d = calc_c3_sinusoid_sum_period([0.25, 0.2], digital=True)
    assert r3d.values["N0_samples"] == 20

    # C4 & ES-18: 100 times smaller -> -40 dB amp, -20 dB power
    r4 = calc_c4_decibels(0.01)
    assert r4.values["db_amplitude"] == pytest.approx(-40.0)
    assert r4.values["db_power"] == pytest.approx(-20.0)

    # C5 & ES-04: L=40, fm=16 MHz, rect -> min sep 0.8 MHz
    r5 = calc_c5_spectral_resolution(40, 16e6, WindowKind.RECTANGULAR, N=1000)
    assert r5.values["min_separation_hz"] == pytest.approx(0.8e6)

    # C6: Inverse spectrum reading
    r6 = calc_c6_inverse_spectrum(N=1000, k_peak=250, peak_mag=110.0, fm_hz=16e6, delta_k_first_null=18.0)
    assert r6.values["F0"] == pytest.approx(0.25)
    assert r6.values["L_estimated"] in (55, 56)

    # C7: Windowed peak amplitude (P9: A=4, L=30, rect -> 60)
    r7 = calc_c7_windowed_peak_amplitude(4.0, 30, WindowKind.RECTANGULAR)
    assert r7.values["peak_bilateral"] == pytest.approx(60.0)

    # C8 & ES-11: p6 * p6 -> N_min=11, N=9 has 2 overlap samples
    r8 = calc_c8_dft_size(6, 6, N_chosen=9)
    assert r8.values["N_min"] == 11
    assert r8.values["overlap_samples"] == 2
    assert r8.warnings


def test_c9_to_c17_golden_exam_values():
    # C9: Discrete convolution area invariant
    r9 = calc_c9_discrete_convolution([1.0, 2.0, 1.0], -1, [1.0, 1.0], 0)
    assert r9.values["sum_y"] == pytest.approx(r9.values["sum_x_times_sum_h"])
    assert r9.values["n_axis"][0] == -1

    # C10 & ES-27: P10 tolerances
    r10 = calc_c10_filter_tolerances(alpha_p_db=1.0, alpha_a_db=40.0)
    assert r10.values["delta_p"] == pytest.approx(0.05750, abs=1e-4)
    assert r10.values["delta_a"] == pytest.approx(0.010575, abs=1e-4)
    r10_inv = calc_c10_filter_tolerances(delta_p=r10.values["delta_p"], delta_a=r10.values["delta_a"])
    assert r10_inv.values["alpha_p_db"] == pytest.approx(1.0, abs=1e-6)

    # C11 & ES-29: P11 orders (65, 17, 17, 8)
    r11 = calc_c11_iir_min_order(3700.0, 4000.0, 1.0, 60.0, 16000.0)
    assert r11.values["butterworth"] == 65
    assert r11.values["chebyshev1"] == 17
    assert r11.values["elliptic"] == 8

    # C12: FIR length estimate
    r12 = calc_c12_fir_length_estimate(3600.0, 4000.0, 1.0, 40.0, 16000.0)
    assert r12.values["kaiser_L"] > 50 and r12.values["herrmann_pm_L"] > 30

    # C13: Bilinear prewarping
    r13 = calc_c13_bilinear_prewarp(4000.0, 16000.0)
    assert r13.values["omega_norm"] == pytest.approx(1.0, abs=1e-9)

    # C14 & ES-12/ES-14: Echo radius 0.5^(1/10) = 0.9330, inverse b = -a
    r14 = calc_c14_echo_reverb(0.5, 10, fm_hz=8000.0)
    assert r14.values["pole_zero_radius"] == pytest.approx(0.93303, abs=1e-4)
    assert r14.values["inverse_b"] == pytest.approx(-0.5)
    assert r14.values["inverse_stable"] is True

    # C15 & ES-15: D/A triangular at B=4 kHz, fm=10 kHz -> +4.84 dB, fa=6 kHz
    r15 = calc_c15_da_compensator(4000.0, 10000.0, ReconstructorKind.LINEAR_TRIANGULAR)
    assert r15.values["equalizer_gain_db"] == pytest.approx(4.84, abs=0.05)
    assert r15.values["fa_hz"] == pytest.approx(6000.0)

    # C16: FDM / TDM planner
    r16 = calc_c16_fdm_tdm_planner([1000.0, 1000.0], [2000.0, 6000.0], fm_hz=20000.0)
    assert r16.values["fdm_has_overlap"] is False
    assert r16.values["tdm_T_max_s"] == pytest.approx(1.0 / 2000.0)
    assert r16.values["tdm_D_max_s"] == pytest.approx(1.0 / 4000.0)

    # C17: Modulation (AM, FM Carson)
    r17_am = calc_c17_modulation("AM", 4000.0, mod_index=1.0)
    assert r17_am.values["efficiency"] == pytest.approx(1.0 / 3.0)
    r17_fm = calc_c17_modulation("FM", 5000.0, freq_dev_hz=15000.0)
    assert r17_fm.values["beta"] == pytest.approx(3.0)
    assert r17_fm.values["carson_bandwidth_hz"] == pytest.approx(40000.0)


def test_c18_to_c25_golden_exam_values():
    # C18: Quantization SQNR
    r18 = calc_c18_quantization(bits=8, v_min=-1.0, v_max=1.0)
    assert r18.values["sqnr_db"] == pytest.approx(6.0206 * 8 + 1.7609, abs=0.01)
    r18b = calc_c18_quantization(target_sqnr_db=90.0)
    assert r18b.values["bits"] == 15

    # C19: Multirate L/M
    r19 = calc_c19_multirate(8000.0, L=3, M=2, signal_bw_hz=3000.0)
    assert r19.values["fm_out_hz"] == pytest.approx(12000.0)
    assert not r19.warnings

    # C20: Delay estimation by cross-correlation
    tx = [1.0, -1.0, 1.0, 1.0, -1.0, 0.0, 0.0, 0.0, 0.0, 0.0]
    rx = [0.0, 0.0, 0.0, 0.5, -0.5, 0.5, 0.5, -0.5, 0.0, 0.0]
    r20 = calc_c20_correlation_delay(tx, rx, fm_hz=1000.0, propagation_speed_m_s=340.0)
    assert r20.values["delay_samples"] == 3
    assert r20.values["attenuation"] == pytest.approx(0.5, abs=1e-6)

    # C21: MIDI A4=69 -> 440 Hz, DTMF '5' -> (770, 1336)
    r21 = calc_c21_note_dtmf(midi_note=69, dtmf_key="5")
    assert r21.values["note_freq_hz"] == pytest.approx(440.0)
    assert r21.values["dtmf_row_hz"] == pytest.approx(770.0)
    assert r21.values["dtmf_col_hz"] == pytest.approx(1336.0)

    # C22: Energy & Parseval identity
    r22 = calc_c22_energy_power_parseval([1.0, -2.0, 3.0, -4.0])
    assert r22.values["energy_time"] == pytest.approx(30.0)
    assert r22.values["energy_freq"] == pytest.approx(30.0, abs=1e-9)
    assert r22.seal == "VERIFIED"

    # C23 & ES-20: h(t) = exp(-t/10)u(t), 100x amp -> 46.0517 s
    r23 = calc_c23_effective_duration(10.0, 100.0, is_power=False)
    assert r23.values["t_eff_s"] == pytest.approx(10.0 * math.log(100.0), abs=1e-6)

    # C24: MATLAB / Python equivalence
    r24 = calc_c24_matlab_python_equivalence("fft")
    assert r24.values["count"] >= 2

    # C25 & ES-20: H(s) = 10 / (10s + 1) at f=0.2 Hz -> |H|=0.7933, -2.01 dB
    r25 = calc_c25_system_gain_db([10.0], [10.0, 1.0], f_hz=0.2, h_ref=1.0)
    assert r25.values["magnitude"] == pytest.approx(0.7933, abs=1e-3)
    assert r25.values["gain_db"] == pytest.approx(-2.01, abs=0.05)


def test_signals_document_roundtrip_canonical_digest_and_validation():
    doc = SignalsDocument(
        meta={"autor": "DM", "asignatura": "SST", "practica": "P9", "creado": "2026-12-23", "notas": ""},
        seed=20260930,
        signals={
            "x1": {
                "kind": "DIGITAL",
                "spec": "sine(A=4,f=2000,fm=8000,L=30)",
                "samples": [1.0, 2.0, 3.0],  # stripped by default
                "fm": 8000.0,
            }
        },
        experiments=({"id": "P9-1", "chain": ["x1", "dft(N=30)"], "results": ["r1"]},),
        results={"r1": {"value": 38.267, "seal": "VERIFIED", "path": "fast"}},
    )
    dumped = doc.dumps()
    loaded = SignalsDocument.loads(dumped)
    assert loaded.schema == SCHEMA
    assert loaded.engine_version == ENGINE_VERSION
    assert loaded.signals["x1"]["samples"] is None
    assert loaded.digest == doc.digest
    cmp = compare_signals_documents(doc, loaded)
    assert cmp["equal"] is True
    assert cmp["diff_sections"] == []

    # Invalid ID and unknown schema must fail closed
    with pytest.raises(SignalsError):
        SignalsDocument(signals={"123_invalid": {}})
    with pytest.raises(SignalsError):
        SignalsDocument.loads('{"schema": "unknown/99"}')
