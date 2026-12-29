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


def _ai_rescue_part(part: ExamPartResult, full_text: str, domain: str, ai_reader) -> ExamPartResult:
    """Si un apartado falló por reglas y hay IA local (Ollama) lista, intenta leerlo y pasarlo al motor real (fail-closed)."""
    if part.solved or ai_reader is None:
        return part
    try:
        model = ai_reader.ready()
    except Exception:  # noqa: BLE001
        return part
    if not model:
        return part

    src = f"IA local ({model}) → motor"
    try:
        if domain == "physics":
            from academic_core.application import physics_desk as P
            from academic_core.application import statement_ai as SA
            got = SA.agreed(ai_reader.choose, full_text)
            if got is not None:
                solved = P.solve(got.op, got.entry, got.case)
                qs = tuple(
                    ExamQuantity(r.key, r.name, r.value, r.unit, source=src)
                    for r in solved.rows if r.value is not None and not r.given
                )
                if qs:
                    steps = tuple(
                        ExamStep(title=str(st.get("title", "Paso")), result=str(st.get("after", "")), source=src)
                        for st in solved.steps
                    ) or (ExamStep(title=got.op, result="; ".join(f"{q.label} = {q.formatted()}" for q in qs[:4]), source=src),)
                    return ExamPartResult(
                        label=part.label, asks=part.asks, solved=True, domain=domain,
                        summary="; ".join(f"{q.label} = {q.formatted()}" for q in qs[:4]),
                        values=qs, steps=steps, inherited=part.inherited,
                    )
        elif domain == "circuits":
            from academic_core.application import circuit_tools as CT
            from academic_core.application import statement_ai_tools as SAT
            got = SAT.agreed(ai_reader.choose, full_text)
            if got is not None:
                out = CT.run(got.tool, got.texts)
                if not out.error and out.values:
                    qs = tuple(ExamQuantity(v["key"], v["name"], v["value"].replace("\u202f", " "), source=src) for v in out.values)
                    steps = (ExamStep(title=got.title, formula=out.formula, result="; ".join(f"{q.label} = {q.formatted()}" for q in qs[:4]), source=src),)
                    return ExamPartResult(
                        label=part.label, asks=part.asks, solved=True, domain=domain,
                        summary="; ".join(f"{q.label} = {q.formatted()}" for q in qs[:4]),
                        values=qs, steps=steps, inherited=part.inherited,
                    )
        elif domain in ("digital", "signals"):
            from academic_core.application import statement_ai_labs as SAL
            got = SAL.agreed(ai_reader.choose, full_text, domain)
            if got is not None:
                # Re-resolver el enunciado canónico validado a través del motor determinista del laboratorio
                prompt_canon = f"Minimiza SOP de {got.canonical}" if got.op == "logic_table" else got.canonical
                sub = solve_exam(prompt_canon, domain)
                if sub.parts and sub.parts[0].solved:
                    p0 = sub.parts[0]
                    pre = ExamStep(title=f"Interpretación verificada ({got.title})", result=got.canonical, source=src)
                    return ExamPartResult(
                        label=part.label, asks=part.asks, solved=True, domain=domain,
                        summary=p0.summary, values=p0.values, steps=(pre, *p0.steps), inherited=part.inherited,
                    )
    except Exception:  # noqa: BLE001
        return part
    return part


def solve_exam(text: str, domain: str = "auto", ai_reader=None) -> ExamSolution:
    """Resuelve un enunciado completo (con cálculos previos y apartados encadenados) en el motor indicado.

    ``domain`` puede ser: ``"physics"``, ``"maths"``, ``"circuits"``, ``"digital"``,
    ``"signals"``, ``"aerospace"`` o ``"auto"``. Si ``ai_reader`` (p. ej. Ollama ``LocalReader``)
    se proporciona, se usa solo como respaldo fail-closed para apartados que las reglas no entiendan.
    """
    dom = domain.strip().lower()
    sol: ExamSolution | None = None
    if dom in ("physics", "fisica", "física"):
        from academic_core.application.physics_parts import solve_exam_physics
        sol = solve_exam_physics(text)
    elif dom in ("maths", "math", "matematicas", "matemáticas"):
        from academic_core.application.math_exam_solver import solve_exam_math
        sol = solve_exam_math(text)
    elif dom in ("circuits", "circuitos"):
        from academic_core.application.circuit_exam_solver import solve_exam_circuits
        sol = solve_exam_circuits(text)
    elif dom in ("digital", "logic", "logica", "lógica"):
        from academic_core.application.logic_exam_solver import solve_exam_digital
        sol = solve_exam_digital(text)
    elif dom in ("signals", "senales", "señales"):
        from academic_core.application.signals_exam_solver import solve_exam_signals
        sol = solve_exam_signals(text)
    elif dom in ("aerospace", "aero", "aeroespacial", "orbital"):
        from academic_core.application.aero_exam_solver import solve_exam_aero
        sol = solve_exam_aero(text)
    elif dom == "auto":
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
            cand_sol = solve_exam(text, cand, ai_reader=None)
            if cand_sol.all_solved:
                return cand_sol
            if best is None or cand_sol.solved_count > best.solved_count:
                best = cand_sol
        sol = best or ExamSolution("auto", ())
    else:
        return ExamSolution(dom, (ExamPartResult("", text, False, dom, error=f"Dominio desconocido: {domain!r}"),))

    if ai_reader is not None and not sol.all_solved and sol.domain in ("physics", "circuits", "digital", "signals"):
        _stem, raw_parts = split_exam_parts(text)
        rescued = tuple(
            _ai_rescue_part(p, raw_parts[i].text if i < len(raw_parts) else text, sol.domain, ai_reader)
            for i, p in enumerate(sol.parts)
        )
        return ExamSolution(sol.domain, rescued)
    return sol


__all__ = [
    "ExamPartResult",
    "ExamQuantity",
    "ExamSolution",
    "ExamStep",
    "has_local_override",
    "solve_exam",
    "split_exam_parts",
]
