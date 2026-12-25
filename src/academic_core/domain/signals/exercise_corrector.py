# SPDX-License-Identifier: MIT
"""Corrector determinista e independiente de ejercicios de SignalsLab (SIGNALS_LAB.md §21.2, §21.5).

Reglas:
- Nunca corrige por texto libre ni usa LLM.
- Acepta fracciones/expresiones exactas simples (``1/2``, ``2/pi``, ``0,5``).
- Corrige intervalos por contención, clases por normalización, listas de picos por
  emparejamiento y filtros **por propiedad** (estabilidad + cumplimiento de plantilla
  en rejilla de frecuencias, nunca comparando coeficientes).
- Diagnostica errores comunes del catálogo §21.5.
"""

from __future__ import annotations

import cmath
import math
from dataclasses import dataclass
from typing import Any, Optional, Sequence, Tuple

from .errors import SignalsError, SignalsStatus, engine_entry
from .exercise_generator import SignalsExercise


@dataclass(frozen=True)
class GradingReport:
    """Resultado de la corrección determinista de un ejercicio."""

    exercise_id: str
    passed: bool
    score: float  # 0.0 .. 1.0
    feedback: str
    diagnosed_error_code: Optional[str] = None
    details: Tuple[str, ...] = ()


def _parse_numeric(val: Any) -> float:
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        f = float(val)
        if not math.isfinite(f):
            raise SignalsError(SignalsStatus.INVALID, "Respuesta numérica no finita")
        return f
    if isinstance(val, str):
        s = val.strip().replace(",", ".").replace("π", "pi")
        # Safe minimal parser for fractions & pi expressions (no eval of arbitrary code)
        if "/" in s and s.count("/") == 1:
            left, right = s.split("/")
            return _parse_numeric(left) / _parse_numeric(right)
        if s.lower() == "pi":
            return math.pi
        if s.lower().startswith("sqrt(") and s.endswith(")"):
            inner = _parse_numeric(s[5:-1])
            if inner < 0:
                raise SignalsError(SignalsStatus.INVALID, "Raíz negativa")
            return math.sqrt(inner)
        try:
            f = float(s)
        except ValueError as exc:
            raise SignalsError(SignalsStatus.INVALID, f"No se pudo interpretar como número: {val!r}") from exc
        if not math.isfinite(f):
            raise SignalsError(SignalsStatus.INVALID, "Respuesta numérica no finita")
        return f
    raise SignalsError(SignalsStatus.INVALID, f"Tipo de respuesta numérica no válido: {type(val).__name__}")


def _check_common_errors(exercise: SignalsExercise, parsed: Any) -> Optional[Tuple[str, str]]:
    for err in exercise.common_errors:
        if isinstance(parsed, float) and isinstance(err.wrong_value, (int, float)):
            tol = 0.03 * abs(float(err.wrong_value)) or 1e-9
            if abs(parsed - float(err.wrong_value)) <= tol:
                return err.code, err.diagnosis
        elif isinstance(parsed, tuple) and isinstance(err.wrong_value, tuple) and len(parsed) == len(err.wrong_value):
            if all(abs(float(a) - float(b)) <= 1e-3 for a, b in zip(parsed, err.wrong_value)):
                return err.code, err.diagnosis
    return None


def _eval_digital_tf(b: Sequence[float], a: Sequence[float], F: float) -> complex:
    z_inv = cmath.exp(-2j * math.pi * F)
    num = 0j
    p = 1.0 + 0j
    for c in b:
        num += float(c) * p
        p *= z_inv
    den = 0j
    p = 1.0 + 0j
    for c in a:
        den += float(c) * p
        p *= z_inv
    if abs(den) == 0.0:
        return complex(math.inf, 0.0)
    return num / den


def _grade_filter_by_property(expected_tpl: dict, student_answer: Any, tol_db: float) -> Tuple[bool, str, Tuple[str, ...]]:
    """Corrige un filtro (b, a) evaluando estabilidad y cumplimiento de la plantilla."""
    if not isinstance(student_answer, (tuple, list)) or len(student_answer) != 2:
        raise SignalsError(SignalsStatus.INVALID, "Para respuesta de filtro, entrega (b, a)")
    b, a = student_answer
    if not b or not a or float(a[0]) == 0.0:
        raise SignalsError(SignalsStatus.INVALID, "b y a deben ser no vacíos y a[0] ≠ 0")

    # Stability check via numpy roots if order > 0
    if len(a) > 1:
        try:
            import numpy as np
            poles = np.roots([float(c) for c in a])
            max_pole = float(np.max(np.abs(poles))) if len(poles) else 0.0
            if max_pole >= 1.0:
                return False, f"Filtro inestable: polo máximo |p| = {max_pole:.4f} ≥ 1.", (f"max|p|={max_pole:.6f}",)
        except ImportError:
            pass

    fm = float(expected_tpl["fm_hz"])
    Fp = float(expected_tpl["fp_hz"]) / fm
    Fa = float(expected_tpl["fa_hz"]) / fm
    ap = float(expected_tpl["alpha_p_db"])
    aa = float(expected_tpl["alpha_a_db"])

    n_grid = 201
    pb_mags = [abs(_eval_digital_tf(b, a, Fp * i / (n_grid - 1))) for i in range(n_grid)]
    sb_mags = [abs(_eval_digital_tf(b, a, Fa + (0.5 - Fa) * i / (n_grid - 1))) for i in range(n_grid)]
    h_ref = max(pb_mags) if pb_mags else 1.0
    if h_ref <= 0.0:
        return False, "El filtro tiene respuesta nula en la banda de paso.", ()
    pb_atten_max = max(-20.0 * math.log10(max(1e-15, m / h_ref)) for m in pb_mags)
    sb_atten_min = min(-20.0 * math.log10(max(1e-15, m / h_ref)) for m in sb_mags)

    pb_ok = pb_atten_max <= ap + tol_db
    sb_ok = sb_atten_min >= aa - tol_db
    details = (
        f"Banda de paso: atenuación máxima = {pb_atten_max:.2f} dB (límite ≤ {ap:g} dB).",
        f"Banda eliminada: atenuación mínima = {sb_atten_min:.2f} dB (límite ≥ {aa:g} dB).",
    )
    if pb_ok and sb_ok:
        return True, "Correcto: el filtro es estable y cumple la plantilla en ambas bandas.", details
    reasons = []
    if not pb_ok:
        reasons.append(f"viola banda de paso ({pb_atten_max:.2f} dB > {ap:g} dB)")
    if not sb_ok:
        reasons.append(f"viola banda eliminada ({sb_atten_min:.2f} dB < {aa:g} dB)")
    return False, "Filtro rechazado: " + "; ".join(reasons) + ".", details


