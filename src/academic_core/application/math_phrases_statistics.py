# SPDX-License-Identifier: MIT
"""Las frases de estadística: resumir unos datos, la tabla de una variable, «valor crítico z para el 95 %», contrastes, densidades con una k por hallar y cadenas de Markov."""

from __future__ import annotations

import re

from academic_core.application.math_phrases_base import Guess, body, readable

_N = r"-?\d+(?:[.,]\d+)?(?:/\d+)?"
_DO = r"(?:(?:calcula|halla|determina|obten|cual es|cuanto vale|dime|encuentra)\s+)?(?:el |la |los |las )?"


def _numbers(t: str) -> list[object]:
    """«2, 4, 4», «2,5; 3,1», «2 4 5»: con punto y coma, la coma es la de los decimales."""
    t = t.strip(" .:")
    parts = t.split(";") if ";" in t else re.split(r",\s*|\s+", re.sub(r"\s+(?:y|e)\s+", ", ", t))
    out = []
    for p in (x.strip().replace(",", ".") for x in parts):
        if not re.fullmatch(r"-?\d+(?:\.\d+)?(?:/\d+)?", p):
            return []
        out.append(int(p) if re.fullmatch(r"-?\d+", p) else p)
    return out


# -- datos
_WHAT = (("coeficiente de variacion", "coeficiente"), ("media geometrica", "media geométrica"), ("media armonica", "media armónica"), ("cuasivarianza", "cuasivarianza"), ("varianza muestral", "cuasivarianza"),
         ("desviacion tipica muestral", "desviación típica (n − 1)"), ("cuasidesviacion", "desviación típica (n − 1)"), ("desviacion media", "desviación media"), ("desviacion absoluta media", "desviación media"), ("rango intercuartilico", "rango intercuartílico"), ("recorrido", "rango"), ("rango", "rango"))
_USUAL = (("mediana", "mediana"), ("desviacion", "desviación típica (n)"), ("varianza", "varianza (n)"), ("media", "media"), ("cuartiles", "q"))
_ONE = r"(?:coeficiente de variacion|mediana|media(?: aritmetica| geometrica| armonica)?|moda|cuasivarianza|varianza(?: muestral)?|desviacion(?: tipica| estandar| media| absoluta media)?(?: muestral)?|cuasidesviacion(?: tipica)?|cuartiles|rango(?: intercuartilico)?|recorrido)"


def _summary(g: dict) -> list[Guess]:
    from academic_core.application.math_catalog import plain

    data = _numbers(g["data"])
    what = plain(g["what"])
    if len(data) < 2:
        return []
    asked = re.findall(_ONE, what)
    first = next((row for words, row in _WHAT if words in what), "") if len(asked) == 1 else [next((row for words, row in (*_WHAT, *_USUAL) if words in a), a) for a in asked]
    if not first and not re.search(r"\s(?:y|e)\s|,", what):
        return []                                           # «media de …»: ya la lee otra regla
    return [Guess("estadistica", {"datos": data, **({"pide": first} if first else {})}, "Unos datos para resumir")]


# -- una variable dada por su tabla
def _table(g: dict) -> list[Guess]:
    x = _numbers(g["xs"])
    p = [body(v) for v in re.split(r"\s*;\s*|\s*,\s+|(?<=[\w)]),(?=[\w(])|\s+(?:y|e)\s+", g["ps"].strip(" .")) if v.strip()]
    if len(p) != len(x) and "," in g["ps"] and ";" not in g["ps"]:
        p = [v.strip() for v in g["ps"].strip(" .").split(",")]
    if len(x) < 2 or len(x) != len(p):
        return []
    event = re.search(r"P\s*\([^()]*\)", g.get("ask") or "")
    return [Guess("variable_aleatoria", {"valores": x, "probabilidades": p, **({"suceso": event[0]} if event else {})}, "Una variable dada por su tabla de probabilidades")]


# -- normal: el valor crítico
def _critical(g: dict) -> list[Guess]:
    from fractions import Fraction

    c = Fraction(g["c"].replace(",", ".")) / (100 if g.get("percent") or float(g["c"].replace(",", ".")) > 1 else 1)
    if not 0 < c < 1:
        return []
    return [Guess("variable_aleatoria", {"dist": "normal", "parametros": {"mu": 0, "sigma": 1}, "busca": f"P(|X|<z)={float(c):.10g}", "letra": "z"}, "El valor crítico: el que deja dentro esa probabilidad, repartiendo lo de fuera a los dos lados")]


def _named_law(g: dict) -> list[Guess]:
    """«P(X=3) con X binomial n=10 p=0.5», «P(X<1.5) con X normal N(0,1)»."""
    from academic_core.application.math_phrases import phrases

    law = re.sub(r"(?i)\bnormal\s+(?=n\s*\()", "", g["law"].strip(" ."))
    if m := re.fullmatch(r"(?i)n\s*\(([^()]*)\)", law):
        return phrases(f"{g['event']} si X ~ N({m[1]})")
    return phrases(f"{law} {g['event']}")


