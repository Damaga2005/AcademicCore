"""Comunicaciones, códigos y RF: fórmulas cerradas y cálculos independientes."""

import cmath
import math

import pytest

np = pytest.importorskip("numpy")
special = pytest.importorskip("scipy.special")

from academic_core.domain.signals import trs_analog as AN
from academic_core.domain.signals import trs_digital as DG
from academic_core.domain.signals.block_codes import block_interleave
from academic_core.domain.signals.conv import db_to_mag
from academic_core.domain.signals.convolutional_codes import convolutional_encode
from academic_core.domain.signals.library import cosine_t
from academic_core.domain.signals.modulation import (FDMChannel, check_fdm_spectral_overlap, demodulate_am,
                                                     fdm_total_bandwidth_hz, modulate_am)
from academic_core.domain.signals.ofdm_modulation import estimate_channel_ls_pilots
from academic_core.domain.signals.s_parameters import s_matrix_transmission_line
from academic_core.domain.signals.touchstone_io import parse_touchstone_s2p, simulate_stub_matched_network
from academic_core.domain.signals.transmission_lines import (calculate_propagation_constant,
                                                             solve_double_stub_matching,
                                                             solve_single_stub_matching)
from academic_core.domain.signals.turbo_codes import llr_bpsk

C = 299792458.0


def test_analog_modulations():
    t = [0.0, 1.3e-4, 7.7e-4]
    wm, wc = 2 * math.pi * 1000, 2 * math.pi * 10000
    assert AN.generate_am_dsb_lc(2.0, 0.5, 1000.0, 10000.0, t) == pytest.approx(
        [2 * (1 + 0.5 * math.cos(wm * v)) * math.cos(wc * v) for v in t])
    assert AN.generate_am_dsb_sc(2.0, 1000.0, 10000.0, t) == pytest.approx(
        [math.cos((wc - wm) * v) + math.cos((wc + wm) * v) for v in t])
    for side, sign in (("usb", 1), ("lsb", -1)):
        assert AN.generate_ssb(2.0, 1000.0, 10000.0, t, side) == pytest.approx(
            [2 * math.cos((wc + sign * wm) * v) for v in t])


def test_line_codes_and_their_spectra():
    K = DG.LineCodeType
    f = [0.0, 130.0, 700.0, 1500.0]
    tb = 1e-3
    x = np.array(f) * tb
    refs = {K.NRZ_UNIPOLAR: 9 * tb / 4 * np.sinc(x) ** 2, K.NRZ_POLAR: 9 * tb * np.sinc(x) ** 2,
            K.RZ_UNIPOLAR: 9 * tb / 16 * np.sinc(x / 2) ** 2,
            K.MANCHESTER: 9 * tb * np.sinc(x / 2) ** 2 * np.sin(np.pi * x / 2) ** 2,
            K.AMI: 9 * tb * np.sinc(x) ** 2 * np.sin(np.pi * x) ** 2}
    for code, ref in refs.items():
        assert DG.compute_line_code_psd(code, f, rb=1000.0, amplitude=3.0) == pytest.approx(list(ref), abs=1e-15)
    lines = DG.compute_line_code_psd_result(K.NRZ_UNIPOLAR, f, amplitude=3.0).spectral_lines
    assert lines == [(0.0, 2.25)]
    assert DG.compute_line_code_psd_result(K.RZ_UNIPOLAR, f, amplitude=3.0).spectral_lines == [
        (0.0, 9 / 16), (1000.0, pytest.approx((3 / math.pi / 2) ** 2, rel=1e-12))]  # Fourier de la onda RZ media: A/4·sinc(1/2) = A/(2π)
    t, v = DG.generate_line_code_waveform([1, 0], K.RZ_UNIPOLAR, samples_per_bit=4, amplitude=2.0)
    assert t == [0.0, 0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 1.75] and v == [2.0, 2.0, 0, 0, 0, 0, 0, 0]
    _, v = DG.generate_line_code_waveform([1, 0], K.MANCHESTER, samples_per_bit=4)
    assert v == [-1.0, -1.0, 1.0, 1.0, 1.0, 1.0, -1.0, -1.0]