@engine_entry
def grade_exercise(exercise: SignalsExercise, student_answer: Any) -> GradingReport:
    """Corrige ``student_answer`` contra ``exercise`` de forma determinista."""
    if not isinstance(exercise, SignalsExercise):
        raise SignalsError(SignalsStatus.INVALID, "Se requiere un SignalsExercise válido")
    kind = exercise.answer_kind

    if kind == "number":
        val = _parse_numeric(student_answer)
        exp = float(exercise.expected_answer)
        # Relativa siempre: con un suelo de 1, una respuesta de 0,0025 aceptaba hasta el 0.
        abs_tol = (exercise.tolerance or 1e-6) * abs(exp) or 1e-9
        if abs(val - exp) <= abs_tol:
            return GradingReport(
                exercise_id=exercise.exercise_id, passed=True, score=1.0,
                feedback=f"Correcto ({val:g} {exercise.unit}).".strip(),
            )
        diag = _check_common_errors(exercise, val)
        if diag:
            return GradingReport(
                exercise_id=exercise.exercise_id, passed=False, score=0.0,
                feedback=diag[1], diagnosed_error_code=diag[0],
            )
        return GradingReport(
            exercise_id=exercise.exercise_id, passed=False, score=0.0,
            feedback=f"Incorrecto: tu respuesta ({val:g}) difiere del valor esperado ({exp:g} {exercise.unit}).",
        )

    if kind == "interval":
        val = _parse_numeric(student_answer)
        lo, hi = float(exercise.expected_answer[0]), float(exercise.expected_answer[1])
        if lo <= val <= hi:
            return GradingReport(
                exercise_id=exercise.exercise_id, passed=True, score=1.0,
                feedback=f"Correcto: {val:g} está dentro del intervalo válido [{lo:g}; {hi:g}].",
            )
        diag = _check_common_errors(exercise, val)
        if diag:
            return GradingReport(
                exercise_id=exercise.exercise_id, passed=False, score=0.0,
                feedback=diag[1], diagnosed_error_code=diag[0],
            )
        return GradingReport(
            exercise_id=exercise.exercise_id, passed=False, score=0.0,
            feedback=f"Incorrecto: {val:g} queda fuera del intervalo [{lo:g}; {hi:g}].",
        )

    if kind == "class":
        ans = str(student_answer).strip().lower()
        exp = str(exercise.expected_answer).strip().lower()
        if ans == exp:
            return GradingReport(exercise_id=exercise.exercise_id, passed=True, score=1.0, feedback=f"Correcto: '{exp}'.")
        return GradingReport(
            exercise_id=exercise.exercise_id, passed=False, score=0.0,
            feedback=f"Incorrecto: respondiste '{ans}', se esperaba '{exp}'.",
        )

    if kind == "tuple":
        if isinstance(student_answer, str):
            parts = [p.strip() for p in student_answer.strip("()[] ").split(",") if p.strip()]
            parsed = tuple(_parse_numeric(p) for p in parts)
        elif isinstance(student_answer, (tuple, list)):
            parsed = tuple(_parse_numeric(p) for p in student_answer)
        else:
            raise SignalsError(SignalsStatus.INVALID, "Se esperaba una tupla de valores")
        exp = tuple(float(x) for x in exercise.expected_answer)
        if len(parsed) == len(exp) and all(abs(a - b) <= max(1e-4, exercise.tolerance * max(1.0, abs(b))) for a, b in zip(parsed, exp)):
            return GradingReport(exercise_id=exercise.exercise_id, passed=True, score=1.0, feedback="Correcto.")
        diag = _check_common_errors(exercise, parsed)
        if diag:
            return GradingReport(
                exercise_id=exercise.exercise_id, passed=False, score=0.0,
                feedback=diag[1], diagnosed_error_code=diag[0],
            )
        return GradingReport(
            exercise_id=exercise.exercise_id, passed=False, score=0.0,
            feedback=f"Incorrecto: respondiste {parsed}, se esperaba {exp}.",
        )

    if kind == "filter_template":
        ok, msg, details = _grade_filter_by_property(exercise.expected_answer, student_answer, tol_db=0.1)
        return GradingReport(
            exercise_id=exercise.exercise_id, passed=ok, score=1.0 if ok else 0.0,
            feedback=msg, details=details,
        )

    raise SignalsError(SignalsStatus.INVALID, f"Tipo de respuesta no soportado: {kind!r}")
