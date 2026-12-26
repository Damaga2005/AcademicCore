# SPDX-License-Identifier: MIT
"""«Un globo se infla a 100 cm³/s. ¿A qué velocidad crece el radio cuando mide 5 cm?», la escalera que resbala, el depósito que se llena, la sombra que crece."""

from __future__ import annotations

import re
from fractions import Fraction

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import Guess

_NUM = r"\d+(?:[.,]\d+)?"
_LEN = {"mm": Fraction(1, 1000), "cm": Fraction(1, 100), "dm": Fraction(1, 10), "m": Fraction(1), "km": Fraction(1000)}
_LONG = (("milimetros?", "mm"), ("centimetros?", "cm"), ("decimetros?", "dm"), ("kilometros?", "km"), ("metros?", "m"))
_U = r"(?P<u>mm|cm|dm|km|m)(?P<e>[23]?)"
_TIME = r"(?P<t>segundos?|minutos?|horas?|dias?|seg|min|s|h)"
_RATE = re.compile(rf"(?P<n>{_NUM}) ?(?:{_U}|(?P<l>litros?|l)) ?(?:/|por|cada) ?{_TIME}\b")
_LENGTH = re.compile(rf"(?P<n>{_NUM}) ?{_U}\b(?! ?(?:/|por\b|cada\b))")
_SHORT = {"seg": "s", "min": "min", "s": "s", "h": "h"}
_UP = r"\b(?:crece|aumenta|se infla|inflamos|inflando|sube|se llena|llenamos|llenando|entra|echamos|se echa|vierte|se vierte|se expande|se dilata|se hincha|alarga|agranda|ensancha|se aleja|alejandose|se separa)\w*"
_DOWN = r"\b(?:decrece|disminuye|baja|se derrite|derritiendo|se desinfla|desinflando|pierde|se vacia|vaciando|sale|se encoge|encoge|se reduce|se contrae|se escapa|escapandose)\w*"
_ASK = re.compile(r"\b(?:a que (?:velocidad|ritmo|razon)|con que (?:velocidad|rapidez|ritmo)|que velocidad|como de (?:rapido|deprisa)|cual es la velocidad|calcula (?:la velocidad|el ritmo|la rapidez)|halla (?:la velocidad|el ritmo|la rapidez))\b")
_WORDS = (("superficie", "S"), ("area", "S"), ("volumen", "V"), ("radio", "r"), ("diametro", "d"), ("perimetro", "L"), ("circunferencia", "L"), ("longitud", "L"), ("diagonal", "D"), ("arista", "a"), ("lado", "a"))
_NAMES = {"S": "la superficie", "V": "el volumen", "r": "el radio", "d": "el diámetro", "L": "la longitud", "D": "la diagonal", "a": "el lado"}
_BODIES = (
    (r"\b(?:globo|esferic[oa]|esfera|pompa|burbuja|bola|pelota)\b", "r", {"V": "4/3*pi*r^3", "S": "4*pi*r^2", "d": "2*r"}, "una esfera"),
    (r"\b(?:circulo|circular|circunferencia|onda|disco|mancha)\b", "r", {"S": "pi*r^2", "L": "2*pi*r", "d": "2*r"}, "un círculo"),
    (r"\b(?:cubo|cubit[oa]s?|cubic[oa])\b", "a", {"V": "a^3", "S": "6*a^2"}, "un cubo"),
    (r"\bcuadrad[oa]\b", "a", {"S": "a^2", "L": "4*a", "D": "sqrt(2)*a"}, "un cuadrado"),
)


def _written(q: Fraction) -> str:
    return str(q)


def _flat(raw: str) -> str:
    t = plain(raw.replace("³", "3").replace("²", "2").replace("^", "").replace("−", "-"))
    for long, short in _LONG:
        t = re.sub(rf"\b{long} cubicos\b", short + "3", t)
        t = re.sub(rf"\b{long} cuadrados\b", short + "2", t)
        t = re.sub(rf"\b{long}\b", short, t)
    return re.sub(r"\s+", " ", t).strip(" .?!¡¿")


def _number(x: str) -> Fraction:
    return Fraction(x.replace(",", "."))


