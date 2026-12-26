# SPDX-License-Identifier: MIT
"""Una operación de Matemáticas resuelta y lista para enseñar: resultado, sello, hipótesis, pasos y gráfica. Las cuentas son del motor."""

from __future__ import annotations

import ast
import math
import re
from dataclasses import dataclass, field
from fractions import Fraction

from academic_core.application import math_catalog as K
from academic_core.application.math_entry import matrix_tex, named, split, statement, tex
from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import expresiones_ast, latex_expr, letra_de_la_funcion, mvexpr_presentacion
from academic_core.domain.circuits.mathlab.trace import DETALLADO, HIPOTESIS

SEALS = {"verificado": ("ok", "Verificado", "Comprobado por un segundo camino"), "solo_numerico": ("warn", "Solo numérico", "Es un valor aproximado: no hay comprobación exacta"), "discrepa": ("bad", "Discrepa", "Los dos caminos no dan lo mismo: no te fíes del resultado")}
LEVELS = (("resumen", "Resumen"), ("paso", "Paso a paso"), ("detallado", "Detallado"))
_MOST = 400                                                 # filas de un resultado


@dataclass
class Solved:
    op: str = ""
    statement: str = ""
    rows: list[dict] = field(default_factory=list)          # {label, tex, text}
    approx: str = ""
    seal: dict = field(default_factory=dict)                # {id, name, why, how}
    hypotheses: list[dict] = field(default_factory=list)    # {text, verdict, ok}
    notes: list[str] = field(default_factory=list)
    conventions: str = ""
    steps: list[dict] = field(default_factory=list)
    curves: list[tuple[str, list[float], list[float], tuple[int, ...]]] = field(default_factory=list)
    x: str = ""
    y: str = ""
    area: bool = False
    zones: list[tuple[list[float], list[float]]] = field(default_factory=list)     # recintos que se colorean
    equal: bool = False                                     # la misma escala en los dos ejes: una circunferencia se ve redonda
    about: str = ""                                         # la gráfica en palabras
    space: tuple[list, list] = field(default_factory=lambda: ([], []))
    send: str = ""                                          # lo que se puede mandar a otra operación
    copy: str = ""


#: Claves del motor que se leen mal tal cual: sin tildes, a medias o en otro idioma.
_NAMES = {
    "acc": "Acierto", "auxiliar t": "t auxiliar", "cov": "Covarianza", "det": "Determinante", "eps": "ε", "es ciclico": "Es cíclico", "inf": "Ínfimo", "sup": "Supremo", "ley": "Ley", "n minimo": "n mínimo", "omega corte": "ω de corte",
    "omega corte valor": "ω de corte (valor)", "f corte": "f de corte", "p error min": "P de error mínima", "prob": "Probabilidad", "prob conjunta": "Probabilidad conjunta",
    "prob sim": "Probabilidad simulada", "prob primero": "Quién llega antes", "prob falta memoria": "Falta de memoria", "prob diferencia": "Probabilidad de la diferencia", "primitiva texto": "Primitiva, para copiar", "rho": "ρ", "rk4": "RK4",
    "r1 sim": "R(1) simulada", "sum tasas": "Suma de tasas", "t optimo": "t óptimo", "tau": "τ", "verdict": "Resultado", "media minimo": "Media del mínimo", "media minimo sim": "Media del mínimo (simulada)", "dist minimo": "Ley del mínimo",
    "curva regresion": "Curva de regresión", "n inc": "Llegadas que faltan", "k inc": "Llegadas pedidas en el tramo", "lambda a": "λ de A", "lambda b": "λ de B", "potencia": "Potencia", "región": "Región", "constante": "Constante", "independientes": "Independientes",
}
_EXACT = {"P b": "P de error de bit", "P 0": "P(0)", "P 1": "P(1)", "ecm sim": "ECM (simulado)", "ecm": "ECM", "R sim": "R (simulada)", "P A": "P(A)", "P B": "P(B)"}
_ACCENTS = {"aproximacion": "aproximación", "comprobacion": "comprobación", "condicion": "condición", "cuadratico": "cuadrático", "estimacion": "estimación", "maximo": "máximo", "minimo": "mínimo", "numericas": "numéricas", "optimo": "óptimo", "region": "región",
            "regresion": "regresión", "sustitucion": "sustitución", "sim": "(simulada)", "triangulo": "triángulo", "circulo": "círculo", "rectangulo": "rectángulo"}
