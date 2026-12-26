# SPDX-License-Identifier: MIT
"""Problemas de electrónica contados con palabras que ya resuelve una calculadora del motor: el LED y su resistencia, el zéner, el 555, estrella y triángulo…

Aquí solo se reconoce el problema y se pone cada cantidad en su casilla: la cuenta la hace la calculadora. Si sobra una cantidad, falta
o no se sabe de qué es, no se ofrece.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Iterator
from dataclasses import dataclass, field

from academic_core.application import circuit_tools as T
from academic_core.application.palette import SOLVE, Entry
from academic_core.domain.circuits.circuits.calc_ac import color_de_banda

_UNITS = {"V": r"mv|kv|v|voltios?|milivoltios?", "A": r"[mµμu]a|a|amperios?|miliamperios?|microamperios?", "Ω": r"[kKmM]?(?:Ω|Ω|ohmios?|ohms?)|kiloohmios?|megaohmios?|k(?![\w])", "W": r"[mk]?w|vatios?|kilovatios?",
          "F": r"[pnµμum]?f|faradios?|microfaradios?|nanofaradios?|picofaradios?", "H": r"[nµμum]?h(?!z)|henrios?|milihenrios?|microhenrios?", "Hz": r"[kmg]?hz|hercios?|kilohercios?|megahercios?", "s": r"[mµμun]?s|segundos?|milisegundos?|microsegundos?",
          "%": r"%|por ciento", "dB": r"db"}
_WORDS = {"voltio": "V", "milivoltio": "mV", "amperio": "A", "miliamperio": "mA", "microamperio": "uA", "ohmio": "ohm", "ohm": "ohm", "kiloohmio": "kohm", "megaohmio": "Mohm", "vatio": "W", "kilovatio": "kW", "faradio": "F", "microfaradio": "uF",
          "nanofaradio": "nF", "picofaradio": "pF", "henrio": "H", "milihenrio": "mH", "microhenrio": "uH", "hercio": "Hz", "kilohercio": "kHz", "megahercio": "MHz", "segundo": "s", "milisegundo": "ms", "microsegundo": "us"}
_ALL = "|".join(f"(?P<{name}>{how})" for name, how in zip(("V", "A", "R", "W", "F", "H", "Hz", "s", "pc", "dB"), _UNITS.values(), strict=True))
#: «10 kΩ», «β = 100»; el número de «R1» o de «E24» es parte de un nombre
_AMOUNT = re.compile(rf"(?<![\w.,])(?P<n>[-−]?\d+(?:[.,]\d+)?)(?:\s?(?:{_ALL})(?![\wΩ]))?", re.IGNORECASE)
_KIND = {"R": "Ω", "pc": "%"}


@dataclass(frozen=True)
class _Amount:
    value: str                                              # como lo lee la calculadora: «10 kohm»
    kind: str
    near: str                                               # lo de alrededor, sin acentos, con «#» en su sitio


@dataclass(frozen=True)
class _Recipe:
    tool: str
    title: str
    said: str
    asks: str
    fields: tuple[tuple[str, str, str], ...]                # (casilla, de qué es, palabras al lado, de más a menos claras con «||»; "" si vale cualquiera)
    key: str                                                # el resultado que se pide, para comprobar que sale
    fixed: dict[str, str] = field(default_factory=dict)
    optional: tuple[str, ...] = ()
    never: str = ""


def _fold(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if not unicodedata.combining(c))


def _unit(written: str) -> str:
    low = written.lower()
    if (word := _WORDS.get(low.removesuffix("s")) or _WORDS.get(low)) and len(low) > 2:
        return word
    return written.replace("Ω", "ohm").replace("Ω", "ohm").replace("µ", "u").replace("μ", "u").replace("ohmios", "ohm").replace("ohmio", "ohm")


def _shared(text: str) -> str:
    """«con 10 y 20 kΩ» y «de 10, 20 y 30 Ω»: la unidad es de todas."""
    unit = r"(?:[kKM]?(?:Ω|Ω|ohmios?)|[kKM](?!\w)|V|mA)"
    return re.sub(rf"((?:(?<![\w.,])\d+(?:[.,]\d+)?, )*(?<![\w.,])\d+(?:[.,]\d+)? (?:y|e) \d+(?:[.,]\d+)?) ?({unit})(?!\w)", lambda m: re.sub(r"(\d+(?:[.,]\d+)?)", rf"\1 {m[2]}", m[1]), text)


def _amounts(text: str) -> list[_Amount]:
    found = list(_AMOUNT.finditer(text))
    out = []
    for i, m in enumerate(found):
        name = m.lastgroup if m.lastgroup not in (None, "n") else ""
        kind = _KIND.get(name, name)
        written = m[0][len(m["n"]):].strip()
        before = text[found[i - 1].end() if i else 0:m.start()]
        after = text[m.end():found[i + 1].start() if i + 1 < len(found) else len(text)]
        near = _fold(re.split(r"[.;?]\s", before)[-1]) + "#" + _fold(re.split(r"[.;?¿]", after)[0])
        out.append(_Amount(m["n"].replace(",", ".").replace("−", "-") + (" " + _unit(written) if written and kind != "%" else ""), kind, near))
    return out


_RECIPES = (
    _Recipe("led-serie", "La resistencia de un LED", r"\bled\b", r"resistencia", (("vf", "V", r"caida[^#]*#||#[^#]*(?:en el led|de caida)||\bvf[^#]*#||\bled[^#]*#"), ("i_f", "A", ""), ("vs", "V", "")), "R", {"serie": "E24"}, never=r"\bdos\b|\btres\b|\d leds|en serie con otro|\bleds\b|paralelo"),
    _Recipe("zener", "Un regulador con zéner", r"\bzener\b", r"corriente|intensidad|potencia|regula", (("vz", "V", r"zener[^#]*#|\bvz[^#]*#"), ("rl", "Ω", r"carga[^#]*#|\brl[^#]*#"), ("rs", "Ω", ""), ("vi", "V", "")), "Iz", optional=("rl",),
            never=r"minim|maxim|rango|vari|\bdos\b|tolerancia|corriente (?:pasa |circula )?(?:por|de|en) la (?:resistencia|carga).*carga|carga.*corriente (?:pasa |circula )?(?:por|de|en) la (?:resistencia|carga)"),
    _Recipe("bjt-polarizacion", "Un transistor con resistencia de base: su punto de trabajo", r"\btransistor\b|\bbjt\b|\bnpn\b", r"corriente|punto|region|\bic\b|\bvce\b|tension|satur|activa",
            (("beta", "", r"(?:β|beta|hfe|ganancia)[^#]*#"), ("rb", "Ω", r"\brb\b[^#]*#|\bbase[^#]*#|#[^#]{0,12}\bbase"), ("rc", "Ω", r"\brc\b[^#]*#|colector[^#]*#|#[^#]{0,16}colector"), ("vcc", "V", r"\bvcc\b[^#]*#|alimenta[^#]*#|bateria[^#]*#|fuente[^#]*#")), "IC", {"topologia": "base_fija"},
            never=r"\bvbb\b|\bre\b|emisor (?:de|con)|\bpnp\b|divisor|darlington|alterna|ganancia (?:de tension|en tension)|\br1\b|\br2\b"),
    _Recipe("divisor", "Un divisor de tensión", r"\bdivisor(?: de tension| resistivo)?\b", r"tension|salida|vout", (("rl", "Ω", r"\bcarga[^#]*#|\brl[^#]*#"), ("r1", "Ω", ""), ("r2", "Ω", ""), ("vin", "V", "")), "Vout", optional=("rl",), never=r"corriente|dise[nñ]|para (?:obtener|conseguir|que)|base|transistor|condensador|bobina|potencia"),
    _Recipe("delta-y", "De triángulo a estrella", r"\b(?:en|de|un|conectadas en) (?:triangulo|delta)\b.*\bestrella\b|\ba estrella\b.*\b(?:triangulo|delta)\b", r"estrella", (("r1", "Ω", ""), ("r2", "Ω", ""), ("r3", "Ω", "")), "Ra", {"sentido": "delta"}, never=r"\ben estrella\b.*\b(?:a|en) (?:triangulo|delta)\b|linea|fase|motor|\bv\b"),
    _Recipe("delta-y", "De estrella a triángulo", r"\b(?:en|de|una|conectadas en) (?:estrella)\b.*\b(?:triangulo|delta)\b|\ba (?:triangulo|delta)\b.*\bestrella\b", r"triangulo|delta", (("r1", "Ω", ""), ("r2", "Ω", ""), ("r3", "Ω", "")), "", {"sentido": "y"}, never=r"\ben (?:triangulo|delta)\b.*\b(?:a|en) estrella\b|\ba estrella\b|linea|fase|motor|\bv\b"),
    _Recipe("oscilador", "Un 555 astable: frecuencia y ciclo de trabajo", r"\b555\b.*\bastable|\bastable\b.*\b555\b", r"frecuencia|periodo|ciclo", (("r1", "Ω", r"\br(?:1|a)\b[^#]*#"), ("r2", "Ω", r"\br(?:2|b)\b[^#]*#"), ("c", "F", "")), "f", {"tipo": "555-astable"}, never=r"monoestable"),
    _Recipe("oscilador", "Un 555 monoestable: lo que dura el pulso", r"\b555\b.*\bmonoestable|\bmonoestable\b.*\b555\b", r"dura|tiempo|pulso|ancho", (("r1", "Ω", ""), ("c", "F", "")), "t", {"tipo": "555-monoestable"}, never=r"astable(?<!monoestable)|para que"),
    _Recipe("colores", "El código de colores", r"\b(?:resistencia|bandas|codigo)\b", r"(?:que |cual es (?:el|su) )?(?:valor|vale|colores)|cuantos ohmios", (), "valor_ohm", {"cifras": "4"}),
    _Recipe("regulador-lineal", "Lo que disipa un regulador lineal", r"\bregulador(?: lineal)?\b|\b78\d\d\b", r"disipa|rendimiento|potencia", (("vo", "V", r"salida[^#]*#||#[^#]{0,14}salida||\bda #||\ba #||regulador de #"), ("io", "A", ""), ("vin", "V", "")), "Pd", never=r"zener|conmutad|buck|°|temperatura"),
    _Recipe("trifasica", "Una carga trifásica equilibrada", r"\btrifasic", r"potencia", (("fp", "", r"factor de potencia[^#]*#|\bfp\b[^#]*#|cos[^#]*#"), ("vlinea", "V", r""), ("ilinea", "A", "")), "P", never=r"rectificador|fase de|tension de fase|corriente de fase|impedancia|motor de"),
    _Recipe("valor-eficaz", "El valor eficaz de una onda", r"\b(?:senoidal|sinusoidal|seno|senoide|cuadrada|triangular)\b.*\b(?:pico|amplitud|maxim)|\b(?:pico|amplitud|maxim)\w*\b.*\b(?:senoidal|sinusoidal|seno|senoide|cuadrada|triangular)\b", r"eficaz|\brms\b|valor medio", (("vp", "V", ""),), "Vrms", never=r"pico a pico|continua|rectific|offset|desplaz|ciclo de trabajo|pwm"),
    _Recipe("rc-tau", "La constante de tiempo", r"\brc\b|\brl\b|condensador|bobina|autoinduccion", r"constante de tiempo", (("r", "Ω", ""), ("c", "F", ""), ("l", "H", "")), "tau", optional=("c", "l"), never=r"paralelo|\bdos\b|se descarga"),
    _Recipe("serie-e", "El valor comercial más cercano", r"\b(?:valor (?:comercial|normalizado|estandar)|serie e ?\d+)\b", r"cercan|comercial|normalizado|proxim", (("valor", "Ω", ""),), "nominal"),
    _Recipe("rectificador", "Un rectificador con condensador", r"\brectificador\b", r"rizado|tension|continua", (("vrms", "V", ""), ("f", "Hz", ""), ("c", "F", ""), ("i", "A", "")), "rizado", never=r"zener|bobina|trifasic|tiristor|de pico|sin condensador|precision"),
    _Recipe("resonancia", "La frecuencia de resonancia", r"\bresonancia\b", r"resonancia|factor de calidad|ancho de banda", (("r", "Ω", ""), ("l", "H", ""), ("c", "F", "")), "f0", never=r"corriente|tension|a \d+ ?hz"),
    _Recipe("thevenin-carga", "La carga que recibe más potencia", r"\bmaxima potencia\b|\bpotencia maxima\b|\bmaxima transferencia\b", r"carga|resistencia|potencia", (("rth", "Ω", ""), ("vth", "V", "")), "Pmax", never=r"en paralelo|alterna|\bhz\b|\bdos\b|\by otra\b|disipa|soporta"),
)


def _placed(r: _Recipe, amounts: list[_Amount]) -> dict[str, str] | None:
    """Cada cantidad en su casilla, o ``None`` si alguna no tiene sitio o falta."""
    left, out = list(amounts), dict(r.fixed)
    for name, kind, cue in r.fields:
        one = next((a for how in cue.split("||") for a in left if a.kind == kind and (not how or re.search(how, a.near))), None)
        if one is None:
            if name not in r.optional:
                return None
            continue
        left.remove(one)
        out[name] = one.value
    return None if left else out


def _by_name(r: _Recipe, said: str, given: list[_Amount]) -> dict[str, str] | None:
    """Lo que no es una cantidad por casilla: los colores, tres iguales, y la carga que se busca."""
    if r.tool == "colores":
        bands = [c for w in re.findall(r"[^\W\d_]+", said) if (c := color_de_banda(w))]
        if given or len(bands) not in (4, 5) or re.search(r"\bled\b|cable", said):
            return None
        return {"bandas": ", ".join(bands), "cifras": str(len(bands))}
    if r.tool == "delta-y" and len(given) == 1 and re.search(r"\btres (?:resistencias|resistores)(?: iguales)?\b", said):
        return _placed(r, given * 3)
    if r.tool == "serie-e":
        m = re.search(r"\be ?(6|12|24|48|96|192)\b", said)
        placed = _placed(r, [a for a in given if a.kind])
        return placed | {"serie": f"E{m[1]}"} if m and placed else None
    if r.tool == "resonancia":
        placed = _placed(r, given)
        kind = [k for k in ("serie", "paralelo") if re.search(rf"\b{k}\b", said)]
        return placed | {"topo": kind[0]} if placed and len(kind) == 1 else None
    if r.tool == "valor-eficaz":
        forms = {"seno": r"\b(?:senoidal|sinusoidal|seno|senoide)\b", "cuadrada": r"\bcuadrada\b", "triangular": r"\btriangular\b"}
        placed, kind = _placed(r, given), [k for k, how in forms.items() if re.search(how, said)]
        return placed | {"forma": kind[0]} if placed and len(kind) == 1 else None
    if r.tool == "trifasica":
        placed, kind = _placed(r, given), [k for k in ("estrella", "triangulo") if re.search(rf"\b{k}\b", said)]
        return placed | {"conexion": kind[0]} if placed and len(kind) == 1 else None
    if r.tool == "rectificador":
        placed, kind = _placed(r, given), [k for k, how in (("puente", r"\b(?:puente|onda completa)\b"), ("media", r"\bmedia onda\b")) if re.search(how, said)]
        return placed | {"tipo": kind[0]} if placed and len(kind) == 1 else None
    if r.tool == "thevenin-carga":
        placed = _placed(r, given)
        return placed | {"rl": placed["rth"]} if placed else None      # la máxima se lleva con una carga igual a la de dentro
    if r.tool == "divisor":
        placed = _placed(r, given)
        ohms = [a for a in given if a.kind == "Ω"]
        if placed is None and len(ohms) == 3 and ohms[2].value in (ohms[0].value, ohms[1].value) and ohms[0].value != ohms[1].value:      # «¿Qué tensión hay en la de 20 kΩ?»
            placed = _placed(r, [a for a in given if a is not ohms[2]])
            if placed and ohms[2].value == ohms[0].value:
                placed["r1"], placed["r2"] = placed["r2"], placed["r1"]
        elif placed is None and len(ohms) == 3:
            return None
        return placed
    return _placed(r, given)


def read(text: str) -> tuple[_Recipe, dict[str, str]] | None:
    """La calculadora que lo resuelve y lo que va en cada casilla."""
    text = _shared(re.sub(r"\s+", " ", text).strip())
    said = _fold(text)
    if re.search(r"\b(?:v|i|vs|vi) ?\d* \w+ 0\b", said) and "\n" in text:
        return None
    given = [a for a in _amounts(re.sub(r"\b555\b|\b78\d\d\b", "", text) if re.search(r"\b(?:555|78\d\d)\b", text) else text)]
    for r in _RECIPES:
        if not re.search(r.said, said) or not re.search(r.asks, said) or r.never and re.search(r.never, said):
            continue
        values = _by_name(r, said, given)
        if values is None:
            continue
        blank = {f["name"]: "" for f in T.form(T.home(r.tool), r.tool, None)}
        blank = {k: values.get(k, "") for k in blank}
        out = T.run(r.tool, blank)
        if not (out.error or r.key and all(v["key"] != r.key for v in out.values)):
            return r, blank
    return None


def tools(text: str) -> Iterator[Entry]:
    if (it := read(text)) is not None:
        r, values = it
        yield Entry(SOLVE, r.title, "Resolver lo que has escrito · Calculadoras", "tell:tool|" + json.dumps([f"calculator:{r.tool}", r.tool, json.dumps(values, ensure_ascii=False)], ensure_ascii=False), "enunciado")


__all__ = ["read", "tools"]
