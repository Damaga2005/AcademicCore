# SPDX-License-Identifier: MIT
"""Las frases de conjuntos, coste de algoritmos, polinomios con restos, cifrados y códigos: «A = {1,2}, B = {2,3}, A ∪ B», «T(n) = 2T(n/2) + n», «factoriza x²+1 en Z5», «cifra HOLA con César 3»."""

from __future__ import annotations

import re

from academic_core.application.math_phrases_base import Guess, body, readable

_SET = r"\{[^{}]*\}"
_DO = r"(?:(?:calcula|halla|haz|obten|determina|di|cual es|dime)\s+)?"
_JOIN = {"union": "∪", "interseccion": "∩", "diferencia": "\\", "diferencia simetrica": "△", "resta": "\\"}


# -- conjuntos
def _named_sets(g: dict) -> list[Guess]:
    sets = dict(re.findall(rf"\b([A-Z])\s*=\s*({_SET})", g["sets"]))
    if not sets:
        return []
    ask = re.split(r"\s*[,;]\s*(?!\s*[^{}]*\})|\s+y\s+", g["ask"].strip(" .?"))
    ask = [re.sub(r"^(?:el |la |los |las )+", "", a.strip()) for a in ask if a.strip()]
    whole = sets.pop("U", None)
    e = {"calculo": "conjuntos", "cuentas": ask, "conjuntos": sets}
    return [Guess("discreta", e | ({"universal": whole} if whole else {}), "Cuentas con conjuntos")] if ask and all(re.search(r"[A-Z{]", a) for a in ask) else []


def _two_sets(g: dict) -> list[Guess]:
    from academic_core.application.math_catalog import plain

    return [Guess("discreta", {"calculo": "conjuntos", "cuentas": [f"{g['a']} {_JOIN[plain(g['op'])]} {g['b']}"], "conjuntos": {}}, "Cuentas con conjuntos")]


def _written_sets(g: dict) -> list[Guess]:
    return [Guess("discreta", {"calculo": "conjuntos", "cuentas": [g["f"]], "conjuntos": {}}, "Cuentas con conjuntos")]


def _elements(t: str) -> list[object]:
    return [int(x) if re.fullmatch(r"-?\d+", x) else x for x in (y.strip() for y in t.strip()[1:-1].split(",")) if x]


def _product(g: dict) -> list[Guess]:
    return [Guess("discreta", {"calculo": "conjuntos", "a": _elements(g["a"]), "b": _elements(g["b"]), "op": "cartesiano"}, "Todas las parejas de dos conjuntos")]


def _subsets(g: dict) -> list[Guess]:
    items = _elements(g["a"])
    return [Guess("discreta", {"calculo": "potencia", "n": len(set(items)), "elementos": items}, "Todos los subconjuntos")]


# -- coste de los algoritmos
def _master(g: dict) -> list[Guess]:
    f = re.sub(r"[Θθ]\s*\((.*)\)$|O\s*\((.*)\)$", lambda m: m[1] or m[2], g["f"].strip(" ."))
    f = re.sub(r"\s*\blog\s*n\b|\s*\blg\s*n\b|\s*\bln\s*n\b", "*log(n)", f).lstrip("*")
    return [Guess("discreta", {"calculo": "maestro", "a": int(g.get("a") or 1), "b": int(g["b"]), "f": g["clean"](body(f))}, "El teorema maestro")]


def _split_functions(t: str) -> list[str]:
    out, depth, now = [], 0, ""
    for part in re.split(r"([(),;]|\s+(?:y|o|e)\s+)", t):
        depth += (part == "(") - (part == ")")
        if depth == 0 and re.fullmatch(r"[,;]|\s+(?:y|o|e)\s+", part):
            out.append(now)
            now = ""
        else:
            now += part
    return [x.strip() for x in (*out, now) if x.strip()]