_MARKED = re.compile(r"\b(" + "|".join(_ACCENTS) + r")\b", re.IGNORECASE)


def _accents(text: str) -> str:
    return _MARKED.sub(lambda m: (w := _ACCENTS[m[1].lower()]) and (w[0].upper() + w[1:] if m[1][0].isupper() else w), text)


def _tidy(text: str) -> str:
    """Lo que el motor escribe como programa y no como cuenta: a + -b, diccionarios, 0.30000000000000004, 1.0."""
    text = re.sub(r"\{[^{}]*:[^{}]*\}", _flat, text)
    text = re.sub(r"\+ -(?=[\w(])", "- ", text)
    text = re.sub(r"(?<!\w)exp\(1\)", "e", text)
    text = re.sub(r"(?<!\w)exp\((-?\d+)\)", lambda m: f"e^({m[1]})" if m[1][0] == "-" else f"e^{m[1]}", text)
    text = re.sub(r"(?<![\w.])\d+\.\d{13,16}(?![\w.])", lambda m: f"{float(m[0]):.10g}" if len(m[0].replace(".", "").lstrip("0")) <= 17 else m[0], text)
    text = re.sub(r"(?<![\w.])(\d+)\.0(?![\w.])", r"\1", text)
    text = re.sub(r"(?<![\w.,)²])-0(?![\w.,])", "0", text)
    return re.sub(r"= (-?[\d.]+) ≈ \1$", r"= \1", text)


def _flat(m: re.Match) -> str:
    try:
        value = ast.literal_eval(m[0])
    except (ValueError, SyntaxError):
        return m[0]
    return ", ".join(f"{k} = {v}" for k, v in value.items()) if isinstance(value, dict) else m[0]


_GREEK = dict(zip("αβγδεζηθκλμνξπρστφχψωΣΔΩ", "alpha beta gamma delta epsilon zeta eta theta kappa lambda mu nu xi pi rho sigma tau varphi chi psi omega Sigma Delta Omega".split(), strict=True))
_BELOW = str.maketrans("₀₁₂₃₄₅₆₇₈₉ₙₖ", "0123456789nk")
_WORDS = re.compile(r"(?:a?(?:rc)?(?:sin|sen|cos|tan|tg|sec|csc|cot)h?|sqrt|raiz|exp|ln|log|abs|erf|gamma|pi|oo|sign|max|min|u|Wm|factorial)$")


_ABOVE = str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹")


def _comma(text: str) -> str:
    """Decimales con coma y potencias de diez. Si hay decimales, la lista se separa con punto y coma para que no se confundan."""
    if re.search(r"\d\.\d", text):
        text = re.sub(r"(?<=\d)\.(?=\d)", ",", re.sub(r"(?<=\d), (?=[-−]?\d)", "; ", re.sub(r"(Prop\.|Teorema|Def\.) (\d+)\.(\d)", "\\1 \\2\u2024\\3", text)))
    return re.sub(r"(?<=\d)e([-+]?\d+)", lambda m: "·10" + str(int(m[1])).translate(_ABOVE), text).replace("\u2024", ".")


def number(v: float, digits: int = 10) -> str:
    return _comma(f"{v:.{digits}g}").replace("-", "−")


