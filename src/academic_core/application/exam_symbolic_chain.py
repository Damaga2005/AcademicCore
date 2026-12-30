# SPDX-License-Identifier: MIT
"""Resolución simbólica encadenada de N apartados con ecuaciones explícitas (SymPy, fail-closed).

Cuando un enunciado proporciona relaciones algebraicas o sistemas de ecuaciones directamente
(p. ej. ``y = 3*x + 2, z = y^2 - 5`` o ``2*x + y = 10, x - y = 2``) y encadena N apartados
(``a)``, ``b)``, ``c)``, ... con posibles hipótesis locales «Si ahora w = 14, halla z»),
resuelve cada apartado con SymPy paso a paso, propaga el estado al siguiente apartado y falla
cerrado si alguna incógnita queda indeterminada o no tiene solución real única.
"""

from __future__ import annotations

import math
import re
from typing import Any

from academic_core.application.exam_solver import (
    ExamPartResult,
    ExamQuantity,
    ExamSolution,
    ExamStep,
    has_local_override,
    split_exam_parts,
)

_ALLOWED_FUNC_NAMES = frozenset({"sqrt", "sin", "cos", "tan", "exp", "log", "ln", "abs", "pi", "E"})
_SP_CACHE: tuple[Any, Any, Any, dict[str, Any]] | None = None


def _sp_tools() -> tuple[Any, Any, Any, dict[str, Any]]:
    global _SP_CACHE
    if _SP_CACHE is None:
        import sympy as sp
        from sympy.parsing.sympy_parser import (
            convert_xor,
            implicit_multiplication_application,
            parse_expr,
            standard_transformations,
        )
        transforms = standard_transformations + (implicit_multiplication_application, convert_xor)
        allowed = {
            "sqrt": sp.sqrt, "sin": sp.sin, "cos": sp.cos, "tan": sp.tan,
            "exp": sp.exp, "log": sp.log, "ln": sp.log, "abs": sp.Abs,
            "pi": sp.pi, "E": sp.E,
        }
        _SP_CACHE = (sp, parse_expr, transforms, allowed)
    return _SP_CACHE

# Palabras reservadas que nunca son nombres de variables algebraicas en enunciados en español/catalán
_STOP_WORDS = frozenset({
    "el", "la", "los", "las", "un", "una", "de", "del", "en", "con", "sin", "por", "para",
    "si", "ahora", "ara", "calcula", "halla", "obten", "determina", "resuelve", "valor",
    "cual", "es", "son", "y", "e", "o", "u", "que", "se", "cumple", "sabiendo", "dado",
    "dada", "dados", "dadas", "luego", "entonces", "apartado", "apartat", "resultado",
    "correspondiente", "nuevo", "nueva", "amb", "per",
})

_EQ_CANDIDATE_RE = re.compile(
    r"([A-Za-z0-9_()\s\+\-\*/\^\.·]+?)\s*=\s*([A-Za-z0-9_()\s\+\-\*/\^\.·]+?)"
    r"(?=[,;:\n]|\.(?:\s|$)|(?:\s+(?:con|si|para|donde|calcula|halla|obt[eé]n|determina|resuelve)\b)|$)",
    re.I,
)

_ASK_VAR_RE = re.compile(
    r"(?:calcula|halla|obt[eé]n|determina|encuentra|valor\s+de|cu[aá]l\s+es|despeja)\s+"
    r"(?:el\s+valor\s+(?:correspondiente\s+)?de\s+|la\s+variable\s+|correspondiente\s+de\s+)?"
    r"([A-Za-z][A-Za-z0-9_]*(?:\s*(?:,|y|e)\s*[A-Za-z][A-Za-z0-9_]*)*)",
    re.I,
)

def _clean_expr_str(raw: str) -> str:
    s = raw.strip().rstrip(".")
    # Quitar prosa inicial antes de la expresión ("En un sistema se cumple 2*x + y" -> "2*x + y")
    toks = s.split()
    while len(toks) > 1:
        t0 = toks[0].lower()
        t1 = toks[1]
        is_prose = t0 in _STOP_WORDS or (t0.isalpha() and len(t0) >= 3 and t0 not in _ALLOWED_FUNC_NAMES)
        if is_prose and not re.match(r"^[\+\-\*/\^·]", t1):
            toks.pop(0)
        else:
            break
    s = " ".join(toks).replace("·", "*").replace("²", "^2").replace("³", "^3")
    return s.strip()


def _parse_side(raw: str) -> Any:
    s = _clean_expr_str(raw)
    if not s or len(s) > 80:
        return None
    if re.search(r"[^\w\s\+\-\*/\^\.\(\)]", s):
        return None
    # Rechazar frases en lenguaje natural ("una carga AC tiene V_rms"), permitiendo variables de 1 letra (x, y, e, u...)
    words = [w for w in re.findall(r"[A-Za-z_][A-Za-z0-9_]*", s) if w not in _ALLOWED_FUNC_NAMES]
    if any(len(w) > 6 or (len(w) >= 2 and w.lower() in _STOP_WORDS) for w in words):
        return None
    try:
        sp, parse_expr, transforms, allowed = _sp_tools()
        local_dict = dict(allowed)
        for w in words:
            local_dict[w] = sp.Symbol(w, real=True)
        return parse_expr(s, local_dict=local_dict, transformations=transforms)
    except Exception:  # noqa: BLE001
        return None


