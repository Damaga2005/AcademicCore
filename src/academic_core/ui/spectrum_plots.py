# SPDX-License-Identifier: MIT
"""Widgets espectrales de SignalsLab (shim de compatibilidad).

El motor vive en modulos por tema: `frequency_response_plots`,
`sampling_spectrum_plots`, `bode_plots`, `windowed_spectrum_plots`,
`quantization_plots`, `fdm_spectrum_plots`, `radar_plots`,
`spectrogram_plots` y `audio_spectrum_plots`.
"""

from __future__ import annotations

from academic_core.ui.frequency_response_plots import (
    FrequencyResponsePlotWidget,
    export_frequency_response_svg,
)
from academic_core.ui.sampling_spectrum_plots import (
    SamplingSpectrumPlotWidget,
    export_sampling_spectrum_svg,
)
from academic_core.ui.bode_plots import (
    BodePlotWidget,
    export_bode_svg,
)
from academic_core.ui.windowed_spectrum_plots import (
    WindowedSpectrumPlotWidget,
    export_windowed_spectrum_svg,
)
from academic_core.ui.quantization_plots import (
    QuantizationPlotWidget,
    export_quantization_svg,
)
from academic_core.ui.fdm_spectrum_plots import (
    FDMSpectrumPlotWidget,
    export_fdm_spectrum_svg,
)
from academic_core.ui.radar_plots import (
    CorrelationRadarPlotWidget,
    export_radar_correlation_svg,
)
from academic_core.ui.spectrogram_plots import (
    SpectrogramPlotWidget,
    export_spectrogram_svg,
)
from academic_core.ui.audio_spectrum_plots import (
    AudioSpectrumPlotWidget,
    HarmonicBarPlotWidget,
)

__all__ = [
    "FrequencyResponsePlotWidget",
    "export_frequency_response_svg",
    "SamplingSpectrumPlotWidget",
    "export_sampling_spectrum_svg",
    "BodePlotWidget",
    "export_bode_svg",
    "WindowedSpectrumPlotWidget",
    "export_windowed_spectrum_svg",
    "QuantizationPlotWidget",
    "export_quantization_svg",
    "FDMSpectrumPlotWidget",
    "export_fdm_spectrum_svg",
    "CorrelationRadarPlotWidget",
    "export_radar_correlation_svg",
    "SpectrogramPlotWidget",
    "export_spectrogram_svg",
    "AudioSpectrumPlotWidget",
    "HarmonicBarPlotWidget",
]
