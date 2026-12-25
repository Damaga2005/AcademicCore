# SPDX-License-Identifier: MIT
"""Medias que se mueven: la nota que falta, la media al entrar uno más, pesos en porcentaje, tablas «2 (5 veces)», lo que se gana de media en un juego, una moneda trucada y valores críticos de la t.

Si sobra un número o la frase dice algo más, no se propone nada.
"""

from __future__ import annotations

import re
from fractions import Fraction

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import Guess

_V = r"-?\d+(?:[.,]\d+)?"
_K = {"un": 1, "una": 1, "uno": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10}
_C = r"(?:\d+|" + "|".join(_K) + ")"
_LIST = rf"{_V}(?:(?:\s*[,;]\s+|\s*;\s*|,(?=\d+,|\d+ (?:y|e) )|\s+(?:y|e)\s+){_V})+"


def _p(t: str) -> str:
    v = t.replace(",", ".")
    return f"({v})" if v.startswith("-") else v


def _k(t: str) -> int:
    return _K.get(t) or int(t)


def _nums(t: str) -> list[str]:
    parts = re.split(r"\s*;\s*|\s*,\s+|\s+(?:y|e)\s+" + ("" if ";" in t or ", " in t else r"|,"), t.strip())
    return [v.strip().replace(",", ".") for v in parts if v.strip()]


def _missing(t: str) -> list[Guess]:
    """«la media de 5 números es 8. Si cuatro de ellos son 6, 7, 9 y 10, ¿cuál es el quinto?»; «tengo un 5, un 6 y un 7; ¿qué nota necesito para que la media sea 7?»."""
    m = re.search(rf"\bmedia (?:aritmetica )?de (?P<n>{_C}) (?:numeros|notas|datos|valores|examenes) (?:es|vale|son) (?:de )?(?P<m>{_V})\b", t)
    if m:
        rest = t[:m.start()] + " " + t[m.end():]
        d = re.search(rf"(?:(?P<k>{_C}) de (?:ellos|ellas|los numeros|las notas) (?:son|valen)|(?:los|las) (?:otros |otras )?(?P<j>{_C}) (?:primer[oa]s )?(?:son|valen))\s*:?\s*(?P<l>{_LIST})", rest)
        if not d:
            return []
        data, n, mean = _nums(d["l"]), _k(m["n"]), m["m"]
        left = rest[:d.start()] + " " + rest[d.end():]
        if len(data) != _k(d["k"] or d["j"]) or n != len(data) + 1:
            return []
    else:
        a = re.search(rf"\b(?:notas?|sacado|tengo|tiene|saca)\b[^\d¿?]*?(?P<l>(?:un )?{_V}(?:(?:\s*,\s*|\s+(?:y|e)\s+)(?:un )?{_V})+)", t)
        b = re.search(rf"\bpara (?:que )?(?:(?:la |su |mi )?(?:nota )?media (?:sea|salga|llegue a)|tener (?:una |de )?media(?: de)?|sacar (?:una |de )?media(?: de)?)(?: de| un)* (?P<m>{_V})\b", t)
        if not a or not b or a.end() > b.start() and b.end() > a.start() or not re.search(r"\bque (?:nota|calificacion)\b|\bcuanto\b", t):
            return []
        data, mean = _nums(a["l"].replace("un ", "")), b["m"]
        n, left = len(data) + 1, t.replace(a[0], " ").replace(b[0], " ")
    if re.search(r"\d|%|\b(?:pes[oa]s?|pondera\w*|mediana|varianza)\b", left):
        return []
    return [Guess("evaluar", f"{n}*{_p(mean)}-({'+'.join(map(_p, data))})", f"Entre los {n} tienen que sumar {n} por la media; se quita lo que ya suman")]


