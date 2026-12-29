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
from decimal import Decimal

from academic_core.application import circuit_tools as T
from academic_core.application.palette import SOLVE, Entry
from academic_core.domain.circuits.circuits.calc_ac import color_de_banda

_UNITS = {"V": r"mv|kv|v|voltios?|milivoltios?", "A": r"[mµμu]a|(?-i:A)|amperios?|miliamperios?|microamperios?", "Ω": r"[kKmM]?(?:Ω|Ω|ohmios?|ohms?)|kiloohmios?|megaohmios?|k(?![\w])", "W": r"[mk]?w|vatios?|kilovatios?",
          "F": r"[fpnµμum]f|(?-i:F)|faradios?|microfaradios?|nanofaradios?|picofaradios?|femtofaradios?", "H": r"[nµμum]h(?!z)|(?-i:H)|henrios?|milihenrios?|microhenrios?", "Hz": r"[kmg]?hz|hercios?|kilohercios?|megahercios?|gigahercios?", "s": r"[mµμun]?s|segundos?|milisegundos?|microsegundos?",
          "%": r"%|por ciento", "dB": r"dbm?", "bits": r"bits?", "Kmos": r"[mµμu]?a/v[²2]", "mm2": r"mm[²2]", "m": r"(?-i:m)(?![\w²2])|metros?"}
_WORDS = {"voltio": "V", "milivoltio": "mV", "amperio": "A", "miliamperio": "mA", "microamperio": "uA", "ohmio": "ohm", "ohm": "ohm", "kiloohmio": "kohm", "megaohmio": "Mohm", "vatio": "W", "kilovatio": "kW", "faradio": "F", "microfaradio": "uF",
          "nanofaradio": "nF", "picofaradio": "pF", "henrio": "H", "milihenrio": "mH", "microhenrio": "uH", "hercio": "Hz", "kilohercio": "kHz", "megahercio": "MHz", "segundo": "s", "milisegundo": "ms", "microsegundo": "us", "metro": "m"}
_ALL = "|".join(f"(?P<{name}>{how})" for name, how in zip(("Kmos", "mm2", "V", "A", "R", "W", "F", "H", "Hz", "s", "pc", "dB", "bits", "m"), (_UNITS["Kmos"], _UNITS["mm2"], _UNITS["V"], _UNITS["A"], _UNITS["Ω"], _UNITS["W"], _UNITS["F"], _UNITS["H"], _UNITS["Hz"], _UNITS["s"], _UNITS["%"], _UNITS["dB"], _UNITS["bits"], _UNITS["m"]), strict=True))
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
        value = m["n"].replace(",", ".").replace("−", "-")
        out.append(_Amount(f"{Decimal(value) / 100:f}" if kind == "%" else f"{value} {_unit(written)}" if written and kind not in ("bits", "dB") else value, kind, near))
    return out


