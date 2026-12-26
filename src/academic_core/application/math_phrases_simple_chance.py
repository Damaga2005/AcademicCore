# SPDX-License-Identifier: MIT
"""Probabilidad de las primeras lecciones: un grupo con unos y otros, la carta de la que ya se sabe algo, tres monedas y su espacio muestral, comparar dos sumas de dados, la ruleta, las palabras que salen de unas letras."""

from __future__ import annotations

import re
from fractions import Fraction

from academic_core.application.math_phrases_base import Guess
from academic_core.application.math_phrases_chance import _CARD, _K, _V, _event, _int, _law_guess
from academic_core.application.math_phrases_discrete import _anagrams
from academic_core.application.math_phrases_words import num

_LAPLACE = "Casos favorables entre casos posibles"
_ONE = r"(?:elig|elij|coj|escog|escoj|tom|sac|extra|cog|seleccion|llam|pregunt)\w*"
#: quien no es una cosa es la otra
_OTHER = (("chico", "chica"), ("nino", "nina"), ("hombre", "mujer"), ("varon", "mujer"), ("alumno", "alumna"), ("aprob", "suspen"), ("defectuos", "buen"), ("fundid", "funcion"), ("fundid", "buen"), ("estropead", "funcion"), ("defectuos", "funcion"), ("par", "impar"))


def _root(word: str) -> str:
    return re.sub(r"(?:es|s)$", "", word) if len(word) > 4 else word


def _same(a: str, b: str) -> bool:
    return _root(a) == _root(b) or len(b) > 6 and _root(a)[:6] == _root(b)[:6] and a[-1:] == b[-1:]


def _opposite(a: str, b: str) -> bool:
    return any(a.startswith(x) and b.startswith(y) or a.startswith(y) and b.startswith(x) for x, y in _OTHER) and not _same(a, b)


def _group(t: str) -> list[Guess]:
    """«En una clase de 30 alumnos, 12 son chicos. Se elige uno: ¿que sea chica?»"""
    m = re.search(rf"^(?:en |de )?(?:una?|el|la) [a-zñ]+ (?:de|con|hay|tiene) (\d+) [a-zñ]+(?: de los que| de las que| y)?,? (?:hay )?(\d+)(?: de ell[oa]s)? (?:son |estan |han )?(?:de )?([a-zñ]+)\W+(?:si )?(?:se |al )?{_ONE} (?:a )?(?:un[oa]?(?: alumn[oa]| persona| bombilla| pieza| caramelo| bola)?)(?: al azar)?\W+(?:calcula |halla |cual es )?(?:la )?probabilidad de que (?P<no>no )?(?:sea|este|haya|funcione)\s*(?:un[oa]? |de )?(?P<ask>[a-zñ]*)$", t)
    if not m:
        return []
    total, some = int(m[1]), int(m[2])
    asked = m["ask"] or "funcione"
    if some > total or not (_same(asked, m[3]) or _opposite(asked, m[3])):
        return []
    rest = _opposite(asked, m[3]) != bool(m["no"])
    return [Guess("evaluar", f"({total}-{some})/{total}" if rest else f"{some}/{total}", f"{_LAPLACE}: " + (f"{total} − {some} = {total - some}" if rest else str(some)) + f" de {total}")]


def _known_card(t: str) -> list[Guess]:
    if not re.search(r"\b(?:baraja|naipe|carta)\b", t) or len(re.findall(r"\bsabiendo que\b|\bsi se sabe que\b", t)) != 1 or re.search(r"\b(?:dos|tres|cuatro|cinco|primera|segunda|no|ni|o)\b", t):
        return []
    deck = 52 if re.search(r"\b(?:francesa|inglesa|poker|52)\b", t) else 40
    told = re.search(r"\b(?:espanola|francesa|inglesa|poker|40|52)\b", t)
    t = re.sub(r"\b(?:40|52)(?: cartas)?\b|\bbaraja (?:espanola|francesa|inglesa|de poker)\b", " ", t)
    want, known = re.split(r"\bsabiendo que\b|\bsi se sabe que\b", t)
    if "probabilidad" in known:                                  # «sabiendo que es figura, ¿cuál es la probabilidad de que sea rey?»
        known, want = re.split(r"\bprobabilidad\b", known, maxsplit=1)
    traits = [[_CARD.get(v, v) for v in re.findall(rf"\b({'|'.join(_CARD)}|[2-9])\b", part)] for part in (want, known)]
    if not all(1 <= len(v) <= 2 for v in traits) or re.search(r"\d", re.sub(r"\b[2-9]\b", " ", want + known)):
        return []
    if set(traits[0] + traits[1]) & {"corazones", "diamantes", "picas", "tréboles", "Q", "J", "roja", "negra"}:
        deck = 52
    return [Guess("probabilidad", {"calculo": "carta", "baraja": deck, "rasgos": traits[0], "sabiendo": traits[1]}, "Con lo que ya se sabe quedan menos cartas posibles" + ("" if told or deck == 52 else ", en la baraja de 40"))]


