# SPDX-License-Identifier: MIT
"""Problemas de probabilidad contados: urnas, dados, cartas, «el 60 % aprueba, se eligen 5…», «el peso sigue una normal de media 70…».

Se lee solo lo que se entiende entero: si sobra un número, si lo que se pregunta no es lo mismo de lo que se da el porcentaje o si hay
una condición que no se sabe tratar, no se propone nada. Más vale decir que no se entiende que contestar otra pregunta.
"""

from __future__ import annotations

import re
from fractions import Fraction

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import Guess
from academic_core.application.math_phrases_samples import packs, rightly
from academic_core.application.math_phrases_medical_tests import medical_test
from academic_core.application.math_phrases_several_groups import several_groups
from academic_core.application.math_phrases_tree import machines, two_groups
from academic_core.application.math_phrases_words import ASK, content, num, stem

_WORDS = {"un": 1, "una": 1, "uno": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10, "doce": 12}
_K = r"(?:\d+|un|una|uno|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|doce)"
_V = r"-?\d+(?:[.,]\d+)?(?:/\d+)?"


def _int(text: str) -> int:
    return _WORDS.get(text, int(text) if text.isdigit() else -1)


def _clear(t: str) -> bool:
    """«1.500» puede ser mil quinientos o uno y medio: no se adivina."""
    return not re.search(r"(?<![\d.,])[1-9]\d{0,2}[.]\d{3}(?!\d)", t)


def _question(t: str) -> tuple[str, str] | None:
    """(los datos, lo que se pregunta): lo último que empieza por «probabilidad de»."""
    found = list(re.finditer(ASK, t))
    if not found:
        return None
    a = found[-1]
    rest = t[a.end():]
    cut = re.search(r"[.;?](?!\d)|,?\s+(?:si|sabiendo que|cuando|al(?! menos)|con) (?=.*\d)", rest)
    asked, after = (rest[:cut.start()], rest[cut.start():]) if cut else (rest, "")
    return f"{t[:a.start()]} . {after}", asked


_COMPARE = (
    (rf"entre (?P<a>{_V})(?: \w+)? y (?P<b>{_V})", lambda m: f"{num(m['a'])}<X<{num(m['b'])}"),
    (rf"(?:mas|mayor(?:es)?|superior(?:es)?|por encima|arriba)\s+(?:de|que|del?|a)\s+(?:una? )?(?P<a>{_V})", lambda m: f"X>{num(m['a'])}"),
    (rf"(?:menos|menor(?:es)?|inferior(?:es)?|por debajo|abajo)\s+(?:de|que|del?|a)\s+(?:una? )?(?P<a>{_V})", lambda m: f"X<{num(m['a'])}"),
    (rf"super(?:en?|an?)\s+(?:los |las |el |la )?(?P<a>{_V})", lambda m: f"X>{num(m['a'])}"),
    (rf"(?:al menos|como minimo|por lo menos|minimo)\s+(?P<a>{_V})", lambda m: f"X>={num(m['a'])}"),
    (rf"(?:como mucho|como maximo|a lo sumo|maximo)\s+(?P<a>{_V})", lambda m: f"X<={num(m['a'])}"),
    (rf"(?P<a>{_V})(?: \w+)? o mas", lambda m: f"X>={num(m['a'])}"),
    (rf"(?P<a>{_V})(?: \w+)? o menos", lambda m: f"X<={num(m['a'])}"),
)


def _event(asked: str, counts: bool, n: int | None = None) -> tuple[str, str] | None:
    """(el suceso sobre X, lo que queda de la frase). Con ``counts`` valen «dos», «ninguno» y un número suelto."""
    q = re.sub(r"\bno\b(?=.*\b(?:ningun[oa]?|nadie)\b)", " ", asked)
    if counts:
        q = re.sub(r"\b(dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|doce)\b", lambda m: str(_WORDS[m[1]]), q)
        q = re.sub(r"(menos|minimo|maximo|mucho|sumo|de|que|exactamente|solo|justo) (?:un|una|uno)\b", r"\1 1", q)
    for pattern, build in _COMPARE:
        if m := re.search(rf"\b{pattern}", q):
            if counts and "<X<" in build(m):                    # «entre 2 y 4 aprobados» los incluye
                return build(m).replace("<", "<="), q[:m.start()] + " " + q[m.end():]
            return build(m), q[:m.start()] + " " + q[m.end():]
    if not counts:
        return None
    if m := re.search(r"\b(?:ningun[oa]?|nadie|0)\b", q):
        return "X=0", q[:m.start()] + " " + q[m.end():]
    if m := re.search(r"\b(?:algun[oa]?s?|alguien)\b", q):
        return "X>=1", q[:m.start()] + " " + q[m.end():]
    if n is not None and (m := re.search(rf"\b(?:tod[oa]s(?: (?:ellos|ellas))?|l[oa]s {n})\b", q)):
        return f"X={n}", q[:m.start()] + " " + q[m.end():]
    if len(found := list(re.finditer(r"(?:\b(?:exactamente|justo|solo|solamente) )?\b(?P<k>\d+|un|una|uno)\b", q))) == 1:
        m = found[0]
        return f"X={_int(m['k'])}", q[:m.start()] + " " + q[m.end():]
    return None


