"""Signals and Systems domain package for AcademicCore.

Complies with SIGNALS_LAB specification and UPC ETSETB 230913 curriculum.
"""

from __future__ import annotations

from academic_core.domain.engineering.signals.backend import backend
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
from academic_core.domain.engineering.signals.conv import (
    analog_conv_bounds,
    apparent_frequency,
    db_to_mag,
    db_to_power,
    f_to_F,
    F_to_f,
    F_to_k,
    fold_frequency,
    k_to_f,
    k_to_F,
    linear_conv_bounds,
    mag_to_db,
    power_to_db,
)
from academic_core.domain.engineering.signals.conv_view import (
    CircularConvResult,
    ConvolutionRegime,
    DiscreteConvResult,
    circular_convolve_discrete,
    exponential_step_regimes,
    linear_convolve_discrete,
)
from academic_core.domain.engineering.signals.dtmf import (
    DTMF_HIGH_FREQS,
    DTMF_KEYPAD,
    DTMF_LOW_FREQS,
    DTMFDetectionResult,
    detect_dtmf_key,
    generate_dtmf_tone,
)
from academic_core.domain.engineering.signals.biquad_sos import (
    BiquadCascade,
    BiquadSection,
    CodeGenerator,
    FixedPointQuantizer,
    QuantizationReport,
    group_delay,
)
from academic_core.domain.engineering.signals.audio_lab import (
    AcousticAliasingEngine,
    AliasingResult,
    AudioDitherQuantizer,
    AudioFilterEngine,
    AudioPlaybackService,
    AudioSynthesizer,
    DitherKind,
    DitherResult,
    DTMFBurst,
    DTMFSequenceDialer,
    DTMFStreamDecoder,
    load_wav_bytes,
    load_wav_file,
    save_wav_file,
    write_wav_bytes,
)
from academic_core.domain.engineering.signals.fourier_synth import (
    GIBBS_CONSTANT,
    GIBBS_OVERSHOOT_PERCENT,
    FourierSeriesSynthesizer,
    GaborUncertaintyEngine,
    GaborUncertaintyReport,
    GibbsAnalysisReport,
    HarmonicComponent,
    SmoothingWindow,
    WaveformPreset,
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
    SOSSection,
    design_butterworth_iir,
    estimate_butterworth_order,
    estimate_cauer_order,
    estimate_chebyshev1_order,
    sv_iir_d2,
)
from academic_core.domain.engineering.signals.library import (
    cosine_n,
    cosine_t,
    delta_n,
    delta_t,
    exponential_n,
    exponential_t,
    pulse_pL,
    rect_pulse_t,
    sample_signal,
    sine_n,
    sine_t,
    sinc_t,
    tooth_n,
    tri_pulse_t,
    unit_step_n,
    unit_step_t,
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
    auto_correlation,
    cross_correlation,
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
from academic_core.domain.engineering.signals.spectral_model import (
    SinusoidComponent,
    dirichlet_kernel,
    evaluate_windowed_sinusoids_dft,
    evaluate_windowed_sinusoids_dtft,
)
from academic_core.domain.engineering.signals.spectral_read import (
    InverseReadingResult,
    ToneReading,
    solve_inverse_spectrum,
)
from academic_core.domain.engineering.signals.spectrum import (
    SpectrumResult,
    compute_spectrum,
    dft_matrix,
    sv_trf,
)
from academic_core.domain.engineering.signals.stft import (
    STFTResult,
    SpectrogramData,
    compute_spectrogram,
    compute_stft,
)
from academic_core.domain.engineering.signals.template import (
    FilterTemplate,
    FilterType,
)
from academic_core.domain.engineering.signals.transfer_function import (
    BodePlotData,
    FourierSeriesAnalyzer,
    FourierSeriesReport,
    PoleZeroPlotData,
    ResidueZResult,
    TransferFunctionS,
    TransferFunctionZ,
    find_polynomial_roots,
    residuez,
)
from academic_core.domain.engineering.signals.trs_advanced import (
    AdvancedConstellationPoint,
    ChannelImpairments,
    EVMReport,
    EyeMaskRegion,
    EyePersistenceData,
    MappingScheme,
    MonteCarloResult,
    apply_channel_impairments,
    calculate_evm_mer,
    generate_apsk16_points,
    generate_eye_persistence,
    generate_qam256_points,
    get_gray_code_table,
    get_standard_eye_mask,
    simulate_monte_carlo_ber,
    wilson_score_interval,
)
from academic_core.domain.engineering.signals.welch import (
    WelchPSDResult,
    estimate_psd_welch,
)
from academic_core.domain.engineering.signals.windows import (
    WindowKind,
    WindowSpec,
    analyze_window,
    get_window_samples,
    make_window_signal,
)

__all__ = [
    # Errors & Status
    "SignalsError",
    "SignalsStatus",
    # Backend & Models
    "backend",
    "Axis",
    "Signal",
    "SignalKind",
    # Canonical Conversions
    "f_to_F",
    "F_to_f",
    "F_to_k",
    "k_to_F",
    "k_to_f",
    "fold_frequency",
    "apparent_frequency",
    "mag_to_db",
    "db_to_mag",
    "power_to_db",
    "db_to_power",
    "linear_conv_bounds",
    "analog_conv_bounds",
    # Library
    "delta_t",
    "unit_step_t",
    "rect_pulse_t",
    "tri_pulse_t",
    "sinc_t",
    "exponential_t",
    "cosine_t",
    "sine_t",
    "delta_n",
    "unit_step_n",
    "pulse_pL",
    "tooth_n",
    "exponential_n",
    "cosine_n",
    "sine_n",
    "sample_signal",
    # LTI & Convolution
    "SystemPropertiesReport",
    "verify_discrete_system_properties",
    "EchoFIR",
    "ReverberatorIIR",
    "make_inverse_canceler",
    "DiscreteConvResult",
    "ConvolutionRegime",
    "linear_convolve_discrete",
    "exponential_step_regimes",
    "CircularConvResult",
    "circular_convolve_discrete",
    # Correlation & Matched Filter
    "cross_correlation",
    "auto_correlation",
    "DelayEstimationResult",
    "estimate_channel_delay",
    "MatchedFilterDecision",
    "matched_filter_detect",
    # Windows
    "WindowKind",
    "WindowSpec",
    "get_window_samples",
    "make_window_signal",
    "analyze_window",
    # Spectrum & DTFT
    "sv_trf",
    "dft_matrix",
    "SpectrumResult",
    "compute_spectrum",
    # Spectral Model & Inverse Reading
    "dirichlet_kernel",
    "SinusoidComponent",
    "evaluate_windowed_sinusoids_dtft",
    "evaluate_windowed_sinusoids_dft",
    "ToneReading",
    "InverseReadingResult",
    "solve_inverse_spectrum",
    # Sampling & Reconstruction
    "ReconstructorKind",
    "SamplingVerdict",
    "evaluate_sampling_nyquist",
    "reconstruct_continuous",
    # Modulation & FDM
    "modulate_am",
    "demodulate_am",
    "FDMChannel",
    "FDMReport",
    "check_fdm_spectral_overlap",
    # Filter Template & Design
    "FilterType",
    "FilterTemplate",
    "FIRDesignResult",
    "FIRLinearPhaseType",
    "FIRLinearPhaseReport",
    "classify_fir_linear_phase",
    "estimate_firpm_order",
    "design_fir_window",
    "design_fir_frequency_sampling",
    "IIRFamily",
    "SOSSection",
    "IIRDesignResult",
    "estimate_butterworth_order",
    "estimate_chebyshev1_order",
    "estimate_cauer_order",
    "design_butterworth_iir",
    "sv_iir_d2",
    # Multirate
    "downsample",
    "upsample",
    "resample_rational",
    "MultirateReport",
    # Quantization
    "uniform_quantize",
    "QuantizationResult",
    # STFT & Spectrogram
    "compute_stft",
    "compute_spectrogram",
    "STFTResult",
    "SpectrogramData",
    # Transfer Functions & Fourier Series
    "find_polynomial_roots",
    "PoleZeroPlotData",
    "BodePlotData",
    "TransferFunctionZ",
    "TransferFunctionS",
    "FourierSeriesAnalyzer",
    "FourierSeriesReport",
    "residuez",
    "ResidueZResult",
    # DTMF Signaling
    "DTMF_KEYPAD",
    "DTMF_LOW_FREQS",
    "DTMF_HIGH_FREQS",
    "DTMFDetectionResult",
    "generate_dtmf_tone",
    "detect_dtmf_key",
    # Welch PSD Estimation
    "WelchPSDResult",
    "estimate_psd_welch",
    # Calculators
    "DecibelReport",
    "db_calculator",
    "db_to_ratio",
    "SpectralResolutionInfo",
    "spectral_resolution_calculator",
    "FilterTolerances",
    "alpha_to_delta",
    "delta_to_alpha",
    "DACorrectionInfo",
    # Biquad SOS & Fixed-Point
    "BiquadSection",
    "BiquadCascade",
    "FixedPointQuantizer",
    "QuantizationReport",
    "CodeGenerator",
    "group_delay",
    # Audio Lab & Psychoacoustics
    "write_wav_bytes",
    "save_wav_file",
    "load_wav_bytes",
    "load_wav_file",
    "AudioSynthesizer",
    "AcousticAliasingEngine",
    "AliasingResult",
    "AudioDitherQuantizer",
    "DitherKind",
    "DitherResult",
    "AudioFilterEngine",
    "DTMFSequenceDialer",
    "DTMFStreamDecoder",
    "DTMFBurst",
    "AudioPlaybackService",
    # Fourier Synthesizer & Gibbs
    "GIBBS_CONSTANT",
    "GIBBS_OVERSHOOT_PERCENT",
    "FourierSeriesSynthesizer",
    "GaborUncertaintyEngine",
    "GaborUncertaintyReport",
    "GibbsAnalysisReport",
    "HarmonicComponent",
    "SmoothingWindow",
    "WaveformPreset",
    # TRS Avanzado (Canal Real, Heatmap Ojo, EVM, Monte Carlo)
    "AdvancedConstellationPoint",
    "ChannelImpairments",
    "EVMReport",
    "EyeMaskRegion",
    "EyePersistenceData",
    "MappingScheme",
    "MonteCarloResult",
    "apply_channel_impairments",
    "calculate_evm_mer",
    "generate_apsk16_points",
    "generate_eye_persistence",
    "generate_qam256_points",
    "get_gray_code_table",
    "get_standard_eye_mask",
    "simulate_monte_carlo_ber",
    "wilson_score_interval",
]