def _sample_space(t: str) -> list[Guess]:
    m = re.search(rf"\b({_K}) (monedas?|dados?)\b", t)
    if not m or not re.search(r"\bespacio muestral\b", t) or re.search(r"\bprobabilidad\b|\by (?:un|una|dos|tres) (?:dado|moneda)|\d", t.replace(m[0], " ").replace("espacio muestral", " ")):
        return []
    return [Guess("probabilidad", {"calculo": "espacio_muestral", "cosa": "monedas" if m[2][0] == "m" else "dados", "n": _int(m[1])}, "Todos los resultados posibles, escritos")]


def _likelier(t: str) -> list[Guess]:
    m = re.search(rf"\b({_K}) dados\b", t)
    if not m or not re.search(r"\bmas (?:probable|facil)\b", t) or re.search(r"\b(?:al menos|mas de|menos de|mayor|menor|par|impar|producto|diferencia)\b", t):
        return []
    left = t.replace(m[0], " ")
    values = [int(v) for v in re.findall(r"\d+", left)]
    if len(values) != 2 or not re.search(r"\d+ (?:o|u) [^\d]*\d+", left) or not re.search(r"\bsum|\bobtener|\bsacar", left):
        return []
    return [Guess("probabilidad", {"calculo": "mas_probable", "dados": _int(m[1]), "que": "suma", "valores": values}, "Se cuentan los casos de cada suma")]


def _roulette(t: str) -> list[Guess]:
    if "ruleta" not in t or not re.search(r"\bprobabilidad\b", t) or re.search(r"\b(?:veces|dos|tres|seguid|no|ni|o|y|americana|doble cero|38)\b", re.sub(r"\b0 (?:al?|y) (?:el )?36\b", " ", t)) or re.sub(r"\b(?:37|36|0)\b", " ", t) != t and re.search(r"[1-9]", re.sub(r"\b(?:37|36|0)\b", " ", t)):
        return []
    m = re.search(r"\b(?:salga|sale|salir|sacar|acertar)[^\d]*?\b(rojo|negro|par|impar|(?:primera|segunda|tercera) docena|docena|columna|(?:un |el )?(?:numero|cero))\b", t)
    if not m:
        return []
    good = 18 if m[1] in ("rojo", "negro", "par", "impar") else 1 if re.search(r"numero|cero", m[1]) else 12
    return [Guess("evaluar", f"{good}/37", f"{_LAPLACE}: {good} de 37, en la ruleta del 0 al 36 (el cero no es rojo ni negro, ni cuenta como par)")]


def _words_from(t: str) -> list[Guess]:
    if m := re.search(r"\banagramas\b[^:]*?\b(?:la |el |con |las letras de )+(?:palabra |nombre )?[«\"']?([a-zñ]{2,25})[»\"']?$", t):
        return _anagrams({"w": m[1]})
    m = re.search(rf"\bcuantas palabras(?:,? con (?:o sin )?sentido(?: o (?:no|sin el))?,?)? (?:de |con )({_K}) letras,? ?(?P<kind>distintas|diferentes|sin repetir(?:las)?|pudiendo repetir(?:las)?|repetidas o no)?,? ?(?:se )?(?:pued\w+|hay|salen|podemos)[^.;]*?\b(?:letras de|palabra|con) (?:la palabra )?[«\"']?(?P<w>[a-zñ]+)[»\"']?$", t)
    if not m or not m["kind"]:
        return []
    word, k = m["w"], _int(m[1])
    if len(set(word)) != len(word) or k > len(word):             # con letras repetidas la cuenta es otra
        return []
    again = "repet" in m["kind"] and "sin" not in m["kind"]
    return [Guess("probabilidad", {"calculo": "combinatoria", "tipo": "variaciones_rep" if again else "variaciones", "n": len(word), "k": k}, f"Las {len(word)} letras de {word.upper()}, eligiendo {k} y contando el orden")]


