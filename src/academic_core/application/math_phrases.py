# SPDX-License-Identifier: MIT
"""Lo que se pide con palabras: «mcd de 12 y 18», «recta tangente a x² en x = 1», «P(X ≤ 3) con X ~ B(10, 0.3)», un sistema de ecuaciones.

Cada regla mira la frase en minúsculas y sin acentos, y recorta de la original. :func:`readable` es la red de seguridad: el motor lee una
palabra suelta como un producto de letras («dominio» = d·o·m·i·n·i·o), así que con una palabra sin entender no se propone nada.
"""

from __future__ import annotations

import re

from academic_core.application.math_catalog import plain
from academic_core.application.math_entry import split
from academic_core.application.math_phrases_base import AND as _AND, CURVE as _CURVE, VEC as _VEC, Guess, body as _body, coordinates as _coordinates, counter as _counter, letters as _letters, number as _int, readable, var as _var, vector as _vector
from academic_core.application.math_phrases_areas import RULES as _AREAS
from academic_core.application.math_phrases_averages import RULES as _AVERAGES
from academic_core.application.math_phrases_chance import RULES as _CHANCE
from academic_core.application.math_phrases_complex import RULES as _COMPLEX
from academic_core.application.math_phrases_conditions import RULES as _CONDITIONS
from academic_core.application.math_phrases_counted_things import RULES as _THINGS
from academic_core.application.math_phrases_counting import RULES as _COUNTING
from academic_core.application.math_phrases_curves import RULES as _CURVES
from academic_core.application.math_phrases_discrete import RULES as _DISCRETE
from academic_core.application.math_phrases_distributions import RULES as _DISTRIBUTIONS
from academic_core.application.math_phrases_everyday import RULES as _EVERYDAY
from academic_core.application.math_phrases_estimates import RULES as _ESTIMATES
from academic_core.application.math_phrases_events import RULES as _EVENTS
from academic_core.application.math_phrases_everyday import put_inside
from academic_core.application.math_phrases_figures import RULES as _FIGURES
from academic_core.application.math_phrases_letter_so_that import RULES as _SO_THAT
from academic_core.application.math_phrases_many_events import LATE as _LATE_EVENTS
from academic_core.application.math_phrases_many_events import RULES as _MANY_EVENTS
from academic_core.application.math_phrases_points import RULES as _POINTS
from academic_core.application.math_phrases_overlapping_groups import RULES as _OVERLAPPING
from academic_core.application.math_phrases_people import RULES as _PEOPLE
from academic_core.application.math_phrases_production import RULES as _PRODUCTION
from academic_core.application.math_phrases_random_processes import RULES as _PROCESSES
from academic_core.application.math_phrases_school import RULES as _SCHOOL
from academic_core.application.math_phrases_units import RULES as _UNITS
from academic_core.application.math_phrases_circles_polygons import RULES as _CIRCLES
from academic_core.application.math_phrases_programming import RULES as _PROGRAMMING
from academic_core.application.math_phrases_told_problems import RULES as _TOLD
from academic_core.application.math_phrases_triangles import RULES as _TRIANGLES
from academic_core.application.math_phrases_geometry import RULES as _GEOMETRY
from academic_core.application.math_phrases_lines import RULES as _LINES
from academic_core.application.math_phrases_measures import RULES as _MEASURES
from academic_core.application.math_phrases_numbers import RULES as _NUMBERS, whole_division
from academic_core.application.math_phrases_unknown_letter import RULES as _LETTER
from academic_core.application.math_phrases_vectors import RULES as _VECTORS
from academic_core.application.math_phrases_word_equations import RULES as _WORD_EQUATIONS
from academic_core.domain.circuits.mathlab import derive_mv, edo_datos_iniciales, mvexpr_evaluacion_especiales, mvexpr_parser, mvexpr_presentacion
from academic_core.domain.circuits.mathlab import polinomios_multivariables as poly
from academic_core.errors import AcademicCoreError


# -- sistemas
_VERBS = r"(?:resuelve|resolver|soluciona|solucionar|discute|discutir|estudia|clasifica|clasificar|analiza|halla (?:la )?soluci[oó]n (?:de|del)|calcula|di si es compatible)"


def _discussed(text: str) -> tuple[str, list[str], bool]:
    """Sin «discute…», «según los valores de a» ni «¿para qué valores de k es compatible?»: (sistema, parámetros, si hay que discutirlo)."""
    params: list[str] = []

    def which(m: re.Match) -> str:
        params.extend(v for v in m.groups() if v)
        return " "

    letter = r"([a-zλμα])\b(?:\s*(?:,|y)\s*([a-z])\b(?!\s*[=+*/-]))?"
    t = re.sub(rf"[,;]?\s*(?:seg[uú]n|en funci[oó]n)\s+(?:(?:los|el)\s+)?(?:(?:distintos |diferentes )?valor(?:es)?\s+)?(?:que tome\s+)?(?:del?\s+)?(?:(?:los |el )?par[aá]metros?\s+(?:real(?:es)?\s+)?)?{letter}\s*[,:]?", which, text, flags=re.IGNORECASE)
    t = re.sub(rf"^\W*(?:para|con)\s+qu[eé]\s+valor(?:es)?\s+(?:de |del )(?:par[aá]metro (?:real )?)?{letter}\s*,?", which, t, flags=re.IGNORECASE)
    t = re.sub(rf"^\W*(?:(?:halla|calcula|encuentra|determina|estudia)\s+)?(?:(?:el|los)\s+)?valor(?:es)?\s+(?:reales?\s+)?(?:de |del )(?:par[aá]metro (?:real )?)?{letter}\s*,?\s*(?:para (?:el |los )?(?:que|cual(?:es)?)|tal(?:es)? que|que hacen? que)\s+(?=(?:el )?sistema\b)", which, t, flags=re.IGNORECASE)
    t = re.sub(r"\s*,?\s*(?:(?:no )?ten(?:ga|gan)|no tiene) (?:infinitas |una (?:unica |única |sola )?|m[aá]s de una )?soluci[oó]n(?:es)?(?: [uú]nica)?\s*\??\.?$", "", t, flags=re.IGNORECASE)
    t = re.sub(r"\s*,?\s*(?:es|sea) (?:in)?compatible(?: (?:in)?determinado)?\s*\??$|\s*,?\s*tiene (?:infinitas |una (?:unica |única )?)?soluci[oó]n(?:es)?(?: [uú]nica)?\s*\??$", "", t, flags=re.IGNORECASE)
    asked_for = bool(params or re.search(r"\b(?:discut|clasific|compatib)", t, re.IGNORECASE))
    return re.sub(rf"^\W*{_VERBS}\s*:?\s+(?=[^=]*=)", "", t.strip(), flags=re.IGNORECASE), params, asked_for


def system(text: str) -> list[Guess]:
    """«x + y = 3; x − y = 1», también con comas o una por línea."""
    text, params, discuss = _discussed(text)
    t = re.sub(r"^.*?\bsistema\b(?:\s+de ecuaciones)?(?:\s+lineal(?:es)?)?\s*:?\s*", "", text, flags=re.IGNORECASE).strip(" {}")
    parts = [p.strip() for p in re.split(r"[;\n]|,(?![^(]*\))|(?<=[\w)]) (?:y|e) (?=[^=\s][^=]*=)", t) if p.strip()]
    if len(parts) < 2 or any(len(re.findall(r"(?<![<>])=", p)) != 1 or re.search(r"[<>'\[]", p) for p in parts) or not all(readable(p) for p in parts):
        return []
    rows = []
    for p in parts:
        left, right = p.split("=")
        try:
            rows.append(poly.as_poly(mvexpr_parser.parse(f"({left})-({right})")))
        except (AcademicCoreError, ValueError, RecursionError):
            return []
    letters = sorted({v for r in rows for v in poly.real_variables(r)} | {v for r in rows for u in poly.atoms_of(r) for v in _letters(poly.atom_text(u))}, key=lambda w: ("xyzwtuv".find(w) if w in "xyzwtuv" else 99, w))
    if len(letters) < 2 or any(not re.fullmatch(r"[^\W\d_](?:_?\w)?", u) for u in letters):
        return []
    if params and set(params) < set(letters) or discuss and len(letters) > len(rows) and len([v for v in letters if v in "xyzw"]) > 1:
        unknowns = [v for v in letters if v not in params] if params else [v for v in letters if v in "xyzw"]
        if by := _by_matrix(rows, unknowns):
            return [Guess("lineal", by[1].entry | {"incognitas": unknowns}, "La discusión de un sistema, caso a caso"), by[0]]
    nonlinear = any(len(mono) > 1 or mono and (mono[0][1] != 1 or poly.is_atom(mono[0][0])) for r in rows for mono in r)
    if len(letters) > len(rows) and (usual := [v for v in letters if v in "xyzw"]) and 1 < len(usual) < len(letters) and (by := _by_matrix(rows, usual)):
        return by                                            # «x + a·y = 1; x − y = 2»: la a es un parámetro
    if nonlinear and len(letters) > len(rows):
        return []
    return [Guess("resolver", {"ecuaciones": "; ".join(parts)}, f"Un sistema de {len(parts)} ecuaciones")] + ([] if nonlinear else _by_matrix(rows, letters))


