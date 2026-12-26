# SPDX-License-Identifier: MIT
"""De lo que se escribe o se pega («∫ x² dx de 0 a 1», «límite de sen(x)/x en 0», LaTeX, MATLAB) a una operación y su entrada.

Propone, no decide: devuelve las posibles por orden y por qué. Quien resuelve es el motor, y si la entrada no vale lo dice él.
"""

from __future__ import annotations

import re
from dataclasses import replace

from academic_core.application.math_catalog import plain
from academic_core.application.math_entry import split
from academic_core.application.math_phrases_angles_and_chases import angles_and_chases
from academic_core.application.math_phrases_percentages_backwards import backwards
from academic_core.application.math_phrases_savings_and_loans import savings_and_loans
from academic_core.application.math_phrases_rates import rates
from academic_core.application.math_phrases_same_thing import same_thing
from academic_core.application.math_phrases_vat import vat
from academic_core.application.math_phrases_sets import sets
from academic_core.application.math_phrases_discrete_tools import tools
from academic_core.application.math_phrases_money import money
from academic_core.application.math_phrases_physics import physics
from academic_core.application.math_phrases_subspaces import subspaces
from academic_core.application.math_phrases_chance_in_short import bayes_symbols, chance_in_short
from academic_core.application.math_phrases_classic_problems import classic_problems
from academic_core.application.math_phrases_boxes_and_timetables import boxes_and_timetables
from academic_core.application.math_phrases_cuts_and_ratios import cuts_and_ratios
from academic_core.application.math_phrases_marks_and_shares import marks_and_shares
from academic_core.application.math_phrases_proportions import proportions
from academic_core.application.math_phrases_class_problems import class_problems
from academic_core.application.math_phrases_comparing_groups import comparing_groups
from academic_core.application.math_phrases_daily_measures import daily_measures
from academic_core.application.math_phrases_draws_and_tests import draws_and_tests
from academic_core.application.math_phrases_grouped_data import grouped_data
from academic_core.application.math_phrases_told_first import several_things_of_f, told_first
from academic_core.application.math_phrases_two_prices import two_prices
from academic_core.application.math_phrases_two_variables import two_variables
from academic_core.application.math_phrases_conics import conics
from academic_core.application.math_phrases_equations_of_change import equations_of_change
from academic_core.application.math_phrases_logic_and_graphs import logic_and_graphs
from academic_core.application.math_phrases_statistics import statistics
from academic_core.application.math_phrases_matrices import named_matrices
from academic_core.application.math_phrases_named_geometry import named_objects
from academic_core.application.math_phrases_named_laws import named_law
from academic_core.application.math_phrases import asked, boundary, phrases, readable, system
from academic_core.application.math_phrases_vectors import by_hand
from academic_core.application.math_phrases_base import Guess, letters as _letters
from academic_core.application.math_phrases_geometry import conic
from academic_core.application.math_phrases_systems import ode_system
from academic_core.application.math_phrases_named_matrix import written_out
from academic_core.application.math_phrases_statement import at_a_point, rewritten
from academic_core.application.statement_parts import parts
from academic_core.application.statement_text import bare_statement, decimal_commas
from academic_core.domain.circuits.mathlab import edo_datos_iniciales, mvexpr_parser, mvexpr_walk
from academic_core.errors import AcademicCoreError

EXAMPLES = ("∫ x·e^x dx", "derivada de sen(x)·cos(x)", "límite de sen(x)/x cuando x→0", "y'' + y = sen(t)", "x^2 − 3x + 2 = 0", "autovalores de [2 1; 1 2]", "det([1 2; 3 4])", "x + y = 3; x − y = 1", "recta tangente a x^2 en x = 1", "P(X<=3) con X ~ B(10, 0.3)")
_SUPER = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺", "0123456789-+")
_SUB = str.maketrans("₀₁₂₃₄₅₆₇₈₉₋₊", "0123456789-+")
_LATEX = {r"\cdot": "*", r"\times": "*", r"\pi": "pi", r"\infty": "oo", r"\int": "∫", r"\sum": "∑", r"\to": "→", r"\rightarrow": "→", r"\leq": "<=", r"\geq": ">=", r"\le": "<=", r"\ge": ">=", r"\left": "", r"\right": "", r"\,": " ", r"\;": " ", r"\!": "", r"\quad": " ", r"\mathrm": "", r"\operatorname": "", r"\displaystyle": "", "$": ""}
_MATRIX = re.compile(r"\[[^\[\]]*(?:;[^\[\]]*)+\]|\[\s*\[.*\]\s*\]", re.DOTALL)
_NUMBER_WORDS = r"[-−+]?(?:[\w./^()*√π∞]+)"


def _braces(text: str, at: int) -> tuple[str, int]:
    """El grupo {…} que empieza en ``at`` y dónde acaba."""
    deep = 0
    for i in range(at, len(text)):
        deep += (text[i] == "{") - (text[i] == "}")
        if not deep:
            return text[at + 1:i], i + 1
    raise ValueError("falta una llave")


def from_latex(text: str) -> str:
    """LaTeX corriente, como se escribe en una línea."""
    if "\\" not in text:                                    # «∑_{n=1}^{oo}»: llaves sin LaTeX alrededor
        return re.sub(r"([_^])\{([^{}]*)\}", r"\1(\2)", text)
    t = re.sub(r"\\begin\{[bpv]?matrix\}(.*?)\\end\{[bpv]?matrix\}", lambda m: "[" + "; ".join(", ".join(c.strip() for c in f.split("&")) for f in m[1].split(r"\\") if f.strip()) + "]", text, flags=re.DOTALL)
    for _ in range(60):
        m = re.search(r"\\[dt]?frac\s*(?=\{)|\\sqrt\s*(?=\{)", t)
        if not m:
            break
        a, end = _braces(t, m.end())
        if "frac" in m[0]:
            b, end = _braces(t, re.compile(r"\s*").match(t, end).end())
            t = f"{t[:m.start()]}(({a})/({b})){t[end:]}"
        else:
            t = f"{t[:m.start()]}sqrt({a}){t[end:]}"
    for a, b in sorted(_LATEX.items(), key=lambda p: -len(p[0])):
        t = t.replace(a, b)
    return re.sub(r"\\([A-Za-z]+)", r"\1", t).replace("{", "(").replace("}", ")")


