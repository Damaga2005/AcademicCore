# SPDX-License-Identifier: MIT
"""Widgets de visualizacion de SignalsLab (shim de compatibilidad).

El motor vive en modulos por tema: `signals_plot_common`,
`pole_zero_plots`, `time_plots`, `spectrum_plots`,
`constellation_plots` y `rf_plots`.
"""

from __future__ import annotations

from academic_core.ui.signals_plot_common import (
    _tok,
    _rgba,
    _colormap_inferno,
)
from academic_core.ui.pole_zero_plots import (
    PoleZeroPlotWidget,
    export_pole_zero_svg,
)
from academic_core.ui.time_plots import (
    StemPlotWidget,
    ConvolutionRegimesPlotWidget,
    GibbsOscilloscopeWidget,
    AudioOscilloscopeWidget,
    export_stem_svg,
    export_convolution_regimes_svg,
)
from academic_core.ui.spectrum_plots import (
    FrequencyResponsePlotWidget,
    SamplingSpectrumPlotWidget,
    BodePlotWidget,
    WindowedSpectrumPlotWidget,
    QuantizationPlotWidget,
    FDMSpectrumPlotWidget,
    CorrelationRadarPlotWidget,
    SpectrogramPlotWidget,
    AudioSpectrumPlotWidget,
    HarmonicBarPlotWidget,
    export_frequency_response_svg,
    export_sampling_spectrum_svg,
    export_bode_svg,
    export_radar_correlation_svg,
    export_windowed_spectrum_svg,
    export_quantization_svg,
    export_fdm_spectrum_svg,
    export_spectrogram_svg,
)
from academic_core.ui.constellation_plots import (
    ConstellationPlotWidget,
    EyeDiagramPlotWidget,
    BERWaterfallPlotWidget,
    export_constellation_svg,
    export_eye_diagram_svg,
    export_ber_waterfall_svg,
)
from academic_core.ui.rf_plots import (
    SmithChartPlotWidget,
    SParameterPlotWidget,
    LinkBudgetPlotWidget,
    DTMFPowerPlotWidget,
    export_smith_chart_svg,
    export_link_budget_svg,
    export_s_parameters_svg,
)

__all__ = [
    "_tok",
    "_rgba",
    "_colormap_inferno",
    "PoleZeroPlotWidget",
    "export_pole_zero_svg",
    "StemPlotWidget",
    "ConvolutionRegimesPlotWidget",
    "GibbsOscilloscopeWidget",
    "AudioOscilloscopeWidget",
    "export_stem_svg",
    "export_convolution_regimes_svg",
    "FrequencyResponsePlotWidget",
    "SamplingSpectrumPlotWidget",
    "BodePlotWidget",
    "WindowedSpectrumPlotWidget",
    "QuantizationPlotWidget",
    "FDMSpectrumPlotWidget",
    "CorrelationRadarPlotWidget",
    "SpectrogramPlotWidget",
    "AudioSpectrumPlotWidget",
    "HarmonicBarPlotWidget",
    "export_frequency_response_svg",
    "export_sampling_spectrum_svg",
    "export_bode_svg",
    "export_radar_correlation_svg",
    "export_windowed_spectrum_svg",
    "export_quantization_svg",
    "export_fdm_spectrum_svg",
    "export_spectrogram_svg",
    "ConstellationPlotWidget",
    "EyeDiagramPlotWidget",
    "BERWaterfallPlotWidget",
    "export_constellation_svg",
    "export_eye_diagram_svg",
    "export_ber_waterfall_svg",
    "SmithChartPlotWidget",
    "SParameterPlotWidget",
    "LinkBudgetPlotWidget",
    "DTMFPowerPlotWidget",
    "export_smith_chart_svg",
    "export_link_budget_svg",
    "export_s_parameters_svg",
]