def _approx(z: complex | None) -> str:
    if z is None:
        return ""
    z = complex(z)
    if not (math.isfinite(z.real) and math.isfinite(z.imag)):
        return ""
    if abs(z.imag) <= 1e-12 * max(1.0, abs(z.real)):
        return number(z.real)
    return (number(z.real) + (" + " if z.imag > 0 else " − ") if abs(z.real) > 1e-12 * abs(z.imag) else "−" if z.imag < 0 else "") + number(abs(z.imag)) + " i"


def _formula(text: str) -> str:
    """LaTeX si el texto es de verdad una expresión; una palabra suelta se leería como un producto de letras."""
    t = text.strip()
    if not t or len(t) > 600 or re.search(r"\d\.\d|\de[-+]\d|\d [A-Za-zÅΩ°]|[\w)] \(|N/A|0x", t):  # decimales, unidades y aclaraciones, como texto
        return ""
    t = re.sub(r"(?<![\w/])(\d+)/1(?![\d/])", r"\1", t)
    if re.fullmatch(r"\[.*;.*\]", t):
        return matrix_tex([split(row, ",") for row in split(t[1:-1], ";")])
    if (m := re.fullmatch(r"([A-Za-z][′']+(?:\([a-z]\))?) = ([^=<>]+)", t)) and (found := _formula(m[2])):      # F′(x) = …
        return latex_expr.une(_side(m[1]), found, sep=" = ")
    if re.search(r"[:;?…≈∈«»\[\]′']", t) or any(not _WORDS.match(w) for w in re.findall(r"[A-Za-zÀ-ÿα-ωΑ-Ω]{2,}", t)):
        return ""
    if t.count("=") == 1 and not re.search(r"[<>]", t):
        a, b = t.split("=")
        return latex_expr.une(_side(a), _formula(b), sep=" = ")
    return tex(re.sub(r"\be\^\(−", "e^(-", t))


def _curve_with_decimals(text: str) -> str:
    """«y = 2.2 + 0.6·x», «y = 1.99·e^(0.5·x)»: una recta o una curva ajustada, que con decimales no pasa por :func:`_formula`."""
    if not re.fullmatch(r"[a-z] = (?=.*\d\.\d)(?=.*[xy])(?:[−+·\d. ()^²]|e(?=\^)|ln (?=x)|[xy](?![a-z]))+", text):
        return ""
    return re.sub(r"\^\(([^()]*)\)", r"^{\1}", text).replace("−", "-").replace(".", "{,}").replace("·", r"\,").replace("²", "^{2}").replace("ln ", r"\ln ")


def _points(text: str) -> str:
    """«(√5, 0), (−√5, 0)»: uno o varios puntos o vectores."""
    out = []
    for p in split(text, ","):
        if not re.fullmatch(r"\(.+,.+\)", p):
            return ""
        inside = [_formula(q) for q in split(p[1:-1], ",")]
        if len(inside) not in (2, 3) or not all(inside):
            return ""
        out.append(r"\left(" + r",\; ".join(inside) + r"\right)")
    return r",\quad ".join(out)


def _side(text: str) -> str:
    """Lo que va a la izquierda del igual: un nombre (φ, a₁, f′(x)), un lado (AB) o una expresión."""
    if re.fullmatch(r"\s*[A-Z]{2}\s*", text):
        return text.strip()
    m = re.fullmatch(r"\s*([A-Za-zα-ωΑ-Ω])_?([₀-₉ₙₖ]*|[A-Za-z0-9])([′']*)(\(\w\))?\s*", text)
    if not m:
        return _formula(text)
    name = "\\" + _GREEK[m[1]] if m[1] in _GREEK else m[1]
    return name + (f"_{{{m[2].translate(_BELOW)}}}" if m[2] else "") + "'" * len(m[3]) + (rf"\left({tex(m[4][1])}\right)" if m[4] else "")


#: dónde vale lo que se da: «…, t ∈ (0, 1)», «… (t ≥ 0)» o «… si 1 ≤ t < 2»
_WHERE = re.compile(r"(?P<what>.+?)(?:, (?P<var>[a-z]) ∈ (?P<open>[(\[])(?P<a>[^,]+), (?P<b>[^,]+)(?P<close>[)\]])| \((?P<pos>[a-z] [≥>] [^()]+)\)| si (?P<piece>[^<≤]+ [<≤] [a-z] [<≤] .+))")


