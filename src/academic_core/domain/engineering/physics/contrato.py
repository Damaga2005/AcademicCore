# SPDX-License-Identifier: MIT
"""PHYSICS_LAB Contract & Data Structures.

Unified contract for Physics calculations following AcademicCore standards:
- Explicit physical hypotheses.
- Dual independent verification paths with honest seals.
- Step-by-step trace justifying physical laws and derivation steps.
- Unit and dimensional consistency.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from academic_core.domain.engineering.mathlab.contract import Graph
from academic_core.domain.engineering.mathlab.trace import (
    PASO,
    LEVELS,
    Trace,
)
from academic_core.domain.engineering.mathlab.verify import (
    DISCREPANT,
    NUMERIC_ONLY,
    VERIFIED,
    Seal,
)
from academic_core.errors import UnsupportedError, ValidationError

CONTRACT_VERSION = "1.0"


def error(reason: str, message: str) -> ValidationError:
    """Standard validation error with reason code."""
    return ValidationError(f"{reason}: {message}")


def unsupported(message: str) -> UnsupportedError:
    """Standard unsupported capability error."""
    return UnsupportedError(f"UNSUPPORTED: {message}")


@dataclass(frozen=True)
class PeticionFisica:
    """Standard input request for physics operations."""

    operacion: str
    entrada: dict[str, Any]
    convenciones: dict[str, str] = field(default_factory=dict)
    nivel_detalle: str = PASO


@dataclass(frozen=True)
class ResultadoFisica:
    """Unified result for all physics calculations."""

    operacion: str
    valores: dict[str, Any] = field(default_factory=dict)
    unidades: dict[str, str] = field(default_factory=dict)
    traza: Trace = field(default_factory=Trace)
    sello: Seal = field(default_factory=lambda: Seal(NUMERIC_ONLY, "sin comprobar", ""))
    hipotesis: tuple[tuple[str, str], ...] = ()
    grafica: Graph | None = None
    avisos: tuple[str, ...] = ()
    version: str = CONTRACT_VERSION

    @property
    def ok(self) -> bool:
        return self.sello.verdict != DISCREPANT

    def como_texto(self) -> str:
        """Formatted plain-text report of the physical result."""
        lines = [
            f"operación física: {self.operacion}",
            f"versión de contrato: {self.version}",
            f"sello: {self.sello.as_text()}",
        ]
        if self.valores:
            lines.append("resultados:")
            for k, v in self.valores.items():
                u = f" [{self.unidades[k]}]" if k in self.unidades else ""
                lines.append(f"  • {k}: {v}{u}")
        if self.hipotesis:
            lines.append("hipótesis físicas comprobadas:")
            for hip, estado in self.hipotesis:
                lines.append(f"  • {hip}: {estado}")
        if self.avisos:
            lines.append("avisos:")
            for a in self.avisos:
                lines.append(f"  ⚠ {a}")
        if self.grafica is not None:
            lines.append(f"gráfica: {self.grafica.describe()}")
        rendered = self.traza.render()
        if rendered:
            lines.append("desarrollo analítico paso a paso:")
            lines.append(rendered)
        return "\n".join(lines)