class _Units:
    """Todo a la unidad de longitud en que se da el tamaño, y al tiempo del ritmo."""

    def __init__(self, unit: str, time: str) -> None:
        self.unit, self.time = unit, _SHORT.get(time, time.rstrip("s") if time != "s" else "s").replace("segundo", "s").replace("minuto", "min").replace("hora", "h").replace("dia", "día")

    def rate(self, m: re.Match) -> tuple[Fraction, int]:
        n = _number(m["n"])
        if m["l"]:
            return n * (_LEN["dm"] / _LEN[self.unit]) ** 3, 3
        k = int(m["e"] or 1)
        return n * (_LEN[m["u"]] / _LEN[self.unit]) ** k, k

    def length(self, m: re.Match) -> Fraction:
        return _number(m["n"]) * (_LEN[m["u"]] / _LEN[self.unit]) ** int(m["e"] or 1)

    def of(self, power: int) -> str:
        return f"{self.unit}{'²' if power == 2 else '³' if power == 3 else ''}/{self.time}"


_POWER = {"V": 3, "S": 2}


def _way(told: str) -> int:
    """+1 si lo que se cuenta crece, −1 si mengua, 0 si no está claro."""
    up, down = re.search(_UP, told), re.search(_DOWN, told)
    return 0 if bool(up) == bool(down) else 1 if up else -1


def _entry(base: str, sizes: dict, knows: str, rate: Fraction, now: tuple[str, Fraction] | None, asks: str, name: str, unit: str, why: str) -> list[Guess]:
    e: dict = {"calculo": "ritmos", "var": base, "magnitudes": {k: v for k, v in sizes.items() if k in (knows, asks, now[0] if now else "")}, "sabe": knows, "ritmo": _written(rate)}
    if now:
        e["ahora"] = {now[0]: _written(now[1])}
    return [Guess("derivar", e | {"pide": asks, "nombre": name, "unidad": unit}, why)]


def _parts(t: str) -> tuple[str, str, re.Match, list[re.Match]] | None:
    """Lo que se cuenta, lo que se pregunta, el único ritmo que se da y las longitudes."""
    q = _ASK.search(t)
    rates = list(_RATE.finditer(t))
    if not q or len(rates) != 1:
        return None
    lengths = [m for m in _LENGTH.finditer(t) if not rates[0].start() <= m.start() < rates[0].end()]
    return (t[:q.start()], t[q.start():], rates[0], lengths) if rates[0].start() < q.start() else None


def _which(text: str) -> str:
    found = [(m.start(), k) for w, k in _WORDS if (m := re.search(rf"\b{w}\b", text))]
    return min(found)[1] if found else ""


def _bodies(t: str) -> list[Guess]:
    if not (p := _parts(t)):
        return []
    told, asked, r, lengths = p
    bodies = [b for b in _BODIES if re.search(b[0], told)] or [b for b in _BODIES if re.search(b[0], asked)]
    if len(lengths) != 1 or not bodies or re.search(r"\b(?:cono|conic[oa]|cilindr\w+|deposito|tanque|escalera|semiesfer\w+)\b", t):
        return []
    _p, base, sizes, name = bodies[0]
    sizes = sizes | {base: base}
    units = _Units(lengths[0]["u"], r["t"])
    rate, power = units.rate(r)
    before, _, when = asked.partition(" cuando ")
    asks = _which(before)
    if power == 1:
        knows = _which(told[max(0, told.rfind(". ", 0, r.start())):r.start()])
        if not knows or _POWER.get(knows):
            return []
    else:
        knows = {2: "S", 3: "V"}[power]
        if other := _which(re.split(r"[.,;]", told[:r.start()])[-1]):
            if other != knows:
                return []
    now_text = when or told[r.end():]
    now = _which(now_text) or (asks if re.search(r"\b(?:mide|mida|vale|valga|es|sea|tiene|tenga)\b", now_text) else "")
    if not {asks, knows, now} <= set(sizes) or not asks or asks == knows or int(lengths[0]["e"] or 1) != _POWER.get(now, 1) or not (sign := _way(told)):
        return []
    return _entry(base, sizes, knows, sign * rate, (now, units.length(lengths[0])), asks, "el área" if asks == "S" and "V" not in sizes else _NAMES[asks], units.of(_POWER.get(asks, 1)), f"Dos cantidades de {name} que cambian a la vez: la regla de la cadena")