def _where(m: re.Match) -> str:
    if m["var"]:
        a, b = tex(m["a"]), tex(m["b"])
        return rf"{m['var']} \in \left{m['open']}{a},\, {b}\right{m['close']}" if a and b else ""
    parts = re.split(r" ([<≤≥>]) ", m["pos"] or m["piece"].removesuffix(" < +∞"))
    sides = [tex(p) for p in parts[::2]]
    signs = [{"≤": r"\le", "≥": r"\ge"}.get(s, s) for s in parts[1::2]]
    return " ".join([sides[0], *(f"{s} {p}" for s, p in zip(signs, sides[1:], strict=True))]) if all(sides) else ""


def _row(value: object, label: str = "") -> dict:
    if isinstance(value, bool) or value in ("True", "False"):
        return {"label": label, "tex": "", "text": "Sí" if value in (True, "True") else "No"}
    if isinstance(value, expresiones_ast.Expr):
        text = mvexpr_presentacion.pretty(value)
        return {"label": label, "tex": "" if re.fullmatch(r"-?\d+\.\d+", text) else latex_expr.latex_o_vacio(value), "text": _comma(text)}
    if isinstance(value, Fraction):
        return {"label": label, "tex": tex(str(value)), "text": str(value)}
    if isinstance(value, float):
        return {"label": label, "tex": "", "text": number(value)}
    if isinstance(value, dict):
        return {"label": label, "tex": "", "text": ", ".join(f"{k} = {_row(v)['text']}" for k, v in value.items())}
    if isinstance(value, (list, tuple)):
        if value and all(isinstance(f, (list, tuple)) for f in value):
            cells = [[f"({', '.join(str(w) for w in v)})" if isinstance(v, (list, tuple)) else _row(v)["text"] for v in f] for f in value]
            return {"label": label, "tex": matrix_tex(cells) if len({len(f) for f in cells}) == 1 else "", "text": "; ".join(", ".join(f) for f in cells)}
        cells = [_row(v)["text"] for v in value]
        return {"label": label, "tex": "", "text": ("; " if any("," in c for c in cells) else ", ").join(cells)}
    if value is None:
        return {"label": label, "tex": "", "text": "—"}
    text = _tidy(str(value).strip())
    text = re.sub(r"\((\w) - 0\)", r"\1", re.sub(r"(?<=[\[ ,(])'([^']*)'", r"\1", text))
    text = re.sub(r"(\b[a-z])\^1\b", r"\1", text)
    if not label:
        if m := re.fullmatch(r"(Si [^:;]{2,60}): (\w = .+|.*\S [<>≤≥≠] .+|no hay ninguna solución|vale cualquier \w)", text):         # «Si a = 0: y = …»
            return _row(m[2], m[1])
        m = re.match(r"([^:=;()\[]{2,40}): (.+)$", text) or re.match(r"([^:=;()]*\w{2}[^:=;()]*(?:\([^()=;]*\)|\[[^\]=;]*\])?|[∫∬∭∮][^=;:]*|[A-Z]\[[^\]]*\]) = (.+)$", text)
        if m and len(m[1]) <= 40 and not re.search(r"\b\d", m[1]) and not _formula(text):
            return _row(m[2], m[1].strip()[0].upper() + m[1].strip()[1:] if ": " in text[:len(m[1]) + 2] else m[1].strip())
    if m := re.fullmatch(r"(.+?),\s+k ∈ ℤ(?:,\s+(.+))?", text):            # una familia de soluciones: x = π/6 + 2πk
        t = re.sub(r"(?<![\w/])(\d+)/(\d+)·π", lambda f: f"({f[1]}·π)/{f[2]}" if f[1] != "1" else f"π/{f[2]}", m[1])
        found = _formula(t).replace(r"\frac{-", r"-\frac{")
        only = (m[2] or "").replace("−", "-").replace("≠", r"\neq").replace("≤", r"\le").replace("≥", r"\ge").replace(" o ", r"\ \text{o}\ ")
        only = rf",\ {only}" if only else ""
        return {"label": label, "tex": rf"{found},\quad k \in \mathbb{{Z}}{only}" if found else "", "text": _comma(text)}
    if (m := re.fullmatch(r"\{([^{}]+)\}", text)) and (inside := [tex(p) for p in split(m[1], ",")]) and all(inside):      # {1, 2}: las llaves de un conjunto no se pierden
        return {"label": label, "tex": r"\left\{" + r",\, ".join(inside) + r"\right\}", "text": _comma(text)}
    if (m := _WHERE.fullmatch(text)) and (found := _formula(m["what"])) and (where := _where(m)):
        return {"label": label, "tex": found + r",\quad " + where, "text": _comma(text)}
    pairs = split(text, ",")                                 # «x = 3, y = 4»: una solución de un sistema
    if len(pairs) > 1 and all(re.fullmatch(r"[^\W\d_](?:_?\w)? [=≈] [^=]+", p) for p in pairs) and all(found := [_formula(p) or _row(p)["tex"] for p in pairs]):
        return {"label": label, "tex": r",\quad ".join(found), "text": _comma(text)}
    m = re.match(r"(.+) ≈ (-?[\d.]+)$", text)
    if m and _formula(m[1]):
        if m[1].strip() == m[2]:
            return _row(m[2], label)
        return {"label": label, "tex": rf"{_formula(m[1])} \approx {m[2].replace('.', ',')}", "text": _comma(text)}
    return {"label": label, "tex": _points(text) or _formula(text) or _curve_with_decimals(text), "text": text if re.search(r"[A-Za-z]\.[a-z]|0x", text) else _comma(text)}