def _extract_equations(text: str) -> tuple[list[Any], dict[str, float]]:
    """Separa ecuaciones algebraicas ``Eq(lhs, rhs)`` y asignaciones numéricas ``var = número``."""
    sp, _, _, _ = _sp_tools()
    eqs: list[Any] = []
    assigns: dict[str, float] = {}
    for m in _EQ_CANDIDATE_RE.finditer(text):
        lhs = _parse_side(m[1])
        rhs = _parse_side(m[2])
        if lhs is None or rhs is None:
            continue
        if isinstance(lhs, sp.Symbol) and rhs.is_number:
            val = complex(rhs.evalf())
            if abs(val.imag) < 1e-12 and math.isfinite(val.real):
                assigns[str(lhs)] = float(val.real)
                continue
        if isinstance(rhs, sp.Symbol) and lhs.is_number:
            val = complex(lhs.evalf())
            if abs(val.imag) < 1e-12 and math.isfinite(val.real):
                assigns[str(rhs)] = float(val.real)
                continue
        eq = sp.Eq(lhs, rhs)
        if eq.free_symbols:
            eqs.append(eq)
    return eqs, assigns


def _extract_targets(asks: str, known_syms: set[str]) -> list[str]:
    sp, _, _, _ = _sp_tools()
    targets: list[str] = []
    # Si el apartado incluye una ecuación nueva "u = x^2 + y^2", su lado izquierdo es un objetivo natural
    eqs_local, _ = _extract_equations(asks)
    for eq in eqs_local:
        if isinstance(eq.lhs, sp.Symbol):
            targets.append(str(eq.lhs))
    for m in _ASK_VAR_RE.finditer(asks):
        for tok in re.split(r"\s*,\s*|\s+[ye]\s+", m[1]):
            t = tok.strip()
            if t and (t in known_syms or (t.lower() not in _STOP_WORDS and len(t) <= 3)):
                if t not in targets:
                    targets.append(t)
    return targets


def _solve_symbolic_system(
    equations: list[Any],
    known: dict[str, float],
    targets: list[str],
    part_source: str,
) -> tuple[dict[str, float], list[ExamStep]]:
    """Resuelve iterativamente por sustitución y SymPy ``solve`` (incluyendo despeje inverso y sistemas)."""
    sp, _, _, _ = _sp_tools()
    vals = dict(known)
    steps: list[ExamStep] = []
    target_set = set(targets)

    # 1) Sustitución iterativa + despeje de ecuaciones con 1 sola incógnita (hacia adelante o inverso)
    for _ in range(24):
        if target_set.issubset(vals.keys()):
            break
        progressed = False
        sym_subs = {sp.Symbol(k, real=True): sp.Float(v) for k, v in vals.items()}
        for eq in equations:
            free = [s for s in eq.free_symbols if str(s) not in vals]
            if len(free) != 1:
                continue
            unk = free[0]
            sub_eq = sp.Eq(eq.lhs.subs(sym_subs), eq.rhs.subs(sym_subs))
            try:
                sols = sp.solve(sub_eq, unk)
            except Exception:  # noqa: BLE001
                continue
            real_sols: list[float] = []
            for r in sols:
                try:
                    c = complex(r.evalf())
                except Exception:  # noqa: BLE001
                    continue
                if abs(c.imag) < 1e-9 and math.isfinite(c.real):
                    # Verificar residuo en la ecuación original sustituida (fail-closed)
                    res = complex((sub_eq.lhs - sub_eq.rhs).subs(unk, c.real).evalf())
                    if abs(res) < 1e-6 * max(1.0, abs(c.real)):
                        real_sols.append(float(c.real))
            # Preferir raíz única; si hay exactamente 1 positiva y 1 negativa y es magnitud física, solo aceptar si es única
            if len(real_sols) == 1:
                v = real_sols[0]
                vals[str(unk)] = v
                src = part_source if str(unk) in target_set else "cálculo previo"
                steps.append(ExamStep(
                    title=f"Resolver {unk} desde {eq.lhs} = {eq.rhs}",
                    formula=f"{eq.lhs} = {eq.rhs}",
                    result=f"{unk} = {v:.6g}",
                    source=src,
                ))
                progressed = True
        if not progressed:
            # 2) Intentar subsistema cerrado mínimo de ecuaciones simultáneas (p.ej. 2x2 o 3x3: 2x+y=10, x-y=2)
            from itertools import combinations

            active_pairs = []
            for eq in equations:
                free = frozenset(s for s in eq.free_symbols if str(s) not in vals)
                if free:
                    active_pairs.append((sp.Eq(eq.lhs.subs(sym_subs), eq.rhs.subs(sym_subs)), free))

            sub_to_solve: tuple[list[Any], list[Any]] | None = None
            for k in (2, 3, 4):
                cand_pairs = [p for p in active_pairs if len(p[1]) <= k]
                if len(cand_pairs) < k:
                    continue
                for comb in combinations(cand_pairs, k):
                    u = set().union(*(c[1] for c in comb))
                    if len(u) == k:
                        sub_to_solve = ([c[0] for c in comb], list(u))
                        break
                if sub_to_solve is not None:
                    break
            if sub_to_solve is None and active_pairs:
                all_u = set().union(*(p[1] for p in active_pairs))
                if 1 <= len(all_u) <= len(active_pairs) and len(all_u) <= 6:
                    sub_to_solve = ([p[0] for p in active_pairs], list(all_u))

            if sub_to_solve is not None:
                sub_eqs, sub_unks = sub_to_solve
                try:
                    sol_sys = sp.solve(sub_eqs, sub_unks, dict=True)
                except Exception:  # noqa: BLE001
                    sol_sys = []
                if len(sol_sys) == 1:
                    sol_map = sol_sys[0]
                    for sym, expr in sol_map.items():
                        try:
                            c = complex(expr.evalf())
                        except Exception:  # noqa: BLE001
                            continue
                        if abs(c.imag) < 1e-9 and math.isfinite(c.real):
                            vals[str(sym)] = float(c.real)
                            src = part_source if str(sym) in target_set else "cálculo previo"
                            steps.append(ExamStep(
                                title=f"Sistema de ecuaciones → {sym}",
                                formula="; ".join(f"{e.lhs} = {e.rhs}" for e in sub_eqs[:3]),
                                result=f"{sym} = {c.real:.6g}",
                                source=src,
                            ))
                            progressed = True
            if not progressed:
                break

    return vals, steps


