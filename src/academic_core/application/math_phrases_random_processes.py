# SPDX-License-Identifier: MIT
"""Colas («llegan 10 clientes por hora y se atienden 12»), procesos de Poisson y cuentas con medias, varianzas y covarianzas ya sabidas.

Cada número tiene que quedar con un nombre; si sobra alguno, o llegadas y servicios van en unidades que no se saben pasar, no se propone nada.
"""

from __future__ import annotations

import re
from fractions import Fraction

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import Guess

_V = r"\d+(?:[.,]\d+)?(?:/\d+)?"
_UNITS = {"segundo": 1, "minuto": 60, "hora": 3600, "dia": 86400}
_U = r"(?P<{0}>segundo|minuto|hora|dia)s?"


def _f(t: str) -> Fraction:
    return Fraction(t.replace(",", "."))


def _w(v: Fraction) -> str:
    s = f"{float(v):.10g}"
    return s if Fraction(s) == v else str(v)


# -- colas
def _queue(t: str) -> list[Guess]:
    if not re.search(r"\bm/m/\w+|\bcolas?\b|\bllegan\b|\btasa de llegadas?\b|\bservidor|\bventanilla|\bcajer[oa]", t) or re.search(r"\b(?:poisson|probabilidad de que lleguen?|m/g/1|m/d/1|prioridad)\b", re.sub(r"\bsegun un(?:a| proceso de)? poisson\b", "", t)):
        return []
    entry: dict = {}
    if m := re.search(r"\bm/m/(\d+|c|s)(?:/(\d+))?\b", t):
        entry |= ({"puestos": int(m[1])} if m[1].isdigit() and m[1] != "1" else {}) | ({"sitio": int(m[2])} if m[2] else {})
        t = t.replace(m[0], " ")
    if m := re.search(r"\b(?:hay |con |tiene )?(\d+|dos|tres|cuatro) (?:servidores|ventanillas|cajer[oa]s|cajas|puestos|mostradores)\b", t):
        entry["puestos"] = {"dos": 2, "tres": 3, "cuatro": 4}.get(m[1]) or int(m[1])
        t = t.replace(m[0], " ")
    unit = None
    if (a := re.search(rf"(?:lambda|λ)\s*(?:=|de|es)?\s*(?P<v>{_V})(?: (?:clientes?|personas?|paquetes?))?(?: ?(?:por|/) ?{_U.format('u')})?", t)) and (b := re.search(rf"(?:\bmu|μ|µ)\s*(?:=|de|es)?\s*(?P<v>{_V})(?: (?:clientes?|personas?|paquetes?))?(?: ?(?:por|/) ?{_U.format('u')})?", t)):
        if (a["u"] or "") != (b["u"] or ""):
            return []
        lam, mu, unit = _f(a["v"]), _f(b["v"]), a["u"]
        left = t.replace(a[0], " ").replace(b[0], " ")
    else:
        a = re.search(rf"\bllegan?(?: de media| en promedio| a razon de| segun un(?:a| proceso de)? poisson)*(?: de media)? (?P<v>{_V}) (?:de media )?[a-zñ]+(?: de media)? (?:por|cada|a la|al) {_U.format('u')}", t)
        b = re.search(rf"\b(?:se atienden?|atienden?|se sirven?|sirven?|puede atender|es capaz de atender|se despachan)(?: a| de media| en promedio)* (?P<v>{_V})(?: (?:clientes|personas|de media))* (?:por|cada|a la|al) {_U.format('u')}", t)
        c = re.search(rf"\b(?:tarda|tardan|se tarda|dura|es de|servicio de|atender(?:lo|le)?s? (?:cuesta|lleva))(?: de media| en promedio| en atender(?: a cada (?:uno|cliente))?)* (?P<v>{_V}) {_U.format('u')}(?: de media)?(?: (?:en atender|por|con) (?:a )?(?:cada )?(?:un[oa]?|cliente)(?: cliente)?)?", t)
        if not a or bool(b) == bool(c):
            return []
        s = b or c
        unit = a["u"]
        lam = _f(a["v"])
        mu = _f(b["v"]) * _UNITS[unit] / _UNITS[b["u"]] if b else Fraction(_UNITS[unit], _UNITS[c["u"]]) / _f(c["v"])
        left = t.replace(a[0], " ").replace(s[0], " ")
    if m := re.search(r"probabilidad de que (?:haya|esten?)(?: en el sistema)? (?:(mas de|menos de|al menos|como mucho|exactamente) )?(\d+)", left):
        entry["suceso"] = f"P(N{ {'mas de': '>', 'menos de': '<', 'al menos': '>=', 'como mucho': '<='}.get(m[1] or '', '=')}{m[2]})"
        left = left.replace(m[0], " ")
    if re.search(r"\d", left):
        return []
    return [Guess("cola_mm1", {"lambda": _w(lam), "mu": _w(mu), **entry}, "Una cola: llegadas de Poisson y servicio exponencial" + (f"; los tiempos salen en {unit}s" if unit else ""))]