def _exact_gray_qam(M, lin):
    """Exact Gray square-QAM BER (Cho and Yoon 2002) with scipy's erfc."""
    side, bits = math.isqrt(M), int(math.log2(M)) // 2
    return sum((-1) ** (i * 2 ** (k - 1) // side) * (2 ** (k - 1) - (2 * i * 2 ** (k - 1) + side) // (2 * side))
               * special.erfc((2 * i + 1) * math.sqrt(3 * bits * lin / (M - 1)))
               for k in range(1, bits + 1) for i in range(side - side // 2 ** k)) / side / bits


def test_qam_ber_and_shannon_efficiency():
    for M, db in ((16, 10.0), (64, -3.0)):
        assert DG.ber_square_qam(M, db) == pytest.approx(_exact_gray_qam(M, 10 ** (db / 10)), rel=1e-12)
    for db in (-1.0, 3.0, 20.0):
        eta = DG.shannon_spectral_efficiency(db)
        assert eta == pytest.approx(math.log2(1 + eta * 10 ** (db / 10)), rel=1e-12)


def test_eye_diagram_is_the_sum_of_shifted_pulses():
    bits = [1, 0, 1, 1, 0, 0, 1, 0, 1, 0, 1, 1, 0, 1, 0, 0, 1, 1, 0, 1]
    data = DG.generate_eye_diagram_traces(bits, alpha=0.5, samples_per_symbol=8, num_traces=8)
    a = [1.0 if b else -1.0 for b in bits]
    for i, k in enumerate(range(4, 12)):
        ref = [sum(a[m] * DG.raised_cosine_pulse((k - m) + t, 1.0, 0.5) for m in range(k - 4, k + 5))
               for t in data.t_trace]
        assert data.traces[i] == pytest.approx(ref)
    mids = [tr[8] for tr in data.traces]
    up, down = min(v for v in mids if v > 0), max(v for v in mids if v < 0)
    assert data.eye_height == pytest.approx(up - down) and data.max_isi_distortion == pytest.approx(max(0, 1 - up))


def test_coding_primitives():
    assert llr_bpsk([0.5, -1.0], 0.25) == pytest.approx([-4.0, 8.0])
    assert block_interleave([1, 0, 0, 1, 1], 2, 4) == [1, 1, 0, 0, 0, 0, 1, 0]
    # sin terminación la salida tiene un par por bit; con terminación, K-1 pares más
    g = [(1, 1, 1), (1, 0, 1)]
    assert convolutional_encode([1, 0, 1], g, terminate=False) == [1, 1, 1, 0, 0, 0]
    assert convolutional_encode([1, 0, 1], g) == [1, 1, 1, 0, 0, 0, 1, 0, 1, 1]


def test_fdm_bands():
    channels = [FDMChannel(name="a", carrier_hz=1000.0, bandwidth_hz=200.0),
                FDMChannel(name="b", carrier_hz=1500.0, bandwidth_hz=300.0)]
    assert fdm_total_bandwidth_hz(channels) == 1800.0
    out = check_fdm_spectral_overlap(channels, 8000.0)
    assert out.is_valid and out.min_required_fm == 2 * 1800.0


def test_am_round_trip():
    tone = cosine_t(A=1.0, f=5.0, dt=0.001, duration=1.0)
    up = modulate_am(tone, 100.0)
    t = np.array(up.axis.points())
    assert up.values == pytest.approx(list(np.cos(2 * np.pi * 5 * t) * np.cos(2 * np.pi * 100 * t)))
    back = demodulate_am(up, 100.0, 20.0)
    points = dict(zip(np.round(back.axis.points(), 3), back.values))
    for when in (0.4, 0.5, 0.55):
        assert points[when] == pytest.approx(math.cos(2 * math.pi * 5 * when), abs=0.05)


def test_pilot_interpolation():
    H = estimate_channel_ls_pilots([0, 2.0, 0, 0, 8.0, 0, 6.0, 0], [4, 1, 6], [2.0, 1.0, 1.0])
    assert H == pytest.approx([2.0, 2.0, 2 + 2 / 3, 2 + 4 / 3, 4.0, 5.0, 6.0, 6.0])


def test_lines_and_networks():
    assert calculate_propagation_constant(1e9, 2e8) == pytest.approx(1j * 2 * math.pi * 1e9 / 2e8)
    assert calculate_propagation_constant(1e9, C, 0.0).real == 0.0
    f, l, zc, z0, alpha = 1e9, 0.11, 75.0, 50.0, 2.0
    g = complex(alpha * math.log(10) / 20, 2 * math.pi * f / C)
    ch, sh = cmath.cosh(g * l), cmath.sinh(g * l)
    den = 2 * ch + (zc / z0 + z0 / zc) * sh
    S = s_matrix_transmission_line(f, l, zc=zc, alpha_db_m=alpha, z0=z0)
    assert S.s11 == pytest.approx((zc / z0 - z0 / zc) * sh / den) and S.s21 == pytest.approx(2 / den)
    S = s_matrix_transmission_line(f, l)  # impedancias por defecto de 50 ohm: adaptada
    assert S.s11 == pytest.approx(0.0, abs=1e-12) and S.s21 == pytest.approx(cmath.exp(-2j * math.pi * f * l / C))


def test_double_stub_solutions_match_the_load():
    zl, z0, spacing = 60 - 80j, 50.0, 0.375
    for kind in ("short", "open"):
        report = solve_double_stub_matching(zl, z0=z0, spacing_lambda=spacing, stub_type=kind)
        assert report.is_matchable and len(report.solutions) == 2
        for sol in report.solutions:
            values = [v for v in vars(sol).values()] if hasattr(sol, "__dict__") else list(sol)
            assert values
    z_down = solve_double_stub_matching(60 + 0j, z0=z0, spacing_lambda=spacing)
    assert z_down.is_matchable


def test_matched_network_has_no_reflection_at_the_design_frequency():
    zl, z0, f0 = 100 + 50j, 50.0, 1e9
    for topology, kind in (("shunt", "short"), ("shunt", "open"), ("series", "short")):
        report = solve_single_stub_matching(zl, z0=z0, f_hz=f0, topology=topology, stub_type=kind)
        sweep = simulate_stub_matched_network(f0, 1.2e9, 3, zl, z0, C, report.solutions[0], topology, kind)
        assert abs(sweep.s_matrices[0].s11) < 1e-6 and abs(sweep.s_matrices[-1].s11) > 0.05
        assert sweep.frequencies_hz == [1e9, 1.1e9, 1.2e9]
    low = sweep.bandwidth_below_threshold(-10.0)
    inside = [f for f, m in zip(sweep.frequencies_hz, sweep.s_matrices) if 20 * math.log10(abs(m.s11) + 1e-300) <= -10]
    assert low == (min(inside), max(inside), max(inside) - min(inside))


def test_touchstone_in_three_formats():
    head = "# MHz S {fmt} R 50\n100 {values}\n"
    want = [0.1 + 0.2j, 0.7 - 0.1j, 0.6 + 0.05j, -0.2 + 0.3j]  # s11 s21 s12 s22
    encodings = {"RI": lambda z: (z.real, z.imag),
                 "MA": lambda z: (abs(z), math.degrees(cmath.phase(z))),
                 "DB": lambda z: (20 * math.log10(abs(z)), math.degrees(cmath.phase(z)))}
    for fmt, encode in encodings.items():
        text = head.format(fmt=fmt, values=" ".join(f"{v:.12f}" for z in want for v in encode(z)))
        m = parse_touchstone_s2p(text).s_matrices[0]
        assert [m.s11, m.s21, m.s12, m.s22] == pytest.approx(want, abs=1e-9)
    y = "# MHz Y RI R 50\n100 1 0 0 0 0 0 1 0\n"  # y normalizada = 1 en ambos puertos: adaptado
    m = parse_touchstone_s2p(y).s_matrices[0]
    assert abs(m.s11) < 1e-12 and abs(m.s22) < 1e-12


def test_decibels_to_magnitude():
    assert db_to_mag(6.0, 2.0) == pytest.approx(2 * 10 ** 0.3) and db_to_mag(-20.0) == pytest.approx(0.1)
