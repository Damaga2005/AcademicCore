# SPDX-License-Identifier: MIT
"""El circuito de un ejercicio, para QML: el dibujo y a dónde lleva «Abrir el circuito en Resolver»."""

from __future__ import annotations

from academic_core.application.circuit_scene import G as STEP
from academic_core.application.circuit_scene import scene
from academic_core.application.exercise_circuit import Figure

from . import state_store


def drawing(f: Figure | None) -> dict:
    """Vacío si no hay circuito o no se sabe dibujar."""
    sketch = f.sketch() if f else None
    if sketch is None:
        return {}
    style = state_store.schematic_style()
    return scene(sketch, style=style if style in ("iec", "ansi") else "ansi") | {"step": STEP, "said": f.text}


def route(f: Figure, solved: bool) -> str:
    """Resolver con ese circuito. Lo que se pide solo va puesto si ya se ha resuelto: si no, daría la respuesta."""
    return f"do:engineering/circuits|netlist|{f.asks if solved else ''}|{f.text}"