def _by_matrix(rows: list, unknowns: list[str]) -> list[Guess]:
    """La matriz del sistema; los coeficientes pueden llevar otras letras («x + a·y = 1»)."""
    def written(p: dict) -> object:
        e = poly.to_expr(p)
        text = mvexpr_presentacion.text(e)
        return int(text) if re.fullmatch(r"-?\d+", text) else text

    matrix, free = [], []
    for r in rows:
        parts: dict[str, dict] = {u: {} for u in ("", *unknowns)}
        for mono, c in r.items():
            mine = [(n, k) for n, k in mono if n in unknowns]
            if len(mine) > 1 or mine and mine[0][1] != 1 or any(poly.is_atom(n) and poly.atom_text(n) != "e" for n, _k in mono):
                return []
            parts[mine[0][0] if mine else ""][tuple(q for q in mono if q[0] not in unknowns)] = c if mine else -c
        matrix.append([written(parts[u]) for u in unknowns])
        free.append(written(parts[""]))
    return [Guess("lineal", {"calculo": "sistema", "matriz": matrix, "b": free}, f"Con su matriz. Las incógnitas van en este orden: {', '.join(unknowns)}"),
            Guess("lineal", {"calculo": "rouche_capelli", "matriz": matrix, "b": free}, "También, discutirlo")]


# -- una función por forma de pedirlo; reciben los trozos de la frase original
def _gcd(g: dict) -> list[Guess]:
    parts = [p for p in re.split(r"\s*(?:,|;|\be\b|\by\b)\s*", g["rest"].strip().removeprefix("(").removesuffix(")")) if p]
    if len(parts) < 2:
        return []
    least = plain(g["what"]).startswith(("mcm", "min"))
    if all(_int(p) is not None for p in parts):
        if len(parts) == 2 and not least:
            return [Guess("modular", {"calculo": "euclides", "a": int(parts[0]), "b": int(parts[1])}, "Un máximo común divisor")]
        name, nested = "mcm" if least else "mcd", parts[-1]
        for p in reversed(parts[:-1]):
            nested = f"{name}({p}, {nested})"
        return [Guess("simplificar", nested, "Un mínimo común múltiplo" if least else "Un máximo común divisor")]
    return [] if len(parts) != 2 else [Guess("polinomios", {"calculo": "mcm" if least else "mcd", "p": parts[0], "q": parts[1]}, f"El {'mínimo común múltiplo' if least else 'máximo común divisor'} de dos polinomios")]


def _two_vectors(which: str, why: str):
    return lambda g: [Guess("vectores", {"calculo": which, "u": _vector(g["u"]), "v": _vector(g["v"])}, why)]


def _one_vector(which: str, why: str):
    return lambda g: [Guess("vectores", {"calculo": which, "u": _vector(g["u"])}, why)]


def _choose(g: dict) -> list[Guess]:
    kind = "combinaciones" if g["what"].startswith("combina") else "variaciones"
    return [Guess("probabilidad", {"calculo": "combinatoria", "tipo": kind, "n": int(g["n"]), "k": int(g["k"])}, f"{kind.capitalize()} de {g['n']} elementos en grupos de {g['k']}")]


def _sum(g: dict) -> list[Guess]:
    term, var = _body(g["f"]), g.get("var") or _counter(g["f"], (g.get("b") or "").strip(" ()"))
    first, last = (g.get("a") or "1").strip(" ()"), plain((g.get("b") or "oo").strip(" ()"))
    if last in ("oo", "+oo", "∞", "+∞", "infinito", "inf"):
        out = [Guess("serie", {"calculo": c, "termino": term, "var": var} | ({"n0": int(first)} if _int(first) is not None else {}), why) for c, why in (("suma", "La suma de una serie"), ("convergencia", "También, si converge"))]
        return out[::-1] if g.get("what", "").startswith(("serie", "convergencia")) else out
    ends = [_int(v) if _int(v) is not None else v for v in (first, (g.get("b") or "").strip(" ()"))]
    return [Guess("serie", {"calculo": "suma_finita", "termino": term, "desde": ends[0], "hasta": ends[1], "var": var}, "Una suma finita")]


def _tangent(g: dict) -> list[Guess]:
    f = _body(g["f"])
    normal = g.get("w") and plain(g["w"]) == "normal"
    return [Guess("derivar", {"expr": f, "var": g.get("var") or _var(f), "punto": g["a"]} | ({"pide": "Recta normal"} if normal else {}), f"La recta {'normal' if normal else 'tangente'} en un punto")]


def _area(g: dict) -> list[Guess]:
    return [Guess("aplicacion_integral", {"tipo": "area", "f": _body(g["f"]), "g": _body(g["g"]), "a": g["a"], "b": g["b"]}, "El área entre dos curvas")]


def _length(g: dict) -> list[Guess]:
    return [Guess("aplicacion_integral", {"tipo": "longitud", "f": _body(g["f"]), "a": g["a"], "b": g["b"]}, "Una longitud de arco")]


def _surface(g: dict) -> list[Guess]:
    axis = plain(g.get("axis") or "x")
    return [Guess("aplicacion_integral", {"tipo": "superficie", "f": _body(g["f"]), "a": g["a"], "b": g["b"], "eje": axis}, f"El área de una superficie de revolución, alrededor del eje {axis}")]


def _volume(g: dict) -> list[Guess]:
    return [Guess("aplicacion_integral", {"tipo": "volumen", "f": _body(g["f"]), "a": g["a"], "b": g["b"], "eje": plain(g.get("axis") or "x")}, f"Un volumen de revolución, alrededor del eje {plain(g.get('axis') or 'x')}")]


def _study(g: dict) -> list[Guess]:
    f = _body(g["f"])
    return [Guess("estudio", {"expr": f, "var": _var(f)}, "El estudio de una función")]


def _extrema(g: dict) -> list[Guess]:
    f = _body(g["f"])
    if g.get("a"):
        return [Guess("extremos_absolutos", {"expr": f, "a": g["a"], "b": g["b"]}, "Los extremos en un intervalo cerrado")]
    names = _coordinates(f)
    if "x" in names and all(n.isupper() or n in "abcdkmnpqrw" for n in names if n != "x"):          # x(L − x): L es un número fijo
        names = ["x"]
    return [Guess("multivar", {"calculo": "criticos", "expr": f, "vars": names}, "Los puntos críticos")] if len(names) in (2, 3) else [Guess("estudio", {"expr": f, "var": _var(f), "pide": "extremos"}, "Los máximos y mínimos de una función")]


def _wave(g: dict) -> list[Guess]:
    return [Guess("caracteristicas", _body(g["f"]), "Las características de una función")]


def _several(which: str, why: str):
    def build(g: dict) -> list[Guess]:
        f = _body(g["f"])
        return [Guess("multivar", {"calculo": which, "expr": f, "vars": _coordinates(f)}, why)]
    return build


def _partial(g: dict) -> list[Guess]:
    f, n = _body(g["f"]), int(g.get("n") or 1)
    return [Guess("derivar", {"expr": f, "var": g["var"]} | ({"orden": n} if n > 1 else {}), "Una derivada parcial" if len(_letters(f)) > 1 else "Una derivada")]


