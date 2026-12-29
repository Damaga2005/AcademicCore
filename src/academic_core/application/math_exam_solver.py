# SPDX-License-Identifier: MIT
"""Resolución tipo examen para Matemáticas: cálculos previos encadenados y apartados a) -> b) -> c).

Todas las cuentas pasan por el motor real de Matemáticas (``application.math_solver`` y
``application.math_detect``). Si un apartado no se reconoce o no se puede verificar, falla cerrado.
"""

from __future__ import annotations

import math
import re

from academic_core.application import math_detect as MD
from academic_core.application import math_solver as MS
from academic_core.application.deductive_chain import Law, deduce
from academic_core.application.exam_solver import (
    ExamPartResult,
    ExamQuantity,
    ExamSolution,
    ExamStep,
    split_exam_parts,
)
from academic_core.errors import AcademicCoreError

# Leyes deductivas de Probabilidad y Estadística (PPE)
_PROB_LAWS: tuple[Law, ...] = (
    Law("prob_total", "Teorema de la probabilidad total", ("P_A", "P_B_A", "P_B_nA"), "P_B", "P(B)", "",
        "P(B) = P(B|A)·P(A) + P(B|¬A)·(1 − P(A))",
        lambda s: s["P_B_A"] * s["P_A"] + s["P_B_nA"] * (1.0 - s["P_A"]) if all(0.0 <= s[k] <= 1.0 for k in ("P_A", "P_B_A", "P_B_nA")) else None),
    Law("bayes", "Teorema de Bayes", ("P_A", "P_B_A", "P_B"), "P_A_B", "P(A|B)", "",
        "P(A|B) = P(B|A)·P(A) / P(B)",
        lambda s: (s["P_B_A"] * s["P_A"]) / s["P_B"] if s["P_B"] > 0 else None),
    Law("binom_mean", "Esperanza de la Binomial B(n, p)", ("n_bin", "p_bin"), "E_X", "E[X]", "",
        "E[X] = n · p",
        lambda s: s["n_bin"] * s["p_bin"] if s["n_bin"] >= 1 and 0.0 <= s["p_bin"] <= 1.0 else None),
    Law("binom_var", "Varianza de la Binomial B(n, p)", ("n_bin", "p_bin"), "Var_X", "Var(X)", "",
        "Var(X) = n · p · (1 − p)",
        lambda s: s["n_bin"] * s["p_bin"] * (1.0 - s["p_bin"]) if s["n_bin"] >= 1 and 0.0 <= s["p_bin"] <= 1.0 else None),
    Law("sigma_from_var", "Desviación típica σ", ("Var_X",), "sigma_X", "σ", "",
        "σ = √Var(X)",
        lambda s: math.sqrt(s["Var_X"]) if s["Var_X"] >= 0 else None),
    Law("binom_pmf", "Probabilidad exacta P(X = k) en Binomial", ("n_bin", "p_bin", "k_bin"), "P_X_k", "P(X=k)", "",
        "P(X = k) = C(n, k)·p^k·(1 − p)^(n − k)",
        lambda s: math.comb(int(round(s["n_bin"])), int(round(s["k_bin"]))) * (s["p_bin"] ** int(round(s["k_bin"]))) * ((1.0 - s["p_bin"]) ** (int(round(s["n_bin"])) - int(round(s["k_bin"]))))
        if 0 <= int(round(s["k_bin"])) <= int(round(s["n_bin"])) and 0.0 <= s["p_bin"] <= 1.0 else None),
    Law("poisson_pmf", "Probabilidad exacta P(X = k) en Poisson(λ)", ("lam_p", "k_p"), "P_pois_k", "P(X=k)", "",
        "P(X = k) = e^(−λ)·λ^k / k!",
        lambda s: math.exp(-s["lam_p"]) * (s["lam_p"] ** int(round(s["k_p"]))) / math.factorial(int(round(s["k_p"])))
        if s["lam_p"] > 0 and 0 <= int(round(s["k_p"])) <= 100 else None),
)

_FUNC_RE = re.compile(r"\b([fgh])\s*\(\s*([a-zA-Z])\s*\)\s*=\s*([^,.;?\n]+)")
_AT_X_RE = re.compile(r"(?i)\ben\s+([a-zA-Z])\s*=\s*([-+]?\d+(?:[.,]\d+)?(?:/\d+)?)")
_BOUNDS_RE = re.compile(
    r"(?i)(?:entre|desde|en\s+\[)\s*([-+]?\d+(?:[.,]\d+)?(?:/\d+)?)\s*(?:y|hasta|,)\s*([-+]?\d+(?:[.,]\d+)?(?:/\d+)?)"
)
_MAT_RE = re.compile(r"\b([A-Z])\s*=\s*(\[\[.+?\]\])")
_VEC_RE = re.compile(r"\b([a-z])\s*=\s*(\[[^\[\]]+\])")


