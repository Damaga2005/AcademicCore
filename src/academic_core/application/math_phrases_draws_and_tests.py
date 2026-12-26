# SPDX-License-Identifier: MIT
"""Sorteos y contrastes contados con sus palabras: 3 de una clase de chicos y chicas, 5 cartas, varios que aciertan cada uno con lo suyo, si la moneda está trucada, si la media ha cambiado, la nota del 10 % mejor.

Solo se propone si no sobra ningún número del enunciado.
"""

from __future__ import annotations

import re
from itertools import combinations

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import Guess
from academic_core.application.math_phrases_chance import _event, _int, _law_guess, _question
from academic_core.application.math_phrases_words import num

_K = r"(?:\d+|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez)"
_V = r"\d+(?:[.,]\d+)?"
_TAKE = r"(?:elig|elij|escog|escoj|tom|extra|sac|selecciona|repart|cog|coj)\w*"


def _left(text: str) -> bool:
    """Queda algún número sin usar."""
    return bool(re.search(r"\d", text))


def _one_kind(word: str) -> str:
    return re.sub(r"(?:es|s)$", "", word) if len(word) > 3 else word


def _drawn(t: str) -> list[Guess]:
    """«12 chicos y 18 chicas. Se eligen 3. ¿Al menos un chico?»: sin devolver, una hipergeométrica."""
    m = re.search(rf"\b(?:hay|con|de|tiene|formad[oa] por|son|entre) (\d+) ([a-zñ]+)(?: [a-zñ]+)? y (\d+) ([a-zñ]+)", t)
    split = _question(t)
    if not m or not split or re.search(r"\b(?:sabiendo|reemplaz\w+|reposicion|devolv\w+|urnas|primer[oa]?|segund[oa]|consecutiv\w+|mismo|distint\w+|presidente|orden)\b|\bni\b", t):
        return []
    n = re.search(rf"\b{_TAKE} (?:al azar |aleatoriamente )?(?:a |un (?:grupo|comite|equipo) de |una (?:muestra|comision) de )?({_K})\b", t[m.end():])
    kinds = [_one_kind(m[2]), _one_kind(m[4])]
    if not n or kinds[0] == kinds[1]:
        return []
    asked = split[1]
    both = re.search(rf"\b({_K}|un|una) ([a-zñ]+) y ({_K}|un|una) ([a-zñ]+)", asked)
    k = _int(n[1])
    if both:
        if [_one_kind(both[2]), _one_kind(both[4])] not in (kinds, kinds[::-1]) or _int(both[1]) + _int(both[3]) != k:
            return []
        which, event, rest = kinds.index(_one_kind(both[2])), f"X={_int(both[1])}", asked[:both.start()] + asked[both.end():]
    else:
        named = [i for i, w in enumerate(kinds) if re.search(rf"\b{w}(?:e?s)?\b", asked)]
        got = _event(asked, True, k)
        if len(named) != 1 or got is None:
            return []
        which, event, rest = named[0], *got
    if _left(rest) or re.search(r"\bno\b", rest) or _left(re.sub(rf"\b{k} (?:personas|alumnos|miembros|jugadores)\b", " ", t[:m.start()])) or _left((t[m.end():].replace(n[0], " ", 1)).replace(asked, " ")):
        return []
    a, b = int(m[1]), int(m[3])
    return _law_guess("hipergeometrica", {"N": a + b, "K": (a, b)[which], "n": k}, event, f"Se eligen {k} de {a + b} sin devolver: una hipergeométrica con {(a, b)[which]} {m[2] if which == 0 else m[4]}") if k <= a + b else []


_DECK = {"as": (4, 4), "ases": (4, 4), "rey": (4, 4), "reyes": (4, 4), "sota": (4, 4), "sotas": (4, 4), "caballo": (4, 0), "caballos": (4, 0), "oro": (10, 0), "oros": (10, 0), "copa": (10, 0), "copas": (10, 0), "espadas": (10, 0), "bastos": (10, 0),
         "figura": (12, 12), "figuras": (12, 12), "corazones": (0, 13), "corazon": (0, 13), "picas": (0, 13), "treboles": (0, 13), "diamantes": (0, 13)}