def _law_guess(dist: str, pars: dict, event: str, why: str) -> list[Guess]:
    return [Guess("variable_aleatoria", {"dist": dist, "parametros": pars, "suceso": f"P({event})"}, why)]


# -- normal y exponencial
def _continuous(t: str) -> list[Guess]:
    t = re.sub(r"\b(?:aprueba[ns]?|se aprueba|aprobar) con (?:un |una nota de )?(\d+(?:[.,]\d+)?)\b", r"mas de \1", t)      # en una continua, «5 o más» y «más de 5» son lo mismo
    is_normal = "normal" in t or re.search(r"\bn\s*\(\s*[-\d]", t)
    if not is_normal and "exponencial" not in t or "aproxima" in t:
        return []
    whole, known = t, re.search(r"\bsabiendo que\s+([^.;?]*)", t)
    t = t[:known.start()] + " " + t[known.end():] if known else t
    split = _question(t)
    data, asked = split or (t, "")
    pars: dict[str, str] = {}
    used = 0
    if is_normal:
        if m := re.search(rf"\bn\s*\(\s*({_V})\s*[,;]\s*({_V})\s*(\^?2|²)?\s*\)", data):
            pars, used = {"mu": num(m[1]), "sigma": num(m[2])}, 2 + (m[3] == "^2")
        else:
            mean = re.search(rf"\b(?:media|medi[ao] es|promedio|esperanza)\s*(?:de |es |igual a |= ?|, )*({_V})", data)
            dev = re.search(rf"\b(desviacion(?: tipica| estandar)?|varianza)\s*(?:de |es |igual a |= ?)*({_V})", data)
            if mean and dev:
                pars, used = {"mu": num(mean[1]), "sigma": f"sqrt({num(dev[2])})" if dev[1] == "varianza" else num(dev[2])}, 2
        why = "Una normal: la probabilidad es el área bajo la campana"
    else:
        if m := re.search(rf"\bmedia\s*(?:de |es |igual a |= ?)*({_V})", data):
            pars, used = {"lambda": f"1/({num(m[1])})" if "/" in m[1] or "," in m[1] or "." in m[1] else f"1/{m[1]}"}, 1
        elif m := re.search(rf"\b(?:parametro|lambda|tasa|λ)\s*(?:de |es |igual a |= ?)*({_V})", data):
            pars, used = {"lambda": num(m[1])}, 1
        elif m := re.search(r"\b(?:tiempo|duracion|vida|espera)(?: util| de [a-z]+)* medi[oa](?: de [a-z ]+?)?(?: es| =)? ?(?:de )?(\d+)\b", data):      # «el tiempo medio de espera es 5 minutos»
            pars, used = {"lambda": f"1/{m[1]}"}, 1
        why = "Una exponencial, con λ = 1 entre la media"
    if not pars or len(re.findall(_V, data)) != used:
        return _level(whole) if is_normal else []
    after = ""
    if is_normal and (m := re.search(r"\b(?:media|promedio|[a-z]+ medi[ao])\s+(?:muestral )?(?:de )?(?:una muestra de |una muestra aleatoria de |las |los |esas |esos )*(\d+)\s", asked)) and "/" not in pars["sigma"]:
        pars["sigma"] = f"({pars['sigma']})/sqrt({m[1]})"
        asked, why = asked[:m.start()] + " " + asked[m.end():], f"La media de {m[1]} valores también es normal, con la desviación entre √{m[1]}"
    if known:
        k = _event(known[1], False)
        if k is None or re.search(r"\d|\bno\b", k[1]) or "<X<" in k[0]:
            return []
        after = f"|{k[0]}"
        why += "; condicionada a lo que ya se sabe"
    if not asked or re.search(r"\b(?:no|sabiendo|si)\b", asked) or (e := _event(asked, False)) is None or re.search(r"\d", e[1]):
        return []
    return _law_guess("normal" if is_normal else "exponencial", pars, e[0] + after, why)