def _extract_prob_known(text: str, base: dict[str, float]) -> dict[str, float]:
    """Extrae probabilidades P(A), P(B|A), P(B|Ac/¬A) con cualquier letra de suceso, y parámetros Binomial/Poisson."""
    out = dict(base)
    # 1) Condicional complementaria: P(X|Yc), P(X|Y'), P(X|¬Y), P(X|no Y)
    if m := re.search(
        r"(?i)\bP\s*\(\s*([A-Za-z]\w*)\s*\|\s*(?:(?:¬|no\s+)([A-Za-z]\w*)|([A-Za-z]\w*)(?:c|'|̅))\s*\)\s*=\s*([0-9]+(?:[.,][0-9]+)?)\s*(%)?",
        text,
    ):
        val = float(m[4].replace(",", "."))
        if m[5] == "%" or val > 1.0:
            val /= 100.0
        out["P_B_nA"] = val
        ev_b = m[1]
        ev_a = m[2] or m[3]
        # Buscar P(ev_b | ev_a) y P(ev_a) con esas mismas letras
        if m2 := re.search(rf"(?i)\bP\s*\(\s*{re.escape(ev_b)}\s*\|\s*{re.escape(ev_a)}\s*\)\s*=\s*([0-9]+(?:[.,][0-9]+)?)\s*(%)?", text):
            v2 = float(m2[1].replace(",", "."))
            if m2[2] == "%" or v2 > 1.0:
                v2 /= 100.0
            out["P_B_A"] = v2
        if m3 := re.search(rf"(?i)\bP\s*\(\s*{re.escape(ev_a)}\s*\)\s*=\s*([0-9]+(?:[.,][0-9]+)?)\s*(%)?", text):
            v3 = float(m3[1].replace(",", "."))
            if m3[2] == "%" or v3 > 1.0:
                v3 /= 100.0
            out["P_A"] = v3

    # 2) Binomial B(n, p) o explícito n = ..., p = ..., k = ...
    if mb := re.search(r"(?i)\bB(?:inomial)?\s*\(\s*(\d+)\s*[,;]\s*([0-9]+(?:[.,][0-9]+)?)\s*\)", text):
        out["n_bin"] = float(mb[1])
        out["p_bin"] = float(mb[2].replace(",", "."))
    if mk := re.search(r"(?i)\bP\s*\(\s*X\s*=\s*(\d+)\s*\)", text):
        out["k_bin"] = float(mk[1])
        out["k_p"] = float(mk[1])
    if mp := re.search(r"(?i)\bPois(?:son)?\s*\(\s*(?:[λlambda]+\s*=\s*)?([0-9]+(?:[.,][0-9]+)?)\s*\)", text):
        out["lam_p"] = float(mp[1].replace(",", "."))
    elif ml := re.search(r"(?i)(?:λ|lambda)\s*=\s*([0-9]+(?:[.,][0-9]+)?)", text):
        if "poisson" in text.lower():
            out["lam_p"] = float(ml[1].replace(",", "."))
    return out


def _detect_prob_targets(asks: str) -> list[str]:
    low = asks.lower()
    targets: list[str] = []
    if re.search(r"\bbayes\b|a\s+posteriori|\bp\s*\(\s*[a-z]\w*\s*\|\s*[a-z]\w*\s*\)", low):
        targets.append("P_A_B")
    elif re.search(r"probabilidad\s+total|\bp\s*\(\s*[a-z]\w*\s*\)", low):
        targets.append("P_B")
    if re.search(r"\besperanza\b|\bmedia\b|\bvalor\s+esperado\b|\be\s*\[\s*x\s*\]", low):
        targets.append("E_X")
    if re.search(r"\bvarianza\b|\bvar\s*\(\s*x\s*\)", low):
        targets.append("Var_X")
    if re.search(r"desviaci[oó]n\s+t[ií]pica|\bsigma\b|σ", low):
        targets.append("sigma_X")
    if re.search(r"\bp\s*\(\s*x\s*=\s*\d+\s*\)", low):
        if "poisson" in low:
            targets.append("P_pois_k")
        else:
            targets.append("P_X_k")
    return targets


def _clean_num(s: str) -> str:
    return s.strip().replace(",", ".")


def _steps_from_math(solved: MS.Solved, source: str = "motor") -> list[ExamStep]:
    out: list[ExamStep] = []
    for st in solved.steps:
        out.append(ExamStep(
            title=str(st.get("title") or st.get("rule") or solved.op),
            formula=str(st.get("before") or ""),
            substitution=str(st.get("why") or ""),
            result=str(st.get("after") or st.get("text") or ""),
            source=source,
        ))
    if not out and solved.rows:
        out.append(ExamStep(
            title=solved.op,
            result="; ".join(f"{r.get('label', '')}: {r.get('text', '')}".strip(": ") for r in solved.rows[:4]),
            source=source,
        ))
    return out


def _primary_text(solved: MS.Solved) -> str:
    for r in solved.rows:
        txt = str(r.get("text") or "").strip()
        if txt:
            return txt
    return ""


_SUP_MAP = str.maketrans({"²": "**2", "³": "**3", "⁴": "**4", "·": "*", "−": "-", "^": "**"})


