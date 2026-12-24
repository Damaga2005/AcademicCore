# SPDX-License-Identifier: MIT
"""Las frases de probabilidad, métodos numéricos y cuentas: «P(X > 70) con X normal de media 65 y desviación 5», «Newton de x³ − x − 2 desde 1,5», «180 grados en radianes»."""

from __future__ import annotations

import re
from decimal import Decimal

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import VEC, Guess, body, number, var, vector

_N = r"[-+]?\d+(?:[.,]\d+)?(?:/\d+)?"
_COUNT = {"un": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10}


def _value(text: str) -> object:
    t = text.strip().replace(",", ".")
    return number(t) if number(t) is not None else t


def _count(text: str) -> int | None:
    return _COUNT.get(plain(text), number(text))


def _event(g: dict) -> str:
    return re.sub(rf"(?<![A-Za-z]){re.escape(g.get('v') or 'X')}(?![A-Za-z])", "X", re.sub(r"\s", "", g["event"]).replace(",", "."))


def _law(law: str, why: str, *names: str):
    def build(g: dict) -> list[Guess]:
        pars = {n: _value(g[k]) for n, k in zip(names, ("p1", "p2"), strict=False)}
        if g.get("isvar") and "sigma" in pars:
            pars["sigma"] = f"sqrt({pars['sigma']})"
        return [Guess("variable_aleatoria", {"dist": law, "parametros": pars, "suceso": f"P({_event(g)})"}, why)]
    return build


def _standard(g: dict) -> list[Guess]:
    return [Guess("variable_aleatoria", {"dist": "normal", "parametros": {"mu": 0, "sigma": 1}, "suceso": f"P({_event({**g, 'v': g['event'][re.search('[zZ]', g['event']).start()]})})"}, "Una probabilidad de la normal de media 0 y desviación 1")]


def _tosses(g: dict) -> list[Guess]:
    k, n = _count(g["k"]), _count(g["n"])
    if k is None or n is None:
        return []
    p = "1/2" if g["what"].startswith(("cara", "cruz", "cruce")) else "1/6"
    return [Guess("probabilidad", {"calculo": "binomial", "n": n, "p": p, "k": k}, "Aciertos en varias tiradas: una binomial" + (", con la moneda equilibrada" if p == "1/2" else ", con un dado equilibrado"))]


def _choose(g: dict) -> list[Guess]:
    kind = {"c": "combinaciones", "v": "variaciones"}[g["w"].lower()]
    return [Guess("probabilidad", {"calculo": "combinatoria", "tipo": kind, "n": int(g["n"]), "k": int(g["k"])}, "Un recuento: " + kind)]


def _zero(g: dict) -> str:
    """f(x) = g(x) → f − g."""
    f = body(g["f"])
    left, eq, right = f.partition("=")
    return left.strip() if not eq or right.strip() == "0" else f"{left.strip()}-({right.strip()})"


def _newton(g: dict) -> list[Guess]:
    return [Guess("metodo_numerico", {"metodo": "newton", "expr": _zero(g), "x0": _value(g["a"])}, "El método de Newton y Raphson")]


def _bisection(g: dict) -> list[Guess]:
    return [Guess("metodo_numerico", {"metodo": "biseccion", "expr": _zero(g), "a": _value(g["a"]), "b": _value(g["b"])}, "El método de bisección")]


def _secant(g: dict) -> list[Guess]:
    return [Guess("numericos", {"calculo": "secante", "expr": _zero(g), "x0": _value(g["a"]), "x1": _value(g["b"])}, "El método de la secante")]


def _rule(g: dict) -> list[Guess]:
    which = "simpson" if "simpson" in plain(g["w"]) else "trapecios"
    return [Guess("metodo_numerico", {"metodo": which, "expr": body(g["f"]), "a": g["a"], "b": g["b"], "n": int(g["n"])}, "Una integral aproximada" + (" con la regla de Simpson" if which == "simpson" else " con la regla del trapecio"))]


def _interpolate(g: dict) -> list[Guess]:
    ps = [vector(p) for p in re.findall(VEC, g["ps"])]
    return [Guess("metodo_numerico", {"metodo": "interpolacion", "puntos": ps}, "El polinomio que pasa por unos puntos")] if len(ps) > 1 and all(len(p) == 2 for p in ps) else []