def _cards(t: str) -> list[Guess]:
    split = _question(t)
    n = re.search(rf"\b({_K}) cartas\b", re.sub(r"\b(?:40|52) cartas\b", " ", t))
    if not split or not n or not re.search(r"\bbaraja\b", t) or re.search(r"\b(?:sabiendo|reemplaz\w+|reposicion|devolv\w+|mismo|distint\w+|primera|segunda|palo|o|ni|y)\b", split[1]) or re.search(r"\b(?:con reemplaz\w+|con reposicion|devolviendo\w*)\b", t):
        return []
    what = [w for w in _DECK if re.search(rf"\b{w}\b", split[1])]
    deck = 52 if re.search(r"\b(?:francesa|inglesa|poker|52)\b", t) or any(not _DECK[w][0] for w in what) else 40
    if not re.search(r"\b(?:espanola|francesa|inglesa|poker|40|52)\b", t):      # ¿de 40, de 48 o de 52?
        return []
    got = _event(split[1], True, _int(n[1]))
    rest = re.sub(rf"\b(?:40|52)\b|\b{re.escape(n[1])} cartas", " ", split[0])
    if len(what) != 1 or not (good := _DECK[what[0]][deck == 52]) or got is None or _left(got[1]) or re.search(r"\bno\b", got[1]) or _left(rest):
        return []
    return _law_guess("hipergeometrica", {"N": deck, "K": good, "n": _int(n[1])}, got[0], f"Sacar cartas sin devolverlas: en la baraja de {deck} hay {good} {what[0] if what[0].endswith('s') else what[0] + 's'}")


def _each_with_theirs(t: str) -> list[Guess]:
    """«aciertan con probabilidad 0,5, 0,6 y 0,8. ¿Al menos uno?»: independientes."""
    m = re.search(rf"\bprobabilidad(?:es)?(?: respectivas?)?(?: de| del| son| es|:)* ({_V} ?%?(?:, {_V} ?%?)*,? (?:y|e) (?:de |del )?{_V} ?%?)(?!\w)(?: respectivamente)?", t)
    if not m or not re.search(rf"\b({_K}|ambos)\b", t[:m.start()]) or re.search(r"\b(?:sabiendo|valores|sucesos?|si|normal|defectuos\w+|toma)\b", t):
        return []
    each = [float(v.rstrip(" %").replace(",", ".")) / (100 if "%" in v else 1) for v in re.findall(rf"{_V} ?%?", m[1])]
    said = re.search(rf"\b({_K}) [a-zñ]+", t[:m.start()])
    tail = t[m.end():]
    if len(each) < 2 or not said or _int(said[1]) != len(each) or not all(0 < p < 1 for p in each) or _left(t[:said.start()] + t[said.end():m.start()]) or not (ask := re.search(r"\bprobabilidad de que (.*)", tail)):
        return []
    text = [f"{p:.10g}" for p in each]
    lost = [f"(1-{p})" for p in text]
    q = ask[1]
    exact = re.search(r"\b(?:solo|solamente|exactamente|unicamente) (un[oa]?|dos|tres)\b", q)
    if exact:
        k = _int(exact[1])
        entry = "+".join("*".join(text[i] if i in some else lost[i] for i in range(len(each))) for some in combinations(range(len(each)), k)) if k <= len(each) else ""
        why = f"Se suman las maneras de que lo consigan justo {k}"
    elif re.search(r"\b(?:al menos|por lo menos|como minimo) un[oa]?\b|\balguno\b", q):
        entry, why = "1-" + "*".join(lost), "Lo contrario de que no lo consiga ninguno"
    elif re.search(r"\b(?:ningun[oa]?|nadie)\b", q):
        entry, why = "*".join(lost), "Que fallen todos"
    elif re.search(r"\b(?:todos|todas|ambos|ambas|l[oa]s (?:dos|tres|cuatro))\b", q) and not re.search(r"\bno\b", q):
        entry, why = "*".join(text), "Que lo consigan todos"
    else:
        return []
    return [Guess("evaluar", entry, why + ", si cada uno va por su cuenta (independientes)")] if entry and not _left(q) else []