def _continuous_pars(t: str) -> tuple[dict, str] | None:
    """({mu, sigma}, el resto de la frase)."""
    if m := re.search(rf"(?:\b[a-z]\s*(?:~|∼|sigue|es)\s*(?:una )?(?:normal )?)?\bn\s*\(\s*({_V})\s*[,;]\s*({_V})\s*\)", t):
        return {"mu": num(m[1]), "sigma": num(m[2])}, t[:m.start()] + " " + t[m.end():]
    if m := re.search(rf"\bnormal\s+(?:de |con )?media\s*(?:de |es |= ?)?({_V})(?: \w+)?\s*(?:,|y|e)?\s*(?:de |con )?(desviacion(?: tipica| estandar)?|varianza)\s*(?:de |es |= ?)?({_V})", t):
        return {"mu": num(m[1]), "sigma": f"sqrt({num(m[3])})" if m[2] == "varianza" else num(m[3])}, t[:m.start()] + " " + t[m.end():]
    if m := re.search(r"\b(?:normal (?:estandar|tipificada)|n\(0\s*,\s*1\))", t):
        return {"mu": "0", "sigma": "1"}, t[:m.start()] + " " + t[m.end():]
    return None


def _level(t: str) -> list[Guess]:
    """«halla k tal que P(X < k) = 0,9», «¿qué peso solo supera el 10 %?»."""
    got = _continuous_pars(t)
    if got is None:
        return []
    pars, rest = got
    why = "El valor que deja esa probabilidad a un lado"
    if m := re.search(rf"p\s*\(\s*(?P<e>[^()]+)\)\s*=\s*(?P<p>{_V})\s*(?P<pc>%)?", rest):
        e = re.sub(r"\s", "", m["e"]).replace("≤", "<=").replace("≥", ">=")
        left = rest[:m.start()] + rest[m.end():]
        if re.search(r"\d", left) or not (n := re.search(r"(?<![a-z])([a-wyz])(?![a-z])", e.replace("x", " "))):
            return []
        p = num(m["p"]) if not m["pc"] else f"{float(num(m['p'])) / 100:.10g}"
        return [Guess("variable_aleatoria", {"dist": "normal", "parametros": pars, "busca": f"P({e.replace('x', 'X')})={p}", "letra": n[1]}, why)]
    m = re.search(rf"(?P<p>{_V})\s*(?:%|por ciento)", rest)
    if not m or re.search(r"\d", rest[:m.start()] + rest[m.end():]):
        return []
    p = f"{float(num(m['p'])) / 100:.10g}" if "/" not in m["p"] else ""
    right = re.search(r"(?:supera(?:do por|n)?|por encima|\bmas (?:alt|pesad|grande|rapid|list)|mejor(?:es)?|mayor(?:es)?)", rest)
    under = re.search(r"(?:por debajo|no supera|menor(?:es)?|mas (?:baj|ligero|pequen|lent)|peor(?:es)?)", rest)
    if not p or not 0 < float(p) < 1 or bool(right) == bool(under) or not re.search(r"\b(?:que|cual)\b", rest):
        return []
    return [Guess("variable_aleatoria", {"dist": "normal", "parametros": pars, "busca": f"P(X{'>' if right else '<'}k)={p}", "letra": "k"}, why)]


# -- binomial
_TAKE = (r"(?:(?:se |si |al )*(?:elig\w+|elegi\w*|escog\w+|tom\w+|selecciona\w*|lanz\w+|extra\w+|tir[ao]\w*|fabrica\w*|compr\w+|examina\w*|jueg\w+|jugar?\w*|analiza\w*|pregunta\w*|encuesta\w*|respond\w+|contesta\w*|plant\w+|repit\w+|observa\w*|revis\w+|dispar\w+|hac\w+|realiza\w*|entrevista\w*|pasan|circulan|acuden|viajan|llaman|nacen)"
         r"|muestra de|grupo de|lote de|de entre)\s+(?:al azar\s+|aleatoriamente\s+)?(?:a )?(?:una? (?:muestra|grupo|lote|total|caja|clase|familia) (?:de |con ))?")