def _joined(t: str) -> list[Guess]:
    """La media cuando entra uno más, o al juntar dos grupos."""
    group = r"(?P<{0}>\d+) (?:alumn[oa]s|personas|chic[oa]s|datos|numeros|estudiantes|trabajadores|jugadores|hombres|mujeres)"
    if m := re.search(rf"\b(?:nota |edad |altura |peso |sueldo )?media de {group.format('n')} es (?:de |un )?(?P<m>{_V})(?: \w+)?,? (?:y|si) (?:entra|llega|se une|se anade|se incorpora) (?:un[oa]?|otr[oa])(?: (?:mas|nuev[oa]|alumn[oa]|persona|dato|numero))*(?: (?:con|de|que (?:tiene|saca|mide|pesa)))? (?:un |una nota de )?(?P<x>{_V})\b", t):
        n, k = int(m["n"]), 1
        text, total = f"({n}*{_p(m['m'])}+{_p(m['x'])})/{n + 1}", n + k
    elif m := re.search(rf"\b{group.format('n')}[^.;\d]*? media (?:es |de |es de )?(?P<m>{_V})\b[^.;\d]*?(?:,| y) (?:las |los |la |el |la media de |de )*{group.format('k')}[^.;\d]*? (?:media )?(?:es |de |es de |un )*(?P<x>{_V})\b", t):
        n, k = int(m["n"]), int(m["k"])
        text, total = f"({n}*{_p(m['m'])}+{k}*{_p(m['x'])})/{n + k}", n + k
    elif m := re.search(rf"\bmedia de (?:l[oa]s )?{group.format('n')} es (?:de |un )?(?P<m>{_V})(?: \w+)?,? (?:y|mientras que|pero) (?:la (?:media |nota media )?)?de (?:l[oa]s )?(?:otr[oa]s )?{group.format('k')} (?:es )?(?:de |un )?(?P<x>{_V})\b", t):
        n, k = int(m["n"]), int(m["k"])
        text, total = f"({n}*{_p(m['m'])}+{k}*{_p(m['x'])})/{n + k}", n + k
    else:
        return []
    left = t[:m.start()] + " " + t[m.end():]
    if re.search(r"\d", left) or not re.search(r"\bmedia\b", left):
        return []
    return [Guess("evaluar", text, f"Se suman los totales y se reparte entre {total}")]


def _weighted(t: str) -> list[Guess]:
    m = re.fullmatch(rf".*?\b(?:notas?|media(?: ponderada)? de|valores)\s*:?\s*(?P<l>{_LIST})\s*,?\s*(?:con|y|que cuentan|que valen)\s+(?:un[oa]s? |los )?(?:pesos?(?: de| del?)?|ponderacion(?:es)?(?: de)?)?\s*(?:el |un )?(?P<w>{_V}\s*%(?:\s*(?:,|;|y)\s*(?:el |un )?{_V}\s*%)+)(?P<r>.*)", t)
    if not m or re.search(r"\d", m["r"]):
        return []
    data, w = _nums(m["l"]), [v.replace(",", ".") for v in re.findall(rf"({_V})\s*%", m["w"])]
    if len(data) != len(w) or sum(map(Fraction, w)) != 100:
        return []
    return [Guess("estadistica", {"datos": data, "pesos": w}, "Una media con pesos, que suman el 100 %")]


def _times(t: str) -> list[Guess]:
    """«1 (3 veces), 2 (5 veces), 3 (2 veces). Media y moda»."""
    rows = re.findall(rf"(?<![\d.,])({_V})\s*(?:\(|:|sale |aparece |se repite )\s*(\d+) vec(?:es|e|z)\s*\)?", t)
    left = re.sub(rf"(?<![\d.,]){_V}\s*(?:\(|:|sale |aparece |se repite )\s*\d+ vec(?:es|e|z)\s*\)?", " ", t)
    asked = re.findall(r"\b(moda|mediana|media|varianza)\b", left)
    if len(rows) < 2 or re.search(r"\d", left) or not asked:
        return []
    entry = {"datos": [x.replace(",", ".") for x, _n in rows], "frecuencias": [int(n) for _x, n in rows]}
    return [Guess("estadistica", entry | ({"pide": {"varianza": "varianza (n)"}.get(asked[0], asked[0])} if len(set(asked)) == 1 else {}), "Unos datos con las veces que sale cada uno")]


_EVENTS = {"cara": (1, 2), "cruz": (1, 2), "par": (3, 6), "impar": (3, 6), "primo": (3, 6)}