def _alpha(t: str) -> tuple[str, str]:
    m = re.search(rf"\b(?:al|con (?:un |una )?(?:nivel de )?(?:significacion|alfa|α)(?: del?| =)?|nivel (?:de significacion )?(?:del?)?|a un nivel del?|significacion del?) ({_V}) ?(%|por ciento)?", t)
    if not m:
        return "0.05", t
    v = float(m[1].replace(",", ".")) / (100 if m[2] else 1)
    return (f"{v:.10g}" if v < 0.3 else f"{1 - v:.10g}"), t[:m.start()] + " " + t[m.end():]


_GIVEN = "; sin decir otro nivel, al 5 %"


def _fair_coin(t: str) -> list[Guess]:
    """«100 veces y salen 60 caras. ¿Está trucada?»"""
    if not re.search(r"\b(?:trucad[oa]|cargad[oa]|equilibrad[oa]|sesgad[oa]|legal|justa|perfecta)\b", t) or re.search(r"\bprobabilidad\b", t):
        return []
    alpha, rest = _alpha(t)
    n = re.search(r"\b(\d+) (?:veces|lanzamientos|tiradas)\b", rest)
    coin = re.search(r"\bmoneda\b", t)
    x = re.search(r"\b(\d+) (?:caras?|cruces)\b", rest) if coin else re.search(r"\b(\d+) (?:seises|cincos|cuatros|treses|doses|unos)\b", rest) if re.search(r"\bdado\b", t) else None
    if not n or not x or _left(rest.replace(n[0], " ", 1).replace(x[0], " ", 1)) or int(x[1]) > int(n[1]):
        return []
    return [Guess("contraste", {"tipo": "proporcion", "n": int(n[1]), "exitos": int(x[1]), "p0": "1/2" if coin else "1/6", "alfa": alpha}, "Se supone que no está trucada y se mira si lo que ha salido es demasiado raro" + ("" if rest != t else _GIVEN))]


def _mean_changed(t: str) -> list[Guess]:
    """«contrastar que la media es 100; con 36 datos la media es 103 y la desviación 9»."""
    if not re.search(r"\b(?:contrast\w+|se rechaza|rechazar|aceptar|se acepta|ha cambiado|hipotesis|nivel de significacion|se puede afirmar)\b", t) or re.search(r"\b(?:proporcion|varianza|%? de los|grupos|probabilidad|intervalo)\b", t):
        return []
    alpha, rest = _alpha(t)
    n = re.search(r"\b(\d+) (?:datos|observaciones|medidas|piezas|alumnos|personas|bombillas|elementos|paquetes|casos|valores|unidades)\b|\bmuestra de(?: tamano)? (\d+)\b", rest)
    means = list(re.finditer(rf"\bmedia(?: de la muestra| muestral| poblacional| (?:de|del) (?:sus|los|las|la|el|estas|estos)? ?[a-zñ]+| [a-z]{{3,}})?(?: es| sea| de| fue| resulta| vale| sale| =)*(?: de)? (?P<v>{_V})", rest))
    dev = re.search(rf"\bdesviacion(?: tipica| estandar)?(?P<w> muestral| de la muestra| poblacional| conocida)?(?: es| de| fue| =)* (?P<v>{_V})", rest)
    if not n or not dev or len(means) != 2:
        return []
    bare = rest
    for m in sorted((n, dev, *means), key=lambda m: -m.start()):
        bare = bare[:m.start()] + " " + bare[m.end():]
    if _left(bare):
        return []
    first = re.search(r"\b(?:contrast\w+|hipotesis|fabricante|supone\w*|afirma|asegura|dice|era|normalmente)\b", rest)
    sample = next((i for i, m in enumerate(means) if re.search(r"muestra", m[0])), None)
    if sample is None:                                           # la de la muestra va detrás de cuántos datos son
        after = [i for i, m in enumerate(means) if m.start() > n.start()]
        if len(after) != 1 or not first:
            return []
        sample = after[0]
    way = "mayor" if re.search(r"\b(?:es|sea|ha) (?:mayor|superior|aumentado|subido)\b|\bha aumentado\b", bare) else "menor" if re.search(r"\b(?:es|sea) (?:menor|inferior)\b|\bha (?:disminuido|bajado)\b", bare) else "distinta"
    known = "sigma" if (dev["w"] or "").strip() in ("poblacional", "conocida") or dev.start() < n.start() else "s"
    entry = {"tipo": "media", "n": int(n[1] or n[2]), "media": num(means[sample]["v"]), known: num(dev["v"]), "mu0": num(means[1 - sample]["v"]), "alfa": alpha, "alternativa": way}
    return [Guess("contraste", entry, "Si la media de la muestra se aparta demasiado de la que se supone" + ("; la desviación es la de la muestra, así que se usa la t" if known == "s" else "; con la desviación de la población, la normal") + ("" if rest != t else _GIVEN))]