def _growth(g: dict) -> list[Guess]:
    fs = [g["clean"](re.sub(r"\s*\b(?:log|ln|lg)\s*n\b", "*log(n)", body(f)).lstrip("*")) for f in _split_functions(g["fs"].strip(" .?"))]
    if not any("n" in f.replace("ln", "").replace("sen", "").replace("sin", "").replace("tan", "") for f in fs):      # «ordena de menor a mayor 1/2, 2/3, 3/5»: son números, y crecer no crece ninguno
        return []
    return [Guess("discreta", {"calculo": "complejidad", "funciones": fs}, "Cuál crece más deprisa")] if len(fs) > 1 and all(re.search(r"n|\d", f) and not re.search(r"[a-mo-z]{4,}", f.replace("sqrt", "").replace("factorial", "")) for f in fs) else []


def _coins(g: dict) -> list[Guess]:
    coins = [int(x) for x in re.findall(r"\d+", g["coins"])]
    return [Guess("discreta", {"calculo": "cambio", "cantidad": int(g["n"]), "sistema": coins}, "Dar una cantidad con las menos monedas")]


def _same_logic(g: dict) -> list[Guess]:
    return [Guess("discreta", {"calculo": "logica", "formula": g["f"]}, "Si una fórmula es siempre verdadera")]


# -- polinomios con restos
def _mod_polynomial(g: dict) -> list[Guess]:
    from academic_core.domain.circuits.mathlab import mvexpr_parser
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as PM
    from academic_core.errors import AcademicCoreError

    try:
        p = PM.as_poly(mvexpr_parser.parse(g["clean"](body(g["f"]))))
    except (AcademicCoreError, ValueError):
        return []
    coefs: dict[int, object] = {}
    for mono, c in (p or {}).items():
        if len(mono) > 1 or c.denominator != 1:
            return []
        coefs[int(mono[0][1]) if mono else 0] = int(c)
    if not coefs or not max(coefs):
        return []
    return [Guess("codigos", {"calculo": "poli_gfp", "coefs": [coefs.get(i, 0) for i in range(max(coefs) + 1)], "p": int(g["p"])}, f"Los factores de un polinomio con los restos de dividir entre {g['p']}")]


# -- cifrados y códigos
def _caesar(g: dict) -> list[Guess]:
    k = int(g["k"])
    back = (g.get("un") or "").lower().startswith("des")
    return [Guess("codigos", {"calculo": "cesar", "texto": g["t"].strip("«»\"' "), "k": -k if back else k}, "Quitar un cifrado César" if back else "Un cifrado César")]


def _vigenere(g: dict) -> list[Guess]:
    return [Guess("codigos", {"calculo": "vigenere", "texto": g["t"].strip("«»\"' "), "clave": g["key"].strip("«»\"' ."), **({"descifrar": True} if (g.get("un") or "").lower().startswith("des") else {})}, "Un cifrado de Vigenère")]


def _rsa(g: dict) -> list[Guess]:
    d = {k.lower(): int(v) for k, v in re.findall(r"\b([pqem])\s*=\s*(\d+)", g["data"])}
    if m := re.search(r"mensaje\s*(?:=|:|m\s*=)?\s*(\d+)", g["data"], re.IGNORECASE):
        d["m"] = int(m[1])
    return [Guess("codigos", {"calculo": "rsa", **d}, "Cifrar con RSA")] if set(d) == {"p", "q", "e", "m"} else []


def _diffie(g: dict) -> list[Guess]:
    d = {k.lower(): int(v) for k, v in re.findall(r"\b([pgab])\s*=\s*(\d+)", g["data"])}
    return [Guess("codigos", {"calculo": "dh", **d}, "Un secreto compartido")] if set(d) == set("pgab") else []


def _bits(t: str) -> list[int]:
    return [int(c) for c in t if c in "01"]


def _crc(g: dict) -> list[Guess]:
    return [Guess("codigos", {"calculo": "crc", "mensaje": _bits(g["m"]), "generador": _bits(g["g"])}, "Los bits de comprobación CRC")]


def _distance(g: dict) -> list[Guess]:
    return [Guess("codigos", {"calculo": "distancia", "a": g["a"], "b": g["b"]}, "En cuántos sitios se diferencian dos palabras")]


