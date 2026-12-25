# SPDX-License-Identifier: MIT
"""Las frases de cuentas de cada día y de estadística: «0,1666… en fracción», «de 80 a 100 qué porcentaje aumenta», «media ponderada de 5, 7, 9 con pesos 1, 2, 3», «demuestra por inducción que 1 + 2 + … + n = n(n + 1)/2»."""

from __future__ import annotations

import re

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import VEC, Guess, body, letters, var, vector
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales, mvexpr_parser
from academic_core.errors import AcademicCoreError

_N = r"[-−+]?\d+(?:[.,]\d+)?(?:/\d+)?"
_DEC = r"[-−+]?\d*[.,]\d+(?:\(\d+\)|\.\.\.|…)?"
_LIST = rf"{_N}(?:\s*(?:;|,|y|\s)\s*{_N})+"


def _value(text: str) -> object:
    t = text.strip().replace("−", "-").replace(",", ".")
    return int(t) if re.fullmatch(r"-?\d+", t) else t


def _numbers(text: str) -> list[object]:
    """«5, 7, 9» son tres números; «5,5; 7; 9», también, con la coma de decimal."""
    parts = re.split(r";|\s+y\s+", text) if ";" in text else re.split(r",\s+|,(?=[-−]?\d+(?:,|$))|\s+y\s+|\s+|,", text)
    return [_value(p) for p in parts if p.strip()]


def _written(which: str, why: str):
    return lambda g: [Guess("evaluar", {"calculo": which, "numero": g["n"]}, why)]


def _change(g: dict) -> list[Guess]:
    return [Guess("porcentajes", {"calculo": "variacion", "inicial": _value(g["a"]), "final": _value(g["b"])}, "Cuánto cambia, en tanto por ciento")]


def _share(g: dict) -> list[Guess]:
    return [Guess("porcentajes", {"calculo": "parte", "parte": _value(g["a"]), "total": _value(g["b"])}, "Qué tanto por ciento es")]


def _weighted(g: dict) -> list[Guess]:
    xs, ws = _numbers(g["xs"]), _numbers(g["ws"])
    key = "frecuencias" if plain(g["how"]).startswith("frec") else "pesos"
    return [Guess("estadistica", {"datos": xs, key: ws}, "La media de unos datos con pesos" if key == "pesos" else "Unos datos con sus frecuencias")] if len(xs) == len(ws) else []


def _pairs(which: str, why: str):
    def build(g: dict) -> list[Guess]:
        if g.get("ps"):
            ps = [vector(p) for p in re.findall(VEC, g["ps"])]
            if len(ps) < 2 or any(len(p) != 2 for p in ps):
                return []
            xs, ys = [p[0] for p in ps], [p[1] for p in ps]
        else:
            xs, ys = _numbers(g["xs"].strip("[]() ")), _numbers(g["ys"].strip("[]() "))
        return [Guess("regresion", {"x": xs, "y": ys, "pide": which}, why)] if len(xs) == len(ys) > 1 else []
    return build


