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
    r"(?i)\b(?:si\s+ahora|si\s+ara|sup[oó]n(?:ga(?:se)?)?\s+(?:ahora\s+)?que|supos(?:a|eu|i)\s+(?:ara\s+)?que|"
    r"en\s+caso\s+de\s+que|en\s+cas\s+que|si\s+en\s+lugar\s+de|si\s+en\s+lloc\s+de|si\s+se\s+cambia|"
    r"ahora\s+con|ara\s+amb|con\s+un\s+nuevo|amb\s+un\s+nou|para\s+un\s+nuevo)\b"
)

# Normalización transparente catalán -> castellano técnico para los 6 motores de examen
# (preserva fórmulas, símbolos, números y unidades intactos)
_CATALAN_RULES: tuple[tuple[re.Pattern[str], str], ...] = tuple(
    (re.compile(pat, re.I), repl)
    for pat, repl in (
        # Frases técnicas compuestas primero
        (r"\blongitud\s+d['’]ona\b", "longitud de onda"),
        (r"\b[ií]ndex\s+de\s+refracci[oó]\b", "índice de refracción"),
        (r"\bvelocitat\s+de\s+fase\b", "velocidad de fase"),
        (r"\bimped[aà]ncia\s+intr[ií]nseca\b", "impedancia intrínseca"),
        (r"\bangle\s+cr[ií]tic\b", "ángulo crítico"),
        (r"\bangle\s+de\s+brewster\b", "ángulo de Brewster"),
        (r"\breflexi[oó]\s+total\b", "reflexión total"),
        (r"\bdensitat\s+de\s+pot[eè]ncia\b", "densidad de potencia"),
        (r"\bcamp\s+el[eè]ctric\b", "campo eléctrico"),
        (r"\bcamp\s+magn[eè]tic\b", "campo magnético"),
        (r"\benergia\s+cin[eè]tica\b", "energía cinética"),
        (r"\benergia\s+potencial\b", "energía potencial"),
        (r"\benergia\s+el[eè]ctrica\b", "energía eléctrica"),
        (r"\bes\s+deixa\s+caure\b", "se deja caer"),
        (r"\bcaiguda\s+lliure\b", "caída libre"),
        (r"\bfreq[üu][eè]ncia\s+de\s+tall\b", "frecuencia de corte"),
        (r"\bfreq[üu][eè]ncia\s+de\s+mostr(?:atge|eig)\b", "frecuencia de muestreo"),
        (r"\bfreq[üu][eè]ncia\s+m[aà]xima\b", "frecuencia máxima"),
        (r"\bfreq[üu][eè]ncia\s+m[ií]nima\b", "frecuencia mínima"),
        (r"\bfreq[üu][eè]ncia\s+normalitzada\b", "frecuencia normalizada"),
        (r"\bfreq[üu][eè]ncia\s+anal[oò]gica\b", "frecuencia analógica"),
        (r"\bresoluci[oó]\s+en\s+freq[üu][eè]ncia\b", "resolución en frecuencia"),
        (r"\bm[aà]xima\s+pot[eè]ncia\b", "máxima potencia"),
        (r"\bcoeficient\s+de\s+reflexi[oó]\b", "coeficiente de reflexión"),
        (r"\bp[eè]rdues\s+de\s+retorn\b", "pérdidas de retorno"),
        (r"\bp[eè]rdues\s+en\s+espai\s+lliure\b", "pérdidas en espacio libre"),
        (r"\bpot[eè]ncia\s+reflectida\b", "potencia reflejada"),
        (r"\bpot[eè]ncia\s+transmesa\b", "potencia transmitida"),
        (r"\bpot[eè]ncia\s+incident\b", "potencia incidente"),
        (r"\bpot[eè]ncia\s+rebuda\b", "potencia recibida"),
        (r"\bfiltre\s+pas\s*-?\s*baix\b", "filtro paso bajo"),
        (r"\bfiltre\s+pas\s*-?\s*alt\b", "filtro paso alto"),
        (r"\bcorrent\s+de\s+drenador\b", "corriente de drenador"),
        (r"\bconstant\s+de\s+temps\b", "constante de tiempo"),
        (r"\bl[ií]nia\s+de\s+transmissi[oó]\b", "línea de transmisión"),
        (r"\bcaiguda\s+de\s+tensi[oó]\b", "caída de tensión"),
        (r"\brecta\s+tangent\b", "recta tangente"),
        (r"\bpunt\s+d['’]inflexi[oó]\b", "punto de inflexión"),
        (r"\bextrems\s+relatius\b", "extremos relativos"),
        (r"\bpunts\s+cr[ií]tics\b", "puntos críticos"),
        (r"\bmatriu\s+inversa\b", "matriz inversa"),
        (r"\btaula\s+de\s+veritat\b", "tabla de verdad"),
        (r"\bsuma\s+de\s+productes\b", "suma de productos"),
        (r"\bproducte\s+de\s+sumes\b", "producto de sumas"),
        (r"\briscos\s+est[aà]tics\b", "riesgos estáticos"),
        (r"\bretard\s+combinacional\b", "retardo combinacional"),
        (r"\bnivells\s+l[oò]gics\b", "niveles lógicos"),
        (r"\bsistema\s+discret\b", "sistema discreto"),
        (r"\bresposta\s+impulsional\b", "respuesta impulsional"),
        (r"\bamplada\s+de\s+banda\b", "ancho de banda"),
        (r"\btaxa\s+de\s+bits\b", "tasa de bits"),
        (r"\bdist[aà]ncia\s+obliqua\b", "distancia oblicua"),
        (r"\bdonada\s+la\s+funci[oó]\b", "dada la función"),
        (r"\bquina\s+[eé]s\b|\bquin\s+[eé]s\b|\bquines\s+s[oó]n\b|\bquins\s+s[oó]n\b", "cuál es"),
        (r"\bquant\s+val(?:en)?\b", "cuál es el valor de"),
        # Verbos y términos sueltos frecuentes
        (r"\bcalculeu\b|\bcalculi\b", "calcula"),
        (r"\btrobeu\b|\btrobi\b|\btroba\b", "halla"),
        (r"\bobtingueu\b|\bobtingui\b|\bobt[eé]n\b", "obtén"),
        (r"\bdetermineu\b|\bdetermini\b", "determina"),
        (r"\bestudieu\b|\bestudi[ïi]\b", "estudia"),
        (r"\banalitzeu\b|\banalitzi\b", "analiza"),
        (r"\bcomproveu\b|\bcomprovi\b", "comprueba"),
        (r"\bresoleu\b|\bresolgui\b", "resuelve"),
        (r"\bsigui\b", "sea"),
        (r"\bpot[eè]ncia\b", "potencia"),
        (r"\brendiment\b", "rendimiento"),
        (r"\bal[çc]ada\b", "altura"),
        (r"\bvelocitat\b", "velocidad"),
        (r"\bcorrent\b", "corriente"),
        (r"\btensi[oó]\b", "tensión"),
        (r"\bresist[eè]ncia\b", "resistencia"),
        (r"\bguany\b", "ganancia"),
        (r"\bc[aà]rrega\b", "carga"),
        (r"\btransconduct[aà]ncia\b", "transconductancia"),
        (r"\bcoure\b", "cobre"),
        (r"\bsecci[oó]\b", "sección"),
        (r"\bdeterminant\b", "determinante"),
        (r"\bmatriu\b", "matriz"),
        (r"\bper[ií]ode\b", "período"),
        (r"\brellotge\b", "reloj"),
        (r"\bportes\b", "puertas"),
        (r"\bcausalitat\b", "causalidad"),
        (r"\bestabilitat\b", "estabilidad"),
        (r"\bsenyal\b", "señal"),
        (r"\bquantifica\b", "cuantifica"),
        (r"\bpic\b", "pico"),
        (r"\bsat[eè]l·lit\b", "satélite"),
        (r"\b[oò]rbita\b", "órbita"),
        (r"\btransfer[eè]ncia\b", "transferencia"),
        (r"\belevaci[oó]\b", "elevación"),
        (r"\bminuts\b", "minutos"),
        (r"\bsegons\b", "segundos"),
        (r"\bamb\b", "con"),
        (r"\bentre\s+([-+]?\d+(?:[.,]\d+)?)\s+i\s+([-+]?\d+(?:[.,]\d+)?)", r"entre \1 y \2"),
    )
)