def solve_exam_symbolic_chain(text: str, domain: str = "maths") -> ExamSolution | None:
    """Resuelve un enunciado con ecuaciones explícitas en N apartados encadenados; None si no aplica."""
    stem, found_parts = split_exam_parts(text)
    base_eqs, base_assigns = _extract_equations(stem or text)
    if not base_eqs:
        # Comprobar si al menos algún apartado introduce ecuaciones explícitas
        if not any(_extract_equations(p.asks)[0] for p in found_parts):
            return None

    equations = list(base_eqs)
    state = dict(base_assigns)
    inherited_notes: list[str] = [f"{k} = {v:g}" for k, v in base_assigns.items()]
    results: list[ExamPartResult] = []
    any_solved = False

    for p in found_parts:
        override = has_local_override(p.asks)
        local_eqs, local_assigns = _extract_equations(p.asks)
        work_eqs = list(equations)
        for eq in local_eqs:
            if eq not in work_eqs:
                work_eqs.append(eq)
                if not override:
                    equations.append(eq)

        # Si hay hipótesis local ("Si ahora w = 14..."), partir de los valores base/asignados localmente
        # para permitir inversión limpia sin conflicto con valores anteriores
        work_state = dict(local_assigns) if override else dict(state)
        if not override:
            work_state.update(local_assigns)
        all_syms = {str(s) for eq in work_eqs for s in eq.free_symbols} | set(work_state.keys())
        targets = _extract_targets(p.asks, all_syms)
        # Si es un sistema y pide variables nuevas, filtrar las ya asignadas localmente
        targets = [t for t in targets if t not in local_assigns] or targets
        inh = tuple(inherited_notes) if (inherited_notes and not override) else ()
        src = f"apartado {p.label})" if p.label else "motor simbólico"

        if not targets:
            results.append(ExamPartResult(
                label=p.label, asks=p.asks, solved=False, domain=domain,
                inherited=inh, error="No se identificó ninguna incógnita explícita en este apartado.",
            ))
            continue

        solved_vals, steps = _solve_symbolic_system(work_eqs, work_state, targets, src)
        missing = [t for t in targets if t not in solved_vals]
        if missing:
            results.append(ExamPartResult(
                label=p.label, asks=p.asks, solved=False, domain=domain,
                inherited=inh, error=f"No se pudo determinar {', '.join(missing)} de forma única.",
            ))
            continue

        any_solved = True
        qs = tuple(
            ExamQuantity(k, k, solved_vals[k], source=src)
            for k in targets
        )
        if not override:
            state.update(solved_vals)
            for q in qs:
                inherited_notes.append(f"{q.label} = {q.formatted()}")
        summary = "; ".join(f"{q.label} = {q.formatted()}" for q in qs)
        results.append(ExamPartResult(
            label=p.label, asks=p.asks, solved=True, domain=domain,
            summary=summary, values=qs, steps=tuple(steps), inherited=inh,
        ))

    return ExamSolution(domain, tuple(results)) if any_solved else None


__all__ = ["solve_exam_symbolic_chain"]
