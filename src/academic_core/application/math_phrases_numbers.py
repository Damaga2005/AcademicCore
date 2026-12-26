# SPDX-License-Identifier: MIT
"""Las frases de probabilidad, métodos numéricos y cuentas: «P(X > 70) con X normal de media 65 y desviación 5», «Newton de x³ − x − 2 desde 1,5», «180 grados en radianes»."""

from __future__ import annotations

import re
from decimal import Decimal

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import VEC, Guess, body, counter, letters, number, readable, var, vector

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


def _exp_mean(g: dict) -> list[Guess]:
    return _law("exponencial", "Una probabilidad de una exponencial; λ es 1 entre la media", "lambda")(g | {"p1": f"1/({g['p1']})"})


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
    if (more := plain(g.get("more") or "")) in ("pares", "impares"):
        if what != "k":                                      # «cuadrados pares»: no son ni unos ni otros
            return []
        what = "2*k" if more == "pares" else "2*k-1"
    end = g["n"] if g["n"] == "n" else number(g["n"])
    return [Guess("serie", {"calculo": "suma_finita", "termino": what, "desde": 1, "hasta": end, "var": "k"}, "Una suma con un número de términos")]


def _geometric(g: dict) -> list[Guess]:
    return [Guess("serie", {"calculo": "suma", "termino": f"({g.get('a') or 1})*({g['r']})^n", "n0": 0}, "Una serie geométrica, desde n = 0")]


def _complex_equation(g: dict) -> list[Guess]:
    f = body(g["f"])
    if re.search(r"\^\s*(?:\([^()]*z|-?\d*\s*\*?\s*z)", f) and not re.search(r"(?<![a-z])i(?![a-z])", f):      # 2^(z+1) = 16: una ecuación con números reales y la letra z
        return [Guess("resolver", f if "=" in f else f"{f} = 0", "Una ecuación")]
    return [Guess("complejo", {"calculo": "ecuacion", "ecuacion": f if "=" in f else f"{f} = 0"}, "Todas las soluciones, también las complejas")]


def _taylor(g: dict) -> list[Guess]:
    f, n = body(g["f"]), int(g.get("n") or 5)
    return [Guess("taylor", {"expr": f, "var": var(f), "centro": g.get("c") or "0", "orden": n}, f"El desarrollo en serie alrededor de {g.get('c') or 0}, hasta orden {n}")] if n <= 20 else []


def whole_division(g: dict) -> list[Guess]:
    return [Guess("modular", {"calculo": "division", "a": int(g["a"]), "b": int(g["b"])}, "Cociente y resto de dividir dos números enteros")]


def _vieta(g: dict) -> list[Guess]:
    f = body(g["f"])
    left, _, right = f.partition("=")
    return [Guess("polinomios", {"calculo": "raices_coeficientes", "p": f"({left})-({right})" if right.strip() not in ("", "0") else left.strip()}, "La suma y el producto de las raíces, sin calcularlas")]


def power_remainder(base: int, exponent: int, by: int) -> list[Guess]:
    return [Guess("modular", {"calculo": "potencia", "a": base, "e": exponent, "n": by}, "El resto de una potencia")]


def _remainder(g: dict) -> list[Guess]:
    if re.fullmatch(r"-?\d+", a := re.sub(r"^\s*(?:de |al )?(?:dividir )?", "", g["f"]).strip()) and re.fullmatch(r"-?\d+", g["g"].strip(" .?")):      # dos números: división entera, no de polinomios
        return whole_division({"a": a, "b": g["g"].strip(" .?")})
    if (m := re.fullmatch(r"\(?(\d+)\)? ?\^ ?\(?(\d+)\)?", a)) and re.fullmatch(r"[1-9]\d*", b := g["g"].strip(" .?")):                    # «resto de 7^2023 entre 10»
        return power_remainder(int(m[1]), int(m[2]), int(b))
    return [Guess("polinomios", {"calculo": "dividir", "p": body(g["f"]), "q": body(g["g"])}, "El resto de dividir dos polinomios")]


def _smooth(g: dict) -> list[Guess]:
    f = body(g["f"])
    if len(letters(f)) > 1:
        return []
    if g.get("a"):
        return [Guess("diferenciabilidad", {"calculo": "en_punto", "expr": f, "var": var(f), "en": g["a"]}, "Si es continua y derivable en ese punto")]
    return [Guess("diferenciabilidad", {"calculo": "global", "expr": f, "var": var(f)}, "Dónde es continua y derivable una función")]


def _dice(g: dict) -> list[Guess]:
    n = _count(g["n"])
    return [Guess("probabilidad", {"calculo": "suma_dados", "dados": n, "suma": int(g["s"])}, "La suma de varios dados")] if n else []


def _taken(g: dict) -> list[Guess]:
    kind = plain(g["w"]) + ("_rep" if g.get("rep") else "")
    return [Guess("probabilidad", {"calculo": "combinatoria", "tipo": kind, "n": int(g["n"]), "k": int(g.get("k") or g["k2"])}, "Un recuento: " + plain(g["w"]) + (" con repetición" if g.get("rep") else ""))]


