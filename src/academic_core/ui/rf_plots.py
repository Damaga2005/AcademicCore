# SPDX-License-Identifier: MIT
"""Widgets RF de SignalsLab (shim de compatibilidad).

El motor vive en `smith_chart_plots`, `s_parameter_plots`,
`link_budget_plots` y `dtmf_power_plots`.
"""

from __future__ import annotations

from academic_core.ui.smith_chart_plots import (
    SmithChartPlotWidget,
    export_smith_chart_svg,
)
from academic_core.ui.s_parameter_plots import (
    SParameterPlotWidget,
    export_s_parameters_svg,
)
from academic_core.ui.link_budget_plots import (
    LinkBudgetPlotWidget,
    export_link_budget_svg,
)
from academic_core.ui.dtmf_power_plots import (
    DTMFPowerPlotWidget,
)

__all__ = [
    "SmithChartPlotWidget",
    "export_smith_chart_svg",
    "SParameterPlotWidget",
    "export_s_parameters_svg",
    "LinkBudgetPlotWidget",
    "export_link_budget_svg",
    "DTMFPowerPlotWidget",
]
