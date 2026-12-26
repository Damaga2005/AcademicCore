# SPDX-License-Identifier: MIT
"""Las frases de sucesiones, recuentos, números enteros, lógica y leyes de probabilidad: «término general de 2, 5, 8», «a_n = a_{n-1} + a_{n-2}», «2x + 3y = 7 en enteros», «de cuántas formas se ordenan 5 libros»."""

from __future__ import annotations

import re
from collections import Counter

from academic_core.application.math_phrases_base import Guess, body
from academic_core.domain.circuits.mathlab import mvexpr_parser, mvexpr_valor_exacto, mvexpr_walk

_N = r"-?\d+(?:[.,]\d+)?(?:/\d+)?"
_WORDS = {"un": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10}


def _q(t: str) -> object:
    t = t.replace(",", ".")
    return int(t) if re.fullmatch(r"-?\d+", t) else t


def _count(t: str) -> int | None:
    return int(t) if t.isdigit() else _WORDS.get(t.lower())


# -- progresiones
_A = r"a\s*_?\s*(?:\{\s*)?(\d+)(?:\s*\})?\s*(?:=|es|vale)\s*(" + _N + ")"


def _progression(g: dict) -> list[Guess]:
    """Los datos, en cualquier orden: «con a1=2 y d=3», «primer término 2 y razón 3», «a3=8, a7=20»."""
    from academic_core.application.math_catalog import plain

    kind = "aritmetica" if g["kind"].lower().startswith("arit") else "geometrica"
    data = plain(" ".join(g.get(k) or "" for k in ("ask", "data")))
    e: dict = {"calculo": "progresion", "tipo": kind}
    if m := re.search(rf"(?:\b[dr]\s*=\s*|(?:diferencia|razon)\s*(?:=|de|es|igual a)?\s*)({_N})", data):
        e["d" if kind == "aritmetica" else "razon"] = _q(m[1])
    terms = [(int(i), _q(v)) for i, v in re.findall(_A, data)]
    if m := re.search(rf"primer termino\s*(?:=|de|es|igual a)?\s*({_N})", data):
        terms.insert(0, (1, _q(m[1])))
    for (i, v), (ki, kv) in zip(terms, (("lugar", "termino"), ("lugar2", "termino2")), strict=False):
        e |= {"a1": v} if i == 1 and "a1" not in e else {ki: i, kv: v}
    if not terms and (m := re.search(rf"(?<![=\w])({_N}(?:\s*,\s*{_N}){{2,}})", data)):      # «la progresión 2, 5, 8, …»: se comprueba que lo sea
        from fractions import Fraction

        listed = re.findall(_N, re.sub(r"\s*,\s*", " ", m[1]))
        if any("/" in x and re.search(r"[.,]|/0+$", x) for x in listed):      # «37.6/7» no es una fracción
            return []
        v = [Fraction(x.replace(",", ".")) for x in listed]
        steps = {b - a for a, b in zip(v, v[1:], strict=False)} if kind == "aritmetica" else {b / a for a, b in zip(v, v[1:], strict=False)} if all(v) else set()
        if len(steps) != 1:
            return []
        e |= {"a1": _q(str(v[0])), "d" if kind == "aritmetica" else "razon": _q(str(steps.pop()))}
    alone = re.sub(r"primer termino\s*(?:=|de|es|igual a)?\s*\S+", " ", re.sub(_A, " ", data))
    if m := next((m for p in (r"(\d+)\s+primeros", r"primeros\s+(\d+)", r"termino\s+(?:numero\s+)?(\d+)", r"(?<!_)\bn\s*=\s*(\d+)", r"(?<![=\d.])\s(\d+)\s*(?:º|o)?\s+termino", r"\ba\s*_?\s*\{?\s*(\d{1,4})(?![\d,.]*\d)(?!\s*[=y])") if (m := re.search(p, alone))), None):
        e["n"] = int(m[1])
    if m := re.search(rf"\b(?:que|cual) (?:termino|lugar|posicion)\b[^\d]*?\b(?:vale|es|ocupa)\b[^\d]*?({_N})(?![\w=])", alone):      # «¿qué término vale 486?»
        e["vale"] = _q(m[1])
        e.pop("n", None)
    enough = ("a1" in e or "termino" in e) and ("d" in e or "razon" in e) or len(terms) > 1
    return [Guess("discreta", e, f"Una progresión {'aritmética' if kind == 'aritmetica' else 'geométrica'}")] if enough else []