def _uniform(g: dict) -> list[Guess]:
    e = {"dist": "uniforme", "parametros": {"a": _numbers(g["a"])[0], "b": _numbers(g["b"])[0]}}
    if m := re.search(r"[pP]\s*\([^()]*\)", (g.get("before") or "") + " " + (g.get("after") or "")):
        e["suceso"] = re.sub(r"\s", "", m[0]).replace("p(", "P(").replace("x", "X")
    return [Guess("variable_aleatoria", e, "Una ley uniforme")]


# -- contrastes
def _test(g: dict) -> list[Guess]:
    from academic_core.application.math_catalog import plain

    t = plain(g["data"])
    got = {}
    for key, words in (("mu0", r"mu_?0|μ_?0|media (?:poblacional|supuesta|de h0)|h_?0\s*:?\s*(?:mu|μ)\s*="), ("s", r"\bs\b|desviacion(?: tipica)? muestral|cuasidesviacion"), ("sigma", r"sigma|σ|desviacion(?: tipica| estandar)?(?! muestral)(?: poblacional| conocida)?"),
                       ("media", r"media(?: muestral)?(?! poblacional| supuesta)|x̄|x barra"), ("n", r"\bn\b|muestra de(?: tamano)?|tamano(?: de (?:la )?muestra)?|tamano muestral")):
        if m := re.search(rf"(?:{words})\s*(?:=|:|de|es|igual a)?\s*({_N})", t):
            got[key] = m[1].replace(",", ".")
            t = t[:m.start()] + " " + t[m.end():]
    if not {"media", "mu0", "n"} <= set(got) or not {"s", "sigma"} & set(got):
        return []
    if m := re.search(r"(?:al|nivel(?: de significacion)?(?: del?)?|alfa\s*=|alpha\s*=|α\s*=)\s*(\d+(?:[.,]\d+)?)\s*(%?)", t):
        a = float(m[1].replace(",", "."))
        a = a / 100 if m[2] or a >= 1 else a
        got["alfa"] = f"{a if a < 0.5 else 1 - a:.10g}"
    side = "mayor" if re.search(r"mayor|superior|unilateral derech|cola derecha|h_?1\s*:?\s*(?:mu|μ)\s*>", t) else "menor" if re.search(r"menor|inferior|cola izquierda|h_?1\s*:?\s*(?:mu|μ)\s*<", t) else "distinta"
    return [Guess("contraste", {"tipo": "media", "n": int(float(got.pop("n"))), **got, "alternativa": side}, "Un contraste sobre una media" + (", con la desviación de la población: usa la normal" if "sigma" in got else ", con la desviación de la muestra: usa la t de Student"))]


def _chi2(g: dict) -> list[Guess]:
    rows = [_numbers(r) for r in re.findall(r"\[([^\[\]]+)\]", g["m"])]
    return [Guess("contraste", {"tipo": "independencia", "tabla": rows}, "Si dos cosas son independientes, con una tabla de recuentos")] if len(rows) > 1 and all(rows) and len({len(r) for r in rows}) == 1 else []


# -- densidades
def _density(g: dict) -> list[Guess]:
    f, ask = g["clean"](body(g["f"])), g.get("ask") or ""
    e: dict = {"densidad": [[f, g["a"].strip().replace("∞", "oo"), g["b"].strip().replace("∞", "oo")]]}
    if m := re.search(r"P\s*\([^()]*\)", ask):
        e |= {"calculo": "probabilidad", "suceso": m[0]}
    elif re.search(r"funcion de distribucion", ask.lower().replace("ó", "o")):
        e |= {"calculo": "F"}
    return [Guess("variable_aleatoria", e, "Una variable dada por su función de densidad")]


# -- Markov
def _chain(g: dict) -> list[Guess]:
    rows = [_numbers(r) for r in re.findall(r"\[([^\[\]]+)\]", g["m"])]
    if len(rows) < 2 or any(len(r) != len(rows) for r in rows):
        return []
    e: dict = {"P": rows}
    if m := re.search(r"(?:tras|despues de|a los|en|al cabo de)\s+(\d+)\s+(?:pasos|etapas|transiciones|dias|meses|anos)", g["all"].lower()):
        e["pasos"] = int(m[1])
    return [Guess("markov", e, "Una cadena de Markov" + (", empezando en el primer estado" if "pasos" in e else ""))]


