# SPDX-License-Identifier: MIT
"""Una operación de Matemáticas resuelta y lista para enseñar: resultado, sello, hipótesis, pasos y gráfica. Las cuentas son del motor."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from fractions import Fraction

from academic_core.application import math_catalog as K
from academic_core.application.math_entry import matrix_tex, split, statement, tex
from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import expresiones_ast, latex_expr, mvexpr_presentacion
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
    about: str = ""                                         # la gráfica en palabras
    space: tuple[list, list] = field(default_factory=lambda: ([], []))
    send: str = ""                                          # lo que se puede mandar a otra operación
    copy: str = ""


_GREEK = dict(zip("αβγδεζηθκλμνξπρστφχψωΣΔΩ", "alpha beta gamma delta epsilon zeta eta theta kappa lambda mu nu xi pi rho sigma tau varphi chi psi omega Sigma Delta Omega".split(), strict=True))
_BELOW = str.maketrans("₀₁₂₃₄₅₆₇₈₉ₙₖ", "0123456789nk")
_WORDS = re.compile(r"(?:a?(?:rc)?(?:sin|sen|cos|tan|tg|sec|csc|cot)h?|sqrt|raiz|exp|ln|log|abs|erf|gamma|pi|oo|sign|max|min|u)$")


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
    if re.search(r"[:;?…≈∈«»\[\]′']", t) or any(not _WORDS.match(w) for w in re.findall(r"[A-Za-zÀ-ÿα-ωΑ-Ω]{2,}", t)):
        return ""
    if t.count("=") == 1 and not re.search(r"[<>]", t):
        a, b = t.split("=")
        return latex_expr.une(_side(a), _formula(b), sep=" = ")
    return tex(re.sub(r"\be\^\(−", "e^(-", t))


def _side(text: str) -> str:
    """Lo que va a la izquierda del igual: un nombre (φ, a₁, f′(x)) o una expresión."""
    m = re.fullmatch(r"\s*([A-Za-zα-ωΑ-Ω])_?([₀-₉ₙₖ]*|[A-Za-z0-9])([′']*)(\(\w\))?\s*", text)
    if not m:
        return _formula(text)
    name = "\\" + _GREEK[m[1]] if m[1] in _GREEK else m[1]
    return name + (f"_{{{m[2].translate(_BELOW)}}}" if m[2] else "") + "'" * len(m[3]) + (rf"\left({m[4][1]}\right)" if m[4] else "")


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
            cells = [[_row(v)["text"] for v in f] for f in value]
            return {"label": label, "tex": matrix_tex(cells) if len({len(f) for f in cells}) == 1 else "", "text": "; ".join(", ".join(f) for f in cells)}
        cells = [_row(v)["text"] for v in value]
        return {"label": label, "tex": "", "text": ("; " if any("," in c for c in cells) else ", ").join(cells)}
    if value is None:
        return {"label": label, "tex": "", "text": "—"}
    text = re.sub(r"\((\w) - 0\)", r"\1", re.sub(r"(?<=[\[ ,(])'([^']*)'", r"\1", str(value).strip()))
    text = re.sub(r"(\b[a-z])\^1\b", r"\1", text)
    if not label:
        m = re.match(r"([^:=;()\[]{2,40}): (.+)$", text) or re.match(r"([^:=;()]*\w{2}[^:=;()]*(?:\([^()=;]*\)|\[[^\]=;]*\])?|[∫∬∭∮][^=;:]*|[A-Z]\[[^\]]*\]) = (.+)$", text)
        if m and len(m[1]) <= 40 and not re.search(r"\b\d", m[1]) and not _formula(text):
            return _row(m[2], m[1].strip()[0].upper() + m[1].strip()[1:] if ": " in text[:len(m[1]) + 2] else m[1].strip())
    m = re.match(r"(.+) ≈ (-?[\d.]+)$", text)
    if m and _formula(m[1]):
        if m[1].strip() == m[2]:
            return _row(m[2], label)
        return {"label": label, "tex": rf"{_formula(m[1])} \approx {m[2].replace('.', ',')}", "text": _comma(text)}
    return {"label": label, "tex": _formula(text), "text": text if re.search(r"[A-Za-z]\.[a-z]|0x", text) else _comma(text)}


def _apart(line: str) -> list[str]:
    """«a = 5, b = 7» son dos resultados."""
    parts = split(line, ",")
    return parts if len(parts) > 1 and all(re.fullmatch(r"[^=≈<>]{1,24} = [^=]+", p) for p in parts) else [line]


def _name(key: str) -> str:
    key = key.replace("_", " ").replace("R tau", "R(τ)").replace("infimo", "ínfimo")
    return key[0].upper() + key[1:] if re.match(r"[a-zà-ÿ]{4}", key) else key


def _rows(exact: object, expr: object, asked: dict) -> list[dict]:
    if isinstance(expr, expresiones_ast.Expr):
        region = re.search(r"región de convergencia: (.+)$", exact) if isinstance(exact, str) else None
        return [_row(expr)] + ([{"label": "Región de convergencia", "tex": "", "text": _comma(region[1])}] if region else [])
    if exact is None:
        return []
    if isinstance(exact, dict):                             # sin repetir lo que ya se había escrito
        return [_row(v, _name(str(k))) for k, v in exact.items() if k not in asked or str(asked[k]) != str(v)][:_MOST]
    if isinstance(exact, (list, tuple)):
        return [_row(v) for v in exact][:_MOST]
    lines = [t for t in str(exact).split("\n") if t.strip()]
    if len(lines) == 1:
        parts = split(lines[0], ";")
        if len(parts) > 1 and all(len(p) > 2 for p in parts):
            lines = parts
    lines = [p for t in lines for p in _apart(t.strip())]
    return [_row(t) for t in lines if not t.startswith("MATLAB/Octave ->")][:_MOST]


def said(text: str) -> str:
    """Una frase del motor: mayúscula, coma decimal y sin las claves internas del proyecto."""
    text = re.sub(r"\s*\([^()]*§[^()]*\)|\s*§\d[\w.]*", "", text)
    t = _comma(re.sub(r"\s*(?:de|del motor) [TE]-?\d+(?:\.\d+)?\b", "", text.strip()))
    if not t:
        return ""
    t = t[:-1] if t.endswith(".") and not t.endswith("..") else t
    return t[0].upper() + t[1:] if re.match(r"(?:[a-zà-ÿ]{3,}|se|el|la|un|en|no|es|si)[ ,:]", t) and not re.match(r"(?:sin|sen|cos|tan|exp|det|lim|ln) ", t) else t


def _steps(trace) -> list[dict]:
    """Los pasos para leer. El motor añade a algunas operaciones su objetivo declarado: solo se enseña si no hay nada más."""
    declared = [s for s in trace.steps if s.before.startswith("objetivo declarado")]
    real = [s for s in trace.steps if s not in declared and s.after != "declarado"]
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
                    "conditions": "; ".join(s.conditions), "rule": s.rule, "others": [{"name": m, "why": r} for m, r in s.alternatives], "level": level, "kind": s.kind})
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


def solve(op: str, entry: object) -> Solved:
    K.operations()
    r = C.calcular(C.Peticion(op, entry, nivel=DETALLADO))
    exact = re.sub(r" ≈ -?[\d.]+(?:e[-+]?\d+)?$", "", r.exacto) if isinstance(r.exacto, str) and r.aproximado is not None else r.exacto
    rows = _rows(exact, r.exacto_expr, entry if isinstance(entry, dict) else {})
    out = Solved(op, statement(op, entry), [f for f in rows if f["text"]])
    out.approx = _approx(r.aproximado)
    if op == "resolver":                                    # las soluciones, con su incógnita delante
        x = entry.get("var", "x") if isinstance(entry, dict) else "x"
        out.rows = [f | {"tex": f"{tex(x)} = {f['tex']}", "text": f"{x} = {f['text']}"} if f["tex"] and "=" not in f["text"] else f for f in out.rows]
    if len(out.rows) == 1 and out.approx.replace("−", "-") == out.rows[0]["text"].replace("−", "-"):
        out.approx = ""
    if out.approx and r.error_acotado and r.error_acotado > 1e-15 * abs(r.aproximado):
        out.approx += f" ± {number(r.error_acotado, 2)}"
    if not out.rows and out.approx:
        out.rows, out.approx = [{"label": "", "tex": "", "text": out.approx}], ""
    kind, name, why = SEALS[r.sello.verdict]
    out.seal = {"id": kind, "name": name, "why": why, "how": r.sello.method}
    out.hypotheses = [{"text": a, "verdict": b, "ok": not re.search(r"no se cumple|^falla|^no\b", b)} for a, b in r.hipotesis]
    out.notes = [said(str(a)) for a in r.avisos]
    out.conventions = " · ".join(r.convenciones.as_lines())
    out.steps = _steps(r.traza)
    g = r.grafica
    if g:
        out.curves = [(s.name, list(s.xs), list(s.ys), tuple(s.discontinuities)) for s in g.series if len(s.xs)]
        out.x, out.y, out.about = g.x_label, g.y_label, g.description
        out.area = op in ("integrar", "impropia") and len(out.curves) == 1
        out.space = curves_3d(g), [(m.name, m.nu, m.nv, list(m.puntos)) for m in g.mallas]
    out.send = sendable(r) or ""
    if not any(len(w) == 1 and w not in "ei" for w in re.findall(r"[A-Za-z]+", out.send)):
        out.send = ""                                       # un número no se deriva ni se estudia
    out.copy = "\n".join((f"{f['label']}: " if f["label"] else "") + f["text"] for f in out.rows) + (f"\n≈ {out.approx}" if out.approx else "")
    return out


__all__ = ["LEVELS", "SEALS", "Solved", "at_level", "curves_3d", "number", "said", "sendable", "solve"]
