# SPDX-License-Identifier: MIT
"""Las frases de lógica, relaciones, grafos, información y cuentas en otra base: «¿son equivalentes p→q y no p o q?», «niega: para todo x existe y tal que x<y», «camino más corto de A a D con AB=1, BC=2», «entropía de 0,5; 0,25; 0,25», «1011 + 110 en binario»."""

from __future__ import annotations

import re

from academic_core.application.math_phrases_base import Guess, readable
from academic_core.application.math_phrases_statistics import _numbers

_DO = r"(?:(?:calcula|halla|haz|obten|determina|di|cual es|dime|escribe|encuentra|pasa|dibuja)\s+)?(?:a )?(?:el |la |los |las )?"
_ARROW = r"(?:->|=>|→|⇒|<->|<=>|↔|⇔|∧|∨|¬|~|&|\||\b(?:y|o|no|entonces|implica)\b)"


# -- lógica
def _formula(t: str) -> str:
    t = re.sub(r"⇔|↔|<=>|\s+(?:si y solo si|sii)\s+", " <-> ", t.strip(" .:"), flags=re.IGNORECASE)
    t = re.sub(r"(?<!<)=>|→|⇒|\s+(?:implica|entonces)\s+", " -> ", t, flags=re.IGNORECASE)
    t = re.sub(r"[¬~]", " no ", t)
    t = re.sub(r"[∧&]+|\^", " y ", t)
    t = re.sub(r"[∨|]+", " o ", t)
    t = re.sub(r"\bsi\s+", "", re.sub(r"\bNO\b", "no", t))
    return re.sub(r"\s+", " ", t).strip()


def _is_formula(t: str) -> bool:
    words = [w for w in re.findall(r"[^\W\d_]+\d*", t) if w.lower() not in ("y", "o", "no")]
    return bool(words) and all(len(w) <= 2 for w in words) and not re.search(r"[^\w\s()<>-]", t)


def _equivalent(g: dict) -> list[Guess]:
    whole = _formula(g["both"])
    # «p → q y no p o q»: la «y» que separa es la que deja una fórmula entera a cada lado; si hay varias, no se adivina
    cuts = [m for m in re.finditer(r"\s+(?:y|e|con|a)\s+|\s*[,;≡]\s*", whole) if whole[: m.start()].count("(") == whole[: m.start()].count(")")]
    sure = [m for m in cuts if m[0].strip() not in ("y", "e")] or cuts
    if len(sure) > 1:                                       # la primera flecha a un lado y lo demás al otro
        sure = [m for m in sure if re.search(r"->", whole[: m.start()])][:1] if whole.count("->") >= 1 and "(" not in whole else []
    if len(sure) != 1:
        return []
    a, b = whole[: sure[0].start()].strip(), whole[sure[0].end():].strip()
    return [Guess("discreta", {"calculo": "equivalencia", "f": a, "g": b}, f"Si «{a}» y «{b}» dicen lo mismo")] if _is_formula(a) and _is_formula(b) else []


def _normal(g: dict) -> list[Guess]:
    f = _formula(g["f"])
    kind = "conjuntiva" if g["kind"].lower().startswith(("conj", "fnc", "cnf")) else "disyuntiva"
    return [Guess("discreta", {"calculo": "forma_normal", "formula": f, "forma": kind}, f"Una fórmula en forma normal {kind}")] if _is_formula(f) else []


_FOR = r"(?:para\s+(?:todo|toda|cada|cualquier)|∀)\s*(?P<a>[a-z])|(?:existe(?:n)?(?:\s+(?:un|una|algun|alguna|al menos un))?|∃)\s*(?P<e>[a-z])(?![a-z])"


