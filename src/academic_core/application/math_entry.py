# SPDX-License-Identifier: MIT
"""La entrada de una operación de Matemáticas como campos que se escriben, y su enunciado como fórmula.

En los campos, una lista es «1, 2, 3», una matriz «1, 2; 3, 4» (o «1 2; 3 4») y unos valores con nombre «x = 3, y = 2». Lo que tiene más
niveles se escribe en JSON. Un campo vacío no se manda: el motor usa lo suyo.
"""

from __future__ import annotations

import json
import re

from academic_core.application import math_labels
from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import latex_expr

LABELS = {
    "condiciones": "Condiciones", "vale": "Tiene que valer", "tangente_en": "Recta tangente en", "pendiente": "Pendiente", "paralela": "Paralela a", "perpendicular": "Perpendicular a", "paralelo": "Paralelo a", "corta": "Corta en perpendicular a", "contiene": "Contiene a", "contenida": "Contenida en", "pasa": "Pasa por", "que": "Qué",
    "busca": "Se busca", "sujeto": "Sabiendo que", "nombres": "Qué es cada letra", "enteras": "Solo números enteros", "se_supone": "Se da por supuesto", "bolzano": "Bolzano en el intervalo", "ceros": "Buscar dónde vale 0", "mide": "Qué se mide", "positivas": "Solo medidas positivas", "repite": "Se pueden repetir", "cifras": "Cifras", "largo": "Cuántas cifras", "partes": "A cuánto va cada uno", "inverso": "Inversamente", "condicion_final": "Tienen que ser", "para_que": "Tiene que ser", "cateto": "Recta de un cateto", "hipotenusa": "Recta de la hipotenusa", "longitud_hipotenusa": "Longitud de la hipotenusa", "objetos": "Puntos, rectas y planos", "bolas": "Bolas", "reemplazo": "Se devuelven", "sabiendo": "Se sabe que", "dados": "Dados", "signo": "Comparación", "valor": "Valor", "baraja": "Cartas de la baraja", "rasgos": "Qué carta", "junta": "Se juntan con", "evidencia": "Lo que se observa",
    "recta": "Recta", "recta2": "La otra recta", "plano": "Plano", "plano2": "El otro plano", "plano3": "El tercer plano", "figura": "Figura",
    "expr": "Expresión", "pide": "Lo que se pide", "var": "Variable", "vars": "Variables", "a": "a", "b": "b", "integrando": "Integrando", "desde": "Desde", "hasta": "Hasta", "punto": "Punto", "lado": "Lado", "matriz": "Matriz A", "matrices": "Matrices", "incognitas": "Incógnitas", "tangente": "Que sea tangente", "propiedad": "Que sea", "B": "Matriz B", "ecuacion": "Ecuación", "ecuaciones": "Ecuaciones",
    "termino": "Término general", "n0": "Desde n =", "orden": "Orden", "centro": "Centro", "x0": "x₀", "x1": "Hasta x", "y0": "y₀", "valores": "Valores", "parametros": "Parámetros", "suceso": "Suceso", "dist": "Distribución", "ley": "Ley", "datos": "Datos", "nivel": "Nivel de confianza",
    "cuerpo": "Cuerpo", "trozos": "Trozos", "letra": "Letra", "campo": "Campo", "curva": "Curva", "superficie": "Superficie", "region": "Región", "limites": "Límites", "direccion": "Dirección", "vectores": "Vectores", "aristas": "Aristas", "izquierda": "Por la izquierda", "derecha": "Por la derecha", "derivable": "Que sea derivable",
    "iniciales": "Valores iniciales", "ca": "Condición en a", "cb": "Condición en b", "polo": "Polo", "radio": "Radio", "tramos": "Tramos", "actividades": "Actividades", "probabilidades": "Probabilidades", "probs": "Probabilidades", "texto": "Texto", "formula": "Fórmula", "funciones": "Funciones",
    "codigo": "Código", "metodo": "Método", "teorema": "Teorema", "objetivo": "Objetivo", "restricciones": "Restricciones", "enteros": "Solo números enteros", "tipo": "Tipo", "calculo": "Cálculo", "sistema": "Coordenadas", "origen": "Desde coordenadas", "eje": "Eje", "previas": "Probabilidades previas", "verosimilitudes": "Verosimilitudes", "flujos": "Flujos", "media": "Media", "exitos": "Éxitos",
    "consulta": "Pregunta", "familia": "Familia", "generadores": "Generadores", "parametro": "Parámetro", "lambda": "λ", "mu": "μ", "omega": "ω", "simular": "Pasos simulados", "dato": "Lo que se sabe", "cuadrante": "Cuadrante", "factor": "Por cuánto se multiplica", "cada": "Cada cuánto tiempo", "clientes": "Clientes", "muestras": "Muestras", "grado": "Grado", "inicial": "Inicial", "final": "Final",
    "coef": "Coeficiente", "puntos": "Puntos", "restos": "Restos", "modulos": "Módulos", "conjunto": "Desigualdades", "dimensiones": "Unidades", "topologia": "Conexión", "componentes": "Componentes", "tiempo": "Tiempo", "numero": "Número", "precision": "Precisión", "base": "Base", "ranurado": "Ranurado",
    "medidas": "Medidas", "error": "Error", "comandos": "Órdenes", "capas": "Capas", "pasos": "Pasos", "variante": "Variante", "densidad": "Densidad", "potencial": "Potencial", "f_arriba": "u en el lado de arriba", "k": "k", "n": "n", "simplificado": "Simplificado", "porcentajes": "Porcentajes", "dep": "Variable dependiente",
    "magnitudes": "Las cantidades, con una letra", "sabe": "Se sabe cómo cambia", "ritmo": "Lo que cambia por unidad de tiempo", "ahora": "En ese momento", "nombre": "Cómo se llama", "unidad": "Unidad",
}
_NUMBER = re.compile(r"[-−+]?\d+(?:[.]\d+)?(?:[eE][-+]?\d+)?$")
_WIDE = frozenset({"expr", "integrando", "ecuacion", "codigo", "texto", "formula", "certificado"})


