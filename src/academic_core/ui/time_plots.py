# SPDX-License-Identifier: MIT
"""Widgets temporales (shim de compatibilidad).

El motor vive en `stem_plots`, `convolution_regime_plots`,
`gibbs_oscilloscope_plots` y `audio_oscilloscope_plots`.
"""

from __future__ import annotations

from academic_core.ui.stem_plots import (
    StemPlotWidget,
    export_stem_svg,
)
from academic_core.ui.convolution_regime_plots import (
    ConvolutionRegimesPlotWidget,
    export_convolution_regimes_svg,
)
from academic_core.ui.gibbs_oscilloscope_plots import (
    GibbsOscilloscopeWidget,
)
from academic_core.ui.audio_oscilloscope_plots import (
    AudioOscilloscopeWidget,
)

__all__ = [
    "StemPlotWidget",
    "export_stem_svg",
    "ConvolutionRegimesPlotWidget",
    "export_convolution_regimes_svg",
    "GibbsOscilloscopeWidget",
    "AudioOscilloscopeWidget",
]
