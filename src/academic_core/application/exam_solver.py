# SPDX-License-Identifier: MIT
"""Núcleo común de resolución tipo examen: cálculos previos encadenados y apartados a) -> b) -> c).

Cada laboratorio implementa su resolutor usando el motor real de su dominio (sin inventar
respuestas ni saltar validaciones): si un apartado o un cálculo intermedio no se puede
resolver con seguridad, falla cerrado para ese apartado indicando el motivo.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from academic_core.application.statement_parts import Part, parts

_OVERRIDE_RE = re.compile(
    r"(?i)\b(?:si\s+ahora|sup[oó]n(?:ga(?:se)?)?\s+(?:ahora\s+)?que|"
    r"en\s+caso\s+de\s+que|si\s+en\s+lugar\s+de|si\s+se\s+cambia|"
    r"ahora\s+con|con\s+un\s+nuevo|para\s+un\s+nuevo)\b"
)


@dataclass(frozen=True)
class ExamStep:
    """Un paso individual del desarrollo (cálculo previo o resultado final)."""

    title: str
    formula: str = ""
    substitution: str = ""
    result: str = ""
    source: str = ""  # p.ej. "cálculo previo", "apartado a)", "motor"


@dataclass(frozen=True)
class ExamQuantity:
    """Una magnitud verificada obtenida en un cálculo previo o apartado anterior."""

    key: str
    label: str
    value: float | str
    unit: str = ""
    source: str = ""

    def formatted(self) -> str:
        if isinstance(self.value, float):
            val = f"{self.value:.6g}".replace(".", ",")
        else:
            val = str(self.value)
        return f"{val} {self.unit}".strip()


@dataclass(frozen=True)
class ExamPartResult:
    """Resultado trazable y fail-closed de un apartado del examen."""

    label: str
    asks: str
    solved: bool
    domain: str
    summary: str = ""
    values: tuple[ExamQuantity, ...] = ()
    steps: tuple[ExamStep, ...] = ()
    inherited: tuple[str, ...] = ()
    error: str = ""


@dataclass(frozen=True)
class ExamSolution:
    """Resolución completa de un examen (uno o varios apartados encadenados)."""

    domain: str
    parts: tuple[ExamPartResult, ...] = field(default_factory=tuple)

    @property
    def all_solved(self) -> bool:
        return bool(self.parts) and all(p.solved for p in self.parts)

    @property
    def solved_count(self) -> int:
        return sum(1 for p in self.parts if p.solved)

    def by_label(self, label: str) -> ExamPartResult | None:
        target = label.strip().lower().rstrip(").")
        for p in self.parts:
            if p.label.lower() == target:
                return p
        return None


def split_exam_parts(text: str) -> tuple[str, tuple[Part, ...]]:
    """Separa un enunciado en (contexto_común, apartados). Si no hay apartados, devuelve 1 único bloque."""
    clean = re.sub(r"\s+", " ", text).strip()
    found = parts(clean)
    if found:
        # Extraer el prefijo común anterior al primer apartado
        first_asks = found[0].asks
        idx = found[0].text.find(first_asks)
        stem = found[0].text[:idx].strip() if idx > 0 else ""
        return stem, found
    return "", (Part("", clean, clean),)


def has_local_override(asks: str) -> bool:
    """Indica si el apartado introduce una hipótesis local que puede sustituir un dato anterior."""
    return bool(_OVERRIDE_RE.search(asks))


def solve_exam(text: str, domain: str = "auto") -> ExamSolution:
    """Resuelve un enunciado completo (con cálculos previos y apartados encadenados) en el motor indicado.

    ``domain`` puede ser: ``"physics"``, ``"maths"``, ``"circuits"``, ``"digital"``,
    ``"signals"``, ``"aerospace"`` o ``"auto"``.
    """
    dom = domain.strip().lower()
    if dom in ("physics", "fisica", "física"):
        from academic_core.application.physics_parts import solve_exam_physics
        return solve_exam_physics(text)
    if dom in ("maths", "math", "matematicas", "matemáticas"):
        from academic_core.application.math_exam_solver import solve_exam_math
        return solve_exam_math(text)
    if dom in ("circuits", "circuitos"):
        from academic_core.application.circuit_exam_solver import solve_exam_circuits
        return solve_exam_circuits(text)
    if dom in ("digital", "logic", "logica", "lógica"):
        from academic_core.application.logic_exam_solver import solve_exam_digital
        return solve_exam_digital(text)
    if dom in ("signals", "senales", "señales"):
        from academic_core.application.signals_exam_solver import solve_exam_signals
        return solve_exam_signals(text)
    if dom in ("aerospace", "aero", "aeroespacial", "orbital"):
        from academic_core.application.aero_exam_solver import solve_exam_aero
        return solve_exam_aero(text)
    if dom == "auto":
        # Detección conservadora por palabras clave específicas de dominio, probando el más específico primero
        low = text.lower()
        order: list[str] = []
        if re.search(r"\b(hohmann|perigeo|apogeo|[oó]rbita|sat[eé]lite|fspl|eb/n0|c/n0|inclinaci[oó]n|semieje)\b", low):
            order.append("aerospace")
        if re.search(r"\b(y\[n\]|h\[n\]|h\(z\)|nyquist|alias|muestre|dtft|dft|z\^-1|filtro fir|filtro iir)\b", low):
            order.append("signals")
        if re.search(r"\b(karnaugh|minterm|maxterm|tabla de verdad|quine|sop|pos|flip[- ]?flop|biestable|t_setup|t_hold|f_max|complemento a dos|binario|hexadecimal)\b", low):
            order.append("digital")
        if re.search(r"\b(mosfet|th[eé]venin|divisor|filtro rc|filtro rl|buck|boost|impedancia|coeficiente de reflexi[oó]n|roe|vswr|adc|dac|cable de cobre|ca[ií]da de tensi[oó]n|ohm|kω|mω)\b", low):
            order.append("circuits")
        if re.search(r"\b(derivada|integral|recta tangente|extremos|puntos cr[ií]ticos|matriz|determinante|inversa|autovalor|l[ií]mite|ecuaci[oó]n diferencial)\b", low):
            order.append("maths")
        for fallback in ("physics", "circuits", "maths", "digital", "signals", "aerospace"):
            if fallback not in order:
                order.append(fallback)
        best: ExamSolution | None = None
        for cand in order:
            sol = solve_exam(text, cand)
            if sol.all_solved:
                return sol
            if best is None or sol.solved_count > best.solved_count:
                best = sol
        return best or ExamSolution("auto", ())
    return ExamSolution(dom, (ExamPartResult("", text, False, dom, error=f"Dominio desconocido: {domain!r}"),))


__all__ = [
    "ExamPartResult",
    "ExamQuantity",
    "ExamSolution",
    "ExamStep",
    "has_local_override",
    "solve_exam",
    "split_exam_parts",
]
