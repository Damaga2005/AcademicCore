# SPDX-License-Identifier: MIT
"""Tablas y muestras: «xi 1 2 3, fi 5 8 4», «intervalos [0,10), [10,20) con frecuencias 5, 12», estimadores, la proporción de una encuesta,
tipificar una nota, qué pasa al sumar o multiplicar todos los datos, el diagrama de caja y la media que cambia al meter un dato más.

Lo que se puede leer se va quitando del texto. Si queda algún número, no se propone nada.
"""

from __future__ import annotations

import re

from academic_core.application.math_phrases_averages import _k, _p
from academic_core.application.math_phrases_base import Guess
from academic_core.application.math_phrases_two_variables import _RUN, _cut, _numbers, _v

_N = r"-?\d+(?:[.,]\d+)?"
_COUNT = r"(?:\d+|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez)"
_ASKED = (("percentil (\\d+(?:[.,]\\d+)?)", "percentil"), ("decil (\\d)", "decil"), ("coeficiente de variacion", "coeficiente"), ("mediana", "mediana"), ("moda", "moda"), (r"desviacion(?: tipica| estandar)?", "desviación típica"),
          ("varianza", "varianza"), (r"media", "media"))
_FREQ = r"(?:frecuencias?(?: absolutas?)?|\b[fn]\s?_?i\b)"


def _what(t: str) -> tuple[list[str], str]:
    """Lo que se pide, en el orden en que se pide, y el texto sin ello."""
    found = []
    for pattern, name in _ASKED:
        while m := re.search(rf"\b{pattern}\b", t):
            said = f"percentil {_v(m[1])}" if name == "percentil" else f"percentil {10 * int(m[1])}" if name == "decil" else name
            found.append((m.start(), said))
            t = t[:m.start()] + " " * (m.end() - m.start()) + t[m.end():]
    return list(dict.fromkeys(said for _at, said in sorted(found))), t


def _grouped(t: str) -> list[Guess]:
    """Los intervalos, con su frecuencia al lado («[150,160): 5») o todas después."""
    lim = rf"[\[(]\s*({_N})\s*[,;-]\s*({_N})\s*[\])]"
    if not re.search(lim, t) and re.search(r"\b(?:clases|intervalos)\b", t):
        lim = r"(?<![\w.,])(\d+(?:[.,]\d+)?)\s*-\s*(\d+(?:[.,]\d+)?)(?![\w])"
    pide, t = _what(t)
    beside = list(re.finditer(rf"{lim}\s*(?::|=|->|→|con|tiene|hay)\s*(\d+)(?![\d.,]*\d)", t))
    if len(beside) > 1:
        classes, freq = [[_v(m[1]), _v(m[2])] for m in beside], [m[3] for m in beside]
        for m in reversed(beside):
            t = _cut(t, m)
    else:
        found = list(re.finditer(lim, t))
        if len(found) < 2:
            return []
        classes, rest = [[_v(m[1]), _v(m[2])] for m in found], t
        for m in reversed(found):
            rest = _cut(rest, m)
        runs = list(re.finditer(_RUN, rest))
        if len(runs) != 1 or not re.search(rf"{_FREQ}|\bveces\b", rest):
            return []
        freq, t = _numbers(runs[0][0]), _cut(rest, runs[0])
    if len(freq) != len(classes) or re.search(r"\d", t) or not (pide or re.search(rf"{_FREQ}|\bagrupad|\bhistograma", t)):
        return []
    return [Guess("estadistica", {"clases": classes, "frecuencias": freq} | ({"pide": pide} if pide else {}), "Datos agrupados en intervalos")]


def _table(t: str) -> list[Guess]:
    """«xi 1 2 3 4, fi 5 8 4 3»: cada valor y las veces que sale."""
    if re.search(r"\by\s?_?i\b", t):
        return []
    pide, t = _what(t)
    m = re.search(rf"\b(?:x\s?_?i|valores|datos|notas)\s*[:=]?\s*[\[(]?\s*({_RUN})\s*[\])]?[,;.]?\s*(?:y |con |e )?(?:las |sus |los )?{_FREQ}\s*[:=]?\s*(?:son )?[\[(]?\s*({_RUN})", t)
    if not m or not pide:
        return []
    x, f = _numbers(m[1]), _numbers(m[2])
    if not x or len(x) != len(f) or any("." in v or v.startswith("-") for v in f) or re.search(r"\d", _cut(t, m)):
        return []
    rows = {"desviación típica": "desviación típica (n)", "varianza": "varianza (n)"}
    return [Guess("estadistica", {"datos": x, "frecuencias": [int(v) for v in f], "pide": [rows.get(p, p) for p in pide]}, "Unos datos con las veces que sale cada uno")]


_FAMILIES = (("poisson", r"\bpoisson\b"), ("exponencial", r"\bexponencial\b"), ("bernoulli", r"\bbernoulli\b"), ("geometrica", r"\bgeometrica\b"), ("binomial", r"\bbinomial\b"), ("normal", r"\bnormal\b"),
             ("uniforme", r"\buniforme\b(?:\s*(?:en|sobre)?\s*(?:el intervalo\s*)?[\[(]\s*0\s*[,;]\s*(?:θ|theta|a|b)\s*[\])])?"))


