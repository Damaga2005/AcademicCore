# SPDX-License-Identifier: MIT
"""Widgets de comunicaciones: constelacion, ojo y BER (shim de compatibilidad).

El motor vive en `iq_constellation_plots`, `eye_diagram_plots`
y `ber_waterfall_plots`.
"""

from __future__ import annotations

from academic_core.ui.iq_constellation_plots import (
    ConstellationPlotWidget,
    export_constellation_svg,
)
from academic_core.ui.eye_diagram_plots import (
    EyeDiagramPlotWidget,
    export_eye_diagram_svg,
)
from academic_core.ui.ber_waterfall_plots import (
    BERWaterfallPlotWidget,
    export_ber_waterfall_svg,
)

__all__ = [
    "ConstellationPlotWidget",
    "export_constellation_svg",
    "EyeDiagramPlotWidget",
    "export_eye_diagram_svg",
    "BERWaterfallPlotWidget",
    "export_ber_waterfall_svg",
]