_ORDER_OF = {"segunda": 2, "tercera": 3, "cuarta": 4, "quinta": 5}
_POINT = rf",?\s+en\s+(?:el punto )?(?:[a-z]\s*=\s*)?(?P<at>{_VEC})"


def _several_at(calculo: str, key: str, why: str):
    """Divergencia, rotacional, laplaciano, hessiana o jacobiana en un punto."""
    def build(g: dict) -> list[Guess]:
        at = [str(v) for v in _vector(g["at"])]
        if key == "campo" or calculo == "jacobiana":
            parts = [str(c) for c in _vector(g["f"])]
            if not readable(parts) or len(parts) not in (2, 3):
                return []
            names = _coordinates("+".join(parts))
        else:
            parts, names = _body(g["f"]), _coordinates(_body(g["f"]))
            if not readable(parts):
                return []
        names = ["x", "y", "z"][:len(at)] if set(names) <= {"x", "y", "z"} and len(at) >= len(names) else names
        if len(at) != len(names) or any(_letters(v) for v in at):
            return []
        point = dict(zip(names, at, strict=True))
        if calculo in ("hessiana", "jacobiana"):
            return [Guess("multivar", {"calculo": calculo, key: parts, "vars": names, "punto": point}, why)]
        return [Guess("operadores", {"calculo": calculo, key: parts + ["0"] * (3 - len(parts)) if key == "campo" else parts, "sistema": "cartesianas", "punto": point}, why)] if set(names) <= {"x", "y", "z"} else []
    return build


def _partial_at(g: dict) -> list[Guess]:
    f = _body(g["f"])
    names = _coordinates(f)
    at = _at(names, g["at"]) if readable(f) else None
    if not at or g["var"] not in at or any(_letters(str(v)) for v in at.values()):
        return []
    order = _ORDER_OF.get((g.get("nth") or "").strip(), 1)
    try:
        d = mvexpr_parser.parse(f)
        for _ in range(order):
            d = derive_mv.differentiate(d, g["var"])
    except (AcademicCoreError, ValueError, RecursionError):
        return []
    return [Guess("evaluar", {"expr": mvexpr_presentacion.text(d), "valores": {k: str(v) for k, v in at.items()}}, "La derivada parcial en un punto: primero se deriva y luego se sustituye"), Guess("derivar", {"expr": f, "var": g["var"]} | ({"orden": order} if order > 1 else {}), "También, la derivada parcial")]


def _derivative_at(g: dict) -> list[Guess]:
    """f′(2) con f(x) = x³: la derivada, y su valor."""
    f = _body(g["f"])
    if not readable(f):
        return []
    var = g.get("var") or _var(f)
    order = _ORDER_OF.get((g.get("nth") or "").strip(), 0) or len(g.get("primes") or "'")
    if order == 1 and _letters(f) == [var]:
        return [Guess("derivar", {"expr": f, "var": var, "punto": g["a"]}, "La derivada en un punto, y su recta tangente")]
    try:
        d = mvexpr_parser.parse(f)
        for _ in range(order):
            d = derive_mv.differentiate(d, var)
    except (AcademicCoreError, ValueError, RecursionError):
        return []
    return [Guess("evaluar", {"expr": mvexpr_presentacion.text(d), "valores": {var: g["a"]}}, "La derivada en un punto: primero se deriva y luego se sustituye"), Guess("derivar", {"expr": f, "var": var} | ({"orden": order} if order > 1 else {}), "También, la derivada")]


def _value_of(g: dict) -> list[Guess]:
    f = _body(g["f"])
    return [Guess("evaluar", {"expr": f, "valores": {_var(f): g["a"]}}, "El valor de una función en un punto")]


def _field(which: str, why: str):
    def build(g: dict) -> list[Guess]:
        field = [str(c) for c in _vector(g["u"])]
        return [Guess("operadores", {"calculo": which, "campo": field + ["0"] * (3 - len(field)), "sistema": "cartesianas"}, why)] if len(field) in (2, 3) else []
    return build


def _laplacian(g: dict) -> list[Guess]:
    return [Guess("operadores", {"calculo": "laplaciano", "V": _body(g["f"]), "sistema": "cartesianas"}, "Un laplaciano")]


def _evaluate(g: dict) -> list[Guess]:
    pairs = dict(p.split("=") for p in re.split(r"\s*(?:,|;|\be\b|\by\b(?!\s*=))\s*|\s+(?=[a-z]\s*=)", g["at"]) if p.count("=") == 1)
    return [Guess("evaluar", {"expr": _body(g["f"]), "valores": {k.strip(): v.strip() for k, v in pairs.items()}}, "El valor de una expresión en un punto")] if pairs else []


def _transform(op: str, key: str, calculo: str, why: str):
    return lambda g: [Guess(op, {"calculo": calculo, key: _body(g["f"])} if calculo else _body(g["f"]), why)]


def _residue(g: dict) -> list[Guess]:
    return [Guess("residuo", {"expr": _body(g["f"]), "polo": g["a"]}, "El residuo en un polo")]


def _modular(which: str, why: str):
    def build(g: dict) -> list[Guess]:
        return [Guess("modular", {"calculo": which} | {k: int(g[k]) for k in ("a", "e", "n") if g.get(k)} | ({"e": 1} if which == "potencia" and not g.get("e") else {}), why)]
    return build


def _percent(g: dict) -> list[Guess]:
    return [Guess("simplificar", f"({g['p']})/100*({g['f']})", f"El {g['p']} % de una cantidad")]


def _expand(g: dict) -> list[Guess]:
    return [Guess("transformar", {"expr": _body(g["f"]), "objetivo": "expandir"}, "Desarrollar una expresión")]


def _triple(g: dict) -> list[Guess]:
    """Tres variables con sus límites, de dentro afuera: va antes la que no sale en los límites de las que quedan."""
    left = [[m[1], m[2], m[3]] for m in re.finditer(r"([a-z])\s+(?:de|desde|entre)\s+(\S+)\s+(?:a|hasta|y)\s+([^\s,;]+)", g["lims"])]
    inside = []
    while left:
        free = next((v for v in reversed(left) if not any(v[0] in _letters(f"{w[1]}+{w[2]}") for w in left)), None)
        if free is None:
            return []
        inside.append(free)
        left.remove(free)
    return [Guess("multiple", {"calculo": "iterada", "expr": _body(g["f"]), "limites": inside}, "Una integral triple")] if len({v[0] for v in inside}) == 3 else []


def _double(g: dict) -> list[Guess]:
    inner, outer = [g["v1"], g["a1"], g["b1"]], [g["v2"], g["a2"], g["b2"]]
    if set(_letters(f"{outer[1]}+{outer[2]}")) & {inner[0]}:      # los límites que llevan la otra variable van dentro
        inner, outer = outer, inner
    return [Guess("multiple", {"calculo": "iterada", "expr": _body(g["f"]), "limites": [inner, outer]}, "Una integral doble")]


_LAWS = {"b": ("binomial", ("n", "p")), "bin": ("binomial", ("n", "p")), "binomial": ("binomial", ("n", "p")), "n": ("normal", ("mu", "sigma")), "normal": ("normal", ("mu", "sigma")), "poisson": ("poisson", ("lambda",)), "po": ("poisson", ("lambda",)), "p": ("poisson", ("lambda",)),
         "exp": ("exponencial", ("lambda",)), "exponencial": ("exponencial", ("lambda",)), "u": ("uniforme", ("a", "b")), "uniforme": ("uniforme", ("a", "b"))}


def _chance(g: dict) -> list[Guess]:
    law, names = _LAWS.get(plain(g["law"]), ("", ()))
    values = [v.strip() for v in re.split(r"[;,]", g["pars"])]
    if not law or len(values) != len(names):
        return []
    what = re.sub(r"\s", "", g["event"]).replace(g["var"], "X")
    note = ". El segundo número se toma como la desviación típica, no la varianza" if law == "normal" else ""
    return [Guess("variable_aleatoria", {"dist": law, "parametros": {k: _int(v) if _int(v) is not None else v for k, v in zip(names, values, strict=True)}, "suceso": f"P({what})"}, "Una probabilidad" + note)]