def _estimator(t: str) -> list[Guess]:
    if not re.search(r"\bverosimilitud\b|\bmetodo de (?:los )?momentos\b|\bestimador(?:es)? (?:puntual(?:es)? )?(?:de|del|para)\b", t) or re.search(r"\binsesgad|\bsesgo\b|\berror cuadratico|\bcontraste", t):
        return []
    known = [(name, m) for name, p in _FAMILIES if (m := re.search(p, t))]
    if len(known) != 1:
        return []
    name, m = known[0]
    t = _cut(t, m)
    extra = {}
    if name == "binomial":
        if not (n := re.search(r"\bn\s*=\s*(\d+)|\((\d+)\s*[,;]\s*p\)", t)):
            return []
        extra, t = {"n": n[1] or n[2]}, _cut(t, n)
    if name == "uniforme" and not re.search(r"0\s*[,;]", m[0]):
        return []                                            # entre 0 y θ, que es lo que sabe el motor
    runs = list(re.finditer(_RUN, t))
    if len(runs) != 1 or not (data := _numbers(runs[0][0])) or re.search(r"\d", _cut(t, runs[0])):
        return []
    first = {"primero": "mv"} if "verosimilitud" in t and not re.search(r"\bmomentos\b", t) else {}
    return [Guess("estimador", {"familia": name, "datos": data} | extra | first, "El parámetro que mejor explica la muestra: por momentos y por máxima verosimilitud")]


def _share(t: str) -> list[Guess]:
    """«De 200 encuestados, 120 votan sí», «en una muestra de 500 piezas hay 20 defectuosas»."""
    if not re.search(r"\bintervalo de confianza\b|\bintervalo del? \d", t) or not re.search(r"\bproporcion\b|\bporcentaje\b", t) or re.search(r"\b(?:media|desviacion|error|amplitud|varianza|diferencia|tamano)\b", t):
        return []
    level = list(re.finditer(rf"(?:\bal |\bdel |\bcon (?:un |una )?|confianza (?:de |del )?(?:un )?)({_N}) ?(?:%|por ciento)", t))
    if len(level) > 1:
        return []
    conf = f"{float(_v(level[0][1])) / 100:.10g}" if level else "0.95"
    rest = _cut(t, level[0]) if level else t
    m = re.search(r"\b(?:de|entre|a) (?:una muestra (?:aleatoria )?de )?(?P<n>\d{2,7}) [a-zñ ]*?(?:,|:|;| y| se| hay| han)?\s*(?:[a-zñ]+ ){0,4}?(?P<k>\d{1,7})\b(?! ?(?:%|por ciento|[.,]\d))", rest)
    if not m or re.search(r"\d|%", _cut(rest, m)) or not 0 < int(m["k"]) < int(m["n"]):
        return []
    return [Guess("intervalo_confianza", {"parametro": "proporcion", "n": m["n"], "exitos": m["k"], "nivel": conf}, "El intervalo de confianza de una proporción, por la aproximación normal" + ("" if level else "; al 95 %, porque no se dice otra confianza"))]


def _scaled(t: str) -> list[Guess]:
    """«media 5 y desviación 2; si multiplico todos los datos por 3 y sumo 1, ¿cuál es la nueva media?»."""
    if not re.search(r"\btod[oa]s\b|\bcada (?:dato|nota|valor|uno)\b", t):
        return []
    c: dict = {}
    steps = []
    for p, sign in ((rf"\b(?:sum\w+|anad\w+|aument\w+(?: en)?|sub\w+)(?: (?:a )?(?:tod[oa]s|cada \w+)(?: (?:los|las) \w+)?)?(?: en)? ({_N})(?! ?%)", ""), (rf"\b(?:rest\w+|quit\w+|disminuy\w+(?: en)?|baj\w+)(?: (?:a )?(?:tod[oa]s|cada \w+)(?: (?:los|las) \w+)?)?(?: en)? ({_N})(?! ?%)", "-")):
        if m := re.search(p, t):
            steps.append((m.start(), "mas", sign + _v(m[1])))
            t = t[:m.start()] + " " * (m.end() - m.start()) + t[m.end():]
    if m := re.search(rf"\b(multiplic\w+|divid\w+)[a-z ]*? (?:por|entre) ({_N})", t):
        steps.append((m.start(), "por", _v(m[2]) if m[1].startswith("mult") else f"1/{_v(m[2])}"))
        t = t[:m.start()] + " " * (m.end() - m.start()) + t[m.end():]
    if not steps or len({k for _at, k, _x in steps}) != len(steps) or [k for _at, k, _x in sorted(steps)] == ["mas", "por"]:
        return []                                            # sumar y luego multiplicar es otra cuenta: no se adivina
    c |= {k: v for _at, k, v in steps}
    for key, p in (("media", rf"\bmedia (?:aritmetica )?(?:es |de |=|vale |igual a )*({_N})"), ("desviacion", rf"\bdesviacion(?: tipica| estandar)? (?:es |de |=|vale |igual a )*({_N})"), ("varianza", rf"\bvarianza (?:es |de |=|vale )*({_N})")):
        if m := re.search(p, t):
            c[key] = _v(m[1])
            t = _cut(t, m)
    if re.search(r"\d|%", t) or not {"media", "desviacion", "varianza"} & set(c) or not re.search(r"\bnuev[oa]s?\b|\bque (?:pasa|ocurre|sucede)|\bcomo (?:cambia|queda|varia)|\bcual\w*\b|\bcuanto\b", t):
        return []
    return [Guess("estadistica", {"cambio": c}, "Qué les pasa a la media y a la desviación al cambiar todos los datos")]