def split(text: str, mark: str) -> list[str]:
    """Parte por ``mark`` sin entrar en paréntesis."""
    out, deep, piece = [], 0, ""
    for c in text:
        deep += (c in "([{") - (c in ")]}")
        if c == mark and deep <= 0:
            out.append(piece.strip())
            piece = ""
        else:
            piece += c
    return [*out, piece.strip()]


def _scalar(v: object) -> bool:
    return isinstance(v, (str, int, float)) and not isinstance(v, bool) and not (isinstance(v, str) and re.search(r"[,;=]", v))


_DATUM = re.compile(r"\s*[^\W\d_]'*\([^,;=]+\)\s*=[^,;=]+")       # y'(1) = 0


def kind(value: object) -> str:
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, str):
        return "text"
    if isinstance(value, (int, float)):
        return "number"
    if isinstance(value, list) and value and (all(_scalar(v) for v in value) or all(isinstance(v, str) and _DATUM.fullmatch(v) for v in value)):
        return "list"
    if isinstance(value, list) and value and all(isinstance(r, list) and len(r) == len(value[0]) and r and all(_scalar(v) for v in r) for r in value):
        return "matrix"
    if isinstance(value, list) and value and all(isinstance(v, str) and v.strip() and ";" not in v for v in value):
        return "lines"                                        # ecuaciones o rectas: x-1=y=z; (1+t, 1, 0)
    if isinstance(value, dict) and value and all(_scalar(v) for v in value.values()):
        return "pairs"
    return "json"


def _written(v: object) -> str:
    return repr(v) if isinstance(v, float) and v != int(v) else str(int(v)) if isinstance(v, float) else str(v)


