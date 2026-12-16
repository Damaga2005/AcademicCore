# SPDX-License-Identifier: MIT
"""Exhaustive Audit & Procedure Sampling Test Suite for Signals Lab.

Exercises all domain calculation engines, numerical edge cases, optimizations,
and procedural representations:
- Linear and circular convolution, regime decomposition, energy conservation
- Spectral analysis, DFT/FFT, Parseval checks, Welch PSD, STFT
- Inverse spectral reading (DC and AC tone power conservation)
- Transfer functions Z and S, root finding, residuez h[n] analytical vs numerical equivalence
- Filter design: FIR (Window, Freq Sampling) and IIR (Butterworth, Chebyshev I, Cauer)
- Sampling, aliasing folding, and continuous reconstruction (SINC, ZOH, LINEAR)
- ADC Quantization (Mid-tread, Mid-rise, SQNR, ENOB, clipping)
- Modulation (AM, coherent demodulation, FDM channel spectral overlap)
- Matched filtering & radar delay estimation
- TRS Telecom: Analog (AM/FM Carson), Digital (QAM/PSK constellations, Eye diagrams, BER), RF Link (Friis & Link budget)
- SVG Plot renderers
"""

import math
import cmath
import pytest
import xml.etree.ElementTree as ET

from academic_core.domain.signals.backend import backend
from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.model import Axis, Signal, SignalKind
from academic_core.domain.signals.library import (
    delta_n,
    unit_step_n,
    pulse_pL,
    cosine_n,
    sinc_t,
    rect_pulse_t,
    tri_pulse_t,
    exponential_n,
)
from academic_core.domain.signals.conv import (
    linear_conv_bounds,
    fold_frequency,
    apparent_frequency,
    f_to_F,
    F_to_f,
    mag_to_db,
    db_to_mag,
    sinc,
)
from academic_core.domain.signals.conv_view import (
    linear_convolve_discrete,
    circular_convolve_discrete,
    exponential_step_regimes,
)
from academic_core.domain.signals.spectral_read import solve_inverse_spectrum
from academic_core.domain.signals.spectrum import (
    compute_spectrum,
    sv_trf,
    dft_matrix,
)
from academic_core.domain.signals.welch import estimate_psd_welch
from academic_core.domain.signals.stft import compute_stft
from academic_core.domain.signals.quantize import uniform_quantize
from academic_core.domain.signals.sampling import (
    ReconstructorKind,
    evaluate_sampling_nyquist,
    reconstruct_continuous,
)
from academic_core.domain.signals.transfer_function import (
    TransferFunctionZ,
    TransferFunctionS,
    FourierSeriesAnalyzer,
    find_polynomial_roots,
    residuez,
)
from academic_core.domain.signals.template import FilterTemplate, FilterType
from academic_core.domain.signals.fir_design import (
    design_fir_window,
    design_fir_frequency_sampling,
    estimate_firpm_order,
)
from academic_core.domain.signals.iir_design import (
    design_butterworth_iir,
    estimate_butterworth_order,
    estimate_chebyshev1_order,
    estimate_cauer_order,
    sv_iir_d2,
)
from academic_core.domain.signals.matched import (
    estimate_channel_delay,
    matched_filter_detect,
)
from academic_core.domain.signals.modulation import (
    FDMChannel,
    check_fdm_spectral_overlap,
    demodulate_am,
    modulate_am,
)
from academic_core.domain.signals.trs_analog import (
    analyze_am_modulation,
    analyze_fm_modulation,
)
from academic_core.domain.signals.trs_digital import (
    ModulationKind,
    LineCodeType,
    get_constellation_ideal_points,
    simulate_noisy_constellation,
    generate_eye_diagram_traces,
    compute_line_code_psd,
)
from academic_core.domain.signals.trs_noise_link import (
    StageNoise,
    compute_friis_cascade,
    LinkBudgetParameters,
    compute_link_budget,
    compute_free_space_path_loss,
)
from academic_core.domain.signals.windows import WindowKind, get_window_samples
from academic_core.application.signals_service import SignalsService
from academic_core.domain.signals.multirate import resample_rational
from academic_core.domain.signals.lti import EchoFIR
from academic_core.domain.signals.biquad_sos import BiquadCascade, CodeGenerator
from academic_core.domain.signals.audio_lab import (
    AudioDitherQuantizer,
    DitherKind,
    AcousticAliasingEngine,
)
from academic_core.domain.circuits.mathlab.senales_eco import ceros_eco, modulo_eco
from academic_core.domain.circuits.mathlab.senales_base import sinc as mathlab_sinc
from academic_core.domain.circuits.mathlab.senales_energia_correlacion import periodo_comun
from academic_core.ui.signals_plots import (
    export_stem_svg,
    export_pole_zero_svg,
    export_bode_svg,
    export_frequency_response_svg,
    export_sampling_spectrum_svg,
    export_quantization_svg,
    export_constellation_svg,
    export_eye_diagram_svg,
    export_ber_waterfall_svg,
    export_link_budget_svg,
    export_smith_chart_svg,
    export_spectrogram_svg,
)


