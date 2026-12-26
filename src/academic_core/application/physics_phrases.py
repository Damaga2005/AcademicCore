# SPDX-License-Identifier: MIT
"""Problemas de Física que se resuelven con las fórmulas de un tema: del enunciado a los datos y a lo que se pide.

Cada regla dice con qué palabras se reconoce el tema y con qué palabras se dice cada letra. Solo se propone si **lo que se pregunta sale
con los datos del enunciado**: no se rellena nada con ejemplos, y si sobra una cantidad que no se sabe dónde va, tampoco se propone.
Las constantes que el enunciado calla (g en la Tierra, el agua, la masa del electrón) se dicen en la lectura.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field, replace

from academic_core.application import physics_desk as P
from academic_core.application import physics_detect as D
from academic_core.application.physics_phrases_bodies import bodies
from academic_core.application.physics_phrases_given_wave import given_wave
from academic_core.application.physics_phrases_places import charges, wave
from academic_core.application.physics_phrases_exam_problems import grown, levels
from academic_core.application.physics_phrases_nuclei import nucleus
from academic_core.application.physics_phrases_topics import RULES, SAID
from academic_core.application.physics_phrases_vectors import moving_charge
from academic_core.application.physics_terms import BY_TOPIC
from academic_core.domain.circuits.physics.contrato import ValidationError
from academic_core.domain.circuits.physics.despeje_de_formulas import despejar_formulas
from academic_core.domain.circuits.physics.formulas_por_tema import CONSTANTES, Letra, temas
from academic_core.domain.circuits.physics.unidades import convertir
from academic_core.domain.circuits.mathlab.trace import Trace

#: una cantidad se cambia por esta marca para buscar las palabras de alrededor
_MARK = "#"
_UMA = 1.66053906660e-27
#: unidades que el motor no convierte
_UNITS = {("uma", "kg"): _UMA, ("u", "kg"): _UMA, ("espiras", ""): 1.0, ("vueltas", ""): 1.0, ("J/g°C", "J/(kg·K)"): 1000.0, ("J/kg°C", "J/(kg·K)"): 1.0, ("J/(kg·°C)", "J/(kg·K)"): 1.0, ("J/(g·°C)", "J/(kg·K)"): 1000.0, ("cal/g°C", "J/(kg·K)"): 4184.0,
          ("J/g", "J/kg"): 1000.0, ("kJ/kg", "J/kg"): 1000.0, ("cal/g", "J/kg"): 4184.0, ("g/mol", "kg/mol"): 1e-3, ("1/°C", "1/K"): 1.0, ("°C⁻¹", "1/K"): 1.0, ("K⁻¹", "1/K"): 1.0, ("rpm", "Hz"): 1 / 60, ("vueltas/min", "Hz"): 1 / 60, ("vueltas/s", "Hz"): 1.0,
          ("uma", "g/mol"): 1.0, ("u", "g/mol"): 1.0, ("Bq", ""): 1.0, ("g", ""): 1.0, ("mg", ""): 1.0, ("kg", ""): 1.0, ("N·s", "N·s"): 1.0, ("N s", "N·s"): 1.0, ("Bq", "Bq/m³"): 1.0, ("Bq/kg", "Bq/kg"): 1.0, ("kBq/kg", "Bq/kg"): 1e3, ("MBq/kg", "Bq/kg"): 1e6, ("Ω·m", "Ω·m"): 1.0, ("Ω·mm²/m", "Ω·m"): 1e-6}


#: la masa o el radio de un astro con nombre
_BODY = r"\b(?:masa|radio) (?:de(?:l| la)?) (?:tierra|luna|sol|marte|jupiter|venus|saturno|mercurio|urano|neptuno)\b.{0,14}#"
#: con esto en el enunciado, un dato sin usar cambiaría la respuesta
_SPOILS = r"(?<!sin )\brozamiento(?! desprec)|\bfriccion|\bviento|(?<!despreciando la )(?<!desprecia la )resistencia del aire(?! desprec)|\bfuerza (?:de @|constante|externa|media|horizontal)|\bempuj"
_DATA = re.compile(r"\bDatos?\s*:\s*(.*)$", re.S)
_LOW = str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")
_KNOWN = (("G", "G"), ("K", "K"), ("k", "K"), ("c", "c"), ("h", "hp"), ("e", "qe"), ("qe", "qe"), ("I0", "I0"), ("NA", "NA"), ("R", "Rg"), ("μ0", "mu0"), ("ε0", "eps0"), ("me", "me"))
_MORE = re.compile(r"\s*(?:(u|uma|umas)\b|(?:1/|/)?\s*(?:1\s*/\s*)?(s|día|días|h|año|años|min)(?:⁻¹|\^-1)?\b|(?:vueltas|revoluciones) (?:por|cada|al) (?:minuto|segundo)|(fotones)(?: (?:por|cada|al) segundo| s⁻¹|/s))")
_LONG = {"s": 1.0, "min": 60.0, "h": 3600.0, "dia": 86400.0, "dias": 86400.0, "ano": 31557600.0, "anos": 31557600.0}


_ORDER = r"\b(?:calcul|hall|determin|obteng|(?<!para )obtener|encuentre\b|averigu|dime|cuant[oa]s? |estim)"


@dataclass(frozen=True)
class Rule:
    topic: str
    said: str                                               # cómo se reconoce el tema
    cues: dict[str, str] = field(default_factory=dict, hash=False)      # letra → lo que se dice junto a su cantidad («#»)
    asks: dict[str, str] = field(default_factory=dict, hash=False)      # letra → cómo se pregunta
    given: tuple[tuple[str, str, float, str], ...] = ()     # (palabras, letra, valor, cómo se dice)
    never: str = ""
    defines: dict[str, str] = field(default_factory=dict, hash=False)   # letra → la cantidad que es ella por definición, aunque también se pida
    told: tuple[str, ...] = ()                              # letras que no se suponen nunca: solo con sus palabras al lado
    apart: str = ""                                         # cantidades que se dicen así no son de este tema
    order: tuple[str, str] | None = None                    # dos letras que por su nombre van de menor a mayor («el pequeño» y «el grande»)
    turns: tuple[tuple[str, str], ...] = ()                 # (palabras, letra): dicho así, esa cantidad va en contra y es negativa


def _value(a: D.Amount, v: Letra, topic: str) -> float | None:
    if a.unit == "%" and v.signo != "1":
        return None
    if a.unit in ("Bq", "g", "mg", "kg") and v.unidad == "" and (topic != "radiactividad" or v.signo == "1"):      # solo allí «cuánto queda» puede ir en gramos
        return None
    if a.unit == "°" and v.unidad == "":                    # un ángulo no es un coeficiente
        return None
    if a.unit == "c":                                       # «0,8c» es la velocidad en partes de c, y donde no la hay, en m/s
        return a.value if v.letra == "b" else a.value * 299792458.0 if v.unidad == "m/s" and topic != "relatividad" else None
    if a.unit == "rpm" and v.unidad == "rad/s" and topic == "rueda_que_acelera":      # aquí las dos velocidades son del mismo giro
        return convertir(a.value, "rpm", "rad/s")
    if topic in ("giro_que_se_cierra", "rueda_que_acelera") and v.unidad == "rad/s" and a.unit in ("Hz", "rpm", "rev/s"):      # vueltas de algo que gira, no una oscilación
        return a.value * (math.pi / 30 if a.unit == "rpm" else 2 * math.pi)
    if (a.unit.endswith("Hz") or a.unit == "rpm") and v.unidad == "rad/s" or a.unit == "rad/s" and v.unidad == "Hz":      # misma dimensión, pero no es lo mismo
        return None
    if (a.unit, v.unidad) in _UNITS:
        return a.value * _UNITS[a.unit, v.unidad]
    if v.unidad == "°C" and a.unit in ("°C", "K", "°F"):
        return convertir(a.value, a.unit, "°C") if a.unit != "°C" else a.value
    return D._fits(a, v.unidad, "beta" if v.clave == "beta" else v.clave)


def _amounts(text: str) -> list[D.Amount]:
    """Las cantidades, también con las unidades que el motor no convierte («0,02 u», «0,1 1/día»)."""
    out: list[D.Amount] = []
    at = 0
    for a in D.amounts(text):
        if (k := text.find(a.text, at)) < 0:                # el 1 de «1/día», ya leído
            continue
        at = k + len(a.text)
        if not a.unit and (m := _MORE.match(text, at)):
            if m[3]:
                a, at = replace(a, unit="1/s", text=text[k:m.end()]), m.end()
            elif not m[2] and not m[1]:                       # «6 vueltas por minuto»
                a, at = replace(a, unit="Hz", value=a.value / (60 if "minuto" in m[0] else 1), text=text[k:m.end()]), m.end()
            elif m[1]:
                a, at = replace(a, unit="uma", text=text[k:m.end()]), m.end()
            else:
                a, at = replace(a, unit="1/s", value=a.value / _LONG[D.fold(m[2])], text=text[k:m.end()]), m.end()
        if a.unit == "T" and (m := re.match(r"\s?·?\s?m(?:²|\^2)", text[at:])):          # un tesla por metro cuadrado es un weber
            a, at = replace(a, unit="Wb", text=text[k:at + m.end()]), at + m.end()
        if not a.unit and re.search(r"(?:[^\W\d]{3,}-|\b[A-Z][a-z]?-|_)$", text[:k]) and a.value == int(a.value):       # «Radón-222», «M_222»: es un nombre
            continue
        out.append(a)
    return _riders(text, _cubes(text, _areas(text, out)))


_RIDER_PAIR = re.compile(r"(?:persona|ciclista|nino|nina|chico|chica|conductor|pasajero)[^.,;]{0,30}?(?:y|en|con|sobre) (?:una?|su|la|el) (?:bicicleta|bici|moto|patinete|patin|carro|carrito|trineo|barca|bote)")


def _riders(text: str, found: list[D.Amount]) -> list[D.Amount]:
    """«Una persona de 60 kg en una bicicleta de 15 kg»: dos masas que se mueven juntas suman una sola masa total."""
    said = D.fold(text)
    if not _RIDER_PAIR.search(said) or re.search(r"choca|choque|empuja|separa|baja de|salta", said):
        return found
    masses = [(i, a, m) for i, a in enumerate(found) if a.unit and (m := convertir(a.value, a.unit, "kg")) is not None]
    if len(masses) != 2:
        return found
    (i1, a1, m1), (i2, a2, m2) = masses
    if i2 != i1 + 1:
        return found
    k1 = text.find(a1.text)
    k2 = text.find(a2.text, k1 + len(a1.text)) if k1 >= 0 else -1
    if k1 < 0 or k2 < 0:
        return found
    total = m1 + m2
    merged = replace(a1, value=total, unit="kg", text=text[k1:k2 + len(a2.text)])
    return [*found[:i1], merged, *found[i2 + 1:]]


_CUBE = re.compile(r"\bcubo\b(?: (?:macizo|solido|homogeneo))?(?: (?:de|con) [a-zñ]+)?,? (?:de|que tiene|con|tiene|mide) $")


def _cubes(text: str, found: list[D.Amount]) -> list[D.Amount]:
    """«Un cubo de hierro de 10 cm de lado», si se habla de su densidad o de su masa, tiene 1000 cm³."""
    said = D.fold(text)
    if "densidad" not in said:
        return found
    for i, a in enumerate(found):
        k = text.find(a.text)
        if text.count(a.text) == 1 and a.unit and (size := convertir(a.value, a.unit, "m")) and _CUBE.search(said[:k]) and (tail := re.match(r"\s*de (?:lado|arista)\b", said[k + len(a.text):])):
            return [*found[:i], replace(a, text=text[k:k + len(a.text) + tail.end()], unit="m³", value=size ** 3), *found[i + 1:]]
    return found


def _areas(text: str, found: list[D.Amount]) -> list[D.Amount]:
    """El lado de un cuadrado y los dos de un rectángulo son una superficie: «una espira cuadrada de 10 cm de lado» no tiene un radio de 10 cm."""
    said = D.fold(text)
    if not re.search(r"\b(?:cuadrad[ao]s?|rectangular(?:es)?)\b", said):
        return found
    out: list[D.Amount] = []
    at = 0
    for a in found:
        k = text.index(a.text, at)
        end = k + len(a.text)
        size = convertir(a.value, a.unit, "m") if a.unit else None
        last = out[-1] if out else None
        if last is not None and size and last.unit not in ("", "m²") and (long := convertir(last.value, last.unit, "m")) and re.fullmatch(r"\s*(?:x|×|por|y)\s*", said[at:k]) and re.search(r"rectangular", said[max(0, at - 90):at]):
            start = text.rindex(last.text, 0, at)
            out[-1] = replace(last, text=text[start:end], unit="m²", value=long * size)
        elif size and re.search(r"cuadrad", said[max(0, k - 90):k]) and (tail := re.match(r"\s*de (?:lado|arista)\b", said[end:])):
            a = replace(a, text=text[k:end + tail.end()], unit="m²", value=size * size)
            out.append(a)
            end = k + len(a.text)
        elif size and re.search(r"cuadrad[^.]{0,60}\blado,? (?:de |es (?:de )?|mide |l ?= ?|a ?= ?)?$", said[:k]):
            out.append(replace(a, unit="m²", value=size * size))
        else:
            out.append(a)
        at = end
    return out


def _marked(text: str, found: list[D.Amount], i: int) -> str:
    """La frase con esa cantidad cambiada por «#» y las demás por «@»."""
    out, at = [], 0
    for j, a in enumerate(found):
        k = text.index(a.text, at)
        out += [text[at:k], _MARK if j == i else "@"]
        at = k + len(a.text)
    whole = "".join(out) + text[at:]
    here = whole.index(_MARK)
    start = max((whole.rfind(c, 0, here) for c in ".?¿;"), default=-1) + 1
    ends = [k for c in ".?;" if (k := whole.find(c, here)) >= 0]
    return re.sub(r"\s+", " ", D.fold(whole[start:min(ends, default=len(whole))])).strip()