def _three(g: dict) -> list[Guess]:
    return [Guess("porcentajes", {"calculo": "regla_tres", "a": _value(g["a"]), "b": _value(g["b"]), "c": _value(g["c"])}, "Una regla de tres directa")]


def _isolate(g: dict) -> list[Guess]:
    return [Guess("resolver", {"ecuacion": g["f"], "var": g["v"]}, f"Despejar {g['v']}")]


def _first_numbers(g: dict) -> list[Guess]:
    what = {"par": "2*k", "imp": "2*k-1", "cua": "k^2", "cub": "k^3"}.get(plain(g.get("what") or "")[:3], "k")
    end = g["n"] if g["n"] == "n" else number(g["n"])
    return [Guess("serie", {"calculo": "suma_finita", "termino": what, "desde": 1, "hasta": end, "var": "k"}, "Una suma con un número de términos")]


def _geometric(g: dict) -> list[Guess]:
    return [Guess("serie", {"calculo": "suma", "termino": f"({g.get('a') or 1})*({g['r']})^n", "n0": 0}, "Una serie geométrica, desde n = 0")]


def _complex_equation(g: dict) -> list[Guess]:
    f = body(g["f"])
    return [Guess("complejo", {"calculo": "ecuacion", "ecuacion": f if "=" in f else f"{f} = 0"}, "Todas las soluciones, también las complejas")]


def _taylor(g: dict) -> list[Guess]:
    f = body(g["f"])
    return [Guess("taylor", {"expr": f, "var": var(f), "centro": "0", "orden": 5}, "El desarrollo en serie alrededor de 0, hasta orden 5")]


def _remainder(g: dict) -> list[Guess]:
    return [Guess("polinomios", {"calculo": "dividir", "p": body(g["f"]), "q": body(g["g"])}, "El resto de dividir dos polinomios")]


def _dice(g: dict) -> list[Guess]:
    n = _count(g["n"])
    return [Guess("probabilidad", {"calculo": "suma_dados", "dados": n, "suma": int(g["s"])}, "La suma de varios dados")] if n else []


def _taken(g: dict) -> list[Guess]:
    kind = plain(g["w"]) + ("_rep" if g.get("rep") else "")
    return [Guess("probabilidad", {"calculo": "combinatoria", "tipo": kind, "n": int(g["n"]), "k": int(g["k"])}, "Un recuento: " + plain(g["w"]) + (" con repetición" if g.get("rep") else ""))]


def _interest(g: dict) -> list[Guess]:
    r = str(Decimal(g["r"].replace(",", ".")) / 100)
    mode = "simple" if g["w"].lower() == "simple" else "compuesto"
    return [Guess("finanzas", {"calculo": "interes", "C0": _value(g["c"]), "r": r, "t": _value(g["t"]), "modo": mode}, f"Interés {mode}, anual")]


def _made(template: str, why: str):
    return lambda g: [Guess("simplificar", template.format(**{k: body(v) for k, v in g.items()}), why)]


def _nth(g: dict) -> list[Guess]:
    f = body(g["f"])
    return [Guess("derivar", {"expr": f, "var": var(f), "orden": "n"}, "La derivada de orden n, como fórmula")]


def _law_first(g: dict) -> list[Guess]:
    """«X ~ N(0, 1), P(X > 1)»: como si la probabilidad fuera delante."""
    from academic_core.application.math_phrases import phrases

    return phrases(f"{g['pr']} con {g['law']}")