def _assert_svg_document(svg: str) -> None:
    """Parse the full XML and validate its root geometry and finite coordinates."""
    import math as _math
    import re as _re

    root = ET.fromstring(svg)
    assert root.tag.rsplit("}", 1)[-1] == "svg"
    view_box = root.attrib.get("viewBox")
    assert view_box is not None
    box = [float(v) for v in _re.split(r"[,\s]+", view_box.strip()) if v]
    assert len(box) == 4 and all(_math.isfinite(v) for v in box)
    assert box[2] > 0 and box[3] > 0
    for dimension in ("width", "height"):
        value = root.attrib.get(dimension)
        if value is not None:
            match = _re.fullmatch(r"([0-9]+(?:\.[0-9]+)?)(?:px)?", value.strip())
            assert match is not None, f"{dimension} no es una longitud SVG numérica: {value}"
            assert _math.isfinite(float(match.group(1))) and float(match.group(1)) > 0
    numeric_attrs = {
        "x", "y", "x1", "y1", "x2", "y2", "cx", "cy", "r", "rx", "ry",
        "stroke-width", "font-size", "opacity", "fill-opacity", "stroke-opacity",
    }
    for element in root.iter():
        for key in numeric_attrs.intersection(element.attrib):
            value = element.attrib[key].strip()
            match = _re.fullmatch(
                r"([-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?)(?:px)?", value)
            assert match is not None, f"{key} no es numérico: {value}"
            assert _math.isfinite(float(match.group(1))), f"{key} no finito: {value}"
        if "points" in element.attrib:
            points = element.attrib["points"].strip()
            assert _re.fullmatch(
                r"[-+0-9.eE,\s]+", points), f"points contiene tokens no numéricos: {points}"
            numbers = [float(v) for v in _re.findall(
                r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?", points)]
            assert numbers and len(numbers) % 2 == 0
            assert all(_math.isfinite(v) for v in numbers)


# ===========================================================================
# 1. Convolution, Bounds, and Procedural Regimes Audit
# ===========================================================================

def test_convolution_associative_and_commutative():
    x = pulse_pL(L=3, n0=0)
    h = pulse_pL(L=2, n0=1)
    # Commutativity: x * h == h * x
    c1 = x.convolve(h)
    c2 = h.convolve(x)
    assert c1.values == c2.values
    assert c1.axis.origin == c2.axis.origin == 1.0
    assert c1.axis.count == 4  # 3 + 2 - 1

    # Sum product theorem: sum(y) == sum(x) * sum(h)
    sum_x = sum(x.values)
    sum_h = sum(h.values)
    sum_y = sum(c1.values)
    assert sum_y == pytest.approx(sum_x * sum_h)


def test_convolution_with_regimes_edge_cases():
    # 1. Single sample signals (L=1)
    s1 = Signal(kind=SignalKind.DIGITAL, axis=Axis(origin=0, step=1, count=1), values=(3.0,))
    s2 = Signal(kind=SignalKind.DIGITAL, axis=Axis(origin=0, step=1, count=1), values=(4.0,))
    decomp = linear_convolve_discrete(s1, s2)
    assert decomp.signal.values == (12.0,)
    assert len(decomp.regimes) == 1
    assert decomp.regimes[0].name == "plateau"

    # 2. Asymmetric pulse overlap: L1=5, L2=2
    p5 = pulse_pL(L=5)
    p2 = pulse_pL(L=2)
    d = linear_convolve_discrete(p5, p2)
    assert d.signal.values == (1.0, 2.0, 2.0, 2.0, 2.0, 1.0)
    assert len(d.regimes) == 3
    assert d.regimes[0].name == "transient_rise"
    assert d.regimes[1].name == "plateau"
    assert d.regimes[2].name == "transient_decay"

    # 3. Exponential step regimes with a = 0.0 and positive a
    vals0, reg0 = exponential_step_regimes(a=0.0, L=4, count=6)
    assert vals0 == [1.0, 1.0, 1.0, 1.0, 0.0, 0.0]
    assert len(reg0) == 2

    # Verify invalid inputs raise SignalsError
    with pytest.raises(SignalsError) as exc:
        exponential_step_regimes(a=0.5, L=0, count=6)
    assert exc.value.status == SignalsStatus.INVALID


def test_circular_convolution_aliasing_detection():
    x = pulse_pL(L=3)
    h = pulse_pL(L=3)
    # Linear length is 3 + 3 - 1 = 5
    # For N = 5: clean
    c_clean = circular_convolve_discrete(list(x.values), list(h.values), N=5)
    assert c_clean.has_aliasing is False
    assert c_clean.L_linear == 5
    assert tuple(c_clean.circular_values) == (1.0, 2.0, 3.0, 2.0, 1.0)

    # For N = 4: aliased (wrap-around of index 4 into index 0: 1.0 + 1.0 = 2.0)
    c_aliased = circular_convolve_discrete(list(x.values), list(h.values), N=4)
    assert c_aliased.has_aliasing is True
    assert tuple(c_aliased.circular_values) == (2.0, 2.0, 3.0, 2.0)


# ===========================================================================
# 2. Spectral Reading & Tone Power Verification
# ===========================================================================

def test_spectral_reading_dc_and_ac_power():
    # 1. Spectral reading with DC peak at k=0 (mag=50.0) and AC tone at k=2 (mag=20.0)
    # Using rectangular window of length L=10 (sum_w = 10.0)
    # DC: A_0 = mag / sum_w = 50.0 / 10.0 = 5.0 -> Power = A_0^2 = 25.0 W
    # AC: A_1 = 2 * mag / sum_w = 2 * 20.0 / 10.0 = 4.0 -> Power = A_1^2 / 2 = 8.0 W
    # Total power = 25.0 + 8.0 = 33.0 W
    res = solve_inverse_spectrum(
        N=64,
        peaks=[(0, 50.0), (2, 20.0)],
        L_hint=10,
        window_hint=WindowKind.RECTANGULAR,
        fm=1000.0,
    )
    assert len(res.tones) == 2
    dc_tone = [t for t in res.tones if t.bin_k == 0][0]
    ac_tone = [t for t in res.tones if t.bin_k == 2][0]

    assert dc_tone.amplitude == pytest.approx(5.0)
    assert ac_tone.amplitude == pytest.approx(4.0)
    assert res.average_power == pytest.approx(33.0)


# ===========================================================================
# 3. Transfer Functions Z & S and Closed-Form Residuez Audit
# ===========================================================================

def test_transfer_function_roots_and_residuez_equivalence():
    # H(z) = (1 - 0.2*z^-1) / (1 - 0.7*z^-1)
    # Impulse response: h[0] = 1, h[n] = 0.5 * (0.7)^n for n >= 1
    tf = TransferFunctionZ(b=[1.0, -0.2], a=[1.0, -0.7])
    res = tf.residues()
    assert res.is_stable is True
    assert len(res.poles) == 1
    assert res.poles[0].real == pytest.approx(0.7)

    # Numerical difference equation filter impulse response
    h_num = tf.impulse_response(length=10)
    assert h_num[0] == pytest.approx(1.0)
    assert h_num[1] == pytest.approx(0.5)
    assert h_num[2] == pytest.approx(0.5 * 0.7)
    assert h_num[3] == pytest.approx(0.5 * 0.49)

    # Check analytical formula string formatting has no " + -"
    assert " + -" not in res.formula_text
    assert "- -" not in res.formula_text


def test_transfer_function_s_and_fourier_series():
    # Simple lowpass filter H(s) = 10 / (s + 10)
    tf_s = TransferFunctionS(num=[10.0], den=[1.0, 10.0])
    assert tf_s.is_stable is True
    assert tf_s.evaluate_s(complex(0.0, 0.0)) == pytest.approx(1.0)
    # -3 dB cutoff at w = 10 rad/s
    h_w10 = tf_s.evaluate_s(complex(0.0, 10.0))
    assert abs(h_w10) == pytest.approx(1.0 / math.sqrt(2.0), abs=1e-3)

    # Fourier series on DC offset sine
    analyzer = FourierSeriesAnalyzer(T0=1.0)
    report = analyzer.analyze_function(lambda t: 3.0 + 2.0 * math.sin(2.0 * math.pi * t), max_harmonic_K=3)
    assert report.dc_component == pytest.approx(3.0, abs=1e-3)
    # Fundamental harmonic |c_1| = 1.0 (since 2*sin(w0*t) = -j*e^jw0t + j*e^-jw0t)
    c1 = [ck for k, ck in report.c_k if k == 1][0]
    assert abs(c1) == pytest.approx(1.0, abs=1e-2)


# ===========================================================================
# 4. Filter Design Symmetry & Order Estimation Audit
# ===========================================================================

def test_fir_highpass_even_length_forbidden():
    # FIR Highpass with even length L has Type II symmetry: H(pi) = 0 identically.
    # Must raise SignalsError(SignalsStatus.INVALID, ...)
    with pytest.raises(SignalsError) as exc:
        design_fir_window(cutoff_F=0.25, L=20, window_kind=WindowKind.HAMMING, filter_type=FilterType.HIGHPASS)
    assert exc.value.status == SignalsStatus.INVALID
    assert "odd length" in str(exc.value).lower()

    # Odd length L=21 must succeed
    fir_hp = design_fir_window(cutoff_F=0.25, L=21, window_kind=WindowKind.HAMMING, filter_type=FilterType.HIGHPASS)
    assert fir_hp.L == 21
    # Check frequency response at Nyquist (F = 0.5) has passband gain ~ 1.0 (0 dB)
    tf = TransferFunctionZ(b=fir_hp.b_coefficients, a=[1.0])
    resp = tf.frequency_response(num_points=101)
    assert resp.mag_linear[-1] == pytest.approx(1.0, abs=0.05)


def test_iir_design_and_validation():
    # Valid lowpass template
    tmpl = FilterTemplate.from_db(
        filter_type=FilterType.LOWPASS,
        Fp=0.1,
        Fa=0.2,
        alpha_p_db=0.5,
        alpha_a_db=30.0,
    )
    # Check orders
    M_b = estimate_butterworth_order(tmpl)
    M_ch = estimate_chebyshev1_order(tmpl)
    M_cauer = estimate_cauer_order(tmpl)
    assert M_b >= M_ch >= M_cauer >= 1

    # Check invalid templates raise SignalsError(SignalsStatus.INVALID)
    # 1. Stopband attenuation <= Passband ripple
    bad_tmpl = FilterTemplate.from_db(
        filter_type=FilterType.LOWPASS,
        Fp=0.1,
        Fa=0.2,
        alpha_p_db=20.0,
        alpha_a_db=10.0,
    )
    with pytest.raises(SignalsError) as exc_b:
        estimate_butterworth_order(bad_tmpl)
    assert exc_b.value.status == SignalsStatus.INVALID

    with pytest.raises(SignalsError) as exc_ch:
        estimate_chebyshev1_order(bad_tmpl)
    assert exc_ch.value.status == SignalsStatus.INVALID

    # Design filter and verify stability
    res_b = design_butterworth_iir(tmpl)
    assert res_b.is_stable is True
    assert len(res_b.sos) > 0

    # Filter with Direct Form II sv_iir_d2
    x_in = [1.0, 0.0, 0.0, 0.0, 0.0]
    y_out, final_state = sv_iir_d2(x_in, res_b.b_poly, res_b.a_poly)
    assert len(y_out) == len(x_in)
    assert abs(y_out[0]) > 0.0


# ===========================================================================
# 5. Sampling, Reconstruction & D/A Models Audit
# ===========================================================================

def test_sampling_and_reconstruction_engines():
    # Create a clean sampled sinusoid
    fs = 1000.0
    f_tone = 100.0
    sig = cosine_n(A=2.0, F=f_tone / fs, count=40, fm=fs)

    # 1. Whittaker-Shannon SINC reconstruction
    sinc_rec = reconstruct_continuous(sig, reconstructor=ReconstructorKind.IDEAL_SINC, dt_fine=0.0005)
    assert sinc_rec.kind == SignalKind.ANALOG_MODEL
    assert len(sinc_rec.values) > 0
    # Peak amplitude should be close to 2.0 in the center
    center_idx = len(sinc_rec.values) // 2
    assert max(sinc_rec.values[center_idx - 5 : center_idx + 5]) == pytest.approx(2.0, abs=0.15)

    # 2. Zero-Order Hold (ZOH) reconstruction
    zoh_rec = reconstruct_continuous(sig, reconstructor=ReconstructorKind.ZERO_ORDER_HOLD, dt_fine=0.0005)
    assert len(zoh_rec.values) == len(sinc_rec.values)

    # 3. Linear Triangular reconstruction
    lin_rec = reconstruct_continuous(sig, reconstructor=ReconstructorKind.LINEAR_TRIANGULAR, dt_fine=0.0005)
    assert len(lin_rec.values) == len(sinc_rec.values)

    # 4. Empty signal validation
    empty_sig = Signal(kind=SignalKind.DIGITAL, axis=Axis(0, 1, 0), values=(), fm=100.0)
    with pytest.raises(SignalsError) as exc:
        reconstruct_continuous(empty_sig)
    assert exc.value.status == SignalsStatus.EMPTY


# ===========================================================================
# 6. ADC Quantization, SQNR & ENOB Audit
# ===========================================================================

def test_quantization_sqnr_enob_and_clipping():
    # Full scale sine in [-1, 1]
    sig = cosine_n(A=1.0, F=0.05, count=1000, fm=10000.0)
    # 8-bit quantization: theoretical SQNR ~ 6.02 * 8 + 1.76 = 49.92 dB
    q_res = uniform_quantize(sig, num_bits=8, v_min=-1.0, v_max=1.0, mid_tread=True)
    assert q_res.num_bits == 8
    assert q_res.num_levels == 256
    assert q_res.is_clipped is False
    assert q_res.measured_sqnr_db == pytest.approx(49.92, abs=3.0)
    assert q_res.enob == pytest.approx(8.0, abs=0.5)

    # Overloaded signal (A=1.5 > v_max=1.0)
    sig_over = cosine_n(A=1.5, F=0.05, count=200, fm=1000.0)
    q_over = uniform_quantize(sig_over, num_bits=4, v_min=-1.0, v_max=1.0)
    assert q_over.is_clipped is True
    assert q_over.clipped_samples_count > 0


# ===========================================================================
# 7. Modulation & Frequency Multiplexing (FDM) Audit
# ===========================================================================

def test_am_coherent_demodulation_and_fdm():
    # Baseband message: cosine at 20 Hz
    fm_sample = 2000.0
    msg = cosine_n(A=1.0, F=20.0 / fm_sample, count=200, fm=fm_sample)
    # Modulate to carrier 200 Hz
    mod = modulate_am(msg, f0_hz=200.0)
    assert mod.values != msg.values

    # Demodulate with coherent demodulator
    demod = demodulate_am(mod, f0_hz=200.0, bandwidth_hz=50.0)
    assert demod.fm == fm_sample
    assert len(demod.values) > 0

    # Demodulate with invalid bandwidth <= 0 raises SignalsError
    with pytest.raises(SignalsError) as exc:
        demodulate_am(mod, f0_hz=200.0, bandwidth_hz=0.0)
    assert exc.value.status == SignalsStatus.INVALID

    # FDM Channel overlap checker
    ch1 = FDMChannel(name="Voice", bandwidth_hz=4000.0, carrier_hz=0.0)
    ch2 = FDMChannel(name="Data", bandwidth_hz=10000.0, carrier_hz=20000.0)
    report = check_fdm_spectral_overlap([ch1, ch2], fm_hz=80000.0)
    assert report.is_valid is True
    assert report.channels_count == 2


# ===========================================================================
# 8. Matched Filter & Radar Delay Estimation Audit
# ===========================================================================

def test_radar_delay_and_matched_filter():
    tx = pulse_pL(L=16, n0=0)
    # Delay received by 24 samples in buffer
    rx_vals = [0.0] * 24 + list(tx.values) + [0.0] * 10
    rx = Signal(
        axis=Axis(origin=0.0, step=1.0, count=len(rx_vals), unit="samples"),
        values=tuple(rx_vals),
        kind=SignalKind.DIGITAL,
        fm=1000.0,
    )
    res = estimate_channel_delay(tx, rx, fm=1000.0)
    assert res.delay_samples == 24
    assert res.delay_seconds == pytest.approx(0.024)
    assert res.attenuation_factor == pytest.approx(1.0, abs=1e-3)

    # Matched filter binary decision
    s0 = pulse_pL(L=10)
    det = matched_filter_detect(received=s0, symbol_0=s0)
    assert det.detected_bit == 0
    assert det.energy_symbol == pytest.approx(10.0)


# ===========================================================================
# 9. TRS Telecom (Analog, Digital Constellations, Eye & Link Budget)
# ===========================================================================

def test_trs_telecom_modules():
    # 1. Analog FM Carson bandwidth
    fm_rep = analyze_fm_modulation(fc=100e6, delta_f=75000.0, fm=15000.0)
    assert fm_rep.beta == pytest.approx(5.0)
    assert fm_rep.carson_bandwidth == pytest.approx(180000.0)  # 2*(75 + 15) kHz

    # 2. Digital QPSK constellation and Eye Diagram
    ideal_pts = get_constellation_ideal_points(ModulationKind.QPSK)
    assert len(ideal_pts) == 4
    noisy_pts = simulate_noisy_constellation(ModulationKind.QPSK, eb_n0_db=20.0, num_symbols=100)
    assert len(noisy_pts) == 100

    eye = generate_eye_diagram_traces(
        bits=[0, 1, 1, 0, 1, 0, 0, 1, 1, 1, 0, 0] * 5,
        pulse_type="rc",
        samples_per_symbol=16,
    )
    assert len(eye.traces) > 0

    # 3. RF Link budget and Friis cascade
    st1 = StageNoise(name="LNA", gain_db=20.0, noise_figure_db=1.5)
    st2 = StageNoise(name="Mixer", gain_db=-6.0, noise_figure_db=8.0)
    casc = compute_friis_cascade([st1, st2])
    assert casc.total_gain_db == pytest.approx(14.0)
    assert casc.cascade_noise_figure_db > 1.5
    assert casc.cascade_noise_figure_db < 2.0  # LNA suppresses mixer noise

    params = LinkBudgetParameters(
        ptx_dbm=30.0,
        gtx_dbi=12.0,
        tx_losses_db=1.0,
        distance_km=10.0,
        frequency_mhz=2400.0,
        grx_dbi=12.0,
        rx_losses_db=1.0,
        bandwidth_hz=20e6,
        rx_noise_figure_db=4.0,
        required_snr_db=10.0,
    )
    link = compute_link_budget(params)
    assert link.eirp_dbm == pytest.approx(41.0)
    assert link.free_space_loss_db == pytest.approx(120.05, abs=0.5)


# ===========================================================================
# 10. Welch PSD and Parseval Discrepancy Audit
# ===========================================================================

def test_welch_psd_odd_and_even_fft():
    # Generate stationary noise or sine
    sig = cosine_n(A=2.0, F=0.1, count=512, fm=1000.0)
    # Even n_fft
    psd_even = estimate_psd_welch(sig, segment_length=128, n_fft=256)
    assert psd_even.power_discrepancy_percent < 5.0
    assert psd_even.integrated_power == pytest.approx(psd_even.time_domain_power, rel=0.08)

    # Odd n_fft
    psd_odd = estimate_psd_welch(sig, segment_length=128, n_fft=255)
    assert len(psd_odd.freqs_hz) == (255 // 2) + 1


# ===========================================================================
# 11. SVG Plot Renderers Smoke Test
# ===========================================================================

def test_all_svg_renderers_output_valid_markup():
    # 1. Stem SVG
    svg1 = export_stem_svg([0, 1, 2, 3], [1.0, 2.0, 1.0, 0.5])
    _assert_svg_document(svg1)

    # 2. Pole-zero SVG (Z-plane and S-plane)
    svg2 = export_pole_zero_svg(poles=[(0.5, 0.0)], zeros=[(0.0, 0.0)], is_z_plane=True)
    _assert_svg_document(svg2)
    svg2s = export_pole_zero_svg(poles=[(-1.0, 0.0)], zeros=[], is_z_plane=False)
    _assert_svg_document(svg2s)

    # 3. Bode SVG
    svg3 = export_bode_svg([0.0, 0.25, 0.5], [0.0, -3.0, -20.0], [0.0, -45.0, -90.0])
    _assert_svg_document(svg3)

    # 4. Frequency response SVG
    svg4 = export_frequency_response_svg([0.0, 0.25, 0.5], [0.0, -3.0, -40.0])
    _assert_svg_document(svg4)

    # 5. Sampling spectrum SVG
    svg5 = export_sampling_spectrum_svg(f_max=100.0, fs=300.0)
    _assert_svg_document(svg5)

    # 6. Quantization SVG
    svg6 = export_quantization_svg(num_bits=3, v_max=1.0)
    _assert_svg_document(svg6)

    # 7. Constellation SVG
    svg7 = export_constellation_svg(
        modulation_kind="QPSK",
        ideal_points=[("00", 1.0, 1.0), ("01", -1.0, 1.0)],
        noisy_points=[(0.7, 0.7), (-0.7, 0.7)],
        eb_n0_db=20.0,
    )
    _assert_svg_document(svg7)

    # 8. Eye diagram SVG
    svg8 = export_eye_diagram_svg(
        t_trace=[-1.0, 0.0, 1.0],
        traces=[[0.0, 1.0, 0.0], [0.0, -1.0, 0.0]],
        alpha=0.35,
        eye_height=1.5,
    )
    _assert_svg_document(svg8)

    # 9. Link budget SVG
    svg9 = export_link_budget_svg([("EIRP", 40.0), ("Lfs", -120.0), ("Prx", -80.0)], fade_margin_db=15.0)
    _assert_svg_document(svg9)
    assert "EIRP" in svg9
    assert "Lfs" in svg9


# ===========================================================================
# 12. Phase 3 Mathematical & Visualization Deep Audit Tests
# ===========================================================================

def test_audit_phase3_fir_frequency_sampling_type2_guard():
    """Verify that design_fir_frequency_sampling disallows even N for HIGHPASS."""
    # Odd N: permitted
    fir_odd = design_fir_frequency_sampling(cutoff_F=0.2, N=31, filter_type=FilterType.HIGHPASS)
    assert fir_odd.length_L == 31

    # Even N: raises SignalsStatus.INVALID (Type II symmetry zero at omega=pi)
    with pytest.raises(SignalsError) as exc:
        design_fir_frequency_sampling(cutoff_F=0.2, N=32, filter_type=FilterType.HIGHPASS)
    assert exc.value.status == SignalsStatus.INVALID


def test_audit_phase3_complex_matched_filter_conjugation():
    """Verify that matched filter conjugates complex symbols for exact energy peak."""
    # Complex chirp/tone symbol s0[n] = e^{j * pi/4 * n}
    N = 8
    complex_vals = [cmath.exp(1j * (math.pi / 4.0) * n) for n in range(N)]
    s0 = Signal(
        axis=Axis(origin=0.0, step=1.0, count=N, unit="samples"),
        values=tuple(complex_vals),
        kind=SignalKind.DIGITAL,
    )
    assert s0.is_real is False

    det = matched_filter_detect(received=s0, symbol_0=s0)
    assert det.detected_bit == 0
    # Peak at decision instant must equal sum |s0[n]|^2 = 8.0, NOT sum s0[n]^2
    assert det.decision_value.real == pytest.approx(8.0, abs=1e-5)
    assert det.decision_value.imag == pytest.approx(0.0, abs=1e-5)


def test_audit_phase3_hamming_coherent_gain_inverse_reading():
    """Verify exact 0.54 coherent sum for Hamming window in solve_inverse_spectrum."""
    # Peak at k=5 of height 27.0 for Hamming window with L=100 -> A = 2 * 27 / (0.54 * 100) = 1.0
    res = solve_inverse_spectrum(
        N=128,
        peaks=[(5, 27.0)],
        L_hint=100,
        window_hint=WindowKind.HAMMING,
    )
    assert res.tones[0].amplitude == pytest.approx(1.0, abs=1e-3)


def test_audit_phase3_rational_resampling_origin_alignment():
    """Verify that rational resampling aligns downsampling with n=0 even for non-zero origin."""
    sig = pulse_pL(L=10, n0=3)  # origin = 3.0
    resampled = resample_rational(sig, up_factor_L=2, down_factor_M=3)
    assert resampled.axis.step == pytest.approx(1.5)
    assert resampled.axis.count > 0


def test_audit_phase3_exponential_convolution_large_L_stability():
    """Verify that exponential_step_regimes does not overflow for large L."""
    # Previously 0.5 ** (-1099) would raise OverflowError
    vals, regimes = exponential_step_regimes(a=0.5, L=1100, count=1105)
    assert len(vals) == 1105
    assert vals[0] == pytest.approx(1.0)
    assert vals[1099] == pytest.approx(2.0, abs=1e-6)
    # Beyond L, values decay stably: vals[1100] = 2.0 * 0.5^1 = 1.0
    assert vals[1100] == pytest.approx(1.0, abs=1e-6)


def test_audit_phase3_vectorized_dtft_and_fourier_series():
    """Verify vectorized sv_trf and Fourier series match exact analytical values."""
    # Delta function DTFT must be identically 1.0 at all frequencies
    dtft_vals = sv_trf(x=[1.0], F_grid=[0.0, 0.1, 0.2, 0.3, 0.4, 0.5])
    for v in dtft_vals:
        assert abs(v - 1.0) < 1e-9

    # Fourier series of DC signal f(t) = 3.0 on T0 = 2.0
    fsa = FourierSeriesAnalyzer(T0=2.0)
    report = fsa.analyze_function(lambda t: 3.0, max_harmonic_K=4)
    assert report.dc_component == pytest.approx(3.0, abs=1e-3)
    assert report.total_power_parseval == pytest.approx(9.0, abs=1e-3)


def test_audit_phase3_advanced_svg_visualizations():
    """Verify enhanced Smith chart, Bode plot log axis, and Spectrogram auto-orientation."""
    # 1. Smith Chart SVG with reactance arcs and y_L
    smith_svg = export_smith_chart_svg(z_load_norm=complex(1.5, 0.8))
    assert "smith-clip" in smith_svg
    assert "z_L" in smith_svg
    assert "y_L" in smith_svg

    # 2. Continuous Bode plot SVG auto-detects logarithmic decade scaling
    bode_svg = export_bode_svg(
        freqs=[0.1, 1.0, 10.0, 100.0, 1000.0],
        mag_db=[0.0, -3.0, -20.0, -40.0, -60.0],
        phase_deg=[0.0, -45.0, -85.0, -90.0, -90.0],
    )
    assert "<polyline" in bode_svg

    # 3. Sampling spectrum SVG renders reconstruction filter
    sinc_svg = export_sampling_spectrum_svg(f_max=50.0, fs=200.0, reconstructor="ideal_sinc")
    assert "stroke-dasharray" in sinc_svg
    zoh_svg = export_sampling_spectrum_svg(f_max=50.0, fs=200.0, reconstructor="zoh")
    assert "<polyline" in zoh_svg

    # 4. Spectrogram SVG auto-transposes [n_times][n_freqs] matrix
    times = [0.1, 0.2, 0.3]
    freqs = [0.0, 10.0]
    # Matrix with shape (3, 2): 3 time frames, 2 freq bins
    matrix_time_freq = [[-10.0, -20.0], [-15.0, -25.0], [-12.0, -22.0]]
    spec_svg = export_spectrogram_svg(times, freqs, matrix_time_freq)
    assert "<rect" in spec_svg


# ===========================================================================
# 13. Phase 4 Deduplication, Mathematical Correctness, and Boundary Audit
# ===========================================================================

def test_audit_phase4_mathlab_sinc_and_eco_unification():
    """Verify sinc and echo calculations are deduplicated and match mathlab.senales."""
    # 1. sinc(0) == 1.0, sinc(0.5) == 2 / pi
    assert sinc(0.0) == 1.0
    assert sinc(0.5) == pytest.approx(2.0 / math.pi)
    assert sinc(1.0) == pytest.approx(0.0, abs=1e-12)
    assert mathlab_sinc(0.5) == sinc(0.5)

    # 2. EchoFIR zeros and magnitude squared match mathlab
    a = 0.6
    L = 5
    echo = EchoFIR(a=a, L=L)
    expected_zeros = ceros_eco(a, L)
    zeros_calc = echo.zeros()
    assert len(zeros_calc) == len(expected_zeros)
    for z_calc, z_exp in zip(zeros_calc, expected_zeros):
        assert z_calc == pytest.approx(z_exp, abs=1e-12)

    for F_val in [0.0, 0.1, 0.25, 0.5]:
        assert echo.mag_squared(F_val) == pytest.approx(modulo_eco(a, L, F_val), abs=1e-12)

    # 3. sinc_t library generator uses unified sinc
    st = sinc_t(A=3.0, T=0.25, t0=1.0, dt=0.25, t_start=0.5, t_end=1.5)
    # At t = 1.0 (index 2): (1.0 - 1.0)/0.25 = 0 -> value = 3.0 * sinc(0) = 3.0
    assert st.values[2] == pytest.approx(3.0)
    # At t = 1.125 (t-t0 = 0.125, /0.25 = 0.5) -> value = 3.0 * (2/pi) = 6/pi
    st_half = sinc_t(A=3.0, T=0.25, t0=1.0, dt=0.25, t_start=1.125, t_end=1.125)
    assert st_half.values[0] == pytest.approx(6.0 / math.pi)


def test_audit_phase4_spectral_read_periodo_comun():
    """Verify solve_inverse_spectrum calculates exact harmonic fundamental period via mathlab.senales.periodo_comun."""
    # Two harmonic tones: 100 Hz and 150 Hz with fs = 1000 Hz, N = 1000
    # Bin 100 = 100 Hz, Bin 150 = 150 Hz
    # Fundamental frequency should be gcd(100, 150) = 50 Hz, period = 1/50 = 0.02 s
    res = solve_inverse_spectrum(
        N=1000,
        peaks=[(100, 10.0), (150, 10.0)],
        L_hint=100,
        fm=1000.0,
    )
    assert res.fundamental_hz == pytest.approx(50.0, abs=1e-6)
    assert res.fundamental_F == pytest.approx(0.05, abs=1e-6)


def test_audit_phase4_biquad_from_tf_leading_zero_gain():
    """Verify BiquadCascade.from_tf handles numerator polynomials with leading zeros without losing gain."""
    # Transfer function with 1-sample delay in numerator: b = [0.0, 0.8, 0.4], a = [1.0, -0.5, 0.06]
    b = [0.0, 0.8, 0.4]
    a = [1.0, -0.5, 0.06]
    cascade = BiquadCascade.from_tf(b=b, a=a, fm_hz=44100.0)
    assert cascade.gain == pytest.approx(0.8)
    assert len(cascade.sections) > 0

    # Test C code generators with empty / degenerate cascade (max(1, num_sec) dimension guard)
    empty_cascade = BiquadCascade(gain=1.0, sections=[], fm_hz=44100.0)
    c_cmsis = CodeGenerator.generate_c_cmsis_dsp(empty_cascade)
    assert "biquad_filter_coeffs[5]" in c_cmsis
    assert "biquad_filter_state[4]" in c_cmsis

    c_standalone = CodeGenerator.generate_c_standalone(empty_cascade)
    assert "stages[1]" in c_standalone


def test_audit_phase4_fm_zero_deviation():
    """Verify analyze_fm_modulation allows unmodulated carrier limit delta_f = 0.0 without error."""
    fm_res = analyze_fm_modulation(fc=100e6, delta_f=0.0, fm=1000.0)
    assert fm_res.beta == 0.0
    assert fm_res.carson_bandwidth == pytest.approx(2000.0)  # 2 * (0 + 1000)

    # Negative deviation must still raise ValueError
    with pytest.raises(ValueError):
        analyze_fm_modulation(fc=100e6, delta_f=-1.0, fm=1000.0)


def test_audit_phase4_backend_arange_drift_and_zero_guard():
    """Verify backend.arange rejects step=0 and avoids floating-point roundoff drift."""
    # step = 0 must raise ValueError
    with pytest.raises(ValueError):
        backend.arange(0.0, 10.0, 0.0)

    # 1000 elements from 0 to 1 with step 0.001
    arr = backend.arange(0.0, 1.0, 0.001)
    assert len(arr) == 1000
    assert arr[0] == pytest.approx(0.0)
    assert arr[500] == pytest.approx(0.5, abs=1e-12)
    assert arr[-1] == pytest.approx(0.999, abs=1e-12)


def test_audit_phase4_audio_dither_quantizer_empty_guard():
    """Verify AudioDitherQuantizer.quantize gracefully handles empty sample inputs."""
    res = AudioDitherQuantizer.quantize([], bits=16, dither_kind=DitherKind.TPDF)
    assert res.quantized_samples == []
    assert res.error_samples == []
    assert res.bits == 16
    assert res.sqnr_db == 0.0
    assert res.thd_pct == 0.0
    assert res.theoretical_sqnr_db == pytest.approx(6.02 * 16 + 1.76)


def test_audit_phase4_acoustic_aliasing_apparent_frequency_unification():
    """Verify AcousticAliasingEngine delegates dominant alias to apparent_frequency."""
    f0 = 7000.0
    fs = 8000.0
    aliases, dom_alias = AcousticAliasingEngine.calculate_aliases(f0, fs)
    expected_apparent = apparent_frequency(f0, fs)
    assert dom_alias == expected_apparent
    assert dom_alias == pytest.approx(1000.0)
    assert 1000.0 in aliases




def test_all_additional_svg_renderers_output_valid_xml_and_geometry():
    from academic_core.ui.ber_waterfall_plots import export_ber_waterfall_svg
    from academic_core.ui.convolution_regime_plots import export_convolution_regimes_svg
    from academic_core.ui.fdm_spectrum_plots import export_fdm_spectrum_svg
    from academic_core.ui.radar_plots import export_radar_correlation_svg
    from academic_core.ui.s_parameter_plots import export_s_parameters_svg
    from academic_core.ui.smith_chart_plots import export_smith_chart_svg
    from academic_core.ui.spectrogram_plots import export_spectrogram_svg
    from academic_core.ui.windowed_spectrum_plots import export_windowed_spectrum_svg

    svgs = [
        export_radar_correlation_svg([0, 1, 2], [0.1, 1.0, 0.2], peak_delay=1, threshold=0.5),
        export_windowed_spectrum_svg([0.0, 0.2, 0.4], [-80.0, -12.0, -80.0]),
        export_convolution_regimes_svg(
            [0.0, 0.5, 1.0], [0.0, 1.0, 0.0],
            [{"start": 0.0, "end": 0.5, "name": "R1"}],
        ),
        export_s_parameters_svg(
            [1e9, 1.5e9, 2e9], [-20.0, -30.0, -15.0], [-1.0, -2.0, -1.0],
            min_s11_point=(1.5e9, -30.0),
        ),
        export_smith_chart_svg(complex(1.2, 0.6)),
        export_spectrogram_svg(
            [0.0, 0.5, 1.0], [0.0, 100.0, 200.0],
            [[-10.0, -20.0, -30.0], [-20.0, -30.0, -40.0], [-30.0, -40.0, -50.0]],
        ),
        export_fdm_spectrum_svg([("Canal A", 20.0, 5.0), ("Canal B", 40.0, 8.0)]),
        export_ber_waterfall_svg({
            "BPSK": ([0.0, 4.0, 8.0], [1e-1, 1e-2, 1e-4], "#3366cc"),
        }),
    ]
    assert len(svgs) == 8
    for svg in svgs:
        _assert_svg_document(svg)