def _confidence(g: dict) -> list[Guess]:
    text, found = plain(g["data"]), {}
    for key, name in (("media", r"(?:media(?: muestral)?|x̄)"), ("s", r"(?:cuasi)?desviacion(?: tipica)?(?: muestral| de la muestra)|\bs\b"), ("sigma", r"desviacion(?: tipica| estandar)?(?: poblacional| de la poblacion| conocida)?|σ|sigma"),
                      ("n", r"n|muestra(?: de)?(?: tamano)?|tamano"), ("exitos", r"exitos|favorables"), ("nivel", r"(?:nivel de )?confianza|nivel(?: de confianza)?|al|^(?=\s*\d+(?:[.,]\d+)?\s*%)")):
        m = re.search(rf"(?:\b|(?=σ))(?:{name})\s*(?:de |del |es |=)*\s*({_N})\s*(%|por ciento)?", text)
        if m:
            found[key] = str(float(m[1].replace(",", ".")) / 100) if m[2] else _value(m[1])
            text = text[:m.start()] + " " + text[m.end():]
    if re.sub(r"\b(?:y|con|de|una?|la|del|para|al|el|individuos|datos|personas|confianza|nivel|si|en|muestra)\b|[,;:.\s]", "", text) or "n" not in found:
        return []
    level = {"nivel": str(found.pop("nivel", "0.95"))}
    if "exitos" in found:
        return [Guess("intervalo_confianza", {"parametro": "proporcion", "n": found["n"], "exitos": found["exitos"]} | level, "El intervalo de confianza de una proporción")]
    if "media" not in found or not {"s", "sigma"} & set(found):
        return []
    base = {"parametro": "media", "n": found["n"], "media": found["media"]}
    known = Guess("intervalo_confianza", base | {"sigma": found.get("sigma", found.get("s"))} | level, "El intervalo de confianza de una media, con la desviación de la población: usa la normal")
    sample = Guess("intervalo_confianza", base | {"s": found.get("s", found.get("sigma"))} | level, "El intervalo de confianza de una media, con la desviación de la muestra: usa la t de Student")
    return [sample, known] if "s" in found else [known, sample]


def _die(g: dict) -> list[Guess]:
    faces = int(g["c"]) if g.get("c") else 6
    return [Guess("variable_aleatoria", {"dist": "uniforme_discreta", "parametros": {"a": 1, "b": faces}, "suceso": f"P(X={faces})"}, f"La media y la varianza de un dado de {faces} caras")]


def _poles(g: dict) -> list[Guess]:
    """Los polos son los ceros del denominador que no lo son del numerador: se dan con la factorización a la vista."""
    f = body(g["f"])
    m = re.fullmatch(r"(.+?)/\((.+)\)", f)
    if not m or re.search(r"[-+](?![^()]*\))", m[1]) or m[2].count("(") != m[2].count(")"):
        return []
    seen = letters(m[2])
    v = next((c for c in "szp" if c in seen), var(m[2]))
    if re.search(rf"(?<![a-z]){v}(?![a-z])", m[1]):
        return []                                           # podría anularse arriba también
    if len(seen) > 1:                                        # 1/(s² + 2as + b²): las demás letras son números
        return [Guess("resolver", {"ecuacion": f"{m[2]} = 0", "var": v}, "Los polos: donde se anula el denominador, porque el numerador es un número")]
    return [Guess("complejo", {"calculo": "ecuacion", "ecuacion": f"{m[2]} = 0"}, "Los polos: donde se anula el denominador, porque el numerador es un número")]


def _product(g: dict) -> list[Guess]:
    a, b = int(g["a"]), int(g["b"])
    f, v = body(g["f"]), g.get("v") or var(g["f"])
    if not 0 <= b - a <= 12:
        return []
    return [Guess("simplificar", "*".join("(" + re.sub(rf"(?<![a-z]){v}(?![a-z])", f"({k})", f) + ")" for k in range(a, b + 1)), "Un producto, factor a factor")]


def put_inside(f: str, inside: str, v: str = "x") -> str:
    """f con (inside) donde va v, también en «ax + b»: un grupo corto de letras que no es una función es un producto."""
    def part(m: re.Match) -> str:
        w = m[0]
        if w == v:
            return f"({inside})"
        if v not in w or len(w) > 3 or w.lower() in mvexpr_parser._SPELLING_TO_NAME or w in ("exp", "max"):
            return w
        return "*".join(f"({inside})" if c == v else c for c in w)
    return re.sub(r"[A-Za-zα-ωΑ-Ω]+", part, f)


def _once(g: dict) -> list[Guess]:
    c = plain(g["c"])
    if c == "as":
        return []
    p, why = ("1/2", "Con una moneda equilibrada") if c in ("cara", "cruz") else ("3/6", "Tres caras de seis, con un dado equilibrado") if c in ("par", "impar") else ("1/6", "Una cara de seis, con un dado equilibrado")
    return [Guess("simplificar", p, why)]


