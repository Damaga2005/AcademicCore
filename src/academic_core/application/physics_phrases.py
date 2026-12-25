# SPDX-License-Identifier: MIT
"""Problemas de Física que se resuelven con las fórmulas de un tema: del enunciado a los datos y a lo que se pide.

Cada regla dice con qué palabras se reconoce el tema y con qué palabras se dice cada letra. Solo se propone si **lo que se pregunta sale
con los datos del enunciado**: no se rellena nada con ejemplos, y si sobra una cantidad que no se sabe dónde va, tampoco se propone.
Las constantes que el enunciado calla (g en la Tierra, el agua, la masa del electrón) se dicen en la lectura.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace

from academic_core.application import physics_desk as P
from academic_core.application import physics_detect as D
from academic_core.application.physics_phrases_topics import RULES, SAID
from academic_core.application.physics_terms import BY_TOPIC
from academic_core.domain.circuits.physics.contrato import ValidationError
from academic_core.domain.circuits.physics.despeje_de_formulas import despejar_formulas
from academic_core.domain.circuits.physics.formulas_por_tema import CONSTANTES, Letra, temas
from academic_core.domain.circuits.physics.unidades import convertir
from academic_core.domain.circuits.mathlab.trace import Trace

#: una cantidad se cambia por esta marca para buscar las palabras de alrededor
_MARK = "#"
_AGAINST = r"\brebota|sentidos? (?:contrario|opuesto)|\bdevuelve|direccion(?:es)? contraria|frontal"
_UMA = 1.66053906660e-27
#: unidades que el motor no convierte
_UNITS = {("uma", "kg"): _UMA, ("u", "kg"): _UMA, ("espiras", ""): 1.0, ("vueltas", ""): 1.0, ("J/g°C", "J/(kg·K)"): 1000.0, ("J/kg°C", "J/(kg·K)"): 1.0, ("J/(kg·°C)", "J/(kg·K)"): 1.0, ("J/(g·°C)", "J/(kg·K)"): 1000.0, ("cal/g°C", "J/(kg·K)"): 4184.0,
          ("J/g", "J/kg"): 1000.0, ("kJ/kg", "J/kg"): 1000.0, ("cal/g", "J/kg"): 4184.0, ("g/mol", "kg/mol"): 1e-3, ("1/°C", "1/K"): 1.0, ("°C⁻¹", "1/K"): 1.0, ("K⁻¹", "1/K"): 1.0, ("rpm", "Hz"): 1 / 60, ("vueltas/min", "Hz"): 1 / 60, ("vueltas/s", "Hz"): 1.0,
          ("Bq", ""): 1.0, ("g", ""): 1.0, ("mg", ""): 1.0, ("kg", ""): 1.0, ("N·s", "N·s"): 1.0, ("N s", "N·s"): 1.0, ("Ω·m", "Ω·m"): 1.0, ("Ω·mm²/m", "Ω·m"): 1e-6}


_DATA = re.compile(r"\bDatos?\s*:\s*(.*)$", re.S)
_LOW = str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")
_KNOWN = (("G", "G"), ("K", "K"), ("k", "K"), ("c", "c"), ("h", "hp"), ("e", "qe"), ("qe", "qe"), ("I0", "I0"), ("NA", "NA"), ("R", "Rg"), ("μ0", "mu0"), ("ε0", "eps0"), ("me", "me"))
_MORE = re.compile(r"\s*(?:(u|uma|umas)\b|(?:1/|/)?\s*(?:1\s*/\s*)?(s|día|días|h|año|años|min)(?:⁻¹|\^-1)?\b|(?:vueltas|revoluciones) (?:por|cada|al) (?:minuto|segundo))")
_LONG = {"s": 1.0, "min": 60.0, "h": 3600.0, "dia": 86400.0, "dias": 86400.0, "ano": 31557600.0, "anos": 31557600.0}


_ORDER = r"\b(?:calcul|hall|determin|obten|obtener|encuentr|averigu|dime|cuant[oa]s? |estim)"


@dataclass(frozen=True)
class Rule:
    topic: str
    said: str                                               # cómo se reconoce el tema
    cues: dict[str, str] = field(default_factory=dict, hash=False)      # letra → lo que se dice junto a su cantidad («#»)
    asks: dict[str, str] = field(default_factory=dict, hash=False)      # letra → cómo se pregunta
    given: tuple[tuple[str, str, float, str], ...] = ()     # (palabras, letra, valor, cómo se dice)
    never: str = ""


def _value(a: D.Amount, v: Letra, topic: str) -> float | None:
    if a.unit == "%" and v.signo != "1":
        return None
    if a.unit == "c":                                       # «0,8c» es la velocidad en partes de c, y donde no la hay, en m/s
        return a.value if v.letra == "b" else a.value * 299792458.0 if v.unidad == "m/s" and topic != "relatividad" else None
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
            if not m[2] and not m[1]:                       # «6 vueltas por minuto»
                a, at = replace(a, unit="Hz", value=a.value / (60 if "minuto" in m[0] else 1), text=text[k:m.end()]), m.end()
            elif m[1]:
                a, at = replace(a, unit="uma", text=text[k:m.end()]), m.end()
            else:
                a, at = replace(a, unit="1/s", value=a.value / _LONG[D.fold(m[2])], text=text[k:m.end()]), m.end()
        out.append(a)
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


def _place(rule: Rule, text: str, found: list[D.Amount], asked: list[str]) -> dict[str, tuple[int, float]] | None:
    """Cada cantidad en su letra; ``None`` si alguna no encaja o no está claro dónde va."""
    letters = temas()[rule.topic].letras
    out: dict[str, tuple[int, float]] = {}
    rest = []
    for i, a in enumerate(found):
        fits = {v.letra: x for v in letters if (x := _value(a, v, rule.topic)) is not None and (a.unit or v.unidad == "")}
        if not fits:
            return None
        named = [k for k in fits if a.sign and D.fold(a.sign) in {D.fold(k), D.fold(k).replace("_", "")}]
        near = _marked(text, found, i)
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
    for i, fits in rest:
        free = [k for k in fits if k not in out and k not in asked]
        if len(twins := [k for k in free if k[-1] in "12" and k not in rule.cues]) == len([k for k in free if k not in rule.cues]) and twins and len({k[:-1] for k in twins}) == 1:
            out[twins[0]] = (i, fits[twins[0]])              # m₁ y m₂, en el orden en que se cuentan
            if len(twins) == 2 and re.search(rf"\b(?:dos|ambas|ambos|cada un[oa]|iguales)\b.{{0,40}}{_MARK}", _marked(text, found, i)) and sum(twins[0] in f for _n, f in rest) == 1:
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
        parts.append(listed[1])
    return re.sub(r"\b(?:para que|sabiendo|si|cuando) .*?(?=[,;]| y (?:el|la|su|que|cual) |$)", "", " | ".join(parts)) if parts else said


def _asked(rule: Rule, text: str) -> list[str]:
    said = _question(re.sub(r"\s+", " ", D.fold(text)))
    last = re.split(r"[.?;:] ", said.rstrip(" .?"))[-1]              # «… Radio de la trayectoria», sin verbo ni artículo
    ways = [said, *([f"{w} {last}" for w in ("que", "el", "la")] if re.match(r"(?!el |la |los |las |que |cual |con |si )\w", last) else [])]
    return [k for k, how in rule.asks.items() if any(re.search(how, w) for w in ways)]


def _without_constants(text: str) -> str:
    """El enunciado sin las constantes universales que un examen da al final («Dato: G = 6,67·10⁻¹¹ N m² kg⁻²»): las pone el motor."""
    def known(piece: str) -> bool:
        found = D.amounts(piece)
        if len(found) == 1 and found[0].value == 1 and re.search(r"indice.*(?:aire|vacio)", D.fold(piece)):
            return True
        name = found[0].sign.replace("_", "").translate(_LOW) if len(found) == 1 else ""
        return any(name == n and abs(found[0].value / CONSTANTES[k][0] - 1) < 0.01 for n, k in _KNOWN)

    m = _DATA.search(text)
    if not m:
        return text
    kept = [p.strip(" .") for p in m[1].split(";") if p.strip(" .") and not known(p)]
    return text[:m.start()].rstrip() + (" Datos: " + "; ".join(kept) if kept else "")


def _read(rule: Rule, text: str) -> D.Reading | None:
    said = re.sub(r"\s+", " ", D.fold(text))
    m = re.search(rule.said, said)
    if not m or rule.never and re.search(rule.never, said):
        return None
    topic = temas()[rule.topic]
    by_letter = {v.letra: v for v in topic.letras}
    found = [a for a in _amounts(text) if a.unit or not re.search(SAID, " ".join((*a.before[-2:], a.text)).lower())]
    asked = _asked(rule, text)
    placed = _place(rule, text, found, asked) if asked else None
    if placed is None:
        return None
    entry: dict[str, object] = {"tema": rule.topic, **{v.clave: None for v in topic.letras}}
    taken = []
    for k, (i, x) in sorted(placed.items(), key=lambda p: p[1][0]):
        if (rule.topic, k) == ("mrua", "a") and x > 0 and re.search(r"\bfren|deceler|desaceler|se (?:para|detiene)|hasta parar|detenerse|pararse", said) and not re.search(r"\bfren\w*.{0,80}\bacelera a\b", said):
            x = -x                                          # al frenar la aceleración va en contra
        entry[by_letter[k].clave] = x
        taken.append(D.Taken(by_letter[k].clave, by_letter[k].nombre, found[i].text, x))
    if (turned := {"impulso": "v", "choque_pegados": "v2"}.get(rule.topic)) and re.search(_AGAINST, said) and (entry[by_letter[turned].clave] or 0) > 0:
        entry[by_letter[turned].clave] *= -1.0              # va en sentido contrario al primero
        taken = [replace(t, value=-t.value) if t.path == by_letter[turned].clave else t for t in taken]
    for words, k, x, why in rule.given:
        if k not in placed and k not in asked and entry[by_letter[k].clave] is None and re.search(words, said):
            entry[by_letter[k].clave] = x
            taken.append(D.Taken(by_letter[k].clave, by_letter[k].nombre, why, x))
    asked = [k for k in asked if entry[by_letter[k].clave] is None]
    if not asked:
        return None
    entry["pide"] = by_letter[asked[0]].clave
    try:
        got = despejar_formulas(entry, Trace(level="resumen"))["valores"]
    except ValidationError as x:
        if str(x).startswith(("MISSING_INPUT", "BAD_INPUT")):      # faltan datos, o se ha leído algo mal
            return None
        got = {by_letter[k].clave: 0.0 for k in asked}      # datos imposibles: que lo diga el motor al resolver
    if any(by_letter[k].clave not in got for k in asked):
        return None
    return D.Reading(BY_TOPIC, rule.topic, topic.titulo[:1].lower() + topic.titulo[1:], entry, tuple(taken))


def by_topic(text: str) -> D.Reading | None:
    """La lectura con las fórmulas de un tema, o ``None`` si el enunciado no da lo que pide."""
    text = _without_constants(text)
    for row in RULES:
        if (r := _read(Rule(*row[:2], **row[2]), text)) is not None:
            return r
    return None


def answers(other: D.Reading, topic: D.Reading) -> bool:
    """¿Contesta la otra lectura lo mismo, sin que le sobre nada y sin apoyarse en datos de ejemplo?"""
    if other.spare or other.missing and not other.back:
        return False
    try:
        want = next((r for r in P.solve(topic.op, topic.entry, topic.case).rows if r.key == topic.entry["pide"]), None)
        if want is None or not want.value:
            return False
        if other.back:                                      # 5e-3: cada una con sus constantes (g, c, h); los prefijos, porque el dato va en su unidad
            return any(abs(x * scale / want.value - 1) <= 5e-3 for x in other.back.found for scale in (1.0, 1e3, 1e-3))
        rows = P.solve(other.op, other.entry, other.case).rows
    except ValidationError:
        return False
    values = (convertir(r.value, r.unit, want.unit) if r.unit != want.unit else r.value for r in rows if r.value is not None and not r.given and bool(r.unit) == bool(want.unit))
    return any(x is not None and abs(x / want.value - 1) <= 5e-3 for x in values)


__all__ = ["Rule", "answers", "by_topic"]