def write(value: object) -> str:
    """Como se escribe en su campo."""
    how = kind(value)
    if how == "bool":
        return "sí" if value else "no"
    if how in ("text", "number"):
        return _written(value)
    if how == "list":
        return ", ".join(_written(v) for v in value)
    if how == "lines":
        return "; ".join(value)
    if how == "matrix":
        return "; ".join(", ".join(_written(v) for v in r) for r in value)
    if how == "pairs":
        return ", ".join(f"{k} = {_written(v)}" for k, v in value.items())
    return json.dumps(value, ensure_ascii=False)


def _worded(model: object) -> bool:
    """¿Esta entrada lleva sus números como texto («1/2», «0.05»)? Entonces todos siguen siéndolo."""
    if isinstance(model, dict):
        model = list(model.values())
    if isinstance(model, list) and model:
        return all(_worded(v) for v in model)
    return isinstance(model, str)


def _mixed(model: object) -> bool:
    """Enteros y textos juntos («1», «1.5»): lo que no sea entero se queda como texto."""
    flat = [v for r in model for v in (r if isinstance(r, list) else [r])] if isinstance(model, list) else []
    return any(isinstance(v, str) for v in flat) and not any(isinstance(v, float) for v in flat)


def _one(text: str, worded: bool | str = False) -> object:
    if worded and not re.fullmatch(r"\s*[-−]?\d+\s*", text) or worded is True:
        return text.strip()
    t = text.strip().replace("−", "-")
    if _NUMBER.match(t):
        return float(t) if re.search(r"[.eE]", t) else int(t)
    return text.strip()


def read(text: str, model: object, label: str = "El campo") -> object:
    """Lo escrito en un campo cuyo ejemplo es ``model``."""
    t, how, worded = text.strip(), kind(model), _worded(model) or _mixed(model) and "mixed"
    if how == "text":
        return t
    if how == "number":
        return _one(re.sub(r"(?<=\d),(?=\d)", ".", t))
    if how == "bool":
        return t.lower() in ("sí", "si", "true", "1")
    if t[:1] in "[{" or how == "json":
        try:
            return json.loads(t)
        except json.JSONDecodeError as exc:
            raise C.error("BAD_INPUT", f"«{label}» no está bien escrito: hay un error en la columna {exc.colno}") from exc
    if how == "list":
        return [_one(v, worded) for v in split(t, ",") if v]
    if how == "lines":
        return [v.strip() for v in split(t, ";") if v.strip()]
    if how == "matrix":
        rows = [[_one(v, worded) for v in (split(r, ",") if len(split(r, ",")) > 1 else r.split())] for r in split(t, ";") if r]
        if len({len(r) for r in rows}) > 1:
            raise C.error("BAD_INPUT", f"en «{label}» las filas no tienen los mismos números: se escribe por filas, 1, 2; 3, 4")
        return rows
    pairs = {}
    for part in split(t, ","):
        k, eq, v = part.partition("=")
        if not eq or not k.strip() or not v.strip():
            raise C.error("BAD_INPUT", f"«{label}» se escribe con nombre y valor: x = 3, y = 2")
        pairs[k.strip()] = _one(v, isinstance(model.get(k.strip()), str) if k.strip() in model else worded)
    return pairs


def label(key: str, value: object, op: str = "") -> str:
    """El rótulo de un campo. «A», «B» y «C» son puntos si traen dos o tres números, y matrices si traen filas."""
    if len(key) == 1 and key in "ABCPQ" and kind(value) == "list":
        return f"Punto {key}"
    return named(key, op)


def named(key: str, op: str = "") -> str:
    return math_labels.OF.get((op, key)) or LABELS.get(key) or math_labels.name(key, op)