def _sum_of_list(g: dict) -> list[Guess]:
    """«Suma de los 20 primeros términos de 3, 7, 11»: solo si la lista es de una progresión."""
    for kind in ("aritmetica", "geometrica"):
        if found := _progression({"kind": kind, "ask": "", "data": f" {g['list'].strip(' .…')}"}):
            return [Guess("discreta", found[0].entry | {"n": int(g["n"])}, found[0].why)]
    return []


def _general_term(g: dict) -> list[Guess]:
    terms = re.findall(_N, re.sub(r"\s*,\s*", " ", g["list"]))
    return [Guess("discreta", {"calculo": "termino_general", "terminos": [_q(t) for t in terms]}, "La ley de una lista de números")] if len(terms) >= 3 else []


# -- recurrencias
def _recurrence(g: dict) -> list[Guess]:
    """a_n = a_{n-1} + a_{n-2}, a_0 = 0, a_1 = 1; también a(n+1) = 2a(n) + 1."""
    from fractions import Fraction

    from academic_core.domain.circuits.mathlab import expresiones_ast as A
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

    text, name = re.sub(r"\s+", "", g["f"]), g["name"]
    text = re.sub(rf"(?<=[,;yecn]){re.escape(name)}(\d+)(?==)", rf"{name}_\1", text)         # «a0 = 0» es a₀
    index = rf"(?<![^\W\d_]){re.escape(name)}(?:_?\{{([^{{}}]+)\}}|_?\(([^()]+)\)|_(\w+))"
    parts = [p for p in re.split(r",|;|(?<=[\d)}])(?:y|e|con)(?=[a-zA-Z][_({])", text) if p]
    law, starts = None, {}
    for p in parts:
        left, eq, right = p.partition("=")
        m = re.fullmatch(index, left)
        if not eq or not m:
            return []
        where = next(x for x in m.groups() if x)
        if where.isdigit():
            starts[int(where)] = right
        elif law is None:
            law = (where, right)
        else:
            return []
    if law is None or not starts:
        return []

    def shift(where: str) -> int | None:
        m = re.fullmatch(r"n(?:([+-])(\d+))?", where)
        return None if m is None else int((m[1] or "+") + (m[2] or "0"))
    top, used = shift(law[0]), {}

    def letter(m: re.Match) -> str:
        k = shift(next(x for x in m.groups() if x))
        if k is None or top is None or top - k < 1:
            raise ValueError
        if top - k > 6:
            raise ValueError
        used["uvwxyz"[top - k - 1]] = top - k
        return f"({'uvwxyz'[top - k - 1]})"
    try:
        e = mvexpr_parser.parse(re.sub(index, letter, re.sub(rf"(\d)(?={re.escape(name)}[_({{])", r"\1*", law[1])))
        names, rest = used, P.as_poly(e)
        coefs = [Fraction(0)] * max(names.values())
        free = P.as_poly(e)
        for w in names:
            free = P.as_poly(mvexpr_walk.substitute(P.to_expr(free), w, A.Num(Fraction(0))))
        constant = P.to_expr(free)
        for w, k in names.items():
            only = P.to_expr(rest)
            for v in names:
                only = mvexpr_walk.substitute(only, v, A.Num(Fraction(int(v == w))))
            coefs[k - 1] = mvexpr_valor_exacto.exact_value(P.to_expr(P.as_poly(A.Sub(only, constant))))
        back = constant
        for w, k in names.items():
            back = A.Add(back, A.Mul(A.Num(coefs[k - 1]), A.Sym(w)))
        difference = P.to_expr(P.as_poly(A.Sub(e, back)))
        fixed = mvexpr_valor_exacto.exact_value(constant)
        if fixed is None or None in coefs or mvexpr_valor_exacto.exact_value(difference) != 0:
            return []
    except Exception:  # noqa: BLE001 - no es lineal con números: que lo intente otro
        return []
    first = min(starts)
    if sorted(starts) != list(range(first, first + len(starts))):
        return []
    entry = {"calculo": "recurrencia_general", "coeficientes": [str(c) for c in coefs], "constante": str(fixed), "iniciales": [starts[k] for k in sorted(starts)], "desde": first}
    return [Guess("discreta", entry, "La fórmula de una recurrencia")]


