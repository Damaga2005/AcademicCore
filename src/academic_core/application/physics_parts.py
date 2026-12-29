# SPDX-License-Identifier: MIT
"""Encadenado completo de apartados a) -> b) -> c) en enunciados pegados de Física.

Cada apartado resuelto aporta sus resultados verificados (magnitud, valor y unidad) a los apartados siguientes cuando
estos no se pueden resolver por sí solos o les faltan datos.
"""

from __future__ import annotations

from dataclasses import dataclass

from academic_core.application import physics_desk as P
from academic_core.application import physics_detect as D
from academic_core.application.exam_solver import (
    ExamPartResult,
    ExamQuantity,
    ExamSolution,
    ExamStep,
    has_local_override,
    split_exam_parts,
)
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
    pre_steps: tuple[ExamStep, ...] = ()


# Puentes entre temas de Física para resolver cálculos previos dentro de un mismo apartado:
# (patrón en el texto, tema previo a intentar si faltan magnitudes en el tema objetivo)
_BRIDGE_PROMPTS: tuple[tuple[str, str], ...] = (
    ("caida", "¿Qué velocidad final tiene al caer?"),
    ("mrua", "¿Qué aceleración y velocidad final tiene?"),
    ("ley_de_ohm", "¿Qué corriente circula por el circuito?"),
    ("ondas", "¿Qué frecuencia tiene la onda?"),
)


def _steps_from_solved(solved: P.Solved, source: str = "motor") -> list[ExamStep]:
    out: list[ExamStep] = []
    for st in solved.steps:
        lines = st.get("lines") or ()
        formula = str(lines[0]) if lines else ""
        subst = str(lines[1]) if len(lines) > 1 else str(st.get("after", ""))
        out.append(ExamStep(
            title=str(st.get("title", "Paso")),
            formula=formula,
            substitution=subst,
            result=str(st.get("after", "") or (lines[-1] if lines else "")),
            source=source,
        ))
    return out


def _quantities_from_solved(solved: P.Solved, source: str = "") -> list[ExamQuantity]:
    return [
        ExamQuantity(
            key=r.key,
            label=r.name,
            value=r.value,
            unit=r.unit,
            source=source,
        )
        for r in solved.rows
        if r.value is not None and not r.given
    ]


def _try_solve(reading: D.Reading | None) -> P.Solved | None:
    if reading is None:
        return None
    try:
        return P.solve(reading.op, reading.entry, reading.case)
    except (ValidationError, UnsupportedError):
        return None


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


def _solve_single_physics(text: str, accumulated: list[str], override: bool) -> tuple[D.Reading | None, P.Solved | None, tuple[str, ...], list[ExamStep]]:
    """Resuelve un apartado de Física con herencia de apartados previos y 1 nivel de cálculo previo entre temas."""
    inherited: tuple[str, ...] = ()
    pre_steps: list[ExamStep] = []

    guesses = D.detect(text)
    if accumulated and not override and (not guesses or (guesses[0].missing and not guesses[0].back)):
        chained = D.detect(enrich_text(text, accumulated))
        if chained and (not guesses or not chained[0].missing or chained[0].back):
            guesses = chained
            inherited = tuple(accumulated)

    reading = guesses[0] if guesses else None
    solved = _try_solve(reading)

    # Si no se resolvió directamente (o faltan datos), intentar deducir una magnitud previa con un tema puente
    if solved is None and (reading is None or reading.missing):
        base_context = enrich_text(text, accumulated) if (accumulated and not override) else text
        for _tag, probe in _BRIDGE_PROMPTS:
            pre_guesses = D.detect(f"{base_context} {probe}")
            if not pre_guesses or (pre_guesses[0].missing and not pre_guesses[0].back):
                continue
            # Evitar bucle si el puente detecta el mismo tema/operación que ya falló
            if reading is not None and pre_guesses[0].op == reading.op and pre_guesses[0].case == reading.case:
                continue
            pre_solved = _try_solve(pre_guesses[0])
            if pre_solved is None:
                continue
            pre_items = format_results(pre_solved)
            if not pre_items:
                continue
            re_guesses = D.detect(enrich_text(base_context, pre_items))
            if re_guesses and (not re_guesses[0].missing or re_guesses[0].back):
                re_solved = _try_solve(re_guesses[0])
                if re_solved is not None:
                    pre_steps = _steps_from_solved(pre_solved, source="cálculo previo")
                    reading, solved = re_guesses[0], re_solved
                    if accumulated and not override and not inherited:
                        inherited = tuple(accumulated)
                    break

    return reading, solved, inherited, pre_steps


def solve_chained_parts(text: str) -> list[ChainedPart]:
    """Parte un enunciado en apartados a), b), c)... y los resuelve en cadena propagando resultados verificados."""
    found_parts: tuple[Part, ...] = parts(text)
    if not found_parts:
        return []
    accumulated: list[str] = []
    out: list[ChainedPart] = []
    for idx, p in enumerate(found_parts):
        reading, solved, inherited, pre_steps = _solve_single_physics(p.text, accumulated, has_local_override(p.asks))
        if solved is not None:
            accumulated.extend(format_results(solved))
        out.append(ChainedPart(idx, p.label, p.asks, reading, solved, inherited, tuple(pre_steps)))
    return out


def solve_exam_physics(text: str) -> ExamSolution:
    """Resuelve un ejercicio completo de Física (uno o varios apartados encadenados) con traza paso a paso."""
    _stem, found_parts = split_exam_parts(text)
    accumulated: list[str] = []
    results: list[ExamPartResult] = []
    for p in found_parts:
        reading, solved, inherited, pre_steps = _solve_single_physics(p.text, accumulated, has_local_override(p.asks))
        if solved is not None:
            src = f"apartado {p.label})" if p.label else "motor"
            qs = tuple(_quantities_from_solved(solved, source=src))
            steps = tuple(pre_steps + _steps_from_solved(solved, source=src))
            summary = "; ".join(f"{q.label} = {q.formatted()}" for q in qs[:4])
            accumulated.extend(format_results(solved))
            results.append(ExamPartResult(
                label=p.label, asks=p.asks, solved=True, domain="physics",
                summary=summary, values=qs, steps=steps, inherited=inherited,
            ))
        else:
            results.append(ExamPartResult(
                label=p.label, asks=p.asks, solved=False, domain="physics",
                inherited=inherited, error="No se pudo resolver este apartado con los datos disponibles.",
            ))
    return ExamSolution("physics", tuple(results))


__all__ = [
    "ChainedPart",
    "enrich_text",
    "format_results",
    "solve_chained_parts",
    "solve_exam_physics",
]