def _best(t: str) -> list[Guess]:
    """«¿Qué nota para estar en el 10 % mejor si siguen una N(6, 1,5)?»"""
    law = re.search(rf"\bn ?\( ?({_V}) ?[;,] ?({_V}) ?\)|\bnormal (?:de )?media ({_V}) (?:y|,|con) (?:de )?desviacion(?: tipica| estandar)? ({_V})", t)
    top = re.search(rf"\b(?:entre|en|dentro de|al|del?) (?:el |la )?(?:({_V}) ?(?:%|por ciento) (?P<a>mejor(?:es)?|peor(?:es)?|mas alt[oa]s?|mas baj[oa]s?|superior|inferior)|(?P<b>mejor|peor) ({_V}) ?(?:%|por ciento))", t)
    if not law or not top or not re.search(r"\bque\b|\ba partir de\b|\bcual\b", t):
        return []
    a, b = sorted((law, top), key=lambda m: -m.start())
    rest = t[:a.start()] + " " + t[a.end():]
    if _left(rest[:b.start()] + " " + rest[b.end():]):
        return []
    share = float((top[1] or top[4]).replace(",", ".")) / 100
    up = re.match(r"mejor|mas alt|superior", top["a"] or top["b"])
    return [Guess("variable_aleatoria", {"dist": "normal", "parametros": {"mu": num(law[1] or law[3]), "sigma": num(law[2] or law[4])}, "busca": f"P(X{'>' if up else '<'}k)={share:.10g}", "letra": "k"}, "El valor que deja ese tanto por ciento por " + ("encima" if up else "debajo"))] if 0 < share < 1 else []


def _table_of_x(t: str) -> list[Guess]:
    """«P(X=0)=0,2, P(X=1)=0,5, P(X=2)=0,3. Varianza de X»."""
    given = list(re.finditer(rf"\bp ?\( ?x ?= ?(-?\d+(?:[.,]\d+)?) ?\) ?= ?({_V}(?: ?/ ?\d+)?)", t))
    rest = re.sub(rf"\bp ?\( ?x ?= ?-?{_V} ?\) ?= ?{_V}(?: ?/ ?\d+)?", " ", t)
    if len(given) < 2 or _left(rest) or re.search(r"\by\b ?=|conjunta|\be\(|f\(x\)", rest) or not re.search(r"\b(?:varianza|media|esperanza|desviacion|valor esperado)\b", rest):
        return []
    return [Guess("variable_aleatoria", {"valores": [num(m[1]) for m in given], "probabilidades": [num(re.sub(" ", "", m[2])) for m in given]}, "Una variable que toma unos pocos valores, cada uno con su probabilidad")]