def _split_it(g: dict) -> list[Guess]:
    """«descompón x² − 4» son sus factores; «descompón (x+1)/(x²−4)», fracciones simples."""
    f = _body(g["f"])
    names = _letters(f)
    if len(names) != 1 or re.search(r"[A-Za-z]{2,}", f):
        return []
    if re.search(rf"/\s*(?:\([^()]*{names[0]}|{names[0]})", f):
        return [Guess("transformar", {"expr": f, "objetivo": "fracciones_simples", "var": names[0]}, "Partir una fracción en fracciones simples")]
    return [Guess("factorizar", {"expr": f, "var": names[0]}, "Los factores")]


def _roots(g: dict) -> list[Guess]:
    f = _body(g["f"])
    return [Guess("resolver", f if "=" in f else f"{f} = 0", "Las raíces de una expresión")]


def _logarithm(g: dict) -> list[Guess]:
    return [Guess("simplificar", f"log({g['b']}, {_body(g['f'])})", "Un logaritmo")]


def _root(g: dict) -> list[Guess]:
    n = {"cuadrada": "2", "cubica": "3", "cuarta": "4", "quinta": "5", "sexta": "6"}.get(plain(g["n"]), g["n"])
    f = _body(g["f"])
    if re.search(r"(?<![A-Za-z])i(?![A-Za-z])", f) and not re.search(r"(?<![A-Za-z])[xyzt](?![A-Za-z])", f) or n in ("2", "4", "6") and re.fullmatch(r"\(?\s*-\s*[\d.]+\s*\)?", f):
        return [Guess("complejo", {"calculo": "raices", "expr": f, "n": int(n)}, "Las raíces de un número complejo")]
    return [Guess("simplificar", f"sqrt({f})" if n == "2" else f"raiz({f}, {n})", "Una raíz")]


def _identity(g: dict) -> list[Guess]:
    return [Guess("igualdad", {"a": g["f"].strip(), "b": g["g"].strip()}, "Comprobar una igualdad")]


def _complex(shape: str):
    return lambda g: [Guess("complejo", shape.format(_body(g["f"])), "Un número complejo")]


def _implicit(g: dict) -> list[Guess]:
    left, _eq, right = g["f"].partition("=")
    return [Guess("multivar", {"calculo": "implicita", "expr": f"{_body(left)}-({right.strip()})" if right.strip() not in ("", "0") else _body(left), "x": "x", "y": "y"}, "Una derivada implícita")]


def _limit_two(g: dict) -> list[Guess]:
    names, at = split(g["vars"], ","), split(g["at"], ",")
    return [Guess("multivar", {"calculo": "limites", "expr": _body(g["f"]), "vars": names, "punto": dict(zip(names, at, strict=False))}, "Un límite en varias variables")] if len(names) == len(at) else []


def _data(g: dict) -> list[Guess]:
    asked = next((row for row, words in (("desviación", "desviacion"), ("varianza", "varianza"), ("mediana", "mediana"), ("moda", "moda"), ("media", "media"), ("q", "cuartiles")) if plain(g.get("what") or "").startswith(words)), "")
    return [Guess("estadistica", ({"pide": asked} if asked else {}) | {"datos": [float(v) if "." in v else int(v) for v in re.findall(r"-?\d+(?:\.\d+)?", g["f"])]}, "Unos datos para resumir")]


def _between(g: dict) -> list[Guess]:
    """El área entre dos curvas sin decir desde dónde: entre los puntos en que se cortan."""
    return [Guess("aplicacion_integral", {"tipo": "area", "f": _body(g["f"]), "g": _body(g["g"])}, "El área que encierran dos curvas, entre los puntos donde se cortan")]


def _bound_extrema(g: dict) -> list[Guess]:
    f, tie = _body(g["f"]), g["tie"].strip()
    left, right = (p.strip() for p in tie.split("="))
    names = _letters(f"{f}+{tie}")
    return [Guess("multivar", {"calculo": "lagrange", "expr": f, "ligadura": left if right == "0" else f"{left}-({right})", "vars": names}, "Extremos con una condición: multiplicadores de Lagrange")] if len(names) in (2, 3) else []


def _at(names: list[str], text: str) -> dict | None:
    values = [v for v in _vector(text)]
    return dict(zip(names, values, strict=True)) if len(values) == len(names) else None


def _directional(g: dict) -> list[Guess]:
    f = _body(g["f"])
    names = _letters(f)
    at, way = _at(names, g["at"]), _vector(g["way"])
    return [Guess("multivar", {"calculo": "direccional", "expr": f, "vars": names, "punto": at, "direccion": way}, "Una derivada direccional")] if at and len(way) == len(names) else []


def _gradient_at(g: dict) -> list[Guess]:
    f = re.sub(r"^z\s*=\s*", "", _body(g["f"]))
    names = _coordinates(f)
    at = _at(names, g["at"]) or (_at([*names, "z"], g["at"]) if "z" not in names else None)
    if not at:
        return []
    at.pop("z", None) if "z" not in names else None
    if len(names) < len(_letters(f)):                        # con datos en letras, sin el plano tangente
        return [Guess("gradiente", {"expr": f, "vars": names}, "Un gradiente")]
    return [Guess("gradiente", {"expr": f, "punto": at} | ({"pide": "Plano tangente"} if len(at) == 2 and plain(g.get("what") or "").startswith("plano") else {}), "El gradiente en un punto" + (", con su plano tangente" if len(at) == 2 else ""))]


def _form(which: str, why: str):
    def build(g: dict) -> list[Guess]:
        f = _body(g["f"])
        return [Guess("transformar", {"expr": f, "objetivo": which, "var": _var(f)}, why)]
    return build


def _inverse_function(g: dict) -> list[Guess]:
    f = _body(g["f"])
    return [Guess("inversa", {"calculo": "funcion", "expr": f, "var": _var(f)}, "La función inversa")]


def _composed(g: dict) -> list[Guess]:
    f, h = _body(g["f"]), _body(g["g"])
    v = _var(f)
    inside = put_inside(f, h, v)
    return [Guess("simplificar", inside, f"Una función dentro de otra: {v} se cambia por {h}")]


def _base(g: dict) -> list[Guess]:
    names = {"binario": 2, "binaria": 2, "octal": 8, "decimal": 10, "hexadecimal": 16, "hex": 16}

    def number(text: str | None) -> int | None:
        t = plain(text or "").removeprefix("base ").strip()
        return names.get(t, _int(t) if t else None)
    n, start, end = g["n"].strip(), number(g.get("start")), number(g.get("end"))
    if end is None:
        return []
    if start is None:
        start = 10 if re.fullmatch(r"-?\d+", n) else 16
    if start == 10 and not re.fullmatch(r"-?\d+", n):       # «b2 decimal»: en base 10 no hay letras
        return []
    return [Guess("modular", {"calculo": "base", "n": int(n) if start == 10 else n.upper(), "desde": start, "base": end}, "Un cambio de base")]


def _radius(g: dict) -> list[Guess]:
    """Σ c(n)·xⁿ: el coeficiente es lo que multiplica a la potencia."""
    f = re.sub(r"\s", "", _body(g["f"]))
    m = re.search(r"(?:\((?P<x>[a-z])(?:[-+][\d./]+)?\)|(?P<y>(?<![^\W\d_])[a-z]))\^(?:n|\(n\))", f)
    if not m or (m["x"] or m["y"]) == "n":
        return []
    coef = f[:m.start()] + "1" + f[m.end():]
    return [Guess("numericos", {"calculo": "radio", "coef": coef}, "El radio de convergencia de una serie de potencias")] if set(_letters(coef)) <= {"n"} else []


def _pairs(g: dict) -> list[Guess]:
    ps = [_vector(p) for p in re.findall(_VEC, g["f"])]
    if len(ps) < 2 or any(len(p) != 2 for p in ps):
        return []
    number = lambda v: v if isinstance(v, int) else float(v)
    try:
        return [Guess("regresion", {"x": [number(p[0]) for p in ps], "y": [number(p[1]) for p in ps]}, "La recta que mejor se ajusta a los puntos")]
    except ValueError:
        return []


def _fourier_series(g: dict) -> list[Guess]:
    return [Guess("fourier", {"calculo": "serie", "tramos": [[_body(g["f"]), g["a"], g["b"]]]}, "Una serie de Fourier")]