# -- recuentos
def _count_guess(kind: str, why: str, **fixed):
    def build(g: dict) -> list[Guess]:
        n, k = _count(g["n"]), _count(g["k"]) if g.get("k") else None
        if n is None or g.get("k") and k is None:
            return []
        return [Guess("probabilidad", {"calculo": "combinatoria", "tipo": kind, "n": n} | ({} if k is None else {"k": k}) | fixed, why)]
    return build


def _anagrams(g: dict) -> list[Guess]:
    word = g["w"]
    if len(word) > 25 or not word.isalpha() or len(word) < 2:
        return []
    groups = sorted(Counter(word.upper()).values(), reverse=True)
    return [Guess("probabilidad", {"calculo": "combinatoria", "tipo": "permutaciones_rep", "n": len(word), "grupos": groups}, "Las maneras de ordenar unas letras, con repetidas")]


#: cuántas hay de cada en una baraja de (40, 52)
_CARDS = {"as": (4, 4), "ases": (4, 4), "rey": (4, 4), "reyes": (4, 4), "sota": (4, 4), "sotas": (4, 4), "caballo": (4, 4), "caballos": (4, 4), "oros": (10, 13), "copas": (10, 13), "espadas": (10, 13), "bastos": (10, 13),
          "figura": (12, 12), "figuras": (12, 12), "corazones": (0, 13), "picas": (0, 13), "treboles": (0, 13), "diamantes": (0, 13)}


def _cards(g: dict) -> list[Guess]:
    deck, k, drawn = int(g.get("deck") or (52 if g.get("fifty") else 40)), _count(g["k"]), _count(g["n"]) if g.get("n") else None
    have = _CARDS.get(g["what"].lower())
    if k is None or have is None or deck not in (40, 52):
        return []
    good = have[deck == 52]
    sign = "=" if not g.get("least") else "<=" if g["least"].lower().endswith(("mucho", "sumo")) else ">="
    if not good or deck == 52 and g["what"].lower() in ("oros", "copas", "espadas", "bastos"):
        return []
    return [Guess("variable_aleatoria", {"dist": "hipergeometrica", "parametros": {"N": deck, "K": good, "n": drawn or k}, "suceso": f"P(X{sign}{k})"}, "Sacar cartas sin devolverlas")]


# -- enteros
def _diophantine(g: dict) -> list[Guess]:
    m = re.fullmatch(r"([+-]?\d*)\*?([a-z])([+-]\d*)\*?([a-z])=([+-]?\d+)", re.sub(r"\s+", "", g["f"].lower()))
    if not m or m[2] == m[4]:
        return []
    a, b = (int(v + "1") if v in ("", "+", "-") else int(v) for v in (m[1], m[3]))
    return [Guess("modular", {"calculo": "diofantica", "a": a, "b": b, "c": int(m[5])}, "Las soluciones enteras de una ecuación")]


def _congruences(g: dict) -> list[Guess]:
    found = re.findall(r"(\d*)\s*\*?\s*([a-z])\s*(?:≡|=|es congruente con)\s*(-?\d+)\s*,?\s*\(?\s*(?:mod(?:ulo)?)\.?\s*(\d+)\s*\)?", g["f"].lower())
    if not found or len({v for _a, v, _b, _n in found}) != 1:
        return []
    if len(found) == 1:
        a, _v, b, n = found[0]
        return [Guess("modular", {"calculo": "congruencia", "a": int(a or 1), "b": int(b), "n": int(n)}, "Una congruencia")]
    if any(a not in ("", "1") for a, *_r in found):
        return []
    return [Guess("modular", {"calculo": "chino", "restos": [int(b) for _a, _v, b, _n in found], "modulos": [int(n) for *_r, n in found]}, "Varias congruencias a la vez")]


def _to_decimal(g: dict) -> list[Guess]:
    n = g["n"].lower().removeprefix("0b").removeprefix("0x")
    start = 2 if set(n) <= {"0", "1"} else 16 if re.search(r"[a-f]", n) else None
    return [Guess("modular", {"calculo": "base", "n": n.upper(), "desde": start, "base": 10}, "De binario a decimal" if start == 2 else "De hexadecimal a decimal")] if start else []


# -- leyes de probabilidad
_LAWS = {"binomial": ("binomial", ("n", "p")), "poisson": ("poisson", ("lambda",)), "exponencial": ("exponencial", ("lambda",)), "geometrica": ("geometrica", ("p",)), "uniforme": ("uniforme", ("a", "b")), "normal": ("normal", ("mu", "sigma"))}
_ALIAS = {"λ": "lambda", "media": "mu", "μ": "mu", "σ": "sigma", "desviacion": "sigma", "desviacion tipica": "sigma"}