def fields(model: object, texts: dict[str, str] | None = None, op: str = "") -> list[dict]:
    """Los campos de una entrada con la forma de ``model``. ``texts``: lo escrito, si ya hay algo."""
    items = model.items() if isinstance(model, dict) else (("", model),)
    out = []
    for key, value in items:
        how = kind(value)
        text = (texts or {}).get(key, write(value))
        out.append({"key": key, "label": label(key, value, op) if key else "Escribe la fórmula", "value": text, "kind": how, "wide": not key or key in _WIDE or how in ("json", "matrix") or len(text) > 28})
    return out


def build(model: object, texts: dict[str, str], op: str = "") -> object:
    """Lo escrito, como lo quiere el motor."""
    if not isinstance(model, dict):
        t = texts.get("", write(model)).strip()
        if not t:
            raise C.error("BAD_INPUT", "falta la fórmula")
        return t
    out = {}
    for key, value in model.items():
        text = texts.get(key, write(value))
        if text.strip():
            out[key] = read(text, value, label(key, value, op))
    return out


def raw(text: str) -> object:
    """La entrada escrita de una vez: JSON si empieza por «{» o «[»; si no, la fórmula."""
    t = text.strip()
    if t[:1] in "{[":
        try:
            return json.loads(t)
        except json.JSONDecodeError as exc:
            raise C.error("BAD_INPUT", f"la entrada estructurada no es JSON válido (línea {exc.lineno}, columna {exc.colno})") from exc
    return t


# ---------------------------------------------------------------- el enunciado como fórmula

_GREEK = {"α": "alpha", "β": "beta", "δ": "delta", "ε": "varepsilon", "ζ": "zeta", "η": "eta", "θ": "theta", "κ": "kappa", "λ": "lambda", "μ": "mu", "ν": "nu", "ξ": "xi", "ρ": "rho", "σ": "sigma", "τ": "tau", "φ": "varphi", "χ": "chi", "ψ": "psi", "ω": "omega"}
_GREEK_ALONE = re.compile(r"(?<![^\W\d_])[α-ω](?![^\W\d_])")