def clean(text: str) -> str:
    t = from_latex(text.strip()).replace("−", "-").replace("·", "*").replace("×", "*").replace("≤", "<=").replace("≥", ">=").replace("->", "→").replace("’", "'").replace("′", "'").replace("″", "''")
    t = re.sub(r"(?<![a-z])((?:sen|sin|cos|tan|tg|sec|csc|cosec|cotg?))\s*²\s*(?:\(([a-z])\)|([a-z])(?![\w²³^(]))", lambda m: f"{m[1]}({m[2] or m[3]})^2", t)
    t = re.sub(r"(?<![\d,.])(\d+[.,]\d+)\.\.\.$", r"\1…", t) if not re.search(r"\d\s*,\s|;", t) else t      # 1,2333… al final: los puntos dicen que sigue
    t = re.sub(r"^int\s+(?=\S.*\bd\s?[a-z]\b)", "∫ ", t)                                   # «int x^2 dx from 0 to 3»
    t = re.sub(r"^L\s*\{(.+)\}$", r"transformada de laplace de \1", t)
    t = re.sub(r"(?<![\w'])([xszn])\s*\((?=[^()]*\1)", r"\1*(", t)                              # s(s+1) es s·(s+1); y(0) y f(x) se quedan
    t = re.sub(r"\blog_?2\s*\(", "log(2, ", t)
    t = re.sub(r"\blog_?\(?(\d+)\)?\s*\((\d+(?:/\d+)?)\)", r"(ln(\2)/ln(\1))", t)                       # log₂(32), log_3(81): entre números
    t = re.sub(r"(\b(?:sen|sin|cos|tan|tg)\s*\(?\s*\d+(?:[.,]\d+)?)\s*grados\b", r"\1°", t, flags=re.IGNORECASE)
    t = re.sub(r"(?<![\w.,])\d{1,3}(?:\.\d{3})+(?=,\d)|(?<![\w.,])\d{1,3}(?:\.\d{3}){2,}(?![\w.,])", lambda m: m[0].replace(".", ""), t)      # 1.234,5 y 1.000.000
    t = re.sub(r"(?:°|º)\s*([CF])\b", lambda m: " celsius" if m[1] == "C" else " fahrenheit", t)      # 25 °C no es un ángulo
    t = re.sub(r"(\d+(?:\.\d+)?|\b[a-z])\s*°", r"(\1*pi/180)", t)
    t = re.sub(r"(?<=\d),(?=\d)", ".", t) if not re.search(r"[\[({;]", t) and not re.search(r"\d, *\d+, *\d", t) else t
    t = re.sub(r"(?<![^\W\d_])i\s*(?=π)|(?<=π)\s*(?=i(?![^\W\d_]))", lambda m: "i*" if m[0] else "*", t)      # e^(iπ/3)
    return re.sub(r"\s+", " ", t).strip(" .¿?¡:").removesuffix(" !")


def _expression(text: str) -> str:
    t = re.sub(r"^(?:la|el|de|del|la funcion|funcion|f\(\w\) *=|y *=)\s+", "", text.strip(), flags=re.IGNORECASE)
    return re.sub(r"^(?:f\(\w\)|y)\s*=\s*", "", t).strip(" ,.;:")


#: qué letra suele ser la variable, de más a menos; las de los datos, al final
_USUAL = "xtyzuvwsrθφnkmpqdhcba"


def _variable(expr: str, usual: str = "x") -> str:
    """La variable de una fórmula: x si está, y si no la más corriente. En «ax+b» es la x: antes no se veía y salía la b."""
    try:
        seen = {w for w in mvexpr_walk.variables(mvexpr_parser.parse(expr)) if len(w) == 1}
    except (AcademicCoreError, ValueError, RecursionError):
        seen = {w for w in re.findall(r"[A-Za-z]+", expr) if len(w) == 1 and w not in "ei"}
    return usual if usual in seen or not seen else min(seen, key=lambda w: (_USUAL.find(w) if w in _USUAL else 99, w))


def _bound(text: str) -> str:
    t = text.strip()
    if t.startswith("(") and _braces(t.replace("(", "{").replace(")", "}"), 0)[1] == len(t):
        t = t[1:-1].strip()
    return {"∞": "oo", "+∞": "oo", "-∞": "-oo", "infinito": "oo", "+infinito": "oo", "-infinito": "-oo", "menos infinito": "-oo", "mas infinito": "oo", "inf": "oo", "-inf": "-oo"}.get(plain(t), t)


_ONE_BOUND = r"(?:\((?:[^()]|\((?:[^()]|\([^()]*\))*\))*\)|[-+]?(?:[\d.]+|∞|oo\b|inf(?:inito)?\b|pi\b|π|[a-z]))"
_WORD_BOUND = r"(?:menos infinito|m[aá]s infinito|\S+)"


def _by_its_end(expr: str, end: str | None) -> str | None:
    """De 0 a R, la variable es la r; de 0 a T, la t."""
    small = (end or "").strip().lower()
    return small if end and len(small) == 1 and end.strip() != small and small not in "ei" and re.search(rf"(?<![A-Za-z]){small}(?![A-Za-z])", expr) else None


def _differential_above(body: str) -> tuple[str, str] | None:
    """∫ dx/x, ∫ x dx/(x² + 1): la diferencial va en el numerador. ("", v) si no se sabe a qué multiplica; None si no hay ninguna ahí."""
    found = list(re.finditer(r"(?<![A-Za-z])d\s?([a-zθφ])(?=\s*/)", body))
    if len(found) != 1:
        return None
    m = found[0]
    before, after = re.sub(r"\s*[*·]\s*$", "", body[:m.start()]).strip(), body[m.end():].strip()
    if not before or before[-1] in "+-(":                       # 1/x + dx/x² no se escribe así: solo delante del todo o con un signo
        return (f"{before}1{after}" if before in ("", "-", "+") else ""), m[1]
    depth = 0
    for i, c in enumerate(before):
        depth += (c == "(") - (c == ")")
        if depth == 0 and i and c in "+-" and before[i - 1] not in "^*/(eE":
            return "", m[1]
    return (f"({before}){after}" if depth == 0 else ""), m[1]


def _integral(t: str) -> list[Guess]:
    body, a, b = t, None, None
    m = re.search(rf"∫\s*_\s*({_ONE_BOUND})\s*\^\s*({_ONE_BOUND})\s*", t) or re.search(rf"∫\s*({_ONE_BOUND})\s*\^\s*({_ONE_BOUND})\s+(?=\S)", t)
    if m and "_" not in m[0] and re.fullmatch(r"\s*\*?\s*d\s?[a-z]\s*", t[m.end():]):     # «∫ x^2 dx»: es la función, no los límites
        m = None
    if m and "_" not in m[0] and re.search(r"[a-z]", m[1]) and m[1].lstrip("+-") not in ("oo", "pi", "inf", "infinito"):       # «∫ x^3 e^x dx»
        m = None
    if m:
        a, b, body = m[1], m[2], t[m.end():]
    else:
        m = re.search(r"∫\s*([₀-₉₋]+)([⁰¹²³⁴-⁹⁻]+)", t)
        if m:
            a, b, body = m[1].translate(_SUB), m[2].translate(_SUPER), t[m.end():]
    body = re.sub(r"^.*?∫\s*", "", body) if "∫" in body else re.sub(r"^.*?\b(?:integral|integra|integrar|primitiva|antiderivada)\b(?: definida| indefinida)?\s*(?:de |del |da )?(?!\S+ (?:a|hasta|y) \S+ de )", "", body, flags=re.IGNORECASE)
    if a is None:
        ends = rf"(?:desde|de|entre|from)\s+(?:[a-z]\s*=\s*)?({_WORD_BOUND})\s+(?:hasta|a|y|e|to)\s+(?:[a-z]\s*=\s*)?({_WORD_BOUND})"
        m = re.search(rf"\s*,?\s*{ends}\s*$", body, re.IGNORECASE)
        first = None if m else re.match(rf"\s*{ends}\s+(?:de\s+)?(?=\S)", body, re.IGNORECASE)
        if m:
            a, b, body = m[1], m[2], body[:m.start()]
        elif first:                                                                             # «∫ de 0 a π de sen(x) dx»
            a, b, body = first[1], first[2], body[first.end():]
    m = re.search(r"\s*\*?\s*d\s?([a-z])\s*$", body)
    var = m[1] if m else None
    if m is None and (above := _differential_above(body)) is not None:
        body, var = above
        if not body:
            return []
    expr = _expression(body[:m.start()] if m else body)
    if not expr:
        return []
    var = var or _by_its_end(expr, b) or _variable(expr)
    if a is not None and b is not None:
        a, b = _bound(a), _bound(b)
        if "oo" in a or "oo" in b:
            return [Guess("impropia", {"expr": expr, "var": var, "a": a, "b": b}, "Una integral con un límite infinito")]
        return [Guess("integrar", {"integrando": expr, "var": var, "desde": a, "hasta": b}, "Una integral con sus dos límites"), Guess("riemann", {"expr": expr, "var": var, "a": a, "b": b, "n": 10}, "También, con sumas de Riemann")]
    return [Guess("primitiva", {"expr": expr, "var": var}, "Una integral sin límites")]


