# SPDX-License-Identifier: MIT
"""Signals and Systems Laboratory Application Service.

Coordinates use cases for signal analysis, LTI system verification,
generalized convolution (linear, circular, regimes), inverse spectral reading,
digital filter synthesis (FIR Parks-McClellan, IIR Bilinear), FDM modulation,
and matched filter / radar echo estimation.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple, Union

from academic_core.domain.signals.calculators import (
    DACorrectionInfo,
    DecibelReport,
    FilterTolerances,
    SpectralResolutionInfo,
    alpha_to_delta,
    da_reconstruction_compensation,
    db_calculator,
    effective_impulse_duration,
    spectral_resolution_calculator,
)
from academic_core.domain.signals.conv_view import (
    continuous_convolution_rect_pulses,
)
from academic_core.domain.signals.conv_view import (
    CircularConvResult,
    DiscreteConvResult,
    circular_convolve_discrete,
    exponential_step_regimes,
    linear_convolve_discrete,
)
from academic_core.domain.signals.dtmf import (
    DTMFDetectionResult,
    detect_dtmf_key,
    generate_dtmf_tone,
)
from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.fir_design import (
    FIRDesignResult,
    FIRLinearPhaseReport,
    classify_fir_linear_phase,
    design_fir_frequency_sampling,
    design_fir_window,
    estimate_firpm_order,
)
from academic_core.domain.signals.iir_design import (
    IIRDesignResult,
    IIRFamily,
    design_butterworth_iir,
    estimate_butterworth_order,
    estimate_cauer_order,
    estimate_chebyshev1_order,
)
from academic_core.domain.signals.lti import (
    SystemPropertiesReport,
    analyze_system_properties_from_tf,
    verify_discrete_system_properties,
)
from academic_core.domain.signals.matched import (
    DelayEstimationResult,
    MatchedFilterDecision,
    estimate_channel_delay,
    matched_filter_detect,
)
from academic_core.domain.signals.model import Signal
from academic_core.domain.signals.modulation import (
    FDMChannel,
    FDMReport,
    check_fdm_spectral_overlap,
    demodulate_am,
    modulate_am,
    tdm_demultiplex,
    tdm_multiplex,
)
from academic_core.domain.signals.multirate import (
    downsample,
    resample_rational,
    upsample,
)
from academic_core.domain.signals.quantize import (
    QuantizationResult,
    uniform_quantize,
)
from academic_core.domain.signals.sampling import (
    ReconstructorKind,
    SamplingVerdict,
    evaluate_sampling_nyquist,
    reconstruct_continuous,
)
from academic_core.domain.signals.spectral_read import (
    InverseReadingResult,
    infer_echo_parameters,
    solve_inverse_spectrum,
)
from academic_core.domain.signals.spectrum import SpectrumResult, compute_spectrum
from academic_core.domain.signals.stft import (
    STFTResult,
    SpectrogramData,
    compute_spectrogram,
    compute_stft,
)
from academic_core.domain.signals.template import FilterTemplate, FilterType
from academic_core.domain.signals.transfer_function import (
    FourierSeriesAnalyzer,
    fourier_coeffs_closed_form,
    FourierSeriesReport,
    ResidueZResult,
    TransferFunctionS,
    TransferFunctionZ,
    residuez,
)
from academic_core.domain.signals.welch import (
    WelchPSDResult,
    estimate_psd_welch,
)
from academic_core.domain.signals.windows import WindowKind
from academic_core.domain.signals.trs_analog import (
    AMReport,
    FMReport,
    analyze_am_modulation,
    analyze_fm_modulation,
    demodulate_fm_signal,
)
from academic_core.domain.signals.trs_noise_link import (
    FriisCascadeReport,
    LinkBudgetParameters,
    LinkBudgetReport,
    StageNoise,
    compute_friis_cascade,
    compute_link_budget,
)
from academic_core.domain.signals.trs_digital import (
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
from academic_core.domain.signals.rf_lines import (
    DoubleStubReport,
    SParameterSweep,
    SingleStubReport,
    StubSolution,
    calculate_propagation_constant,
    calculate_return_loss_db_from_load,
    calculate_vswr_from_load,
    calculate_wavelength,
    export_touchstone_s2p,
    input_impedance_line,
    load_reflection_coefficient,
    parse_touchstone_s2p,
    simulate_stub_matched_network,
    solve_double_stub_matching,
    solve_single_stub_matching,
)
from academic_core.domain.signals.adaptive_filtering import (
    AdaptiveFilterResult,
    adaptive_noise_cancellation as _adaptive_noise_cancellation,
    lms_filter,
    rls_filter,
)
from academic_core.domain.signals.audio_lab import (
    AcousticAliasingEngine,
    AudioFilterEngine,
    AudioSynthesizer,
)
from academic_core.domain.signals.biquad_sos import BiquadCascade, CodeGenerator
from academic_core.domain.signals.carrier_symbol_synchronization import (
    PllResult,
    estimate_cfo_kay,
    estimate_timing_offset_ml,
    gardner_timing_recovery,
    simulate_pll,
)
from academic_core.domain.signals.channel_coding import (
    HammingCode,
    LdpcCode,
    construct_ldpc_code,
    convolutional_encode,
    hamming_decode,
    hamming_encode,
    ldpc_decode_bp,
    ldpc_encode,
    polar_encode,
    polar_sc_decode,
    turbo_decode,
    turbo_encode,
    turbo_interleaver,
    viterbi_decode,
)
from academic_core.domain.signals.discrete_transforms import (
    KltResult,
    dct_ii,
    idct_ii,
    klt_transform,
    qmf_analysis,
    qmf_synthesis,
    wavelet_dwt,
    wavelet_idwt,
)
from academic_core.domain.signals.fir_parks_mcclellan import (
    ParksMcClellanResult,
    design_fir_parks_mcclellan,
    design_fir_parks_mcclellan_bands,
    find_minimal_parks_mcclellan_length,
)
from academic_core.domain.signals.fixed_point_dsp import (
    DspCostReport,
    FixedPointBiquadReport,
    FixedPointFirReport,
    FixedPointFormat,
    estimate_dsp_cost,
    fixed_point_biquad_df1,
    fixed_point_fir_filter,
    quantize_fixed_point,
)
from academic_core.domain.signals.fourier_synth import (
    FourierSeriesSynthesizer,
    GaborUncertaintyEngine,
    GibbsAnalysisReport,
    SmoothingWindow,
    WaveformPreset,
)
from academic_core.domain.signals.iir_prototypes import (
    AnalogPrototypeResult,
    analog_iir_prototype,
    design_iir,
    design_iir_digital,
    estimate_chebyshev2_order,
)
from academic_core.domain.signals.media_compression import (
    AudioCompressionResult,
    ImageCompressionResult,
    LpcResult,
    compress_audio_dct,
    compress_image_grayscale,
    compress_video_dct,
    lpc_encode,
    lpc_synthesis,
)
from academic_core.domain.signals.jpeg_baseline import decode_jpeg_gray
from academic_core.domain.signals.media_profiles import PROFILES as MEDIA_PROFILES
from academic_core.domain.signals.media_quality_metrics import segmental_snr_db, ssim as media_ssim
from academic_core.domain.signals.motion_compensation import estimate_motion
from academic_core.domain.signals.mimo_communications import (
    DiversityBerResult,
    alamouti_decode_2x2,
    alamouti_encode,
    mimo_capacity,
    mimo_capacity_waterfilling,
    precoder_mmse,
    precoder_zf,
    simulate_diversity_ber,
)
from academic_core.domain.signals.ofdm_modulation import (
    OfdmBerResult,
    estimate_ofdm_cfo_cp,
    ofdm_demodulate,
    ofdm_modulate,
    simulate_ofdm_ber,
)
from academic_core.domain.signals.parameter_estimation import (
    AmplitudeEstimate,
    ArModelEstimate,
    ChannelEstimate,
    DelayEstimate,
    FrequencyEstimate,
    QuadratureEstimate,
    estimate_amplitude_map,
    estimate_amplitude_ml,
    estimate_ar_burg,
    estimate_ar_covariance,
    estimate_ar_yule_walker,
    estimate_channel_ls,
    estimate_channel_mmse,
    estimate_delay_ml,
    estimate_frequency_ml,
    estimate_quadrature_ls,
)
from academic_core.domain.signals.polyphase_multirate import (
    MultirateCharacterizationReport,
    characterize_multirate,
    downsample_polyphase_signal,
    upsample_polyphase_signal,
)
from academic_core.domain.signals.sensor_array_processing import (
    KalmanTrackResult,
    MvdrResult,
    delay_and_sum_beamform,
    estimate_direction_of_arrival,
    kalman_track,
    localize_source_tdoa,
    mvdr_beamformer,
)
from academic_core.domain.signals.signal_detection import (
    BinaryDetectionResult,
    BinaryPerformanceReport,
    MaryDetectionResult,
    MonteCarloDetectionReport,
    binary_known_signal_detector,
    binary_performance_analytic,
    energy_detector_performance,
    mary_detector,
    roc_binary,
    simulate_detection_mc,
)
from academic_core.domain.signals.stft import compute_istft, stft_roundtrip
from academic_core.domain.signals.stochastic_processes import (
    AutocorrelationEstimate,
    ErgodicityReport,
    StochasticSceneReport,
    ergodicity_report,
    estimate_autocorrelation,
    generate_ar1_process,
    generate_arma_process,
    generate_ma_process,
    stochastic_scene_ar1,
)
from academic_core.domain.signals.trs_advanced import (
    ChannelImpairments,
    EVMReport,
    apply_channel_impairments,
    calculate_evm_mer,
    generate_apsk16_points,
    generate_qam256_points,
    simulate_monte_carlo_ber,
)
from academic_core.domain.signals.wiener_filtering import (
    WienerFilterResult,
    design_wiener_filter,
    design_wiener_predictor,
    wiener_denoise_spectral,
    wiener_noise_cancellation,
)
from academic_core.domain.signals.signal_expressions import (
    evaluate_signal_expression,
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


@lru_cache(maxsize=32)
def _ber_curve_cached(kind: ModulationKind, eb_n0_db: tuple) -> tuple:
    """Pure function of its arguments; the UI redraws the same reference curves on every change."""
    return tuple(compute_ber_curve(kind=kind, eb_n0_range_db=eb_n0_db))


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
        """Design FIR filter using window method, with the Parks-McClellan length
        estimate (an equiripple length: a windowed filter of that length need
        not meet the template; see design_fir_window_for_template)."""
        return design_fir_window(template, window_kind=window_kind)

    @staticmethod
    def design_fir_window_for_template(template: FilterTemplate, window_kind: WindowKind = WindowKind.HAMMING,
                                       max_taps: int = 1025):
        """Window-method FIR sized from the window's transition width and grown
        until the measured ripples meet the template (fails closed otherwise)."""
        from academic_core.domain.signals.fir_window_template import design_fir_window_for_template
        return design_fir_window_for_template(template, window_kind=window_kind, max_taps=max_taps)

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
        return list(_ber_curve_cached(kind, tuple(eb_n0_range_db)))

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
        # VSWR and RL from the exact Gamma of the load (2026-12-21): a reactive load is total
        # reflection exactly, whatever the rounding of the Gamma returned
        vswr_val = calculate_vswr_from_load(z_load, z0)
        rl_db = calculate_return_loss_db_from_load(z_load, z0)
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




    # -- STFT reconstruccion / filtros optimos / IIR completo --
    @staticmethod
    def stft_roundtrip(signal: Signal, window_length: int = 64, hop_size: int = 16, window_kind: WindowKind = WindowKind.HANN):
        """STFT + ISTFT (WOLA) con informe de error y COLA."""
        return stft_roundtrip(signal, window_length=window_length, hop_size=hop_size, window_kind=window_kind)

    @staticmethod
    def istft(stft_result, window_kind: WindowKind = WindowKind.HANN, signal_length: int | None = None):
        """Inversion ISTFT desde un STFTResult."""
        return compute_istft(stft_result, window_kind=window_kind, signal_length=signal_length)

    @staticmethod
    def design_fir_parks_mcclellan(template: FilterTemplate, num_taps: int | None = None) -> ParksMcClellanResult:
        """Diseno FIR Parks-McClellan (Remez) desde plantilla LP/HP."""
        return design_fir_parks_mcclellan(template, num_taps)

    @staticmethod
    def design_fir_parks_mcclellan_bands(bands, num_taps: int) -> ParksMcClellanResult:
        """Diseno Parks-McClellan sobre bandas arbitrarias."""
        return design_fir_parks_mcclellan_bands(bands, num_taps)

    @staticmethod
    def find_minimal_parks_mcclellan(template: FilterTemplate, max_taps: int = 401) -> ParksMcClellanResult:
        """Menor longitud impar que cumple la plantilla (Remez)."""
        return find_minimal_parks_mcclellan_length(template, max_taps=max_taps)

    @staticmethod
    def design_iir_family(family: IIRFamily, template: FilterTemplate, order: int | None = None):
        """Diseno IIR completo (Butterworth/Cheby I/II/eliptico) desde plantilla."""
        return design_iir(family, template, order)

    @staticmethod
    def design_iir_digital(family: IIRFamily, order: int, kind: str, pass_edge_norm, ripple_pass_db: float = 1.0, attenuation_stop_db: float = 40.0):
        """Diseno IIR digital con bordes explicitos (incluye BP/BS)."""
        return design_iir_digital(family, order, kind, pass_edge_norm, ripple_pass_db, attenuation_stop_db)

    @staticmethod
    def analog_iir_prototype(family: IIRFamily, order: int, ripple_pass_db: float = 1.0, attenuation_stop_db: float = 40.0) -> AnalogPrototypeResult:
        """Prototipo analogico normalizado de la familia indicada."""
        return analog_iir_prototype(family, order, ripple_pass_db, attenuation_stop_db)

    @staticmethod
    def estimate_chebyshev2_order(template: FilterTemplate) -> int:
        """Orden minimo Chebyshev II por busqueda sobre el prototipo."""
        return estimate_chebyshev2_order(template)

    # -- Multirrate polifasico --
    @staticmethod
    def downsample_polyphase(signal: Signal, h, factor_M: int, phase: int = 0) -> Signal:
        """Diezmado polifasico de una senal con filtro dado."""
        return downsample_polyphase_signal(signal, h, factor_M, phase=phase)

    @staticmethod
    def upsample_polyphase(signal: Signal, h, factor_L: int) -> Signal:
        """Interpolacion polifasica de una senal con filtro dado."""
        return upsample_polyphase_signal(signal, h, factor_L)

    @staticmethod
    def characterize_multirate(operation: str, factor: int, h, tone_freq_norm: float, direct_output, polyphase_output, input_rms: float) -> MultirateCharacterizationReport:
        """Informa equivalencia directo/polifasico y atenuacion medida."""
        return characterize_multirate(operation, factor, h, tone_freq_norm, direct_output, polyphase_output, input_rms)

    # -- Procesos estocasticos / deteccion / estimacion --
    @staticmethod
    def generate_ar1(a: float, sigma: float, n_samples: int, seed: int):
        """Genera un proceso AR(1) estacionario sembrado."""
        return generate_ar1_process(a, sigma, n_samples, seed)

    @staticmethod
    def generate_ma(b, sigma: float, n_samples: int, seed: int):
        """Genera un proceso MA(q) sembrado."""
        return generate_ma_process(b, sigma, n_samples, seed)

    @staticmethod
    def generate_arma(a, b, sigma: float, n_samples: int, seed: int):
        """Genera un proceso ARMA sembrado."""
        return generate_arma_process(a, b, sigma, n_samples, seed)

    @staticmethod
    def estimate_autocorrelation(values, max_lag: int, remove_mean: bool = True) -> AutocorrelationEstimate:
        """Autocorrelacion estimada sesgada/no sesgada."""
        return estimate_autocorrelation(values, max_lag, remove_mean=remove_mean)

    @staticmethod
    def stochastic_scene_ar1(a: float = 0.7, sigma: float = 1.0, n_samples: int = 8192, seed: int = 12345, max_lag: int = 10, fm_hz: float = 1000.0) -> StochasticSceneReport:
        """Escena TRS-1: AR(1) con estimadores, teoria, Welch y covarianza."""
        return stochastic_scene_ar1(a, sigma, n_samples, seed, max_lag, fm_hz)

    @staticmethod
    def ergodicity_report(a: float, sigma: float, n_samples: int, n_realizations: int, seed: int) -> ErgodicityReport:
        """Comparacion conjunto/temporal de ergodicidad AR(1)."""
        return ergodicity_report(a, sigma, n_samples, n_realizations, seed)

    @staticmethod
    def binary_detector(x, s0, s1, sigma: float, prior1: float = 0.5) -> BinaryDetectionResult:
        """Detector optimo binario de senales conocidas en AWGN."""
        return binary_known_signal_detector(x, s0, s1, sigma, prior1=prior1)

    @staticmethod
    def binary_performance(s0, s1, sigma: float, prior1: float = 0.5) -> BinaryPerformanceReport:
        """Pd/Pfa/Pm/Pe analiticas del detector binario optimo."""
        return binary_performance_analytic(s0, s1, sigma, prior1=prior1)

    @staticmethod
    def fm_sweep_frames(signal_frequencies, n_frames: int = 41, resolution_hz=None, fm_values=None):
        """Frames of the f_m sweep animation (§19.3); ``fm_values``: explicit rates."""
        from academic_core.domain.signals.sampling import fm_sweep_frames

        return fm_sweep_frames(signal_frequencies, n_frames, resolution_hz=resolution_hz, fm_values=fm_values)

    @staticmethod
    def unit_circle_sweep(b, a, n_frames: int = 61, whole: bool = False):
        """Frames of F around the unit circle of H(z) (§19.3)."""
        from academic_core.domain.signals.unit_circle_sweep import unit_circle_sweep

        return unit_circle_sweep(b, a, n_frames, whole)

    @staticmethod
    def binary_performance_ml(s0, s1, sigma: float) -> BinaryPerformanceReport:
        """Pd/Pfa/Pm of the maximum-likelihood rule (likelihood-ratio threshold 1)."""
        from academic_core.domain.signals.signal_detection import binary_performance_ml

        return binary_performance_ml(s0, s1, sigma)

    @staticmethod
    def binary_statistic_densities(s0, s1, sigma: float, prior1: float = 0.5):
        """Laws of the detector statistic under H0/H1 and the threshold (§19.2)."""
        from academic_core.domain.signals.signal_detection import binary_statistic_densities

        return binary_statistic_densities(s0, s1, sigma, prior1)

    @staticmethod
    def roc_binary(s0, s1, sigma: float, pfa_values) -> list:
        """Curva ROC analitica binaria."""
        return roc_binary(s0, s1, sigma, pfa_values)

    @staticmethod
    def mary_detector(x, signals, sigma: float, priors=None) -> MaryDetectionResult:
        """Detector M-ario MAP/ML."""
        return mary_detector(x, signals, sigma, priors=priors)

    @staticmethod
    def simulate_detection_mc(signals, sigma: float, n_trials: int, seed: int, priors=None) -> MonteCarloDetectionReport:
        """Monte Carlo sembrado del detector M-ario."""
        return simulate_detection_mc(signals, sigma, n_trials, seed, priors=priors)

    @staticmethod
    def energy_detector(signal_energy: float, sigma: float, n_samples: int, target_pfa: float):
        """Detector de energia no coherente (Pe analitica chi-cuadrado)."""
        return energy_detector_performance(signal_energy, sigma, n_samples, target_pfa=target_pfa)

    @staticmethod
    def estimate_amplitude_ml(x, template, sigma: float) -> AmplitudeEstimate:
        """Estimador ML de amplitud con plantilla conocida."""
        return estimate_amplitude_ml(x, template, sigma)

    @staticmethod
    def estimate_amplitude_map(x, template, sigma: float, prior_mean: float, prior_var: float) -> AmplitudeEstimate:
        """Estimador MAP de amplitud con priori gaussiana."""
        return estimate_amplitude_map(x, template, sigma, prior_mean, prior_var)

    @staticmethod
    def estimate_quadrature_ls(x, freq_norm: float, sigma: float) -> QuadratureEstimate:
        """LS en cuadratura (amplitud/fase) con CRB."""
        return estimate_quadrature_ls(x, freq_norm, sigma)

    @staticmethod
    def estimate_frequency_ml(x, sigma: float) -> FrequencyEstimate:
        """Estimacion ML de frecuencia sinusoidal."""
        return estimate_frequency_ml(x, sigma)

    @staticmethod
    def estimate_delay_ml(x, template, sigma: float) -> DelayEstimate:
        """Estimacion ML de retardo (entero + fraccionario)."""
        return estimate_delay_ml(x, template, sigma)

    @staticmethod
    def estimate_ar_model(values, order: int, method: str = "burg") -> ArModelEstimate:
        """Estimacion AR por Burg, Yule-Walker o covarianza."""
        m = method.lower()
        if m == "burg":
            return estimate_ar_burg(values, order)
        if m in ("yule_walker", "yw"):
            return estimate_ar_yule_walker(values, order)
        if m == "covariance":
            return estimate_ar_covariance(values, order)
        raise ValueError(f"Metodo AR desconocido: {method!r}")

    @staticmethod
    def estimate_channel_ls(received, symbols, channel_len: int) -> ChannelEstimate:
        """Estimacion LS de canal FIR."""
        return estimate_channel_ls(received, symbols, channel_len)

    @staticmethod
    def estimate_channel_mmse(received, symbols, channel_len: int, sigma: float) -> ChannelEstimate:
        """Estimacion MMSE de canal FIR."""
        return estimate_channel_mmse(received, symbols, channel_len, sigma)

    # -- Wiener / adaptativo --
    @staticmethod
    def design_wiener(x, d, filter_len: int) -> WienerFilterResult:
        """Filtro de Wiener empirico causal."""
        return design_wiener_filter(x, d, filter_len)

    @staticmethod
    def design_wiener_predictor(x, filter_len: int, prediction_horizon: int = 1) -> WienerFilterResult:
        """Predictor lineal optimo de Wiener."""
        return design_wiener_predictor(x, filter_len, prediction_horizon)

    @staticmethod
    def wiener_noise_cancellation(primary, reference, filter_len: int):
        """Cancelacion Wiener del ruido del primario con referencia."""
        return wiener_noise_cancellation(primary, reference, filter_len)

    @staticmethod
    def wiener_denoise_spectral(x, signal_psd_bins, noise_psd_bins):
        """Filtrado espectral de Wiener por DFT."""
        return wiener_denoise_spectral(x, signal_psd_bins, noise_psd_bins)

    @staticmethod
    def adaptive_lms(x, d, filter_len: int, step_size: float, algorithm: str = "nlms") -> AdaptiveFilterResult:
        """Filtro adaptativo LMS/NLMS muestra a muestra."""
        return lms_filter(x, d, filter_len, step_size, algorithm=algorithm)

    @staticmethod
    def adaptive_rls(x, d, filter_len: int, forgetting_factor: float = 0.995) -> AdaptiveFilterResult:
        """Filtro adaptativo RLS."""
        return rls_filter(x, d, filter_len, forgetting_factor=forgetting_factor)

    @staticmethod
    def learning_curve_mse(errors, window: int = 128) -> list:
        """Curva de aprendizaje: MSE suavizada por ventana (SIG-GAP-01, renderer §19)."""
        from academic_core.domain.signals.adaptive_filtering import learning_curve_mse
        return learning_curve_mse(errors, window=window)

    @staticmethod
    def amplitude_estimation_mc(template, amplitude: float, sigma: float, n_trials: int, seed: int):
        """Monte Carlo del estimador ML de amplitud (curva de error frente a la CRB)."""
        from academic_core.domain.signals.parameter_estimation import amplitude_estimation_mc
        return amplitude_estimation_mc(template, amplitude, sigma, n_trials, seed)

    @staticmethod
    def crlb_amplitude(template, sigma: float) -> float:
        """Cota de Cramér-Rao de la amplitud."""
        from academic_core.domain.signals.parameter_estimation import crlb_amplitude
        return crlb_amplitude(template, sigma)

    @staticmethod
    def adaptive_lms_trajectory(x, d, filter_len: int, step_size: float, algorithm: str = "lms", snapshot_every: int = 1):
        """LMS/NLMS con instantáneas de coeficientes (trayectoria sobre la superficie de error)."""
        return lms_filter(x, d, filter_len, step_size, algorithm=algorithm, snapshot_every=snapshot_every)

    @staticmethod
    def error_surface(R, p, r_dd: float, levels, num_points: int = 128):
        """Contornos J(w) = nivel de la superficie MSE de 2 coeficientes (error_surface)."""
        from academic_core.domain.signals.error_surface import error_surface_contours
        return error_surface_contours(R, p, r_dd, levels, num_points=num_points)

    @staticmethod
    def sample_mse_statistics(x, d, n_taps: int):
        """(R, p, r_dd) muestrales con las convenciones del Wiener empírico."""
        from academic_core.domain.signals.error_surface import sample_mse_statistics
        return sample_mse_statistics(x, d, n_taps)

    @staticmethod
    def minimum_phase_allpass(numerator_factors, denominator_factors):
        """H = H_min · H_ap (unity-gain all-pass) from z⁻¹ factors (minimum_phase)."""
        from academic_core.domain.signals.minimum_phase import minimum_phase_allpass
        return minimum_phase_allpass(numerator_factors, denominator_factors)

    @staticmethod
    def autocorrelation_mse_statistics(r, input_lags, target_lead: int):
        """(R, p, r_dd) of a predictor from the autocorrelation r(0), r(1), ... (error_surface)."""
        from academic_core.domain.signals.error_surface import autocorrelation_mse_statistics
        return autocorrelation_mse_statistics(r, input_lags, target_lead)

    @staticmethod
    def histogram_equalization(values, n_levels: int):
        """Level histogram p_r, mapping s_k and equalized values (empirical_distribution)."""
        from academic_core.domain.signals.empirical_distribution import histogram_equalization
        return histogram_equalization(values, n_levels)

    @staticmethod
    def histogram_density(values, n_bins: int, lo: float, hi: float):
        """Histograma normalizado como densidad (empirical_distribution)."""
        from academic_core.domain.signals.empirical_distribution import histogram_density
        return histogram_density(values, n_bins, lo, hi)

    @staticmethod
    def gaussian_pdf(x: float, mean: float, variance: float) -> float:
        from academic_core.domain.signals.empirical_distribution import gaussian_pdf
        return gaussian_pdf(x, mean, variance)

    @staticmethod
    def convolution_frames(x_vals, h_vals, x_origin: int = 0, h_origin: int = 0):
        """Frames of the animated linear convolution (domain ``conv_view``)."""
        from academic_core.domain.signals.conv_view import convolution_frames

        return convolution_frames(x_vals, h_vals, x_origin, h_origin)

    @staticmethod
    def group_delay(b, a, num_points: int = 256):
        """(F, τ_g [muestras], τ_p [muestras]) de B(z)/A(z) (biquad_sos.group_delay)."""
        from academic_core.domain.signals.biquad_sos import group_delay
        return group_delay(b, a, num_points=num_points)

    @staticmethod
    def adaptive_noise_cancellation(primary, reference, filter_len: int, step_size: float = 0.2, algorithm: str = "nlms") -> AdaptiveFilterResult:
        """Cancelacion adaptativa de ruido con referencia."""
        return _adaptive_noise_cancellation(primary, reference, filter_len, step_size, algorithm=algorithm)

    # -- Transformadas / multimedia / punto fijo --
    @staticmethod
    def dct_transform(values):
        """DCT-II ortonormal."""
        return dct_ii(values)

    @staticmethod
    def idct_transform(coeffs):
        """Inversa DCT-II ortonormal."""
        return idct_ii(coeffs)

    @staticmethod
    def klt_transform(data) -> KltResult:
        """Transformada KLT/PCA de un conjunto de muestras."""
        return klt_transform(data)

    @staticmethod
    def wavelet_dwt(values, wavelet: str = "haar", levels: int = 1):
        """DWT multinivel periodica (haar/db2)."""
        return wavelet_dwt(values, wavelet, levels)

    @staticmethod
    def wavelet_idwt(coeffs, wavelet: str = "haar", levels: int = 1, original_length: int | None = None):
        """Inversa DWT multinivel."""
        return wavelet_idwt(coeffs, wavelet, levels, original_length)

    @staticmethod
    def qmf_analysis(values, lowpass):
        """Analisis QMF periodico (aproximacion/detalle)."""
        return qmf_analysis(values, lowpass)

    @staticmethod
    def qmf_synthesis(approx, detail, lowpass):
        """Sintesis QMF periodica."""
        return qmf_synthesis(approx, detail, lowpass)

    @staticmethod
    def compress_image_grayscale(image, quality: int = 75) -> ImageCompressionResult:
        """Codec DCT 8x8 de imagen con PSNR y tasa estimada."""
        return compress_image_grayscale(image, quality)

    @staticmethod
    def compress_video_dct(frames, quality: int = 75, motion_search: int = 0):
        """Codec de video DCT con prediccion DPCM (motion_search=0) o compensacion de
        movimiento por bloques 8x8 (motion_search=R>0); PSNR y tasa estimada."""
        return compress_video_dct(frames, quality, motion_search)

    @staticmethod
    def decode_jpeg_gray(data: bytes):
        """Decodificador JPEG baseline en gris (perfil image.jpeg-baseline-gray8)."""
        return decode_jpeg_gray(data)

    @staticmethod
    def estimate_motion(current, reference, block: int = 8, search_range: int = 4):
        """Estimacion de movimiento por bloques, busqueda completa con vectores enteros."""
        return estimate_motion(current, reference, block, search_range)

    @staticmethod
    def image_ssim(original, distorted, data_range: float = 255.0) -> float:
        """SSIM medio (Wang 2004, ventana gaussiana 11x11, sigma 1,5)."""
        return media_ssim(original, distorted, data_range)

    @staticmethod
    def segmental_snr_db(reference, processed, frame_len: int = 256) -> float:
        """SNR segmental (tramas, cada una limitada a [-10, 35] dB)."""
        return segmental_snr_db(reference, processed, frame_len)

    @staticmethod
    def media_profiles():
        """Catalogo de perfiles multimedia admitidos (SIGNALS_MEDIA_PROFILES.md)."""
        return MEDIA_PROFILES

    @staticmethod
    def lpc_encode(signal, order: int) -> LpcResult:
        """Analisis LPC (Levinson) de una senal de voz."""
        return lpc_encode(signal, order)

    @staticmethod
    def lpc_synthesis(coeffs, residual):
        """Sintesis LPC desde el residuo."""
        return lpc_synthesis(coeffs, residual)

    @staticmethod
    def compress_audio_dct(signal, frame_len: int = 256, keep_fraction: float = 0.25) -> AudioCompressionResult:
        """Compresion DCT de audio por tramas con SNR."""
        return compress_audio_dct(signal, frame_len, keep_fraction)

    @staticmethod
    def quantize_fixed_point(value: float, fmt: FixedPointFormat, rounding: str = "nearest_even", overflow: str = "saturate"):
        """Cuantiza un escalar a formato Q."""
        return quantize_fixed_point(value, fmt, rounding, overflow)

    @staticmethod
    def fixed_point_fir(x, coeffs, coeff_fmt: FixedPointFormat, input_fmt: FixedPointFormat, output_fmt: FixedPointFormat, rounding: str = "nearest_even", overflow: str = "saturate") -> FixedPointFirReport:
        """FIR en punto fijo con MAC entero exacto."""
        return fixed_point_fir_filter(x, coeffs, coeff_fmt, input_fmt, output_fmt, rounding, overflow)

    @staticmethod
    def fixed_point_biquad(x, b, a, fmt: FixedPointFormat, rounding: str = "nearest_even", overflow: str = "saturate") -> FixedPointBiquadReport:
        """Biquad DF1 en punto fijo con deteccion de ciclo limite."""
        return fixed_point_biquad_df1(x, b, a, fmt, rounding=rounding, overflow=overflow)

    @staticmethod
    def estimate_dsp_cost(kind: str, order_or_sections: int, sample_rate_hz: float, clock_hz: float, word_bits: int = 16, pipeline_stages: int = 0) -> DspCostReport:
        """Modelo de coste DSP (multiplicadores/memoria/latencia/reloj)."""
        return estimate_dsp_cost(kind, order_or_sections, sample_rate_hz, clock_hz, word_bits, pipeline_stages)

    # -- Codificacion de canal --
    @staticmethod
    def convolutional_encode(bits, generators, terminate: bool = True):
        """Codificador convolucional (tasa 1/len(generators))."""
        return convolutional_encode(bits, generators, terminate)

    @staticmethod
    def viterbi_decode(received, generators, soft: bool = False, terminated: bool = True):
        """Decodificacion Viterbi dura/blanda."""
        return viterbi_decode(received, generators, soft=soft, terminated=terminated)

    @staticmethod
    def hamming_encode(code: HammingCode, data_bits):
        """Codifica Hamming sistematico."""
        return hamming_encode(code, data_bits)

    @staticmethod
    def hamming_decode(code: HammingCode, word):
        """Decodifica Hamming corrigiendo un error."""
        return hamming_decode(code, word)

    @staticmethod
    def construct_ldpc(n: int, dv: int, seed: int = 12345) -> LdpcCode:
        """Construccion LDPC regular por PEG."""
        return construct_ldpc_code(n, dv, seed)

    @staticmethod
    def ldpc_encode(code: LdpcCode, info_bits):
        """Codifica LDPC (sistematico en posiciones libres)."""
        return ldpc_encode(code, info_bits)

    @staticmethod
    def ldpc_decode(code: LdpcCode, llrs, max_iterations: int = 50):
        """Decodifica LDPC por belief propagation."""
        return ldpc_decode_bp(code, llrs, max_iterations)

    @staticmethod
    def polar_encode(info_bits, n: int, frozen):
        """Codifica polar (congelados conocidos)."""
        return polar_encode(info_bits, n, frozen)

    @staticmethod
    def polar_decode(llrs, frozen):
        """Decodifica polar SC."""
        return polar_sc_decode(llrs, frozen)

    @staticmethod
    def turbo_encode(info_bits, interleaver):
        """Codifica turbo tasa 1/3 (RSC + interleaver)."""
        return turbo_encode(info_bits, interleaver)

    @staticmethod
    def turbo_decode(sys_llr, par1_llr, par2_llr, interleaver, n_iterations: int = 6):
        """Decodifica turbo BCJR log-MAP iterativo."""
        return turbo_decode(sys_llr, par1_llr, par2_llr, interleaver, n_iterations)

    @staticmethod
    def turbo_interleaver(n: int, seed: int = 4242):
        """Permutacion turbo sembrada."""
        return turbo_interleaver(n, seed)

    # -- Sincronizacion / OFDM / MIMO / sensores --
    @staticmethod
    def estimate_cfo_kay(samples) -> float:
        """Estima el CFO de un tono complejo (Kay)."""
        return estimate_cfo_kay(samples)

    @staticmethod
    def simulate_pll(samples, initial_freq_norm: float = 0.0, kp: float = 0.08, ki: float = 0.002) -> PllResult:
        """PLL digital de segundo orden sobre un tono con CFO."""
        return simulate_pll(samples, initial_freq_norm, kp, ki)

    @staticmethod
    def estimate_timing_offset(samples, sps: int, step: float = 0.05):
        """Estima la fase de muestreo de simbolo (ML rejilla)."""
        return estimate_timing_offset_ml(samples, sps, step)

    @staticmethod
    def gardner_recovery(samples, sps: int, initial_offset: float = 0.0, gain: float = 0.05):
        """Recuperacion de timing por el lazo de Gardner."""
        return gardner_timing_recovery(samples, sps, initial_offset, gain)

    @staticmethod
    def ofdm_modulate(symbols, cp_len: int):
        """Modulador OFDM (IFFT + CP)."""
        return ofdm_modulate(symbols, cp_len)

    @staticmethod
    def ofdm_demodulate(samples, n_sub: int, cp_len: int):
        """Demodulador OFDM (quita CP + FFT)."""
        return ofdm_demodulate(samples, n_sub, cp_len)

    @staticmethod
    def simulate_ofdm_ber(kind: str = "qpsk", n_sub: int = 64, cp_len: int = 16, channel_taps=None, snr_db: float = 10.0, n_symbols: int = 40, seed: int = 1234, csi: str = "perfect", pilot_spacing: int = 8, cfo_norm: float = 0.0, cfo_estimation: str = "noisy") -> OfdmBerResult:
        """Simulacion OFDM completa con BER/PAPR/CSI."""
        return simulate_ofdm_ber(kind, n_sub, cp_len, channel_taps, snr_db, n_symbols, seed, csi, pilot_spacing, cfo_norm, cfo_estimation)

    @staticmethod
    def estimate_ofdm_cfo(samples, n_sub: int, cp_len: int) -> float:
        """Estima el CFO OFDM por correlacion del CP."""
        return estimate_ofdm_cfo_cp(samples, n_sub, cp_len)

    @staticmethod
    def mimo_capacity(H, snr_db: float, total_power: float = 1.0) -> float:
        """Capacidad MIMO instantanea (reparto igual de potencia)."""
        return mimo_capacity(H, snr_db, total_power)

    @staticmethod
    def mimo_capacity_waterfilling(H, snr_db: float, total_power: float = 1.0) -> float:
        """Capacidad MIMO con waterfilling."""
        return mimo_capacity_waterfilling(H, snr_db, total_power)

    @staticmethod
    def alamouti_encode(s1, s2):
        """Codifica un bloque de Alamouti 2x2."""
        return alamouti_encode(s1, s2)

    @staticmethod
    def alamouti_decode_2x2(received, H):
        """Decodifica Alamouti 2x2 con MRC."""
        return alamouti_decode_2x2(received, H)

    @staticmethod
    def precoder_zf(H, total_power: float = 1.0):
        """Precoder ZF normalizado a la potencia total."""
        return precoder_zf(H, total_power)

    @staticmethod
    def precoder_mmse(H, snr_db: float, total_power: float = 1.0):
        """Precoder MMSE normalizado a la potencia total."""
        return precoder_mmse(H, snr_db, total_power)

    @staticmethod
    def simulate_diversity_ber(scheme: str, snr_db: float, kind: str = "qpsk", n_symbols: int = 4000, seed: int = 99) -> DiversityBerResult:
        """BER sembrada de esquemas de diversidad sobre Rayleigh."""
        return simulate_diversity_ber(scheme, snr_db, kind, n_symbols, seed)

    @staticmethod
    def delay_and_sum_beamform(signals, positions, angle_rad: float, wave_speed: float, dt: float):
        """Beamforming delay-and-sum en tiempo."""
        return delay_and_sum_beamform(signals, positions, angle_rad, wave_speed, dt)

    @staticmethod
    def mvdr_beamformer(signals, positions, angle_rad: float, wavelength: float) -> MvdrResult:
        """Beamformer MVDR con covarianza muestral."""
        return mvdr_beamformer(signals, positions, angle_rad, wavelength)

    @staticmethod
    def estimate_doa(signals, positions, wave_speed: float, dt: float):
        """DoA por barrido DAS (angulo, rejilla, potencias)."""
        return estimate_direction_of_arrival(signals, positions, wave_speed, dt)

    @staticmethod
    def localize_tdoa(positions, tdoa_seconds_relative_to_first, wave_speed: float, search_region=(-50.0, 50.0, -50.0, 50.0), grid_step: float = 0.25):
        """Localiza una fuente 2D por TDOA en rejilla."""
        return localize_source_tdoa(positions, tdoa_seconds_relative_to_first, wave_speed, search_region, grid_step)

    @staticmethod
    def kalman_track(measurements, dt: float, measurement_variance: float, process_accel_variance: float = 0.01) -> KalmanTrackResult:
        """Filtro de Kalman CV para fusion de sensores de posicion."""
        return kalman_track(measurements, dt, measurement_variance, process_accel_variance)

    # -- Bloques avanzados de comunicaciones / audio / biquad / Fourier --
    @staticmethod
    def advanced_qam256_points():
        """Constelacion 256-QAM avanzada."""
        return generate_qam256_points()

    @staticmethod
    def advanced_apsk16_points(radius_ratio_gamma: float = 2.6):  # mismo valor por defecto que el dominio (DVB-S2)
        """Constelacion APSK-16 avanzada."""
        return generate_apsk16_points(radius_ratio_gamma)

    @staticmethod
    def export_provenance_lines(data_text: str, record=None):
        """Líneas de procedencia de una exportación de datos (versión, digest, registro)."""
        from academic_core.domain.signals.experiment_record import export_provenance_lines
        return export_provenance_lines(data_text, record)

    @staticmethod
    def export_description(record=None) -> str:
        """Descripción de una figura exportada (versión del motor y registro)."""
        from academic_core.domain.signals.experiment_record import export_description
        return export_description(record)

    @staticmethod
    def experiment_record(function: str, result, **params):
        """Registro reproducible (SIG-GAP-05) de ``result``, ya calculado por la función del
        motor ``function`` ("modulo.nombre") con ``params``; ``replay`` lo comprueba."""
        from academic_core.domain.signals.experiment_record import record_result, resolve_engine_name
        return record_result(resolve_engine_name(function), result, **params)

    @staticmethod
    def advanced_apply_impairments(tx_iq, impairments: ChannelImpairments, bits_per_symbol: int, seed: int = 0):
        """Aplica la cadena de deterioros avanzada a simbolos IQ."""
        return apply_channel_impairments(tx_iq, impairments, bits_per_symbol, seed)

    @staticmethod
    def advanced_evm_mer(ideal_symbols, impaired_symbols) -> EVMReport:
        """Calcula EVM/MER de una constelacion deteriorada."""
        return calculate_evm_mer(ideal_symbols, impaired_symbols)

    @staticmethod
    def advanced_monte_carlo_ber(kind_str: str, impairments: ChannelImpairments, mapping, num_symbols: int, seed: int = 0):
        """Monte Carlo BER avanzado con deterioros de canal."""
        return simulate_monte_carlo_ber(kind_str, impairments, mapping, num_symbols, seed)

    @staticmethod
    def audio_sine(freq: float = 440.0, duration_s: float = 1.0, sample_rate: int = 44100, amplitude: float = 0.8):
        """Sintetiza un seno de audio."""
        return AudioSynthesizer.generate_sine(freq, duration_s, sample_rate, amplitude)

    @staticmethod
    def audio_filter(samples, filter_kind: str = "lowpass", fc: float = 1000.0, sample_rate: float = 44100.0, q: float = 0.7071):
        """Filtra audio con un biquad de diseno directo."""
        return AudioFilterEngine.filter_audio(samples, filter_kind, fc, sample_rate, q)

    @staticmethod
    def acoustic_aliases(f0: float, fs: float, max_order: int = 3):
        """Alias acusticos de un tono al submuestrear."""
        return AcousticAliasingEngine.calculate_aliases(f0, fs, max_order)

    @staticmethod
    def fourier_preset_harmonics(preset: WaveformPreset, f0: float = 440.0, max_harmonics_K: int = 15, amplitude: float = 1.0):
        """Harmonicos de una forma de onda predefinida (Fourier)."""
        return FourierSeriesSynthesizer.get_preset_harmonics(preset, f0, max_harmonics_K, amplitude)

    @staticmethod
    def fourier_analyze_gibbs(preset: WaveformPreset = WaveformPreset.SQUARE, f0: float = 440.0, num_harmonics_K: int = 15, amplitude: float = 1.0, smoothing: SmoothingWindow = SmoothingWindow.NONE) -> GibbsAnalysisReport:
        """Analiza el fenomeno de Gibbs de una serie de Fourier."""
        return FourierSeriesSynthesizer.analyze_gibbs(preset, f0, num_harmonics_K, amplitude, smoothing)

    @staticmethod
    def gabor_uncertainty(window_samples, sample_rate: float):
        """Incertidumbre tiempo-frecuencia de Gabor de una ventana."""
        return GaborUncertaintyEngine.calculate_uncertainty(window_samples, sample_rate)

    @staticmethod
    def biquad_cascade_from_tf(b, a, fm_hz: float | None = None) -> BiquadCascade:
        """Cascada SOS desde una funcion de transferencia digital."""
        return BiquadCascade.from_tf(b, a, fm_hz)

    @staticmethod
    def biquad_generate_code(cascade: BiquadCascade, target: str = "c_standalone",
                             filter_name: Optional[str] = None) -> str:
        """Genera codigo para una cascada biquad (C/MATLAB/Python)."""
        t = target.lower()
        named = {} if filter_name is None else {"filter_name": filter_name}
        if t == "c_standalone":
            return CodeGenerator.generate_c_standalone(cascade, **named)
        if t == "c_cmsis":
            return CodeGenerator.generate_c_cmsis_dsp(cascade, **named)
        if t == "matlab":
            return CodeGenerator.generate_matlab(cascade)
        if t == "python":
            return CodeGenerator.generate_python_scipy(cascade)
        raise ValueError(f"Destino de codigo desconocido: {target!r}")
    @staticmethod
    def trs_demodulate_fm(samples, sample_rate_hz: float, carrier_hz: float, freq_deviation_hz: float):
        """Demodula una senal FM de tono puro (frecuencia instantanea)."""
        return demodulate_fm_signal(samples, sample_rate_hz, carrier_hz, freq_deviation_hz)

    @staticmethod
    def tdm_multiplex(channels, channel_rate_hz: float):
        """Multiplexa canales en division de tiempo (round-robin)."""
        return tdm_multiplex(channels, channel_rate_hz)

    @staticmethod
    def tdm_demultiplex(mux, n_channels: int, samples_per_channel: int):
        """Demultiplexa una secuencia TDM round-robin."""
        return tdm_demultiplex(mux, n_channels, samples_per_channel)

    @staticmethod
    def system_properties_from_tf(tf):
        """Propiedades razonadas desde la TF (lineal/TI/causal/estable) sin muestreo."""
        return analyze_system_properties_from_tf(tf)

    @staticmethod
    def transfer_function_from_equation(text: str, fm_hz: float | None = None):
        """Construye una TransferFunctionZ desde una ecuacion en diferencias en texto."""
        return TransferFunctionZ.from_difference_equation(text, fm_hz=fm_hz)

    @staticmethod
    def tf_pole_zero_multiplicity(tf):
        """Polos/ceros agrupados con multiplicidad y forma polar."""
        return tf.pole_zero_multiplicity()

    @staticmethod
    def tf_sum_abs_impulse(tf, tol: float = 1e-9):
        """Suma |h[n]| certificada con cota de cola geometrica."""
        return tf.sum_abs_impulse_response_certified(tol=tol)

    @staticmethod
    def tf_frequency_extrema(tf):
        """Extremos exactos de |H(F)| via derivada del cociente en cos(w)."""
        return tf.frequency_response_extrema()

    @staticmethod
    def tf_inverse_system(tf):
        """Informe del sistema inverso 1/H(z) (causalidad/estabilidad)."""
        return tf.inverse_system_report()

    @staticmethod
    def evaluate_signal_expression(text: str, n_start: int = -20, n_end: int = 20):
        """Evalua una expresion de señal discreta (SS-1) sobre una rejilla n."""
        return evaluate_signal_expression(text, n_start=n_start, n_end=n_end)

    @staticmethod
    def fourier_coeffs_closed_form(kind: str, period: float, num_harmonics: int, amplitude: float = 1.0, tau: float | None = None):
        """Coeficientes de Fourier exponenciales en forma cerrada desde la señal base (SS-9)."""
        return fourier_coeffs_closed_form(kind, period, num_harmonics, amplitude, tau)

    @staticmethod
    def continuous_rect_convolution(t_points, pulse1, pulse2):
        """Convolucion continua exacta de dos pulsos rectangulares (SS-10)."""
        return continuous_convolution_rect_pulses(t_points, pulse1, pulse2)

    @staticmethod
    def infer_echo_from_dft(N: int, delta_k: float, mag_max: float, mag_min: float):
        """Infiere (a, L) del sistema eco desde lecturas DFT (SS-13)."""
        return infer_echo_parameters(N, delta_k, mag_max, mag_min)

    # ---- SIG-GAP-03: delegaciones para que las pestañas no calculen ----

    @staticmethod
    def theoretical_ber_by_name(name: str, eb_n0_db: float) -> Optional[float]:
        """BER teórica por nombre de modulación (None si no hay forma cerrada)."""
        from academic_core.domain.signals.trs_digital import theoretical_ber_by_name
        return theoretical_ber_by_name(name, eb_n0_db)

    @staticmethod
    def bits_per_symbol_by_name(name: str) -> int:
        """Bits por símbolo de una modulación por nombre."""
        from academic_core.domain.signals.trs_digital import bits_per_symbol_by_name
        return bits_per_symbol_by_name(name)

    @staticmethod
    def es_n0_db_from_eb_n0(eb_n0_db: float, bits_per_symbol: int) -> float:
        """Es/N0 [dB] = Eb/N0 [dB] + 10 log10(k)."""
        from academic_core.domain.signals.trs_digital import es_n0_db_from_eb_n0
        return es_n0_db_from_eb_n0(eb_n0_db, bits_per_symbol)

    @staticmethod
    def noise_sigma_for_snr_db(amplitude: float, snr_db: float) -> float:
        """Desviación típica de ruido que da una SNR dada a una amplitud dada."""
        from academic_core.domain.signals.parameter_estimation import noise_sigma_for_snr_db
        return noise_sigma_for_snr_db(amplitude, snr_db)

    @staticmethod
    def apply_array_delays(signal, positions, angle_rad: float, wave_speed: float, dt: float):
        """Señales de cada sensor para una onda plana incidente (interpoladas)."""
        from academic_core.domain.signals.sensor_array_processing import apply_array_delays
        return apply_array_delays(signal, positions, angle_rad, wave_speed, dt)

    @staticmethod
    def sample_tones(tones, fm_hz: float, n_samples: int):
        """Muestrea una suma de tonos x[n] = Σ A cos(2π f n / fm + φ)."""
        from academic_core.domain.signals.library import sample_tones
        return sample_tones(tones, fm_hz, n_samples)

    @staticmethod
    def evaluate_tones(tones, fm_hz: float, n_values):
        """Evalúa la suma de tonos en índices reales (envolvente continua)."""
        from academic_core.domain.signals.library import evaluate_tones
        return evaluate_tones(tones, fm_hz, n_values)

    @staticmethod
    def fir_magnitude_db(b, normalized_freqs, floor_db: float = -100.0) -> List[float]:
        """|H(e^{j2πF})| en dB de un FIR b[k], con suelo de presentación floor_db."""
        tf = TransferFunctionZ(list(b), [1.0])
        out: List[float] = []
        for F in normalized_freqs:
            gain = tf.response_at(float(F)).gain_db
            out.append(max(floor_db, gain))
        return out

    @staticmethod
    def quantizer_parameters(num_bits: int, v_min: float = -1.0, v_max: float = 1.0):
        """Δ, σ_e² = Δ²/12 y SQNR teórica de un cuantizador uniforme."""
        from academic_core.domain.signals.quantize import uniform_quantizer_parameters
        return uniform_quantizer_parameters(num_bits, v_min, v_max)

    @staticmethod
    def cross_correlation_at_lags(x: Signal, y: Signal, lags_samples) -> List[float]:
        """r_xy[l] leída en los retardos enteros pedidos."""
        from academic_core.domain.signals.matched import cross_correlation_at_lags
        return cross_correlation_at_lags(x, y, lags_samples)

    @staticmethod
    def steady_state_mse(errors, tail: int) -> float:
        """MSE de régimen permanente (media de e² en las últimas muestras)."""
        from academic_core.domain.signals.adaptive_filtering import steady_state_mse
        return steady_state_mse(errors, tail)

    @staticmethod
    def reconstruction_max_abs_error(original, reconstructed) -> float:
        """max |x - x_rec| de una reconstrucción."""
        from academic_core.domain.signals.discrete_transforms import reconstruction_max_abs_error
        return reconstruction_max_abs_error(original, reconstructed)

    @staticmethod
    def fourier_partial_power(a0: float, harmonics) -> float:
        """Potencia por Parseval truncado en K armónicos."""
        from academic_core.domain.signals.fourier_synth import FourierSeriesSynthesizer
        return FourierSeriesSynthesizer.partial_power(a0, harmonics)

    @staticmethod
    def fourier_ideal_waveform(preset, f0: float, t_points, amplitude: float = 1.0) -> List[float]:
        """Forma de onda periódica exacta de un preset de síntesis de Fourier."""
        from academic_core.domain.signals.fourier_synth import FourierSeriesSynthesizer
        return FourierSeriesSynthesizer.ideal_waveform(preset, f0, t_points, amplitude)

    @staticmethod
    def tf_from_poles_zeros(poles, zeros=(), gain: float = 1.0, fm_hz: Optional[float] = None) -> TransferFunctionZ:
        """H(z) desde polos y ceros (falla si las raíces no son conjugadas)."""
        return TransferFunctionZ.from_poles_zeros(poles, zeros, gain, fm_hz)


    # ---- SIG-GAP-03 (residual): fachada para lo que las pestañas 1-12 llamaban
    # directamente en el dominio. Delegación fina: mismos argumentos, mismo resultado.

    # Reproducción y ficheros de audio (E/S, no cálculo)
    @staticmethod
    def play_audio(samples, sample_rate: int) -> bool:
        """Reproduce muestras de audio (servicio de reproducción del dominio)."""
        from academic_core.domain.signals.audio_lab import AudioPlaybackService
        return AudioPlaybackService.play_samples(samples, sample_rate=sample_rate)

    @staticmethod
    def stop_audio(*_ignored) -> None:
        """Detiene la reproducción de audio en curso."""
        from academic_core.domain.signals.audio_lab import AudioPlaybackService
        AudioPlaybackService.stop()

    @staticmethod
    def load_wav(path: str):
        """Lee un WAV conservando la adquisición (SIG-GAP-05): ``WavData`` con muestras
        mono, fs, canales, bits, si hubo mezcla a mono, campos INFO y registro embebido."""
        from academic_core.domain.signals.audio_wav_io import load_wav_file_with_acquisition
        return load_wav_file_with_acquisition(path)

    @staticmethod
    def load_reflection_summary(z_norm: complex):
        """Γ = (z−1)/(z+1), |Γ|, ∠Γ y ROE (inf si |Γ|=1, NaN si |Γ|>1)."""
        from academic_core.domain.signals.transmission_lines import load_reflection_summary
        return load_reflection_summary(z_norm)

    @staticmethod
    def impedance_from_normalized(z_norm: complex, z0: float) -> complex:
        """Z = z·Z0 (inversa de la normalización de la carta de Smith)."""
        from academic_core.domain.signals.transmission_lines import impedance_from_normalized
        return impedance_from_normalized(z_norm, z0)

    @staticmethod
    def constellation_decision_boundaries(ideal_points):
        """Fronteras de decisión de mínima distancia (rejilla o PSK)."""
        from academic_core.domain.signals.advanced_constellations import constellation_decision_boundaries
        return constellation_decision_boundaries(ideal_points)

    @staticmethod
    def root_multiplicities(roots, tol: float = 1e-3):
        """Agrupa raíces calculadas en pares (raíz, multiplicidad)."""
        from academic_core.domain.signals.transfer_function import group_root_multiplicities
        return group_root_multiplicities(roots, tol)

    @staticmethod
    def poles_are_stable(poles, z_plane: bool = True):
        """Estabilidad BIBO por polos (|p|<1 en z, Re p<0 en s)."""
        from academic_core.domain.signals.transfer_function import poles_are_stable
        return poles_are_stable(poles, z_plane)

    @staticmethod
    def sampled_spectrum_replicas(fs_hz: float, f_max_hz: float, span_hz: float):
        """Réplicas k·fs ± f_max visibles y veredicto de Nyquist."""
        from academic_core.domain.signals.sampling import sampled_spectrum_replicas
        return sampled_spectrum_replicas(fs_hz, f_max_hz, span_hz)

    @staticmethod
    def audio_spectrum_dbfs(samples, sample_rate: float, max_len: int = 1024):
        """Espectro de amplitud de una cara en dBFS (ventana de Hann)."""
        from academic_core.domain.signals.spectrum import single_sided_amplitude_dbfs
        return single_sided_amplitude_dbfs(samples, sample_rate, max_len=max_len)

    @staticmethod
    def fdm_evaluation_rate_hz(channels, oversampling: float = 1.25) -> float:
        """Frecuencia de evaluación de un plan FDM por encima de Nyquist."""
        from academic_core.domain.signals.modulation import fdm_evaluation_rate_hz
        return fdm_evaluation_rate_hz(channels, oversampling)

    @staticmethod
    def fdm_band_layout(channels):
        """Bandas ocupadas y solapes por pares de un plan FDM."""
        from academic_core.domain.signals.modulation import fdm_band_layout
        return fdm_band_layout(channels)

    @staticmethod
    def quantizer_staircase(num_bits: int, v_max: float = 1.0, mid_tread: bool = True):
        """Escalera exacta (Δ, intervalos de decisión y niveles) del cuantificador uniforme."""
        from academic_core.domain.signals.quantize import uniform_quantizer_staircase
        return uniform_quantizer_staircase(num_bits, v_max, mid_tread)

    @staticmethod
    def audio_duration_s(n_samples: int, sample_rate: int) -> float:
        """Duración N/fs de un buffer de audio."""
        from academic_core.domain.signals.audio_wav_io import duration_seconds
        return duration_seconds(n_samples, sample_rate)

    @staticmethod
    def fourier_period_grid(f0: float, n_periods: float = 2.0, num_points: int = 500):
        """(T0, instantes) que cubren n_periods periodos."""
        from academic_core.domain.signals.fourier_synth import FourierSeriesSynthesizer
        return FourierSeriesSynthesizer.period_grid(f0, n_periods, num_points)

    @staticmethod
    def save_wav(path: str, samples, sample_rate: int, record=None):
        """Escribe un WAV y devuelve el informe de codificación (ganancia, recorte, fs)."""
        from academic_core.domain.signals.audio_lab import save_wav_file
        return save_wav_file(path, samples, sample_rate=sample_rate, record=record)

    # Síntesis y efectos de audio
    @staticmethod
    def audio_chirp(f_start: float, f_end: float, duration_s: float, sample_rate: int, amplitude: float):
        from academic_core.domain.signals.audio_lab import AudioSynthesizer
        return AudioSynthesizer.generate_chirp(f_start, f_end, duration_s=duration_s, sample_rate=sample_rate, amplitude=amplitude)

    @staticmethod
    def audio_pink_noise(duration_s: float, sample_rate: int, amplitude: float):
        from academic_core.domain.signals.audio_lab import AudioSynthesizer
        return AudioSynthesizer.generate_pink_noise(duration_s=duration_s, sample_rate=sample_rate, amplitude=amplitude)

    @staticmethod
    def audio_white_noise(duration_s: float, sample_rate: int, amplitude: float):
        from academic_core.domain.signals.audio_lab import AudioSynthesizer
        return AudioSynthesizer.generate_white_noise(duration_s=duration_s, sample_rate=sample_rate, amplitude=amplitude)

    @staticmethod
    def audio_multitone(freqs, amplitudes, duration_s: float, sample_rate: int):
        from academic_core.domain.signals.audio_lab import AudioSynthesizer
        return AudioSynthesizer.generate_multitone(freqs, amplitudes, duration_s=duration_s, sample_rate=sample_rate)

    @staticmethod
    def audio_dither_quantize(samples, bits: int, dither_kind):
        """Recuantiza audio a ``bits`` con el dither indicado."""
        from academic_core.domain.signals.audio_lab import AudioDitherQuantizer
        return AudioDitherQuantizer.quantize(samples, bits=bits, dither_kind=dither_kind)

    @staticmethod
    def simulate_acoustic_aliasing(f0: float, fs_decimated: int, fs_nominal: int = 44100, duration_s: float = 1.0):
        """Aliasing audible de un tono f0 al diezmar a fs_decimated."""
        from academic_core.domain.signals.audio_lab import AcousticAliasingEngine
        return AcousticAliasingEngine.simulate_aliasing(f0=f0, fs_decimated=fs_decimated, fs_nominal=fs_nominal, duration_s=duration_s)

    # DTMF
    @staticmethod
    def dtmf_key_frequencies(key: str):
        """(f_baja, f_alta) de una tecla DTMF; (0, 0) si no existe."""
        from academic_core.domain.signals.dtmf import DTMF_KEYPAD
        return DTMF_KEYPAD.get(key, (0.0, 0.0))

    @staticmethod
    def dial_dtmf_sequence(*args, **kwargs):
        """Marca una secuencia DTMF (audio continuo)."""
        from academic_core.domain.signals.audio_lab import DTMFSequenceDialer
        return DTMFSequenceDialer.dial_sequence(*args, **kwargs)

    @staticmethod
    def decode_dtmf_stream(audio, sample_rate: float):
        """Decodifica las ráfagas DTMF de un flujo de audio."""
        from academic_core.domain.signals.audio_lab import DTMFStreamDecoder
        return DTMFStreamDecoder.decode_stream(audio, sample_rate=sample_rate)

    # Muestreo
    @staticmethod
    def apparent_frequency(f_hz: float, fm_hz: float) -> float:
        """Frecuencia aparente tras muestrear a fm (plegado en [0, fm/2])."""
        from academic_core.domain.signals.conv import apparent_frequency
        return apparent_frequency(f_hz, fm_hz)

    @staticmethod
    def f_to_F(f_hz: float, fm_hz: float) -> float:
        """Frecuencia normalizada F = f / fm."""
        from academic_core.domain.signals.conv import f_to_F
        return f_to_F(f_hz, fm_hz)

    # LTI / biquads
    @staticmethod
    def transfer_function_z(b, a, fm_hz: Optional[float] = None) -> TransferFunctionZ:
        """H(z) = B(z)/A(z)."""
        return TransferFunctionZ(b=b, a=a, fm_hz=fm_hz)

    @staticmethod
    def biquad_cascade_from_poles_zeros(poles, zeros, gain: float = 1.0, fm_hz: Optional[float] = None) -> BiquadCascade:
        """Cascada de biquads desde polos y ceros."""
        return BiquadCascade.from_poles_zeros(poles, zeros, gain=gain, fm_hz=fm_hz)

    @staticmethod
    def quantize_biquad_cascade(cascade: BiquadCascade, bits: int):
        """Cuantiza los coeficientes de una cascada a ``bits``: (cascada, informe)."""
        from academic_core.domain.signals.biquad_sos import FixedPointQuantizer
        return FixedPointQuantizer(bits=bits).quantize_cascade(cascade)

    # Filtros
    @staticmethod
    def filter_template_from_db(**kwargs) -> FilterTemplate:
        """Plantilla de filtro desde especificaciones en dB."""
        return FilterTemplate.from_db(**kwargs)

    @staticmethod
    def window_samples(kind: WindowKind, L: int, symmetric: bool = True):
        """Muestras de una ventana de longitud L."""
        from academic_core.domain.signals.windows import get_window_samples
        return get_window_samples(kind=kind, L=L, symmetric=symmetric)

    # TRS: constelaciones, ojo
    @staticmethod
    def shannon_spectral_efficiency(eb_n0_db: float) -> float:
        """Eficiencia espectral de Shannon a una Eb/N0 dada."""
        from academic_core.domain.signals.trs_digital import shannon_spectral_efficiency
        return shannon_spectral_efficiency(eb_n0_db)

    @staticmethod
    def raised_cosine_bandwidth(symbol_rate_hz: float, alpha: float):
        """B = (1+α)Rs/2, Rs/2 y Ts."""
        from academic_core.domain.signals.trs_digital import raised_cosine_bandwidth
        return raised_cosine_bandwidth(symbol_rate_hz, alpha)

    @staticmethod
    def trs_standard_eye_mask():
        """Máscara de ojo normalizada."""
        from academic_core.domain.signals.trs_advanced import get_standard_eye_mask
        return get_standard_eye_mask()

    @staticmethod
    def trs_eye_persistence(**kwargs):
        """Mapa de persistencia 2D del ojo con jitter, Q y máscara."""
        from academic_core.domain.signals.trs_advanced import generate_eye_persistence
        return generate_eye_persistence(**kwargs)

    # RF
    @staticmethod
    def phase_velocity_from_velocity_factor(vf: float) -> float:
        from academic_core.domain.signals.rf_lines import phase_velocity_from_velocity_factor
        return phase_velocity_from_velocity_factor(vf)

    @staticmethod
    def reflection_polar_deg(gamma: complex):
        from academic_core.domain.signals.rf_lines import reflection_polar_deg
        return reflection_polar_deg(gamma)

    @staticmethod
    def return_loss_db(gamma: complex) -> float:
        from academic_core.domain.signals.rf_lines import calculate_return_loss_db
        return calculate_return_loss_db(gamma)

    @staticmethod
    def return_loss_db_from_load(z_load: complex, z0: float) -> float:
        """RL from the exact Gamma of the load (a reactive load gives exactly 0 dB)."""
        from academic_core.domain.signals.rf_lines import calculate_return_loss_db_from_load
        return calculate_return_loss_db_from_load(z_load, z0)

    @staticmethod
    def fractional_bandwidth_pct(bandwidth_hz: float, center_hz: float) -> float:
        from academic_core.domain.signals.rf_lines import fractional_bandwidth_pct
        return fractional_bandwidth_pct(bandwidth_hz, center_hz)

    # Fourier
    @staticmethod
    def fourier_evaluate_waveform(a0, harmonics, f0: float, t_points, smoothing=None):
        """Serie de Fourier truncada (con suavizado opcional) en t_points."""
        from academic_core.domain.signals.fourier_synth import FourierSeriesSynthesizer, SmoothingWindow
        return FourierSeriesSynthesizer.evaluate_waveform(a0, harmonics, f0, t_points,
                                                          smoothing=SmoothingWindow.NONE if smoothing is None else smoothing)

    @staticmethod
    def fourier_audio_timbre(*args, **kwargs):
        """Audio de la serie armónica."""
        from academic_core.domain.signals.fourier_synth import FourierSeriesSynthesizer
        return FourierSeriesSynthesizer.synthesize_audio_timbre(*args, **kwargs)

    @staticmethod
    def normalized_impedance(z: complex, z0: float) -> complex:
        """Impedancia normalizada z = Z/Z0."""
        from academic_core.domain.signals.rf_lines import normalized_impedance
        return normalized_impedance(z, z0)

    @staticmethod
    def window_reference(kind: WindowKind, L: int, symmetric: bool = True, beta: float = 5.0):
        """Propiedades de referencia de una ventana (lóbulo secundario, primer nulo, ENBW)."""
        from academic_core.domain.signals.windows import analyze_window
        return analyze_window(kind=kind, L=L, symmetric=symmetric, beta=beta)

    # --- AnalogFilterPrototype & AnalogFilterRealization (§12.11, §23.4, D8) ---
    @staticmethod
    def analog_filter_prototype(
        family: str,
        fp_hz: float,
        fa_hz: float,
        alpha_p_db: float,
        alpha_a_db: float,
        order: Optional[int] = None,
        *,
        fp2_hz: Optional[float] = None,
        fa2_hz: Optional[float] = None,
    ):
        from academic_core.domain.signals.analog_filter_prototype import analog_filter_prototype
        return analog_filter_prototype(
            family, fp_hz, fa_hz, alpha_p_db, alpha_a_db, order=order, fp2_hz=fp2_hz, fa2_hz=fa2_hz,
        )

    @staticmethod
    def realize_analog_filter(prototype, *, tecnologia: str = "rc", c_ref_f: Optional[float] = None):
        from academic_core.domain.signals.analog_filter_prototype import realize_analog_filter
        return realize_analog_filter(prototype, tecnologia=tecnologia, c_ref_f=c_ref_f)

    # --- Sonificación y adaptador Waveform -> Signal (§23.3, §28.1) ---
    @staticmethod
    def sonify_curve(values: Sequence[float], duration_s: float = 3.0, fm_hz: float = 16000.0,
                     f_low_hz: float = 220.0, f_high_hz: float = 1760.0, amplitude: float = 0.2):
        from academic_core.domain.signals.sonification import sonify_curve
        return sonify_curve(values, duration_s=duration_s, fm_hz=fm_hz,
                            f_low_hz=f_low_hz, f_high_hz=f_high_hz, amplitude=amplitude)

    @staticmethod
    def waveform_to_signal(wave, fm_hz: float):
        from academic_core.application.signals_waveform import waveform_to_signal
        return waveform_to_signal(wave, fm_hz)

    @staticmethod
    def load_audio_file(path):
        from academic_core.application.signals_audio_io import load_audio_with_acquisition
        return load_audio_with_acquisition(path)

    @staticmethod
    def mp3_decoder_available() -> bool:
        from academic_core.application.signals_audio_io import mp3_decoder_available
        return mp3_decoder_available()

    # --- Suite de 25 calculadoras C1–C25 (§20) ---
    @staticmethod
    def list_calculators() -> Tuple[Tuple[str, str], ...]:
        from academic_core.domain.signals.calculators_suite import CATALOG_C1_C25
        return CATALOG_C1_C25

    @staticmethod
    def run_calculator(calc_id: str, **kwargs):
        from academic_core.domain.signals import calculators_suite as cs
        dispatch = {
            "C1": cs.calc_c1_frequencies,
            "C2": cs.calc_c2_aliasing_nyquist,
            "C3": cs.calc_c3_sinusoid_sum_period,
            "C4": cs.calc_c4_decibels,
            "C5": cs.calc_c5_spectral_resolution,
            "C6": cs.calc_c6_inverse_spectrum,
            "C7": cs.calc_c7_windowed_peak_amplitude,
            "C8": cs.calc_c8_dft_size,
            "C9": cs.calc_c9_discrete_convolution,
            "C10": cs.calc_c10_filter_tolerances,
            "C11": cs.calc_c11_iir_min_order,
            "C12": cs.calc_c12_fir_length_estimate,
            "C13": cs.calc_c13_bilinear_prewarp,
            "C14": cs.calc_c14_echo_reverb,
            "C15": cs.calc_c15_da_compensator,
            "C16": cs.calc_c16_fdm_tdm_planner,
            "C17": cs.calc_c17_modulation,
            "C18": cs.calc_c18_quantization,
            "C19": cs.calc_c19_multirate,
            "C20": cs.calc_c20_correlation_delay,
            "C21": cs.calc_c21_note_dtmf,
            "C22": cs.calc_c22_energy_power_parseval,
            "C23": cs.calc_c23_effective_duration,
            "C24": cs.calc_c24_matlab_python_equivalence,
            "C25": cs.calc_c25_system_gain_db,
        }
        cid = calc_id.strip().upper()
        if cid not in dispatch:
            raise SignalsError(SignalsStatus.INVALID, f"Calculadora desconocida: {calc_id!r}")
        return dispatch[cid](**kwargs)

    # --- Formato canónico signals-lab/1 (Anexo C) ---
    @staticmethod
    def create_project_document(**kwargs):
        from academic_core.domain.signals.project_document import SignalsDocument
        return SignalsDocument(**kwargs)

    @staticmethod
    def loads_project_document(raw_json: str):
        from academic_core.domain.signals.project_document import SignalsDocument
        return SignalsDocument.loads(raw_json)

    # --- Generador y corrector determinista de ejercicios (§21) ---
    @staticmethod
    def list_exercise_families() -> Tuple[Tuple[str, str], ...]:
        from academic_core.domain.signals.exercise_generator import EXERCISE_FAMILIES
        return EXERCISE_FAMILIES

    @staticmethod
    def generate_exercise(family: str, seed: int = 20260930, level: int = 1):
        from academic_core.domain.signals.exercise_generator import generate_exercise
        return generate_exercise(family, seed=seed, level=level)

    @staticmethod
    def grade_exercise(exercise, student_answer):
        from academic_core.domain.signals.exercise_corrector import grade_exercise
        return grade_exercise(exercise, student_answer)

    # --- Prácticas P0–P11, verificador P0, MATLAB/Python e informes (§18) ---
    @staticmethod
    def list_practices() -> Tuple[str, ...]:
        from academic_core.domain.signals.practices_guide import PRACTICE_IDS
        return PRACTICE_IDS

    @staticmethod
    def get_practice_guide(practice_id: str):
        from academic_core.domain.signals.practices_guide import get_practice_guide
        return get_practice_guide(practice_id)

    @staticmethod
    def verify_matlab_dimension_op(op: str, shape_a: Tuple[int, int], shape_b: Optional[Tuple[int, int]] = None,
                                   *, expression: str = ""):
        from academic_core.domain.signals.practices_guide import verify_matlab_dimension_op
        return verify_matlab_dimension_op(op, shape_a, shape_b, expression=expression)

    @staticmethod
    def generate_practice_matlab_script(practice_id: str, author: str, initials: str = "xx",
                                        date_str: str = "2026-12-23") -> Tuple[str, str]:
        from academic_core.domain.signals.practices_guide import generate_practice_matlab_script
        return generate_practice_matlab_script(practice_id, author=author, initials=initials, date_str=date_str)

    @staticmethod
    def render_practice_report_markdown(practice_id: str, authors: Sequence[str], group: str, date_str: str,
                                        observations: Optional[Dict[str, str]] = None, conclusions: str = "") -> str:
        from academic_core.domain.signals.practices_guide import render_practice_report_markdown
        return render_practice_report_markdown(
            practice_id, authors=authors, group=group, date_str=date_str,
            observations=observations, conclusions=conclusions,
        )

    @staticmethod
    def render_practice_report_html(practice_id: str, authors: Sequence[str], group: str, date_str: str,
                                    observations: Optional[Dict[str, str]] = None, conclusions: str = "") -> str:
        from academic_core.domain.signals.practices_guide import render_practice_report_html
        return render_practice_report_html(
            practice_id, authors=authors, group=group, date_str=date_str,
            observations=observations, conclusions=conclusions,
        )