def _typified(t: str) -> list[Guess]:
    body = rf"({_N})(?: en [a-z]+| puntos)?,? (?:\(|con |en una clase |en un examen |en un grupo |si |de |y |sabiendo que |cuando )*(?:la |una |de )*media (?:es |de |era |=|fue )*({_N}),? (?:y |con )?(?:la |una )?desviacion(?: tipica| estandar)? (?:es |de |era |=|fue )*({_N})\)?"
    if not re.search(r"\btipific|\bpuntuacion(?:es)? (?:tipica|z)|\bmejor\b|\bmas (?:meritori|destaca|alt)|\bdestaca", t):
        return []
    found = list(re.finditer(body, t))
    if not found or len(found) == 1 and not re.search(r"\btipific|\bpuntuacion", t):
        return []
    for m in reversed(found):
        t = _cut(t, m)
    return [] if re.search(r"\d", t) else [Guess("estadistica", {"tipificar": [[_v(m[1]), _v(m[2]), _v(m[3])] for m in found]}, "Cada valor, en desviaciones típicas desde la media de su grupo")]


def _spread(t: str) -> list[Guess]:
    """Diagrama de caja, datos atípicos y deciles de una lista."""
    m = re.fullmatch(rf"(?:.*\b)?(?P<w>diagrama de cajas?(?: y bigotes)?|(?:datos |valores )?atipicos|decil (?P<d>[1-9]))\b[^\d]*?(?P<l>{_RUN})[^\d]*", t)
    if not m or len(data := _numbers(m["l"])) < 4:
        return []
    pide = f"percentil {10 * int(m['d'])}" if m["d"] else "atípicos" if "atip" in m["w"] else ["Q1", "mediana", "Q3", "atípicos"]
    return [Guess("estadistica", {"datos": data, "pide": pide}, "Unos datos para resumir")]


def _one_more(t: str) -> list[Guess]:
    """«La media de cinco números es 8. Si añadimos el 14, ¿cuál es la nueva media?»; «… y si añadimos otro la media es 7, ¿cuál es?»."""
    head = re.match(rf"(?:.*\b)?media (?:aritmetica )?de (?P<n>{_COUNT}) (?:numeros|notas|datos|valores|examenes) (?:es|vale) (?:de )?(?P<m>{_N})\b", t)
    if not head:
        return []
    n, rest = _k(head["n"]), t[head.end():]
    adds = r"(?:anad\w+|agreg\w+|se incorpora|inclu\w+|met\w+)"
    if re.search(r"\d", t[:head.start("n")]):
        return []
    if (m := re.search(rf"\b{adds}(?: (?:un|el|otro|numero|dato|mas|nuevo|de valor|valor|que es|que vale))* ({_N})\b", rest)) and re.search(r"\bnueva\b|\bcual\b|\bcuanto\b", rest) and not re.search(r"\d", _cut(rest, m)):
        return [Guess("evaluar", f"({n}*{_p(head['m'])}+{_p(m[1])})/{n + 1}", f"Lo que sumaban los {n}, más el nuevo, entre {n + 1}")]
    if (m := re.search(rf"\b{adds} (?:otro|un)(?: (?:numero|dato|mas|nuevo))*,? (?:y )?(?:la )?(?:nueva )?media (?:es|pasa a ser|sube a|baja a|queda en|vale)(?: de)? ({_N})\b", rest)) and re.search(r"\bque (?:numero|dato|valor)\b|\bcual\b|\bcuanto\b", rest) and not re.search(r"\d", _cut(rest, m)):
        return [Guess("evaluar", f"{n + 1}*{_p(m[1])}-{n}*{_p(head['m'])}", f"Lo que suman los {n + 1} menos lo que sumaban los {n}")]
    return []


_READERS = (_grouped, _table, _estimator, _share, _scaled, _typified, _spread, _one_more)


def grouped_data(text: str) -> list[Guess]:
    from academic_core.application.math_catalog import plain

    t = " ".join(plain(text).replace("−", "-").replace("¿", " ").split()).strip(" .?")
    if len(t) > 900 or not re.search(r"\d", t):
        return []
    return next((out for read in _READERS if (out := read(t))), [])


__all__ = ["grouped_data"]