def _ladder(t: str) -> list[Guess]:
    """La escalera apoyada en la pared: x² + y² = L²."""
    if "escalera" not in t or not (p := _parts(t)):
        return []
    told, asked, r, lengths = p
    long = re.search(rf"\bescalera (?:de mano )?(?:de|que mide) (?:largo |longitud )?({_NUM}) ?(mm|cm|dm|m)\b", t)
    foot, top = r"\b(?:pie|base|parte (?:de abajo|inferior)|extremo inferior)\b", r"\b(?:parte (?:de arriba|superior|alta)|extremo superior|punta|lo alto|arriba)\b"
    before, _, when = asked.partition(" cuando ")
    if not long or not when or len(lengths) != 2 or r["l"] or (r["e"] or "1") != "1" or bool(re.search(foot, before)) == bool(re.search(top, before)):
        return []
    knows_text = re.split(r"[.;]", told[:r.start()])[-1]
    if bool(re.search(foot, knows_text)) == bool(re.search(top, knows_text)) or bool(re.search(foot, when)) == bool(re.search(top, when)):
        return []
    at = next((m for m in lengths if m.start() >= t.index(when)), None)
    if at is None or at["e"]:
        return []
    side = lambda s: "x" if re.search(foot, s) else "y"  # noqa: E731
    knows, asks, now = side(knows_text), side(before), side(when)
    if knows == asks:
        return []
    units = _Units(at["u"], r["t"])
    total = _number(long[1]) * _LEN[long[2]] / _LEN[at["u"]]
    rate, _k = units.rate(r)
    # el pie se aleja de la pared; lo de arriba baja
    away = re.search(r"\b(?:alej|separ|resbal|desliz)\w*", told) and not re.search(r"\b(?:acerc|empuj)\w*", told)
    if not away or units.length(at) >= total:
        return []
    other = {"x": "y", "y": "x"}[now]
    return _entry(now, {other: f"sqrt({total * total}-{now}^2)"}, knows, rate if knows == "x" else -rate, (now, units.length(at)), asks, "el pie" if asks == "x" else "la parte de arriba", units.of(1),
                  "La escalera, la pared y el suelo forman un triángulo rectángulo: x es la distancia del pie a la pared, y la altura")


def _tank(t: str) -> list[Guess]:
    """Un depósito cónico (con la punta abajo) o cilíndrico que se llena o se vacía."""
    if not re.search(r"\b(?:deposito|tanque|recipiente|vaso|cono|embudo|cisterna|copa)\b", t) or not (p := _parts(t)):
        return []
    told, asked, r, lengths = p
    cone, tube = re.search(r"\b(?:cono|conic[oa]|embudo)\b", told), re.search(r"\bcilindr\w+", told)
    before, _, when = asked.partition(" cuando ")
    if bool(cone) == bool(tube) or not re.search(r"\b(?:nivel|altura|agua)\b", before) or not (r["l"] or r["e"] == "3") or not (sign := _way(told)):
        return []
    width = re.search(rf"\b(?P<w>radio|diametro)(?: de la base| superior)?(?: de| es| mide| es de)? ({_NUM}) ?(mm|cm|dm|m)\b|(?P<n>{_NUM}) ?(?P<u>mm|cm|dm|m) de (?P<w2>radio|diametro)", told)
    if not width or any(m["e"] for m in lengths):
        return []
    unit = width["u"] or width[3]
    units = _Units(unit, r["t"])
    radius = _number(width["n"] or width[2]) / (2 if (width["w"] or width["w2"]) == "diametro" else 1)
    rate = sign * units.rate(r)[0]
    if tube:
        return _entry("h", {"V": f"pi*({radius})^2*h"}, "V", rate, None, "h", "el nivel", units.of(1), "Un cilindro que se llena: el volumen es la base por la altura del agua")
    tall = re.search(rf"\baltura(?: de| es| mide| es de)? ({_NUM}) ?(mm|cm|dm|m)\b|({_NUM}) ?(mm|cm|dm|m) de (?:altura|alto|profundidad)", told)
    at = next((m for m in lengths if when and m.start() >= t.rindex(when)), None)
    if not tall or not at or len(lengths) != 3 or re.search(r"\b(?:vertice|punta) (?:hacia )?arriba\b", t):
        return []
    height = _number(tall[1] or tall[3]) * _LEN[tall[2] or tall[4]] / _LEN[unit]
    if units.length(at) > height:
        return []
    return _entry("h", {"V": f"pi/3*({radius / height})^2*h^3"}, "V", rate, ("h", units.length(at)), "h", "el nivel", units.of(1),
                  f"Un cono con la punta abajo: por semejanza, el radio del agua es {radius / height} de su altura")