def _interest(g: dict) -> list[Guess]:
    if "/" in g["r"]:                                       # «al 4/57 %» no es un tipo de interés
        return []
    r = str(Decimal(g["r"].replace(",", ".")) / 100)
    mode = "simple" if g["w"].lower() == "simple" else "compuesto"
    return [Guess("finanzas", {"calculo": "interes", "C0": _value(g["c"]), "r": r, "t": _value(g["t"]), "modo": mode}, f"Interés {mode}, anual")]


def _theorem(which: str, why: str):
    return lambda g: [Guess("teorema", {"teorema": which, "expr": body(g["f"]), "a": g["a"], "b": g["b"]}, why)]


def _taylor_error(g: dict) -> list[Guess]:
    f = body(g["f"])
    return [Guess("taylor", {"expr": f, "var": var(f), "centro": g.get("c") or "0", "orden": int(g["n"]), "x0": g["a"]}, "El error de un polinomio de Taylor, acotado con el resto de Lagrange")]


def _sum(g: dict) -> list[Guess]:
    f = body(g["f"])
    end = "oo" if plain(g["b"]) in ("infinito", "infinity", "oo", "∞", "inf") else g["b"]
    k = counter(f, end)
    if end == "oo" and re.search(r"!|/", f) and len(rest := [v for v in letters(f) if v != k]) == 1 and re.search(rf"{rest[0]}\s*\^\(?[^()]*{k}", f):
        return [Guess("serie", {"calculo": "suma_potencias", "termino": f, "var": k, "x": rest[0], "n0": number(g["a"]) or 0}, "La suma de una serie de potencias")]
    if end == "oo":
        return [Guess("serie", {"calculo": "suma", "termino": f, "n0": number(g["a"]) or 0} | ({"var": k} if k != "n" else {}), "La suma de una serie")]
    return [Guess("serie", {"calculo": "suma_finita", "termino": f, "desde": number(g["a"]) if number(g["a"]) is not None else g["a"], "hasta": number(end) if number(end) is not None else end, "var": k}, "Una suma con un número de términos")]


def _telescoping(g: dict) -> list[Guess]:
    return [Guess("serie", {"calculo": "suma", "termino": body(g["f"]), "n0": 1}, "La suma de una serie, desde n = 1")]


def _power_series(g: dict) -> list[Guess]:
    f = body(g["f"])
    return [Guess("serie", {"calculo": "suma_potencias", "termino": f, "var": "n", "x": "x", "n0": 1}, "La suma de una serie de potencias, desde n = 1")] if re.search(r"x\s*\^", f) and "n" in f else []


def _sides(g: dict) -> list[Guess]:
    return [Guess("triangulo", {k: _value(g[k]) for k in "abc"}, "Un triángulo por sus tres lados")]


def _mean(g: dict) -> list[Guess]:
    """El valor medio o eficaz; de un seno o un coseno sin intervalo, en un periodo."""
    f = body(g["f"])
    if not all(readable(x) for x in (f, g.get("a") or "0", g.get("b") or "1")):
        return []
    v = "t" if "t" in letters(f) else var(f)
    kind, name = ("valor_medio", "El valor medio de una función") if g["w"] == "medio" else ("valor_eficaz", "El valor eficaz de una función")
    if g.get("a"):
        return [Guess("aplicacion_integral", {"tipo": kind, "f": f, "a": g["a"], "b": g["b"], "var": v}, name)]
    waves = re.findall(rf"(?:sen|sin|cos)\s*\(\s*([^()]*?)\*?·?{v}\s*(?:[+-][^()]*)?\)", f)
    if len(waves) != 1:
        return []
    speed = waves[0].strip(" *·")
    return [Guess("aplicacion_integral", {"tipo": kind, "f": f, "a": "0", "b": f"2*pi/({speed})" if speed else "2*pi", "var": v}, f"{name}, en un periodo")]


def _divisors(g: dict) -> list[Guess]:
    return [Guess("modular", {"calculo": "divisores", "n": int(g["n"])}, "Los divisores de un número")]


def _primes(g: dict) -> list[Guess]:
    return [Guess("modular", {"calculo": "primos", "n": int(g["n"])}, "Los números primos hasta uno dado")]


def _conditional(g: dict) -> list[Guess]:
    """P(A|B) con los datos que se den: P(A), P(B), P(A∩B), P(B|A)."""
    g = g | {"data": re.sub(r"\b([AB])\s*(?:\^\s*\{?[cC]\}?|ᶜ|'|′)", r"no \1", g["data"], flags=re.IGNORECASE)}      # Aᶜ, A′: el contrario
    data = {re.sub(r"\s", "", re.sub(r"\b(?:no|not)\s*|¬", "NO", m[1])).replace("^", "∩").replace("n", "∩").upper().replace("∩O", "NO").replace("NONO", "NO"): _value(m[2]) for m in re.finditer(r"p\s*\(([^()]*)\)\s*=\s*([-+\d.,/]*\d)", plain(g["data"]))}
    left = re.sub(r"p\s*\([^()]*\)\s*=\s*[-+\d.,/]*\d|\by\b|[,;\s]", "", plain(g["data"]))
    return [Guess("probabilidad", {"calculo": "condicionada", "datos": data}, "Las probabilidades de dos sucesos")] if data and not left else []


_ROOTS = r"(?:(?:una|dos|ninguna|alguna|un|sus) )?(?:sola |unica |unicas )?(?:solucion(?:es)?|raiz|raices)(?:\s+(?:doble|unica|real(?:es)?|distintas|reales distintas|diferentes|iguales|reales e iguales))*"