def _law(g: dict) -> list[Guess]:
    """«binomial n=10 p=0.5 P(X=5)», «esperanza de una exponencial de lambda 2»."""
    law, names = _LAWS[g["law"].lower().replace("é", "e")]
    data = re.sub(r"\[([^\[\]]*)\]", r"(\1)", g["data"])      # uniforme en [2, 8]
    event = re.search(r"[pP]\s*\(([^()]*[a-zA-Z][^()]*)\)", data)
    if event:
        data = data.replace(event[0], " ")
    if not event and (times := re.search(r"(?:^|[\s,])k\s*=\s*(\d+)", data)):      # binomial n=10 p=0.5 k=3
        data = data.replace(times[0], " ")
    else:
        times = None
    pars: dict = {}
    for k, v in re.findall(rf"(desviaci[oó]n(?: t[ií]pica)?|media|lambda|sigma|mu|[λμσnpab])\s*(?:=|de|es|igual a)?\s*({_N})", data):
        k = k.lower().replace("ó", "o").replace("í", "i")
        pars[_ALIAS.get(k, k)] = _q(v)
    alone = re.findall(_N, data)
    if not pars and (m := re.fullmatch(r"\s*(?:de parametros?\s*)?\(?\s*([^()]*?)\s*\)?\s*,?\s*", data)):
        given = re.findall(_N, re.sub(r"\s*[,;]\s*(?=\S)", " ", m[1]) if len(names) > 1 else m[1])
        pars = dict(zip(names, map(_q, given), strict=False)) if len(given) == len(names) else {}
    if law == "poisson" and "mu" in pars:                   # su media es λ
        pars["lambda"] = pars.pop("mu")
    if law == "exponencial" and "mu" in pars and "lambda" not in pars:
        return []
    if set(pars) != set(names) or len(alone) < len(names):
        return []
    entry = {"dist": law, "parametros": pars}
    if event:
        entry["suceso"] = f"P({re.sub(r'^[a-zA-Z]', 'X', event[1].strip())})"
    elif times:
        entry["suceso"] = f"P(X={times[1]})"
    return [Guess("variable_aleatoria", entry, f"Una ley {law if law != 'geometrica' else 'geométrica'}")]


def _percentile(g: dict) -> list[Guess]:
    p = float(g["p"].replace(",", ".")) if g.get("p") else 100 * float(g["q"].replace(",", "."))
    if not 0 < p < 100:
        return []
    mu, sigma = (_q(g.get(k) or v) for k, v in (("mu", "0"), ("sigma", "1")))
    return [Guess("variable_aleatoria", {"dist": "normal", "parametros": {"mu": mu, "sigma": sigma}, "cuantil": f"{p / 100:.10g}"}, f"El valor que deja por debajo el {f'{p:.10g}'.replace('.', ',')} %" + (". El segundo número se toma como la desviación típica, no la varianza" if g.get("n") else ""))]


def _logic(g: dict) -> list[Guess]:
    f = g["f"]
    if not re.search(r"->|→|<->|↔|∧|∨|¬|\b(?:y|o|no|and|or|not|xor)\b", f, re.IGNORECASE):
        return []
    f = f.replace("↔", "<->").replace("→", "->").replace("∧", " y ").replace("∨", " o ").replace("¬", " no ")
    return [Guess("discreta", {"calculo": "logica", "formula": re.sub(r"\s+", " ", f).strip()}, "Una tabla de verdad")]