def _expected_times(t: str) -> list[Guess]:
    """«Se lanza un dado 60 veces. ¿Cuántas veces se espera un 6?»"""
    m = re.search(r"\b(?P<what>un dado|una moneda)\b[^.;?]*?\b(?P<n>\d+) veces\W+(?:cuant[oa]s (?:veces|caras|cruces|seises|unos)?)[^.;?]*?\b(?:esper\w+|cabe esperar)\b(?P<q>[^.;?]*)$", t)
    if not m or "truca" in t or "cargad" in t:
        return []
    q = m["q"]
    if m["what"] == "una moneda":
        return _mean(m["n"], "1/2") if not re.search(r"\d", q) else []
    if one := re.fullmatch(rf"\D*?\b(?:un |una |el )?({_K})\b\W*", q.replace("salga un ", "").replace("sacar un ", "").replace("obtener un ", "")):
        return _mean(m["n"], "1/6") if 1 <= _int(one[1]) <= 6 and not re.search(r"\b(?:mas|menos|mayor|menor|multiplo)\b", q) else []
    return _mean(m["n"], "1/2") if re.search(r"\b(?:par|impar)\b", q) else []


def _mean(n: str, p: str) -> list[Guess]:
    return [Guess("evaluar", f"{n}*{p}", f"Lo que se espera es la media de una binomial, n·p: {n} veces por la probabilidad de cada una, {p}")]


def _some_days(t: str) -> list[Guess]:
    """«La probabilidad de que llueva es 0,3. ¿Y de que llueva exactamente 2 de 5 días?»"""
    m = re.search(rf"\bprobabilidad de que (?P<told>[^.;\d]+?) (?:es|=)(?: de| del)? (?P<p>{_V}) ?(?P<pc>%|por ciento)?\W+(?:calcula |halla |cual es )?(?:la )?probabilidad de que (?P<asked>[^.;\d]+?) (?P<how>exactamente |justo |solo |al menos |como minimo |como mucho |a lo sumo )?(?P<k>{_K}) (?:de|en) (?:los |las |cada |un total de )?(?P<n>\d+)(?: [a-zñ]+)?$", t)
    if not m or not set(m["asked"].split()) <= set(m["told"].split()) or re.search(r"\bno\b|sabiendo", t):
        return []
    n, k = int(m["n"]), _int(m["k"])
    p = Fraction(num(m["p"])) / (100 if m["pc"] else 1)
    e = _event((m["how"] or "exactamente ") + str(k), True, n)
    if not 0 < p < 1 or k > n or e is None:
        return []
    said = f"{float(p):.10g}"
    return _law_guess("binomial", {"n": n, "p": said if Fraction(said) == p else str(p)}, e[0], f"{n} veces lo mismo, cada una con probabilidad {said.replace('.', ',')}: una binomial")