def _binomial(t: str) -> list[Guess]:
    split = _question(t)
    if split is None or re.search(r"\b(?:sabiendo|baraja|urna|bolsa|caja|poisson|normal|exponencial|monedas?|dados?|respectivamente|resto)\b", t):
        return []
    data, asked = split
    if m := re.search(rf"(?P<p>{_V})\s*(?:%|por ciento)(?: (?:de|del) (?:(?:los|las|sus|la|el) )?(?P<noun>[a-zñ]+))?", data):
        p = f"{float(num(m['p'])) / 100:.10g}" if "/" not in m["p"] else str(Fraction(m["p"]) / 100)
    elif m := re.search(rf"\bprobabilidad (?:de |que )+[^.]*?(?:es|=|sea)\s+(?:de )?(?P<p>{_V})(?P<noun>x{{0}})", data):
        p = num(m["p"])
    else:
        return []
    n = re.search(rf"{_TAKE}(?P<n>{_K})\b(?!\s*(?:%|por ciento))", data[:m.start()] + " # " + data[m.end():])
    if not p or not n or not 0 < _value(p) < 1:
        return []
    sentence = next(s for s in re.split(r"(?<!\d)[.;]|[.;](?!\d)", data) if m[0] in s)
    success = content(sentence.replace(m["p"], " ")) - {stem("probabilidad")}
    size = _int(n["n"])
    e = _event(asked, True, size)
    if e is None or re.search(r"\d", e[1]) or len(re.findall(r"\d+(?:[.,/]\d+)?", data)) != 1 + n["n"].isdigit():
        return []
    noun = {stem(m["noun"])} if m["noun"] else set()
    said = content(e[1]) - noun - content(re.sub(r".*#", "", (data[:m.start()] + " # " + data[m.end():])[n.start():n.end() + 14]))
    negative = [len(re.findall(r"\bno\b", s)) % 2 for s in (sentence, e[1])]
    if not said or not said <= success or re.search(r"\bno\b\W+(?:\w+\W+){0,3}(?:mas|menos|al menos|como)\b", asked):
        return []
    if negative[0] != negative[1]:                               # se da «lo hacen» y se pregunta por los que no lo hacen
        p, before = str(1 - Fraction(p)), p
        return _law_guess("binomial", {"n": size, "p": p}, e[0], f"Se pregunta por lo contrario: su probabilidad es 1 − {before.replace('.', ',')} = {p}. Una binomial")
    return _law_guess("binomial", {"n": size, "p": p}, e[0], f"{size} veces lo mismo, cada una con probabilidad {p.replace('.', ',')}: una binomial")


def _value(text: str) -> float:
    a, _, b = text.partition("/")
    return float(a) / float(b or 1)


def _coins(t: str) -> list[Guess]:
    """Monedas, y un dado varias veces preguntando por una cara."""
    what = re.search(r"\b(?:monedas?|dados?)\b", t)
    if not what or re.search(r"\b(?:suma|trucad[ao]s?|cargad[ao]s?|sabiendo|diferencia|producto|mayor|mayores|menor|menores|par|pares|impar|impares|primo)\b", t):
        return []
    times = re.search(rf"\b(?:una? (?:moneda|dado)[^.,]*?(?P<a>{_K}) veces|(?P<b>{_K}) (?:veces (?:una? )?(?:monedas?|dados?)|monedas|dados)|(?P<c>{_K}) (?:lanzamientos|tiradas)[^.,]*?(?:monedas?|dados?))", t)
    if not times or not (split := _question(t)):
        return []
    n = _int(times["a"] or times["b"] or times["c"])
    asked = split[1] if split[1].strip() not in ("", "que") else re.sub(r"^.*?" + re.escape(times[0]), "", t)                         # «probabilidad de que al tirar un dado 4 veces salga…»
    asked = asked.replace(re.sub(r"^una? (?:moneda|dado)", "", times[0]).strip(), " ")
    if what[0].startswith("moneda"):
        p, side = "1/2", re.search(r"\b(?:caras?|cruz|cruces)\b", asked)
    else:
        p, side = "1/6", re.search(r"\b(?:(?:un|algun|ningun) (?P<n>[1-6])|(?P<w>seises|cincos|cuatros|treses|doses|unos))\b", asked)
        if side:
            asked = asked[:side.start()] + (re.match(r"\w+", side[0])[0] + " " if side["n"] else "") + "cara" + asked[side.end():]
            asked = re.sub(r"\b(?:un|algun|ningun) cara", lambda m: m[0].split()[0] + " cara", asked)
    if what[0].startswith("moneda") and (both := re.search(rf"\b({_K}) caras? y ({_K}) cruz(?:es)?\b|\b({_K}) cruz(?:es)? y ({_K}) caras?\b".replace("cruz(?:es)?", "cru(?:z|ces)"), asked)):
        heads, tails = (_int(both[1]), _int(both[2])) if both[1] else (_int(both[4]), _int(both[3]))
        if heads + tails != n:
            return []
        asked = asked[:both.start()] + f"{heads} caras" + asked[both.end():]
    e = _event(asked, True, n) if side else None
    if e is None or re.search(r"\d", e[1]) or re.search(r"\bno\b", re.sub(r"\bno\b(?=[^.,;]*\bningun)", "", asked)):
        return []
    return _law_guess("binomial", {"n": n, "p": p}, e[0], "Tiradas independientes: una binomial" + (", con la moneda equilibrada" if p == "1/2" else ", con el dado equilibrado"))