def _place(rule: Rule, text: str, found: list[D.Amount], asked: list[str], spare: list[str] | None = None, aside: list[str] | None = None) -> dict[str, tuple[int, float]] | None:
    """Cada cantidad en su letra; ``None`` si alguna no encaja o no está claro dónde va.

    Con ``spare``, las que no son de ninguna magnitud del tema se apuntan ahí en vez de echarlo todo atrás."""
    letters = temas()[rule.topic].letras
    out: dict[str, tuple[int, float]] = {}
    rest = []
    for i, a in enumerate(found):
        fits = {v.letra: x for v in letters if (x := _value(a, v, rule.topic)) is not None and (a.unit or v.unidad == "")}
        near = _marked(text, found, i)
        foreign = False
        if re.search(r"(?:diametro.{0,12}#|#.{0,6}de diametro)", near) and not any("iámetro" in v.nombre for v in letters) and (a.unit not in ("m/s", "km/h", "cm/s", "rad/s", "rpm", "Hz")):      # «70 cm de diámetro va a 5 m/s»
            fits = {v.letra: fits[v.letra] / 2 for v in letters if v.letra in fits and v.nombre.startswith("Radio")}
        if a.sign in ("x", "y", "z", "t") and a.sign not in fits or rule.apart and re.search(rule.apart, near):       # un punto o un instante de otro apartado
            fits, foreign = {}, True
        if re.search(_BODY, near):                          # «Masa de Júpiter» no es la del satélite del que se habla
            fits = {k: x for k, x in fits.items() if re.search(rule.cues.get(k, "$^"), near) and rule.cues[k] != _MARK and k not in out}
            foreign = not fits
        if not fits:
            if spare is None or a.unit == "°":             # un ángulo sin usar nunca es un dato de más
                return None
            spare.append(a.text)
            if foreign and aside is not None:
                aside.append(a.text)
            continue
        if one := next((k for k, how in rule.defines.items() if k in fits and k not in out and re.search(how, near)), None):
            out[one] = (i, fits[one])
            continue
        if any(k in out and out[k][1] == x and re.search(rule.cues.get(k, "$^"), near) for k, x in fits.items()):       # el mismo dato, dicho dos veces
            continue
        named = [k for k in fits if a.sign and D.fold(a.sign) in {D.fold(k), D.fold(k).replace("_", "")}]
        if a.sign in named:                                  # «t» es el tiempo y «T» el periodo
            named = [a.sign]
        elif len(a.sign) == 1 and any(k in asked for k in named):       # la «M» de una masa molar no es la «m» que se pide
            named = []
        if not named and "_" in a.sign and a.sign.split("_")[0] in ("M", "R"):          # «R_T»
            named = [k for k in fits if k == a.sign.split("_")[0] and k not in out]
        if all(k in out for k in named):                     # esa letra ya tiene su dato: que lo diga lo de al lado
            named = []
        said = [k for k in named or fits if k not in out and (named or k not in asked and rule.cues.get(k, _MARK) != _MARK and re.search(rule.cues[k], near))]
        if said and not re.search(r"hasta (?:los |las )?#", near) and (one := said[0][:-1] + "1") != said[0] and said[0].endswith("2") and one in fits and one not in out and one not in asked and rule.cues.get(one) == _MARK:
            said = [one]                                    # sin un estado inicial no hay final
        if not said:                                        # las que valen sin palabra al lado, solo si hay una
            said = [k for k in fits if k not in out and k not in asked and rule.cues.get(k) == _MARK]
            said = said if len(said) == 1 else []
        if said:
            out[said[0]] = (i, fits[said[0]])
        else:
            rest.append((i, fits))
    if [set(f) for _i, f in rest] == [{"M", "m"}] * 2 and rule.topic == "orbita":     # el que gira es el ligero
        heavy, light = sorted(rest, key=lambda r: -r[1]["M"])
        out |= {"M": (heavy[0], heavy[1]["M"]), "m": (light[0], light[1]["m"])}
        rest = []
    for i, fits in rest:
        free = [k for k in fits if k not in out and k not in asked and k not in rule.told]
        if len(twins := [k for k in free if k[-1] in "123" and k not in rule.cues]) == len([k for k in free if k not in rule.cues]) and twins and len({k[:-1] for k in twins}) == 1:
            out[twins[0]] = (i, fits[twins[0]])              # m₁ y m₂, en el orden en que se cuentan
            if len(twins) == 2 and re.search(rf"\b(?:dos|ambas|ambos|cada un[oa]|iguales)\b[^.:;]{{0,40}}{_MARK}", _marked(text, found, i)) and not any(k == twins[1] and re.search(p, D.fold(text)) for p, k, *_ in rule.given) and sum(twins[0] in f for _n, f in rest) == 1:
                out[twins[1]] = (i, fits[twins[1]])          # «dos masas de 1000 kg»
            continue
        plain = [k for k in free if k not in rule.cues]     # las que llevan palabras propias no se suponen
        choice = free if len(free) == 1 else plain
        if not free:                                        # solo cabe en algo que parecía preguntarse: «para que su periodo sea de 2 s»
            choice = [k for k in fits if k not in out]
            choice = [k for k in choice if k in rule.cues] if len(choice) > 1 else choice
        if len(choice) != 1:
            return None
        out[choice[0]] = (i, fits[choice[0]])
    return out