def _lamp(t: str) -> list[Guess]:
    """La sombra de quien se aleja de una farola: triángulos semejantes."""
    if "sombra" not in t or not re.search(r"\b(?:farola|farol|foco|poste|lampara)\b", t) or not (p := _parts(t)):
        return []
    told, asked, r, lengths = p
    lamp = re.search(rf"\b(?:farola|farol|foco|poste|lampara)(?: \w+){{0,4}}? ({_NUM}) ?(mm|cm|dm|m)\b", t)
    who = [m for m in lengths if not lamp or m.start() != lamp.start(1)]
    if not lamp or len(who) != 1 or who[0]["e"] or r["l"] or r["e"] or not re.search(r"\balej\w+", told) or not re.search(r"\b(?:crece|aumenta|alarga|se alarga)\b.*\bsombra\b|\bsombra\b.*\b(?:crece|aumenta|se alarga)\b|\bcrece su sombra\b", asked) or re.search(r"\b(?:extremo|punta|final)\b", asked):
        return []
    units = _Units(r["u"], r["t"])
    high, person = _number(lamp[1]) * _LEN[lamp[2]] / _LEN[r["u"]], units.length(who[0])
    if person >= high:
        return []
    return _entry("x", {"s": f"{person / (high - person)}*x"}, "x", units.rate(r)[0], None, "s", "la sombra", units.of(1), "Triángulos semejantes: s es lo que mide la sombra y x, la distancia a la farola")


def _watched(t: str) -> list[Guess]:
    """Un globo que sube en vertical y alguien que lo mira desde el suelo: d² = D² + h²."""
    if not re.search(r"\b(?:observador|persona|camara|alguien|espectador)\w*\b", t) or not (p := _parts(t)):
        return []
    told, asked, r, lengths = p
    before, _, when = asked.partition(" cuando ")
    if not re.search(r"\b(?:asciende|sube|se eleva|despega)\b", told) or not re.search(r"\bvertical\w*", told) or not when or len(lengths) != 2 or any(m["e"] for m in lengths) or r["l"] or r["e"]:
        return []
    if not re.search(r"\b(?:se aleja|distancia|separa\w*)\b", before) or not re.search(r"\b(?:altura|alto|sube|ha subido|del suelo)\b", when) or not t.rindex(when) <= lengths[1].start():
        return []
    units = _Units(r["u"], r["t"])
    away, high = (units.length(m) for m in lengths)
    return _entry("h", {"d": f"sqrt({away * away}+h^2)"}, "h", units.rate(r)[0], ("h", high), "d", "la distancia al observador", units.of(1), "Un triángulo rectángulo: h es la altura, y d, la distancia en línea recta")


def _apart(t: str) -> list[Guess]:
    """Dos que salen a la vez del mismo sitio en direcciones perpendiculares."""
    v = [m for m in _RATE.finditer(t) if not m["l"] and not m["e"]]
    ways = re.findall(r"\b(?:norte|sur|este|oeste)\b", t)
    if not re.search(r"\bmismo (?:punto|sitio|lugar)\b|\bmisma ciudad\b", t) or not re.search(r"\b(?:a que velocidad|con que (?:rapidez|velocidad)|a que ritmo)\b.*\b(?:separ|alej)\w*|\bdistancia entre\b", t) or len(v) != 2 or len({(m["u"], m["t"]) for m in v}) != 1:
        return []
    if len(ways) != 2 or (ways[0] in ("norte", "sur")) == (ways[1] in ("norte", "sur")) or re.search(r"\b(?:mas tarde|despues|antes)\b", t):
        return []
    a, b = (_number(m["n"]) for m in v)
    return [Guess("simplificar", f"sqrt(({a})^2+({b})^2)", f"En {v[0]['u']}/{_Units(v[0]['u'], v[0]['t']).time}: van en ángulo recto, así que cada unidad de tiempo se separan la hipotenusa; siempre lo mismo")]


def rates(raw: str) -> list[Guess]:
    if len(raw) > 500 or re.search(r"\d\.\d{3}(?!\d)", raw):
        return []
    t = _flat(raw)
    if not _ASK.search(t):
        return []
    for read in (_apart, _watched, _ladder, _lamp, _tank, _bodies):
        if found := read(t):
            return found
    return []


__all__ = ["rates"]