def _complex_root(g: dict) -> list[Guess]:
    n = {"cuadradas": 2, "cubicas": 3, "cuartas": 4, "quintas": 5, "sextas": 6}.get(plain(g["n"])) or _int(g["n"])
    return [Guess("complejo", {"calculo": "raices", "expr": _body(g["f"]), "n": n}, "Las raíces de un número complejo")] if n else []


def _series(g: dict) -> list[Guess]:
    term, var = _body(g["f"]), "n" if re.search(r"(?<![a-z])n(?![a-z])", g["f"]) else _var(g["f"])
    return [Guess("serie", {"calculo": "convergencia", "termino": term, "var": var}, "Si una serie converge")]


_X = r"(?:[a-z]\s*=\s*)?"
_FROM = rf"(?:,?\s*(?:de|desde|entre|en(?: el intervalo)?)\s+(?:(?P<xv>[a-z])\s*=\s*)?[\[(]?(?P<a>[^\s,\[\]]+)\s*(?:a|hasta|y|e|,)\s*{_X}(?P<b>[^\s,\[\]]+?)[\])]?)"
_NAMED = r"(?:maximos?|minimos?|extremos?)(?:\s+(?:y|o|absolutos?|relativos?|locales|maximos?|minimos?))*"
_SIGMA = r"(?:sum|∑|Σ|la suma|suma)"
_EACH = r"(?:de |del |para |entre )*"
_RULES = [(re.compile(p), b) for p, b in (
    *_DISTRIBUTIONS, *_OVERLAPPING, *_PROCESSES, *_AVERAGES, *_COMPLEX, *_PROGRAMMING, *_PRODUCTION, *_PEOPLE, *_SCHOOL, *_CIRCLES, *_UNITS, *_MANY_EVENTS, *_SO_THAT, *_POINTS, *_TOLD, *_CONDITIONS, *_THINGS, *_MEASURES, *_COUNTING, *_LETTER, *_AREAS, *_LINES, *_EVENTS, *_EVERYDAY, *_TRIANGLES,
    *_CURVES,
    *_DISCRETE,
    *_GEOMETRY,
    *_VECTORS,
    *_NUMBERS,
    (rf"(?:{_NAMED}|puntos criticos|extremos condicionados|maximiza(?:r)?|minimiza(?:r)?|optimiza(?:r)?|(?:multiplicadores de )?lagrange(?:\s*:?\s*(?:maximos?|minimos?|extremos?))?)\s+(?:de |del |para )?{_CURVE}(?P<f>.+?),?\s+(?:con la (?:condicion|restriccion|ligadura)(?: de)?(?: que)?|sujet[oa]s? a(?: que)?|con|si|restringid[oa] a|tal que)\s+(?P<tie>[^=<>]+=[^=<>]+)", _bound_extrema),
    (rf"derivada direccional\s+(?:de )?(?P<f>.+?)\s+en\s+(?:el punto )?(?P<at>{_VEC})\s*,?\s*(?:en la direccion|segun|en direccion|hacia|con direccion|direccion)\s*(?:de |del |el )*(?:vector )?(?P<way>{_VEC})", _directional),
    (rf"(?P<what>gradiente|plano tangente)\s+(?:de |a |al |del )?(?:la )?(?:superficie |grafica )?(?:de )?(?P<f>.+?)\s+en\s+(?:el punto )?(?P<at>{_VEC})", _gradient_at),
    (r"(?:descompon(?:er)?|descomposicion|escribe|separa)?\s*(?:de )?(?:en )?(?:fracciones (?:simples|parciales)|suma de fracciones(?: simples)?)\s*(?:de |:)?\s*(?P<f>.+)", _form("fracciones_simples", "Partir una fracción en fracciones simples")),
    (r"(?P<f>[^=]*[a-z][^=]*/[^=]*[a-z][^=]*?)\s+en (?:fracciones (?:simples|parciales)|suma de fracciones(?: simples)?)", lambda g: _form("fracciones_simples", "Partir una fracción en fracciones simples")(g) if not re.search(r"[a-z]{4,}", plain(g["f"])) else []),
    (r"descompon(?:er)?\s+(?:en (?:producto de )?factores\s+)?(?P<f>(?=[^=]*[a-z])(?:(?!\s+en (?:producto de )?factores)[^=])+)(?:\s+en (?:producto de )?factores)?", _split_it),
    (r"(?:descompon(?:er)?|escribe|separa)\s+(?P<f>.+?)\s+(?:en |como )(?:fracciones (?:simples|parciales)|suma de fracciones(?: simples)?)", _form("fracciones_simples", "Partir una fracción en fracciones simples")),
    (r"(?:suma|resta|opera|calcula|junta)\s+(?:las fracciones\s+)?(?P<f>[^=,;∫]*/[^=,;∫]*)", lambda g: [Guess("simplificar", _body(g["f"]), "Una cuenta con fracciones")] if readable(g["f"]) and not re.search(r"\b(?:de|del|a|hasta|entre) ", g["f"]) and len(_letters(g["f"])) > 1 else []),
    (r"complet(?:a|ar|ando)\s+(?:el |los )?cuadrados?\s*(?:de |en |:)?\s*(?P<f>[^=]+)", _form("completar_cuadrado", "Completar el cuadrado")),
    (r"(?:la )?(?:funcion )?inversa\s+de\s+(?:la funcion )?(?P<f>(?!.*\[)(?!laplace|la transformada).+)", _inverse_function),
    (r"(?:composicion|componer|compuesta)\s+(?:de )?(?P<f>.+?)\s+(?:y|con)\s+(?P<g>.+)", _composed),
    (r"racionaliza(?:r)?\s+(?P<f>.+)", lambda g: [Guess("transformar", {"expr": _body(g["f"]), "objetivo": "racionalizar"}, "Quitar las raíces del denominador")]),
    (r"(?:convierte|convertir|pasa(?:r)?|escribe)?\s*(?:el numero )?(?P<n>-?[0-9a-f]+)\s+(?:de |en )?(?P<start>base \d+|binario|octal|decimal|hexadecimal|hex)\s+(?:a|en)\s+(?P<end>base \d+|binario|octal|decimal|hexadecimal|hex)", _base),
    (r"(?:convierte|convertir|pasa(?:r)?|escribe)?\s*(?:el numero )?(?P<n>-?\d+)\s+(?:a|en)\s+(?P<end>base \d+|binario|octal|hexadecimal|hex)", _base),
    (rf"(?:radio|intervalo)\s+(?:de convergencia\s+)?(?:de |del )?(?:la serie\s+)?(?:de |del )?(?:{_SIGMA}\s+)?(?:de )?(?P<f>.+)", _radius),
    (rf"(?:es convergente|converge|convergencia|diverge|caracter|criterio(?: del?)? (?:la )?(?:cociente|raiz|razon|comparacion|leibniz))\s*{_EACH}(?:la )?(?:serie\s+)?{_EACH}(?:{_SIGMA}\s+)?(?:de )?(?P<f>[^∑_]*(?<![a-z])[nk](?![a-z])[^∑_]*)", _series),
    (rf"(?:recta de )?(?:regresion(?: lineal)?|ajuste lineal|correlacion)\s*{_EACH}(?:los )?(?:puntos )?(?P<f>{_VEC}(?:\s*(?:,|;|y)?\s*{_VEC})+)", _pairs),
    (r"serie de fourier\s*(?:de )?(?P<f>.+?)\s+(?:en|entre|de|desde)\s+[\[(]?\s*(?P<a>[^\s,\[\]]+)\s*(?:,|a|y|hasta)\s*(?P<b>[^\s,\[\]]+?)\s*[\])]?", _fourier_series),
    (r"raices\s+(?P<n>cuadradas|cubicas|cuartas|quintas|sextas|\d+)(?:-?esimas)?\s+(?:de |del )(?:numero complejo )?(?P<f>.+)", _complex_root),
    (r"(?:argumento|fase|angulo)\s+(?:de |del )?(?:numero |complejo )*(?P<f>[^=]*(?<![a-z])i(?![a-z])[^=]*)", lambda g: [Guess("complejo", {"z": _body(g["f"]), "forma": "argumento"}, "El argumento de un número complejo")]),
    (r"conjugado\s+(?:de |del )?(?P<f>[^=]+)", lambda g: [Guess("complejo", {"z": _body(g["f"]), "forma": "conjugado"}, "El conjugado de un número complejo")]),
    (r"(?:modulo y (?:el )?argumento|argumento y (?:el )?modulo)\s+(?:de |del )?(?:numero |complejo )*(?P<f>[^=]*(?<![a-z])i(?![a-z])[^=]*)", lambda g: [Guess("complejo", {"z": _body(g["f"]), "forma": "polar"}, "En forma polar: el número de delante es el módulo, y el ángulo, el argumento"), Guess("complejo", {"z": _body(g["f"]), "forma": "argumento"}, "Solo el argumento")]),
    (r"modulo\s+(?:de |del )?(?:numero |complejo )*(?P<f>[^=,|;\[]*(?<![a-z])i(?![a-z])[^=,|;]*)", lambda g: [Guess("simplificar", f"|{_body(g['f'])}|", "El módulo de un número complejo")]),
    (r"(?:es (?:una )?(?:funcion )?(?:par|impar)|es (?:par|impar) o (?:par|impar)|simetria de|continuidad de|es continua)\s+(?:la funcion )?(?P<f>[^=]+)", _study),
    (r"(?P<what>mcd|mcm|maximo comun divisor|minimo comun multiplo)\s*(?:de |entre )?\s*(?P<rest>.+)", _gcd),
    (rf"producto (?:vectorial|cruz)\s*(?:de |entre )?(?P<u>{_VEC}){_AND}(?P<v>{_VEC})", _two_vectors("vectorial", "Un producto vectorial")),
    (rf"producto (?:escalar|punto|interno)\s*(?:de |entre )?(?P<u>{_VEC}){_AND}(?P<v>{_VEC})", _two_vectors("escalar", "Un producto escalar")),
    (rf"angulo\s*(?:de |entre |que forman )?(?:los vectores )?(?P<u>{_VEC}){_AND}(?P<v>{_VEC})", _two_vectors("angulo", "El ángulo entre dos vectores")),
    (rf"distancia\s*(?:de |entre )?(?:los puntos )?(?P<u>{_VEC}){_AND}(?P<v>{_VEC})", _two_vectors("distancia", "La distancia entre dos puntos")),
    (rf"proyeccion\s*(?:de )?(?P<u>{_VEC})\s*sobre\s*(?P<v>{_VEC})", _two_vectors("proyeccion", "La proyección de un vector sobre otro")),
    (rf"(?:norma|modulo|longitud)\s*(?:de |del vector )?(?P<u>{_VEC})", _one_vector("norma", "La longitud de un vector")),
    (rf"(?:vector )?(?:unitario|normaliza)\s*(?:de |del vector |en la direccion de )?(?P<u>{_VEC})", _one_vector("unitario", "Un vector unitario")),
    (r"(?P<what>combinaciones|combinatorio|variaciones)\s*(?:de )?(?P<n>\d+)\s*(?:elementos )?(?:en grupos de |tomados de |tomadas de |en |sobre |,)\s*(?P<k>\d+)(?: en \d+)?", _choose),
    (r"(?P<n>\d+) sobre (?P<k>\d+)", lambda g: [Guess("simplificar", f"binomial({g['n']}, {g['k']})", "Un número combinatorio")]),
    (r"permutaciones\s*(?:de )?(?P<n>\d+)(?: elementos)?", lambda g: [Guess("probabilidad", {"calculo": "combinatoria", "tipo": "permutaciones", "n": int(g["n"])}, "Permutaciones")]),
    (r"factorial\s*(?:de )?\(?(?P<n>\w+)\)?", lambda g: [Guess("simplificar", f"{g['n']}!", "Un factorial")]),
    (r"∑\s*_?\s*\(?\s*(?P<var>[a-z])\s*=\s*(?P<a>-?\w+)\s*\)?\s*\^\s*(?P<b>\([^()]+\)|[+-]?[\w∞]+)\s*(?P<f>.+)", _sum),
    (r"(?P<what>suma|sumatorio|serie|convergencia)\s+(?:de |del )?(?:la (?:serie|suma)\s+(?:de |del )?)?(?P<f>.+?),?\s+(?:desde|de|para|con)\s+(?P<var>[a-z])\s*=\s*(?P<a>-?\w+)\s+(?:hasta|a)\s+(?:[a-z]\s*=\s*)?(?P<b>[+-]?[\w∞]+)", _sum),
    (r"(?P<what>suma|sumatorio|serie|convergencia)\s+(?:de |del )?(?:la (?:serie|suma)\s+(?:de |del )?)?(?P<f>[^=]*\bn\b[^=]*?),?\s+(?:desde|con|a partir de|empezando en)\s+(?P<var>n)\s*(?:=|desde)\s*(?P<a>-?\d+)", _sum),
    (r"(?P<what>suma|sumatorio|serie|convergencia)\s+(?:de |del )?(?:la (?:serie|suma)\s+(?:de |del )?)?(?!taylor|maclaurin|fourier|potencias)(?:sum |∑ ?|Σ ?)?(?P<f>.*\bn\b.*?)(?:,?\s+(?:desde|de)\s+(?P<a>-?\d+)\s+(?:hasta|a)\s+(?P<b>[+-]?[\w∞]+))?", _sum),
    (rf"(?:ecuacion de la )?(?:recta )?(?P<w>tangente|normal)\s+(?:a |de |en )?{_CURVE}(?P<f>.+?),?\s+(?:en|por|para)\s+(?:el punto )?(?:(?:de abscisa )?(?P<var>[a-z])\s*=\s*)?(?P<a>[^\s,()]+)", _tangent),
    (rf"area\s+(?:entre|encerrada (?:por|entre)|comprendida entre)\s+(?:las curvas )?(?P<f>.+?)\s+(?:y|e)\s+(?!hasta)(?P<g>.+?){_FROM}", _area),
    (r"area\s+(?:de la region )?(?:entre|encerrada (?:por|entre)|comprendida entre|limitada por)\s+(?:las curvas |las funciones )?(?P<f>.+?)\s+(?:y|e)\s+(?=(?:y\s*=|[^=]*$))(?P<g>.+)", _between),
    (rf"longitud\s+(?:de |del )?(?:arco\s+(?:de |del )?)?{_CURVE}(?P<f>.+?){_FROM}", _length),
    (rf"volumen\s+(?:de revolucion\s+)?(?:de |al girar )?{_CURVE}(?P<f>.+?)\s*,?\s*(?:alrededor|en torno|respecto)\s+(?:del?|al?)\s*(?:eje\s+)?(?:o)?(?P<axis>[xy]){_FROM}", _volume),
    (rf"(?:area (?:de (?:la )?)?)?superficie\s+(?:de revolucion\s+)?(?:lateral )?(?:de |que (?:genera|engendra|da) (?:al girar )?|al girar |engendrada (?:por|al girar) )?{_CURVE}(?P<f>.+?)\s*,?\s*(?:(?:al girar )?alrededor|en torno|respecto)\s+(?:del?|al?)\s*(?:eje\s+)?(?:o)?(?P<axis>[xy]){_FROM}", _surface),
    (rf"(?:area (?:de (?:la )?)?)?superficie\s+(?:de revolucion\s+)?(?:lateral )?(?:de |que (?:genera|engendra|da) (?:al girar )?|al girar |engendrada (?:por|al girar) )?{_CURVE}(?P<f>.+?){_FROM}(?:,?\s*(?:al girar )?(?:alrededor del|en torno al|respecto al)?\s*eje\s+(?:o)?(?P<axis>[xy]))?", _surface),
    (rf"volumen\s+(?:de revolucion\s+)?(?:de |al girar )?{_CURVE}(?P<f>.+?){_FROM}(?:,?\s*(?:alrededor del|en torno al|respecto al)?\s*eje\s+(?:o)?(?P<axis>[xy]))?", _volume),
    (rf"{_NAMED}\s+(?:de |del )?{_CURVE}(?P<f>.+?){_FROM}", _extrema),
    (rf"(?:{_NAMED}|puntos criticos)\s+(?:de |del )?{_CURVE}(?P<f>.+)", _extrema),
    (r"(?:gradiente|(?:las )?derivadas parciales(?: primeras)?)\s+(?:de |del )?(?:la funcion |el campo |el potencial )?(?:\w(?:\([^()]*\))?\s*=\s*)?(?P<f>[^=]+)", lambda g: [Guess("gradiente", {"expr": _body(g["f"]), "vars": _coordinates(_body(g["f"]))}, "Las derivadas parciales, una por variable")] if readable(g["f"]) and _letters(_body(g["f"])) else []),
    (r"(?:resuelve |resolver )?(?:la )?(?:inecuacion|desigualdad)\s*:?\s*(?P<f>[^<>≤≥]+[<>≤≥][^;,]+)", lambda g: [Guess("resolver_inequidad", _body(g["f"]), "Una desigualdad")]),
    (r"(?:matriz )?(?:hessian[ao])\s+(?:de )?(?P<f>.+)", _several("hessiana", "Una matriz hessiana")),
    (r"(?:derivada|derivacion) implicita\s+(?:de )?(?P<f>.+)", _implicit),
    (r"derivada(?: parcial)?\s+(?:de )?(?P<f>.+?)\s+(?:con respecto|respecto)\s+(?:a|de)\s+(?P<var>[a-z])", _partial),
    (r"[(]?[d∂](?:\^?(?P<n>\d))?\s*/\s*[d∂]\s*(?P<var>[a-z])(?:\^?\d)?[)]?\s*(?P<f>.+)", _partial),
    (r"[a-z](?P<primes>'+)\((?P<a>[^()]+)\)\s*,?\s*(?:si|con|para|donde|siendo|de)\s+(?P<f>[a-z]\([a-z]\)\s*=.+)", _derivative_at),
    (r"(?P<f>[a-z]\([a-z]\)\s*=[^=;]+)\s*[;,]\s*[a-z]\((?P<a>[^()]+)\)(?:\s*=?\s*)", _value_of),
    (r"(?P<f>[a-z]\([a-z]\)\s*=[^=;]+)\s*[;,]\s*[a-z](?P<primes>'+)\((?P<a>[^()]+)\)(?:\s*=?\s*)", _derivative_at),
    (r"serie de potencias\s*(?:de )?(?P<f>.+)", lambda g: [Guess("serie", {"calculo": "suma_potencias", "termino": _body(g["f"]), "var": "n", "x": "x"}, "La suma de una serie de potencias")]),
    (rf"divergencia\s+(?:de |del campo )?(?P<f>{_VEC}){_POINT}", _several_at("divergencia", "campo", "La divergencia de un campo en un punto")),
    (rf"rotacional\s+(?:de |del campo )?(?P<f>{_VEC}){_POINT}", _several_at("rotacional", "campo", "El rotacional de un campo en un punto")),
    (rf"laplaciano\s+(?:de )?(?P<f>.+?){_POINT}", _several_at("laplaciano", "V", "Un laplaciano en un punto")),
    (rf"(?:matriz )?hessian[ao]\s+(?:de )?(?P<f>.+?){_POINT}", _several_at("hessiana", "expr", "La matriz hessiana en un punto")),
    (rf"(?:matriz )?jacobian[ao]\s+(?:de |del )?(?P<f>{_VEC}){_POINT}", _several_at("jacobiana", "fs", "La matriz jacobiana en un punto")),
    (rf"derivada(?: parcial)?(?: (?P<nth>segunda|tercera))?(?: parcial)?\s+(?:con )?respecto (?:de|a|del|al)\s+(?P<var>[a-z])\s+(?:de |a )(?P<f>.+?){_POINT}", _partial_at),
    (rf"derivada(?: parcial)?(?: (?P<nth>segunda|tercera))?(?: parcial)?\s+(?:de )?(?P<f>.+?)\s+(?:con )?respecto (?:de|a|del|al)\s+(?P<var>[a-z]){_POINT}", _partial_at),
    (r"derivada\s+(?:de )?(?P<f>.+?)\s+(?:con )?respecto (?:a|de)\s+(?P<var>[a-z]),?\s+en\s+(?:el punto )?(?:(?P=var)\s*=\s*)?(?P<a>[^\s,()=]+)", _derivative_at),
    (r"(?:(?P<nth>segunda|tercera|cuarta|quinta) derivada|derivada (?P<nth2>segunda|tercera|cuarta|quinta))\s+(?:de )?(?P<f>.+?),?\s+en\s+(?:el punto )?(?:(?P<var>[a-z])\s*=\s*)?(?P<a>[^\s,()=]+)", lambda g: _derivative_at(g | {"nth": g.get("nth") or g.get("nth2")})),
    (r"derivada\s+(?:de )?(?P<f>.+?),?\s+en\s+(?:el punto )?(?:(?P<var>[a-z])\s*=\s*)?(?P<a>[^\s,()=]+)", _derivative_at),
    (rf"divergencia\s+(?:de |del campo )?(?P<u>{_VEC})", _field("divergencia", "La divergencia de un campo")),
    (rf"rotacional\s+(?:de |del campo )?(?P<u>{_VEC})", _field("rotacional", "El rotacional de un campo")),
    (r"laplaciano\s+(?:de )?(?P<f>.+)", _laplacian),
    (r"(?:evalua|valor (?:numerico )?de|calcula|sustituye(?: en)?)?\s*(?P<f>(?:[a-z]\([a-z]\)\s*=\s*)?[^=]+?)\s*,?\s+(?:en|para|cuando|con|si)\s+(?P<at>[a-z]\s*=\s*[^=]+(?:(?:,|;| y| e|\s)\s*[a-z]\s*=\s*[^=]+)*)", _evaluate),
    (rf"(?:estudio|estudia|representa|dibuja|grafica|analiza|dominio(?: y recorrido)?|recorrido|imagen|asintotas?|monotonia|crecimiento|curvatura|concavidad|convexidad|simetria|(?:puntos? de )?(?:inflexion|corte)|cortes(?: con los ejes)?|intervalos de \w+)\s+(?:de |del )?{_CURVE}(?P<f>.+)", _study),
    (rf"(?:periodo|amplitud|frecuencia|fase|paridad|caracteristicas)\s+(?:de |del )?{_CURVE}(?P<f>.+)", _wave),
    (r"energia (?:de )?(?:la (?:senal|secuencia) )?(?:x\[n\] ?= ?)?(?P<f>[^=\[\]]+?) ?[·*]? ?u ?\[n\]", lambda g: [Guess("serie", {"calculo": "suma", "termino": f"({_body(g['f'])})^2", "n0": 0}, "La energía de una secuencia: la suma de sus cuadrados, desde n = 0")]),
    (r"es periodica (?:la (?:funcion|senal|secuencia) )?(?:x\[n\] ?= ?|x\(t\) ?= ?|f\(x\) ?= ?)?(?P<f>[^¿?]*\b(?:sen|sin|cos|tan|tg)[^¿?]*)", _wave),
    (r"(?:(?:la )?transformada )?(?:inversa de (?:la transformada de )?laplace|de laplace inversa|laplace inversa|inversa de laplace|antitransformada(?: de laplace)?)\s*(?:de )?(?P<f>.+)", _transform("laplace", "F", "inversa", "Una transformada inversa de Laplace")),
    (r"(?:transformada )?(?:inversa z|z inversa|inversa de la transformada z)\s*(?:de )?(?P<f>.+)", _transform("transformada_z", "X", "inversa", "Una transformada Z inversa")),
    (r"(?:transformada de )?fourier\s*(?:de )?(?P<f>.+)", _transform("fourier", "x", "transformada", "Una transformada de Fourier")),
    (r"transformada z\s*(?:de )?(?P<f>.+)", _transform("transformada_z", "", "", "Una transformada Z")),
    (r"residuo\s*(?:de )?(?P<f>.+?),?\s+en\s+(?:[a-z]\s*=\s*)?(?P<a>\S+)", _residue),
    (r"inverso\s*(?:modular )?(?:de )?(?P<a>\d+)\s*,?\s*\(?(?:modulo|mod)\s*(?P<n>\d+)\)?", _modular("inverso", "Un inverso modular")),
    (r"(?P<a>\d+)\s*\^\s*\(?(?P<e>\d+)\)?\s*\(?(?:modulo|mod)\s*(?P<n>\d+)\)?", _modular("potencia", "Una potencia modular")),
    (r"(?P<a>\d+)\s+entre\s+(?P<b>\d+)", whole_division),
    (r"(?:resto (?:de )?)?(?P<a>\d+)\s*\(?(?:modulo|mod)\s*(?P<n>\d+)\)?", _modular("potencia", "Un resto")),
    (r"(?:phi|φ|indicatriz|funcion de euler)\s*(?:de )?\(?(?P<n>\d+)\)?", _modular("phi", "La función φ de Euler")),
    (r"(?:el )?(?P<p>\d+(?:\.\d+)?)\s*(?:%|por ciento)\s*(?:de|del)\s+(?P<f>[\d.*/+() -]+)", _percent),
    (r"(?:expande|expandir|desarrolla|desarrollar|multiplica|efectua)\s+(?P<f>[^=]+)", _expand),
    (r"(?:divide|dividir|division de|cociente de)\s+(?P<f>[^=]*[a-z][^=]*?)\s+(?:entre|por)\s+(?P<g>[^=]+)", lambda g: [Guess("polinomios", {"calculo": "dividir", "p": _body(g["f"]), "q": _body(g["g"]), "var": _var(g["f"])}, "Una división de polinomios")]),
    (r"integral(?: triple)?\s*(?:de )?(?P<f>.+?)(?:\s+d[a-z]\s?d[a-z]\s?d[a-z])?,?\s+(?:con |para |donde |en )?(?P<lims>(?:[a-z]\s+(?:de|desde|entre)\s+\S+\s+(?:a|hasta|y)\s+[^\s,;]+\s*(?:[,;]|\be\b|\by\b)?\s*(?:con )?){3})", _triple),
    (r"integral(?: doble)?\s*(?:de )?(?P<f>.+?)(?:\s+d[a-z]\s?d[a-z])?,?\s+(?:con |para |donde |en )?(?P<v1>[a-z])\s+(?:de|desde|entre)\s+(?P<a1>\S+)\s+(?:a|hasta|y)\s+(?P<b1>[^\s,]+?)\s*(?:,|\be\b|\by\b)\s*(?:con )?(?P<v2>[a-z])\s+(?:de|desde|entre)\s+(?P<a2>\S+)\s+(?:a|hasta|y)\s+(?P<b2>\S+)", _double),
    (r"∫\s*_\s*(?P<a2>\([^()]*\)|-?\w+)\s*\^\s*(?P<b2>\([^()]*\)|\w+)\s*∫\s*_\s*(?P<a1>\([^()]*\)|-?\w+)\s*\^\s*(?P<b1>\([^()]*\)|\w+)\s*(?P<f>.+?)\s*\*?\s*d\s*(?P<v1>[a-z])\s*d\s*(?P<v2>[a-z])", _double),
    (r"p\s*\((?P<event>[^()]*[a-z][^()]*)\)\s*,?\s*(?:con|si|donde|para|siendo|y)?\s*(?P<var>[a-z])\s*(?:~|∼|sigue una|es|\s)\s*(?P<law>[a-z]+)\s*\((?P<pars>[^()]+)\)", _chance),
    (r"(?:raices|ceros|soluciones)\s+(?:de |del )?(?:la ecuacion )?(?P<f>.+)", _roots),
    (r"log(?:aritmo)?\s+(?:en )?base\s+(?P<b>\w+)\s+(?:de )?(?P<f>.+)", _logarithm),
    (r"log(?:aritmo)?\s+(?:de )?(?P<f>.+?)\s+en base\s+(?P<b>\w+)", _logarithm),
    (r"raiz\s+(?P<n>cuadrada|cubica|cuarta|quinta|sexta)\s+(?:de )?(?P<f>.+)", _root),
    (r"(?:demuestra|demostrar|prueba|comprueba|verifica|comprobar)\s+(?:la identidad|que|si|la igualdad)?\s*:?\s*(?P<f>[^=<>]+)=(?P<g>[^=<>]+)", _identity),
    (r"(?P<f>[^=<>≡]+)≡(?P<g>[^=<>≡]+)", _identity),
    (r"(?:convierte|pasa|forma)?\s*(?:polar de\s+(?P<g>.+)|(?P<f>.+?)\s+a (?:forma )?polar)", lambda g: [Guess("complejo", {"expr": g.get("f") or g.get("g"), "forma": "polar"}, "Un número complejo en forma polar")]),
    (r"modulo\s+(?:de )?(?P<f>[^|]*\di?\b.*\bi\b.*|[^|]*\di)", _complex("|{}|")),
    (r"(?:el )?(?P<f>\d+)\s+es primo|(?:es primo(?: el)?|primo)\s+(?P<n>\d+)", lambda g: [Guess("factorizar", {"expr": g.get("n") or g["f"]}, "Los factores primos de un número")]),
    (r"(?:descompon(?:er)?|descomposicion|factoriza(?:cion)?|factorizar|factores primos)\s+(?:en factores primos )?(?:de |del )?(?:numero )?(?P<n>-?\d+)(?: en factores(?: primos)?)?", lambda g: [Guess("factorizar", {"expr": g["n"]}, "Los factores primos de un número")]),
    (r"lim(?:ite)?\w*\s*_?\s*\(?\s*\(\s*(?P<vars>[a-z]\s*,\s*[a-z])\s*\)\s*(?:→|tiende a)\s*\((?P<at>[^()]+)\)\s*\)?\s*(?:de )?(?P<f>.+)", _limit_two),
    (r"lim(?:ite)?\s+(?:de )?(?P<f>.+?),?\s+(?:cuando|si|en)\s+\(\s*(?P<vars>[a-z]\s*,\s*[a-z])\s*\)\s*(?:→|tiende a|=)\s*\((?P<at>[^()]+)\)", _limit_two),
    (r"(?P<what>media|varianza|mediana|moda|cuartiles|desviacion(?: tipica| estandar| media)?|estadisticas?)(?:\s+(?:y|e|media|varianza|mediana|moda|desviacion|tipica))*\s+(?:de |de los datos )?:?\s*(?P<f>[-\d.,; ]+(?: (?:y|e) -?\d+(?:[.,]\d+)?)?)", _data),
    *_WORD_EQUATIONS, *_CHANCE,
    *_ESTIMATES, *_LATE_EVENTS, *_FIGURES,
)]
_ASK = re.compile(r"^(?:(?:calcula|calcular|halla|hallar|encuentra|encontrar|obten|obtener|determina|determinar|dime|cual es|cuales son|cuanto (?:es|vale)|busca|escribe|da)\s+|(?:el|la|los|las)\s+)+")