def _limit_in_order(t: str) -> str:
    """«límite cuando x tiende a 0 de sen(x)/x», «¿a qué tiende (2n+1)/n?» y parecidas, dichas como «límite de … cuando …»."""
    t = re.sub(r"\s+", " ", t).strip(" ¿?.")
    t = re.sub(r"\bse (?:acerca|aproxima|va acercando) a(?=l? )", "tiende a", t, flags=re.IGNORECASE)
    t = re.sub(r"\b(?:m[aá]s|\+) ?(?:infinito|∞)", "infinito", t, flags=re.IGNORECASE)
    t = re.sub(r"\bmenos (?:infinito|∞)", "-infinito", t, flags=re.IGNORECASE)
    if m := re.fullmatch(r"(?:hacia|a) (?:qu[eé]|d[oó]nde|cu[aá]nto)(?: valor| n[uú]mero)? tiende (?:la (?:sucesi[oó]n|funci[oó]n|expresi[oó]n) )?(.+)", t, re.IGNORECASE):
        return f"límite de {m[1]}"
    if m := re.fullmatch(r"(?:(?:cu[aá]nto vale|calcula|halla|qu[eé] pasa con|qu[eé] le pasa a|el valor de|(?=[^a-z]*[a-z(][^ ]*[(^/+-])) ?)(.+? (?:cuando|si) [a-z] ?(?:→|tiende a) ?[^ ]+(?: por la (?:derecha|izquierda))?)", t, re.IGNORECASE):
        return m[1] if re.match(r"(?:el )?l[ií]m", m[1], re.IGNORECASE) else f"límite de {m[1]}"
    side = r"(?: por la (derecha|izquierda))?"
    m = re.fullmatch(rf"(?:.*?\b)?l[ií]m(?:ite)?s?(?: lateral)?{side},? (?:cuando|si|para|en|con) ([a-z]) ?(?:→|->|tiende a|=|vale|es) ?([-+]?[\w./∞]+)( ?\^?[+-])?{side},? (?:del? |para )?(?:la funci[oó]n )?(.+)", t, re.IGNORECASE)
    if not m:
        return t
    where = m[1] or m[5]
    return f"límite de {m[6]} cuando {m[2]} tiende a {m[3]}{(m[4] or '').strip(' ^')}" + (f" por la {where}" if where else "")


def _limit(t: str) -> list[Guess]:
    t = _limit_in_order(t)
    if m := re.match(r"(l[ií]m\w*)\s+por la (derecha|izquierda)\s+(.+)$", t, re.IGNORECASE):       # el lado, detrás: es como lo lee lo que sigue
        t = f"{m[1]} {m[3]} por la {m[2]}"
    m = re.search(r"(?:lim\w*|l[ií]m\w*)\s*_?\s*\(?\s*([a-z])\s*(?:→|tiende a)\s*([-+]?[\w./∞]+)(\s*\^?\s*[+-])?\s*\)?\s*(.+)$", t, re.IGNORECASE)
    if m:
        var, point, side, expr = m[1], m[2], m[3], m[4]
    else:
        m = re.search(r"(?:lim\w*|l[ií]m\w*)\s+(?:de |del )?(.+?)[\s,]+(?:cuando|si|en|para|con)\s+(?:([a-z])\s*(?:→|tiende a|=)\s*)?([-+]?[\w./∞]+)(\s*\^?\s*[+-])?(\s+por la (?:derecha|izquierda))?\s*$", t, re.IGNORECASE)
        if not m:                                            # lim (1+1/n)^n: una sucesión, n → ∞
            m = re.fullmatch(r"\s*l[ií]m(?:ite)?\s+(?:de )?(.+)", t, re.IGNORECASE)
            expr = _expression(m[1]) if m else ""
            return [Guess("limite", {"expr": expr, "var": "n", "punto": "oo"}, "El límite de una sucesión")] if m and _letters(expr) == ["n"] else []
        expr, var, point, side = m[1], m[2], m[3], m[4] or ({"derecha": "+", "izquierda": "-"}[m[5].split()[-1].lower()] if m[5] else None)
    expr = _expression(expr)
    entry = {"expr": expr, "var": var or _variable(expr), "punto": _bound(point)}
    return [Guess("limite", entry | ({"lado": side.strip(" ^")} if side else {}), "Un límite")]


def _matrix_of(text: str) -> list[list]:
    m = _MATRIX.search(text)
    if not m:
        return []
    body = m[0]
    rows = re.findall(r"\[([^\[\]]+)\]", body[1:-1]) if body[1:].lstrip().startswith("[") else body[1:-1].split(";")
    out = [[c for c in (split(r, ",") if "," in r else r.split()) if c] for r in rows if r.strip()]
    if len({len(r) for r in out}) != 1:
        return []
    return [[int(c) if re.fullmatch(r"-?\d+", c) else c for c in r] for r in out]


#: lo que puede rodear a una matriz sin decir qué se pide
_AROUND = {"calcula", "calcular", "halla", "hallar", "encuentra", "determina", "obten", "di", "dime", "da", "cual", "cuales", "es", "son", "si", "la", "el", "los", "las", "de", "del", "una", "un", "matriz", "para", "con", "estudia", "comprueba", "que",
           "numero", "columnas", "espacio", "columna", "polinomio", "forma", "canonica", "factorizacion", "descomposicion", "descompon", "valor", "valores", "vector", "vectores", "propio", "propios", "tipo", "positiva", "negativa", "anti", "semi", "the", "of", "matrix", "find", "is"}


def _rank_with_letters(M: list[list], around: str) -> list[Guess]:
    """«rango de […] según a», «¿para qué valores de a tiene inversa […]?»: con una sola letra."""
    inside = {v for row in M for c in row if isinstance(c, str) for v in _letters(c)}
    asks = re.search(r"\brango\b", around) or re.search(rf"valor(?:es)? de|segun|para que {next(iter(inside), 'a')}\b", around) and re.search(r"invers|invertible|singular|regular", around)
    if len(inside) != 1 or not asks:
        return []
    out = Guess("espacios", {"calculo": "rango_parametrico", "matriz": M, "parametro": inside.pop()}, "El rango, según el valor de la letra")
    if "invers" in around or "invertible" in around or "regular" in around or "singular" in around:
        return [Guess(out.op, out.entry, f"Tiene inversa cuando el rango es {len(M)}")]
    return [out]


