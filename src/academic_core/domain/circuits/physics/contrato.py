# SPDX-License-Identifier: MIT
"""PHYSICS_LAB Contract & Data Structures.

Unified contract for Physics calculations following AcademicCore standards:
- Explicit physical hypotheses.
- Dual independent verification paths with honest seals.
- Step-by-step trace justifying physical laws and derivation steps.
- Unit and dimensional consistency.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from academic_core.domain.circuits.mathlab.contrato import Graph
from academic_core.domain.circuits.mathlab.trace import (
    LEVELS,  # noqa: F401 - reexportado: otros módulos lo importan desde aquí
    PASO,
    Trace,
)
from academic_core.domain.circuits.mathlab.verify import (
    DISCREPANT,
    NUMERIC_ONLY,
    VERIFIED,  # noqa: F401 - reexportado: otros módulos lo importan desde aquí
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


def req(entrada: Any, *claves: str) -> Any:
    """Dato obligatorio: el valor de la primera clave presente (las demás son alias).

    Sin valores por defecto: si ninguna clave está (o vale ``None``) falla con
    ``MISSING_INPUT`` y nombra lo que falta, en vez de inventar un número.
    """
    if not isinstance(entrada, dict):
        raise error("BAD_INPUT", f"se esperaba un objeto con «{claves[0]}», llegó {type(entrada).__name__}")
    for c in claves:
        if entrada.get(c) is not None:
            return entrada[c]
    alias = f" (o {', '.join(claves[1:])})" if len(claves) > 1 else ""
    raise error("MISSING_INPUT", f"falta el dato «{claves[0]}»{alias}")


def num(entrada: Any, *claves: str) -> float:
    """Dato numérico obligatorio (``req``) convertido a ``float`` finito."""
    v = req(entrada, *claves)
    try:
        x = float(v)
    except (TypeError, ValueError):
        raise error("BAD_INPUT", f"«{claves[0]}» debe ser un número, llegó {v!r}") from None
    if not math.isfinite(x):
        raise error("BAD_INPUT", f"«{claves[0]}» debe ser finito, llegó {v!r}")
    return x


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


def vector(entrada: Any, *claves: str, dim: int = 3) -> list[float]:
    """Vector obligatorio (``req``): lista de 1 a ``dim`` números finitos (las componentes que falten no se rellenan)."""
    v = req(entrada, *claves)
    if not isinstance(v, (list, tuple)) or not 1 <= len(v) <= dim:
        raise error("BAD_INPUT", f"«{claves[0]}» debe ser una lista de 1 a {dim} números, llegó {v!r}")
    return [num({"c": x}, "c") for x in v]


def falta(*opciones: str) -> ValidationError:
    """Error ``MISSING_INPUT`` cuando hace falta una de varias formas de dar un dato."""
    return error("MISSING_INPUT", "falta el dato " + " o ".join(f"«{o}»" for o in opciones))


def angulo_rad(entrada: Any, clave_rad: str, clave_grados: str) -> float:
    """Ángulo obligatorio en radianes, dado en ``clave_rad`` (rad) o en ``clave_grados`` (°)."""
    if isinstance(entrada, dict) and entrada.get(clave_rad) is not None:
        return num(entrada, clave_rad)
    if isinstance(entrada, dict) and entrada.get(clave_grados) is not None:
        return math.radians(num(entrada, clave_grados))
    raise falta(clave_rad, clave_grados)


def num_en(*pares: tuple[Any, str]) -> float:
    """Dato numérico obligatorio que puede venir en varios dicts: ``num_en((entrada, "n"), (perfil, "n"))``.

    Devuelve el primero presente; si no hay ninguno, ``MISSING_INPUT`` con todas las opciones.
    """
    for d, k in pares:
        if isinstance(d, dict) and d.get(k) is not None:
            return num(d, k)
    raise falta(*(k for _, k in pares))