def _to_ascii_expr(s: str) -> str:
    return s.translate(_SUP_MAP).strip()


def _eval_expr(expr_str: str, var: str, point_str: str) -> tuple[str, float | None]:
    """Evalúa simbólicamente con SymPy una expresión producida por MathLab en var=point."""
    import sympy as sp

    sym = sp.Symbol(var)
    ex = sp.sympify(_to_ascii_expr(expr_str))
    pt = sp.sympify(_clean_num(point_str))
    val = sp.simplify(ex.subs(sym, pt))
    try:
        num = float(val.evalf())
    except (TypeError, ValueError):
        num = None
    return str(val), num


def _solve_tangent_or_normal(
    expr: str, var: str, x0_str: str, normal: bool, label: str, inherited: tuple[str, ...]
) -> ExamPartResult | None:
    """Resuelve en varios pasos previos: f(x0) -> f'(x) -> m=f'(x0) -> recta tangente/normal."""
    import sympy as sp

    steps: list[ExamStep] = []
    try:
        y0_str, y0_num = _eval_expr(expr, var, x0_str)
    except Exception:  # noqa: BLE001
        return None
    steps.append(ExamStep(
        title=f"Evaluar f({x0_str})",
        formula=f"f({var}) = {expr}",
        substitution=f"{var} = {x0_str}",
        result=f"f({x0_str}) = {y0_str}",
        source="cálculo previo",
    ))

    try:
        der = MS.solve("derivar", {"expr": expr, "var": var})
    except AcademicCoreError:
        return None
    fp_str = _primary_text(der)
    if not fp_str:
        return None
    steps.extend(_steps_from_math(der, source="cálculo previo"))

    try:
        m_str, m_num = _eval_expr(fp_str, var, x0_str)
    except Exception:  # noqa: BLE001
        return None
    steps.append(ExamStep(
        title=f"Pendiente en {var} = {x0_str}",
        formula=f"m = f'({x0_str})",
        substitution=f"f'({var}) = {fp_str}",
        result=f"m = {m_str}",
        source="cálculo previo",
    ))

    x_sym = sp.Symbol(var)
    x0_sym = sp.sympify(_clean_num(x0_str))
    y0_sym = sp.sympify(y0_str)
    m_sym = sp.sympify(m_str)
    if normal:
        if m_sym == 0:
            eq_str = f"{var} = {x0_str}"
            formula = f"{var} = x_0 (pendiente tangente nula)"
        else:
            rhs = sp.simplify(y0_sym - (x_sym - x0_sym) / m_sym)
            eq_str = f"y = {rhs}"
            formula = f"y = f({x0_str}) - (1/m)·({var} - {x0_str})"
    else:
        rhs = sp.simplify(y0_sym + m_sym * (x_sym - x0_sym))
        eq_str = f"y = {rhs}"
        formula = f"y = f({x0_str}) + m·({var} - {x0_str})"

    kind = "Recta normal" if normal else "Recta tangente"
    src = f"apartado {label})" if label else "motor"
    steps.append(ExamStep(title=kind, formula=formula, substitution=f"y_0={y0_str}, m={m_str}", result=eq_str, source=src))
    vals = (
        ExamQuantity("y0", f"f({x0_str})", y0_num if y0_num is not None else y0_str, source="cálculo previo"),
        ExamQuantity("df", f"f'({var})", fp_str, source="cálculo previo"),
        ExamQuantity("m", "Pendiente", m_num if m_num is not None else m_str, source="cálculo previo"),
        ExamQuantity("recta", kind, eq_str, source=src),
    )
    return ExamPartResult(
        label=label, asks=f"{kind} en {var} = {x0_str}", solved=True, domain="maths",
        summary=f"{kind}: {eq_str} (f({x0_str}) = {y0_str}, m = {m_str})",
        values=vals, steps=tuple(steps), inherited=inherited,
    )