def _matrices(t: str, low: str) -> list[Guess]:
    M = _matrix_of(t)
    if not M:
        return []
    square = len(M) == len(M[0])
    if (rank := _rank_with_letters(M, _MATRIX.sub(" ", low))):
        return rank
    found = list(_MATRIX.finditer(t))
    if len(found) == 1 and (k := re.fullmatch(r"(?:calcula )?(-|[-+]?[\d./]+|\([^()\[\]]+\)|[a-z])\s*\*?\s*", t[:found[0].start()])) and not t[found[0].end():].strip():      # 2·[1 2; 3 4]
        return [Guess("matriz", {"calculo": "escalar", "matriz": M, "k": "-1" if k[1] == "-" else k[1]}, "Un número por una matriz")]
    if len(found) == 2:                                      # «[1 2; 3 4]·[0 1; 1 0]» y «[2 1; 1 −1]·x = [5; 1]»
        B, between = _matrix_of(t[found[1].start():]), t[found[0].end():found[1].start()].strip()
        if between in ("*", "", "x", "por") and B and len(M[0]) == len(B):
            return [Guess("lineal", {"calculo": "multiplicar", "matriz": M, "B": B}, "Un producto de matrices")]
        if between in ("+", "-") and B and (len(M), len(M[0])) == (len(B), len(B[0])):
            return [Guess("matriz", {"calculo": "suma" if between == "+" else "resta", "matriz": M, "b": B}, "Una suma de matrices")]
        if re.search(r"minimos cuadrados", low) and B and len(B) == len(M) and len(B[0]) == 1:
            return [Guess("lineal", {"calculo": "minimos", "matriz": M, "b": [f[0] for f in B]}, "La solución de un sistema por mínimos cuadrados")]
        if re.fullmatch(r"\*?\s*[a-z]?\s*=", between) and B and len(B) == len(M) and len(B[0]) == 1:
            return [Guess("lineal", {"calculo": "sistema", "matriz": M, "b": [f[0] for f in B]}, "Un sistema con su matriz")]
        return []
    around = (plain(t[:found[0].start()]) + "·" + plain(t[found[0].end():])).replace(" ", "")
    if square and (m := re.fullmatch(r"(?:calcula)?(?:e\^\(?|exp\(|(?:la)?exponencial(?:de)?(?:la)?(?:matriz)?)([-\d./]*[a-z]?)\*?·\*?([-\d./]*[a-z]?)\)?", around)) and not (m[1] and m[2]):
        return [Guess("lineal", {"calculo": "exponencial", "matriz": M, "t": m[1] or m[2] or "1"}, "La exponencial de una matriz")]
    if (m := re.fullmatch(r"(?:calcula )?(.*?)\s*([-+])\s*(.*)", (t[:found[0].start()] + "·" + t[found[0].end():]).strip())) and square and "·" in (m[1], m[3]) and re.fullmatch(r"[\d./]*\s*\*?\s*[iI]", other := m[3] if m[1] == "·" else m[1]):      # A − 2I
        k = other.strip().rstrip("iI").strip(" *") or "1"
        ident = [[k if i == j else 0 for j in range(len(M))] for i in range(len(M))]
        first, second = (M, ident) if m[1] == "·" else (ident, M)
        return [Guess("matriz", {"calculo": "suma" if m[2] == "+" else "resta", "matriz": first, "b": second}, "Una suma de matrices, con la identidad")]
    power = re.search(r"\]\s*\^\s*\(?(\d+)\)?\s*$", t)
    if power and square:
        return [Guess("lineal", {"calculo": "potencia", "matriz": M, "n": int(power[1])}, "La potencia de una matriz")]
    if raised := re.fullmatch(r"(?:calcula )?\^\s*\(?\s*(-\s*\d+|[a-zA-Z])\s*\)?|(')", (t[:found[0].start()] + t[found[0].end():]).strip()):      # [1 1; 0 1]^n, [1 2; 3 4]^-1, [1 2; 3 4]^T
        k = (raised[1] or "T").replace(" ", "")
        if k in "Tt" and k != "":
            return [Guess("matriz", {"calculo": "transpuesta", "matriz": M}, "La traspuesta de una matriz")]
        return [Guess("lineal", {"calculo": "inversa", "matriz": M} if k == "-1" else {"calculo": "potencia", "matriz": M, "k": int(k) if k.startswith("-") else k}, "La inversa de una matriz" if k == "-1" else "La potencia de una matriz")]
    if square and (said := re.fullmatch(r"(?:calcula |halla )?(?:la |eleva |el |potencia )*(?:(?:al |a la |a |elevada (?:al |a la |a ))?(?P<k>cuadrado|cubo|segunda|tercera|cuarta|quinta|sexta|septima|octava|novena|decima|\d+)(?: potencia)?(?: de)?(?: la)? ?)?(?:matriz )?·(?: ?(?:elevada )?(?:al |a la |a )(?P<k2>cuadrado|cubo|segunda|tercera|cuarta|quinta|sexta|septima|octava|novena|decima|\d+))?", plain(t[:found[0].start()] + "·" + t[found[0].end():]).strip())) and bool(said["k"]) != bool(said["k2"]):
        k = said["k"] or said["k2"]
        return [Guess("lineal", {"calculo": "potencia", "matriz": M, "n": int(k) if k.isdigit() else {"cuadrado": 2, "segunda": 2, "cubo": 3, "tercera": 3, "cuarta": 4, "quinta": 5, "sexta": 6, "septima": 7, "octava": 8, "novena": 9, "decima": 10}[k]}, "La potencia de una matriz")]
    if nth := re.search(r"potencia\s+(?:de orden )?([a-z]|\d+)(?:-esima|esima)?\s+de", low):
        return [Guess("lineal", {"calculo": "potencia", "matriz": M, "k": int(nth[1]) if nth[1].isdigit() else nth[1]}, "La potencia de una matriz")]
    all_ = [("lineal", "espectral", r"espectral", "La descomposición espectral", square), ("algebra", "caracteristico", r"caracteristic", "El polinomio característico", square), ("algebra", "autovectores", r"autovect|vectores propios", "Los autovectores de una matriz", square), ("lineal", "autovalores", r"autoval|valores propios|eig", "Los autovalores de una matriz", square), ("lineal", "inversa", r"inversa|\binv\b|\^\(?-1", "La inversa de una matriz", square), ("lineal", "rango", r"\brango|\brank", "El rango de una matriz", True), *([("lineal", "diagonalizacion", r"diagonalizable", "Si una matriz es diagonalizable", square)] if not re.search(r"[a-z]", str(M).replace("'", "")) and "diagonalizable" in low else []), ("algebra", "diagonalizar", r"diagonaliz", "Diagonalizar una matriz", square),
            ("matriz", "transpuesta", r"tra(?:n)?spuesta|transpose", "La traspuesta de una matriz", True), ("lineal", "nucleo", r"nucleo|\bker", "El núcleo de una matriz", True), ("matriz", "traza", r"\btraza|\btrace", "La traza de una matriz", square), ("algebra", "jordan", r"jordan", "La forma de Jordan", square), ("algebra", "svd", r"\bsvd|valores singulares", "Los valores singulares", True),
            ("matriz", "qr", r"\bqr\b", "La factorización QR", square), ("numericos", "lu", r"\blu\b", "La factorización LU", square), ("matriz", "adjunta", r"adjunt", "La adjunta de una matriz", square),
            ("lineal", "cholesky", "cholesky", "La factorización de Cholesky", square), ("lineal", "norma", r"\bnormas?\b", "Las normas de una matriz", True), ("lineal", "condicion", r"condicion|mal condicionada", "El número de condición de una matriz", square),
            ("espacios", "nucleo_imagen", r"\bimagen", "El núcleo y la imagen de una matriz", True), ("lineal", "propiedades", r"simetrica|ortogonal|idempotente|definida|invertible|regular|singular\b", "Qué tipo de matriz es", square),
            ("lineal", "determinante", r"\bdet", "El determinante de una matriz", square)]
    rest = re.sub(_MATRIX.pattern, " ", low)
    for _op, _c, w, _why, _ok in all_:
        rest = re.sub(rf"\w*(?:{w})\w*", " ", rest)
    rest = re.sub(r"\b[a-z]\s*=(?=\s*$|\s\s)", " ", rest)                            # «A = […]»
    if re.search(r"nucleo|imagen|\bker", low):
        rest = re.sub(r"\bbases?\b", " ", rest)
    if any(word not in _AROUND for word in re.findall(r"[a-z]{2,}", rest)) or re.search(r"[^\sa-z,.:;¿?()|]|[a-z]\s*[*^]", rest):        # «[…]^n» o «la norma de […]» no es su determinante
        return []
    fits = [Guess(op, {"calculo": c, "matriz": M}, why) for op, c, _w, why, ok in all_ if ok]
    said = [Guess(op, {"calculo": c, "matriz": M}, why) for op, c, w, why, _ok in all_ if re.search(w, low)]        # si no es cuadrada, que lo diga el motor
    if said and said[0].entry["calculo"] == "propiedades" and len(kinds := {"invertible" if k in ("regular", "singular") else k for k in re.findall(r"antisimetrica|simetrica|ortogonal|idempotente|definida|invertible|regular|singular", low)}) == 1:
        said[0] = Guess("lineal", {**said[0].entry, "pide": kinds.pop()}, said[0].why)
    if said and said[0].entry["calculo"] in ("norma", "condicion", "nucleo_imagen"):
        return said[:1]
    return said[:1] if said and not square else said + [g for g in ([fits[-1], *fits[:-1]] if square else fits) if g not in said][:5]