def _question(said: str) -> str:
    """Solo lo que se pregunta: «¿…?» o la frase que manda calcular, sin las condiciones («para que el alcance sea 200 m»)."""
    parts = re.findall(r"¿[^?]*", said) + [m[0] for m in re.finditer(_ORDER + r"[^.?¿;]*", said)]
    if listed := re.search(_ORDER + r"[^.?¿;:]*:(.*)$", said):               # «Determine: a) … b) …»: todo lo que sigue
        parts.append(re.split(r"\bdatos?\s*:", listed[1])[0])                 # sin los datos que van al final
    return re.sub(r"(?<!¿)\b(?:para que|sabiendo|si|cuando) .*?(?=[,;]| y (?:el|la|su|que|cual) |$)", "", " | ".join(parts)) if parts else said


def _asked(rule: Rule, text: str) -> list[str]:
    said = _question(re.sub(r"\s+", " ", D.fold(text)))
    last = re.split(r"[.?;:] ", said.rstrip(" .?"))[-1]              # «… Radio de la trayectoria», sin verbo ni artículo
    ways = [said, *([f"{w} {last}" for w in ("que", "el", "la")] if re.match(r"(?!el |la |los |las |que |cual |con |si )\w", last) else [])]
    return [k for k, how in rule.asks.items() if any(re.search(how, w) for w in ways)]