def _solve_extrema(expr: str, var: str, label: str, inherited: tuple[str, ...]) -> ExamPartResult | None:
    """Resuelve en cadena: f'(x) -> raíces f'(x)=0 -> f''(x) -> clasificación de extremos."""
    import sympy as sp

    steps: list[ExamStep] = []
    try:
        der1 = MS.solve("derivar", {"expr": expr, "var": var})
    except AcademicCoreError:
        return None
    fp_str = _primary_text(der1)
    if not fp_str:
        return None
    steps.extend(_steps_from_math(der1, source="cálculo previo"))

    try:
        der2 = MS.solve("derivar", {"expr": _to_ascii_expr(fp_str).replace("**", "^"), "var": var})
    except AcademicCoreError:
        return None
    fpp_str = _primary_text(der2)
    steps.extend(_steps_from_math(der2, source="cálculo previo"))

    sym = sp.Symbol(var)
    try:
        f_sym = sp.sympify(_to_ascii_expr(expr))
        fp_sym = sp.sympify(_to_ascii_expr(fp_str))
        fpp_sym = sp.sympify(_to_ascii_expr(fpp_str)) if fpp_str else sp.diff(fp_sym, sym)
        crit = sp.solve(sp.Eq(fp_sym, 0), sym)
    except Exception:  # noqa: BLE001
        return None

    real_crit = []
    for c in crit:
        if c.is_real is False:
            continue
        try:
            c_val = complex(c.evalf())
            if abs(c_val.imag) > 1e-10:
                continue
        except (TypeError, ValueError):
            continue
        real_crit.append(sp.simplify(c))

    src = f"apartado {label})" if label else "motor"
    steps.append(ExamStep(
        title="Puntos críticos f'(x) = 0",
        formula=f"{fp_str} = 0",
        result=", ".join(f"{var} = {c}" for c in real_crit) if real_crit else "Sin puntos críticos reales",
        source="cálculo previo",
    ))

    classified: list[str] = []
    quantities: list[ExamQuantity] = [
        ExamQuantity("df", f"f'({var})", fp_str, source="cálculo previo"),
        ExamQuantity("d2f", f"f''({var})", fpp_str or str(fpp_sym), source="cálculo previo"),
    ]
    for idx, c in enumerate(real_crit, 1):
        yc = sp.simplify(f_sym.subs(sym, c))
        d2c = sp.simplify(fpp_sym.subs(sym, c))
        try:
            d2_num = float(d2c.evalf())
        except (TypeError, ValueError):
            d2_num = 0.0
        kind = "mínimo local" if d2_num > 0 else "máximo local" if d2_num < 0 else "punto estacionario (f''=0)"
        desc = f"{var}={c} -> f({c})={yc} ({kind})"
        classified.append(desc)
        steps.append(ExamStep(
            title=f"Clasificar punto crítico {idx}",
            formula=f"f''({c}) = {d2c}",
            result=desc,
            source=src,
        ))
        quantities.append(ExamQuantity(f"crit_{idx}", f"Extremo {idx}", desc, source=src))

    summary = "; ".join(classified) if classified else "Sin extremos reales"
    return ExamPartResult(
        label=label, asks="Extremos y puntos críticos", solved=True, domain="maths",
        summary=summary, values=tuple(quantities), steps=tuple(steps), inherited=inherited,
    )


def _solve_matrix_chain(asks: str, ctx: dict[str, str], label: str, inherited: tuple[str, ...]) -> ExamPartResult | None:
    """Cadena matricial: A (y opcionalmente b) -> det(A) -> A^-1 -> x = A^-1·b."""
    low = asks.lower()
    if not re.search(r"determinante|det\b|inversa|a\^-1|a⁻¹|sistema|a·x|ax\s*=\s*b", low):
        return None
    mat_str = ctx.get("mat_A")
    if not mat_str:
        return None
    import ast
    import sympy as sp

    try:
        mat = sp.Matrix(ast.literal_eval(mat_str))
    except Exception:  # noqa: BLE001
        return None
    if mat.rows != mat.cols:
        return None

    src = f"apartado {label})" if label else "motor"
    steps: list[ExamStep] = []
    qs: list[ExamQuantity] = []

    det_val = sp.simplify(mat.det())
    det_step_src = "cálculo previo" if re.search(r"inversa|sistema|a·x|ax", low) else src
    steps.append(ExamStep(title="Determinante det(A)", formula="det(A)", result=f"det(A) = {det_val}", source=det_step_src))
    try:
        det_num = float(det_val.evalf())
    except (TypeError, ValueError):
        det_num = None
    qs.append(ExamQuantity("det", "det(A)", det_num if det_num is not None else str(det_val), source=det_step_src))

    if re.search(r"inversa|a\^-1|a⁻¹|sistema|a·x|ax\s*=\s*b", low):
        if det_val == 0:
            return ExamPartResult(
                label=label, asks=asks, solved=False, domain="maths",
                steps=tuple(steps), inherited=inherited,
                error="det(A) = 0: la matriz es singular y no tiene inversa.",
            )
        inv = mat.inv()
        inv_txt = str(inv.tolist())
        inv_src = "cálculo previo" if re.search(r"sistema|a·x|ax\s*=\s*b", low) else src
        steps.append(ExamStep(title="Matriz inversa A⁻¹", formula="A⁻¹ = adj(A)/det(A)", result=inv_txt, source=inv_src))
        qs.append(ExamQuantity("inv", "A⁻¹", inv_txt, source=inv_src))

        if re.search(r"sistema|a·x|ax\s*=\s*b", low) and "vec_b" in ctx:
            try:
                b_vec = sp.Matrix(ast.literal_eval(ctx["vec_b"]))
                x_vec = inv * b_vec
                x_txt = str([str(sp.simplify(v)) for v in x_vec])
                steps.append(ExamStep(title="Solución del sistema A·x = b", formula="x = A⁻¹·b", result=f"x = {x_txt}", source=src))
                qs.append(ExamQuantity("x", "x", x_txt, source=src))
            except Exception:  # noqa: BLE001
                return None

    summary = "; ".join(f"{q.label} = {q.formatted()}" for q in qs)
    return ExamPartResult(
        label=label, asks=asks, solved=True, domain="maths",
        summary=summary, values=tuple(qs), steps=tuple(steps), inherited=inherited,
    )