def _double_root(g: dict) -> list[Guess]:
    f, m = body(g["f"]), g["m"]
    f = f if "=" in f else f"{f} = 0"
    rest = [v for v in letters(f) if v != m]
    return [Guess("polinomios", {"calculo": "discriminante", "ecuacion": f, "var": rest[0], "letra": m}, "Qué valores de una letra dan una solución doble, dos o ninguna")] if len(rest) == 1 and m in letters(f) and re.search(rf"{rest[0]}\s*(?:\^\s*2|²)", f) else []


_WHERE = r"(?:si|para|cuando|if|,|;|en)"


def pieces(text: str) -> list[list[str]]:
    """«x+1 si x<1, x^2 si x>=1» → [["x+1", "x<1"], ["x^2", "x>=1"]]."""
    t = re.sub(r"^[{\[(]\s*(?=.*[}\])]$)|(?<=.)[}\]]$", "", text.strip())
    out = []
    for part in re.split(r"\s*[,;]\s*(?:y\s+)?(?=[^,;]*\s(?:si|para|cuando|en otro caso|en el resto|if)\s?)|\s+y\s+(?=[^,;]*\s(?:si|para|cuando|en otro caso|en el resto|if)\s?)", t):
        if m := re.fullmatch(r"(.+?)\s*,?\s+(?:si|para|cuando|if)\s+(.+)", part):
            out.append([m[1].strip(), m[2].strip()])
        elif m := re.fullmatch(r"(.+?)\s*,?\s+(?:en otro caso|en el resto|otherwise)", part):
            out.append([m[1].strip(), "resto"])
        else:
            return []
    return out if len(out) > 1 and all(re.search(r"[<>=≠]|^resto$", c) for _f, c in out) else []


def _by_pieces(g: dict) -> list[Guess]:
    f, asks = g["f"], ""
    if m := re.match(r"\s*(?:las? |los? )?(?:raiz|raices|ceros?|puntos? de corte con el eje x)\s+de\s+(?:la funcion\s+)?", plain(f)):
        g, f = g | {"what": "raices"}, f[m.end():]
    if m := re.match(r"\s*(?:(?:calcula|halla|determina|estudia|di|obten)\s+)?(?:el |las? |los )?(?P<w>dominio|asintotas?|continuidad|derivabilidad)(?: y (?:(?:el |las? )?)(?P<w2>dominio|asintotas?|continuidad|derivabilidad))?\s+(?:de |del? la funcion )", plain(f)):
        g, f = g | {"what": f"{g.get('what') or ''} {m['w']} {m['w2'] or ''}"}, f[m.end():]
    f = re.sub(r"^\s*(?:(?:sea|si|dada|dado|consider[ae]|para|con|se considera|tenemos)\s+)?(?:la )?(?:siguiente )?(?:funci[oó]n )?(?:real )?(?:de variable real )?(?:definida (?:por|como) )?:?\s*(?=[a-zA-Z]\s*\(\s*[a-z]\s*\)\s*=)", "", f, flags=re.IGNORECASE)
    f = re.sub(r"^\s*(?:sea |dada |considera )?(?:la )?funci[oó]n\s*:?\s*(?=[a-zA-Z]\s*\()", "", f, flags=re.IGNORECASE) if plain(f).startswith(("sea ", "dada ", "considera ", "funcion", "la funcion")) else f
    whole = re.search(r"\.\s+(?=(?:¿|(?:se pide|determin|calcul|hall|estudi|justifi|comprueb|comprob|di)\w*\b))", plain(f))
    if m := whole or re.search(r"\s*[.,;:]?\s*(?:¿|\b(?:es|sea|estudia|di|calcula|halla|determina|comprueba|cumple|verifica|se (?:cumple|verifica)|puede usarse|se puede (?:usar|aplicar)|donde|en que punto|prueba|demuestra|justifica|derivada|derivable|continuidad|derivabilidad|para que|cuanto|valor(?:es)?|(?:la )?(?:ecuacion de la )?recta tangente)\b)[^<>=≤≥]*(?:x\s*=\s*[^=,;<>]+)?$", plain(f)):       # «…, es continua», «…, halla a y b para que sea continua»
        f, asks = f[:m.start()], plain(f)[m.start():]
        k = re.search(r"\b([a-z](?:\s*(?:,|y|e)\s*[a-z])*)\s+para que\b", asks)
        k = re.search(r"\bvalor(?:es)? de ([a-z](?:\s*(?:,|y|e)\s*[a-z])*)\s+para que\b", asks) or k
        g = g | {"what": g.get("what") or asks} | ({"k": k[1]} if k else {})
    if k := re.search(r"\s+(?:seg[uú]n (?:los valores del? |el valor de )?(?:par[aá]metro )?|en funci[oó]n de(?:l par[aá]metro)? )([a-z])\s*$", f):      # «… si x >= 2 según a»
        f, g = f[:k.start()], g | {"k": k[1]}
    parts = pieces(body(f))
    if not parts:
        return []
    x = (letters(re.sub(r"[^a-z]", " ", " ".join(c for _f, c in parts if c != "resto").lower())) or ["x"])[0]
    named = [w for w in re.findall(r"\b[a-z]\b", g.get("k") or "") if w != "y" or x != "x"]
    others = [v for v in letters(" , ".join(f for f, _c in parts)) if v != x]
    unknown = named or others
    if any(v not in unknown for v in others) or any(re.search(r"[a-zñ]{2,} [a-zñ]{2,}|\b(?:de|del|la|el|los|las)\b", plain(f)) for f, _c in parts):      # queda una palabra: no es una fórmula
        return []
    smooth = "derivable" in plain(g.get("what") or "")
    line = re.search(r"tangente\b.*?\b(?:en|para)\s+(?:el punto )?(?:de abscisa )?(?:[a-z]\s*=\s*)?(-?[\w/.]+)\s*[.?]?\s*$", asks)
    if "tangente" in asks and (not line or unknown):
        return []
    more: dict[str, object] = {}
    what = plain(g.get("what") or "") + " " + asks
    span = r"[\[(]\s*[^\[\]();,]+[,;][^\[\]();,]+[\])]"
    if "bolzano" in what:
        m = re.search(rf"bolzano\b.*?({span})", what)
        if not m:
            return []
        more["bolzano"] = m[1].strip("[]()")
    if re.search(r"\b(?:raiz|raices|ceros?|se anula|corta (?:al|el) eje|cortes? con el eje)\b", what):
        more["ceros"] = True
        if m := re.search(rf"\b(?:raiz|raices|ceros?|anula|corta|cortes?)\b.*?({span})", what):
            more["entre"] = m[1]
    if more:
        return [Guess("a_trozos", {"trozos": "; ".join(f"{f} en otro caso" if c == "resto" else f"{f} si {c}" for f, c in parts).replace("≤", "<=").replace("≥", ">="), "var": x, **({"parametros": unknown, "derivable": smooth} if unknown else {}), **more}, "Una función a trozos: dónde vale 0" if "bolzano" not in more else "El teorema de Bolzano en una función a trozos")]
    written = "; ".join(f"{f} en otro caso" if c == "resto" else f"{f} si {c}" for f, c in parts).replace("≤", "<=").replace("≥", ">=")
    wanted = [k for k, p in (("dominio", r"\bdominio\b"), ("asintotas", r"\basintotas?\b")) if re.search(p, what)]
    if wanted and not unknown:
        return [Guess("a_trozos", {"trozos": written, "var": x, "pide": ", ".join(wanted)}, "Una función a trozos: " + " y ".join({"dominio": "su dominio", "asintotas": "sus asíntotas"}[k] for k in wanted))]
    return [Guess("a_trozos", {"trozos": written, "var": x, **({"parametros": unknown, "derivable": smooth} if unknown else {}), **({"tangente_en": line[1]} if line else {})}, "Una función a trozos: si es continua y derivable" if not unknown else "Los valores que hacen " + ("derivable" if smooth else "continua") + " una función a trozos")]