#: lo que se puede pedir junto a otra cosa: «el periodo y la velocidad»
_THINGS = (r"\by (?:(?:calcul|determin|hall|obteng)\w* )?(?:el valor de |cual es )?(?:el|la|los|las|su|sus|que) (?=(?:energia|periodo|frecuencia|velocidad|aceleracion|masa|radio|altura|potencia|trabajo|fuerza|tiempo|distancia|temperatura|"
           r"presion|intensidad|corriente|angulo|tamano|aumento|longitud|campo|potencial|flujo|carga|volumen|densidad|amplitud|indice|nivel|peso|posicion|resistencia|tension|espacio|constante|vida)\b(?!.{0,40}\d))")


def _unanswered(rule: Rule, text: str) -> bool:
    """¿Se pide, junto a lo que se entiende, algo de lo que esta regla no sabe nada? Contestar a medias sin decirlo engaña."""
    said = _question(re.sub(r"\s+", " ", D.fold(text)))
    if re.search(r"\benergias? \w+(?: \w+)? y (?:la )?(?:cinetica|potencial|mecanica)", said) and sum(bool(re.search(rule.asks[k], said)) for k in ("Ec", "Ep", "Em") if k in rule.asks) < 2:
        return True
    return any(not any(re.search(how, w) for how in rule.asks.values() for w in (said[m.start() + 2:], "que " + said[m.end():], "la " + said[m.end():])) for m in re.finditer(_THINGS, said))


def _without_constants(text: str) -> str:
    """El enunciado sin las constantes universales que un examen da al final («Dato: G = 6,67·10⁻¹¹ N m² kg⁻²»): las pone el motor."""
    def known(piece: str) -> bool:
        found = D.amounts(piece)
        if re.search(r"^[^=]*[µμ]₀\s*=\s*4\s*[·]?\s*π", piece):
            return True
        if len(found) == 1 and found[0].value == 1 and re.search(r"indice.*(?:aire|vacio)", D.fold(piece)):
            return True
        if len(found) == 1 and re.search(r"^masa del electron\b", D.fold(piece).strip()):
            return abs(found[0].value / CONSTANTES["me"][0] - 1) < 0.01
        name = found[0].sign.replace("_", "").translate(_LOW) if len(found) == 1 else ""
        return any(name == n and abs(found[0].value / CONSTANTES[k][0] - 1) < 0.01 for n, k in _KNOWN)

    m = _DATA.search(text)
    if not m:
        return text
    kept = [p.strip(" .") for p in m[1].split(";") if p.strip(" .") and not known(p)]
    return text[:m.start()].rstrip() + (" Datos: " + "; ".join(kept) if kept else "")


#: los temas en que algo baja como e^(−t/τ)
_FADING = ("campo_que_se_apaga", "carga_rc", "radiactividad", "actividad")