def _induction(g: dict) -> list[Guess]:
    """1 + 3 + 5 + … + (2n − 1) = n²: el último sumando es el término, y los de delante tienen que salir de él."""
    left, _eq, right = g["f"].partition("=")
    parts = re.split(r"\s*\+\s*(?:\.\.\.|…|⋯)\s*\+\s*", left)
    if len(parts) != 2 or "=" in right:
        return []
    term, closed, shown = parts[1].strip(), right.strip(), []
    try:
        shown = [mvexpr_evaluacion_especiales.valor_real(mvexpr_parser.parse(p), {}) for p in re.split(r"\+(?![^(]*\))", parts[0])]
        t = mvexpr_parser.parse(term)
        first = next((k for k in range(3) if all(v is not None and w is not None and abs(v - w) < 1e-9 for v, w in ((v, mvexpr_evaluacion_especiales.valor_real(t, {"n": k + i})) for i, v in enumerate(shown)))), None)
    except AcademicCoreError:
        return []
    if first is None or first > 1:
        return []
    return [Guess("demuestra", {"calculo": "induccion", "igualdad": f"{closed} = {closed}", "var": "n", "base": first or 1, "termino": term}, "Una suma demostrada por inducción")] if first == 1 or shown[0] == 0 else []


def _inside(g: dict) -> list[Guess]:
    f = body(re.sub(r"\s*\*?\s*d\s?[a-z]\s*$", "", g["f"]))
    v = m[1] if (m := re.search(r"\bd\s?([a-z])\s*$", g["f"])) else "x"
    return [Guess("primitiva", {"expr": f, "var": v}, "Una integral sin límites")] if not re.search(r"\b(?:entre|desde|de)\b", f) else []


def _circle(g: dict) -> list[Guess]:
    entry = {"calculo": "centro_radio", "O": vector(g["o"])}
    what = "La esfera" if len(entry["O"]) == 3 else "La circunferencia"
    return [Guess("geometria", entry | ({"P": vector(g["p"])} if g.get("p") else {"radio": _value(g["r"])}), f"{what}, por su centro" + (" y un punto" if g.get("p") else " y su radio"))]


def _parabola(g: dict) -> list[Guess]:
    return [Guess("geometria", {"calculo": "foco_directriz", "foco": vector(g["o"]), "directriz": g["d"]}, "La parábola, por su foco y su directriz")]


def _made(template: str, why: str):
    return lambda g: [Guess("simplificar", template.format(**{k: f"({body(v)})" for k, v in g.items()}), why)]


def _composed(g: dict) -> list[Guess]:
    """f(g(x)), g(f(2)), f∘g…, con f y g dadas."""
    dadas = {"f": g["f"], "g": g["g"]}
    fuera, dentro = (g["o1"], g["i1"]) if g.get("o1") else (g["o2"], g["i2"])
    hecha = put_inside(dadas[fuera], dadas[dentro])
    en = g.get("at") or g.get("at2") or "x"
    porque = f"{fuera} después de {dentro}: la x de {fuera} se cambia por {dentro}(x)"
    return [Guess("simplificar", hecha, porque)] if en == "x" else [Guess("simplificar", put_inside(hecha, en), porque + f", y al final x = {en}")]


def _solve_between(g: dict) -> list[Guess]:
    f = body(re.sub(r"^(?:resuelve|soluciones de|resolver)\s+(?:la ecuaci[oó]n )?", "", g["f"], flags=re.IGNORECASE))
    if g.get("deg") or "º" in g["a"] + g["b"] or "°" in g["a"] + g["b"]:
        a, b = (re.sub(r"[º°]", "", g[k]) for k in "ab")
        return [Guess("resolver", {"ecuacion": f, "var": var(f), "desde": f"{a}*pi/180", "hasta": f"{b}*pi/180"}, "Las soluciones entre esos grados; salen en radianes, y π son 180 grados")] if re.fullmatch(_N, a) and re.fullmatch(_N, b) else []
    return [Guess("resolver", {"ecuacion": f, "var": var(f), "desde": g["a"], "hasta": g["b"]}, "Las soluciones de una ecuación en un intervalo")]