def _change_basis(g: dict) -> list[Guess]:
    old, new = ([vector(v) for v in re.findall(VEC, g.get(k) or "")] for k in ("b1", "b2"))
    v = vector(g["v"])
    n = len(v)
    old = old or [[int(i == j) for j in range(n)] for i in range(n)]
    return [Guess("espacios", {"calculo": "cambio_base", "coords": v, "B1": old, "B2": new}, "Las coordenadas de un vector en otra base")] if len(new) == n and all(len(b) == n for b in (*old, *new)) else []


def _made(template: str, why: str):
    return lambda g: [Guess("simplificar", template.format(**{k: body(v) for k, v in g.items()}), why)]


def _nth(g: dict) -> list[Guess]:
    f = body(g["f"])
    return [Guess("derivar", {"expr": f, "var": var(f), "orden": "n"}, "La derivada de orden n, como fórmula")]


def _said_twice(g: dict) -> list[Guess]:
    """«probabilidad de P(X > 10) con X ~ N(8, 2)» o «probabilidad de que X > 10 con…»."""
    from academic_core.application.math_phrases import phrases

    return phrases(f"{g['pr']}{g['rest']}" if g.get("pr") else f"P({g['ev']}){g['rest']}")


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
    (r"exponencial\s+(?:de |con )?media\s*(?:=|de)?\s*(?P<p1>N)", _exp_mean),
    (r"normal(?: estandar| tipificada)?", lambda g: _law("normal", "Una probabilidad de la normal de media 0 y desviación 1, porque no se dan otras", "mu", "sigma")(g | {"p1": "0", "p2": "1"})),
    (r"uniforme\s+(?:entre|en|de)\s+\[?(?P<p1>N)\s*(?:y|a|,)\s*(?P<p2>N)\]?", _law("uniforme", "Una probabilidad de una uniforme", "a", "b")),
)
_TOSS = r"(?P<k>\w+)\s+(?P<what>caras?|cruz|cruces|seises|unos|cincos|cuatros|treses|doses)\s+(?:en|al lanzar|lanzando|tirando)\s+(?P<n>\w+)\s+(?:lanzamientos?|tiradas?|monedas?|dados?|veces)(?: de (?:una moneda|un dado))?"
_FROM = r"\s*,?\s+(?:desde|en|con|empezando en|a partir de|partiendo de)\s+(?:[a-z]_?0?\s*=\s*)?(?P<a>N)"
_IN = r"\s*,?\s+(?:en|entre|de|desde)\s+\[?\s*(?P<a>N)\s*(?:,|y|a|hasta)\s*(?P<b>N)\s*\]?"
_IN_ANY = _IN.replace("N)", r"[^ ,\]]+)")                       # los extremos pueden no ser números
RULES = tuple((p.replace("N)", f"{_N})"), b) for p, b in (
    *((_P + _CON + law, build) for law, build in _LAWS),
    (r"(?:calcula |halla )?(?:la )?probabilidad\s+(?:de )?(?:que )?(?:(?P<pr>p\s*\([^()]*\))|(?P<ev>[^()~∼,]*[<>=≤≥][^()~∼,]*?))(?P<rest>\s*,?\s*(?:con|si|donde|para|siendo|,)\s.*(?:~|∼|\bnormal|\bbinomial|\bpoisson|\bexponencial|\buniforme).*)", _said_twice),
    (r"(?:el )?(?:numero )?complejo\s+(?P<f>[^=<>]*\bi\b[^=<>]*|[^=<>]*\di[^=<>]*)", lambda g: [Guess("complejo", body(g["f"]), "Un número complejo")]),
    (r"(?:si |sea )?(?P<law>[a-z]\s*(?:~|∼|sigue|es)\s*.+?)\s*[,;:.]?\s*(?:calcula |halla |entonces )?(?P<pr>p\s*\([^()]*[<>=][^()]*\))", _law_first),
    (r"(?:derivada (?:n|enesima|n-?esima|de orden n)|n-?esima derivada)\s+(?:de |del )?(?P<f>.+)", _nth),
    (r"p\s*\((?P<event>[^()a-y]*z[^()a-y]*)\)", _standard),
    (rf"(?:probabilidad de )?(?:sacar |obtener |que salgan )?(?:exactamente )?{_TOSS}", _tosses),
    (r"(?P<w>[cv])\s*\(\s*(?P<n>\d+)\s*,\s*(?P<k>\d+)\s*\)", _choose),
    (rf"(?:metodo de )?newton(?:[- ](?:y )?raphson)?\s*(?:de |para |a |en )?(?P<f>.+?){_FROM}", _newton),
    (rf"(?:metodo de (?:la )?)?biseccion\s*(?:de |para |a )?(?P<f>.+?){_IN}", _bisection),
    (rf"(?:metodo de la )?secante\s*(?:de |para |a )?(?P<f>.+?){_IN}", _secant),
    (rf"(?:aproxima )?(?:por |con )?(?:la )?(?:regla (?:del? )?|metodo (?:del? )?)?(?P<w>trapecios?|simpson)\s*(?:de |para |a )?(?:la integral de )?(?P<f>.+?){_IN_ANY}\s*,?\s*(?:con|y|en)?\s*(?:n\s*=\s*)?(?P<n>\d+)\s*(?:intervalos|subintervalos|tramos|partes|trapecios)?", _rule),
    (rf"(?:interpola(?:r|cion)?|polinomio (?:interpolador |de interpolacion |de lagrange )?(?:que pasa )?|interpolacion de lagrange)\s*(?:de |del? |por |en |para )*(?:los puntos )?:?\s*(?P<ps>{VEC}(?:\s*(?:,|;|y)?\s*{VEC})+)", _interpolate),
    (r"(?:regla de tres:?\s*)?(?:si )?(?P<a>N)\s+(?:es a|son|cuestan|equivalen? a|corresponden? a)\s+(?P<b>N)\s*,?\s*(?:como\s+|y\s+|entonces\s+)?(?P<c>N)\s+(?:es a|son|cuestan|equivalen? a|corresponden? a)\s*(?:x|\?|cuanto|cuantos)?", _three),
    (r"(?:despeja(?:r)?|aisla(?:r)?)\s+(?:la )?(?P<v>[a-z])\s+(?:de|en)\s+(?:la (?:ecuacion|formula) )?(?P<f>[^=]+=[^=]+)", _isolate),
    (r"(?:resuelve|resolver|soluciona)\s+(?P<f>[^=]+=[^=]+?)\s+(?:para|respecto (?:a|de)|en funcion de|en|con incognita)\s+(?:la )?(?P<v>[a-z])", _isolate),
    (r"(?:de |en )?(?P<f>[^=]+=[^=]+?)\s*,?\s+(?:despeja(?:r|ndo)?|aisla(?:r|ndo)?)\s+(?:la )?(?P<v>[a-z])", _isolate),
    (r"(?:suma\s+(?:de )?|(?:¿\s*)?cuanto (?:suman|vale la suma de|es la suma de)\s+)(?:los |las )?(?:primeros |primeras )?(?P<n>n|\d+)\s+(?:primeros |primeras )?(?:numeros |enteros )?(?P<what>pares|impares|naturales|enteros|cuadrados|cubos|numeros)(?: (?P<more>pares|impares|naturales))?(?: positivos)?", _first_numbers),
    (r"(?:suma\s+(?:de )?|(?:¿\s*)?cuanto (?:suman|vale la suma de|es la suma de)\s+)(?:los |las )?(?:primeros |primeras )?(?P<n>n|\d+)\s+(?:primeros |primeras )?(?:numeros )(?P<what>pares|impares|naturales|enteros|cuadrados)?", _first_numbers),
    (r"(?:suma de (?:la |una )?)?(?:serie|progresion) geometrica\s+(?:infinita )?(?:de |con )?(?:primer termino (?P<a>[^ ]+) y )?razon\s+(?P<r>[^ ]+)", _geometric),
    (r"(?:resuelve |raices (?:complejas )?de |soluciones (?:complejas )?de )?(?P<f>(?=[^a-y]*z)[^a-y<>]+=[^a-y<>]+)", _complex_equation),
    (r"(?:logaritmo(?: (?:neperiano|natural|principal))?|log|ln)\s+(?:principal )?(?:de |del numero )?(?P<f>[^=<>]+?)\s+(?:complejo|en (?:los )?complejos|en c)", lambda g: [Guess("complejo", f"ln({body(g['f'])})", "El logaritmo principal de un número complejo")]),
    (r"(?:raices|soluciones) complejas\s+(?:de |del )?(?:la ecuacion |el polinomio |polinomio )?(?P<f>[^<>]+)", _complex_equation),
    (r"(?:resuelve |soluciones de |raices de )?(?P<f>[^<>]+?)\s+en (?:los (?:numeros )?complejos|c|ℂ)", _complex_equation),
    (r"(?:(?:la )?serie |(?:el )?polinomio |(?:el )?desarrollo )?(?:de )?(?:taylor|maclaurin)\s+(?:de )?(?P<f>[^=]+?)\s+(?:en (?:x\s*=\s*)?(?P<c>N)\s+)?hasta\s+(?:(?:el )?(?:orden|grado)\s+|x\s*\^\s*)(?P<n>\d+)", _taylor),
    (r"(?:desarrollo en serie|desarrolla en serie|serie de potencias|desarrollo)\s+(?:de potencias )?(?:de |del )?(?!sum\b|∑|Σ)(?P<f>[^=]+)", _taylor),
    (r"(?:divide |division (?:entera )?(?:de )?|dividir |(?:el )?(?:cociente|resto)(?: y (?:el )?(?:cociente|resto))? (?:de |al |de la division (?:entera )?(?:de )?)(?:dividir )?)(?P<a>-?\d+) (?:entre|por) (?P<b>-?\d+)(?: con (?:cociente y )?resto| (?:y )?(?:da|di|halla) (?:el )?cociente y (?:el )?resto)?", whole_division),
    (r"(?:(?:las )?(?:relaciones|formulas)\s+(?:de )?(?:cardano|vieta|cardano[- ]vieta|entre (?:las )?raices y (?:los )?coeficientes)|(?:la )?suma y (?:el )?producto de (?:las )?(?:raices|soluciones)|(?:la )?(?:suma|producto) de (?:las )?(?:raices|soluciones))\s*(?:de |del |para |en )*(?:la ecuacion |el polinomio |polinomio )?(?P<f>.+)", _vieta),
    (r"resto\s+(?:de |al |de la division de )?(?:dividir )?(?P<f>[^ ].*[a-z].*?)\s+(?:entre|por)\s+(?P<g>.+)", _remainder),
    (rf"(?:halla |calcula |encuentra |determina )?(?:el |los |para que )?(?:valor(?:es)? )?(?:de )?(?P<m>[a-z])\s+(?:para que|tal que|tales que)\s+(?:la ecuacion |el polinomio )?(?P<f>[^=]+(?:=[^=]+?)?)\s+(?:no )?(?:tenga|tiene|tengan)\s+{_ROOTS}", _double_root),
    (rf"(?:para )?(?:que|cuales|cual)\s+valor(?:es)?\s+(?:de|del parametro)\s+(?P<m>[a-z])\s+(?:la ecuacion |el polinomio )?(?P<f>[^=]+(?:=[^=]+?)?)\s+(?:no )?tiene\s+{_ROOTS}", _double_root),
    (rf"(?:para )?(?:que|cuales|cual)\s+valor(?:es)?\s+(?:de|del parametro)\s+(?P<m>[a-z])\s+(?:no )?tiene\s+{_ROOTS}\s+(?:la ecuacion |el polinomio )?(?P<f>[^=]+(?:=[^=]+)?)", _double_root),
    (r"(?:discute|estudia)\s+(?:las soluciones de |el numero de soluciones de )?(?:la ecuacion )?(?P<f>[^=;,\[\]]+=[^=;,\[\]]+?)\s+(?:segun|en funcion de)\s+(?:los valores (?:de|del parametro) |el (?:valor de|parametro) )?(?P<m>[a-z])", _double_root),
    (r"(?:halla |calcula |encuentra |determina )?(?:el |los |para que )?(?:valor(?:es)? )?(?:de )?(?P<m>[a-z])\s+(?:para que|tal que|tales que|si)\s+(?:la ecuacion )?(?P<f>[^=]+=[^=]+?)\s+(?:tenga|tiene|tengan)\s+(?:una |dos |un )?(?:sola |unica )?(?:solucion(?:es)?|raiz|raices)(?:\s+(?:doble|unica|reales?|distintas|reales distintas|iguales|reales e iguales))*", _double_root),
    (r"(?:discute|estudia)(?: segun)?(?: los valores de| el valor de)?\s+(?P<m>[a-z])\s+(?:la ecuacion|las soluciones de|el numero de soluciones de)\s+(?P<f>[^=]+=[^=]+)", _double_root),
    (r"(?:halla |calcula |encuentra |determina )?(?:el |los )?(?:valor(?:es)? )?(?:de )?(?P<k>[a-z](?:\s*(?:,|y|e)\s*[a-z])*)\s+(?:para que|tal que|tales que)\s+(?P<f>.+?)\s+(?:sea|es)\s+(?P<what>continua|derivable|continua y derivable)(?: en .*)?", _by_pieces),
    (r"(?:estudia |calcula |di |analiza )?(?:la )?(?:continuidad(?: y (?:la )?derivabilidad)?|derivabilidad)\s+(?:de |del? la funcion )?(?P<f>.+\s(?:si|para|cuando|if)\s.+)", _by_pieces),
    (r"(?P<f>.+\s(?:si|para|cuando|if)\s.+)", _by_pieces),
    (r"(?:estudia |calcula |analiza )?(?:la )?(?:continuidad(?: y (?:la )?derivabilidad)?|derivabilidad|discontinuidades)\s+(?:de |del? la funcion )?(?P<f>[^<>]+?)(?:\s+en\s+(?:el punto )?(?:x\s*=\s*)?(?P<a>N))?", _smooth),
    (r"(?:di |estudia |comprueba |averigua )?(?:si )?(?:es )(?:continua|derivable|continua (?:y|o) derivable)\s+(?:la funcion )?(?P<f>[^<>]+?)\s+en\s+(?:el punto )?(?:x\s*=\s*)?(?P<a>N)", _smooth),
    (r"(?:la )?(?:regla de la cadena|derivada por la regla de la cadena)\s+(?:de |para |en |a |con )?(?P<f>.+)", lambda g: [Guess("derivar", {"expr": body(g["f"]), "var": var(body(g["f"]))}, "Una derivada")]),
    (r"(?:optimiza|maximiza|minimiza|optimizar|maximizar|minimizar)\s+(?:la funcion )?(?P<f>[^=<>]+)", lambda g: [Guess("estudio", {"expr": body(g["f"]), "pide": "extremos"}, "Los máximos y mínimos de una función")] if len(letters(body(g["f"]))) == 1 else []),
    (r"(?:la )?convolucion\s+(?:de |entre )?(?P<f>.+?)\s+(?:y|con|\*)\s+(?P<g>.+)", lambda g: [Guess("edo", {"calculo": "convolucion", "f": body(g["f"]), "g": body(g["g"])}, "La convolución de dos señales, desde t = 0")]),
    (r"(?:transformada de )?laplace\s+(?:de )?(?:la )?(?:funcion )?(?:escalon|de heaviside)(?: unitario)?\s+(?P<f>.+)", lambda g: [Guess("laplace", body(g["f"]), "Una transformada de Laplace")]),
    (rf"(?:cambio de base|cambia de base|coordenadas)\s+(?:de |del vector |del |el vector )?(?P<v>{VEC})\s*(?:,|de la base (?P<b1>.+?))?\s*(?:a|en|respecto (?:de|a))\s+(?:la )?(?:base )?(?P<b2>.+)", _change_basis),
    (rf"(?:teorema de )?rolle\s+(?:para |de |a |con )?(?P<f>.+?){_IN}", _theorem("rolle", "El teorema de Rolle")),
    (r"(?:calcula )?(?:el )?valor (?P<w>medio|eficaz|rms) (?:de |del? la funcion )(?P<f>.+?)\s*,?\s+(?:en|entre|de|desde)\s+\[?\s*(?P<a>[^\s,]+)\s*(?:,|y|a|hasta)\s*(?P<b>[^\s,\]]+)\s*\]?", _mean),
    (r"(?:calcula )?(?:el )?valor (?P<w>medio|eficaz|rms) (?:de |del? la funcion )(?P<f>[^,]+?)(?: en un periodo)?", _mean),
    (rf"teorema (?:del |de )?(?:valor medio|lagrange|incrementos finitos)\s+(?:para |de |a |con )?(?P<f>.+?){_IN}", _theorem("valor_medio", "El teorema del valor medio")),
    (rf"(?:teorema de )?bolzano\s+(?:para |de |a |con )?(?P<f>.+?){_IN}", _theorem("bolzano", "El teorema de Bolzano")),
    (r"error de (?:taylor|maclaurin)\s+(?:de )?(?P<f>.+?)\s+(?:de )?(?:orden|grado)\s+(?P<n>\d+)\s+(?:en|para)\s+(?:x\s*=\s*)?(?P<a>N)", _taylor_error),
    (r"(?:sum|suma|sumatorio|∑|Σ)\s+(?:de )?(?P<f>.+?),?\s+(?:from|desde|de)\s+(?:[a-z]\s*=\s*)?(?P<a>\d+|[a-z])\s+(?:to|hasta|a)\s+(?P<b>\w+|∞)", _sum),
    (r"suma telescopica\s+(?:de )?(?P<f>.+)", _telescoping),
    (r"(?:suma de la )?serie de potencias\s+(?:sum |de |∑\s*|Σ\s*)?(?P<f>[^=]*n[^=]*)", _power_series),
    (r"triangulo\s+(?:de |con )lados\s+(?P<a>N)\s*,?\s+(?P<b>N)\s*(?:,|y)?\s*(?P<c>N)", _sides),
    (r"(?:los )?divisores\s+de\s+(?P<n>\d+)", _divisors),
    (r"(?:los )?(?:numeros )?primos\s+(?:hasta(?: el)?|menores (?:o iguales )?(?:que|de|a))\s+(?P<n>\d+)", _primes),
    (r"(?:por |con )?(?:el )?(?:teorema de )?bayes\s*,?\s*(?:con |para |si |:)?\s*(?P<data>p\s*\(.+)", _conditional),
    (r"(?:calcula |la )*(?:probabilidad )?p\s*\([^()]*\)\s*,?\s*(?:si|con|sabiendo que|dados)\s+(?P<data>p\s*\(.+)", _conditional),
    (r"(?P<w>seno|coseno|tangente)\s+de\s+(?P<a>N)\s*(?:grados|º)", lambda g: [Guess("simplificar", f"{ {'s': 'sin', 'c': 'cos', 't': 'tan'}[g['w'][0].lower()] }({g['a']}*pi/180)", "La razón de un ángulo en grados")]),
    (r"(?:saca |sacar )?factor comun\s+(?:de |en |a )?(?P<f>.+)", lambda g: [Guess("factorizar", {"expr": body(g["f"]), "var": var(body(g["f"]))}, "Sacar factor común")]),
    (r"(?:simplifica |calcula )?raiz (?:cuadrada )?de\s+(?P<a>\d+)", _made("sqrt({a})", "Una raíz cuadrada")),
    (r"(?:simplifica |calcula )?raiz cubica de\s+(?P<a>-?\d+)", _made("root({a},3)", "Una raíz cúbica")),
    (r"area del? (?:un )?circulo\s+de radio\s+(?P<a>[^ ]+)", _made("pi*({a})^2", "El área de un círculo, π·r²")),
    (r"(?:longitud de (?:la |una )?circunferencia|perimetro del? (?:un )?circulo)\s+de radio\s+(?P<a>[^ ]+)", _made("2*pi*({a})", "La longitud de una circunferencia, 2π·r")),
    (r"volumen de (?:la |una )?esfera\s+de radio\s+(?P<a>[^ ]+)", _made("4/3*pi*({a})^3", "El volumen de una esfera, 4/3·π·r³")),
    (r"(?:area|superficie) de (?:la |una )?esfera\s+de radio\s+(?P<a>[^ ]+)", _made("4*pi*({a})^2", "La superficie de una esfera, 4π·r²")),
    (r"(?:probabilidad de )?(?:sacar |obtener |que salga |que sumen )?(?:una )?(?:suma |sumar )?(?:de )?(?P<s>\d+)\s+(?:al lanzar|con|al tirar|lanzando|tirando)\s+(?P<n>\w+)\s+dados?", _dice),
    (r"(?P<w>combinaciones|variaciones)\s+(?P<rep>con repeticion\s+)?de\s+(?P<n>\d+)\s+(?:elementos\s+)?(?:tomad[oa]s\s+)?(?:de\s+(?P<k>\d+)\s+en\s+\d+|en grupos de\s+(?P<k2>\d+))", _taken),
    (r"interes\s+(?P<w>compuesto|simple)\s+(?:de |para |con )?(?P<c>N)\s*(?:€|euros)?\s+al\s+(?P<r>N)\s*(?:%|por ciento)\s*(?:anual\s+)?(?:durante|en|a)\s+(?P<t>N)\s+a[nñ]os?", _interest),
    (r"(?P<a>\d+/\d+)\s+(?:de|del)\s+(?P<b>N)", _made("({a})*({b})", "La fracción de una cantidad")),
    (r"(?:un angulo de |cuantos radianes son )(?P<f>\(\d+(?:\.\d+)?\*pi/180\))(?:[.,;]? ¿?(?:cuantos radianes (?:son|es|mide)|a radianes|en radianes))?", _made("{f}", "Grados en radianes")),      # «30°» ya viene pasado
    (r"(?:un angulo de |cuantos radianes son )(?P<f>N)\s*(?:grados|º|°)(?:[.,;]? ¿?(?:cuantos radianes (?:son|es|mide)|a radianes|en radianes))?", _made("({f})*pi/180", "Grados en radianes")),
    (r"(?:convierte |pasa )?(?P<f>N)\s*(?:grados|º)\s+(?:a|en)\s+radianes", _made("({f})*pi/180", "Grados en radianes")),
    (r"(?:expresa|escribe|pon|pasa|convierte)\s+(?:a|en)\s+radianes\s+(?:un angulo de )?(?P<f>N)\s*(?:grados|º|°)", _made("({f})*pi/180", "Grados en radianes")),
    (r"(?:expresa|escribe|pon|pasa|convierte)\s+(?:a|en)\s+grados\s+(?:un angulo de )?(?P<f>[^=]*(?:pi|\d)[^=]*?)\s*(?:radianes|rad)?", _made("({f})*180/pi", "Radianes en grados")),
    (r"(?:convierte |pasa )?(?P<f>[^=]*(?:pi|\d)[^=]*?)\s*(?:radianes|rad)?\s+(?:a|en)\s+grados", _made("({f})*180/pi", "Radianes en grados")),
))

__all__ = ["RULES"]