_CALC = r"(?:calcula |halla |encuentra |determina |di )?"
_SEQ = r"(?:la )?(?:sucesion|recurrencia|relacion de recurrencia|ecuacion en diferencias|formula (?:general )?de|formula cerrada de|resuelve)"
RULES = (
    (rf"(?:(?:halla|calcula|cuanto (?:vale|es|suma))\s+)?(?:la )?suma(?: de)? (?:los )?(?:(?P<n>\d+) primeros|primeros (?P<m>\d+)) terminos (?:de |del? )(?:la |una )?(?:progresion|sucesion|lista)?\s*:?\s*(?P<list>{_N}(?:\s*,\s*{_N}){{2,}}[\s,.…]*)", lambda g: _sum_of_list(g | {"n": g.get("n") or g["m"]})),
    (rf"(?:halla |calcula |cual es |di )?(?:la )?(?:razon|diferencia) y (?:la )?suma (?:de|de los) (?P<n>\d+)(?: primeros)? terminos (?:de |del? )(?:la |una )?(?:progresion|sucesion|lista)?\s*:?\s*(?P<list>{_N}(?:\s*,\s*{_N}){{2,}}[\s,.…]*)", _sum_of_list),
    (r"(?P<ask>.*?)\bprogresion (?P<kind>aritmetica|geometrica)\b\s*(?P<data>.+)", _progression),
    (r"(?P<ask>.+)\b(?:de una |de la )?progresion (?P<kind>aritmetica|geometrica)", _progression),
    (rf"{_CALC}(?:el )?(?:termino general|formula|ley|siguiente(?: termino)?|proximo termino|termino siguiente)\s+(?:de (?:la )?(?:sucesion|serie|lista)?:?\s*)?(?P<list>{_N}(?:\s*,\s*{_N}){{2,}})\s*(?:,?\s*(?:\.\.\.|…))?", _general_term),
    (rf"(?:que|cual (?:es )?(?:el )?)\s*(?:numero|termino)?\s*(?:que )?(?:sigue|viene (?:despues|a continuacion)|falta)\s*(?:en|a|de|despues de)?\s*(?:la )?(?:sucesion|serie|lista)?\s*:?\s*(?P<list>{_N}(?:\s*,\s*{_N}){{2,}})\s*(?:,?\s*(?:\.\.\.|…|\?|_+))?", _general_term),
    (rf"(?:{_SEQ}\s+)*(?:la )?(?:de )?:?\s*(?P<f>(?P<name>[a-z])\s*(?:_|\().+)", _recurrence),
    (r"(?:de )?(?:cuantas (?:formas|maneras)|cuantos modos|formas|maneras)\s+(?:distintas )?(?:se pueden |se puede |hay )?(?:de )?(?:ordenar|colocar|sentar(?:se)?|poner en fila)\s+(?:a )?(?P<n>\w+)\s+\w+(?: en (?:una )?(?:fila|estanteria|linea))?", _count_guess("permutaciones", "Las maneras de ordenar")),
    (r"(?:de )?(?:cuantas (?:formas|maneras)|formas|maneras)\s+(?:distintas )?(?:se pueden |se puede |hay )?(?:de )?(?:elegir|escoger|seleccionar)\s+(?:a )?(?P<k>\w+)\s+(?:\w+ )?(?:de|entre)\s+(?:un (?:grupo|total) de )?(?P<n>\w+)(?: \w+)?", _count_guess("combinaciones", "Las maneras de elegir, sin que importe el orden")),
    (r"(?:cuantas palabras se (?:pueden )?(?:forman?|formar) con (?:las letras de )?|permutaciones con repeticion (?:de |con )(?:las letras (?:de )?)?|(?:anagramas|permutaciones) de (?:la palabra |las letras (?:de )?(?:la palabra )?)?)(?P<w>[a-zñ]{2,})", _anagrams),
    (r"(?:combinatoria|numero combinatorio|coeficiente binomial)\s+(?:de )?(?P<n>\d+)\s*(?:sobre|,|y)\s*(?P<k>\d+)", lambda g: [Guess("simplificar", f"binomial({g['n']}, {g['k']})", "Un número combinatorio")]),
    (r"(?:de|en) una baraja(?: (?:espanola|(?P<fifty>francesa|inglesa)))?(?: de (?P<deck>\d+)(?: cartas)?)? (?:se )?(?:sacan|extraen|cogen|sacamos|cogemos) (?P<k>\w+)(?: cartas)?(?: (?:sin (?:devolverlas|devolucion|reposicion|reemplazamiento)|a la vez))?\s*[.,;]?\s*(?:¿\s*)?(?:(?:halla|calcula|cual es) )?(?:la )?probabilidad de que (?:las (?P<all>\w+)|ambas|todas) sean (?P<what>\w+)", lambda g: _cards(g) if not g.get("all") or _count(g["all"]) == _count(g["k"]) else []),
    (r"(?:probabilidad de )?(?:sacar|obtener|que salgan)\s+(?P<k>\w+)\s+(?P<what>\w+)\s+(?:de|en|con)\s+una baraja(?: (?:espanola|(?P<fifty>francesa|inglesa)))?(?: de (?P<deck>\d+)(?: cartas)?)?(?:\s+(?:al (?:sacar|coger)|sacando|cogiendo|en|con)\s+(?P<n>\w+)\s+(?:cartas|extracciones))?", _cards),
    (r"(?:probabilidad de )?(?:sacar|obtener|que salga|que haya)\s+(?P<least>al menos|como minimo|por lo menos|como mucho|a lo sumo)\s+(?P<k>\w+)\s+(?P<what>\w+)\s+(?:en|al sacar|sacando|al coger|entre)\s+(?P<n>\w+)\s+cartas\s+(?:de|en)\s+una baraja(?: (?:espanola|(?P<fifty>francesa|inglesa)))?(?: de (?P<deck>\d+)(?: cartas)?)?", _cards),
    (r"(?P<f>[^=<>]+=\s*-?\d+)\s*,?\s*(?:en|con|,)\s*(?:los |numeros |soluciones )*(?:enteros|enteras|z|ℤ)", _diophantine),
    (r"(?:ecuacion diofantica|soluciones enteras (?:de|para)|resuelve en (?:los )?enteros)\s+(?P<f>[^=<>]+=\s*-?\d+)", _diophantine),
    (r"(?:resuelve |sistema de congruencias |congruencias? |(?:el )?teorema chino del? restos? |(?:con|para|de|a|:) )*(?P<f>\d*\s*\*?\s*[a-z]\s*(?:≡|=|es congruente con)\s*-?\d+\s*,?\s*\(?\s*mod.*)", _congruences),
    (r"(?:convierte |pasa )?(?:el (?:numero )?)?(?P<n>(?:0[bx])?[0-9a-f]+)\s+(?:a|en)\s+decimal", _to_decimal),
    (r"(?P<a>-\s*\d+)\s*\(?(?:modulo|mod)\s*(?P<n>\d+)\)?", lambda g: [Guess("modular", {"calculo": "potencia", "a": int(g["a"].replace(" ", "")), "e": 1, "n": int(g["n"])}, "Un resto")]),
    (r"(?:la )?(?:funcion )?(?:phi|φ|indicatriz)?\s*(?:de )?euler\s*(?:phi )?(?:de )?\(?(?P<n>\d+)\)?", lambda g: [Guess("modular", {"calculo": "phi", "n": int(g["n"])}, "La función φ de Euler")]),
    (r"(?:es )?(?P<n>\d+)\s+(?:es )?(?:un )?(?:numero )?primo", lambda g: [Guess("factorizar", {"expr": g["n"]}, "Los factores primos de un número")]),
    (r"(?:la )?tabla de verdad\s+(?:de )?(?P<f>.+)", _logic),
    (r"(?:(?:la )?(?:esperanza|media|varianza|desviacion tipica|distribucion|variable|ley|probabilidad)\s+(?:de )?(?:una |la )?(?:variable |distribucion |ley )?)?(?P<law>binomial|poisson|exponencial|geometrica|uniforme|normal)\s*(?:de |con |en )?(?P<data>.*\d.*)", _law),
    (r"(?:halla |calcula )?(?:el )?(?:percentil\s+(?P<p>\d+(?:[.,]\d+)?)|cuantil\s+(?P<q>0?[.,]\d+))\s+(?:de )?(?:la |una )?(?:x\s*(?:~|→|es)\s*)?(?P<n>n)\s*\(\s*(?P<mu>-?\d+(?:\.\d+)?)\s*[,;]\s*(?P<sigma>\d+(?:\.\d+)?)\s*\)", _percentile),
    (r"(?:el )?percentil\s+(?P<p>\d+(?:[.,]\d+)?)\s+(?:de )?(?:la |una )?(?:distribucion )?normal(?: estandar| tipificada)?(?:\s*(?:de |con )?(?:n?\(?|media )\s*(?P<mu>-?\d+(?:\.\d+)?)\s*(?:,|y|y desviacion(?: tipica)?)\s*(?P<sigma>\d+(?:\.\d+)?)\)?)?", _percentile),
    (r"(?:la )?funcion generatriz\s+(?:de )?(?P<f>[^=]+)", lambda g: [Guess("taylor", {"expr": body(g["f"]), "punto": 0, "orden": 8}, "Los primeros coeficientes de una función generatriz")]),
)

__all__ = ["RULES"]