def _sequence_limit(g: dict) -> list[Guess]:
    f = body(re.sub(r"^\w_?\(?n\)?\s*=\s*", "", g["f"]))
    return [Guess("limite", {"expr": f, "var": "n", "punto": "oo"}, "El límite de una sucesión")]


def _value_at(g: dict) -> list[Guess]:
    return [Guess("evaluar", {"expr": body(g["f"]), "valores": {g["v"]: g["a"]}}, "El valor de una expresión en un punto")]


def _improper(g: dict) -> list[Guess]:
    f = body(re.sub(r"\s*\*?\s*d\s?[a-z]\s*$", "", g["f"]))
    inf = lambda t: re.sub(r"(?:m[aá]s |\+)?(?:infinito|∞|oo)", "oo", re.sub(r"menos infinito|-\s*infinito|-∞", "-oo", t.strip()))  # noqa: E731
    return [Guess("impropia", {"expr": f, "var": var(f), "a": inf(g["a"]), "b": inf(g["b"])}, "Una integral impropia")]


_ASK = r"(?:calcula |halla |escribe |pasa |convierte |expresa )?"
_L = r"[-+]?[\w./^()√*]+?"
RULES = (
    (rf"{_ASK}(?:el numero |el decimal )?(?P<n>{_DEC})\s+(?:a|en|como|en forma de)\s+(?:una )?fraccion(?: generatriz| irreducible)?", _written("fraccion", "Un decimal, en fracción")),
    (rf"{_ASK}(?:la )?fraccion(?: generatriz| irreducible)?\s+(?:de |del )?(?:numero |decimal )?(?P<n>{_DEC})", _written("fraccion", "Un decimal, en fracción")),
    (rf"{_ASK}(?:el numero )?(?P<n>{_N}(?:e[-+]?\d+)?)\s+(?:a|en)\s+notacion cientifica", _written("cientifica", "Un número en notación científica")),
    (rf"{_ASK}(?:en )?(?:la )?notacion cientifica\s+(?:de |del numero |:)?\s*(?P<n>{_N}(?:e[-+]?\d+)?)", _written("cientifica", "Un número en notación científica")),
    (rf"(?:de|si pasa de|pasa de|pasar de)\s+(?P<a>{_N})\s+a\s+(?P<b>{_N})\s*,?\s*(?:¿)?(?:que|cual es el|cuanto)\s*(?:porcentaje|tanto por ciento)?\s*(?:de )?(?:aumenta|disminuye|sube|baja|cambia|aumento|variacion|crece|incremento)?(?: ha| en porcentaje)?\??", _change),
    (rf"(?:la )?(?:variacion|aumento|incremento|disminucion|descuento|subida|bajada|cambio)\s+(?:porcentual|en porcentaje|en tanto por ciento)\s+(?:de|al pasar de|entre)\s+(?P<a>{_N})\s+(?:a|y)\s+(?P<b>{_N})", _change),
    (rf"(?:¿)?(?:que|calcula el|cual es el)\s+(?:porcentaje|tanto por ciento)\s+(?:es|representa|supone|son|que es|que representa)\s+(?P<a>{_N})\s+(?:de|sobre)\s+(?P<b>{_N})\??", _share),
    (rf"(?:calcula |el )*(?:precio |total )?(?:con|mas) (?:el )?iva(?: del? (?P<p>{_N})\s*%?)?\s+(?:de |a )?(?P<a>{_N})\s*(?:€|euros)?", lambda g: _made("{a}*(1+{p}/100)", f"Se suma el IVA, el {g.get('p') or 21} %")({"p": "21"} | g)),
    (rf"(?P<a>{_N})\s*(?:€|euros)?\s*(?:\+|mas)\s*(?:el |un )?(?P<p>{_N})\s*(?:%|por ciento)(?: de iva)?", _made("{a}*(1+{p}/100)", "Un número más un tanto por ciento suyo")),
    (rf"(?P<a>{_N})\s*(?:€|euros)?\s*(?:-|menos)\s*(?:el |un )?(?P<p>{_N})\s*(?:%|por ciento)(?: de descuento)?", _made("{a}*(1-{p}/100)", "Un número menos un tanto por ciento suyo")),
    (rf"(?:un )?(?:descuento|rebaja)\s+(?:de |del )?(?P<p>{_N})\s*(?:%|por ciento)\s+(?:sobre|en|a|de)\s+(?P<a>{_N})\s*(?:€|euros)?", _made("{a}*(1-{p}/100)", "Lo que queda después del descuento")),
    (rf"area del? (?:un )?triangulo\s+(?:de |con )base\s+(?P<b>{_L})\s*(?:y|,|e)\s*(?:de )?altura\s+(?P<h>{_L})", _made("{b}*{h}/2", "El área de un triángulo, base por altura entre 2")),
    (rf"area del? (?:un )?(?:rectangulo|paralelogramo|romboide)\s+(?:de |con )(?:base|lados?)\s+(?P<b>{_L})\s*(?:y|,|e|x|por)\s*(?:de )?(?:altura\s+)?(?P<h>{_L})", _made("{b}*{h}", "El área, base por altura")),
    (rf"area del? (?:un )?trapecio\s+(?:de |con )bases\s+(?P<b>{_L})\s*(?:y|,|e)\s*(?P<c>{_L})\s*(?:y|,)?\s*(?:de )?altura\s+(?P<h>{_L})", _made("({b}+{c})*{h}/2", "El área de un trapecio: la media de las bases por la altura")),
    (rf"area del? (?:un )?rombo\s+(?:de |con )diagonales\s+(?P<b>{_L})\s*(?:y|,|e)\s*(?P<h>{_L})", _made("{b}*{h}/2", "El área de un rombo: el producto de las diagonales entre 2")),
    (rf"area del? (?:un )?cuadrado\s+(?:de |con )lado\s+(?P<b>{_L})", _made("{b}^2", "El área de un cuadrado, lado por lado")),
    (rf"perimetro del? (?:un )?cuadrado\s+(?:de |con )lado\s+(?P<b>{_L})", _made("4*{b}", "El perímetro de un cuadrado, cuatro veces el lado")),
    (rf"diagonal del? (?:un )?cuadrado\s+(?:de |con )lado\s+(?P<b>{_L})", _made("{b}*sqrt(2)", "La diagonal de un cuadrado, por Pitágoras")),
    (rf"area del? (?:un )?triangulo equilatero\s+(?:de |con )lado\s+(?P<b>{_L})", _made("sqrt(3)/4*{b}^2", "El área de un triángulo equilátero")),
    (rf"(?:por (?:el )?)?(?:teorema de )?pitagoras\s*:?\s*(?:con |para |de )?(?:los )?catetos\s+(?:de )?(?P<b>{_L})\s*(?:y|,|e)\s*(?P<c>{_L})", _made("sqrt({b}^2+{c}^2)", "La hipotenusa, por Pitágoras")),
    (rf"(?:la )?hipotenusa\s+(?:de |del |con )*(?:un )?(?:triangulo(?: rectangulo)?\s+)?(?:de |con )?(?:catetos\s+)?(?P<b>{_L})\s*(?:y|,|e)\s*(?P<c>{_L})", _made("sqrt({b}^2+{c}^2)", "La hipotenusa, por Pitágoras")),
    (rf"(?:el )?(?:otro )?cateto\s+(?:de |del |con )*(?:un )?(?:triangulo(?: rectangulo)?\s+)?(?:de |con )?hipotenusa\s+(?P<c>{_L})\s*(?:y|,)\s*(?:de )?(?:(?:otro )?cateto\s+)?(?P<b>{_L})", _made("sqrt({c}^2-{b}^2)", "Un cateto, por Pitágoras")),
    (rf"volumen del? (?:un )?cilindro\s+(?:de |con )radio\s+(?P<r>{_L})\s*(?:y|,)\s*(?:de )?altura\s+(?P<h>{_L})", _made("pi*{r}^2*{h}", "El volumen de un cilindro, π·r²·h")),
    (rf"volumen del? (?:un )?cono\s+(?:de |con )radio\s+(?P<r>{_L})\s*(?:y|,)\s*(?:de )?altura\s+(?P<h>{_L})", _made("pi*{r}^2*{h}/3", "El volumen de un cono, π·r²·h/3")),
    (rf"area lateral del? (?:un )?cilindro\s+(?:de |con )radio\s+(?P<r>{_L})\s*(?:y|,)\s*(?:de )?altura\s+(?P<h>{_L})", _made("2*pi*{r}*{h}", "El área lateral de un cilindro, 2π·r·h")),
    (rf"volumen del? (?:un )?cubo\s+(?:de |con )(?:lado|arista)\s+(?P<b>{_L})", _made("{b}^3", "El volumen de un cubo, el lado al cubo")),
    (rf"volumen del? (?:un |una )?(?:prisma|ortoedro|paralelepipedo|caja)\s+(?:de |con )(?:lados |aristas )?(?P<b>{_L})\s*(?:x|por|,)\s*(?P<c>{_L})\s*(?:x|por|,|y)\s*(?P<h>{_L})", _made("{b}*{c}*{h}", "El volumen, largo por ancho por alto")),
    (rf"volumen de (?:una )?piramide\s+(?:de |con )(?:area de la )?base\s+(?P<b>{_L})\s*(?:y|,)\s*(?:de )?altura\s+(?P<h>{_L})", _made("{b}*{h}/3", "El volumen de una pirámide: área de la base por altura entre 3")),
    (r"(?P<f>[^=<>]+=[^=<>]+?)\s*,?\s+(?:entre|en|con x entre|para x entre|en el intervalo)\s+[\[(]?\s*(?P<a>[^,\[\] ]+)(?:\s*,\s*|\s+(?:y|a)\s+)(?P<b>[^,\[\] ]+?)\s*[\])]?(?P<deg>\s*grados)?", _solve_between),
    (r"(?:el )?limite (?:de )?(?P<f>[^=]*(?<![a-z])n(?![a-z])[^=]*)", lambda g: _sequence_limit(g) if set(letters(body(g["f"]))) == {"n"} and not re.search(r"cuando|tiend|→|->", g["f"]) else []),
    (r"(?:el )?limite de (?:la )?sucesion\s+(?:de )?(?P<f>.+)", _sequence_limit),
    (rf"si\s+(?P<v>[a-z])\s*=\s*(?P<a>{_N})\s*,?\s*(?:cuanto (?:vale|es)|calcula|halla|cual es)\s+(?P<f>.+)", _value_at),
    (r"(?:la )?integral impropia\s+(?:de )?(?P<f>.+?)\s+(?:de|desde|entre)\s+(?P<a>\S+|menos infinito)\s+(?:a|hasta|y|e)\s+(?P<b>\S+|mas infinito)", _improper),
    (r"(?:halla |calcula )?(?:(?:la )?(?:composicion|funcion compuesta|compuesta)\s+(?:de )?)?(?:(?P<o1>[fg])\s*\(\s*(?P<i1>[fg])\s*\(\s*(?P<at>x|-?\d+(?:[./]\d+)?)\s*\)\s*\)|\(?\s*(?P<o2>[fg])\s*[∘°]\s*(?P<i2>[fg])\s*\)?(?:\s*\(\s*(?P<at2>x|-?\d+(?:[./]\d+)?)\s*\))?)\s*,?\s+(?:con|si|siendo|donde)\s+f\(x\)\s*=\s*(?P<f>[^=]+?)\s*(?:\s(?:y|e)\s|,)\s*g\(x\)\s*=\s*(?P<g>[^=]+)", _composed),
    (r"(?:composicion|componer|compuesta)\s+(?:de )?f(?:\(x\))?\s*=\s*(?P<f>[^=]+?)\s+(?:y|con|,)\s+g(?:\(x\))?\s*=\s*(?P<g>[^=]+)", lambda g: [Guess("simplificar", put_inside(a, b), why) for a, b, why in ((g["f"], g["g"], "f después de g: la x de f se cambia por g"), (g["g"], g["f"], "También, g después de f"))]),
    (r"(?:probabilidad de )?(?:sacar|obtener|que salga)\s+(?:un |una |el )?(?P<c>[1-6]|par|impar|cara|cruz|as)(?:\s+(?:al (?:lanzar|tirar)|en|con|lanzando|tirando)\s+(?:un |una )?(?:dado|moneda))?", _once),
    (r"(?P<n>dos|tres|cuatro|cinco|seis|\d)\s+dados\s+(?:que )?(?:suman|sumen|suma|sumar)\s+(?P<s>\d+)", lambda g: [Guess("probabilidad", {"calculo": "suma_dados", "dados": {"dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6}.get(plain(g["n"])) or int(g["n"]), "suma": int(g["s"])}, "La suma de varios dados")]),
    (rf"(?P<p>{_N})\s*(?:%|por ciento)(?:\s+(?:en|a) (?:fraccion|decimal))?", lambda g: [Guess("simplificar", f"{body(g['p'])}/100", "Un tanto por ciento es ese número entre 100")]),
    (rf"(?:el )?(?P<p>{_N})\s*(?:%|por ciento)\s+del?\s+(?P<a>{_N})\s*(?:%|por ciento)", _made("{p}*{a}/10000", "Un tanto por ciento de otro; en tanto por ciento, 100 veces esto")),
    (r"(?:los )?polos\s+(?:de |del? la funcion )?(?P<f>.+)", _poles),
    (r"(?:producto|productorio)\s+(?:de )?(?P<f>.+?)\s+(?:de|desde|con|para)\s+(?:(?P<v>[a-z])\s*(?:=|de)\s*)?(?P<a>\d+)\s+(?:a|hasta)\s+(?P<b>\d+)", _product),
    (r"(?P<f>[^=]*[a-z][^=]*?)\s+(?:factoriza(?:do|r)?|en factores)", lambda g: [Guess("factorizar", {"expr": body(g["f"]), "var": var(g["f"])}, "Una factorización")]),
    (rf"(?:la )?media ponderada\s+(?:de )?(?P<xs>{_LIST})\s*,?\s+(?:con|y)\s+(?P<how>pesos|frecuencias)\s+(?P<ws>{_LIST})", _weighted),
    (rf"(?:la )?(?:media|desviacion tipica|varianza|estadistica|mediana)\s+(?:de )?(?:los datos |los valores )?(?P<xs>{_LIST})\s*,?\s+(?:con|y)\s+(?P<how>pesos|frecuencias)\s+(?P<ws>{_LIST})", _weighted),
    (rf"(?:la )?covarianza\s+(?:de |entre )?(?:los puntos )?(?P<ps>{VEC}(?:\s*(?:,|;|y)?\s*{VEC})+)", _pairs("covarianza", "La covarianza de unos pares de datos")),
    (rf"(?:el )?(?:coeficiente de )?correlacion(?: lineal)?\s+(?:de |entre )?(?:los puntos )?(?P<ps>{VEC}(?:\s*(?:,|;|y)?\s*{VEC})+)", _pairs("r", "La correlación de unos pares de datos")),
    (rf"(?:la )?covarianza\s+(?:de |entre )?x\s*=\s*(?P<xs>[\[(]?{_LIST}[\])]?)\s*(?:,|;|y|e)?\s*y\s*=\s*(?P<ys>[\[(]?{_LIST}[\])]?)", _pairs("covarianza", "La covarianza de dos listas de datos")),
    (rf"(?:el )?(?:coeficiente de )?correlacion(?: lineal)?\s+(?:de |entre )?x\s*=\s*(?P<xs>[\[(]?{_LIST}[\])]?)\s*(?:,|;|y|e)?\s*y\s*=\s*(?P<ys>[\[(]?{_LIST}[\])]?)", _pairs("r", "La correlación de dos listas de datos")),
    (r"(?:el )?intervalo de confianza\s+(?:para la media|de la media|para la proporcion|de la proporcion)?\s*,?\s*(?:con |de |si )?(?P<data>.+)", _confidence),
    (r"(?:la )?(?:esperanza|varianza|media|valor esperado|desviacion tipica)\s+(?:de |al |del resultado de )?(?:lanzar |tirar )?(?:un |del )?dado(?: de (?P<c>\d+) caras)?", _die),
    (r"(?:demuestra|demostrar|prueba|probar)?\s*(?:por )?induccion\s*(?:que |para |de |:)?\s*(?P<f>[^=]+=[^=]+)", _induction),
    (r"(?:(?:la )?integral (?:de )?|integra )(?P<f>[^=]+?)\s+(?:por|con|usando|mediante) (?:el metodo de )?(?:partes|sustitucion|cambio de variable|fracciones simples|fracciones parciales)", _inside),
    (r"(?:aproxima |calcula |estima |halla )?(?:(?:el )?valor (?:aproximado )?de )?(?P<f>.+?)\s+(?:con|usando|mediante|por|por medio de) (?:la |el )?(?:diferencial(?:es)?|aproximacion lineal|linealizacion|recta tangente)", lambda g: [Guess("aproximar", {"expr": body(g["f"]), "con": "diferencial"}, "Una aproximación con la recta tangente en un punto cercano")] if not letters(body(g["f"])) else []),
    (r"(?:integra(?:l)?|resuelve)\s+(?:por (?:partes|sustitucion|cambio de variable|fracciones simples|fracciones parciales))\s*(?:de |:|la integral de )?\s*(?P<f>.+)", _inside),
    (r"(?:la )?derivada (?:logaritmica|por derivacion logaritmica)\s+(?:de )?(?P<f>.+)", lambda g: [Guess("derivar", {"expr": body(g["f"]), "var": "x"}, "La derivada, que se saca tomando logaritmos"), Guess("derivar", {"expr": f"ln({body(g['f'])})", "var": "x"}, "La derivada del logaritmo, f′/f")]),
    (rf"(?:la )?(?:ecuacion de la )?(?:circunferencia|esfera|superficie esferica)\s+(?:de |con )?centro\s+(?:en )?(?:el punto )?(?P<o>{VEC})\s*(?:y|,|con)?\s*(?:de )?radio\s*(?:=\s*)?(?P<r>[^ ]+)", _circle),
    (rf"(?:la )?(?:ecuacion de la )?(?:circunferencia|esfera|superficie esferica)\s+(?:de |con )?centro\s+(?:en )?(?:el punto )?(?P<o>{VEC})\s*(?:y |, )?(?:que )?(?:pasa|pasando) por\s+(?:el punto )?(?P<p>{VEC})", _circle),
    (rf"(?:la )?(?:ecuacion de la )?parabola\s+(?:de |con )?foco\s+(?:en )?(?P<o>{VEC})\s*(?:y|,)?\s*(?:de |con )?directriz\s*(?:la recta )?(?P<d>[^=]+=[^=]+)", _parabola),
)

__all__ = ["RULES"]