def _solve_prob_chain(asks: str, full_text: str, label: str, inherited: tuple[str, ...]) -> ExamPartResult | None:
    low = asks.lower()
    if not re.search(r"bayes|probabilidad\s+total|binomial|poisson|esperanza|varianza|desviaci[oó]n|p\(a\|b\)|p\(b\)|p\(x\s*=\s*\d+\)", low):
        return None
    s = full_text.replace(",", ".")
    known: dict[str, float] = {}
    if m := re.search(r"P\(A\)\s*=\s*(\d+(?:\.\d+)?)", s, re.I):
        known["P_A"] = float(m[1])
    if m := re.search(r"P\(B\|A\)\s*=\s*(\d+(?:\.\d+)?)", s, re.I):
        known["P_B_A"] = float(m[1])
    if m := re.search(r"P\(B\|[¬!~]A\)\s*=\s*(\d+(?:\.\d+)?)", s, re.I):
        known["P_B_nA"] = float(m[1])
    if m := re.search(r"\bB\(\s*(\d+)\s*,\s*(\d+(?:\.\d+)?)\s*\)", s):
        known["n_bin"], known["p_bin"] = float(m[1]), float(m[2])
    else:
        if m := re.search(r"\bn\s*=\s*(\d+)\b", s):
            known["n_bin"] = float(m[1])
        if m := re.search(r"\bp\s*=\s*(\d+(?:\.\d+)?)\b", s):
            known["p_bin"] = float(m[1])
    if m := re.search(r"\b(?:P\(X\s*=\s*(\d+)\)|k\s*=\s*(\d+))\b", asks, re.I):
        kval = float(m[1] or m[2])
        known["k_bin"] = kval
        known["k_p"] = kval
    if m := re.search(r"(?:λ|lambda)\s*=\s*(\d+(?:\.\d+)?)", s, re.I):
        known["lam_p"] = float(m[1])

    targets: list[str] = []
    if re.search(r"probabilidad\s+total|\bp\(b\)", low):
        targets.append("P_B")
    if re.search(r"bayes|\bp\(a\|b\)", low):
        targets.append("P_A_B")
    if re.search(r"esperanza|media", low):
        targets.append("E_X")
    if re.search(r"varianza", low):
        targets.append("Var_X")
    if re.search(r"desviaci[oó]n", low):
        targets.append("sigma_X")
    if re.search(r"p\(x\s*=\s*\d+\)", low):
        targets.append("P_pois_k" if "lam_p" in known and "n_bin" not in known else "P_X_k")
    if not targets:
        return None
    src = f"apartado {label})" if label else "motor"
    ded = deduce(known, targets, _PROB_LAWS, part_source=src)
    if ded.missing or not ded.steps:
        return None
    summary = "; ".join(f"{q.label} = {q.formatted()}" for q in ded.quantities if q.key in ded.reached)
    return ExamPartResult(
        label=label, asks=asks, solved=True, domain="maths",
        summary=summary, values=ded.quantities, steps=ded.steps, inherited=inherited,
    )


_PROOF_THEOREM_MAP: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"(?i)\b(?:schwarz|clairaut|derivad[ae]s\s+creuad[ae]s|derivadas\s+cruzadas)\b"), "schwarz"),
    (re.compile(r"(?i)\b(?:multiplicador(?:e?s)?\s+de\s+lagrange|teorema\s+5\.?17|teorema\s+de\s+lagrange)\b"), "lagrange_teorema_5_17"),
    (re.compile(r"(?i)\b(?:funci[oó]n?\s+inversa|teorema\s+de\s+la\s+inversa)\b"), "funcion_inversa"),
    (re.compile(r"(?i)\b(?:funci[oó]n?\s+impl[ií]cita|teorema\s+de\s+la\s+impl[ií]cita)\b"), "funcion_implicita"),
    (re.compile(r"(?i)\b(?:prop(?:osici[oó]n?)?\s*3\.?15|parcial(?:e?s)?\s+cont[ií]nu[ae]s.*diferenciab)\b"), "prop_3_15"),
    (re.compile(r"(?i)\b(?:prop(?:osici[oó]n?)?\s*5\.?15|criteri(?:o)?\s+de\s+la\s+hessiana|hessiana\s+definida\s+positiva)\b"), "prop_5_15_hessiana"),
)

_PROOF_VERB_RE = re.compile(
    r"(?i)\b(?:demuestra|demostreu|demostrar|prueba\s+que|prova\s+que|verifica\s+la\s+identidad|comprueba\s+que|comproveu\s+que)\b"
)