# -- Poisson
def _poisson(t: str) -> list[Guess]:
    split = _question(t)
    if split is None or "poisson" not in t and not re.search(r"\b(?:media|promedio)\b", t) or re.search(r"\b(?:normal|exponencial|binomial|sabiendo)\b", t):
        return []
    data, asked = split
    rate = re.search(rf"(?P<m>{_V}) [a-zñ]+(?: [a-zñ]+)?? (?:por|cada|al|a la) (?P<u>segundo|minuto|hora|dia|semana|mes|ano|pagina|metro|kilometro|km|litro)s?\b", data)
    if not rate or len(re.findall(_V, data)) != 1:
        return []
    span = re.search(rf"\b(?:en|durante|por|al|a la)\s+(?P<k>{_K} )?(?:mism[oa] )?{rate['u']}(?:s|es)?\b", asked)
    if not span:
        return []
    k = _int(span["k"].strip()) if span["k"] else 1
    e = _event(asked[:span.start()] + " " + asked[span.end():], True)
    if e is None or re.search(r"\d", e[1]) or re.search(r"\bno\b", asked):
        return []
    mean = num(rate["m"])
    lam = mean if k == 1 else f"{float(mean) * k:.10g}" if "/" not in mean else ""
    return _law_guess("poisson", {"lambda": lam}, e[0], f"Llegadas independientes con media {lam} en ese tiempo: una Poisson") if lam else []


# -- urnas
_COLOUR = {"roj": "rojas", "negr": "negras", "blanc": "blancas", "verd": "verdes", "azul": "azules", "amarill": "amarillas", "naranja": "naranjas", "morad": "moradas", "marron": "marrones", "ros": "rosas", "gris": "grises"}
_COL = r"\b(?P<{0}>roj|negr|blanc|verd|azul|amarill|naranja|morad|marron|ros|gris)(?:as|os|es|a|o|e|s)?\b"
_ORDINAL = {"primera": 0, "segunda": 1, "tercera": 2, "cuarta": 3, "ultima": -1}


def _colour(text: str) -> str:
    return _COLOUR[re.match("|".join(sorted(_COLOUR, key=len, reverse=True)), text)[0]]


def _urn(t: str) -> list[Guess]:
    if not re.search(r"\b(?:urna|bolsa|caja|bombo|saco|cajon|bote)\b", t) or re.search(r"\b(?:dos (?:urnas|bolsas|cajas)|otra (?:urna|bolsa|caja))\b", t):
        return []
    draw = re.search(rf"\b(?:se |si |al |y )*(?:sac\w+|extra\w+|cog\w+|tom\w+)\s+(?:al azar )?(?P<n>{_K})\b(?P<x>[^.;,?]*)", t)
    known = re.search(rf"\b(?:si|sabiendo que) (?:la )(?P<o>primera|segunda|tercera)(?: bola)? (?:es|sea|fue|ha sido|era|salio|ha salido|resulto)(?: de color)? {_COL.format('k')}", t)
    if known:
        t = t[:known.start()] + " " + t[known.end():]
    if re.search(r"\b(?:si (?:la|las|una|al menos|ambas|alguna)|sabiendo|ha sido|resulto|fue)\b", t):
        return []
    split = _question(t)
    if split is None:
        return []
    asked = split[1]
    first = re.split(r"\b(?:se |si |al )*(?:sac\w+|extra\w+|cog\w+|tom\w+)\s|\bprobabilidad\b", t, maxsplit=1)[0] if not t.startswith("probabilidad") and "probabilidad" not in t[:20] else re.split(r"\b(?:urna|bolsa|caja|bombo|saco|cajon|bote)\b", t, maxsplit=1)[-1]
    has = {}
    for m in re.finditer(rf"(?P<k>{_K})\s+(?:(?:bolas?|canicas?|caramelos?|fichas?|calcetines|bolitas?)\s+)?(?:de color(?:es)? |son )?{_COL.format('c')}", first):
        c = _colour(m["c"])
        if c in has:
            return []
        has[c] = _int(m["k"])
    n = _int(draw["n"]) if draw else 1
    if len(has) < 2 or n < 1 or len(re.findall(r"\d+", first)) > len(has):
        return []
    back = bool(re.search(r"\bcon (?:reemplaz\w+|reposicion|devolucion|repeticion)|(?<!sin )devolv\w+|se devuelve|\breponiendo", t))
    kept = bool(re.search(r"\bsin (?:reemplaz\w+|reposicion|devol\w+|repeticion|repon\w+)|a la vez|simultanea", t))
    if back and kept:
        return []
    event = _urn_event(asked, list(has), n)
    if event is None:
        return []
    given = {}
    if known:
        place, colour = _ORDINAL[known["o"]], _colour(known["k"])
        if event["tipo"] != "orden" or place >= n or colour not in has or event["colores"][place] is not None:
            return []
        given = {"sabiendo": [colour if i == place else None for i in range(n)]}
    why = "Una urna: casos favorables entre casos posibles" + ("" if back or kept or n == 1 else "; se cuenta sin devolver las bolas, porque no se dice otra cosa")
    return [Guess("probabilidad", {"calculo": "urna", "bolas": has, "n": n, "reemplazo": back, "suceso": event, **given}, why)]