def _apart(line: str) -> list[str]:
    """«a = 5, b = 7» son dos resultados."""
    parts = split(line, ",")
    return parts if len(parts) > 1 and all(re.fullmatch(r"(?:[^=≈<>\s]+ ?){1,2} [=≈] [^=]+", p) for p in parts) else [line]


def _name(key: str) -> str:
    key = key.replace("_", " ").replace("R tau", "R(τ)").replace("infimo", "ínfimo")
    if key in _EXACT:
        return _EXACT[key]
    if key.lower() in _NAMES and not (len(key) < 3 and key[0].isupper()):
        return _NAMES[key.lower()]
    key = _accents(key)
    return key[0].upper() + key[1:] if re.match(r"[a-zà-ÿ]{4}", key) and not re.match(r"(?:cotg|cosec) ", key) else key


def _rows(exact: object, expr: object, asked: dict) -> list[dict]:
    if isinstance(expr, expresiones_ast.Expr):
        region = re.search(r"región de convergencia: (.+)$", exact) if isinstance(exact, str) else None
        return [_row(expr)] + ([{"label": "Región de convergencia", "tex": "", "text": _comma(region[1])}] if region else [])
    if exact is None:
        return []
    if isinstance(exact, dict):                             # sin repetir lo que ya se había escrito
        return [_row(v, _tidy(_name(str(k)))) for k, v in exact.items() if k not in asked or str(asked[k]) != str(v)][:_MOST]
    if isinstance(exact, (list, tuple)):
        return [_row(v) for v in exact][:_MOST]
    if m := re.match(r"(.*)\bno existe: (y = 0: .+)$", str(exact), re.S):      # un límite doble: lo que sale por cada camino
        paths = [p.rsplit(": ", 1) for p in split(m[2], ";") if ": " in p]
        return [*(_row(t.strip().rstrip(":").strip()) for t in split(m[1], ";") if t.strip()), {"label": "", "tex": "", "text": "El límite no existe"}, *(_row(v, f"Por {p.strip()}") for p, v in paths)][:_MOST]
    if m := re.fullmatch(r"rango genérico (\d+); (.+)", str(exact)):      # el rango de una matriz con una letra
        if m[2] == "sin puntos excepcionales":
            return [{"label": "Con cualquier valor", "tex": "", "text": f"rango {m[1]}"}]
        cases = [c.rsplit(": ", 1) for c in re.split(r"(?<=\d), |(?<=ℝ), ", m[2])]
        if all(len(c) == 2 for c in cases):
            real = [{"label": f"Si {c}", "tex": "", "text": v} for c, v in cases if "no reales" not in c]
            return [*real, {"label": "En los demás casos" if real else "Con cualquier valor", "tex": "", "text": f"rango {m[1]}"}]
    lines = [t for t in str(exact).split("\n") if t.strip()]
    if len(lines) == 1:
        parts = split(lines[0], ";")
        if len(parts) > 1 and all(len(p) > 2 for p in parts):
            lines = parts
    lines = [p for t in lines for p in _apart(t.strip())]
    return [_row(t) for t in lines if not t.startswith("MATLAB/Octave ->")][:_MOST]