def _huffman(g: dict) -> list[Guess]:
    pairs = re.findall(r"([^\W\d_])\s*(?:[:=(]|→)\s*(\d+(?:[./]\d+)?)\s*(%?)\)?", g["data"])
    if len(pairs) < 2 or len({p[0] for p in pairs}) != len(pairs):
        return []
    from fractions import Fraction

    amounts = {k: Fraction(v) for k, v, _ in pairs}
    total = sum(amounts.values())
    return [Guess("huffman", {"probabilidades": {k: str(v / total) for k, v in amounts.items()}}, "El código más corto para unas letras")] if total else []


_Z = r"(?:en|sobre|modulo|mod|con coeficientes en|\()\s*(?:el cuerpo\s+)?(?:gf\s*\(\s*|f_?|z_?|ℤ_?|𝔽_?|\(?\s*mod(?:ulo)?\s*|z\s*/\s*)?"
_RULES = [(re.compile(p), b) for p, b in (
    (rf"(?:(?:sean?|dados?|considera|si|con)\s+)?(?:los conjuntos\s+)?(?P<sets>\w\s*=\s*{_SET}(?:\s*(?:,|;|y|e)\s*\w\s*=\s*{_SET})*)\s*[.,;:]?\s*(?:(?:calcula|halla|obten|determina|cual es|cuales son|cuanto es|entonces)\s+)?(?P<ask>(?!\w\s*=)[^=]+)", _named_sets),
    (rf"{_DO}(?:la\s+)?(?P<op>union|interseccion|diferencia simetrica|diferencia|resta)\s+(?:de |entre )?(?:los conjuntos )?(?P<a>{_SET})\s*(?:y|e|,|menos|con)\s*(?P<b>{_SET})", _two_sets),
    (rf"{_DO}(?P<f>{_SET}(?:\s*(?:∪|∩|\\|△|∆|-|union|interseccion|menos)\s*{_SET})+)", _written_sets),
    (rf"{_DO}(?:el\s+)?(?:producto cartesiano\s+(?:de |entre )?)?(?P<a>{_SET})\s*(?:y|por|×|x|\*)\s*(?P<b>{_SET})", _product),
    (rf"{_DO}(?:cuantos |todos |los |las |el )*(?:conjunto (?:de las )?)?(?:partes|subconjuntos|potencia)\s+(?:tiene |hay en )?(?:de |del )?(?:conjunto )?(?P<a>{_SET})", _subsets),
    (r"(?:.*?\b(?:teorema maestro|recurrencia|resuelve|coste|complejidad)\b\s*(?:de |a |para |:)*)?t\s*\(\s*n\s*\)\s*=\s*(?P<a>\d*)\s*\*?\s*t\s*\(\s*n\s*/\s*(?P<b>\d+)\s*\)\s*\+\s*(?P<f>[^=]+)", _master),
    (r"(?:que|cual)\s+(?:funcion\s+)?crece\s+(?:mas\s+(?:rapido|deprisa)|antes)\s*[,:]?\s*(?:cuando n (?:tiende a |→ ?)\w+)?[,:]?\s*(?P<fs>.+)", _growth),
    (r"ordena(?:r)?\s+(?:(?:segun|por)\s+(?:su\s+)?(?:orden de\s+)?(?:crecimiento|complejidad|coste)|de (?:menor a mayor|mas lenta a mas rapida)(?: (?:crecimiento|complejidad|coste))?)(?:\s+asintotic[oa])?\s*(?:las funciones)?\s*:?\s*(?P<fs>.+)", _growth),
    (r"(?:el )?(?:cambio|devolver|dar|pagar|devuelve|paga)\s+(?:de\s+)?(?P<n>\d+)\s*(?:centimos|euros)?\s+(?:con|usando|en)\s+(?:(?:las menos|el menor numero de)\s+)?monedas\s+(?:de\s+)?(?P<coins>\d+(?:\s*(?:,|y|e)\s*\d+)*)(?:\s*(?:centimos|euros))?", _coins),
    (r"(?:es|sera)\s+(?:una\s+)?(?:tautologia|contradiccion|contingencia)\s+(?:la formula\s+)?(?P<f>.+)", _same_logic),
    (rf"(?:factoriza(?:r)?|descompon|factores de|es\s+(?:irreducible|reducible)|raices de)\s+(?:el polinomio\s+)?(?P<f>[^=]+?)\s+{_Z}(?P<p>\d+)\s*(?:\[\w\]|\))?", _mod_polynomial),
    (rf"es\s+(?P<f>[^=]+?)\s+(?:irreducible|reducible)\s+{_Z}(?P<p>\d+)\s*(?:\[\w\]|\))?", _mod_polynomial),
    (r"(?P<un>cifra|descifra|encripta|desencripta|codifica)\s+(?:el (?:texto|mensaje)\s+)?(?P<t>.+?)\s+(?:con|por|en|usando)\s+(?:el\s+)?(?:cifrado\s+(?:de\s+)?|metodo\s+(?:de\s+)?)?cesar\s*(?:de|con|,|y)?\s*(?:clave|desplazamiento|k\s*=|un desplazamiento de)?\s*(?:de |= ?)?(?P<k>-?\d+)", _caesar),
    (r"cifrado\s+(?:de\s+)?cesar\s+(?:de\s+)?(?P<t>.+?)\s+(?:con\s+)?(?:clave|desplazamiento|k\s*=)?\s*(?:de |= ?)?(?P<k>-?\d+)", _caesar),
    (r"(?P<un>cifra|descifra|encripta|desencripta)\s+(?:el (?:texto|mensaje)\s+)?(?P<t>.+?)\s+(?:con|por|en|usando)\s+(?:el\s+)?(?:cifrado\s+(?:de\s+)?)?vigenere\s*(?:,|y|con|de)*\s*(?:la\s+)?(?:clave|palabra)\s*:?\s*(?P<key>\S+)", _vigenere),
    (r"(?:cifrado\s+(?:de\s+)?)?vigenere\s+(?:de\s+)?(?P<t>.+?)\s+con\s+(?:la\s+)?clave\s*:?\s*(?P<key>\S+)", _vigenere),
    (r"(?:cifra(?:r|do)?\s+(?:con\s+)?)?rsa\s*(?:con|:|,)?\s*(?P<data>.+)", _rsa),
    (r"diffie\s*(?:-|y|\s)\s*hellman\s*(?:con|:|,)?\s*(?P<data>.+)", _diffie),
    (r"(?:halla |calcula )?(?:el )?(?:codigo )?crc\s+(?:de\s+)?(?:l?mensaje\s+)?(?P<m>[01][01 ]*)\s+con\s+(?:el\s+)?(?:polinomio\s+)?(?:generador\s+)?(?P<g>[01][01 ]*)", _crc),
    (r"(?:la )?distancia de hamming\s+(?:entre|de)\s+(?P<a>[01]+)\s*(?:y|a|,)\s*(?P<b>[01]+)", _distance),
    (r"(?:halla |calcula |construye )?(?:el )?(?:codigo|arbol|codificacion)?\s*(?:de )?huffman\s*(?:de|para|con|:)?\s*(?P<data>.+)", _huffman),
)]


def tools(raw: str, clean) -> list[Guess]:
    """Se lee lo escrito tal cual, antes de poner en limpio las fórmulas: en {1,2} la coma separa y en «HOLA» no hay ningún producto."""
    from academic_core.application.math_catalog import plain

    t = re.sub(r"\s+", " ", raw).strip(" ¿?¡!.\t")
    low = plain(t)
    if len(low) != len(t) or len(t) > 400:
        return []
    for pattern, build in _RULES:
        if m := pattern.fullmatch(low):
            pieces = {k: t[m.start(k):m.end(k)].strip() for k, v in m.groupdict().items() if v is not None}
            if found := [x for x in build(pieces | {"clean": clean}) if readable(x.entry)]:
                return found
    return []


__all__ = ["tools"]