def _try_formal_proof_or_identity(asks: str, label: str, inherited: tuple[str, ...]) -> ExamPartResult | None:
    """Resuelve demostraciones axiomáticas catalogadas o verifica identidades simbólicas exactas con SymPy (fail-closed)."""
    if not _PROOF_VERB_RE.search(asks):
        return None
    src = f"apartado {label})" if label else "demostrador"

    # 1) Demostraciones axiomáticas de Cálculo Vectorial (Pau Martín 2022, Cap. 9)
    for pat, th_id in _PROOF_THEOREM_MAP:
        if pat.search(asks):
            from academic_core.domain.circuits.mathlab.demostraciones_axiomaticas import demostracion_teorema

            dem = demostracion_teorema(th_id)
            steps = [ExamStep(title="Enunciado y lemas previos", formula=dem.enunciado, result="; ".join(dem.lemas_previos), source=src)]
            for idx, paso in enumerate(dem.pasos, start=1):
                steps.append(ExamStep(title=f"Paso axiomático {idx}", result=paso, source=src))
            steps.append(ExamStep(title="Conclusión", result=dem.conclusion, source=src))
            return ExamPartResult(
                label=label, asks=asks, solved=True, domain="maths",
                summary=f"{dem.nombre} — {dem.conclusion}",
                values=(ExamQuantity("teorema", dem.nombre, dem.conclusion, source=src),),
                steps=tuple(steps), inherited=inherited,
            )

    # 2) Verificación simbólica de identidad exacta: "Demuestra que <LHS> = <RHS>"
    m_id = re.search(r"(?i)(?:demuestra|demostreu|prueba|prova|comprueba|comproveu|verifica)\s+(?:la\s+identidad\s+)?(?:que\s+)?([^.;?\n]+?)\s*=\s*([^.;?\n]+)", asks)
    if m_id:
        import sympy as sp

        lhs_raw, rhs_raw = m_id[1].strip(), m_id[2].strip()
        try:
            lhs = sp.sympify(_to_ascii_expr(lhs_raw))
            rhs = sp.sympify(_to_ascii_expr(rhs_raw))
            diff = sp.simplify(sp.trigsimp(sp.expand(lhs - rhs)))
            if diff != 0:
                diff = sp.simplify(sp.cancel(sp.together(lhs - rhs)))
            if diff == 0:
                steps = (
                    ExamStep(title="Planteamiento de la identidad", formula=f"{lhs_raw} = {rhs_raw}", result=f"Diferencia: ({lhs}) − ({rhs})", source=src),
                    ExamStep(title="Simplificación simbólica exacta (SymPy)", formula="simplify(trigsimp(expand(LHS − RHS)))", result="0 (identidad verificada)", source=src),
                )
                return ExamPartResult(
                    label=label, asks=asks, solved=True, domain="maths",
                    summary=f"Identidad verificada simbólicamente: {lhs_raw} = {rhs_raw} (LHS − RHS = 0)",
                    values=(ExamQuantity("identidad", "LHS − RHS", "0 (Q.E.D.)", source=src),),
                    steps=steps, inherited=inherited,
                )
            return ExamPartResult(
                label=label, asks=asks, solved=False, domain="maths",
                inherited=inherited,
                error=f"Identidad no verificada simbólicamente (diferencia residual: {diff} ≠ 0).",
            )
        except Exception:  # noqa: BLE001
            return None
    return None