def _urn_event(q: str, colours: list[str], n: int) -> dict | None:  # noqa: C901 - una forma de preguntar por rama
    q = re.sub(r"\bbolas?\b", " ", re.split(r"\b(?:si se|al sacar|al extraer|sin (?:ree|repo|devo)|con (?:ree|repo|devo))", q)[0])
    q = re.sub(r"\s+", " ", q)
    col = [(_colour(m["c"]), m.start(), m.end()) for m in re.finditer(_COL.format("c"), q)]
    if any(c not in colours for c, _a, _b in col):
        return None
    if re.search(r"\bmismo color|\bcolor igual|\bigual color", q):
        return {"tipo": "mismo"} if not re.search(r"\bno\b", q) else None
    if re.search(r"\b(?:distint|diferent)[oa]s? color|\bcolor(?:es)? (?:distint|diferent)|\buna de cada", q):
        return {"tipo": "distinto"} if ("cada" not in q or n == len(colours)) and not re.search(r"\bno\b", q) else None
    places = [(_ORDINAL[m[1]], m.end()) for m in re.finditer(r"\bla (primera|segunda|tercera|cuarta|ultima)\b", q)]
    if places:
        if len(places) != len(col) or re.search(r"\bno\b|\bo\b", q) or any(p >= n for p, _e in places):
            return None
        out: list[str | None] = [None] * n
        for (p, _e), (c, _a, _b) in zip(places, col, strict=True):
            out[p] = c
        return {"tipo": "orden", "colores": out}
    if len(col) == 2:
        between = q[col[0][2]:col[1][1]]
        if re.search(r"\bo\b", between) or re.search(r"\bno\b|\bal menos|\bcomo mucho", q):
            return None
        ks = [_last_count(q[:col[0][1]]), _last_count(between.replace("otra", "una").replace("la una", "una"))]
        return {"tipo": "reparto", "cuantas": {col[0][0]: ks[0], col[1][0]: ks[1]}} if None not in ks and sum(ks) == n and col[0][0] != col[1][0] else None
    if len(col) != 1:
        return None
    c = col[0][0]
    before = q[:col[0][1]]
    if re.search(r"\bninguna\b", q) or n == 1 and re.search(r"\bno (?:sea|salga|sacar|ser)\b", q):
        return {"tipo": "ninguna", "color": c} if len(re.findall(r"\b(?:ninguna|no)\b", q)) == 1 or "ninguna" in q and "no" not in q.split() else None
    if re.search(r"\bno\b", q):
        return None
    for words, kind in ((r"al menos|como minimo|por lo menos", "al_menos"), (r"como mucho|como maximo|a lo sumo", "como_mucho")):
        if re.search(rf"\b(?:{words})\b", q):
            k = _last_count(before)
            return {"tipo": kind, "color": c, "k": k} if k is not None and k <= n else None
    if re.search(r"\balguna\b", q):
        return {"tipo": "al_menos", "color": c, "k": 1}
    if re.search(r"\b(?:ambas|todas|las (?:dos|tres|cuatro|cinco|\d+))\b", q):
        m = re.search(r"\blas (dos|tres|cuatro|cinco|\d+)\b", q)
        return {"tipo": "todas", "color": c} if (not m or _int(m[1]) == n) and (n == 2 or "ambas" not in q) else None
    k = _last_count(before)
    if n == 1:
        return {"tipo": "todas", "color": c} if k in (None, 1) else None
    return {"tipo": "exactas", "color": c, "k": k} if k is not None and k <= n else None


def _last_count(t: str) -> int | None:
    found = re.findall(rf"\b({_K})\b", t)
    return _int(found[-1]) if found else None