def _read(rule: Rule, text: str, loose: bool = False) -> D.Reading | None:
    said = re.sub(r"\s+", " ", D.fold(text))
    m = re.search(rule.said, said)
    if not m or rule.never and re.search(rule.never, said) or loose and re.search(_SPOILS, said if rule.topic != "empuje" else re.sub(r"\bempuje\b", "", said)):
        return None
    if re.search(r"\be ?\^ ?\(? ?[−-]", said) and rule.topic not in _FADING:
        return None                                         # algo se va apagando, y este tema lo tomaría como fijo
    topic = temas()[rule.topic]
    by_letter = {v.letra: v for v in topic.letras}
    found = [a for a in _amounts(text) if a.unit or not re.search(SAID, " ".join((*a.before[-2:], a.text)).lower())]
    asked = _asked(rule, text)
    spare: list[str] = []
    aside: list[str] = []                                   # de lo que sobra, lo que se sabe que es de otra cosa
    placed = _place(rule, text, found, asked, spare if loose else None, aside) if asked and not _unanswered(rule, text) else None
    if placed is None or len(spare) - len(aside) > len(placed):          # sobra más de lo que se entiende
        return None
    if rule.order and all(k in placed for k in rule.order) and placed[rule.order[0]][1] > placed[rule.order[1]][1]:
        a, b = rule.order
        placed[a], placed[b] = placed[b], placed[a]
    entry: dict[str, object] = {"tema": rule.topic, **{v.clave: None for v in topic.letras}}
    taken = []
    for k, (i, x) in sorted(placed.items(), key=lambda p: p[1][0]):
        against = False
        if x > 0 and any(k == turned and re.search(words, said) for words, turned in rule.turns):
            x, against = -x, True
        entry[by_letter[k].clave] = x
        said_as = ("−" if against and not re.match(r"[-−]", found[i].text) else "") + found[i].text
        half = by_letter[k].nombre.startswith("Radio") and abs(2 * x / (_value(found[i], by_letter[k], rule.topic) or x) - 1) < 1e-9
        taken.append(D.Taken(by_letter[k].clave, by_letter[k].nombre, f"la mitad de {found[i].text}" if half else said_as, x, True))
    for words, k, x, why in rule.given:
        if rule.topic == "orbita" and k == "M" and "T" in placed and placed.keys() & {"r", "h"}:
            continue                                        # con el periodo y la distancia ya está todo dicho: la masa supuesta chocaría con el redondeo de los datos
        if k not in placed and k not in asked and entry[by_letter[k].clave] is None and re.search(words, said):
            entry[by_letter[k].clave] = x
            taken.append(D.Taken(by_letter[k].clave, by_letter[k].nombre, why, x))
    asked = [k for k in asked if entry[by_letter[k].clave] is None]
    if not asked:
        return None
    entry["pide"] = ",".join(by_letter[k].clave for k in asked)
    try:
        got = despejar_formulas(entry, Trace(level="resumen"))["valores"]
    except ValidationError as x:
        if str(x).startswith(("MISSING_INPUT", "BAD_INPUT")):      # faltan datos, o se ha leído algo mal
            return None
        got = {by_letter[k].clave: 0.0 for k in asked}      # datos imposibles: que lo diga el motor al resolver
    if any(by_letter[k].clave not in got for k in asked):
        return None
    return D.Reading(BY_TOPIC, rule.topic, topic.titulo[:1].lower() + topic.titulo[1:], entry, tuple(taken), (), tuple(spare))


_LIST = re.compile(r"\(([^\s()\d]{1,4})\)\s*:\s*(\d[^\s;]*?)(?:,|;| y)\s+(\d\S*?)(?=[.;]?(?:\s|$))")


_NUM = r"\d+(?:[.,]\d+)?"
_SHARED = re.compile(rf"((?:de|con|miden|valen|son|entre)\s+)((?:{_NUM},\s+)*{_NUM})(\s+y\s+(?:de\s+)?{_NUM}\s?)([^\W\d_/·²³]+)(?![\w/·²³^])")


_PARTS = {"mitad": 2, "tercera parte": 3, "cuarta parte": 4, "quinta parte": 5, "sexta parte": 6}
_OF_EARTH = re.compile(rf"(gravedad[^.;?]{{0,60}}?)(?:(\d+)\s?/\s?(\d+)|la (mitad|(?:tercera|cuarta|quinta|sexta) parte)|({_NUM}) veces) (?:de )?(?:la (?:de la )?)?(?:gravedad )?(?:terrestre|(?:de la |en la )?(?:superficie de la )?[Tt]ierra)")


def _like_earth(m: re.Match) -> str:
    """«La gravedad es 1/6 de la terrestre»: su valor, con 9,8 m/s² en la Tierra."""
    part = float(m[2]) / float(m[3]) if m[2] and float(m[3]) else 1 / _PARTS[m[4]] if m[4] else float(m[5].replace(",", ".")) if m[5] else 0.0
    return m[1] + f"{9.8 * part:.6g}".replace(".", ",") + " m/s²" if part else m[0]