def said(text: str) -> str:
    """Una frase del motor: mayúscula, coma decimal y sin las claves internas del proyecto."""
    text = re.sub(r"\s*\([^()]*§[^()]*\)|\s*§\d[\w.]*:?", "", text)
    t = _comma(re.sub(r"\s*(?:de|del motor) [TE]-?\d+(?:\.\d+)?\b", "", text.strip()))
    if not t:
        return ""
    t = t[:-1] if t.endswith(".") and not t.endswith("..") else t
    return t[0].upper() + t[1:] if re.match(r"(?:[a-zà-ÿ]{3,}|se|el|la|lo|al|un|en|no|ni|es|si|sí)[ ,:]|sí$", t) and not re.match(r"(?:sin|sen|cos|tan|exp|det|lim|ln) ", t) else t


#: Cómo cuenta el motor una ecuación por dentro. Sobra cuando está el camino escrito como en clase.
_INNER = {f"ecuacion.{r}" for r in ("cambio_exp", "cambio_ln", "logs", "ln_ambos", "radicales", "ceros", "dominio", "descarta", "binomio")} | {"resolver.estrategia", "resolver.familia", "resolver.condicion"}


def _told(trace) -> bool:
    """Si la traza lleva el camino de la ecuación escrito como en clase."""
    return any(s.rule.startswith(("ecuacion.camino.", "ecuacion.trig.", "ecuacion.producto.", "ecuacion.coeficientes.", "ecuacion.lambertw.")) for s in trace.steps)


def _steps(trace) -> list[dict]:
    """Los pasos para leer. El motor añade a algunas operaciones su objetivo declarado: solo se enseña si no hay nada más."""
    declared = [s for s in trace.steps if s.before.startswith("objetivo declarado")]
    real = [s for s in trace.steps if s not in declared and s.after != "declarado"]
    if _told(trace):
        real = [s for s in real if s.rule not in _INNER]    # lo mismo contado dos veces
    real = real or declared[:1]
    out = []
    for s in real:
        formula = s.latex or _formula(s.after)
        level = {"resumen": 0, "paso": 1, "detallado": 2}[s.detail]
        after = "" if formula or s.kind == HIPOTESIS else _comma(s.after)
        before = s.before if s.before and s.before != s.after and not s.latex and s not in declared else ""
        title, why = said(s.label), said(s.why)
        if any(o["title"] == title and o["tex"] == formula for o in out) or (s.after and out and said(s.after) == out[-1]["title"] and not formula):
            continue                                        # el motor cuenta dos veces lo mismo al probar caminos o al sellar
        out.append({"title": title, "tex": formula, "after": after, "plain": _comma(s.after) if s.after != s.label else "", "before": _comma(before), "piece": s.piece if s.piece != s.before else "", "why": "" if why == title else why, "verdict": s.after if s.kind == HIPOTESIS else "",
                    "conditions": "; ".join(s.conditions), "rule": s.rule, "others": [{"name": said(m), "why": said(r)} for m, r in s.alternatives], "level": level, "kind": s.kind})
    return out