def normalize_catalan(text: str) -> str:
    """Limpia glifos matemáticos PDF y normaliza vocabulario técnico catalán (ETSETB/UPC) al castellano de los motores."""
    from academic_core.application.exam_extract import clean_pdf_math_unicode

    out = clean_pdf_math_unicode(text)
    for pat, repl in _CATALAN_RULES:
        out = pat.sub(repl, out)
    return out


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
        # Evitar confundir opciones de tipo test ("a) 0  b) 1  c) 2  d) 3") con apartados de un ejercicio
        short_choices = sum(1 for p in found if sum(1 for c in p.asks if c.isalpha()) < 6)
        if short_choices >= max(1, len(found) // 2):
            return "", (Part("", clean, clean),)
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
    work = normalize_catalan(text)
    sol: ExamSolution | None = None

    # Prioridad para los 80 dominios especializados nuevos (Antenas/RF/Fotónica, Control/SM/DSP, Info/Arq, Termo/Cuántica/Astro)
    # si el enunciado pide explícitamente sus objetivos y se resuelven al 100 % sin ambigüedad
    if dom in ("physics", "fisica", "física", "maths", "math", "matematicas", "matemáticas",
               "circuits", "circuitos", "digital", "logic", "logica", "lógica",
               "signals", "senales", "señales", "aerospace", "aero", "aeroespacial", "orbital", "auto"):
        from academic_core.application.exam_universal_extract import solve_exam_universal_advanced
        univ_pre = solve_exam_universal_advanced(work, domain=dom)
        if univ_pre is not None and univ_pre.all_solved:
            return univ_pre

    if dom in ("physics", "fisica", "física"):
        from academic_core.application.physics_parts import solve_exam_physics
        sol = solve_exam_physics(work)
    elif dom in ("maths", "math", "matematicas", "matemáticas"):
        from academic_core.application.math_exam_solver import solve_exam_math
        sol = solve_exam_math(work)
    elif dom in ("circuits", "circuitos"):
        from academic_core.application.circuit_exam_solver import solve_exam_circuits
        sol = solve_exam_circuits(work)
    elif dom in ("digital", "logic", "logica", "lógica"):
        from academic_core.application.logic_exam_solver import solve_exam_digital
        sol = solve_exam_digital(work)
    elif dom in ("signals", "senales", "señales"):
        from academic_core.application.signals_exam_solver import solve_exam_signals
        sol = solve_exam_signals(work)
    elif dom in ("aerospace", "aero", "aeroespacial", "orbital"):
        from academic_core.application.aero_exam_solver import solve_exam_aero
        sol = solve_exam_aero(work)
    elif dom == "auto":
        # Detección conservadora por palabras clave específicas de dominio, probando el más específico primero
        low = work.lower()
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
            cand_sol = solve_exam(work, cand, ai_reader=None)
            if cand_sol.all_solved:
                return cand_sol
            if best is None or cand_sol.solved_count > best.solved_count:
                best = cand_sol
        sol = best or ExamSolution("auto", ())
    else:
        return ExamSolution(dom, (ExamPartResult("", text, False, dom, error=f"Dominio desconocido: {domain!r}"),))

    has_trivial_echo = sol is not None and any(
        all(st.result == "el texto canónico coincide" for st in p.steps) and p.steps
        for p in sol.parts
    )

    # Respaldo universal multi-apartado para las 80 leyes avanzadas (RF/Fotónica, Control/SM/DSP, Info/Colas/Arq, Termo/Cuántica/Astro)
    if sol is not None and (not sol.all_solved or has_trivial_echo):
        from academic_core.application.exam_universal_extract import solve_exam_universal_advanced
        univ_sol = solve_exam_universal_advanced(work, domain=sol.domain)
        if univ_sol is not None and len(univ_sol.parts) == len(sol.parts):
            if univ_sol.all_solved and (univ_sol.solved_count > sol.solved_count or has_trivial_echo):
                sol = univ_sol
                has_trivial_echo = False
            else:
                merged_u = tuple(
                    up if (not orig.solved and up.solved) else orig
                    for orig, up in zip(sol.parts, univ_sol.parts, strict=True)
                )
                if sum(p.solved for p in merged_u) > sol.solved_count:
                    sol = ExamSolution(sol.domain, merged_u)

    # Respaldo simbólico encadenado de N apartados si quedaron apartados sin resolver (o solo eco trivial) y hay ecuaciones explícitas
    if sol is not None and (not sol.all_solved or has_trivial_echo) and "=" in work:
        from academic_core.application.exam_symbolic_chain import solve_exam_symbolic_chain
        sym_sol = solve_exam_symbolic_chain(work, domain=sol.domain)
        if sym_sol is not None and len(sym_sol.parts) == len(sol.parts):
            if sym_sol.all_solved and (sym_sol.solved_count > sol.solved_count or has_trivial_echo):
                sol = sym_sol
            else:
                merged = tuple(
                    sp_part if (not orig.solved and sp_part.solved) else orig
                    for orig, sp_part in zip(sol.parts, sym_sol.parts, strict=True)
                )
                if sum(p.solved for p in merged) > sol.solved_count:
                    sol = ExamSolution(sol.domain, merged)

    if ai_reader is not None and not sol.all_solved and sol.domain in ("physics", "circuits", "digital", "signals"):
        _stem, raw_parts = split_exam_parts(work)
        rescued = tuple(
            _ai_rescue_part(p, raw_parts[i].text if i < len(raw_parts) else work, sol.domain, ai_reader)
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
    "normalize_catalan",
    "solve_exam",
    "split_exam_parts",
]