def tex(value: object) -> str:
    """LaTeX de una expresión escrita, o vacío si no lo es."""
    t = str(value).strip().replace("δ(", "delta(")          # el impulso, no la letra
    t = re.sub(r"(?<![^\W\d_])([^\W\d_])([₀-₉]+)", lambda m: m[1] + m[2].translate(str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")), t)      # ω₀
    greek = [c for c in dict.fromkeys(_GREEK_ALONE.findall(t)) if c in _GREEK]
    spare = [c for c in "JQKYWUV" if c not in t]
    if greek and len(greek) <= len(spare):                    # el motor no lee letras griegas: van con otra y vuelven al escribirlas
        swap = dict(zip(greek, spare, strict=False))
        out = tex(_GREEK_ALONE.sub(lambda m: swap.get(m[0], m[0]), t))
        for c, s in swap.items():
            out = re.sub(rf"(?<![A-Za-z\\]){s}(?![A-Za-z])", lambda _m, c=c: rf"\{_GREEK[c]}", out)
        return out
    if t in ("oo", "+oo", "∞", "+∞", "inf"):
        return r"\infty"
    if t in ("-oo", "-∞", "−∞", "-inf"):
        return r"-\infty"
    t = re.sub(r"(?<!\w)u(?=\([^(),]*\))", "heaviside", t)      # u(t − 1) es el escalón, no u por un paréntesis
    return re.sub(r"(^|[=(&]\s*)\\frac\{-(\d+)\}", r"\1-\\frac{\2}", latex_expr.de_texto(t)).replace(r"\operatorname{H}", "u")


def matrix_tex(rows: object) -> str:
    if not isinstance(rows, list) or not rows or not all(isinstance(r, list) for r in rows):
        return ""
    cells = [[tex(v) for v in r] for r in rows]
    return r"\begin{pmatrix}" + r" \\ ".join(" & ".join(r) for r in cells) + r"\end{pmatrix}" if all(all(r) for r in cells) else ""


def _sum(e: dict) -> str:
    var = str(e.get("var", "n"))
    return latex_expr.une(rf"\sum_{{{tex(var)}={tex(e.get('desde', e.get('n0', 1)))}}}^{{{tex(e.get('hasta', 'oo'))}}} ", _around(e.get("termino", "")), sep="")


def _around(value: object) -> str:
    t = tex(value)
    return rf"\left({t}\right)" if re.search(r"[+-]", re.sub(r"\{[^{}]*\}|\\left\(.*?\\right\)", "", t)) else t


_SIGNS = {"<": "<", ">": ">", "<=": r"\leq", ">=": r"\geq", "≤": r"\leq", "≥": r"\geq"}


def _equation(text: str) -> str:
    sides = re.split(r"(<=|>=|=|<|>|≤|≥)", text)
    if len(sides) > 3 and all(s in _SIGNS for s in sides[1::2]) and all(tex(s) for s in sides[::2]):      # 1 < x + 2 < 5
        return tex(sides[0]) + "".join(f" {_SIGNS[s]} {tex(b)}" for s, b in zip(sides[1::2], sides[2::2], strict=True))
    if len(sides) != 3:
        return tex(text)
    # y'' se escribe con sus comillas; el motor las lee aparte
    def side(s: str) -> str:
        bare = re.sub(r"([a-z])('+)(?:\((\w)\))?", lambda m: f"{m[1]}_{len(m[2])}", s)
        return re.sub(r"([a-z])_\{([1-4])\}", lambda m: m[1] + "'" * int(m[2]), tex(bare)) if "'" in s else tex(s)
    return latex_expr.une(side(sides[0]), side(sides[2]), sep=" " + {"<=": r"\leq", ">=": r"\geq", "≤": r"\leq", "≥": r"\geq"}.get(sides[1], sides[1]) + " ")


def _given(e: dict) -> str:
    """Los valores iniciales, detrás de la ecuación: y(0) = 1, y'(0) = 0."""
    out = []
    values = e.get("iniciales") if isinstance(e.get("iniciales"), (list, tuple)) else ()
    primed = re.search(r"(?<![^\W\d_])(?:d(?:\^?\d|[²³])?\s*([^\W\d_])\s*/\s*d|([^\W\d_])['′″])", str(e["ecuacion"]))
    name = str(e.get("funcion") or primed and (primed[1] or primed[2]) or "y")
    for k, v in enumerate(values):
        m = re.fullmatch(r"\s*([^\W\d_])('*)\((.+?)\)\s*=\s*(.+)", str(v))
        f, primes, at, value = m.groups() if m else (name, "'" * k, str(e.get("t0") or 0), str(v))
        if not tex(at) or not tex(value):
            return ""
        out.append(rf"{f}{primes}\left({tex(at)}\right) = {tex(value)}")
    return r",\quad " + r",\; ".join(out) if out else ""


def statement(op: str, entry: object) -> str:  # noqa: C901 - un caso por forma de escribirlo
    """LaTeX de lo que se pide. Vacío si no hay una forma mejor que los campos."""
    if isinstance(entry, str):
        if op in ("edo", "resolver", "resolver_inequidad"):
            return _equation(entry)
        body = tex(entry)
        if op == "derivar" and body:
            return rf"\frac{{\mathrm{{d}}}}{{\mathrm{{d}}x}}\left({body}\right)" if "x" in entry else body
        if op in ("laplace", "transformada_z") and body:
            return rf"\mathrm{{{'L' if op == 'laplace' else 'Z'}}}\left\{{{body}\right\}}"
        return body
    if not isinstance(entry, dict):
        return ""
    e, var = entry, tex(entry.get("var", "x"))
    f = tex(e.get("expr", e.get("integrando", e.get("f", "")))) if not isinstance(e.get("expr", ""), (list, dict)) else ""
    if op in ("integrar", "impropia") and f:
        a, b = e.get("desde", e.get("a")), e.get("hasta", e.get("b"))
        if a is not None and b is not None and tex(a) and tex(b):
            return rf"\int_{{{tex(a)}}}^{{{tex(b)}}} {_around(e.get('expr', e.get('integrando')))}\,\mathrm{{d}}{var}"
    if op == "primitiva" and f:
        return rf"\int {_around(e['expr'])}\,\mathrm{{d}}{var}"
    if op == "limite" and f and tex(e.get("punto", "")):
        side = {"+": "^{+}", "-": "^{-}"}.get(str(e.get("lado", "")), "")
        return rf"\lim_{{{var} \to {tex(e['punto'])}{side}}} {_around(e['expr'])}"
    if op == "derivar" and f and e.get("punto") is not None and tex(e["punto"]):
        return rf"f\left({var}\right) = {f},\quad f'\left({tex(e['punto'])}\right)"
    if op == "derivar" and f:
        n = int(e.get("orden", 1)) if str(e.get("orden", 1)).isdigit() else 1
        up = f"^{{{n}}}" if n > 1 else f"^{{{e['orden']}}}" if str(e.get("orden", "")).strip() in ("n", "m", "k") else ""
        others = {w for w in re.findall(r"[^\W\d_]+", str(e["expr"])) if len(w) == 1 and w not in "ei"} - {str(e.get("var", "x"))}
        if {str(e.get("var", "x")), *others} >= {"x", "y"}:                      # f(x, y): derivada parcial
            return rf"\frac{{\partial{up}}}{{\partial {var}{up}}}\left({f}\right)"
        return rf"\frac{{\mathrm{{d}}{up}}}{{\mathrm{{d}}{var}{up}}}\left({f}\right)"
    if op == "laplace" and "F" in e and tex(e["F"]):
        return rf"F\left(s\right) = {tex(e['F'])}"
    if op == "serie":
        return _sum(e)
    if op in ("lineal", "matriz", "algebra", "teorema_lineal", "espacios") and matrix_tex(e.get("matriz")):
        extra = matrix_tex(e["B"]) if "B" in e else matrix_tex([[v] for v in e["b"]]) if isinstance(e.get("b"), list) else ""
        return matrix_tex(e["matriz"]) + (rf"\;{extra}" if "B" in e else rf"\,x = {extra}" if extra else "")
    if op == "resolver" and e.get("ecuaciones"):
        lines = [_equation(t) for t in split(str(e["ecuaciones"]), ";") if t]
        return r"\begin{cases}" + r" \\ ".join(lines) + r"\end{cases}" if lines and all(lines) else ""
    if op == "geometria" and (lines := [_equation(str(e[k])) for k in ("recta", "recta2", "plano", "plano2", "plano3") if e.get(k)]) and all(lines):
        return r"\begin{cases}" + r" \\ ".join(lines) + r"\end{cases}" if len(lines) > 1 else lines[0]
    if "ecuacion" in e:
        written = _equation(str(e["ecuacion"]))
        return written + _given(e) if written and op == "edo" and e.get("calculo") == "pvi" else written
    if op == "igualdad":
        return latex_expr.une(tex(e.get("a", "")), tex(e.get("b", "")), sep=r" = ")
    if f and ("expr" in e or "f" in e):
        free = sorted({w for w in re.findall(r"[^\W\d_]+", str(e.get("expr", e.get("f")))) if len(w) == 1 and w not in "ei"})
        names = [tex(v) for v in e["vars"]] if isinstance(e.get("vars"), list) else [var] if "var" in e else [tex(w) for w in free]
        if not names or len(names) > 4:
            return f
        g = tex(e["g"]) if isinstance(e.get("g"), str) else ""
        of = rf"\left({', '.join(names)}\right)"
        return f"f{of} = {f}" + (rf",\quad g{of} = {g}" if g else "")
    return ""


__all__ = ["LABELS", "build", "fields", "kind", "label", "matrix_tex", "named", "raw", "read", "split", "statement", "tex", "write"]