def _negation(g: dict) -> list[Guess]:
    from academic_core.application.math_catalog import plain

    t = g["f"].strip(" .:«»\"")
    chain, rest = [], t
    while m := re.match(rf"\s*(?:,|:|\||y |e |tal(?:es)? que |que |se cumple que |se tiene que |se cumple )*\s*(?:{_FOR})", plain(rest)):
        chain.append(["∀" if m["a"] else "∃", m["a"] or m["e"]])
        rest = rest[m.end():]
        rest = rest[m2.end():] if (m2 := re.match(r"\s*(?:∈|en|real|entero)\s*(?:los |las )?(?:ℝ|ℕ|ℤ|ℚ|reales|naturales|enteros|numeros)?(?=[\s,:])", plain(rest))) and m2[0].strip() else rest
    if chain:
        claim = re.sub(r"^\s*(?:,|:|\||tal(?:es)? que |que |se cumple que |se tiene que |se cumple |se verifica )*", "", rest, flags=re.IGNORECASE).strip()
        return [Guess("discreta", {"calculo": "cuantificador", "cuantificadores": chain, "matriz": claim}, "Negar una frase con «para todo» y «existe»")] if claim else []
    f = _formula(t)
    return [Guess("discreta", {"calculo": "negacion", "formula": f}, "La negación de una fórmula")] if _is_formula(f) and re.search(_ARROW, f) else []


def _paren_negation(g: dict) -> list[Guess]:
    f = g["f"].strip()
    return _negation({"f": f[1:-1] if f.startswith("(") and f.endswith(")") else f})


# -- relaciones
def _relation(g: dict) -> list[Guess]:
    pairs = [[x.strip() for x in p] for p in re.findall(r"\(\s*(\w+)\s*,\s*(\w+)\s*\)", g["r"])]
    where = [x.strip() for x in g["a"].strip("{} ").split(",") if x.strip()] if g.get("a") else None
    from academic_core.application.math_catalog import plain

    asked = re.search(r"\b(reflexiva|antisimetrica|simetrica|transitiva)\b", plain(g.get("ask") or ""))
    first = {"pide": {"simetrica": "Simétrica", "antisimetrica": "Antisimétrica"}.get(asked[1], asked[1].capitalize())} if asked else {}
    return [Guess("discreta", {"calculo": "relacion", "parejas": pairs, **({"conjunto": where} if where else {}), **first}, "Una relación dada por sus parejas")] if pairs else []


# -- grafos
_EDGE = r"[a-z]\w?\s*[-–—]\s*[a-z]\w?(?:\s*(?:=|:)\s*\d+(?:[.,]\d+)?|\s*\(\s*\d+(?:\.\d+)?\s*\))?|[a-z]{2}(?:\s*(?:=|:)\s*\d+(?:\.\d+)?|\s*\(\s*\d+(?:\.\d+)?\s*\))?|\(\s*\w+\s*,\s*\w+\s*(?:,\s*\d+(?:\.\d+)?\s*)?\)|[a-z]\s*(?:->|→)\s*[a-z](?:\s*(?:=|:)\s*\d+(?:\.\d+)?|\s*\(\s*\d+\s*\))?"
_EDGES = rf"(?:{_EDGE})(?:\s*(?:,|;|\sy\s)\s*(?:{_EDGE}))+"


def _edges(t: str) -> tuple[list[list], bool]:
    out, directed = [], bool(re.search(r"->|→", t))
    for m in re.finditer(_EDGE, t, re.IGNORECASE):
        if n := re.fullmatch(r"\(\s*(\w+)\s*,\s*(\w+)\s*(?:,\s*(\d+(?:\.\d+)?)\s*)?\)", m[0]):
            a, b, w = n.groups()
        else:
            n = re.match(r"([a-zA-Z]\w?)\s*(?:->|→|[-–—])\s*([a-zA-Z]\w?)|([a-zA-Z])([a-zA-Z])", m[0])
            a, b = (n[1], n[2]) if n[1] else (n[3], n[4])
            found = re.search(r"[=:(]\s*(\d+(?:[.,]\d+)?)", m[0])
            w = found[1].replace(",", ".") if found else None
        out.append([a, b] if w is None else [a, b, int(w) if w.isdigit() else w])
    return out, directed


