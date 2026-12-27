# SPDX-License-Identifier: MIT
"""Encadenado completo de apartados a) -> b) -> c) en enunciados pegados de Física.

Cada apartado resuelto aporta sus resultados verificados (magnitud, valor y unidad) a los apartados siguientes cuando
estos no se pueden resolver por sí solos o les faltan datos.
"""

from __future__ import annotations

from dataclasses import dataclass

from academic_core.application import physics_desk as P
from academic_core.application import physics_detect as D
from academic_core.application.statement_parts import Part, parts
from academic_core.errors import UnsupportedError, ValidationError


@dataclass(frozen=True)
class ChainedPart:
    index: int
    label: str
    asks: str
    reading: D.Reading | None
    solved: P.Solved | None
    inherited: tuple[str, ...] = ()


def format_results(solved: P.Solved) -> list[str]:
    """Extrae los resultados numéricos hallados (no dados) de un apartado para pasárselos a los siguientes."""
    return [
        f"{r.name} = {P.shown(r.value, 6)} {r.unit}".strip()
        for r in solved.rows
        if r.value is not None and not r.given
    ][:6]


def enrich_text(base: str, previous_items: list[str]) -> str:
    """Añade al enunciado del apartado los resultados obtenidos en apartados previos."""
    return f"{base} Datos anteriores: {'; '.join(previous_items)}." if previous_items else base


def solve_chained_parts(text: str) -> list[ChainedPart]:
    """Parte un enunciado en apartados a), b), c)... y los resuelve en cadena propagando resultados verificados."""
    found_parts: tuple[Part, ...] = parts(text)
    if not found_parts:
        return []
    accumulated: list[str] = []
    out: list[ChainedPart] = []
    for idx, p in enumerate(found_parts):
        inherited: tuple[str, ...] = ()
        guesses = D.detect(p.text)
        if accumulated and (not guesses or (guesses[0].missing and not guesses[0].back)):
            chained = D.detect(enrich_text(p.text, accumulated))
            if chained and (not guesses or not chained[0].missing or chained[0].back):
                guesses = chained
                inherited = tuple(accumulated)
        reading = guesses[0] if guesses else None
        solved: P.Solved | None = None
        if reading is not None:
            try:
                solved = P.solve(reading.op, reading.entry, reading.case)
            except (ValidationError, UnsupportedError):
                solved = None
        if solved is not None:
            accumulated.extend(format_results(solved))
        out.append(ChainedPart(idx, p.label, p.asks, reading, solved, inherited))
    return out


__all__ = ["ChainedPart", "enrich_text", "format_results", "solve_chained_parts"]