# -- proceso de Poisson
def _poisson(t: str) -> list[Guess]:
    m = re.search(rf"\bproceso de poisson (?:de |con )?(?:tasa|parametro|intensidad|ritmo|lambda|λ)\s*(?:=|de)?\s*(?P<l>{_V})(?: (?:por|/) {_U.format('u')})?", t)
    if not m:
        return []
    rest = t[:m.start()] + " " + t[m.end():]
    e = re.search(r"\b(?:probabilidad de (?:que (?:haya|lleguen|ocurran|se produzcan) )?|p )(?:(?P<how>exactamente|al menos|como mucho|mas de|menos de) )?(?P<k>\d+|ningun[ao]?|una?|dos|tres) ?(?:llegadas?|sucesos?|eventos?|clientes?|llamadas?)?", rest)
    if not e:
        return []
    rest = rest[:e.start()] + " " + rest[e.end():]
    s = re.search(rf"\ben (?:un intervalo de (?:longitud )?|un tiempo |t ?= ?)?(?P<t>{_V}|una?|dos|tres)(?: {_U.format('u')}| unidades(?: de tiempo)?)?\b", rest)
    if not s or re.search(r"\d|\b(?:sabiendo|condicionad|primera|segunda)\w*", rest[:s.start()] + rest[s.end():]) or m["u"] and s["u"] and m["u"] != s["u"]:
        return []
    words = {"un": "1", "una": "1", "dos": "2", "tres": "3"}
    lam = _f(m["l"]) * _f(words.get(s["t"], s["t"]))
    k = words.get(e["k"], "0" if e["k"].startswith("ning") else e["k"])
    sign = {"al menos": ">=", "como mucho": "<=", "mas de": ">", "menos de": "<"}.get(e["how"] or "", "=")
    return [Guess("variable_aleatoria", {"dist": "poisson", "parametros": {"lambda": _w(lam)}, "suceso": f"P(X{sign}{k})"}, f"En un proceso de Poisson, las llegadas de un tiempo son una Poisson de media tasa por tiempo: {_w(lam).replace('.', ',')}")]


# -- medias y varianzas ya sabidas
def _moments(t: str) -> list[Guess]:
    t = t.replace("²", "^2").replace("σ", "sigma").replace("·", "*")
    known: dict[str, str] = {}
    given = (("ex2", r"e\s*[(\[]\s*x\s*\^\s*2\s*[)\]]"), ("ex", r"e\s*[(\[]\s*x\s*[)\]]"), ("vx", r"var\s*[(\[]\s*x\s*[)\]]"), ("vy", r"var\s*[(\[]\s*y\s*[)\]]"), ("cov", r"cov(?:arianza)?\s*(?:[(\[]\s*x\s*,\s*y\s*[)\]])?"), ("sx", r"(?:sigma|desviacion(?: tipica)?)\s*_?\s*(?:de |\(\s*)?x\s*\)?"), ("sy", r"(?:sigma|desviacion(?: tipica)?)\s*_?\s*(?:de |\(\s*)?y\s*\)?"))
    for key, pattern in given:
        if m := re.search(rf"\b{pattern}\s*(?:=|es|vale)\s*(-?{_V})", t):
            known[key] = f"({m[1].replace(',', '.')})"
            t = t[:m.start()] + " ; " + t[m.end():]
    if len(known) < 2 or re.search(r"\d", re.sub(r"\d\s*\*?\s*[xy]\b", "", t)):
        return []
    if any(k in known and Fraction(known[k][1:-1]) < 0 for k in ("ex2", "vx", "vy", "sx", "sy")):
        return []
    var = {v: known.get(f"v{v}") or (f"{known[f's{v}']}^2" if f"s{v}" in known else None) for v in "xy"}
    if set(known) == {"ex", "ex2"}:
        if not re.search(r"\bvarianza\b|\bvar\b|\bdesviacion\b", t) or Fraction(known["ex2"][1:-1]) < Fraction(known["ex"][1:-1]) ** 2:
            return []
        core = f"{known['ex2']}-{known['ex']}^2"
        return [Guess("evaluar", f"sqrt({core})" if "desviacion" in t else core, "La varianza es la media de los cuadrados menos el cuadrado de la media" + ("; la desviación, su raíz" if "desviacion" in t else ""))]
    if "ex" in known or "ex2" in known or "cov" not in known or not var["x"] or not var["y"]:
        return []
    if Fraction(known["cov"][1:-1]) ** 2 > _square(var["x"]) * _square(var["y"]):
        return []                                                # ninguna pareja de variables tiene esa covarianza
    if m := re.search(r"\bvar(?:ianza)?\s*(?:de\s*)?[(\[]?\s*(?P<a>-?\s*\d*)\s*\*?\s*x\s*(?P<s>[+-])\s*(?P<b>\d*)\s*\*?\s*y\s*[)\]]?", t):
        a, b = (re.sub(r"\s", "", m["a"]) or "1").replace("-", "-1") if re.sub(r"\s", "", m["a"]) in ("", "-") else re.sub(r"\s", "", m["a"]), f"{m['s']}{m['b'] or 1}"
        return [Guess("evaluar", f"({a})^2*{var['x']}+({b})^2*{var['y']}+2*({a})*({b})*{known['cov']}", "Var(aX + bY) = a²·Var(X) + b²·Var(Y) + 2ab·Cov(X, Y)")]
    if re.search(r"\bcorrelacion\b|\brho\b|ρ", t):
        return [Guess("evaluar", f"{known['cov']}/sqrt({var['x']}*{var['y']})", "La correlación es la covarianza entre el producto de las desviaciones")]
    return []


def _square(text: str) -> Fraction:
    body = text.removesuffix("^2").strip("()")
    return Fraction(body) ** (2 if text.endswith("^2") else 1)


_READERS = (_poisson, _queue, _moments)


def _read(g: dict) -> list[Guess]:
    t = re.sub(r"\s+", " ", plain(g["all"]).replace("¿", " ")).strip(" .?")
    return next((out for read in _READERS if (out := read(t))), [])


RULES = ((r"(?P<all>.*(?:m/m/|\bcolas?\b|\bllegan\b|proceso de poisson|\be\s*[(\[]\s*x|\bvar\s*[(\[]|\bcov).*)", _read),)

__all__ = ["RULES"]