def _worded(t: str, low: str) -> list[Guess]:
    """Las que se piden por su nombre: «taylor de e^x», «factoriza x²−1»."""
    out = []
    t = re.sub(r"^(?:factori[zc]a (?:y|e) simplifica|simplific[ae]r?)\s+(?:(?:la|esta|el|las?) )?(?:siguientes? )?(?:(?:fracci[oó]n|expresi[oó]n|cociente)(?: algebraic[ao]| racional)?(?: siguiente)?\s*:?\s*)?(?=\S)", "simplifica ", t, flags=re.IGNORECASE)
    names = r"(?:polinomio de |serie de |desarrollo de |transformada de |la |el )*"
    after = re.compile(rf"^{names}(?P<w>\w+)(?: z(?= de | del ))?\s*(?:de |del |en |a )?(?P<rest>.+)$", re.IGNORECASE)
    m = after.match(t)
    if not m:
        return out
    word, rest = plain(m["w"]), _expression(m["rest"])
    if word.startswith(("taylor", "maclaurin")):
        found = re.search(r"(?:\s*,?\s*(?:de )?(?:orden|grado)\s+(\d+))", rest)
        order = int(found[1]) if found else 3
        rest = re.sub(r"\s*,?\s*(?:de )?(?:orden|grado)\s+\d+", "", rest)
        found = re.search(r"\s+(?:en|alrededor de)\s+(?:x\s*=\s*)?([-\w./]+)\s*$", rest)
        out.append(Guess("taylor", {"expr": rest[:found.start()] if found else rest, "var": _variable(rest), "centro": found[1] if found else "0", "orden": order}, "Un desarrollo de Taylor"))
    elif word.startswith("factoriz"):
        out.append(Guess("factorizar", {"expr": rest, "var": _variable(rest)}, "Factorizar una expresión"))
    elif word.startswith("simplific"):
        out.append(Guess("simplificar", rest, "Simplificar una expresión"))
    elif word.startswith(("laplace",)) or "laplace" in low and word != "inversa":
        out.append(Guess("laplace", re.sub(r"^.*laplace\s*(?:de )?", "", rest, flags=re.IGNORECASE) if "laplace" in plain(rest) else rest, "Una transformada de Laplace"))
    elif word.startswith("gradiente"):
        out.append(Guess("gradiente", {"expr": rest}, "Un gradiente"))
    elif word.startswith(("estudi", "representa", "dibuja", "grafica", "analiza")):
        out.append(Guess("estudio", {"expr": rest, "var": _variable(rest)}, "El estudio de una función"))
    elif word.startswith(("media", "varianza", "mediana", "desviacion", "estadistica", "moda")) and re.fullmatch(r"[-\d.,; ]+", rest):
        out.append(Guess("estadistica", {"datos": [float(v) if "." in v else int(v) for v in re.findall(r"-?\d+(?:\.\d+)?", rest)]}, "Unos datos para resumir"))
    return out


def _inlined(code: str) -> str:
    """«A = [1 2; 3 4]; det(A)» → «det([1 2; 3 4])»: el motor evalúa una sola orden."""
    known: dict[str, str] = {}
    lines = [q.strip() for q in re.split(r"\n|;(?![^\[]*\])", re.sub(r"%.*", "", code)) if q.strip()]
    for line in lines:
        value = re.sub(r"\b[A-Za-z]\w*\b(?!\s*\()", lambda m: known.get(m[0], m[0]), re.sub(r"^\w+\s*=(?!=)", "", line).strip())
        m = re.match(r"([A-Za-z]\w*)\s*=(?!=)", line)
        if m:
            known[m[1]] = value
    return value if known else code


def _whole(t: str) -> bool:
    """Una cuenta de números que da un entero: su valor decimal no dice nada nuevo."""
    from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales, mvexpr_parser

    if not re.fullmatch(r"[\d\s+*/().-]{1,80}", t):
        return False
    try:
        value = mvexpr_evaluacion_especiales.valor_real(mvexpr_parser.parse(t), {})
    except Exception:  # noqa: BLE001 — si no se puede calcular aquí, se ofrece igual
        return False
    return value is not None and abs(value) < 1e12 and float(value).is_integer()


def _in_base_ten(text: str) -> str:
    """«log» sin base pasa a base 10: en los libros es unas veces el neperiano y otras el decimal."""
    t = re.sub(r"\blog\s+(\d+(?:\.\d+)?|[a-z])(?![\w(])", r"log(\1)", text)
    for m in reversed(list(re.finditer(r"\blog\s*\(", t))):
        depth = 1
        for c in t[m.end():]:
            depth += (c == "(") - (c == ")")
            if not depth or depth == 1 and c == ",":         # con coma lleva ya su base
                break
        if not depth:
            t = f"{t[:m.start()]}log10({t[m.end():]}"
    return t if "log10(" in t else text


_THOUSANDS = r"(?<![\w.,])[1-9]\d{0,2}\.\d{3}(?![\w.,])"


#: un mensaje que hay que respetar letra a letra
_LETTER_BY_LETTER = re.compile(r"[«\"“']\w|\ben (?:ascii|morse|c[eé]sar|binario)\b", re.IGNORECASE)


def _tidy(text: str) -> str:
    """Una frase empieza en mayúscula y a veces lleva dos espacios: ninguna de las dos cosas cambia lo que pide."""
    t = text.strip()
    if "\n" in t or _LETTER_BY_LETTER.search(t):      # un programa, o un mensaje que hay que respetar letra a letra
        return text
    t = re.sub(r"[ \t\u00a0]{2,}", " ", t)
    t = re.sub(r"^(?i:(calcul|hall|determin)ar|(encontr)ar|obtener|obtenga)(?= )", lambda m: "obten" if m[2] is None and m[1] is None else "encuentra" if m[2] else m[1].lower() + "a", t)      # «calcular» pide lo mismo que «calcula»
    if re.match(r"[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+(?:\s+y\s+[A-ZÁÉÍÓÚÑ]|,\s+[A-ZÁÉÍÓÚÑ]|\s+(?:le |se |me |nos )?(?:tiene|tenia|tenía|tendra|tendrá|ha|gasta|gasto|gastó|compra|compro|compró|pesa|mide|gana|pinta|hace|tarda|cobra|lleva|vende|reparte|recorre|sale|va|es|quiere|paga|ahorra|corre|puede|da)\b)", t):
        return t                                             # «Ana tiene…», «Juan y Luis…»: es un nombre, y dice quién es quién
    return t[0].lower() + t[1:] if re.match(r"[A-ZÁÉÍÓÚÑ][a-záéíóúñ]{2,}", t) else t