def _graph(g: dict) -> list[Guess]:
    from academic_core.application.math_catalog import plain

    edges, directed = _edges(g["edges"])
    ask = plain(f"{g.get('ask') or ''} {g.get('after') or ''}")
    named = re.search(r"\b(?:grafo|aristas?|dijkstra|kruskal|prim|recubridor|vertices?|nodos?)\b", ask)
    if not named and ("(" in g["edges"] and "," in g["edges"].split("(", 1)[1].split(")")[0] or any(len(e) < 3 for e in edges)):
        return []                                           # «distancia entre los puntos (1,2,2) y (0,0,0)»: no son aristas
    base = {"aristas": edges} | ({"dirigido": True} if directed or re.search(r"\bdirigido", ask) and "no dirigido" not in ask else {})
    names = {x.lower(): x for e in edges for x in e[:2]}
    if re.search(r"camino (?:mas corto|minimo)|ruta (?:mas corta|minima)|distancia|dijkstra", ask):
        way = re.search(r"\b(?:de|desde|entre)\s+(\w+)\s+(?:a|hasta|y)\s+(\w+)", ask)
        start = way[1] if way else m[1] if (m := re.search(r"\bdesde\s+(\w+)", ask)) else ""
        if (way or start) and any(x not in names for x in ([way[1], way[2]] if way else [start])):
            return []
        more = {"origen": names[way[1]], "destino": names[way[2]]} if way else {"origen": names[start]} if start else {}
        return [Guess("grafo", {"calculo": "dijkstra", **more, **base}, "El camino más corto en un grafo")]
    if re.search(r"arbol|recubridor|kruskal|prim\b", ask):
        return [Guess("grafo", {"calculo": "kruskal", **base}, "El árbol que une todo con el menor peso")]
    for words, kind, why in ((r"euler", "euler", "Si un grafo se recorre sin levantar el lápiz"), (r"bipartito|dos colores", "bipartito", "Si un grafo se pinta con dos colores"), (r"\bgrados?\b", "grados", "Los grados de los vértices"),
                             (r"conexo|componentes", "componentes", "Los trozos de un grafo"), (r"topologic", "topologico", "Un orden que respeta las flechas"), (r"anchura|\bbfs\b", "bfs", "Un recorrido en anchura"), (r"profundidad|\bdfs\b", "dfs", "Un recorrido en profundidad")):
        if re.search(words, ask):
            start = re.search(r"\b(?:desde|empezando (?:en|por))\s+(\w+)", ask)
            more = {"origen": names[start[1]]} if start and start[1] in names and kind in ("bfs", "dfs") else {}
            return [Guess("grafo", {"calculo": kind, **more, **base}, why)]
    return []


# -- información
def _entropy(g: dict) -> list[Guess]:
    from fractions import Fraction

    p = [Fraction(str(x)) for x in _numbers(g["p"])]
    if len(p) == 1 and 0 < p[0] < 1:
        p.append(1 - p[0])
    return [Guess("informacion", {"calculo": "entropia", "probs": [str(x) for x in p]}, "La entropía de una fuente, en bits")] if len(p) > 1 and all(0 <= x <= 1 for x in p) and sum(p) == 1 else []


_TIMES = {"": 1, "k": 1000, "m": 10**6, "g": 10**9}


def _channel(g: dict) -> list[Guess]:
    from fractions import Fraction

    band = Fraction(g["b"].replace(",", ".")) * _TIMES[(g.get("k") or "").lower()]
    if not g.get("db"):                                     # la relación sin decibelios: 1000 son 30 dB
        import math

        ratio = float(g["s"].replace(",", "."))
        if ratio <= 0:
            return []
        db = 10 * math.log10(ratio)
        return [Guess("informacion", {"calculo": "capacidad", "tipo": "hartley", "param": [str(band), f"{db:.12g}"]}, "La capacidad de un canal con ruido (Shannon y Hartley); la relación señal-ruido se toma sin decibelios")]
    return [Guess("informacion", {"calculo": "capacidad", "tipo": "hartley", "param": [str(band), g["s"].replace(",", ".")]}, "La capacidad de un canal con ruido (Shannon y Hartley)")]


def _simple_channel(g: dict) -> list[Guess]:
    kind = "BEC" if re.search(r"borrado|bec", g["kind"].lower()) else "BSC"
    return [Guess("informacion", {"calculo": "capacidad", "tipo": kind, "param": g["p"].replace(",", ".")}, "La capacidad de un canal " + ("con borrado" if kind == "BEC" else "binario simétrico"))]