def _solve_math_part(asks: str, full_text: str, ctx: dict[str, str], label: str) -> ExamPartResult:
    low = asks.lower()
    inherited: list[str] = []

    if (proof_res := _try_formal_proof_or_identity(asks, label, tuple(inherited))) is not None:
        return proof_res

    if (pres := _solve_prob_chain(asks, full_text, label, tuple(inherited))) is not None:
        return pres

    if mm := _MAT_RE.search(asks):
        ctx[f"mat_{mm[1]}"] = mm[2].strip()
    if vm := _VEC_RE.search(asks):
        ctx[f"vec_{vm[1]}"] = vm[2].strip()
    if "mat_A" in ctx and not _MAT_RE.search(asks):
        inherited.append(f"A = {ctx['mat_A']}")
    if (mres := _solve_matrix_chain(asks, ctx, label, tuple(inherited))) is not None:
        return mres

    # 1) Actualizar/extraer función local si el apartado la define
    fm = _FUNC_RE.search(asks)
    if fm:
        ctx["expr"] = fm[3].strip()
        ctx["var"] = fm[2].strip()
    elif "expr" in ctx:
        inherited.append(f"f({ctx['var']}) = {ctx['expr']}")

    # 2) Patrones multi-paso clásicos de examen
    if "expr" in ctx:
        expr, var = ctx["expr"], ctx.get("var", "x")
        if re.search(r"\brecta\s+(tangente|normal)\b", low):
            am = _AT_X_RE.search(asks) or _AT_X_RE.search(full_text)
            if am:
                res = _solve_tangent_or_normal(
                    expr, var, am[2], normal=("normal" in low), label=label, inherited=tuple(inherited),
                )
                if res is not None:
                    for q in res.values:
                        if q.key == "df":
                            ctx["df"] = str(q.value)
                    return res
            elif re.search(r"punto\s+de\s+inflexi[oó]n", low):
                # Cadena de 5 pasos sin dar x0: f'(x) -> f''(x) -> f''(x)=0 -> x0 -> f(x0), f'(x0) -> recta
                import sympy as sp

                try:
                    d1 = MS.solve("derivar", {"expr": expr, "var": var})
                    fp_str = _primary_text(d1)
                    d2 = MS.solve("derivar", {"expr": _to_ascii_expr(fp_str).replace("**", "^"), "var": var}) if fp_str else None
                    fpp_str = _primary_text(d2) if d2 else ""
                    if fp_str and fpp_str:
                        sym = sp.Symbol(var)
                        roots = [sp.simplify(r) for r in sp.solve(sp.Eq(sp.sympify(_to_ascii_expr(fpp_str)), 0), sym) if r.is_real is not False]
                        if len(roots) == 1:
                            x0_str = str(roots[0])
                            res = _solve_tangent_or_normal(
                                expr, var, x0_str, normal=("normal" in low), label=label, inherited=tuple(inherited),
                            )
                            if res is not None:
                                pre = (
                                    ExamStep(title=f"Segunda derivada f''({var})", formula=f"f'({var}) = {fp_str}", result=f"f''({var}) = {fpp_str}", source="cálculo previo"),
                                    ExamStep(title="Hallar punto de inflexión f''(x) = 0", formula=f"{fpp_str} = 0", result=f"{var}_0 = {x0_str}", source="cálculo previo"),
                                )
                                ctx["df"], ctx["d2f"] = fp_str, fpp_str
                                return ExamPartResult(
                                    label=res.label, asks=asks, solved=True, domain="maths",
                                    summary=f"Inflexión en {var}={x0_str}; {res.summary}",
                                    values=(ExamQuantity("x_inf", "x_inflexión", float(roots[0].evalf()), source="cálculo previo"), *res.values),
                                    steps=(*pre, *res.steps), inherited=res.inherited,
                                )
                except Exception:  # noqa: BLE001
                    pass

        if re.search(r"\b(extremos?|puntos?\s+cr[ií]ticos?|m[aá]ximos?\s+y\s+m[ií]nimos?)\b", low):
            res = _solve_extrema(expr, var, label, tuple(inherited))
            if res is not None:
                for q in res.values:
                    if q.key in ("df", "d2f"):
                        ctx[q.key] = str(q.value)
                # Si el mismo apartado también pide la integral / área definida, encadenarla en el mismo apartado
                if re.search(r"\bintegral\b|\b[aá]rea\b", low) and (bm := _BOUNDS_RE.search(asks)):
                    ig_guesses = MD.detect(f"integral definida de {expr} entre {bm[1]} y {bm[2]}")
                    if ig_guesses:
                        try:
                            ig = MS.solve(ig_guesses[0].op, ig_guesses[0].entry)
                            ig_txt = _primary_text(ig)
                            if ig_txt:
                                src = f"apartado {label})" if label else "motor"
                                return ExamPartResult(
                                    label=res.label, asks=asks, solved=True, domain="maths",
                                    summary=f"{res.summary}; Integral[{bm[1]}, {bm[2]}] = {ig_txt}",
                                    values=(*res.values, ExamQuantity("integral", "Integral", ig_txt, source=src)),
                                    steps=(*res.steps, *_steps_from_math(ig, source=src)),
                                    inherited=res.inherited,
                                )
                        except AcademicCoreError:
                            pass
                return res

        if re.search(r"\bsegunda\s+derivada\b|\bf''\b", low):
            base_expr = ctx.get("df")
            pre_steps: list[ExamStep] = []
            if not base_expr:
                try:
                    d1 = MS.solve("derivar", {"expr": expr, "var": var})
                    base_expr = _primary_text(d1)
                    if base_expr:
                        ctx["df"] = base_expr
                        pre_steps = _steps_from_math(d1, source="cálculo previo")
                except AcademicCoreError:
                    base_expr = None
            else:
                inherited.append(f"f'({var}) = {base_expr}")
            if base_expr:
                try:
                    d2 = MS.solve("derivar", {"expr": base_expr, "var": var})
                    d2_txt = _primary_text(d2)
                    if d2_txt:
                        ctx["d2f"] = d2_txt
                        src = f"apartado {label})" if label else "motor"
                        return ExamPartResult(
                            label=label, asks=asks, solved=True, domain="maths",
                            summary=f"f''({var}) = {d2_txt}",
                            values=(ExamQuantity("d2f", f"f''({var})", d2_txt, source=src),),
                            steps=tuple(pre_steps + _steps_from_math(d2, source=src)),
                            inherited=tuple(inherited),
                        )
                except AcademicCoreError:
                    pass

        if re.search(r"\bderivada\b|\bf'\b", low) and not re.search(r"\bintegral\b", low):
            try:
                d1 = MS.solve("derivar", {"expr": expr, "var": var})
                d1_txt = _primary_text(d1)
                if d1_txt:
                    ctx["df"] = d1_txt
                    src = f"apartado {label})" if label else "motor"
                    steps = _steps_from_math(d1, source=src)
                    vals = [ExamQuantity("df", f"f'({var})", d1_txt, source=src)]
                    summary = f"f'({var}) = {d1_txt}"
                    am = _AT_X_RE.search(asks)
                    if am:
                        ev_str, ev_num = _eval_expr(d1_txt, var, am[2])
                        steps.append(ExamStep(
                            title=f"Evaluar f'({am[2]})", formula=f"f'({var}) = {d1_txt}",
                            substitution=f"{var} = {am[2]}", result=ev_str, source=src,
                        ))
                        vals.append(ExamQuantity("df_at", f"f'({am[2]})", ev_num if ev_num is not None else ev_str, source=src))
                        summary += f"; f'({am[2]}) = {ev_str}"
                    return ExamPartResult(
                        label=label, asks=asks, solved=True, domain="maths",
                        summary=summary, values=tuple(vals), steps=tuple(steps), inherited=tuple(inherited),
                    )
            except AcademicCoreError:
                pass

        if re.search(r"\bintegral\b|\b[aá]rea\s+bajo\b", low):
            bm = _BOUNDS_RE.search(asks)
            try:
                if bm:
                    ig = MS.solve("integrar_definida", {"expr": expr, "var": var, "a": _clean_num(bm[1]), "b": _clean_num(bm[2])})
                else:
                    ig = MS.solve("integrar", {"expr": expr, "var": var})
                ig_txt = _primary_text(ig)
                if ig_txt:
                    src = f"apartado {label})" if label else "motor"
                    return ExamPartResult(
                        label=label, asks=asks, solved=True, domain="maths",
                        summary=f"Integral = {ig_txt}",
                        values=(ExamQuantity("integral", "Integral", ig_txt, source=src),),
                        steps=tuple(_steps_from_math(ig, source=src)),
                        inherited=tuple(inherited),
                    )
            except AcademicCoreError:
                pass

    # 3) Respaldo general: detector + motor real de Matemáticas
    for candidate in (asks, full_text):
        guesses = MD.detect(candidate)
        if not guesses:
            continue
        g = guesses[0]
        try:
            solved = MS.solve(g.op, g.entry)
        except AcademicCoreError:
            continue
        txt = _primary_text(solved)
        if txt:
            src = f"apartado {label})" if label else "motor"
            qs = tuple(
                ExamQuantity(f"r_{i}", str(r.get("label") or g.op), str(r.get("text") or ""), source=src)
                for i, r in enumerate(solved.rows[:6])
                if str(r.get("text") or "").strip()
            )
            return ExamPartResult(
                label=label, asks=asks, solved=True, domain="maths",
                summary=txt, values=qs, steps=tuple(_steps_from_math(solved, source=src)),
                inherited=tuple(inherited),
            )

    return ExamPartResult(
        label=label, asks=asks, solved=False, domain="maths",
        inherited=tuple(inherited), error="No se pudo resolver este apartado en el motor de Matemáticas.",
    )