_ORDER = re.compile(r"^(?:¿\s*)?(?:calcul(?:a|e|ar|ad)|hall(?:a|e|ar|ad)|determin(?:a|e|ar)|encuentr(?:a|e)|encontrar|obt(?:[eé]n|enga|ener)|averigu(?:a|ar)|d(?:i|ime|ame)|cu[aá]l(?:es)? (?:es|son|ser[ií]a))\s+(?=\S)", re.IGNORECASE)


def _asked_first(found: list[Guess], low: str) -> list[Guess]:
    """De un triángulo o de una progresión salen muchas cosas: la que se pide, delante."""
    if not found or not isinstance(e := found[0].entry, dict) or e.get("pide"):
        return found
    what = ""
    if found[0].op == "triangulo" and not e.get("calculo"):
        missing = [k for k in "abc" if k not in e]
        what = "área" if re.search(r"\b(?:area|superficie)\b", low) and "perimetro" not in low else missing[0] if len(missing) == 1 and re.search(r"\b(?:tercer|otro) lado\b|cuanto mide el lado", low) else ""
    elif found[0].op == "discreta" and e.get("calculo") == "progresion":
        total, nth = re.search(r"\bsuma\b", low), re.search(r"\btermino (?:numero )?\d|\d ?º? termino\b|\ba_?\{?\d+\}?(?! ?=|\d)", low)
        what = "Suma" if total and not nth else f"Término {e.get('n')}" if nth and not total and e.get("n") else ""
    return [replace(found[0], entry={**e, "pide": what}), *found[1:]] if what else found


#: aquí todo lo escrito son fórmulas: una palabra suelta dentro se tomaría por un producto de letras
_ONLY_FORMULAS = ("derivar", "primitiva", "integrar", "evaluar", "simplificar", "factorizar", "limite", "taylor", "estudio", "transformar")


def _all_formulas(guess: Guess) -> bool:
    if guess.op not in _ONLY_FORMULAS:
        return True
    if guess.op == "evaluar" and isinstance(guess.entry, dict) and (at := guess.entry.get("valores")):
        names = set(re.findall(r"[^\W\d_]\w*", expr := str(guess.entry.get("expr")))) | set(re.findall(r"[^\W\d_]", expr))
        if names and not set(at) & names:                    # «RSA con p = 61»: se da p, y en la fórmula no hay p
            return False
    return readable(guess.entry)


def detect(text: str) -> list[Guess]:
    """Las operaciones que encajan, la mejor delante; ninguna si queda alguna palabra sin entender."""
    return [g for g in _detect_all(text) if _all_formulas(g)]


def _detect_all(text: str) -> list[Guess]:
    if not _LETTER_BY_LETTER.search(text):
        text = decimal_commas(bare_statement(text))
    try:
        found = _asked_first(_with_vat(text) or backwards(text), " ".join(plain(text).split()))
    except (ArithmeticError, ValueError):                     # «el 1/0 %», «2² oros», una llave sin cerrar: el dato no es un número, y no se adivina
        found = []
    if (not found or found[0].op != "variable_aleatoria" or "%" in text or text.count("(") > 1) and (law := named_law(text)) and (len(law) > 1 or not found or found[0].op != "variable_aleatoria" or "%" in text):
        found = law
    if groups := comparing_groups(text):
        found = groups
    if several := several_things_of_f(text):
        found = several
    elif pairs := two_variables(text):
        found = pairs
    elif not found:
        found = grouped_data(text) or draws_and_tests(text) or savings_and_loans(text) or told_first(text) or two_prices(text) or daily_measures(text) or class_problems(text) or boxes_and_timetables(text) or marks_and_shares(text) or cuts_and_ratios(text) or proportions(text)
    if found and _PART.match(found[0].why):
        return found
    each = [(p.label, detect(p.text)) for p in parts(text)]      # cada apartado aparte: que uno no se entienda no esconde los demás
    return [replace(g[0], why=f"Apartado {label}: {g[0].why[:1].lower()}{g[0].why[1:]}") for label, g in each if g] or ([] if each else found)


_PART = re.compile(r"Apartado (\w): ")


def unread(text: str, found: list[Guess]) -> tuple[str, ...]:
    """Los apartados del enunciado que no se han entendido, por su letra."""
    said = [m[1] for g in found if (m := _PART.match(g.why))]
    every = [p.label for p in parts(text)]
    return tuple(k for k in every if k not in said) if said and len(said) < len(every) else ()


def _with_vat(text: str) -> list[Guess]:
    """Si las dos lecturas del IVA se contradicen, vale la que mira qué precio se da y cuál se pide."""
    found = _any_order(text)
    if found and (found[0].op != "porcentajes" or not isinstance(found[0].entry, dict)):
        return found
    taxed = vat(text)
    return taxed if taxed and (not found or found[0].entry.get("antes") != taxed[0].entry["antes"]) else found or taxed or []


def _any_order(text: str) -> list[Guess]:
    if (found := _read(text)) or not (m := _ORDER.match(text.strip())):
        return found
    rest = text.strip()[m.end():]                            # «determina», «obtén» o «¿cuál es…?» piden lo mismo que «calcula»
    bare = re.sub(r"^(?:el|la|los|las)\s+", "", rest, flags=re.IGNORECASE)
    if "¿" in m[0]:
        rest, bare = (re.sub(r"\?\s*$", "", t) for t in (rest, bare))
    return next((out for t in dict.fromkeys((bare, f"calcula {rest}", f"halla {rest}")) if (out := _read(t))), [])


def _functions_named(text: str) -> str:
    """Con «f(x) = …» dicho antes, «la integral de f», «las gráficas de f y g» o «su gráfica» son las de f(x), no las de una letra f."""
    known = {m[1]: m[2] for m in re.finditer(r"\b([fgh])\s?\(\s?([a-z])\s?\)\s*=", text)}
    for f, x in known.items():
        text = re.sub(rf"\b((?:de|por|entre)(?: las?)?(?: funci[oó]n(?:es)?)?|y|con) {f}\b(?!['′]|\s?[(=∘º]|\s?o\s?[fgh]\b|\s+de\s+[fgh]\b)", rf"\1 {f}({x})", text)
    if len(known) == 1:
        f, x = next(iter(known.items()))
        text = re.sub(r"\bpor su gr[aá]fica\b", f"por la gráfica de {f}({x})", text)
        text = re.sub(r"\b[aá]rea (?:que )?(encierra|encerrada) (con|y) (?=el eje\b)", f"área encerrada por {f}({x}) y ", text)
    return re.sub(r"\b([aá]rea [^.;]{0,30}(?:encerrad|limitad|delimitad)[ao] [^.;]{0,60}?) con (?=el eje\b)", r"\1 y ", text)