# -- otra base
_BASES = {"binario": 2, "octal": 8, "hexadecimal": 16, "hexa": 16, "hex": 16}
_BASE = r"(?P<base>binario|octal|hexadecimal|hexa|hex|base (?P<n>\d+))"


def _in_base(g: dict) -> list[Guess]:
    from academic_core.application.math_catalog import plain

    base = int(g["n"]) if g.get("n") else _BASES[plain(g["base"])]
    word = plain(g.get("do") or "")
    sign = {"+": "+", "-": "-", "−": "-", "*": "*", "x": "*", "×": "*", "·": "*", "/": "/", ":": "/", "÷": "/", "mas": "+", "menos": "-", "por": "*", "entre": "/"}.get(plain(g["s"]))
    if sign is None:
        sign = "+" if word.startswith("sum") else "-" if word.startswith("rest") else "*" if word.startswith(("mult", "prod")) else "/" if word.startswith("div") else None
    return [Guess("modular", {"calculo": "cuenta", "a": g["a"].upper(), "signo": sign, "b": g["b"].upper(), "base": base}, f"Una cuenta en base {base}")] if sign else []


def _last_digit(g: dict) -> list[Guess]:
    many = {"dos": 100, "2": 100, "tres": 1000, "3": 1000}.get((g.get("many") or "").lower(), 10)
    return [Guess("modular", {"calculo": "potencia", "a": int(g["a"]), "e": int(g["e"]), "n": many}, "Las últimas cifras son el resto al dividir entre " + str(many))]


# -- estadística que faltaba
def _correlation(g: dict) -> list[Guess]:
    x, y = _numbers(g["x"]), _numbers(g["y"])
    return [Guess("regresion", {"x": x, "y": y, "pide": "r" if "correl" in g["what"].lower() else "covarianza"}, "Cómo van juntas dos listas de datos")] if len(x) == len(y) > 1 else []


def _data_percentile(g: dict) -> list[Guess]:
    data = _numbers(g["data"])
    return [Guess("estadistica", {"datos": data, "pide": f"percentil {g['p'].replace(',', '.')}"}, "El dato que deja por debajo ese porcentaje")] if len(data) > 2 else []


def _fit(g: dict) -> list[Guess]:
    from fractions import Fraction

    seen, wanted = _numbers(g["o"]), _numbers(g["e"]) if g.get("e") else []
    if len(seen) < 2 or wanted and len(wanted) != len(seen):
        return []
    entry: dict = {"tipo": "bondad", "n": sum(int(x) for x in seen) if all(isinstance(x, int) for x in seen) else 0, "observadas": seen}
    if wanted:
        total, n = sum(Fraction(str(x)) for x in wanted), sum(Fraction(str(x)) for x in seen)
        if total not in (1, n):
            return []
        entry["probabilidades"] = [str(Fraction(str(x)) / total) for x in wanted]
    return [Guess("contraste", entry, "Si unos recuentos encajan con lo esperado")]


_FACE = {"seis": 6, "cinco": 6, "cuatro": 6, "tres": 6, "dos": 6, "uno": 6, "1": 6, "2": 6, "3": 6, "4": 6, "5": 6, "6": 6, "as": 6, "cara": 2, "cruz": 2}


def _at_least_one(g: dict) -> list[Guess]:
    from academic_core.application.math_phrases_discrete import _count

    n = _count(g["n"])
    return [Guess("variable_aleatoria", {"dist": "binomial", "parametros": {"n": n, "p": f"1/{_FACE[g['face'].lower()]}"}, "suceso": "P(X>=1)"}, "Que salga al menos una vez")] if n and n <= 1000 else []