# -- dados
def _dice(t: str) -> list[Guess]:
    m = re.search(rf"\b(?P<n>{_K}) dados?\b", t)
    if not m or re.search(r"\b(?:trucad[ao]s?|cargad[ao]s?|sabiendo|veces|moneda|baraja|no)\b", t):
        return []
    n = _int(m["n"])
    q = re.sub(rf"\b(?:al |se |si se |cuando se )?(?:lanz\w+|tir\w+)(?: a la vez)?(?: a la vez)? {re.escape(m[0])}(?: a la vez| cubicos?| equilibrados?)*", " ", t)
    q = re.sub(rf"\b(?:en|con) {re.escape(m[0])}", " ", q)
    base = {"calculo": "dados", "dados": n}
    why = "Casos favorables entre casos posibles, con los dados distinguidos"
    if n == 1 and re.search(r"\b(?:tiradas|lanzamientos|seguidas|consecutiv\w+)\b", t):      # un dado varias veces no es una tirada
        return []
    if n > 1 and re.search(r"\b(?:mismo (?:numero|resultado|valor)|(?:numeros|resultados|valores|puntuaciones) iguales|dobles?|iguales)\b", q) and not re.search(r"\d", q):
        return [Guess("probabilidad", {**base, "que": "iguales"}, why)]
    if n > 1 and re.search(r"\b(?:(?:numeros|resultados|valores|puntuaciones) (?:distint|diferent)[oa]s|todos (?:distintos|diferentes))\b", q) and not re.search(r"\d", q):
        return [Guess("probabilidad", {**base, "que": "distintos"}, why)]
    what = next((k for k, w in (("suma", r"\bsum(?:a|en|ar)\b"), ("producto", r"\bproducto\b"), ("diferencia", r"\bdiferencia\b"), ("mayor", r"\bel mayor\b"), ("menor", r"\bel menor\b")) if re.search(w, q)), "suma" if n == 1 else None)
    if what is None or n == 1 and re.search(r"\b(?:producto|diferencia)\b", q):
        return []
    rest = re.sub(r"\bel (?:mayor|menor)\b", " ", q) if what in ("mayor", "menor") else q
    if k := re.search(r"\b(\d+)(?: o (?:de |sea |sume )?(\d+))\b(?! (?:mas|menos))", rest):          # «7 o 11»
        others = rest[:k.start()] + rest[k.end():]
        return [Guess("probabilidad", {**base, "que": what, "signo": "uno_de", "valor": [int(k[1]), int(k[2])]}, why)] if not re.search(r"\d|\b(?:mas|menos|mayor|menor|par|impar|primo|o|multiplo|entre)\b", others) else []
    if k := re.search(r"\bmultiplos? de (\d+|dos|tres|cuatro|cinco|seis)\b", rest):
        return [Guess("probabilidad", {**base, "que": what, "signo": "multiplo", "valor": _int(k[1])}, why)] if len(re.findall(r"\d", rest)) <= k[1].isdigit() else []
    e = _event(rest, False)
    if e is None and (k := re.fullmatch(r"\D*?(\d+)\D*", rest)):
        e = f"X={k[1]}", ""
    if e is not None:
        s = re.fullmatch(r"X(<=|>=|<|>|=)(\d+)", e[0])
        return [Guess("probabilidad", {**base, "que": what, "signo": s[1], "valor": int(s[2])}, why)] if s and not re.search(r"\d|\b(?:par|impar|primo|o)\b", e[1]) else []
    kinds = re.findall(r"\b(par|impar|primo)\b", rest)
    return [Guess("probabilidad", {**base, "que": what, "signo": kinds[0]}, why)] if len(kinds) == 1 and not re.search(r"\d", rest) else []


# -- una carta
_CARD = {"as": "as", "rey": "rey", "sota": "sota", "caballo": "caballo", "oro": "oros", "oros": "oros", "copa": "copas", "copas": "copas", "espada": "espadas", "espadas": "espadas", "basto": "bastos", "bastos": "bastos", "figura": "figura",
         "corazon": "corazones", "corazones": "corazones", "diamante": "diamantes", "diamantes": "diamantes", "pica": "picas", "picas": "picas", "trebol": "tréboles", "treboles": "tréboles", "roja": "roja", "negra": "negra", "reina": "Q", "dama": "Q", "jota": "J"}


def _card(t: str) -> list[Guess]:
    if not re.search(r"\b(?:baraja|naipe)\b", t) or re.search(r"\b(?:sabiendo|no|ni|dos|tres|cuatro|cinco|cartas (?!de una)|(?:[2-9]|\d\d) cartas)\b", re.sub(r"\b(?:40|52|48) cartas\b", " ", t)):
        return []
    deck = 52 if re.search(r"\b(?:francesa|inglesa|poker|52)\b", t) else 40 if re.search(r"\b(?:espanola|40)\b", t) else 0
    q = re.sub(r"\b(?:de |en )?(?:una |la )?(?:baraja|naipe)(?: (?:espanola|francesa|inglesa|de poker))?(?: de)?(?: \d+(?: cartas)?)?", " ", t)
    traits = re.findall(rf"\b({'|'.join(_CARD)}|[2-9]|10)\b", q)
    if re.search(r"\d", re.sub(r"\b(?:[2-9]|10)\b", " ", q)) or not 1 <= len(traits) <= 2:
        return []
    names = [_CARD.get(v, v) for v in traits]
    if not deck:
        deck = 52 if set(names) & {"corazones", "diamantes", "picas", "tréboles", "Q", "J", "roja", "negra"} else 40
        said = f", con la baraja de {deck} porque no se dice cuál"
    else:
        said = ""
    join = "y"
    if len(names) == 2:
        middle = q[q.index(traits[0]) + len(traits[0]):q.rindex(traits[1])]
        if re.search(r"\bo\b", middle):
            join = "o"
        elif not re.search(r"\by\b|\bde\b|^\s*$", middle):
            return []
    return [Guess("probabilidad", {"calculo": "carta", "baraja": deck, "rasgos": names, "junta": join}, f"Casos favorables entre casos posibles{said}")]