def at_level(steps: list[dict], level: str) -> list[dict]:
    """Los pasos de un nivel. Si el resumen quedara vacío, el último paso."""
    top = [name for name, _t in LEVELS].index(level)
    return [s for s in steps if s["level"] <= top] or steps[-1:]


def curves_3d(graph) -> list[tuple[str, list, list, list]]:
    """Las polilíneas 3D, partidas en discontinuidades y NaN."""
    out = []
    for s in graph.series3d if graph else ():
        n = len(s.xs)
        cuts = [0, *sorted(i for i in set(s.discontinuities) if 0 < i < n), n]
        for a, b in zip(cuts, cuts[1:]):
            run = [(x, y, z) for x, y, z in zip(s.xs[a:b], s.ys[a:b], s.zs[a:b]) if x == x and y == y and z == z]
            if len(run) > 1:
                out.append((s.name, [p[0] for p in run], [p[1] for p in run], [p[2] for p in run]))
    return out


def sendable(r: C.Resultado | None) -> str | None:
    """Lo que se manda a otra operación: la expresión exacta si la hay. Sin ella no hay envío."""
    e = r.exacto_expr if r else None
    if isinstance(e, expresiones_ast.Expr):
        return mvexpr_presentacion.text(e)
    return e if isinstance(e, str) and e.strip() else None


class _Read(dict):
    """Los datos, apuntando cuáles mira el motor: uno que no se mira no puede callarse."""

    def __init__(self, data: dict) -> None:
        super().__init__(data)
        self.read: set = set()

    def _all(self) -> None:
        self.read.update(dict.keys(self))

    def __getitem__(self, k):
        self.read.add(k)
        return super().__getitem__(k)

    def __contains__(self, k) -> bool:
        self.read.add(k)
        return super().__contains__(k)

    def get(self, k, default=None):
        self.read.add(k)
        return super().get(k, default)

    def pop(self, k, *default):
        self.read.add(k)
        return super().pop(k, *default)

    def __iter__(self):
        self._all()
        return super().__iter__()

    def keys(self):
        self._all()
        return super().keys()

    def items(self):
        self._all()
        return super().items()

    def values(self):
        self._all()
        return super().values()

    def __or__(self, other):
        self._all()
        return dict(super().items()) | other

    def __ror__(self, other):
        self._all()
        return other | dict(super().items())

    def copy(self) -> dict:
        self._all()
        return dict(super().items())