def _sample_mean(t: str) -> list[Guess]:
    """«N(170, 8), muestra de 16: probabilidad de que la media muestral pase de 172»."""
    law = re.search(rf"\bn ?\( ?({_V}) ?[;,] ?({_V}) ?\)|\bnormal (?:de )?media ({_V}) (?:y|,|con) (?:de )?desviacion(?: tipica| estandar)? ({_V})", t)
    n = re.search(r"\bmuestras? (?:aleatoria (?:simple )?)?de (?:tamano )?(\d+)\b|\btamano (\d+)\b", t)
    if not n:                                                # «la media de 9 valores», «se toman 9 valores»
        what = r"(?:valores|datos|observaciones|medidas|piezas|personas|individuos|ejemplares|elementos)"
        n = re.search(rf"(?<=\bmedia) de (\d+) {what}\b()|\b(?:se (?:toman|eligen|escogen|miden)|tomamos|elegimos) (\d+) {what}(?: al azar)?\b", t)
    split = _question(t)
    if not law or not n or not split or not re.search(r"\b(?:la|su) media\b|\bmedia (?:muestral|de la muestra)\b", split[1]):
        return []
    a, b = sorted((law, n), key=lambda m: -m.start())
    rest = t[:a.start()] + " " + t[a.end():]
    rest = rest[:b.start()] + " " + rest[b.end():]
    asked = re.sub(r"\bpas[ea]n? de\b|\bexced\w+(?: de)?\b", "mas de", (_question(rest) or ("", ""))[1])
    got = _event(asked, False)
    if got is None or _left(got[1]) or _left((_question(rest) or ("0", ""))[0]) or re.search(r"\bno\b", asked):
        return []
    size, sigma = next(x for x in n.groups() if x), num(law[2] or law[4])
    return _law_guess("normal", {"mu": num(law[1] or law[3]), "sigma": f"({sigma})/sqrt({size})"}, got[0], f"La media de {size} valores también es normal, con la desviación entre √{size}")


def _by_the_normal(t: str) -> list[Guess]:
    """«Aproxima por una normal la probabilidad de sacar entre 45 y 55 caras en 100 tiradas»."""
    if not re.search(r"\baproxim\w+ (?:por|con|mediante|a|usando) (?:la|una) (?:distribucion )?normal\b|\busando la normal\b", t) or not re.search(r"\b(?:caras|cruces)\b", t) or re.search(r"\b(?:trucad|cargad)\w+", t):
        return []
    n = re.search(r"\b(?:al (?:lanzar|tirar) (?:una moneda )?|en )(\d+) (?:veces|tiradas|lanzamientos|monedas)\b", t)
    if not n:
        return []
    rest = t[:n.start()] + " " + t[n.end():]
    got = _event(rest, True)
    return [Guess("aproximacion_normal", {"dist": "binomial", "parametros": {"n": int(n[1]), "p": "1/2"}, "suceso": f"P({got[0]})"}, "La aproximación por la normal, al lado del valor exacto")] if got and not _left(got[1]) else []


def _contingency(t: str) -> list[Guess]:
    m = re.search(r"\[\s*(\[[\d,\s]+\](?:\s*,\s*\[[\d,\s]+\])+)\s*\]", t)
    if not m or not re.search(r"\bcontingencia\b", t) or not re.search(r"\bindependien\w+|\brelacion|\basocia", t):
        return []
    alpha, rest = _alpha(t[:m.start()] + " " + t[m.end():])
    rows = [[int(v) for v in re.findall(r"\d+", r)] for r in re.findall(r"\[([\d,\s]+)\]", m[1])]
    return [Guess("contraste", {"tipo": "independencia", "tabla": rows, "alfa": alpha}, "Si las filas y las columnas tienen que ver entre sí")] if len({len(r) for r in rows}) == 1 and not _left(rest) else []


def _accumulated(t: str) -> list[Guess]:
    """«Función de distribución de f(x) = 2x en [0, 1]»."""
    m = re.search(r"\bfuncion de distribucion (?:de|asociada a|correspondiente a|si) (?:la )?(?:funcion de |variable (?:con|de) )?(?:densidad )?(?:f ?\( ?x ?\) ?= ?)(?P<f>[^=\[\]]*x[^=\[\]]*?) (?:en|entre|para x en|si x ∈|definida en) \[ ?(?P<a>-?\d+) ?[,;] ?(?P<b>-?\d+) ?\]\W*$", t)
    return [Guess("variable_aleatoria", {"densidad": [[m["f"].strip(), m["a"], m["b"]]], "calculo": "F"}, "La función de distribución acumula la densidad desde la izquierda")] if m else []


def draws_and_tests(text: str) -> list[Guess]:
    t = " ".join(plain(text).replace("¿", " ").replace("¡", " ").split())
    t = re.sub(r"[?!]", ".", t)
    for read in (_contingency, _table_of_x, _best, _sample_mean, _by_the_normal, _fair_coin, _mean_changed, _cards, _drawn, _each_with_theirs, _accumulated):
        if found := read(t):
            return found
    return []


__all__ = ["draws_and_tests"]