_P = r"p\s*\((?P<event>[^()]*[a-z][^()]*)\)"
_CON = r"\s*,?\s*(?:con|si|donde|para|siendo|y|,)?\s*(?:una variable )?(?P<v>[a-z])\s*(?:es |sigue |~ ?|∼ ?)?(?:una |un )?(?:ley |distribucion |variable )?"
_LAWS = (
    (r"normal\s+(?:de |con )?media\s+(?P<p1>N)\s+(?:y |, ?)(?:desviacion(?: tipica| estandar)?|sigma)\s+(?P<p2>N)(?P<isvar>x{0})", _law("normal", "Una probabilidad de una normal", "mu", "sigma")),
    (r"normal\s+(?:de |con )?media\s+(?P<p1>N)\s+(?:y |, ?)(?P<isvar>varianza)\s+(?P<p2>N)", _law("normal", "Una probabilidad de una normal; la desviación típica es la raíz de la varianza", "mu", "sigma")),
    (r"(?:de )?poisson\s+(?:de |con )?(?:media|parametro|lambda|tasa)\s*(?:=|de)?\s*(?P<p1>N)", _law("poisson", "Una probabilidad de una Poisson", "lambda")),
    (r"exponencial\s+(?:de |con )?(?:parametro|lambda|tasa)\s*(?:=|de)?\s*(?P<p1>N)", _law("exponencial", "Una probabilidad de una exponencial", "lambda")),
    (r"uniforme\s+(?:entre|en|de)\s+\[?(?P<p1>N)\s*(?:y|a|,)\s*(?P<p2>N)\]?", _law("uniforme", "Una probabilidad de una uniforme", "a", "b")),
)
_TOSS = r"(?P<k>\w+)\s+(?P<what>caras?|cruz|cruces|seises|unos|cincos|cuatros|treses|doses)\s+(?:en|al lanzar|lanzando|tirando)\s+(?P<n>\w+)\s+(?:lanzamientos?|tiradas?|monedas?|dados?|veces)(?: de (?:una moneda|un dado))?"
_FROM = r"\s*,?\s+(?:desde|en|con|empezando en|a partir de|partiendo de)\s+(?:[a-z]_?0?\s*=\s*)?(?P<a>N)"
_IN = r"\s*,?\s+(?:en|entre|de|desde)\s+\[?\s*(?P<a>N)\s*(?:,|y|a|hasta)\s*(?P<b>N)\s*\]?"
RULES = tuple((p.replace("N)", f"{_N})"), b) for p, b in (
    *((_P + _CON + law, build) for law, build in _LAWS),
    (r"(?:si |sea )?(?P<law>[a-z]\s*(?:~|∼|sigue|es)\s*.+?)\s*[,;:.]?\s*(?:calcula |halla |entonces )?(?P<pr>p\s*\([^()]*[<>=][^()]*\))", _law_first),
    (r"(?:derivada (?:n|enesima|n-?esima|de orden n)|n-?esima derivada)\s+(?:de |del )?(?P<f>.+)", _nth),
    (r"p\s*\((?P<event>[^()a-y]*z[^()a-y]*)\)", _standard),
    (rf"(?:probabilidad de )?(?:sacar |obtener |que salgan )?(?:exactamente )?{_TOSS}", _tosses),
    (r"(?P<w>[cv])\s*\(\s*(?P<n>\d+)\s*,\s*(?P<k>\d+)\s*\)", _choose),
    (rf"(?:metodo de )?newton(?:[- ](?:y )?raphson)?\s*(?:de |para |a |en )?(?P<f>.+?){_FROM}", _newton),
    (rf"(?:metodo de (?:la )?)?biseccion\s*(?:de |para |a )?(?P<f>.+?){_IN}", _bisection),
    (rf"(?:metodo de la )?secante\s*(?:de |para |a )?(?P<f>.+?){_IN}", _secant),
    (rf"(?:aproxima )?(?:por |con )?(?:la )?(?:regla (?:del? )?|metodo (?:del? )?)?(?P<w>trapecios?|simpson)\s*(?:de |para |a )?(?:la integral de )?(?P<f>.+?){_IN.replace('N)', '[^ ,]+)')}\s*,?\s*(?:con|y|en)?\s*(?:n\s*=\s*)?(?P<n>\d+)\s*(?:intervalos|subintervalos|tramos|partes|trapecios)?", _rule),
    (rf"(?:interpola(?:r|cion)?|polinomio (?:interpolador |de interpolacion |de lagrange )?(?:que pasa )?|interpolacion de lagrange)\s*(?:de |del? |por |en |para )*(?:los puntos )?:?\s*(?P<ps>{VEC}(?:\s*(?:,|;|y)?\s*{VEC})+)", _interpolate),
    (r"(?:regla de tres:?\s*)?(?:si )?(?P<a>N)\s+(?:es a|son|cuestan|equivalen? a|corresponden? a)\s+(?P<b>N)\s*,?\s*(?:como\s+|y\s+|entonces\s+)?(?P<c>N)\s+(?:es a|son|cuestan|equivalen? a|corresponden? a)\s*(?:x|\?|cuanto|cuantos)?", _three),
    (r"(?:despeja(?:r)?|aisla(?:r)?)\s+(?:la )?(?P<v>[a-z])\s+(?:de|en)\s+(?:la (?:ecuacion|formula) )?(?P<f>[^=]+=[^=]+)", _isolate),
    (r"suma\s+(?:de )?(?:los |las )?(?:primeros |primeras )?(?P<n>n|\d+)\s+(?:primeros |primeras )?(?:numeros |enteros )?(?P<what>pares|impares|naturales|enteros|cuadrados|cubos|numeros)(?: pares| impares| naturales)?", _first_numbers),
    (r"suma\s+(?:de )?(?:los |las )?(?:primeros |primeras )?(?P<n>n|\d+)\s+(?:primeros |primeras )?(?:numeros )(?P<what>pares|impares|naturales|enteros|cuadrados)?", _first_numbers),
    (r"(?:suma de (?:la |una )?)?(?:serie|progresion) geometrica\s+(?:infinita )?(?:de |con )?(?:primer termino (?P<a>[^ ]+) y )?razon\s+(?P<r>[^ ]+)", _geometric),
    (r"(?:resuelve |raices (?:complejas )?de |soluciones (?:complejas )?de )?(?P<f>(?=[^a-y]*z)[^a-y<>]+=[^a-y<>]+)", _complex_equation),
    (r"(?:raices|soluciones) complejas\s+(?:de |del )?(?:la ecuacion |el polinomio |polinomio )?(?P<f>[^<>]+)", _complex_equation),
    (r"(?:resuelve |soluciones de |raices de )?(?P<f>[^<>]+?)\s+en (?:los (?:numeros )?complejos|c|ℂ)", _complex_equation),
    (r"(?:desarrollo en serie|desarrolla en serie|serie de potencias|desarrollo)\s+(?:de potencias )?(?:de |del )?(?P<f>[^=]+)", _taylor),
    (r"resto\s+(?:de |al |de la division de )?(?:dividir )?(?P<f>[^ ].*[a-z].*?)\s+(?:entre|por)\s+(?P<g>.+)", _remainder),
    (r"(?:probabilidad de )?(?:sacar |obtener |que salga |que sumen )?(?:una )?(?:suma |sumar )?(?:de )?(?P<s>\d+)\s+(?:al lanzar|con|al tirar|lanzando|tirando)\s+(?P<n>\w+)\s+dados?", _dice),
    (r"(?P<w>combinaciones|variaciones)\s+(?P<rep>con repeticion\s+)?de\s+(?P<n>\d+)\s+(?:elementos\s+)?(?:tomad[oa]s\s+)?(?:de\s+(?P<k>\d+)\s+en\s+\d+|en grupos de\s+\d+)", _taken),
    (r"interes\s+(?P<w>compuesto|simple)\s+(?:de |para |con )?(?P<c>N)\s*(?:€|euros)?\s+al\s+(?P<r>N)\s*(?:%|por ciento)\s*(?:anual\s+)?(?:durante|en|a)\s+(?P<t>N)\s+a[nñ]os?", _interest),
    (r"(?P<a>\d+/\d+)\s+(?:de|del)\s+(?P<b>N)", _made("({a})*({b})", "La fracción de una cantidad")),
    (r"(?:convierte |pasa )?(?P<f>N)\s*(?:grados|º)\s+(?:a|en)\s+radianes", _made("({f})*pi/180", "Grados en radianes")),
    (r"(?:convierte |pasa )?(?P<f>[^=]*(?:pi|\d)[^=]*?)\s*(?:radianes|rad)?\s+(?:a|en)\s+grados", _made("({f})*180/pi", "Radianes en grados")),
))

__all__ = ["RULES"]