def solve(op: str, entry: object) -> Solved:
    K.operations()
    entry, renamed = letra_de_la_funcion.prepara(op, entry)
    given = _Read(entry) if isinstance(entry, dict) else entry
    r = C.calcular(C.Peticion(op, given, nivel=DETALLADO))
    exact = r.exacto
    if isinstance(exact, str) and r.aproximado is not None and not re.search(r"; [^=;]+ ≈ [^;]+$", exact):      # «F′(t₀) ≈ 0,26» es todo el resultado, no la coletilla
        exact = re.sub(r" ≈ -?[\d.]+(?:e[-+]?\d+)?$", "", exact)
    reason = re.fullmatch(r"diverge(?: \((.+)\)|: (.+))", exact, re.S) if op in ("integrar", "impropia") and isinstance(exact, str) else None
    rows = _rows("diverge" if reason else exact, r.exacto_expr, entry if isinstance(entry, dict) else {})
    out = Solved(op, statement(op, entry), [f for f in rows if f["text"]])
    out.approx = _approx(r.aproximado)
    if op == "resolver" and not (isinstance(entry, dict) and entry.get("ecuaciones")):                                    # las soluciones, con su incógnita delante
        x = entry.get("var", "x") if isinstance(entry, dict) else "x"
        out.rows = [f | {"tex": f"{tex(x)} = {f['tex']}", "text": f"{x} = {f['text']}"} if f["tex"] and "=" not in f["text"] else f | {"text": f"{x} {f['text']}"} if f["text"].startswith("≈") else f for f in out.rows]
    if len(out.rows) == 1 and out.approx.replace("−", "-") == out.rows[0]["text"].replace("−", "-"):
        out.approx = ""
        if r.error_acotado and r.error_acotado > 1e-15 * abs(r.aproximado):
            out.rows[0] |= {"tex": "", "text": f"{out.rows[0]['text']} ± {number(r.error_acotado, 2)}"}
    if out.approx and out.rows and out.rows[-1]["text"].endswith(f"≈ {out.approx.replace('−', '-')}"):
        out.approx = ""
    if out.approx and r.error_acotado and r.error_acotado > 1e-15 * abs(r.aproximado):
        out.approx += f" ± {number(r.error_acotado, 2)}"
    if not out.rows and out.approx:
        out.rows, out.approx = [{"label": "", "tex": "", "text": out.approx}], ""
    kind, name, why = SEALS[r.sello.verdict]
    out.seal = {"id": kind, "name": name, "why": why, "how": "" if r.sello.method.casefold() == why.casefold() else r.sello.method}
    if not out.rows and not (r.grafica and (r.grafica.series or r.grafica.mallas)):      # sin nada que enseñar, el sello no puede hablar de «un valor aproximado»
        out.rows = [{"label": "", "tex": "", "text": "No se puede calcular"}]
        out.seal = {"id": "warn", "name": "Sin resultado", "why": said(r.sello.detail.removeprefix("no hay ningún verificador externo aplicable; ")) or "El motor no ha llegado a un resultado", "how": ""}
    inner = {s.label for s in r.traza.steps if s.rule == "resolver.condicion"} if _told(r.traza) else set()
    out.hypotheses = [{"text": said(a), "verdict": b, "ok": not re.search(r"no se cumple|^falla|^no\b", b)} for a, b in r.hipotesis if b != "regla disponible" and a not in inner]
    out.notes = ([said(reason[1] or reason[2])] if reason else []) + ([said(renamed)] if renamed else []) + [said(str(a)) for a in r.avisos]
    if isinstance(given, _Read) and (spare := [named(k, op) for k in dict.keys(given) if k not in given.read]):
        out.notes.append(("Este dato no se ha usado: " if len(spare) == 1 else "Estos datos no se han usado: ") + ", ".join(spare))
    out.conventions = " · ".join(r.convenciones.as_lines())
    out.steps = _steps(r.traza)
    g = r.grafica
    if g:
        out.curves = [(s.name, list(s.xs), list(s.ys), tuple(s.discontinuities)) for s in g.series if len(s.xs)]
        out.zones = [(list(s.xs), list(s.ys)) for s in g.zonas]
        out.x, out.y, out.about = g.x_label, g.y_label, g.description
        out.area = op in ("integrar", "impropia") and len(out.curves) == 1
        out.equal = op == "geometria" or op == "complejo" or op == "aplicacion_integral" and isinstance(entry, dict) and "_polar" in str(entry.get("tipo"))
        out.space = curves_3d(g), [(m.name, m.nu, m.nv, list(m.puntos)) for m in g.mallas]
    out.send = sendable(r) or ""
    if not any(len(w) == 1 and w not in "ei" for w in re.findall(r"[A-Za-z]+", out.send)):
        out.send = ""                                       # un número no se deriva ni se estudia
    out.copy = "\n".join((f"{f['label']}: " if f["label"] else "") + f["text"] for f in out.rows) + (f"\n≈ {out.approx}" if out.approx else "")
    return out


__all__ = ["LEVELS", "SEALS", "Solved", "at_level", "curves_3d", "number", "said", "sendable", "solve"]