def _box(t: str) -> list[Guess]:
    """Una caja con unas cuantas estropeadas y se cogen varias, sin devolver."""
    bad = r"(?P<bad>defectuos[oa]s|fundid[oa]s|estropead[oa]s|rot[oa]s|caducad[oa]s|en mal estado)"
    m = re.search(rf"^(?:de |en )?una? (?:caja|lote|bolsa|paquete|cajon)[a-z ]*? (?:tiene|contiene|hay|con|de) (?P<n>\d+) (?P<what>[a-zñ]+)[ ,]+(?:y |de l[oa]s (?:que|cuales) )?(?:hay )?(?P<b>{_K}) (?:de ell[oa]s |son |estan )*{bad}\W+(?P<rest>.*)$", t)
    if not m or not (split := re.search(rf"\b{_ONE} (?:al azar )?(?P<k>{_K})\b(?P<between>.*?)\bprobabilidad de que (?P<q>.*)$", m["rest"])):
        return []
    n, b, k, q = int(m["n"]), _int(m["b"]), _int(split["k"]), split["q"]
    good = r"\b(?:funcion\w+|buen[oa]s?|no (?:\w+ )?(?:defectuos|fundid|estropead|rot)[oa]s?)\b"
    spoilt = rf"\b{m['bad'][:-2]}[oa]s?\b"
    if not 0 < b < n or not 0 < k <= n or re.search(r"\bcon (?:reemplaz|devol|repos)|devolviendo|\d", split["between"] + q.replace(str(k), "")) or len(re.findall(rf"{good}|{spoilt}", re.sub(r"\bno\b (?=(?:\w+ )?(?:defect|fundid|estrop|rot))", "no ", q))) not in (1, 2):
        return []
    fine = bool(re.search(good, q))
    colour = "buenas" if fine else m["bad"]
    all_of = re.search(rf"\b(?:tod[oa]s|ambas|ambos|l[oa]s (?:{k}|{split['k']}))\b", q)
    if re.search(r"\b(?:al menos|alguna?|como minimo)\b", q):
        one = re.search(rf"\b(?:al menos|como minimo) ({_K})\b", q)
        event = {"tipo": "al_menos", "color": colour, "k": _int(one[1]) if one else 1}
    elif re.search(r"\bningun[oa]?\b", q):
        event = {"tipo": "ninguna", "color": m["bad"] if re.search(spoilt, q) else "buenas"}
    elif all_of:
        event = {"tipo": "todas", "color": colour}
    elif c := re.search(rf"\b(?:exactamente |solo |justo )?({_K})\b", q):
        event = {"tipo": "exactas", "color": colour, "k": _int(c[1])}
    else:
        return []
    return [Guess("probabilidad", {"calculo": "urna", "bolas": {m["bad"]: b, "buenas": n - b}, "n": k, "reemplazo": False, "suceso": event}, f"Se cogen {k} sin devolver, de {b} {m['bad']} y {n - b} buenas")]


def _children(t: str) -> list[Guess]:
    m = re.search(rf"\b(?:familia|matrimonio|pareja) (?:con |de |que tiene )({_K}) hijos?\b[^.;?]*?\b(?:tenga|tengan|sean|haya|son)\b (?P<q>[^.;?]*)$", t)
    if not m or not re.search(r"\bprobabilidad\b", t) or len(re.findall(r"\d", t[: m.start()])):
        return []
    n, q = _int(m[1]), re.sub(r"\b(?:nin[oa]s?|chic[oa]s?|varon(?:es)?|hembras?|hij[oa]s?|mujer(?:es)?)\b", "caras", m["q"])
    kinds = {w[-2:].strip("s")[-1:] if w[0] in "nc" else w[0] for w in re.findall(r"\b(?:nin[oa]s?|chic[oa]s?|varon(?:es)?|hembras?|mujer(?:es)?)\b", m["q"])}
    e = _event(q, True, n) if len(kinds) == 1 else None
    if e is None or re.search(r"\d|\b(?:no|primer|mayor|menor|mism|seguid|sabiendo)", e[1]):
        return []
    return _law_guess("binomial", {"n": n, "p": "1/2"}, e[0], f"{n} hijos, y se supone que niño y niña son igual de probables: una binomial")


def _blind_test(t: str) -> list[Guess]:
    m = re.search(rf"\b({_K}) (?:preguntas|cuestiones)\b[^.;?\d]*?\b({_K}) (?:opciones|respuestas|alternativas)\b(?P<rest>.*)$", t)
    if not m or not re.search(r"\bal azar\b", t) or not (q := re.search(r"\bprobabilidad\b(?P<q>[^.;?]*\b(?:acert|acierto|acierte|bien)[^.;?]*)$", m["rest"])) or re.search(r"\d", m["rest"][: q.start()]):
        return []
    n, k = _int(m[1]), _int(m[2])
    e = _event(q["q"], True, n)
    if k < 2 or e is None or re.search(r"\d|\b(?:no|primera|ultima|sabiendo|fall)", e[1]):
        return []
    return _law_guess("binomial", {"n": n, "p": f"1/{k}"}, e[0], f"{n} preguntas, y en cada una se acierta por suerte 1 de cada {k} veces: una binomial")


READERS = (_children, _blind_test, _group, _known_card, _sample_space, _likelier, _roulette, _words_from, _expected_times, _some_days, _box)

__all__ = ["READERS"]
