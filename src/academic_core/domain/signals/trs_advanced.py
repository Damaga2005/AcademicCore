# SPDX-License-Identifier: MIT
"""Comunicaciones digitales avanzadas (shim de compatibilidad).

El motor vive en `advanced_constellations`, `channel_impairments`,
`eye_diagram_persistence` y `monte_carlo_ber`.
"""

from __future__ import annotations

from academic_core.domain.circuits.signals.advanced_constellations import (
    MappingScheme,
    AdvancedConstellationPoint,
    get_gray_code_table,
    generate_qam256_points,
    generate_apsk16_points,
)
from academic_core.domain.circuits.signals.channel_impairments import (
    ChannelImpairments,
    apply_channel_impairments,
    EVMReport,
    calculate_evm_mer,
)
from academic_core.domain.circuits.signals.eye_diagram_persistence import (
    EyeMaskRegion,
    get_standard_eye_mask,
    EyePersistenceData,
    generate_eye_persistence,
)
from academic_core.domain.circuits.signals.monte_carlo_ber import (
    MonteCarloResult,
    wilson_score_interval,
    simulate_monte_carlo_ber,
)

__all__ = [
    "MappingScheme",
    "AdvancedConstellationPoint",
    "get_gray_code_table",
    "generate_qam256_points",
    "generate_apsk16_points",
    "ChannelImpairments",
    "apply_channel_impairments",
    "EVMReport",
    "calculate_evm_mer",
    "EyeMaskRegion",
    "get_standard_eye_mask",
    "EyePersistenceData",
    "generate_eye_persistence",
    "MonteCarloResult",
    "wilson_score_interval",
    "simulate_monte_carlo_ber",
]