def solve_exam_math(text: str) -> ExamSolution:
    """Resuelve un enunciado de Matemáticas (uno o varios apartados encadenados) con traza paso a paso."""
    stem, found_parts = split_exam_parts(text)
    ctx: dict[str, str] = {}
    if fm := _FUNC_RE.search(stem or text):
        ctx["expr"] = fm[3].strip()
        ctx["var"] = fm[2].strip()
    if mm := _MAT_RE.search(stem or text):
        ctx[f"mat_{mm[1]}"] = mm[2].strip()
    if vm := _VEC_RE.search(stem or text):
        ctx[f"vec_{vm[1]}"] = vm[2].strip()

    prob_known = _extract_prob_known(stem or text, {})
    prob_inherited: list[str] = []
    results: list[ExamPartResult] = []
    for p in found_parts:
        local_prob = _extract_prob_known(p.asks, prob_known)
        prob_targets = _detect_prob_targets(p.asks)
        if prob_targets and any(k in local_prob for k in ("P_A", "n_bin", "lam_p")):
            # Ajustar target P_X_k vs P_pois_k según los datos disponibles
            adj_targets = [
                ("P_pois_k" if t == "P_X_k" and "lam_p" in local_prob and "n_bin" not in local_prob else t)
                for t in prob_targets
            ]
            src = f"apartado {p.label})" if p.label else "motor"
            ded = deduce(local_prob, adj_targets, _PROB_LAWS, part_source=src)
            if not ded.missing and ded.steps:
                inh = tuple(prob_inherited)
                summary = "; ".join(f"{q.label} = {q.formatted()}" for q in ded.quantities if q.key in ded.reached)
                for q in ded.quantities:
                    if isinstance(q.value, (int, float)):
                        prob_known[q.key] = float(q.value)
                    if q.key in ded.reached:
                        prob_inherited.append(f"{q.label} = {q.formatted()}")
                results.append(ExamPartResult(
                    label=p.label, asks=p.asks, solved=True, domain="maths",
                    summary=summary, values=ded.quantities, steps=ded.steps, inherited=inh,
                ))
                continue
        results.append(_solve_math_part(p.asks, p.text, ctx, p.label))
    return ExamSolution("maths", tuple(results))


__all__ = ["solve_exam_math"]