#: el hielo que se echa a 0 °C: eso ya va en la fórmula
_MELTING = re.compile(r"(\bhielo\b[^.°@]{0,30}?),? a 0 ?°C\b", re.IGNORECASE)
#: «0,6 g por metro» es 0,6 g/m
_PER_METRE = re.compile(rf"\b({_NUM} ?(?:g|kg|N|Ω|V)) por metro\b(?! cuadrado| cúbico| cubico)")
#: «medio litro», «media hora»: no «un punto medio»
_HALF = re.compile(r"\bmedi[oa] (litro|kilo|kilogramo|metro|kilómetro|kilometro|minuto|segundo|hora|día|tonelada|mol)\b", re.IGNORECASE)
#: «3 pisos de 3 m» son 9 m, y «50 personas de 70 kg», 3500 kg
_FLOORS = re.compile(rf"\b(\d+|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez) (pisos|plantas|escalones|pelda[nñ]os|personas|cajas|sacos|ladrillos|pasajeros)((?: [a-zñáéíóú]+)?) de ({_NUM}) (cm|m|kg|g|metros|kilos|gramos)\b(?: cada un[oa])?", re.IGNORECASE)
#: «contra otra igual»: la masa es la misma
_SAME_AGAIN = re.compile(r"\b((?:contra|con|a) otr[oa](?: (?:bola|pelota|coche|vagón|vagon|bloque|cuerpo|carrito))?) (?:igual|idéntic[oa]|identic[oa]|de la misma masa)\b", re.IGNORECASE)
_COUNT = {"dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10}


def _all_of_them(m: re.Match) -> str:
    high = D.fold(m[2]) in ("pisos", "plantas", "escalones", "peldanos")
    if high != (m[5] in ("cm", "m", "metros")):
        return m[0]
    many = _COUNT.get(m[1].lower()) or int(m[1])
    return f"{many * float(m[4].replace(',', '.')):.10g} {m[5]}".replace(".", ",") + (" de altura" if high else "")


_MILLIONS = re.compile(rf"\b({_NUM}) millones(?: de (años|kilómetros|km|m|metros|toneladas|voltios|julios|vatios|electronvoltios|eV|átomos|núcleos)\b)?")
#: «51 Pegasus b», «Kepler-186 f»: son nombres, no cantidades
_EXOPLANET = re.compile(r"\b(?:\d+ (?:Pegasi|Pegasus|Cancri|Eridani|Virginis|Ursae Majoris)|(?:Kepler|HD|GJ|Gliese|TRAPPIST|WASP|K2|TOI|HR|HIP|CoRoT)[- ]?\d+) ?[b-h]\b")
#: una fórmula que el enunciado recuerda, «E = −G m₁ m₂/(2a)»: el 2 no es un dato
_LITERAL = re.compile(r"\b[A-Za-z]\w{0,2}(?:_\w+)?\s?=\s?[−-]?\s?(?:[A-Za-zλμρω][₀₁₂′']?\s?[·*]?\s?)+/\s?\(\s?\d\s?[·*]?\s?[A-Za-z][₀₁₂²³]?\s?\)")
#: «B(t) = 0,3 e^(−t/2) T»: el 0,3 son teslas y el 2, segundos
_FADES = re.compile(rf"(?P<b>{_NUM}) ?(?:[·*] ?)?e ?\^ ?\(? ?[−-] ?(?:t ?/ ?(?P<tau>{_NUM})|(?P<k>{_NUM}) ?[·*]? ?t) ?\)? ?\(?(?P<u>[mµμ]?T)\b\)?")


def _fading(m: re.Match) -> str:
    rate = float((m["tau"] or m["k"]).replace(",", "."))
    return f"{m['b']} {m['u']} e^(−t/τ), τ = " + f"{rate if m['tau'] else 1 / rate:.10g}".replace(".", ",") + " s" if rate else m[0]


def _each_with_its_unit(m: re.Match) -> str:
    """«de 10, 20 y 30 Ω»: la unidad es de los tres."""
    if m[4] in ("a", "y", "e", "o", "u") or not (one := D.amounts(f"1 {m[4]}")) or not one[0].unit:
        return m[0]
    return m[1] + ", ".join(f"{x} {m[4]}" for x in re.split(r",\s+", m[2])) + m[3] + m[4]


#: «de 0 a 300 rpm»: el 0 también son rpm
_FROM_REST = re.compile(rf"(\bde 0)( (?:a|hasta) {_NUM} ?)(rpm|rad/s)\b")
#: «¿Potencia?», «¿Velocidad media?»
_BARE_ASK = re.compile(r"¿\s*((?:potencia|velocidad|fuerza|aceleraci[oó]n|distancia|tiempo|presi[oó]n|energ[ií]a|masa|altura|densidad|volumen|temperatura|corriente|intensidad)(?: (?:media|final|total|necesaria|consumida))?)(?=\s*\?)", re.IGNORECASE)
#: «para hacer hielo a 0 °C»: congelada está a 0, no es otro dato
_ICE_AT_ZERO = re.compile(r"(\b(?:en|hacer|obtener|tener) hielo) a 0 ?°C\b")
#: «2 h 30 min» es un solo tiempo
_HOURS_AND = re.compile(r"\b(\d{1,2}) ?h(?:oras?)?,? (?:y )?(\d{1,2}) ?min(?:utos?)?\b")
#: «5 x 4 x 3 m»: los tres en metros
_BOX = re.compile(rf"\b({_NUM}) ?[x×] ?({_NUM}) ?[x×] ?({_NUM}) ?m\b(?![²³/])")
#: «pasa de 0,2 Wb a 0 en 0,1 s»: el cero lleva la unidad del otro
_TO_ZERO = re.compile(rf"(\bde {_NUM} ?)([^\W\d_]{{1,3}}(?:/[hs])?)( (?:a|hasta)) 0(?= en\b|[,.](?!\d)|;|\?)")
#: «g = 9,8», sin unidad
_BARE_G = re.compile(r"((?<![\w.])g ?= ?(?:9[.,]8\d*|10))(?= y\b| e\b|,(?!\d)|;|\.(?!\d)|\)|\?|$)")


_MASS = re.compile(rf"(?<![\w,.·^])({_NUM}) ?(kg|g|mg|µg|μg)\b(?!/)")


def _masses_alike(text: str) -> str:
    """De una muestra que se desintegra importa cuánto queda respecto a cuánto había: «de 800 g a 0,1 kg», las dos en gramos."""
    if len({m[2] for m in _MASS.finditer(text)}) < 2 or not re.search(r"radiactiv|semivida|semidesintegracion|desintegr", D.fold(text)):
        return text
    grams = {"kg": 1000.0, "g": 1.0, "mg": 1e-3, "µg": 1e-6, "μg": 1e-6}
    return _MASS.sub(lambda m: f"{float(m[1].replace(',', '.')) * grams[m[2]]:.12f}".rstrip("0").rstrip(".").replace(".", ",") + " g", text) if all(re.fullmatch(r"\d+(?:[.,]\d+)?", m[1]) for m in _MASS.finditer(text)) else text


#: «inercia 4 kg·m². Al cerrarlos la inercia baja a 1,6»
_INERTIA_TOO = re.compile(r"(\binercia (?:baja|pasa|se reduce|disminuye|sube|aumenta) (?:a|hasta) \d+(?:[.,]\d+)?)(?!\s?(?:kg|[.,]?\d))", re.IGNORECASE)
#: «da 300 vueltas en 1 minuto», «tarda 5 s en dar 10 vueltas»: lo que gira cada segundo (si no va cada vez más deprisa o más despacio)
_TURNS_IN = re.compile(rf"\b(?:da|dan|dio|dando|hace|completa|realiza)\s+({_NUM})\s+(?:vueltas|revoluciones)(?: \w+)?\s+(?:en|cada)\s+({_NUM})\s?(s|segundos?|min|minutos?|h|horas?)\b", re.IGNORECASE)
_IN_TURNS = re.compile(rf"\btarda\s+({_NUM})\s?(s|segundos?|min|minutos?|h|horas?)\s+en\s+(?:dar|hacer|completar)\s+({_NUM})\s+(?:vueltas|revoluciones)(?: completas)?", re.IGNORECASE)
#: «hace 20 oscilaciones en 10 segundos», «tarda 10 s en hacer 20 oscilaciones», «vibra 20 veces en 10 s»
_SWINGS = re.compile(rf"(?:\b(?:hace|realiza|da|completa|efect[uú]a|haciendo|oscila|vibra)\s+(?P<n>{_NUM})\s+(?:oscilaciones|vibraciones|veces|balanceos)(?: completas)?\s+(?:en|cada)\s+(?P<t>{_NUM})\s?(?P<u>s|segundos?|min|minutos?)\b|\btarda\s+(?P<t2>{_NUM})\s?(?P<u2>s|segundos?|min|minutos?)\s+en\s+(?:dar|hacer|realizar|completar)\s+(?P<n2>{_NUM})\s+(?:oscilaciones|vibraciones|balanceos)(?: completas)?)", re.IGNORECASE)
_NOT_STEADY = r"aceler|fren|repos|para\b|deten|detien|arranca|espira|bobina|solenoide|toroid|cuerda|muelle|satelite|orbita|planeta"
#: «lanzo una piedra», «dejo caer», «hemos calentado»: lo mismo que «se lanza una piedra»
_SAID_BY_ME = tuple((re.compile(rf"\b(?:{me})\b", re.IGNORECASE), it) for me, it in (
    ("tiro de|tiramos de", "se tira de"), ("lanzo|lanzamos|he lanzado|tiro|tiramos|arrojo|arrojamos", "se lanza"), ("dejo caer|dejamos caer|suelto|soltamos", "se deja caer"), ("caliento|calentamos", "se calienta"), ("mezclo|mezclamos", "se mezcla"),
    ("echo|echamos|meto|metemos|vierto|vertemos", "se echa"), ("cuelgo|colgamos", "se cuelga"), ("conecto|conectamos", "se conecta"), ("empujo|empujamos", "se empuja"), ("estiro|estiramos", "se estira"), ("comprimo|comprimimos", "se comprime"),
    ("levanto|levantamos|subo|subimos", "se sube"), ("arrastro|arrastramos", "se arrastra"), ("disparo|disparamos", "se dispara"), ("sumerjo|sumergimos", "se sumerge"), ("ilumino|iluminamos", "se ilumina")))


def _swinging(m: re.Match, said: str) -> str:
    """Lo que oscila en ese tiempo, dicho con la magnitud que no se pregunta."""
    n, t, u = (float((m[k] or m[k + "2"]).replace(",", ".")) if k != "u" else m["u"] or m["u2"] for k in "ntu")
    if not n or not t:
        return m[0]
    period = t * (60 if u.lower().startswith("m") else 1) / n
    often, long = "frecuencia" in said, "periodo" in said
    how = f"una pulsación de {2 * math.pi / period:.12g} rad/s" if often and long and "pendulo" not in said else f"un periodo de {period:.12g} s" if often else f"una frecuencia de {1 / period:.12g} Hz"
    return f"oscila con {how}".replace(".", ",")


def _turning(turns: str, time: str, unit: str, asks_frequency: bool) -> str:
    each = float(turns.replace(",", ".")) / float(time.replace(",", ".")) / {"s": 1, "m": 60, "h": 3600}[unit[0].lower()]
    if asks_frequency:                                      # «da una vuelta en 0,5 s»: el dato no puede ser lo que se pregunta
        return f"da una vuelta en {1 / each:.12g} s".replace(".", ",")
    return f"gira a {each:.12g} vueltas por segundo".replace(".", ",")


#: «un suelo con μ = 0,3»: sin unidad y menor que 2, es el del rozamiento (la masa por metro y la permeabilidad llevan unidad)
_MU = re.compile(r"(?:(?<!coeficiente de rozamiento )(?<!rozamiento ))(?<![\w·*/])[\u03bc\u00b5](?:_?[cde]|ₖ|ₑ)?\s?=\s?([01](?:[.,]\d+)?)(?![\d.,]*\s?(?:[·*x×]|kg|g/|T|H|N|m\b|%|e-))")


#: «va y viene cada 3 s»: periodo de 3 s
_BACK_FORTH = re.compile(rf"\bva y viene cada\s+({_NUM})\s?(s|segundos?|min|minutos?)\b", re.IGNORECASE)
#: «72 latidos por minuto», «60 pulsaciones por minuto», «72 lpm», «72 bpm»
_BEATS = re.compile(rf"\b({_NUM})\s*(?:(?:latidos|pulsaciones)\s+(?:por|al|cada)\s+minuto|lpm|bpm)\b", re.IGNORECASE)
#: «sección cuadrada de lado 2 mm» → «sección 4 mm²»
_SQUARE_SECTION = re.compile(rf"\bsecci[oó]n cuadrada de(?: lado)?\s+({_NUM})\s?(mm|cm|m)\b(?![²³])", re.IGNORECASE)


def _square_area(m: re.Match) -> str:
    side = float(m[1].replace(",", "."))
    area = side * side
    return f"sección {area:.12g} {m[2]}²".replace(".", ",")


def _beats_to_freq(m: re.Match, said: str) -> str:
    bpm = float(m[1].replace(",", "."))
    if bpm <= 0:
        return m[0]
    if "frecuencia" in said:
        return f"un periodo de {60.0 / bpm:.12g} s".replace(".", ",")
    return f"una frecuencia de {bpm / 60.0:.12g} Hz".replace(".", ",")


def _back_and_forth(m: re.Match, said: str) -> str:
    t = float(m[1].replace(",", ".")) * (60.0 if m[2].lower().startswith("m") else 1.0)
    if t <= 0:
        return m[0]
    if "periodo" in said and "frecuencia" not in said:
        return f"oscila con una frecuencia de {1.0 / t:.12g} Hz".replace(".", ",")
    return f"oscila con un periodo de {t:.12g} s".replace(".", ",")


#: «pierde 3 m/s cada segundo»: 3 m/s²
_EACH_SECOND = re.compile(rf"\b({_NUM}) ?m/s (?:por|cada|en cada) segundo\b")


def _listed(text: str) -> str:
    """Una tabla en una línea, «Tiempo (h): 4, 16», con la unidad en cada número: «Tiempo: 4 h y 16 h»."""
    text = re.sub(r"\b([A-Za-z])_\d{2,}[-\w]*(?=\s*=)", r"\1", text)                      # «M_222-Rn = 222 u»: el primer 222 es del nombre
    text = grown(_FADES.sub(_fading, text))
    text = _OF_EARTH.sub(_like_earth, text)
    text = _EACH_SECOND.sub(r"\1 m/s²", text)
    text = _SQUARE_SECTION.sub(_square_area, text)
    said_now = D.fold(text)
    text = _BACK_FORTH.sub(lambda m: _back_and_forth(m, said_now), text)
    text = _BEATS.sub(lambda m: _beats_to_freq(m, said_now), text)
    text = _MILLIONS.sub(lambda m: f"{m[1]}·10⁶ {m[2] or ''}", text)
    text = _EXOPLANET.sub("exoplaneta", re.sub(rf"exoplaneta,? (?={_EXOPLANET.pattern})", "", text))
    for me, it in _SAID_BY_ME:
        text = me.sub(it, text)
    text = re.sub(rf"({_NUM}) ?(?:rev/s|rps|r\.p\.s\.?)(?!\w|²|\^)", r"\1 vueltas por segundo", text)
    text = re.sub(rf"\bde 0 (a|hasta) ({_NUM}) vueltas por segundo", r"de 0 vueltas por segundo \1 \2 vueltas por segundo", text)
    text = _MU.sub(r"coeficiente de rozamiento \1", text)
    if not re.search(r"amortigu|\bonda", D.fold(text)):
        said = D.fold(text)
        text = _SWINGS.sub(lambda m: _swinging(m, said), text)
    if not re.search(_NOT_STEADY, D.fold(text)):
        often = "frecuencia" in D.fold(text)
        text = _IN_TURNS.sub(lambda m: _turning(m[3], m[1], m[2], often), _TURNS_IN.sub(lambda m: _turning(m[1], m[2], m[3], often), text))
    if "kg·m²" in text:
        text = _INERTIA_TOO.sub(r"\1 kg·m²", text)
    if "transformador" in D.fold(text):
        text = re.sub(r"\bde (\d+) y (\d+) (espiras|vueltas)\b", r"con \1 \3 en el primario y \2 \3 en el secundario", text)
    text = _BARE_ASK.sub(lambda m: f"¿Qué {m[1].lower()}", text)
    text = _FROM_REST.sub(r"\1 \3\2\3", text)
    text = _ICE_AT_ZERO.sub(r"\1", text)
    text = _HOURS_AND.sub(lambda m: f"{int(m[1]) * 60 + int(m[2])} min", text)
    text = _BOX.sub(r"\1 m x \2 m x \3 m", text)
    text = _TO_ZERO.sub(r"\1\2\3 0 \2", text)
    text = _BARE_G.sub(r"\1 m/s²", text)
    text = _masses_alike(_LITERAL.sub(" ", text))
    text = _PER_METRE.sub(r"\1/m", text)
    text = _HALF.sub(lambda m: f"0,5 {m[1]}", text)
    if re.search(r"temperatura (?:final|de equilibrio)|a que temperatura|(?:convert|transform)\w+[^.]{0,20} en hielo", D.fold(text)):
        text = _MELTING.sub(r"\1", text)
    if re.search(r"\b(?:sub|elev|levant)", D.fold(text)) and re.search(r"potencia|trabajo|energia", D.fold(text)):
        text = _FLOORS.sub(_all_of_them, text)
    text = _SHARED.sub(_each_with_its_unit, text)
    if len(masses := re.findall(rf"(?<![\w,.])({_NUM} ?(?:kg|g|t))\b", text)) == 1:
        text = _SAME_AGAIN.sub(lambda m: f"{m[1]} de {masses[0]}", text)
    return _LIST.sub(lambda m: f": {m[2]} {m[1]} y {m[3]} {m[1]}", text)


def tidied(text: str) -> str:
    """El enunciado con lo que se dice en palabras puesto con su número y su unidad: «da 4 vueltas cada segundo», «tarda 2 h 30 min»."""
    return _listed(_without_constants(D.degrees(text)))


def assumed(topic: str, text: str) -> dict[str, tuple[float, str]]:
    """Clave → (valor, cómo se dice) de lo que un tema da por sabido con lo que dice el enunciado: la gravedad de la Tierra, la velocidad de la luz."""
    said, by_letter, out = D.fold(text), {v.letra: v.clave for v in temas()[topic].letras}, {}
    for name, _said, more in RULES:
        if name == topic:
            for words, k, x, why in more.get("given", ()):
                if k in by_letter and re.search(words, said):
                    out.setdefault(by_letter[k], {})[x] = why
    return {key: next(iter(found.items())) for key, found in out.items() if len(found) == 1}


def by_topic(text: str) -> D.Reading | None:
    """La lectura con las fórmulas de un tema, o ``None`` si el enunciado no da lo que pide."""
    text = tidied(text)
    for place in (given_wave, moving_charge, nucleus, levels, wave, charges, bodies):
        if (r := place(text)) is not None:
            return r
    for loose in (False, True):                             # un examen da en el mismo enunciado los datos de los dos apartados
        for row in RULES:
            if (r := _read(Rule(*row[:2], **row[2]), text, loose)) is not None:
                return r
    return None


def answers(other: D.Reading, topic: D.Reading) -> bool:
    """¿Contesta la otra lectura lo mismo, sin que le sobre nada y sin apoyarse en datos de ejemplo?"""
    if other.spare or other.missing and not other.back:
        return False
    try:
        want = next((r for r in P.solve(topic.op, topic.entry, topic.case).rows if r.key == topic.entry["pide"].split(",")[0]), None)
        if want is None or not want.value:
            return False
        if other.back:                                      # 5e-3: cada una con sus constantes (g, c, h); los prefijos, porque el dato va en su unidad
            return any(abs(x * scale / want.value - 1) <= 5e-3 for x in other.back.found for scale in (1.0, 1e3, 1e-3))
        rows = P.solve(other.op, other.entry, other.case).rows
    except ValidationError:
        return False
    values = (convertir(r.value, r.unit, want.unit) if r.unit != want.unit else r.value for r in rows if r.value is not None and not r.given and bool(r.unit) == bool(want.unit))
    return any(x is not None and abs(x / want.value - 1) <= 5e-3 for x in values)


__all__ = ["Rule", "answers", "assumed", "by_topic", "tidied"]
