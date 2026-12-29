# SPDX-License-Identifier: MIT
"""Resolución tipo examen para Circuitos: cálculos previos encadenados y apartados a) -> b) -> c).

Usa los calculadores reales de ``application.circuit_tools`` y ``application.statement_tools``.
Cuando un apartado necesita magnitudes intermedias (p. ej. Vth y Rth antes de calcular la carga
o la máxima potencia, o Γ_L antes de ROE/pérdidas de retorno, o punto Q antes de ganancia),
calcula cada paso previo y los entrega en orden. Si faltan datos, falla cerrado.
"""

from __future__ import annotations

import math
import re

from academic_core.application import circuit_tools as CT
from academic_core.application import statement_tools as ST
from academic_core.application.exam_solver import (
    ExamPartResult,
    ExamQuantity,
    ExamSolution,
    ExamStep,
    has_local_override,
    split_exam_parts,
)

_NAMED_VAL = re.compile(
    r"\b(V_?(?:in|dd|th|cc|s|fs|g|ref)|R_?(?:1|2|th|L|D|S|g)?|Z_?(?:0|L)|C|L|f|I_?(?:D|L)?|K|V_?(?:th|t|T))\s*=\s*"
    r"([-+]?\d+(?:[.,]\d+)?\s*(?:[pnuµμmkMG]?Hz|[pnuµμmkMG]?[ΩωVFHA]|mA/V[²2]|mm[²2]|dB|m)?)",
    re.I,
)


def _extract_named(text: str) -> dict[str, str]:
    found: dict[str, str] = {}
    for m in _NAMED_VAL.finditer(text):
        key = m[1].replace("_", "").lower()
        val = m[2].strip().replace(",", ".")
        found[key] = val
    return found


def _steps_from_tool(tool_id: str, out: CT.Result, source: str) -> list[ExamStep]:
    steps: list[ExamStep] = []
    for st in out.steps:
        if isinstance(st, dict):
            steps.append(ExamStep(
                title=str(st.get("title") or st.get("label") or tool_id),
                formula=str(st.get("formula") or out.formula),
                substitution=str(st.get("before") or ""),
                result=str(st.get("after") or ""),
                source=source,
            ))
        else:
            steps.append(ExamStep(title=tool_id, formula=out.formula, result=str(st), source=source))
    if not steps and out.values:
        steps.append(ExamStep(
            title=tool_id,
            formula=out.formula,
            result="; ".join(f"{v['name']} = {v['value']}" for v in out.values[:5]),
            source=source,
        ))
    return steps


def _quantities_from_tool(out: CT.Result, source: str) -> list[ExamQuantity]:
    return [
        ExamQuantity(key=v["key"], label=v["name"], value=v["value"].replace("\u202f", " "), source=source)
        for v in out.values
    ]


def _run_tool(tool_id: str, values: dict[str, str]) -> CT.Result | None:
    blank = {f["name"]: "" for f in CT.form(CT.home(tool_id), tool_id, None)}
    given = {k: values.get(k, "") for k in blank}
    out = CT.run(tool_id, given)
    return None if out.error else out