def _read(text: str) -> list[Guess]:
    text = _tidy(text)
    text = _functions_named(text)
    if (whole := written_out(text)) and (found := _read(whole)):
        return found
    found = [g for g in _detect(text) if g.op in ("matlab", "octave") or readable(g.entry.replace(";", " ") if g.op == "resolver_inequidad" and isinstance(g.entry, str) else g.entry)]
    if (not found or re.search(r"\b[a-z]\s*\(\s*[a-z]\s*\)\s*=", text) and re.search(r"(?<![a-z])[fgh]\([a-z]\)", str(found[0].entry))) and (told := _statement(text)):
        return told
    if found and found[0].op == "simplificar" and isinstance(found[0].entry, str) and re.search(_THOUSANDS, text):
        whole = re.sub(_THOUSANDS, lambda m: m[0].replace(".", ""), text)
        found[1:1] = [replace(g, why="El mismo problema, con el punto de los miles") for g in _detect(whole)[:1]]
    if not found or found[0].op in ("matlab", "octave", "discreta", "codigos") or (ten := _in_base_ten(text)) == text:
        return found
    first = replace(found[0], why=f"{found[0].why}, con «log» como logaritmo neperiano")
    if re.search(r"\bln\s*\(?|\blog_?e\b", text) and (other := detect(ten)):      # si ya escribe «ln» para el neperiano, su «log» es otro
        return [replace(other[0], why=f"{other[0].why}, con «log» en base 10, porque el neperiano va escrito aparte como «ln»"), first, *found[1:]]
    return [first, *(replace(g, why="El mismo problema, con «log» en base 10") for g in detect(ten)[:1]), *found[1:]]


def _statement(text: str) -> list[Guess]:
    """«Sea f(x) = …. Halle…»: cada pregunta, leída como una frase corta; si alguna no se entiende, ninguna."""
    out = []
    asks = rewritten(text)
    for q in asks:
        found = at_a_point(q) or detect(q) if "\0" not in q else at_a_point(q)
        if not found:
            return []
        out.append(replace(found[0], why=f"{found[0].why}" if len(asks) == 1 else f"Apartado {'abcdefghij'[len(out) % 10]}: {found[0].why[:1].lower()}{found[0].why[1:]}"))
    return out


_LOCUS_ASK = (r"^(?:(?:representa|dibuja|halla|describe|determina|calcula|identifica|encuentra|cual es|que (?:lugar|figura|curva) (?:es|representa))\s+)?(?:graficamente\s+)?"
              r"(?:en el plano complejo,?\s+)?(?:(?:el\s+)?lugar(?:es)?\s+geometricos?\s*|(?:la\s+)?(?:region|curva)\s+|(?:el\s+)?conjunto\s+)?"
              r"(?:(?:de\s+)?(?:los\s+)?(?:puntos|numeros|complejos)(?:\s+complejos)?(?:\s+z)?\s+)?(?:en el plano complejo,?\s+)?"
              r"(?:que\s+(?:cumplen|verifican|satisfacen)|tales?\s+que|definid[oa]s?\s+por|dad[oa]s?\s+por|de|con|:)?\s*:?\s*")


def _locus(raw: str) -> list[Guess]:
    """|z − 1| = 2, Re(z) > 1, arg(z) = π/4…: los puntos del plano complejo que lo cumplen."""
    if "z" not in raw or not re.search(r"[=<>≤≥]", raw) or not re.search(r"\||\b(?:re|im|arg|conj|abs)\w*\s*\(|z[̄̅]|z̄", raw, re.IGNORECASE):
        return []
    raw = re.sub(r"z[\u0304\u0305]", "conj(z)", raw)
    low = plain(raw)
    if len(low) != len(raw):
        return []
    head = re.match(_LOCUS_ASK, low)
    tail = re.search(r"\s*,?\s*(?:en el plano(?: complejo)?|,?\s*(?:siendo|con)\s+z\s+(?:un\s+)?(?:numero\s+)?complejo)?\s*[.?]?\s*$", low)
    t = raw[head.end() if head else 0:tail.start() if tail else None].strip()
    from academic_core.domain.circuits.mathlab.lugares_del_plano_complejo import es_condicion

    return [Guess("complejo", {"calculo": "lugar_geometrico", "ecuacion": t}, "Los puntos del plano complejo que lo cumplen")] if t and es_condicion(t) else []


