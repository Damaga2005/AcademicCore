# SPDX-License-Identifier: MIT
"""Signals and Systems Laboratory Application Service.

Coordinates use cases for signal analysis, LTI system verification,
generalized convolution (linear, circular, regimes), inverse spectral reading,
digital filter synthesis (FIR Parks-McClellan, IIR Bilinear), FDM modulation,
and matched filter / radar echo estimation.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple, Union

from academic_core.domain.engineering.signals.conv import (
    apparent_frequency,
    f_to_F,
    fold_frequency,
    linear_conv_bounds,
)
from academic_core.domain.engineering.signals.calculators import (
    DACorrectionInfo,
    DecibelReport,
    FilterTolerances,
    SpectralResolutionInfo,
    alpha_to_delta,
    da_reconstruction_compensation,
    db_calculator,
    db_to_ratio,
    delta_to_alpha,
    effective_impulse_duration,
    spectral_resolution_calculator,
)
from academic_core.domain.engineering.signals.conv_view import (
    CircularConvResult,
    DiscreteConvResult,
    circular_convolve_discrete,
    exponential_step_regimes,
    linear_convolve_discrete,
)
from academic_core.domain.engineering.signals.dtmf import (
    DTMFDetectionResult,
    detect_dtmf_key,
    generate_dtmf_tone,
)
from academic_core.domain.engineering.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.engineering.signals.fir_design import (
    FIRDesignResult,
    FIRLinearPhaseReport,
    FIRLinearPhaseType,
    classify_fir_linear_phase,
    design_fir_frequency_sampling,
    design_fir_window,
    estimate_firpm_order,
)
from academic_core.domain.engineering.signals.iir_design import (
    IIRDesignResult,
    IIRFamily,
    design_butterworth_iir,
    estimate_butterworth_order,
    estimate_cauer_order,
    estimate_chebyshev1_order,
)
from academic_core.domain.engineering.signals.lti import (
    EchoFIR,
    ReverberatorIIR,
    SystemPropertiesReport,
    make_inverse_canceler,
    verify_discrete_system_properties,
)
from academic_core.domain.engineering.signals.matched import (
    DelayEstimationResult,
    MatchedFilterDecision,
    estimate_channel_delay,
    matched_filter_detect,
)
from academic_core.domain.engineering.signals.model import Axis, Signal, SignalKind
from academic_core.domain.engineering.signals.modulation import (
    FDMChannel,
    FDMReport,
    check_fdm_spectral_overlap,
    demodulate_am,
    modulate_am,
)
from academic_core.domain.engineering.signals.multirate import (
    MultirateReport,
    downsample,
    resample_rational,
    upsample,
)
from academic_core.domain.engineering.signals.quantize import (
    QuantizationResult,
    uniform_quantize,
)
from academic_core.domain.engineering.signals.sampling import (
    ReconstructorKind,
    SamplingVerdict,
    evaluate_sampling_nyquist,
    reconstruct_continuous,
)
from academic_core.domain.engineering.signals.spectral_read import (
    InverseReadingResult,
    ToneReading,
    solve_inverse_spectrum,
)
from academic_core.domain.engineering.signals.spectrum import SpectrumResult, compute_spectrum
from academic_core.domain.engineering.signals.stft import (
    STFTResult,
    SpectrogramData,
    compute_spectrogram,
    compute_stft,
)
from academic_core.domain.engineering.signals.template import FilterTemplate, FilterType
from academic_core.domain.engineering.signals.transfer_function import (
    BodePlotData,
    FourierSeriesAnalyzer,
    FourierSeriesReport,
    PoleZeroPlotData,
    ResidueZResult,
    TransferFunctionS,
    TransferFunctionZ,
    residuez,
)
from academic_core.domain.engineering.signals.welch import (
    WelchPSDResult,
    estimate_psd_welch,
)
from academic_core.domain.engineering.signals.windows import WindowKind
from academic_core.domain.engineering.signals.trs_analog import (
    AMReport,
    FMReport,
    analyze_am_modulation,
    analyze_fm_modulation,
)
from academic_core.domain.engineering.signals.trs_noise_link import (
    FriisCascadeReport,
    LinkBudgetParameters,
    LinkBudgetReport,
    StageNoise,
    compute_free_space_path_loss,
    compute_friis_cascade,
    compute_link_budget,
)
from academic_core.domain.engineering.signals.trs_digital import (
    ConstellationPoint,
    EyeDiagramData,
    LineCodeType,
    ModulationKind,
    compute_ber,
    compute_ber_curve,
    compute_line_code_psd,
    generate_eye_diagram_traces,
    generate_line_code_waveform,
    get_constellation_ideal_points,
    simulate_noisy_constellation,
)
from academic_core.domain.engineering.signals.rf_lines import (
    DoubleStubReport,
    SMatrix,
    SParameterSweep,
    SingleStubReport,
    StubSolution,
    calculate_propagation_constant,
    calculate_return_loss_db,
    calculate_vswr,
    calculate_wavelength,
    cascade_s_matrices,
    export_touchstone_s2p,
    input_impedance_line,
    load_reflection_coefficient,
    parse_touchstone_s2p,
    reflection_at_distance,
    simulate_stub_matched_network,
    solve_double_stub_matching,
    solve_single_stub_matching,
)
from academic_core.logging_config import get_logger

logger = get_logger("academic_core.application.signals")


@dataclass(frozen=True)
class SignalAnalysisReport:
    """Comprehensive properties of an analyzed signal."""
    name: str
    kind: str
    length: int
    origin: float
    step: float
    energy: float
    average_power: float
    rms: float
    mean: float
    is_even: bool
    is_odd: bool
    peak_value: float


@dataclass(frozen=True)
class RadarEchoReport:
    """Channel delay and physical target range."""
    sample_delay: int
    time_delay_seconds: float
    distance_meters: float
    correlation_peak: float


class SignalsService:
    """Application facade for Signals & Systems laboratory calculations."""

    @staticmethod
    def analyze_signal(sig: Signal) -> SignalAnalysisReport:
        """Analyze energy, power, mean, RMS, and symmetries of any signal."""
        peak = max(abs(float(v)) for v in sig.values) if sig.values else 0.0
        m = sig.mean()
        mean_val = float(m.real if isinstance(m, complex) else m)
        return SignalAnalysisReport(
            name=sig.name,
            kind=sig.kind.value,
            length=len(sig.values),
            origin=sig.axis.origin,
            step=sig.axis.step,
            energy=sig.energy(),
            average_power=sig.power(),
            rms=sig.rms(),
            mean=mean_val,
            is_even=sig.is_even(),
            is_odd=sig.is_odd(),
            peak_value=peak,
        )

    @staticmethod
    def convolve_discrete(
        x: Signal,
        h: Signal,
        mode: str = "linear",
        circular_N: Optional[int] = None,
    ) -> Any:
        """Execute linear or circular convolution with support bounds."""
        if mode == "linear":
            return linear_convolve_discrete(x, h)
        elif mode == "circular":
            if circular_N is None:
                circular_N = max(len(x.values), len(h.values))
            return circular_convolve_discrete(list(x.values), list(h.values), N=circular_N)
        else:
            raise SignalsError(SignalsStatus.INVALID, f"Unknown convolution mode: {mode}")

    @staticmethod
    def linear_convolve(x: Signal, h: Signal) -> DiscreteConvResult:
        """Perform discrete linear convolution with exact support and regime tracking."""
        return linear_convolve_discrete(x, h)

    @staticmethod
    def circular_convolve(
        x: Union[Signal, Sequence[Union[float, complex]]],
        h: Union[Signal, Sequence[Union[float, complex]]],
        N: Optional[int] = None,
    ) -> CircularConvResult:
        """Compute N-point circular convolution of two signals or sequences."""
        x_vals = list(x.values) if isinstance(x, Signal) else list(x)
        h_vals = list(h.values) if isinstance(h, Signal) else list(h)
        circ_N = N if N is not None else max(len(x_vals), len(h_vals))
        return circular_convolve_discrete(x_vals, h_vals, N=circ_N)

    @staticmethod
    def solve_exponential_step_regimes(a: float, L: int, count: int = 40):
        """Analytical transient/permanent decomposition for (a^n u[n]) * p_L[n]."""
        return exponential_step_regimes(a=a, L=L, count=count)

    @staticmethod
    def evaluate_regimes(arg1: Union[int, float], arg2: Union[int, float], count: int = 40):
        """Analytical transient/permanent decomposition for (a^n u[n]) * p_L[n]."""
        if isinstance(arg1, int) and arg1 > 1 and abs(arg2) < 1.0:
            L, a = arg1, float(arg2)
        else:
            a, L = float(arg1), int(arg2)
        return exponential_step_regimes(a=a, L=L, count=count)

    @staticmethod
    def verify_system(
        system_fn: Callable[[List[float]], List[float]],
        test_length: int = 40,
    ) -> SystemPropertiesReport:
        """Empirically verify or refute Linearity, Time-Invariance, Causality, Stability, Memory."""
        return verify_discrete_system_properties(system_fn, test_len=test_length)

    @staticmethod
    def compute_spectrum(
        sig: Signal,
        N: Optional[int] = None,
        window: Optional[WindowKind] = None,
        zero_padding: int = 1,
        shift_zero_to_center: bool = False,
    ) -> SpectrumResult:
        """Compute vectorized DTFT/DFT spectrum with peak detection."""
        return compute_spectrum(
            sig,
            N=N,
            window=window,
            zero_padding=zero_padding,
            shift_zero_to_center=shift_zero_to_center,
        )

    @staticmethod
    def solve_inverse_spectrum(
        N: int,
        peaks: List[Tuple[int, float]],
        nulls: Optional[List[int]] = None,
        sidelobes: Optional[List[Tuple[int, float]]] = None,
        fm: Optional[float] = None,
        window_hint: Optional[WindowKind] = None,
        L_hint: Optional[int] = None,
    ) -> InverseReadingResult:
        """Inverse spectral reading to recover window family, length, and signal components."""
        return solve_inverse_spectrum(
            N=N,
            peaks=peaks,
            nulls=nulls,
            sidelobes=sidelobes,
            fm=fm,
            window_hint=window_hint,
            L_hint=L_hint,
        )

    @staticmethod
    def estimate_filter_orders(template: FilterTemplate) -> Dict[str, Any]:
        """Estimate minimum orders for FIR (Parks-McClellan) and IIR (Butterworth, Chebyshev, Cauer)."""
        fir_M, fir_L = estimate_firpm_order(template)
        butt_M = estimate_butterworth_order(template)
        cheb_M = estimate_chebyshev1_order(template)
        cauer_M = estimate_cauer_order(template)
        return {
            "fir_pm_order": fir_M,
            "fir_pm_length": fir_L,
            "butterworth_order": butt_M,
            "chebyshev1_order": cheb_M,
            "cauer_order": cauer_M,
        }

    @staticmethod
    def estimate_firpm_order(template: FilterTemplate) -> Tuple[int, int]:
        """Estimate minimum order M and length L for FIR filter using Parks-McClellan (Bellanger/Herrmann)."""
        return estimate_firpm_order(template)

    @staticmethod
    def design_fir(template: FilterTemplate, window_kind: WindowKind = WindowKind.HAMMING) -> FIRDesignResult:
        """Design FIR filter using window method."""
        return design_fir_window(template, window_kind=window_kind)

    @staticmethod
    def design_fir_window(
        cutoff_F: float | FilterTemplate,
        L: Optional[int | WindowKind] = None,
        window_kind: WindowKind = WindowKind.HAMMING,
        filter_type: FilterType = FilterType.LOWPASS,
        beta: float = 5.0,
    ) -> FIRDesignResult:
        """Design FIR filter using the window method."""
        return design_fir_window(
            cutoff_F=cutoff_F,
            L=L,
            window_kind=window_kind,
            filter_type=filter_type,
            beta=beta,
        )

    @staticmethod
    def design_fir_frequency_sampling(
        cutoff_F: float,
        N: int,
        filter_type: FilterType = FilterType.LOWPASS,
    ) -> FIRDesignResult:
        """Design FIR filter by sampling ideal frequency response."""
        return design_fir_frequency_sampling(cutoff_F=cutoff_F, N=N, filter_type=filter_type)

    @staticmethod
    def design_iir_butterworth(template: FilterTemplate) -> IIRDesignResult:
        """Design analog prototype and apply bilinear transform to generate discrete IIR filter."""
        return design_butterworth_iir(template)

    @staticmethod
    def design_butterworth(template: FilterTemplate) -> IIRDesignResult:
        """Design digital Butterworth IIR filter with Bilinear Transform and SOS decomposition."""
        return design_butterworth_iir(template)

    @staticmethod
    def estimate_iir_order(template: FilterTemplate, family: str = "butterworth") -> int:
        """Estimate minimum required order for IIR filter family."""
        fam = family.lower()
        if fam.startswith("butt"):
            return estimate_butterworth_order(template)
        elif fam.startswith("cheb"):
            return estimate_chebyshev1_order(template)
        elif fam.startswith("cauer") or fam.startswith("ellip"):
            return estimate_cauer_order(template)
        return estimate_butterworth_order(template)

    @staticmethod
    def verify_fdm(channels: List[FDMChannel], fm_hz: float) -> FDMReport:
        """Verify frequency division multiplexing bandwidth allocation."""
        return check_fdm_spectral_overlap(channels=channels, fm_hz=fm_hz)

    @staticmethod
    def check_fdm_overlap(channels: List[FDMChannel], fm_hz: float) -> FDMReport:
        """Verify frequency division multiplexing bandwidth allocation and guard bands."""
        return check_fdm_spectral_overlap(channels=channels, fm_hz=fm_hz)

    @staticmethod
    def check_sampling(f_max: float, fm: float) -> SamplingVerdict:
        """Evaluate Nyquist criterion and compute fold frequency."""
        return evaluate_sampling_nyquist([f_max], fm_hz=fm)

    @staticmethod
    def evaluate_sampling(frequencies: Union[float, Sequence[float]], fm: float) -> SamplingVerdict:
        """Evaluate Nyquist sampling criterion and aliasing for given frequencies."""
        freq_list = [frequencies] if isinstance(frequencies, (int, float)) else list(frequencies)
        return evaluate_sampling_nyquist(freq_list, fm_hz=fm)

    @staticmethod
    def reconstruct(
        digital_sig: Signal,
        reconstructor: ReconstructorKind = ReconstructorKind.IDEAL_SINC,
        dt_fine: float = 0.0001,
        t_start: Optional[float] = None,
        t_end: Optional[float] = None,
    ) -> Signal:
        """Reconstruct continuous analog model from discrete samples."""
        return reconstruct_continuous(
            discrete_signal=digital_sig,
            reconstructor=reconstructor,
            dt_fine=dt_fine,
            t_start=t_start,
            t_end=t_end,
        )

    @staticmethod
    def matched_filter_detect(
        received: Signal,
        pulse: Optional[Signal] = None,
        symbol_0: Optional[Signal] = None,
        symbol_1: Optional[Signal] = None,
        decision_sample: Optional[int] = None,
        threshold: Optional[float] = None,
    ) -> MatchedFilterDecision:
        """Apply matched filter and decide detection."""
        target_symbol = pulse if pulse is not None else symbol_0
        if target_symbol is None:
            raise SignalsError(SignalsStatus.INVALID, "Must provide target pulse or symbol_0")
        return matched_filter_detect(
            received=received,
            symbol_0=target_symbol,
            symbol_1=symbol_1,
            decision_sample=decision_sample,
        )

    @staticmethod
    def estimate_channel_delay(
        transmitted: Signal,
        received: Signal,
        fm: Optional[float] = None,
        dft_N: Optional[int] = None,
        threshold: Optional[float] = None,
    ) -> DelayEstimationResult:
        """Estimate propagation delay via cross-correlation peak."""
        return estimate_channel_delay(transmitted=transmitted, received=received, fm=fm, dft_N=dft_N)

    @staticmethod
    def modulate_am(signal: Signal, f0_hz: float) -> Signal:
        """Modulate signal onto carrier frequency f0_hz."""
        return modulate_am(signal=signal, f0_hz=f0_hz)

    @staticmethod
    def demodulate_am(
        signal: Signal,
        f0_hz: float,
        cutoff_hz: Optional[float] = None,
        bandwidth_hz: Optional[float] = None,
    ) -> Signal:
        """Synchronously demodulate AM signal with coherent carrier and low-pass filtering."""
        bw = cutoff_hz if cutoff_hz is not None else (bandwidth_hz if bandwidth_hz is not None else f0_hz / 2.0)
        return demodulate_am(modulated=signal, f0_hz=f0_hz, bandwidth_hz=bw)

    @staticmethod
    def estimate_radar(
        transmitted: Signal,
        received: Signal,
        c_speed: float = 3.0e8,
    ) -> RadarEchoReport:
        """Estimate propagation delay and target distance via cross-correlation peak."""
        delay_res = estimate_channel_delay(transmitted, received)
        sample_delay = delay_res.delay_samples
        dt = transmitted.axis.step
        time_delay = sample_delay * dt
        # Radar round-trip distance: d = c * (time / 2)
        distance = (c_speed * time_delay) / 2.0
        return RadarEchoReport(
            sample_delay=sample_delay,
            time_delay_seconds=time_delay,
            distance_meters=distance,
            correlation_peak=delay_res.peak_correlation,
        )

    @staticmethod
    def analyze_transfer_function_z(
        b: Sequence[Union[float, complex]],
        a: Sequence[Union[float, complex]] = (1.0,),
        fm_hz: Optional[float] = None,
        num_bode_points: int = 512,
    ) -> Dict[str, Any]:
        """Comprehensive analysis of discrete LTI transfer function H(z) = B(z)/A(z)."""
        tf = TransferFunctionZ(b=b, a=a, fm_hz=fm_hz)
        return {
            "poles": tf.poles(),
            "zeros": tf.zeros(),
            "is_stable": tf.is_stable,
            "roc_infimum": tf.roc_infimum,
            "order_M": tf.order_M,
            "order_N": tf.order_N,
            "bode": tf.frequency_response(num_points=num_bode_points),
            "pole_zero_plot": tf.pole_zero_plot_data(),
            "impulse_response_32": tf.impulse_response(length=32),
            "step_response_32": tf.step_response(length=32),
        }

    @staticmethod
    def analyze_transfer_function_s(
        num: Sequence[Union[float, complex]],
        den: Sequence[Union[float, complex]] = (1.0,),
        omega_min: float = 0.1,
        omega_max: float = 1000.0,
    ) -> Dict[str, Any]:
        """Comprehensive analysis of continuous LTI transfer function H(s) = N(s)/D(s)."""
        tf = TransferFunctionS(num=num, den=den)
        return {
            "poles": tf.poles(),
            "zeros": tf.zeros(),
            "is_stable": tf.is_stable,
            "bode": tf.frequency_response(omega_min=omega_min, omega_max=omega_max),
        }

    @staticmethod
    def analyze_fourier_series(
        func: Callable[[float], float],
        T0: float,
        max_harmonic: int = 10,
    ) -> FourierSeriesReport:
        """Decompose periodic continuous function into Fourier series harmonics."""
        analyzer = FourierSeriesAnalyzer(T0=T0)
        return analyzer.analyze_function(func=func, max_harmonic_K=max_harmonic)

    @staticmethod
    def downsample(signal: Signal, factor_M: int, anti_alias: bool = True) -> Signal:
        """Downsample signal with optional lowpass anti-aliasing filter."""
        return downsample(signal=signal, factor_M=factor_M, anti_alias=anti_alias)

    @staticmethod
    def upsample(signal: Signal, factor_L: int, anti_image: bool = True) -> Signal:
        """Upsample signal with zero-insertion and anti-imaging interpolation filter."""
        return upsample(signal=signal, factor_L=factor_L, anti_image=anti_image)

    @staticmethod
    def resample_rational(signal: Signal, up_factor_L: int, down_factor_M: int) -> Signal:
        """Convert sample rate by rational ratio L / M."""
        return resample_rational(signal=signal, up_factor_L=up_factor_L, down_factor_M=down_factor_M)

    @staticmethod
    def quantize(
        signal: Signal,
        num_bits: int,
        v_min: float = -1.0,
        v_max: float = 1.0,
        mid_tread: bool = True,
    ) -> QuantizationResult:
        """Apply uniform quantization and compute SQNR / noise power."""
        return uniform_quantize(
            signal=signal,
            num_bits=num_bits,
            v_min=v_min,
            v_max=v_max,
            mid_tread=mid_tread,
        )

    @staticmethod
    def compute_stft(
        signal: Signal,
        window_length: int = 64,
        hop_size: int = 16,
        n_fft: Optional[int] = None,
        window_kind: WindowKind = WindowKind.HANN,
    ) -> STFTResult:
        """Compute Short-Time Fourier Transform 2D matrix."""
        return compute_stft(
            signal=signal,
            window_length=window_length,
            hop_size=hop_size,
            n_fft=n_fft,
            window_kind=window_kind,
        )

    @staticmethod
    def compute_spectrogram(
        signal: Signal,
        window_length: int = 64,
        hop_size: int = 16,
        n_fft: Optional[int] = None,
        window_kind: WindowKind = WindowKind.HANN,
    ) -> SpectrogramData:
        """Compute 2D spectrogram in decibels (dB)."""
        return compute_spectrogram(
            signal=signal,
            window_length=window_length,
            hop_size=hop_size,
            n_fft=n_fft,
            window_kind=window_kind,
        )

    @staticmethod
    def classify_fir_phase(h: Sequence[float]) -> FIRLinearPhaseReport:
        """Classify linear phase FIR filter (Type I, II, III, IV) and check suitability."""
        return classify_fir_linear_phase(h=h)

    @staticmethod
    def residuez(
        b: Sequence[Union[float, complex]],
        a: Sequence[Union[float, complex]],
    ) -> ResidueZResult:
        """Compute partial fraction expansion residues and closed-form h[n] formula."""
        return residuez(b=b, a=a)

    @staticmethod
    def generate_dtmf(
        key: str,
        duration_s: float = 0.05,
        fm: float = 8000.0,
        amplitude: float = 1.0,
    ) -> Signal:
        """Generate dual-tone multi-frequency (DTMF) keypad signal."""
        return generate_dtmf_tone(key=key, duration_s=duration_s, fm=fm, amplitude=amplitude)

    @staticmethod
    def detect_dtmf(
        signal: Signal,
        window_kind: WindowKind = WindowKind.HAMMING,
    ) -> DTMFDetectionResult:
        """Detect DTMF symbol from audio signal using Goertzel tone detector."""
        return detect_dtmf_key(signal=signal, window_kind=window_kind)

    @staticmethod
    def estimate_psd_welch(
        signal: Signal,
        segment_length: int = 128,
        overlap_fraction: float = 0.5,
        window_kind: WindowKind = WindowKind.HANN,
        n_fft: Optional[int] = None,
    ) -> WelchPSDResult:
        """Compute Welch averaged periodogram power spectral density."""
        return estimate_psd_welch(
            signal=signal,
            segment_length=segment_length,
            overlap_fraction=overlap_fraction,
            window_kind=window_kind,
            n_fft=n_fft,
        )

    @staticmethod
    def calculate_db(ratio: float) -> DecibelReport:
        """Convert linear ratio to amplitude and power decibels."""
        return db_calculator(ratio=ratio)

    @staticmethod
    def spectral_resolution(
        L: int,
        fm_hz: float,
        window_kind: WindowKind = WindowKind.HAMMING,
    ) -> SpectralResolutionInfo:
        """Calculate main lobe width and tone resolution for given window."""
        return spectral_resolution_calculator(L=L, fm_hz=fm_hz, window_kind=window_kind)

    @staticmethod
    def filter_tolerances(alpha_p_db: float, alpha_a_db: float) -> FilterTolerances:
        """Convert alpha_p and alpha_a (dB) to linear delta_p and delta_a."""
        return alpha_to_delta(alpha_p_db=alpha_p_db, alpha_a_db=alpha_a_db)

    @staticmethod
    def da_aperture_compensation(
        f_hz: float,
        fm_hz: float,
        reconstructor: ReconstructorKind = ReconstructorKind.ZERO_ORDER_HOLD,
    ) -> DACorrectionInfo:
        """Calculate D/A sinc roll-off and required equalizer compensation gain."""
        return da_reconstruction_compensation(f_hz=f_hz, fm_hz=fm_hz, reconstructor=reconstructor)

    @staticmethod
    def effective_duration(tau_seconds: float, attenuation_ratio: float = 100.0) -> float:
        """Calculate effective impulse response duration t_eff = tau * ln(ratio)."""
        return effective_impulse_duration(tau_seconds=tau_seconds, attenuation_ratio=attenuation_ratio)

    # -----------------------------------------------------------------------
    # TRS: Transmissió de Senyals Facade Methods
    # -----------------------------------------------------------------------

    @staticmethod
    def trs_analyze_am(
        ac: float,
        m: float,
        fm: float,
        fc: float,
        pm: float = 0.5,
    ) -> AMReport:
        """Analyze AM (DSB-LC / DSB-SC) modulation, power efficiency, and diagonal clipping."""
        return analyze_am_modulation(ac=ac, m=m, fm=fm, fc=fc, pm=pm)

    @staticmethod
    def trs_analyze_fm(
        fc: float,
        delta_f: float,
        fm: float,
        deemphasis_tau: float = 50e-6,
    ) -> FMReport:
        """Analyze FM modulation, Carson bandwidth, Bessel powers, and de-emphasis gain."""
        return analyze_fm_modulation(fc=fc, delta_f=delta_f, fm=fm, deemphasis_tau=deemphasis_tau)

    @staticmethod
    def trs_friis_cascade(
        stages: Sequence[StageNoise],
        t0: float = 290.0,
    ) -> FriisCascadeReport:
        """Compute Friis cascade noise factor, noise figure, and equivalent temperature."""
        return compute_friis_cascade(stages=stages, t0=t0)

    @staticmethod
    def trs_link_budget(params: LinkBudgetParameters) -> LinkBudgetReport:
        """Compute complete radio link budget with free-space path loss and fade margin."""
        return compute_link_budget(params=params)

    @staticmethod
    def trs_line_code(
        bits: Sequence[int],
        code: LineCodeType = LineCodeType.NRZ_POLAR,
        samples_per_bit: int = 16,
        amplitude: float = 1.0,
    ) -> Tuple[List[float], List[float]]:
        """Generate discrete-time waveform for baseband line code."""
        return generate_line_code_waveform(bits=bits, code=code, samples_per_bit=samples_per_bit, amplitude=amplitude)

    @staticmethod
    def trs_line_code_psd(
        code: LineCodeType,
        f_vals: Sequence[float],
        rb: float = 1000.0,
        amplitude: float = 1.0,
    ) -> List[float]:
        """Compute analytical Power Spectral Density for line code."""
        return compute_line_code_psd(code=code, f_vals=f_vals, rb=rb, amplitude=amplitude)

    @staticmethod
    def trs_eye_diagram(
        bits: Optional[Sequence[int]] = None,
        t_sym: float = 1.0,
        alpha: float = 0.35,
        samples_per_symbol: int = 32,
        num_traces: int = 36,
        pulse_type: str = "rc",
    ) -> EyeDiagramData:
        """Generate folded eye diagram traces, opening height, and jitter margin."""
        return generate_eye_diagram_traces(
            bits=bits,
            t_sym=t_sym,
            alpha=alpha,
            samples_per_symbol=samples_per_symbol,
            num_traces=num_traces,
            pulse_type=pulse_type,
        )

    @staticmethod
    def trs_constellation_ideal(kind: ModulationKind) -> List[ConstellationPoint]:
        """Get ideal normalized constellation points with Gray mapping."""
        return get_constellation_ideal_points(kind=kind)

    @staticmethod
    def trs_simulate_constellation(
        kind: ModulationKind,
        eb_n0_db: float,
        num_symbols: int = 500,
        phase_jitter_deg: float = 0.0,
        seed: Optional[int] = 42,
    ) -> List[Tuple[float, float]]:
        """Simulate noisy received I/Q constellation cloud through AWGN channel."""
        return simulate_noisy_constellation(
            kind=kind,
            eb_n0_db=eb_n0_db,
            num_symbols=num_symbols,
            phase_jitter_deg=phase_jitter_deg,
            seed=seed,
        )

    @staticmethod
    def trs_ber(kind: ModulationKind, eb_n0_db: float) -> float:
        """Calculate analytical Bit Error Rate (BER) for modulation."""
        return compute_ber(kind=kind, eb_n0_db=eb_n0_db)

    @staticmethod
    def trs_ber_curve(kind: ModulationKind, eb_n0_range_db: Sequence[float]) -> List[float]:
        """Calculate complete BER waterfall curve over range of Eb/N0."""
        return compute_ber_curve(kind=kind, eb_n0_range_db=eb_n0_range_db)

    # -----------------------------------------------------------------------
    # RF, Transmission Lines, Stub Matching & S-Parameters (.s2p)
    # -----------------------------------------------------------------------

    @staticmethod
    def trs_rf_wavelength(f_hz: float, vp: float = 299792458.0) -> float:
        """Calculate wavelength lambda = vp / f (meters)."""
        return calculate_wavelength(f_hz=f_hz, vp=vp)

    @staticmethod
    def trs_rf_reflection(z_load: complex, z0: float = 50.0) -> Tuple[complex, float, float]:
        """Calculate load reflection coefficient Gamma, VSWR, and Return Loss (dB)."""
        gamma = load_reflection_coefficient(z_load=z_load, z0=z0)
        vswr_val = calculate_vswr(gamma)
        rl_db = calculate_return_loss_db(gamma)
        return gamma, vswr_val, rl_db

    @staticmethod
    def trs_rf_input_impedance(
        z_load: complex,
        z0: float,
        f_hz: float,
        distance_m: float,
        vp: float = 299792458.0,
        alpha_db_m: float = 0.0,
    ) -> complex:
        """Calculate input impedance of transmission line section."""
        gamma_prop = calculate_propagation_constant(f_hz=f_hz, vp=vp, alpha_db_m=alpha_db_m)
        return input_impedance_line(z_load=z_load, z0=z0, gamma_prop=gamma_prop, distance_m=distance_m)

    @staticmethod
    def trs_rf_single_stub(
        z_load: complex,
        z0: float = 50.0,
        f_hz: float = 1e9,
        vp: float = 299792458.0,
        topology: str = "shunt",
        stub_type: str = "short",
    ) -> SingleStubReport:
        """Solve single-stub impedance matching network."""
        return solve_single_stub_matching(
            z_load=z_load,
            z0=z0,
            f_hz=f_hz,
            vp=vp,
            topology=topology,
            stub_type=stub_type,
        )

    @staticmethod
    def trs_rf_double_stub(
        z_load: complex,
        z0: float = 50.0,
        f_hz: float = 1e9,
        vp: float = 299792458.0,
        spacing_lambda: float = 0.375,
        stub_type: str = "short",
    ) -> DoubleStubReport:
        """Solve double-stub impedance matching network."""
        return solve_double_stub_matching(
            z_load=z_load,
            z0=z0,
            f_hz=f_hz,
            vp=vp,
            spacing_lambda=spacing_lambda,
            stub_type=stub_type,
        )

    @staticmethod
    def trs_rf_simulate_stub_network(
        f_start_hz: float,
        f_stop_hz: float,
        n_points: int,
        z_load: complex,
        z0: float,
        vp: float,
        solution: StubSolution,
        topology: str = "shunt",
        stub_type: str = "short",
    ) -> SParameterSweep:
        """Simulate broadband S-parameters for stub matched network."""
        return simulate_stub_matched_network(
            f_start_hz=f_start_hz,
            f_stop_hz=f_stop_hz,
            n_points=n_points,
            z_load=z_load,
            z0=z0,
            vp=vp,
            solution=solution,
            topology=topology,
            stub_type=stub_type,
        )

    @staticmethod
    def trs_rf_parse_s2p(content: str) -> SParameterSweep:
        """Parse Touchstone v1.1 2-port (.s2p) file."""
        return parse_touchstone_s2p(content=content)

    @staticmethod
    def trs_rf_export_s2p(
        sweep: SParameterSweep,
        freq_unit: str = "GHZ",
        format_type: str = "DB",
        r_ref: float = 50.0,
        comment_header: str = "",
    ) -> str:
        """Export SParameterSweep to Touchstone v1.1 2-port (.s2p) format."""
        return export_touchstone_s2p(
            sweep=sweep,
            freq_unit=freq_unit,
            format_type=format_type,
            r_ref=r_ref,
            comment_header=comment_header,
        )



