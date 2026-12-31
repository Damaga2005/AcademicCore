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


# Claves que admiten valores negativos físicamente válidos al invertir una ley
_SIGNED_KEYS = frozenset({
    "SNR_dB", "P_dBm", "Prx_dBW", "EIRP_dBW", "CN0_dBHz", "EbN0_dB", "RL_dB", "IL_dB",
    "SQNR_dB", "NF_tot_dB", "alpha_dB", "Av", "Av_inv", "Av_carga", "Av_mos", "Gamma_L",
    "Z_norm", "x_norm", "mu_norm", "a_unif", "b_unif", "v_obs", "v_src",
})

_POS_GRID: tuple[float, ...] = (
    1e-15, 1e-12, 1e-9, 1e-7, 1e-6, 1e-5, 1e-4, 1e-3, 1e-2, 0.05,
    0.1, 0.2, 0.35, 0.5, 0.65, 0.8, 0.95, 0.999,
    1.0, 2.0, 5.0, 10.0, 25.0, 45.0, 60.0, 89.9,
    100.0, 300.0, 1e3, 5e3, 1e4, 1e5, 1e6, 1e7, 1e8, 1e9, 1e10, 1e12, 1e15,
)

_SIGNED_GRID: tuple[float, ...] = (
    -1e9, -1e6, -1e4, -1e3, -100.0, -50.0, -20.0, -10.0, -5.0, -2.0, -1.0, -0.5, -0.1, -1e-3,
    0.0,
) + _POS_GRID


def _eval_law(law: Law, state: dict[str, float]) -> float | None:
    try:
        val = law.compute(state)
    except (ZeroDivisionError, ValueError, OverflowError, ArithmeticError):
        return None
    if val is None or not math.isfinite(val):
        return None
    return float(val)


def _invert_law(law: Law, state: dict[str, float], miss: str) -> float | None:
    """Invierte numéricamente ``law`` para la única entrada desconocida ``miss`` (fail-closed)."""
    target_y = state[law.output]
    base_grid = _SIGNED_GRID if miss in _SIGNED_KEYS else _POS_GRID
    # Añadir anclas dinámicas cerca de magnitudes positivas ya conocidas (p.ej. fronteras x > mf o x < T_hot)
    anchors = set(base_grid)
    for k, v in state.items():
        if k != law.output and v > 0 and math.isfinite(v):
            for mult in (0.5, 0.999, 1.001, 1.5, 2.0, 5.0, 10.0):
                anchors.add(v * mult)
    grid = tuple(sorted(anchors))
    probe = dict(state)

    def _f(x: float) -> float | None:
        probe[miss] = x
        y = _eval_law(law, probe)
        return None if y is None else (y - target_y)

    # Buscar intervalos con cambio de signo en la malla
    brackets: list[tuple[float, float, float, float]] = []
    prev_x: float | None = None
    prev_f: float | None = None
    for x in grid:
        fx = _f(x)
        if fx is None:
            prev_x, prev_f = None, None
            continue
        if abs(fx) <= 1e-12 * max(1.0, abs(target_y)):
            return x
        if prev_x is not None and prev_f is not None:
            if (prev_f < 0 < fx) or (prev_f > 0 > fx):
                brackets.append((prev_x, x, prev_f, fx))
        prev_x, prev_f = x, fx

    # Fail-closed si no hay raíz o si hay ambigüedad (múltiples raíces distintas en el dominio)
    if len(brackets) != 1:
        return None

    lo, hi, flo, fhi = brackets[0]
    for _ in range(64):
        mid = 0.5 * (lo + hi)
        if mid == lo or mid == hi:
            break
        fmid = _f(mid)
        if fmid is None:
            return None
        if abs(fmid) <= 1e-12 * max(1.0, abs(target_y)):
            lo = hi = mid
            break
        if (flo < 0 < fmid) or (flo > 0 > fmid):
            hi, fhi = mid, fmid
        else:
            lo, flo = mid, fmid

    root = 0.5 * (lo + hi)
    # Verificación independiente de residuo (fail-closed)
    probe[miss] = root
    y_check = _eval_law(law, probe)
    if y_check is None:
        return None
    if abs(y_check - target_y) > 1e-5 * max(1.0, abs(target_y)):
        return None
    return root


def deduce(
    known: dict[str, float],
    targets: tuple[str, ...] | list[str],
    laws: tuple[Law, ...] | list[Law],
    part_source: str = "motor",
    max_rounds: int = 32,
    allow_inverse: bool = True,
) -> DeductionResult:
    """Encadena leyes (hacia adelante y, si hace falta, por despeje inverso verificado) hasta alcanzar ``targets``."""
    state = {k: float(v) for k, v in known.items() if math.isfinite(float(v))}
    target_list = list(dict.fromkeys(targets))
    target_set = set(target_list)

    # produced[key] = (law, inputs_snapshot, computed_value)
    produced: dict[str, tuple[Law, dict[str, float], float]] = {}

    def _forward_pass() -> bool:
        progressed = False
        for law in laws:
            if law.output in state:
                continue
            if not all(inp in state for inp in law.inputs):
                continue
            val = _eval_law(law, state)
            if val is None:
                continue
            state[law.output] = val
            produced[law.output] = (law, {k: state[k] for k in law.inputs}, val)
            progressed = True
        return progressed

    # Fase 1: encadenamiento hacia adelante (rápido, sin sobrecoste)
    for _ in range(max_rounds):
        if target_set.issubset(state.keys()):
            break
        if not _forward_pass():
            break

    # Fase 2: si aún faltan objetivos, activar despeje inverso verificado + encadenamiento bidireccional
    if allow_inverse and not target_set.issubset(state.keys()):
        for _ in range(max_rounds):
            if target_set.issubset(state.keys()):
                break
            progressed = _forward_pass()
            if target_set.issubset(state.keys()):
                break
            for law in laws:
                if law.output not in state:
                    continue
                missing_in = [inp for inp in law.inputs if inp not in state]
                if len(missing_in) != 1:
                    continue
                miss = missing_in[0]
                if miss in state:
                    continue
                val = _invert_law(law, state, miss)
                if val is None:
                    continue
                other_in = tuple(k for k in law.inputs if k != miss)
                inv_inputs = (law.output, *other_in)
                inv_law = Law(
                    id=f"{law.id}_inv_{miss}",
                    title=f"Despeje inverso de {miss} ({law.title})",
                    inputs=inv_inputs,
                    output=miss,
                    label=miss,
                    unit="",
                    formula=f"Despejar {miss} de: {law.formula}",
                    compute=lambda _s, _v=val: _v,
                )
                state[miss] = val
                produced[miss] = (inv_law, {k: state[k] for k in inv_inputs}, val)
                progressed = True
                if target_set.issubset(state.keys()):
                    break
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