def _detect(text: str) -> list[Guess]:  # noqa: C901 - una regla por forma de escribirlo
    raw = text.strip()
    if not raw:
        return []
    if "\n" in raw and re.search(r"^\s*(?:syms|clear|clc|function|\w+\s*=.*;)", raw, re.MULTILINE) or re.match(r"(?:det|inv|eig|rank|trace|diff|int|solve|limit)\s*\(.*\)\s*;?$", raw) and "[" in raw or raw.startswith("syms"):
        raw = _inlined(raw)
        found = [Guess("matlab", {"codigo": raw}, "Código de MATLAB u Octave")]
        t = clean(raw)
        return found + _matrices(t, plain(t))
    if m := re.fullmatch(r"[\d\s/+*·×:()−-]+", raw):          # 3 1/2 + 1
        mixed = re.sub(r"(?<![\d/.])(\d+) +(\d+) */ *(\d+)", r"(\1+\2/\3)", m[0])
        if mixed != m[0]:
            return [Guess("simplificar", clean(mixed), "Una cuenta con números mixtos: 3 1/2 es 3 + 1/2")]
    if re.search(r"^[^=]*\d ?\+ ?(?:\.{2,}|…)?\s*[?.]*$", raw) and not same_thing(raw):      # 1 + 1/2 + 1/3 + …: no se sabe qué sigue
        return []
    if (other := same_thing(raw)) and (found := _detect(other)):
        return found
    if found := by_hand(raw) or named_matrices(raw) or rates(raw) or angles_and_chases(raw):
        return found
    if re.fullmatch(r"\s*[^\W\d_]\s*=\s*[\[({]\s*-?\d+(?:\s*,\s*-?\d+)+\s*[\])}]\s*", raw):      # A = [2,3]: un dato suelto, no 2,3 con decimales
        return []
    if found := sets(raw, clean) or tools(raw, clean) or logic_and_graphs(raw, clean) or statistics(raw, clean) or money(raw, clean) or equations_of_change(raw, clean) or bayes_symbols(raw) or physics(raw, clean) or subspaces(raw, clean) or _locus(raw):
        return found
    raw = re.sub(r"^\s*(?:resuelve |resolver |soluciona |integra )?(?:la )?(?:ecuaci[oó]n (?:diferencial )?(?:exacta|homog[eé]nea|lineal|separable|de variables separadas)|(?:un |el )?factor integrante (?:de|para))\s*:?\s*(?=.*(?:\bd[a-z]\b|['′]))", "", raw, flags=re.IGNORECASE)
    t = asked(clean(raw))
    if "'" in t or "′" in t or "d" in t and "/d" in t:       # «resuelve por Laplace y″ + y = 0…»: se resuelve igual
        head = re.match(r"(?:resuelve |resolver |soluciona )?(?:(?:por|con|mediante|usando|aplicando) (?:la )?(?:transformada de )?(?:laplace|separacion de variables|variables separables|factor integrante|variacion de (?:parametros|constantes)))\s*,?\s*(?:la )?(?:ecuacion(?: diferencial)?|edo)?\s*:?\s*", plain(t))
        t = t[head.end():] if head else t
    t = re.sub(r"(?<![a-zA-Z])([A-Zmkbcalr]|RC|LC)([yxviqu]'+)", lambda m: "*".join(m[1]) + "*" + m[2], t)      # my″ + ky = 0, Li′ + Ri = V
    t = re.sub(r"(?<![a-zA-Z])(\d*[xt](?:\^\d+|[²³])?)(y'+)", r"\1*\2", t)      # x²y″ + xy′: la y va aparte
    low = plain(t)
    found = ode_system(asked(clean(raw))) or system(clean(raw.replace("\n", ";"))) or phrases(t) or classic_problems(raw, clean) or chance_in_short(raw, clean) or conics(raw, clean) or named_objects(raw)
    if found:
        return found
    if t.count("∫") > 1:                                     # una doble sin límites no es una primitiva
        return []
    if "∫" in t or re.search(r"\b(?:integral|integra|integrar|primitiva|antiderivada)\b", low):
        return _integral(t)
    if re.search(r"\blim(?:ite)?s?\b|lim_|\btiende\b|\bse (?:acerca|aproxima) a\b", low) or "→" in t:
        found = _limit(t)
        if found:
            return found
    if m := re.match(r"\(?\s*d\s*(?:\^\s*)?([2-9²³⁴])\s*/\s*d\s*([a-z])\s*(?:\^\s*)?([2-9²³⁴])\s*\)?\s*(?:de )?(.+)$", t):         # d²/dx² x⁴
        n, k = (int(c.translate(_SUPER)) for c in (m[1], m[3]))
        return [Guess("derivar", {"expr": _expression(m[4]), "var": m[2], "orden": n}, "Una derivada")] if n == k else []
    m = re.search(r"^(?:calcula |halla )?(?:la )?(?:(segunda|tercera) )?(?:derivada|derivar|deriva)\b(?: (segunda|tercera))?\s*(?:de |del )?(.+)$", t, re.IGNORECASE) or re.search(r"^\(?\(?()()d\)?\s*/\s*\(?d[a-z]\)?\)?\s*(.+)$", t)
    if m:
        body = m[3]
        v = re.search(r"\s+(?:respecto (?:de|a)|en funci[oó]n de)\s+([a-zα-ω]\d*)\s*$", body)
        expr = _expression(body[:v.start()] if v else body)
        n = {"segunda": 2, "tercera": 3}.get((m[1] or m[2] or "").lower())
        entry = {"expr": expr, "var": v[1] if v else _variable(expr)}
        return [Guess("derivar", entry | ({"orden": n} if n else {}), "Una derivada")]
    if (re.search(r"\b[a-z]'+|[A-Z]'+\s*(?:\(t\)\s*)?[-+=]|\bd\^?2?[A-Za-z]/d[a-z]", t) or len(set(re.findall(r"(?<![a-z])d ?([a-z])(?=\s*(?:$|[-+=]))", t))) == 2) and "=" in t:
        t = re.sub(r"^(?:resuelve|resolver|soluciona)?\s*(?:la )?(?:ecuaci[oó]n(?: diferencial)?|edo)?\s*:?\s*", "", t, flags=re.IGNORECASE)
        t = re.sub(r"(?<![A-Za-z])([A-Za-z])([A-Za-z])(?='+)", r"\1*\2", t)                     # LI' + RI = V
        found = boundary(t)
        if found:
            return found
        alone, given = edo_datos_iniciales.separa(t)
        return [Guess("edo", {"calculo": "pvi", "ecuacion": alone, "iniciales": given}, "Una ecuación con derivadas y sus valores iniciales") if given else Guess("edo", alone, "Una ecuación con derivadas")]
    found = _matrices(t, low)
    if found:
        return found
    found = _worded(t, low)
    if found:
        return found
    t = re.sub(r"^(?:resuelve|resolver|calcula|calcular|halla|soluciona|raices de|raíces de|soluciones de)\s+(?:la ecuaci[oó]n |la inecuaci[oó]n )?", "", t, flags=re.IGNORECASE)
    if re.search(r"<|>", t):
        t = re.sub(r"\s*,\s*(?![^(]*\))|\s+y\s+(?=[\w(-][^<>]*[<>])", "; ", t)
        return [Guess("resolver_inequidad", t, "Una desigualdad"), Guess("cotas", {"expr": t}, "También, demostrarla con números")][:1 if re.search(r"\b[a-z]\b", t) else 2]
    if t.count("=") == 1:
        left, right = (s.strip() for s in t.split("="))
        if re.fullmatch(r"[a-zA-Z]\s*\(.*,.*\)", left) and re.fullmatch(r"\(.*,.*\)", right):      # f(x, y) = (x², y): un campo o una aplicación, sin decir qué se pide
            return []
        if re.fullmatch(r"y|f\(\w\)", left):
            return [Guess("estudio", {"expr": right, "var": _variable(right)}, "Una función"), Guess("derivar", {"expr": right, "var": _variable(right)}, "También, su derivada")]
        both = f"{left}-({right})"
        if re.search(r"(?<![a-z])x(?![a-z])|\dx", both) and re.search(r"(?<![a-z])y(?![a-z])|xy|\dy", both) and re.search(r"[xy]\)?\s*\^\s*2|[xy]²|x\s*\*?\s*y", both) and not re.search(r"\^\s*[3-9(]|[a-z]{3,}", both):
            return [*conic(t), Guess("multivar", {"calculo": "implicita", "expr": both, "x": "x", "y": "y"}, "También, dy/dx por derivación implícita")]
        seen = _letters(t)
        if re.search(r"(?<![A-Za-z])i(?![A-Za-z])", both) and len(set(re.findall(r"(?<![A-Za-z])[a-z](?![A-Za-z])", both)) - {"i", "e"}) == 1:
            return [Guess("complejo", {"calculo": "ecuacion", "ecuacion": t}, "Una ecuación con números complejos")]
        by_s = len(seen) > 1 and "s" in seen and not set(seen) & set("xyzt")      # L·s² + R·s + 1/C = 0: se busca la s
        return [Guess("resolver", {"ecuacion": t, "var": "s"} if by_s else t, "Una ecuación"), Guess("igualdad", {"a": left, "b": right}, "También, comprobar si es una identidad")]
    if re.fullmatch(r"\s*\[?\s*\(?[-+\d][^=<>]*!\)?\s*", t) or re.search(r"\d", t) and not re.search(r"[A-Za-z]", re.sub(r"\b(?:sqrt|raiz|exp|ln|log|log10|sin|sen|cos|tan|tg|pi|e|binomial|abs|mcd|mcm|gcd|lcm|sinh|cosh|tanh|asin|acos|atan|arcsen|arccos|arctan|cot|sec|csc|gamma)\b", "", t)):
        if re.fullmatch(r"(?:√|sqrt|raiz)\s*\(?\s*-\s*[\d.]+\s*\)?", t):                  # √(−4) no es un número real, y es 2i
            return [Guess("complejo", t, "La raíz de un número negativo: un número complejo")]
        return [Guess("simplificar", t, "Una cuenta"), *([] if _whole(t) else [Guess("aproximar", {"expr": t}, "También, su valor decimal")])]
    if (re.search(r"(?<![a-z])[a-z](?![a-z])", low) or re.fullmatch(r"[a-z]{2}(?:\W.*)?", low)) and not re.search(r"[a-z]{3,} [a-z]{3,}", low):
        if re.search(r"(?<![a-z])i(?![a-z])", low) and not re.search(r"\b[xyzt]\b", low):
            return [Guess("complejo", t, "Un número complejo")]
        v = _variable(t)
        return [Guess("simplificar", t, "Una expresión"), Guess("estudio", {"expr": t, "var": v}, "También, estudiar la función"), Guess("derivar", {"expr": t, "var": v}, "También, su derivada"), Guess("primitiva", {"expr": t, "var": v}, "También, su primitiva"), Guess("factorizar", {"expr": t, "var": v}, "También, factorizarla")]
    if re.fullmatch(r"[\w\s().+*/^,√²³π-]+", t) and re.search(r"[-+*/^(²³\d]", t) and not re.search(r"[^\W\d_]{2,}\s+[^\W\d_]{2,}", t) and readable(t):      # 2ab + 3ab, cos(2πft)
        return [Guess("simplificar", t, "Una expresión")]
    return []


__all__ = ["EXAMPLES", "Guess", "clean", "detect", "from_latex"]
