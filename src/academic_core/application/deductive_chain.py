# SPDX-License-Identifier: MIT
"""Motor deductivo encadenado (encadenamiento hacia adelante + poda mínima de pasos).

A partir de un conjunto reducido de datos conocidos y una base de leyes físicas o de
ingeniería verificadas, deduce automáticamente cadenas de 2, 3, 4, 5 o más cálculos
previos hasta alcanzar una o varias magnitudes pedidas en un mismo apartado, y devuelve
únicamente el árbol mínimo ordenado de pasos necesarios (fail-closed si falta algún dato
o si una operación sale del dominio físico).
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass

from academic_core.application.exam_solver import ExamQuantity, ExamStep


@dataclass(frozen=True)
class Law:
    """Una relación verificada: a partir de ``inputs`` calcula ``output``."""

    id: str
    title: str
    inputs: tuple[str, ...]
    output: str
    label: str
    unit: str
    formula: str
    compute: Callable[[dict[str, float]], float | None]


@dataclass(frozen=True)
class DeductionResult:
    """Resultado de una deducción encadenada con su traza mínima ordenada."""

    reached: dict[str, float]
    missing: tuple[str, ...]
    steps: tuple[ExamStep, ...]
    quantities: tuple[ExamQuantity, ...]
    all_known: dict[str, float]


def _fmt_val(v: float) -> str:
    if v == 0.0:
        return "0"
    if 1e-3 <= abs(v) < 1e6:
        return f"{v:.5g}"
    return f"{v:.4e}"


def deduce(
    known: dict[str, float],
    targets: tuple[str, ...] | list[str],
    laws: tuple[Law, ...] | list[Law],
    part_source: str = "motor",
    max_rounds: int = 12,
) -> DeductionResult:
    """Encadena leyes hasta alcanzar ``targets`` y poda el árbol de pasos al mínimo necesario."""
    state = {k: float(v) for k, v in known.items() if math.isfinite(float(v))}
    target_list = list(dict.fromkeys(targets))
    target_set = set(target_list)

    # produced[key] = (law, inputs_snapshot, computed_value)
    produced: dict[str, tuple[Law, dict[str, float], float]] = {}

    for _ in range(max_rounds):
        if target_set.issubset(state.keys()):
            break
        progressed = False
        for law in laws:
            if law.output in state:
                continue
            if not all(inp in state for inp in law.inputs):
                continue
            try:
                val = law.compute(state)
            except (ZeroDivisionError, ValueError, OverflowError, ArithmeticError):
                val = None
            if val is None or not math.isfinite(val):
                continue
            state[law.output] = float(val)
            produced[law.output] = (law, {k: state[k] for k in law.inputs}, float(val))
            progressed = True
        if not progressed:
            break

    # Poda hacia atrás: conservar únicamente los pasos que conducen a los objetivos alcanzados
    ordered_keys: list[str] = []
    visited: set[str] = set()

    def _collect(key: str) -> None:
        if key in visited or key not in produced:
            return
        visited.add(key)
        law, _snap, _val = produced[key]
        for inp in law.inputs:
            _collect(inp)
        ordered_keys.append(key)

    for tgt in target_list:
        if tgt in state:
            _collect(tgt)

    steps: list[ExamStep] = []
    quantities: list[ExamQuantity] = []
    seen_q: set[str] = set()

    for key in ordered_keys:
        law, snap, val = produced[key]
        is_target = key in target_set
        src = part_source if is_target else "cálculo previo"
        subst = ", ".join(f"{k} = {_fmt_val(v)}" for k, v in snap.items())
        res_txt = f"{law.label} = {_fmt_val(val)} {law.unit}".strip()
        steps.append(ExamStep(
            title=law.title,
            formula=law.formula,
            substitution=subst,
            result=res_txt,
            source=src,
        ))
        if key not in seen_q:
            seen_q.add(key)
            quantities.append(ExamQuantity(key=key, label=law.label, value=val, unit=law.unit, source=src))

    # Incluir también objetivos que ya venían dados en known (sin duplicar)
    for tgt in target_list:
        if tgt in state and tgt not in seen_q:
            seen_q.add(tgt)
            quantities.append(ExamQuantity(key=tgt, label=tgt, value=state[tgt], source=part_source))

    reached = {t: state[t] for t in target_list if t in state}
    missing = tuple(t for t in target_list if t not in state)
    return DeductionResult(
        reached=reached,
        missing=missing,
        steps=tuple(steps),
        quantities=tuple(quantities),
        all_known=state,
    )


__all__ = ["DeductionResult", "Law", "deduce"]