def asked(t: str) -> str:
    """La frase sin «calcula el…» delante."""
    m = _ASK.match(plain(t))
    return t[m.end():] if m else t


def boundary(t: str) -> list[Guess]:
    """y″ + y = 0, y(0) = 0, y(π/2) = 1: los datos en dos puntos."""
    alone, given = edo_datos_iniciales.separa(t)
    ends = [re.fullmatch(r"\w('*)\((.+?)\) = (.+)", d) for d in given]
    if len(ends) != 2 or not all(ends) or ends[0][2] == ends[1][2] or any(len(m[1]) > 1 for m in ends):
        return []
    first, second = sorted(ends, key=lambda m: mvexpr_evaluacion_especiales.valor_real(mvexpr_parser.parse(m[2]), {}) or 0.0)
    where = lambda m: ["dy" if m[1] else "y", m[3]]  # noqa: E731
    return [Guess("contorno", {"calculo": "contorno", "ecuacion": alone, "a": first[2], "b": second[2], "ca": where(first), "cb": where(second)}, "Una ecuación con derivadas y datos en dos puntos")]


def phrases(t: str) -> list[Guess]:
    """Lo que encaje entero en alguna de las formas de pedirlo."""
    return _fits(t) or (_fits(in_degrees) if (in_degrees := re.sub(r"\((\d+(?:\.\d+)?)\*pi/180\)", r"\1 grados", t)) != t else [])      # «30°» llega ya en radianes


def _fits(t: str) -> list[Guess]:
    low = plain(t)
    if len(low) != len(t):                                  # un acento suelto descuadraría los recortes
        t = low
    for pattern, build in _RULES:
        m = pattern.fullmatch(low)
        if not m:
            continue
        pieces = {k: t[m.start(k):m.end(k)].strip() for k, v in m.groupdict().items() if v is not None}
        found = [g for g in build(pieces) if readable(g.entry)]
        if found:
            return found
    return []


__all__ = ["Guess", "asked", "boundary", "phrases", "readable", "system"]