_MATRIX = r"\[\s*\[.*\]\s*\]"
_RULES = [(re.compile(p), b) for p, b in (
    (rf"{_DO}(?P<what>{_ONE}(?:(?:\s*,\s*|\s+(?:y|e)\s+)(?:el |la |los |las )?{_ONE})*)\s+(?:de |para )?(?:los (?:siguientes )?(?:datos|numeros|valores)|la muestra|la lista|:)?\s*:?\s*(?P<data>{_N}(?:[\s,;]+(?:(?:y|e)\s+)?{_N})+)", _summary),
    (rf"(?:.*?\b)?(?:x|variable(?: aleatoria)?(?: discreta)?|valores)\s*(?:toma|con|que toma|=|:)?\s*(?:los )?(?:valores)?\s*:?\s*(?P<xs>{_N}(?:[\s,;]+(?:(?:y|e)\s+)?{_N})+)\s*,?\s*(?:y |con )(?:sus )?(?:probabilidades|p)\s*(?:respectivas|=|:)?\s*:?\s*(?P<ps>[^.?¿]+(?:\.\d[^.?¿]*)*?)(?:\s*[.;,:]\s*¿?(?P<ask>(?:calcula|halla|determina|cuanto|di|cual).*))?", _table),
    (r"(?:(?:cual es|halla|calcula)\s+)?(?:el )?(?:valor(?:es)? critico(?:s)?\s*(?:de )?(?:la )?(?:z|normal)?|z(?:_?\(?(?:α|alfa|alpha)/2\)?| critico)?)\s*(?:de|para|al|del|con)?\s*(?:el |un |una )?(?:nivel de )?(?:confianza )?(?:de |del |al )?(?P<c>\d+(?:[.,]\d+)?)\s*(?P<percent>%)?(?:\s+de confianza)?", _critical),
    (r"(?:calcula |halla )?(?P<event>p\s*\([^()]*\))\s*(?:con|si|cuando|siendo|para)\s+(?:x\s+)?(?:es |sigue |una |un |la |ley |distribucion |de )*(?P<law>(?:binomial|poisson|normal|geometrica|exponencial|uniforme).*)", _named_law),
    (rf"(?P<before>.*)\b(?:uniforme|u)\s*(?:continua )?(?:en|entre|de)?\s*(?:el intervalo )?[\[(]\s*(?P<a>{_N})\s*[,;]\s*(?P<b>{_N})\s*[\])](?P<after>[^=]*)", _uniform),
    (r"(?:.*\b)?contraste\s*(?:de hipotesis)?\s*(?:para |sobre |de )?(?:la )?(?::|,)?\s*(?P<data>.*media.*)", _test),
    (rf"(?:.*\b)?(?:chi[- ]?cuadrado|chi2|χ²|test de independencia|contraste de independencia)\s*(?:de independencia)?\s*(?:de |con |para )?(?:la )?(?:tabla )?:?\s*(?P<m>{_MATRIX})", _chi2),
    (rf"(?P<all>(?:.*\b)?(?:cadena de markov|matriz de transicion|distribucion estacionaria|estado estacionario|markov)\b.*?(?P<m>{_MATRIX}).*)", _chain),
    (r"(?:(?:sea )?(?:la )?(?:funcion de )?densidad\s*:?\s*(?:de )?)(?P<f>(?:f\s*\(\s*x\s*\)\s*=)?\s*[^=\[]+?)\s+(?:en|para x en|entre|si x esta en)\s+(?:el intervalo )?[\[(]\s*(?P<a>[^,;\]]+)\s*[,;]\s*(?P<b>[^\])]+)[\])]\s*[.,;:]?\s*(?P<ask>.*)", _density),
    (r"(?:sea\s+)?(?P<f>f\s*\(\s*x\s*\)\s*=\s*[^=\[]+?)\s+(?:en|para x en|si x esta en)\s+(?:el intervalo )?[\[(]\s*(?P<a>[^,;\]]+)\s*[,;]\s*(?P<b>[^\])]+)[\])]\s*,?\s*(?:es|sea)\s+(?:una\s+)?(?:funcion de\s+)?densidad\s*[.,;:]?\s*(?P<ask>.*)", _density),
    (r"(?:halla|calcula|determina)\s+(?:el valor de\s+)?[a-z]\s+para que\s+(?P<f>f\s*\(\s*x\s*\)\s*=\s*[^=\[]+?)\s+sea\s+(?:una\s+)?(?:funcion de\s+)?densidad\s+en\s+(?:el intervalo )?[\[(]\s*(?P<a>[^,;\]]+)\s*[,;]\s*(?P<b>[^\])]+)[\])](?P<ask>.*)", _density),
)]


def statistics(raw: str, clean) -> list[Guess]:
    from academic_core.application.math_catalog import plain

    t = re.sub(r"\s+", " ", raw).strip(" ¿?¡!.\t")
    low = plain(t)
    if len(low) != len(t) or len(t) > 600:
        return []
    t = re.sub(r"\[((?:[^\[\];]+;)+[^\[\];]+)\]", lambda m: "[" + ", ".join(f"[{r.strip()}]" for r in m[1].split(";")) + "]" if all(len(_numbers(r)) > 1 for r in m[1].split(";")) else m[0], t)      # [a b; c d]
    low = plain(t)
    for pattern, build in _RULES:
        if m := pattern.fullmatch(low):
            pieces = {k: t[m.start(k):m.end(k)].strip() for k, v in m.groupdict().items() if v is not None}
            if found := [x for x in build(pieces | {"clean": clean}) if readable(x.entry)]:
                return found
    return []


__all__ = ["statistics"]