def _solve_thevenin_chain(asks: str, params: dict[str, str], label: str, inherited: tuple[str, ...]) -> ExamPartResult | None:
    """Cadena: (Vin, R1, R2) -> Vth (divisor) + Rth (paralelo) -> carga / máxima potencia (thevenin-carga)."""
    low = asks.lower()
    if not re.search(r"th[eé]venin|m[aá]xima potencia|potencia en (?:la )?carga|corriente en (?:la )?carga|tensi[oó]n en (?:la )?carga|r_?l", low):
        return None
    steps: list[ExamStep] = []
    qs: list[ExamQuantity] = []

    vth = params.get("vth")
    rth = params.get("rth")
    if not vth and all(k in params for k in ("vin", "r1", "r2")):
        d_out = _run_tool("divisor", {"vin": params["vin"], "r1": params["r1"], "r2": params["r2"]})
        if d_out is None:
            return None
        vout = next((v["value"].replace("\u202f", " ") for v in d_out.values if v["key"] in ("Vo", "Vout", "vout")), None)
        if not vout:
            return None
        vth = vout
        params["vth"] = vth
        steps.extend(_steps_from_tool("divisor", d_out, source="cálculo previo"))
        qs.append(ExamQuantity("Vth", "V_th", vth, source="cálculo previo"))

    if not rth and all(k in params for k in ("r1", "r2")):
        p_out = _run_tool("serie-paralelo", {"elemento": "R", "conexion": "paralelo", "valores": f"{params['r1']}; {params['r2']}"})
        if p_out is None:
            return None
        req = next((v["value"].replace("\u202f", " ") for v in p_out.values if v["key"] in ("Req", "R_eq", "Rp", "equivalente", "X_eq")), None)
        if not req and p_out.values:
            req = p_out.values[0]["value"].replace("\u202f", " ")
        if not req:
            return None
        rth = req
        params["rth"] = rth
        steps.extend(_steps_from_tool("serie-paralelo", p_out, source="cálculo previo"))
        qs.append(ExamQuantity("Rth", "R_th", rth, source="cálculo previo"))

    if not (vth and rth):
        return None

    src = f"apartado {label})" if label else "motor"
    if re.search(r"m[aá]xima potencia", low):
        rl = rth
    else:
        rl = params.get("rl", "")

    if rl:
        t_out = _run_tool("thevenin-carga", {"vth": vth, "rth": rth, "rl": rl})
        if t_out is None:
            return None
        steps.extend(_steps_from_tool("thevenin-carga", t_out, source=src))
        qs.extend(_quantities_from_tool(t_out, source=src))
        for q in _quantities_from_tool(t_out, source=src):
            params[q.key.lower()] = str(q.value)
    summary = "; ".join(f"{q.label} = {q.formatted()}" for q in qs[-4:])
    return ExamPartResult(
        label=label, asks=asks, solved=True, domain="circuits",
        summary=summary, values=tuple(qs), steps=tuple(steps), inherited=inherited,
    )


def _solve_rf_chain(asks: str, params: dict[str, str], label: str, inherited: tuple[str, ...]) -> ExamPartResult | None:
    """Cadena RF: (Z0, ZL/RL) -> Gamma_L (rebotes) -> ROE/VSWR y pérdidas de retorno RL_dB."""
    low = asks.lower()
    if not re.search(r"reflexi[oó]n|roe|vswr|onda estacionaria|p[eé]rdidas? de retorno|return loss", low):
        return None
    z0 = params.get("z0")
    zl = params.get("zl") or params.get("rl")
    if not (z0 and zl) and "gamma_l" not in params:
        return None

    steps: list[ExamStep] = []
    qs: list[ExamQuantity] = []
    src = f"apartado {label})" if label else "motor"

    gamma_val: float | None = None
    if "gamma_l" in params:
        try:
            gamma_val = float(str(params["gamma_l"]).replace(",", "."))
        except ValueError:
            gamma_val = None
    if gamma_val is None and z0 and zl:
        r_out = _run_tool("rebotes", {"z0": z0, "rg": z0, "rl": zl})
        if r_out is None:
            return None
        g_str = next((v["value"].replace("\u202f", " ") for v in r_out.values if v["key"] == "Gamma_L"), None)
        if g_str is None:
            return None
        gamma_val = float(g_str.replace(",", ".").replace("−", "-"))
        params["gamma_l"] = str(gamma_val)
        step_src = "cálculo previo" if re.search(r"roe|vswr|onda estacionaria|retorno|return", low) else src
        steps.extend(_steps_from_tool("rebotes", r_out, source=step_src))
        qs.append(ExamQuantity("Gamma_L", "Γ_L", gamma_val, source=step_src))

    if gamma_val is None:
        return None

    abs_g = abs(gamma_val)
    if re.search(r"roe|vswr|onda estacionaria", low):
        if abs_g >= 1.0:
            roe_str = "∞"
            qs.append(ExamQuantity("ROE", "ROE (VSWR)", roe_str, source=src))
        else:
            roe = (1.0 + abs_g) / (1.0 - abs_g)
            params["roe"] = f"{roe:.6g}"
            qs.append(ExamQuantity("ROE", "ROE (VSWR)", roe, source=src))
            roe_str = f"{roe:.4g}"
        steps.append(ExamStep(
            title="Relación de onda estacionaria (ROE / VSWR)",
            formula="ROE = (1 + |Γ_L|) / (1 − |Γ_L|)",
            substitution=f"|Γ_L| = {abs_g:.4g}",
            result=f"ROE = {roe_str}",
            source=src,
        ))
    if re.search(r"p[eé]rdidas? de retorno|return loss", low) and abs_g > 0:
        rl_db = -20.0 * math.log10(abs_g)
        params["rl_db"] = f"{rl_db:.6g}"
        qs.append(ExamQuantity("RL_dB", "Pérdidas de retorno", rl_db, "dB", source=src))
        steps.append(ExamStep(
            title="Pérdidas de retorno",
            formula="RL = −20·log10(|Γ_L|)",
            substitution=f"|Γ_L| = {abs_g:.4g}",
            result=f"RL = {rl_db:.4g} dB",
            source=src,
        ))

    summary = "; ".join(f"{q.label} = {q.formatted()}" for q in qs)
    return ExamPartResult(
        label=label, asks=asks, solved=True, domain="circuits",
        summary=summary, values=tuple(qs), steps=tuple(steps), inherited=inherited,
    )