_HOW_MANY = {"dos": 2, "tres": 3, "cuatro": 4}
_SUITS = {"oros": 10, "copas": 10, "espadas": 10, "bastos": 10, "corazones": 13, "diamantes": 13, "picas": 13, "treboles": 13}


def _cards(t: str) -> list[Guess]:
    """«Al sacar dos cartas, que las dos sean oros»: todas iguales; sin devolver, salvo que se diga."""
    t = re.sub(r"\b([234]) (?=cartas|naipes)", lambda m: {"2": "dos", "3": "tres", "4": "cuatro"}[m[1]] + " ", t)
    t = re.sub(rf"\b(sacar|saco|sacamos|extraer) (dos|tres|cuatro) ({'|'.join(_SUITS)}|ases|reyes|figuras|rojas|negras)(?: seguid[oa]s)?\b", r"\1 \2 cartas y que sean \3", t)
    m = re.search(r"\b(?:sacar|extraer|sacan|extraen|saco|sacamos|coger|cogen|robar|elegir) (dos|tres|cuatro) (?:cartas|naipes)\b", t)
    if not m or not re.search(r"\bbaraja\b", t):
        return []
    n = _HOW_MANY[m[1]]
    deck = 52 if re.search(r"\b(?:francesa|inglesa|poker|52)\b", t) else 40 if re.search(r"\b(?:espanola|40)\b", t) else 0
    ask = re.search(rf"(?:\bsean?|\bsalgan|\bsacar|\bobtener) (?:(?:las )?{m[1]}|ambas|todas|las {m[1]})?(?: cartas)?(?: sean| de)? ?({'|'.join(_SUITS)}|ases|reyes|figuras|rojas|negras)\b", t)
    left = re.sub(r"\bde (?:40|52)(?: cartas)?\b", " ", t)
    if not deck or not ask or re.search(r"\d", left) or re.search(r"\b(?:o|ni|no|alguna|menos|sabiendo|una|primera|segunda|distint[oa]s?|mism[oa]|exactamente|solo)\b", re.sub(r"\buna baraja\b|\b(?:sin|con) (?:devolver(?:la|las)?|reemplazamiento|devolucion|reposicion)\b|\buna a una\b", " ", t)):
        return []
    if len(re.findall(rf"\b(?:{'|'.join(_SUITS)}|ases|reyes|figuras|rojas|negras)\b", t)) != 1:
        return []
    what = ask[1]
    if (what in ("oros", "copas", "espadas", "bastos")) and deck != 40 or what in ("corazones", "diamantes", "picas", "treboles", "rojas", "negras") and deck != 52:
        return []
    good = _SUITS.get(what) or {"ases": 4, "reyes": 4, "figuras": 12, "rojas": 26, "negras": 26}[what]
    back = bool(re.search(r"\bcon (?:devolucion|reemplazamiento|reposicion)\b|\bdevolviendo", t))
    return [Guess("evaluar", "*".join(f"{good - (0 if back else i)}/{deck - (0 if back else i)}" for i in range(n)), f"Una carta detrás de otra: hay {good} de {deck}" + (", y cada carta se devuelve" if back else ", y cada vez queda una menos (sin devolverlas)"))]


# -- Bayes con palabras
_READERS = (rightly, packs, _urn, _card, _cards, _dice, _coins, machines, two_groups, several_groups, medical_test, _continuous, _poisson, _binomial)


_EACH = {"veinte": 20, "cien": 100, "mil": 1000}


def _of_each(m: re.Match) -> str:
    """«una de cada veinte piezas es» → «el 5 % de las piezas es»; «uno de cada tres», el 100/3 %."""
    p = Fraction(_int(m[1]), _EACH.get(m[2]) or _int(m[2])) * 100
    written = f"{float(p):.10g}"
    return f"el {written if Fraction(written) == p else p} % de los " if 0 < p < 100 else m[0]


def _story(g: dict) -> list[Guess]:
    t = re.sub(r"\s+", " ", plain(g["all"]).replace("¿", " ").replace("≤", "<=").replace("≥", ">=")).strip()
    if not _clear(t):
        return []
    t = re.sub(r"\b(una|uno|dos|tres|cuatro|cinco|\d+) de cada (\d+|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|veinte|cien|mil) (?:de )?(?=[a-zñ]{4,} )", _of_each, t)
    for read in _READERS:
        if out := read(t):
            return out
    return _level(t)


RULES = (
    (r"(?P<all>.*\b(?:probabilidad|porcentaje|proporcion|normal|tanto por ciento)\b.*)", _story),
    (r"(?P<all>.*n\s*\(\s*-?\d.*p\s*\(.*)", _story),
)

__all__ = ["RULES"]