_N = r"-?\d+(?:[.,]\d+)?(?:/\d+)?"
_LIST = rf"{_N}(?:[\s,;]+(?:(?:y|e)\s+)?{_N})+"
_SET = r"\{[^{}]*\}"
_RULES = [(re.compile(p), b) for p, b in (
    (r"(?:(?:son|es)\s+)?(?:logicamente\s+)?equivalentes?\s+(?:las formulas\s+|las proposiciones\s+)?(?P<both>.+)", _equivalent),
    (r"(?:comprueba|demuestra|prueba|decide|di)\s+(?:que|si)\s+(?P<both>.+?)\s+(?:son|es)\s+(?:logicamente\s+)?(?:equivalentes?|equivale)", _equivalent),
    (rf"{_DO}(?:(?:en|a)\s+)?forma\s+normal\s+(?P<kind>conjuntiva|disyuntiva)\s*(?:de|:)?\s*(?:la formula\s+)?(?P<f>.+)", _normal),
    (rf"{_DO}(?P<kind>fnc|fnd|cnf|dnf)\s+(?:de\s+)?(?P<f>.+)", _normal),
    (rf"{_DO}(?P<f>.+?)\s+(?:a|en)\s+(?:forma\s+normal\s+)?(?P<kind>conjuntiva|disyuntiva|fnc|fnd|cnf|dnf)", _normal),
    (rf"(?:niega|negar|{_DO}negacion\s+(?:de|logica de))\s*:?\s*(?:la (?:frase|proposicion|formula|afirmacion)\s*:?\s*)?(?P<f>.+)", _negation),
    (r"(?:no\s*|¬\s*|~\s*)(?P<f>\(?\s*(?:∀|∃|para todo|existe).+?)", _paren_negation),
    (rf"(?:(?:es|sera)\s+)?(?:una\s+)?(?:relacion\s+)?(?:de\s+)?(?P<ask>equivalencia|orden|reflexiva|simetrica|antisimetrica|transitiva)\s+(?:la relacion\s+)?(?:\w\s*=\s*)?(?P<r>\{{\s*\(.*\)\s*\}})(?:\s*(?:en|sobre|definida en)\s+(?:el conjunto\s+)?(?:\w\s*=\s*)?(?P<a>{_SET}))?", _relation),
    (rf"(?:estudia |propiedades de |que propiedades tiene |clasifica )?(?:la )?relacion\s+(?:\w\s*=\s*)?(?P<r>\{{\s*\(.*?\)\s*\}})(?:\s*(?:en|sobre|definida en)\s+(?:el conjunto\s+)?(?:\w\s*=\s*)?(?P<a>{_SET}))?(?:\s*[,.:;]?\s*¿?(?P<ask>(?:es|que propiedades).*))?", _relation),
    (rf"(?P<ask>.*?\b(?:camino|ruta|distancia|dijkstra|arbol|kruskal|prim|grafo|euleriano|grados?|recorrido|orden topologico|componentes)\b.*?)(?:\s+(?:con|de|para|en|del grafo|las|los|aristas|distancias|pesos|el grafo|cuyas|son|dado por)|:|\s)+\s*(?P<edges>{_EDGES})\s*[,.:;]?\s*¿?(?P<after>[^\d=]*)", _graph),
    (rf"{_DO}entropia\s+(?:de\s+)?(?:shannon\s+)?(?:de\s+)?(?:una (?:fuente|variable|distribucion)\s+)?(?:con |de |las )*(?:probabilidades\s+)?:?\s*(?P<p>{_LIST})", _entropy),
    (rf"{_DO}entropia\s+de\s+(?:una moneda|una fuente binaria|una variable binaria)\s+(?:trucada |cargada )?(?:con|de)\s+(?:probabilidad\s+)?(?:de cara\s+)?(?:p\s*=\s*)?(?P<p>{_N})", _entropy),
    (r".*?\bcapacidad\b.*?(?:ancho de banda|b\s*=)\s*(?:de\s+)?(?P<b>\d+(?:[.,]\d+)?)\s*(?P<k>[kmg])?hz\s*(?:,|y|con|e)*\s*(?:una\s+)?(?:snr|s/n|relacion senal[- /]?(?:a )?ruido)\s*(?:de|=)?\s*(?P<s>\d+(?:[.,]\d+)?)\s*(?P<db>db)?", _channel),
    (rf"{_DO}capacidad\s+(?:de |del )?(?:un )?canal\s+(?P<kind>binario simetrico|bsc|(?:binario )?(?:con|de) borrados?|bec)\s+(?:con |de )*(?:probabilidad\s+)?(?:de error\s+)?(?:p\s*=\s*)?(?P<p>\d+(?:[.,/]\d+)?)", _simple_channel),
    (rf"(?P<do>suma|resta|multiplica|multiplicacion|producto|divide|division|calcula)?\s*(?:en\s+)?{_BASE}\s*:?\s*(?:de\s+)?(?P<a>[0-9a-z]+)\s*(?P<s>\+|-|−|\*|×|·|x|/|÷|:|y|con|mas|menos|por|entre)\s*(?P<b>[0-9a-z]+)", _in_base),
    (rf"(?P<do>suma|resta|multiplica|multiplicacion|producto|divide|division|calcula)?\s*(?:de\s+|los numeros\s+)?(?P<a>[0-9a-f]+)\s*(?P<s>\+|-|−|\*|×|·|x|/|÷|:|\by\b|\bcon\b|\bmas\b|\bmenos\b|\bpor\b|\bentre\b)\s*(?P<b>[0-9a-f]+)\s+en\s+{_BASE}", _in_base),
    (r"(?:cual es |halla |calcula )?(?:la |el |las |los )?(?:(?P<many>dos|tres|2|3)\s+)?ultim[oa]s?\s+(?:(?P<x>dos|tres)\s+)?(?:digitos?|cifras?)\s+(?:de\s+)?(?P<a>\d+)\s*\^\s*\(?(?P<e>\d+)\)?", lambda g: _last_digit({**g, "many": g.get("many") or g.get("x")})),
    (rf"{_DO}(?P<what>(?:coeficiente de )?correlacion(?: lineal)?|covarianza)\s+(?:de |entre )?(?:pearson\s+)?(?:de |entre )?(?:los datos\s+)?:?\s*(?:x\s*[:=]\s*)?\(?\[?(?P<x>{_LIST})\]?\)?\s*(?:;|,)?\s*(?:y|con|e)\s*(?:y?\s*[:=]\s*)?\(?\[?(?P<y>{_LIST})\]?\)?", _correlation),
    (rf"{_DO}percentil\s+(?P<p>\d+(?:[.,]\d+)?)\s*(?:de|para|en)\s+(?:los (?:siguientes )?(?:datos|numeros|valores)|la (?:muestra|lista))?\s*:?\s*(?P<data>{_LIST})", _data_percentile),
    (rf"(?:.*\b)?(?:chi[- ]?cuadrado|chi2|χ²|bondad de(?:l)? ajuste)\s*(?:de bondad de(?:l)? ajuste)?\s*(?:con|de|para|:)?\s*(?:los |las |unos |unas )?(?:valores |frecuencias |datos )?(?:observad[oa]s\s*:?\s*)(?P<o>{_LIST})(?:\s*(?:,|;|y|con|e)*\s*(?:los |las )?(?:valores |frecuencias )?(?:esperad[oa]s|teoric[oa]s)\s*:?\s*(?P<e>{_LIST}))?", _fit),
    (r"(?:cual es |calcula |halla )?(?:la )?(?:probabilidad\s+(?:de\s+)?)(?:que salga |sacar |obtener |que salgan )?(?:al menos|por lo menos|como minimo)\s+(?:un|una)\s+(?P<face>seis|cinco|cuatro|tres|dos|uno|as|[1-6]|cara|cruz)\s+(?:en|al (?:lanzar|tirar)|lanzando|tirando)\s+(?P<n>\w+)\s+(?:tiradas?|lanzamientos?|veces|dados?|monedas?)(?: (?:un|de un|una|de una) (?:dado|moneda))?", _at_least_one),
)]


def logic_and_graphs(raw: str, clean) -> list[Guess]:
    """Se lee lo escrito tal cual: en «p → q» no hay restas, y «AB=1» es una arista, no una ecuación."""
    from academic_core.application.math_catalog import plain

    t = re.sub(r"\s+", " ", raw).strip(" ¿?¡!.\t")
    low = plain(t)
    if len(low) != len(t) or len(t) > 600:
        return []
    for pattern, build in _RULES:
        if m := pattern.fullmatch(low):
            pieces = {k: t[m.start(k):m.end(k)].strip() for k, v in m.groupdict().items() if v is not None}
            if found := [x for x in build(pieces) if readable(x.entry)]:
                return found
    return []


__all__ = ["logic_and_graphs"]