def _solve_filter_chain(asks: str, params: dict[str, str], label: str, inherited: tuple[str, ...]) -> ExamPartResult | None:
    """Cadena filtro RC/RL: (R, C/L) -> f_c (corte) y, si hay frecuencia f, ganancia en dB y fase."""
    low = asks.lower()
    if not re.search(r"filtro|frecuencia de corte|f_?c|atenuaci[oó]n|ganancia|fase|bode", low):
        return None
    r_val = params.get("r") or params.get("r1")
    c_val = params.get("c")
    l_val = params.get("l")
    if not r_val or not (bool(c_val) ^ bool(l_val)):
        return None
    tipo = ("pa-" if re.search(r"paso\s*-?\s*alto", low) else "pb-") + ("rc" if c_val else "rl")
    vals: dict[str, str] = {"tipo": tipo, "r": r_val}
    if c_val:
        vals["c"] = c_val
    else:
        vals["l"] = l_val
    if "f" in params:
        vals["f"] = params["f"]
    out = _run_tool("filtro-rc", vals)
    if out is None:
        return None
    src = f"apartado {label})" if label else "motor"
    qs = tuple(_quantities_from_tool(out, source=src))
    for q in qs:
        params[q.key.lower()] = str(q.value)
    steps = tuple(_steps_from_tool("filtro-rc", out, source=src))
    summary = "; ".join(f"{q.label} = {q.formatted()}" for q in qs[:4])
    return ExamPartResult(
        label=label, asks=asks, solved=True, domain="circuits",
        summary=summary, values=qs, steps=steps, inherited=inherited,
    )


def _solve_circuit_part(asks: str, full_text: str, params: dict[str, str], accumulated_notes: list[str], label: str) -> ExamPartResult:
    override = has_local_override(asks)
    local = _extract_named(asks)
    work_params = dict(params)
    work_params.update(local)
    inherited = tuple(accumulated_notes) if (accumulated_notes and not override) else ()

    # 1) Cadenas multi-paso específicas de examen
    for solver in (_solve_thevenin_chain, _solve_rf_chain, _solve_filter_chain):
        res = solver(asks, work_params, label, inherited)
        if res is not None:
            if not override:
                params.update(work_params)
            for q in res.values:
                accumulated_notes.append(f"{q.label} = {q.formatted()}")
            return res

    # 2) Respaldo general: statement_tools.read sobre el enunciado (y enriquecido con datos heredados si hace falta)
    candidates = [full_text]
    if accumulated_notes and not override:
        candidates.append(f"{full_text} Datos previos: {'; '.join(accumulated_notes)}.")
    for cand in candidates:
        got = ST.read(cand)
        if got is None:
            continue
        recipe, values = got
        out = CT.run(recipe.tool, values)
        if out.error:
            continue
        src = f"apartado {label})" if label else "motor"
        qs = tuple(_quantities_from_tool(out, source=src))
        steps = tuple(_steps_from_tool(recipe.tool, out, source=src))
        if not override:
            params.update(local)
            for q in qs:
                params[q.key.lower()] = str(q.value)
        for q in qs[:4]:
            accumulated_notes.append(f"{q.label} = {q.formatted()}")
        summary = "; ".join(f"{q.label} = {q.formatted()}" for q in qs[:4])
        return ExamPartResult(
            label=label, asks=asks, solved=True, domain="circuits",
            summary=summary, values=qs, steps=steps, inherited=inherited,
        )

    return ExamPartResult(
        label=label, asks=asks, solved=False, domain="circuits",
        inherited=inherited, error="No se pudo resolver este apartado en el motor de Circuitos.",
    )


def solve_exam_circuits(text: str) -> ExamSolution:
    """Resuelve un ejercicio completo de Circuitos (uno o varios apartados encadenados) con traza paso a paso."""
    stem, found_parts = split_exam_parts(text)
    params = _extract_named(stem or text)
    accumulated_notes: list[str] = []
    results = tuple(_solve_circuit_part(p.asks, p.text, params, accumulated_notes, p.label) for p in found_parts)
    return ExamSolution("circuits", results)


__all__ = ["solve_exam_circuits"]