def _game(t: str) -> list[Guess]:
    """«si sale par gano 3 € y si sale impar pierdo 2 €. ¿Cuál es la ganancia esperada?» con un dado o una moneda."""
    if not re.search(r"\b(?:dado|moneda)\b", t) or re.search(r"\b(?:dos|tres|trucad\w|cargad\w|dados|monedas|veces)\b", t) or not re.search(r"\b(?:ganancia|beneficio|esperanza|de media|esperad[oa]|juego (?:es )?justo|cuanto (?:se )?gan)", t):
        return []
    die = bool(re.search(r"\bdado\b", t))
    rows = list(re.finditer(r"\b(?:si (?:sale|saca|sacas|saco) |con |sale )(?:un |una )?(?P<e>cara|cruz|par|impar|primo|[1-6](?: (?:o|y|u) [1-6])?)\s*,?\s*(?:se )?(?P<s>gan\w+|pierd\w+|pag\w+|cobr\w+|recib\w+) (?P<v>\d+(?:[.,]\d+)?)", t))
    other = re.search(r"\b(?:en (?:otro caso|caso contrario|los demas casos)|si no)\s*,?\s*(?:se )?(?P<s>gan\w+|pierd\w+|pag\w+|cobr\w+|recib\w+) (?P<v>\d+(?:[.,]\d+)?)", t)
    left = t
    for m in (*rows, *([other] if other else [])):
        left = left.replace(m[0], " ")
    if not rows or re.search(r"\d", left):
        return []
    sides: set = set()
    parts = []
    for m in rows:
        e = m["e"]
        those = {e} if e in ("cara", "cruz") else {2, 4, 6} if e == "par" else {1, 3, 5} if e == "impar" else {2, 3, 5} if e == "primo" else {int(v) for v in re.findall(r"\d", e)}
        if (e in ("cara", "cruz")) == die or those & sides:
            return []
        sides |= those
        parts.append((len(those), m["s"], m["v"]))
    whole = 6 if die else 2
    if other:
        parts.append((whole - len(sides), other["s"], other["v"]))
    elif len(sides) != whole:
        return []                                                # no se dice qué pasa en los demás casos
    text = "+".join(f"{k}/{whole}*({'-' if s.startswith(('pierd', 'pag')) else ''}{v.replace(',', '.')})" for k, s, v in parts if k)
    return [Guess("evaluar", text, "Lo que se gana de media: cada premio por su probabilidad (lo que se pierde, restando)")]


def _loaded_coin(t: str) -> list[Guess]:
    from academic_core.application.math_phrases_chance import _event, _law_guess

    m = re.search(r"\bmoneda (?:esta )?(?:trucada|cargada)?\b[^.;]*?\b(?P<s>cara|cruz) (?:es |con probabilidad |el |un |tiene probabilidad |de |con )*(?P<p>\d+(?:[.,]\d+)?(?:/\d+)?)\s*(?P<pc>%|por ciento)?(?: de las veces)?", t)
    n = re.search(rf"\b(?:se (?:tira|lanza)|(?:tiramos|lanzamos|tiro|lanzo)|al (?:tirar|lanzar)(?:la)?|si se (?:tira|lanza))(?: la moneda)? (?P<n>{_C}) veces\b|\ben (?P<k>{_C}) (?:tiradas|lanzamientos)\b", t)
    if not m or not n:
        return []
    p = Fraction(m["p"].replace(",", ".")) / (100 if m["pc"] else 1)
    q = re.search(r"\bprobabilidad de (?!cara es|cruz es)(?:que (?:salgan?|haya) |obtener |sacar )?(?P<q>.+)$", t[m.end():])
    left = t[:m.start()] + " " + t[m.end():]
    left = left.replace(n[0], " ")
    if not q or not 0 < p < 1:
        return []
    asked = q["q"].replace(n[0], " ")
    side = re.search(r"\b(caras?|cruz|cruces)\b", asked)
    count = _k(n["n"] or n["k"])
    e = _event(asked, True, count)
    if not side or not e or re.search(r"\d", e[1]) or re.search(r"\d", left.replace(q["q"], " ").replace(asked, " ")):
        return []
    good = p if side[1].startswith("cara") == (m["s"] == "cara") else 1 - p
    return _law_guess("binomial", {"n": count, "p": str(good)}, e[0], f"Tiradas independientes con probabilidad {good}: una binomial")


def _t_value(t: str) -> list[Guess]:
    m = re.fullmatch(r"(?=.*\bt\b)(?=.*student|.*\bcritic)(?:.*?)\b(?P<g>\d+) (?:grados de libertad|g\.? ?l\.?)(?P<r>.*?)(?P<c>\d+(?:[.,]\d+)?)\s*%(?P<z>.*)", t)
    if not m or not re.search(r"\bcritico\b", t) or re.search(r"\d", t[:m.start("g")] + m["r"] + m["z"]):
        return []
    c = Fraction(m["c"].replace(",", ".")) / 100
    one = bool(re.search(r"\b(?:una cola|unilateral)\b", t))
    if not Fraction(1, 2) < c < 1:
        return []
    p = c if one else (1 + c) / 2
    return [Guess("tabla_estadistica", {"ley": "t", "p": f"{float(p):.10g}", "gl": int(m["g"])}, f"El valor crítico de la t que deja dentro el {m['c']} %, " + ("con una sola cola" if one else "repartiendo lo que falta entre las dos colas"))]


_READERS = (_missing, _joined, _weighted, _times, _game, _loaded_coin, _t_value)


def _read(g: dict) -> list[Guess]:
    t = re.sub(r"\s+", " ", plain(g["all"]).replace("¿", " ")).strip(" .?")
    return next((out for read in _READERS if (out := read(t))), [])


RULES = ((r"(?P<all>.*\d.*)", _read),)

__all__ = ["RULES"]