_RECIPES = (
    _Recipe("led-serie", "La resistencia de un LED", r"\bled\b", r"resistencia", (("vf", "V", r"caida[^#]*#||#[^#]*(?:en el led|de caida)||\bvf[^#]*#||\bled[^#]*#"), ("i_f", "A", ""), ("vs", "V", "")), "R", {"serie": "E24"}, never=r"\bdos\b|\btres\b|\d leds|en serie con otro|\bleds\b|paralelo"),
    _Recipe("zener", "Un regulador con zéner", r"\bzener\b", r"corriente|intensidad|potencia|regula", (("vz", "V", r"zener[^#]*#|\bvz[^#]*#"), ("rl", "Ω", r"carga[^#]*#|\brl[^#]*#"), ("rs", "Ω", ""), ("vi", "V", "")), "Iz", optional=("rl",),
            never=r"minim|maxim|rango|vari|\bdos\b|tolerancia|corriente (?:pasa |circula )?(?:por|de|en) la (?:resistencia|carga).*carga|carga.*corriente (?:pasa |circula )?(?:por|de|en) la (?:resistencia|carga)"),
    _Recipe("bjt-polarizacion", "Un transistor con resistencia de base: su punto de trabajo", r"\btransistor\b|\bbjt\b|\bnpn\b", r"corriente|punto|region|\bic\b|\bvce\b|tension|satur|activa",
            (("beta", "", r"(?:β|beta|hfe|ganancia)[^#]*#"), ("rb", "Ω", r"\brb\b[^#]*#|\bbase[^#]*#|#[^#]{0,12}\bbase"), ("rc", "Ω", r"\brc\b[^#]*#|colector[^#]*#|#[^#]{0,16}colector"), ("vcc", "V", r"\bvcc\b[^#]*#|alimenta[^#]*#|bateria[^#]*#|fuente[^#]*#")), "IC", {"topologia": "base_fija"},
            never=r"\bvbb\b|\bre\b|emisor (?:de|con)|\bpnp\b|divisor|darlington|alterna|ganancia (?:de tension|en tension)|\br1\b|\br2\b"),
    _Recipe("bjt-polarizacion", "Un transistor con una fuente para la base: su punto de trabajo", r"\btransistor\b|\bbjt\b|\bnpn\b", r"corriente|punto|region|\bic\b|\bvce\b|tension|satur|activa",
            (("vbb", "V", r"\bvbb\b[^#]*#"), ("beta", "", r"(?:β|beta|hfe|ganancia)[^#]*#"), ("rb", "Ω", r"\brb\b[^#]*#|\bbase[^#]*#|#[^#]{0,12}\bbase"), ("rc", "Ω", r"\brc\b[^#]*#|colector[^#]*#|#[^#]{0,16}colector"), ("vcc", "V", r"\bvcc\b[^#]*#")), "IC", {"topologia": "base_fija"},
            never=r"\bre\b|emisor (?:de|con)|\bpnp\b|divisor|darlington|alterna|ganancia (?:de tension|en tension)|\br1\b|\br2\b"),
    _Recipe("trafo", "Un transformador ideal con su carga", r"\btransformador\b", r"primario|secundario|corriente|intensidad|impedancia|potencia|tension", (("rl", "Ω", ""),), "I1", never=r"rendimiento|perdid|\breal\b|trifasic|rectific|cortocircuit"),
    _Recipe("wheatstone", "La resistencia que equilibra un puente", r"\bwheatstone\b|\bpuente\b", r"equilibr", (("r1", "Ω", r"\br_?1\b[^#]*#"), ("r2", "Ω", r"\br_?2\b[^#]*#"), ("r3", "Ω", r"\br_?3\b[^#]*#")), "R4_equilibrio", never=r"galga|diodo|rectific|\bmaxwell\b"),
    _Recipe("opamp", "La ganancia de un amplificador inversor", r"\binversor\b", r"ganancia", (("rf", "Ω", r"\br_?f\b[^#]*#||realiment[^#]*#||\br_?2\b[^#]*#"), ("r1", "Ω", "")), "Av", {"tipo": "inversor", "v1": "1 V"}, never=r"no inversor|\bcmos\b|\bonda|mos"),
    _Recipe("opamp", "La ganancia de un amplificador no inversor", r"\bno inversor\b", r"ganancia", (("rf", "Ω", r"\br_?f\b[^#]*#||realiment[^#]*#||\br_?2\b[^#]*#"), ("r1", "Ω", "")), "Av", {"tipo": "no-inversor", "v1": "1 V"}),
    _Recipe("potencia-ac", "Mejorar el factor de potencia con un condensador", r"factor de potencia|\bfp\b|cos ?(?:φ|fi|phi)", r"condensador|capacidad|corregir|mejorar", (("fp", "", r"\b(?:de|desde) #|\b(?:es|tiene|con) [^#]*#"), ("fp_obj", "", ""), ("vrms", "V", ""), ("f", "Hz", ""), ("p", "W", "")), "C", never=r"trifasic|triangulo|estrella"),
    _Recipe("potencia-ac", "Potencia y corriente con factor de potencia", r"factor de potencia|\bfp\b|cos ?(?:φ|fi|phi)", r"corriente|intensidad|potencia|reactiva|aparente", (("fp", "", r"factor de potencia[^#]*#|\bfp\b[^#]*#|cos[^#]*#"), ("vrms", "V", ""), ("irms", "A", ""), ("p", "W", "")), "P", optional=("irms", "p"),
            never=r"trifasic|triangulo|estrella|corregir|mejorar|rendimiento|aumentar|capacitiv|adelant"),
    _Recipe("ohm-potencia", "La corriente de cortocircuito", r"resistencia interna", r"corriente de cortocircuito|intensidad de cortocircuito|cortocircuit", (("r", "Ω", ""), ("v", "V", "")), "I"),
    _Recipe("filtro-rc", "La frecuencia de corte de un filtro", r"\bpaso ?-?(?:alto|bajo)s?\b", r"frecuencia de corte", (("r", "Ω", ""), ("c", "F", ""), ("l", "H", "")), "fc", optional=("c", "l"), never=r"\bdos\b|segundo orden|butter|operacional|activo|carga"),
    _Recipe("impedancia", "La reactancia a esa frecuencia", r"\breactancia\b|\bimpedancia\b", r"reactancia|impedancia", (("f", "Hz", ""),), "Z_mod", {"conexion": "serie"}, never=r"paralelo|corriente|tension|resistencia|\bserie\b"),
    _Recipe("adc", "La resolución de un convertidor", r"\badc\b|\bconvertidor\b|\bconversor\b|analogico|\bcad\b", r"resolucion|\blsb\b|escalon|cuantific", (("n", "bits", ""), ("vfs", "V", "")), "LSB", never=r"\bdac\b|\bcodigo\b|±|bipolar|de -"),
    _Recipe("adc", "El código digital de un ADC", r"\badc\b|\bconvertidor\b|\bconversor\b|analogico|\bcad\b", r"\bcodigo\b|palabra|salida digital|valor digital", (("n", "bits", ""), ("vin", "V", r"entrada[^#]*#||\bvin\b[^#]*#||aplic[^#]*#||mide[^#]*#||para #"), ("vfs", "V", "")), "codigo", never=r"\bdac\b|±|bipolar|de -"),
    _Recipe("adc", "El ruido de cuantificación de un convertidor", r"cuantific|\badc\b|\bconvertidor\b|\bconversor\b", r"\bsqnr\b|(?:relacion )?senal[ /-](?:a )?ruido", (("n", "bits", ""), ("vfs", "V", "")), "SQNR_dB", optional=("vfs",), never=r"sobremuestreo|\benob\b|\bsinad\b"),
    _Recipe("dac", "La salida de un convertidor digital-analógico", r"\bdac\b|\bcda\b|digital[ -]a?[ -]?analogic", r"salida|tension|cuanto|que da", (("n_bits", "bits", ""), ("vref", "V", ""), ("codigo", "", r"\b(?:codigo|entrada|palabra|dato|valor|numero)\b[^#]{0,14}#")), "", {"tipo": "r2r"}, never=r"resolucion|ponderad|error|toleranc"),
    _Recipe("schmitt", "Los umbrales de un disparador de Schmitt", r"\bschmitt\b", r"umbral|histeresis|tension", (("r1", "Ω", r"\br_?1\b[^#]*#"), ("r2", "Ω", r"\br_?2\b[^#]*#"), ("vsat", "V", "")), "Vth", never=r"\bref|\b555\b"),
    _Recipe("termica", "La temperatura de la unión", r"temperatura|termica", r"temperatura (?:de la|en la|alcanza)|a que temperatura", (("p", "W", ""), ("rth", "", r"#[^#]{0,2}(?:°|º)?c/w|#k/w"), ("ta", "", r"#[^#]{0,2}(?:°|º)c\b(?!/)")), "Tj", never=r"maxim|\bcaja\b|disipador"),
    _Recipe("divisor", "Un divisor de tensión", r"\bdivisor(?: de tension| resistivo)?\b", r"tension|salida|vout", (("rl", "Ω", r"\bcarga[^#]*#|\brl[^#]*#"), ("r1", "Ω", ""), ("r2", "Ω", ""), ("vin", "V", "")), "Vout", optional=("rl",), never=r"corriente|dise[nñ]|para (?:obtener|conseguir|que)|base|transistor|condensador|bobina|potencia"),
    _Recipe("delta-y", "De triángulo a estrella", r"\b(?:en|de|un|conectadas en) (?:triangulo|delta)\b.*\bestrella\b|\ba estrella\b.*\b(?:triangulo|delta)\b", r"estrella", (("r1", "Ω", ""), ("r2", "Ω", ""), ("r3", "Ω", "")), "Ra", {"sentido": "delta"}, never=r"\ben estrella\b.*\b(?:a|en) (?:triangulo|delta)\b|linea|fase|motor|\bv\b"),
    _Recipe("delta-y", "De estrella a triángulo", r"\b(?:en|de|una|conectadas en) (?:estrella)\b.*\b(?:triangulo|delta)\b|\ba (?:triangulo|delta)\b.*\bestrella\b", r"triangulo|delta", (("r1", "Ω", ""), ("r2", "Ω", ""), ("r3", "Ω", "")), "", {"sentido": "y"}, never=r"\ben (?:triangulo|delta)\b.*\b(?:a|en) estrella\b|\ba estrella\b|linea|fase|motor|\bv\b"),
    _Recipe("oscilador", "Un 555 astable: frecuencia y ciclo de trabajo", r"\b555\b.*\bastable|\bastable\b.*\b555\b", r"frecuencia|periodo|ciclo", (("r1", "Ω", r"\br(?:1|a)\b[^#]*#"), ("r2", "Ω", r"\br(?:2|b)\b[^#]*#"), ("c", "F", "")), "f", {"tipo": "555-astable"}, never=r"monoestable"),
    _Recipe("oscilador", "Un 555 monoestable: lo que dura el pulso", r"\b555\b.*\bmonoestable|\bmonoestable\b.*\b555\b", r"dura|tiempo|pulso|ancho", (("r1", "Ω", ""), ("c", "F", "")), "t", {"tipo": "555-monoestable"}, never=r"astable(?<!monoestable)|para que"),
    _Recipe("colores", "El código de colores", r"\b(?:resistencia|bandas|codigo)\b", r"(?:que |cual es (?:el|su) )?(?:valor|vale|colores)|cuantos ohmios", (), "valor_ohm", {"cifras": "4"}),
    _Recipe("regulador-lineal", "Lo que disipa un regulador lineal", r"\bregulador(?: lineal)?\b|\b78\d\d\b", r"disipa|rendimiento|potencia", (("vo", "V", r"salida[^#]*#||#[^#]{0,14}salida||\bda #||\ba #||regulador de #"), ("io", "A", ""), ("vin", "V", "")), "Pd", never=r"zener|conmutad|buck|°|temperatura"),
    _Recipe("trifasica", "Una carga trifásica equilibrada", r"\btrifasic", r"potencia", (("fp", "", r"factor de potencia[^#]*#|\bfp\b[^#]*#|cos[^#]*#"), ("vlinea", "V", r""), ("ilinea", "A", "")), "P", never=r"rectificador|fase de|tension de fase|corriente de fase|impedancia|motor de"),
    _Recipe("valor-eficaz", "El valor eficaz de una onda", r"\b(?:senoidal|sinusoidal|seno|senoide|cuadrada|triangular)\b.*\b(?:pico|amplitud|maxim)|\b(?:pico|amplitud|maxim)\w*\b.*\b(?:senoidal|sinusoidal|seno|senoide|cuadrada|triangular)\b", r"eficaz|\brms\b|valor medio", (("vp", "V", ""),), "Vrms", never=r"pico a pico|continua|rectific|offset|desplaz|ciclo de trabajo|pwm"),
    _Recipe("valor-eficaz", "La tensión media y eficaz de un PWM", r"\bpwm\b|ciclo de trabajo", r"\bmedi[ao]\b|eficaz|\brms\b", (("duty", "%", ""), ("vp", "V", "")), "Vmed", {"forma": "pwm"}, never=r"\bbuck\b|\bboost\b|convertidor|reductor|elevador|senoid|de -|±"),
    _Recipe("db", "Decibelios", r"\bdb\b|\bdbm\b|decibelio", r"\bdbm?\b|decibelio", (), ""),
    _Recipe("rc-tau", "La constante de tiempo", r"\brc\b|\brl\b|condensador|bobina|autoinduccion", r"constante de tiempo", (("r", "Ω", ""), ("c", "F", ""), ("l", "H", "")), "tau", optional=("c", "l"), never=r"paralelo|\bdos\b|se descarga"),
    _Recipe("serie-e", "El valor comercial más cercano", r"\b(?:valor (?:comercial|normalizado|estandar)|serie e ?\d+)\b", r"cercan|comercial|normalizado|proxim", (("valor", "Ω", ""),), "nominal"),
    _Recipe("rectificador", "Un rectificador con condensador", r"\brectificador\b", r"rizado|tension|continua", (("vrms", "V", ""), ("f", "Hz", ""), ("c", "F", ""), ("i", "A", "")), "rizado", never=r"zener|bobina|trifasic|tiristor|de pico|sin condensador|precision"),
    _Recipe("resonancia", "La frecuencia de resonancia", r"\bresonancia\b", r"resonancia|factor de calidad|ancho de banda", (("r", "Ω", ""), ("l", "H", ""), ("c", "F", "")), "f0", optional=("r",), never=r"corriente|tension|a \d+ ?hz"),
    _Recipe("thevenin-carga", "La carga que recibe más potencia", r"\bmaxima potencia\b|\bpotencia maxima\b|\bmaxima transferencia\b", r"carga|resistencia|potencia", (("rth", "Ω", ""), ("vth", "V", "")), "Pmax", never=r"en paralelo|alterna|\bhz\b|\bdos\b|\by otra\b|disipa|soporta"),
    _Recipe("dcdc", "Un convertidor DC-DC: ciclo de trabajo y rizados", r"\b(?:buck[ -]?boost|buck|boost|reductor|elevador)\b", r"ciclo de trabajo|\bduty\b|rizado|corriente|tension|salida|modo",
            (("vo", "V", r"salida[^#]*#||#[^#]{0,14}salida||\ba #||\bvo\b[^#]*#"), ("vg", "V", ""), ("f", "Hz", ""), ("l", "H", ""), ("c", "F", ""), ("r", "Ω", "")), "D", never=r"aislad|flyback|forward|cuk|sepic|compensador"),
    _Recipe("dcdc", "Ciclo de trabajo de un convertidor buck o boost", r"\b(?:buck[ -]?boost|buck|boost|reductor|elevador)\b", r"ciclo de trabajo|\bduty\b",
            (("vo", "V", r"salida[^#]*#||#[^#]{0,14}salida||\ba #||\bvo\b[^#]*#"), ("vg", "V", "")), "D",
            {"f": "100 kHz", "l": "100 uH", "c": "100 uF", "r": "10 ohm"}, never=r"aislad|flyback|forward|cuk|sepic|compensador|rizado"),
    _Recipe("mos-q", "Punto de trabajo de un MOSFET con divisor de puerta", r"\bmosfet\b|\bnmos\b", r"corriente|\bid\b|punto|region|\bvds\b|satur",
            (("k", "Kmos", ""), ("vth", "V", r"\bv_?th\b[^#]*#||\bv_?t\b[^#]*#||umbral[^#]*#"), ("vcc", "V", r"\bv_?(?:cc|dd)\b[^#]*#||alimenta[^#]*#||"),
             ("r1", "Ω", r"\br_?1\b[^#]*#"), ("r2", "Ω", r"\br_?2\b[^#]*#"), ("rd", "Ω", r"\br_?d\b[^#]*#||drenador[^#]*#||")), "ID", never=r"\brs\b|fuente|pmos|pequena senal"),
    _Recipe("rebotes", "Coeficiente de reflexión en una línea de transmisión", r"\b(?:coeficiente de reflexion|reflexion|linea de transmision)\b", r"reflexion|\bgamma\b",
            (("z0", "Ω", r"\bz_?0\b[^#]*#||caracteristic[^#]*#||linea[^#]*#"), ("rl", "Ω", r"\br_?l\b[^#]*#||\bz_?l\b[^#]*#||carga[^#]*#||")), "Gamma_L",
            {"vg": "1 V", "t_ida": "1 ns", "carga": "R"}, never=r"stub|smith|complej|j\d|doble"),
    _Recipe("caida-cable", "Caída de tensión en un cable", r"\bcable\b|\bconductor\b|\blinea\b", r"caida de tension|caida|tension en la carga",
            (("longitud", "m", ""), ("seccion", "mm2", ""), ("corriente", "A", ""), ("tension", "V", "")), "dU",
            optional=("tension",), never=r"impedancia|caracteristic|reflexion|stub|coaxial"),
    _Recipe("orden-filtro", "El orden Butterworth mínimo", r"\bbutterworth\b", r"\borden\b",
            (("ap", "dB", r"\bap\b[^#]*#||paso[^#]*#||rizado[^#]*#||"), ("as_", "dB", ""), ("fp", "Hz", r"\bfp\b[^#]*#||paso[^#]*#||corte[^#]*#||"), ("fs", "Hz", "")), "N", never=r"chebyshev|eliptic|bessel|digital|fir"),
    _Recipe("sallen-key", "Un filtro activo Sallen-Key paso bajo", r"\bsallen[ -]?key\b", r"resistencia|valor|dise[nñ]|calcul|ganancia",
            (("fc", "Hz", ""), ("c", "F", ""), ("q", "", r"\bq\b[^#]*#|calidad[^#]*#")), "R", never=r"paso alto|pasabanda|banda|relacion"),
    _Recipe("inversor-energia", "Potencia dinámica de un inversor CMOS", r"\binversor\b.*\bcmos\b|\bcmos\b.*\binversor\b|\bpuerta cmos\b", r"potencia|energia|disipa|consum",
            (("cl", "F", ""), ("vdd", "V", ""), ("f", "Hz", "")), "P", never=r"estatica|fuga|cortocircuito|retardo"),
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
    if r.tool == "db":
        if len(given) != 1 or re.search(r"\batenua|\bsuma|sonid|sonor|ruido|\bdistancia", said):
            return None
        one, mode = given[0], "dbm" if re.search(r"\bdbm\b", said) else "amplitud" if re.search(r"\b(?:tension|voltaje|amplitud)", said) else "potencia" if "potencia" in said else ""
        if one.kind == "dB":
            return {"modo": mode, "valor": one.value, "direccion": "de_db"} if mode and re.search(r"\bm?w\b|vatio|ganancia|cuant[ao]s? veces|relacion|razon|potencia", said) else None
        if mode == "dbm":
            return {"modo": mode, "valor": one.value, "direccion": "a_db"} if one.kind == "W" else None
        return {"modo": mode, "valor": one.value, "direccion": "a_db"} if mode and not one.kind else None
    if r.tool == "trafo":
        volts, bare = [a for a in given if a.kind == "V"], [a for a in given if not a.kind]
        placed = _placed(r, [a for a in given if a.kind not in ("V", "")])
        if placed and len(volts) == 2 and not bare and not re.search(r"\d ?v(?:oltios)? (?:en el |del )?secundario.*\d ?v(?:oltios)? (?:en el |del )?primario", said):
            return placed | {"n": f"{volts[0].value.split()[0]}/{volts[1].value.split()[0]}", "v1": volts[0].value} if all(v.value.endswith((" V", " v")) for v in volts) else None
        if placed and len(volts) == 1 and len(bare) == 2 and "espiras" in said and re.search(r"primario", bare[0].near + said[:said.find("secundario") if "secundario" in said else 0]):
            return placed | {"n": f"{bare[0].value}/{bare[1].value}", "v1": volts[0].value}
        return None
    if r.tool == "filtro-rc":
        placed, kind = _placed(r, given), [k for k in ("alto", "bajo") if re.search(rf"\bpaso ?-?{k}", said)]
        return placed | {"tipo": {"alto": "pa", "bajo": "pb"}[kind[0]] + ("-rc" if "c" in placed else "-rl")} if placed and len(kind) == 1 and ("c" in placed) != ("l" in placed) else None
    if r.tool == "impedancia":
        one = [a for a in given if a.kind in ("H", "F")]
        placed = _placed(r, [a for a in given if a not in one])
        return placed | {"elementos": f"{'L' if one[0].kind == 'H' else 'C'}={one[0].value}"} if placed and len(one) == 1 else None
    if r.tool == "schmitt":
        placed = _placed(r, given)
        return placed | {"tipo": "no_inversor" if "no inversor" in said else "inversor"} if placed and "inversor" in said else None
    if r.tool == "delta-y" and len(given) == 1 and re.search(r"\btres (?:resistencias|resistores)(?: iguales)?\b", said):
        return _placed(r, given * 3)
    if r.tool == "serie-e":
        m = re.search(r"\be ?(6|12|24|48|96|192)\b", said)
        placed = _placed(r, [a for a in given if a.kind])
        return placed | {"serie": f"E{m[1]}"} if m and placed else None
    if r.tool == "resonancia":
        placed = _placed(r, given)
        kind = [k for k in ("serie", "paralelo") if re.search(rf"\b{k}\b", said)]
        return placed | {"topo": kind[0] if kind else "serie"} if placed and (len(kind) == 1 or not kind and "r" not in placed) else None      # sin R no importa: f0 es la misma
    if r.tool == "valor-eficaz" and "forma" not in r.fixed:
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
    if r.tool == "caida-cable":
        placed = _placed(r, given)
        if placed is None:
            return None
        if "aluminio" in said:
            placed["material"] = "aluminio"
        if "trifasic" in said:
            placed["sistema"] = "trifasica"
        placed.setdefault("tension", "400 V" if "trifasic" in said else "230 V")
        return placed
    if r.tool == "rebotes":
        placed = _placed(r, given)
        return placed | {"rg": placed["z0"]} if placed else None
    if r.tool == "mos-q":
        placed = _placed(r, given)
        if placed and "k" in placed:
            k_raw = placed["k"].replace("²", "2")
            m = re.match(r"([-0-9.]+)\s*([mµμu]?)a/v2", k_raw, re.I)
            if m:
                val = Decimal(m[1])
                scale = {"": Decimal(1), "m": Decimal("1e-3"), "u": Decimal("1e-6"), "µ": Decimal("1e-6"), "μ": Decimal("1e-6")}[m[2].lower()]
                placed["k"] = f"{val * scale:f}"
        return placed
    if r.tool == "dcdc":
        placed = _placed(r, given)
        topo = "buckboost" if re.search(r"\bbuck[ -]?boost\b", said) else "boost" if re.search(r"\b(?:boost|elevador)\b", said) else "buck"
        return placed | {"topologia": topo} if placed else None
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
