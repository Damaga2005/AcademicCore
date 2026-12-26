# SPDX-License-Identifier: MIT
"""Enunciados en los que importa dónde está cada cosa: una onda de la que se dice cómo está un punto, y cargas en puntos del plano.

Van a su calculadora, no a las fórmulas de un tema. Como en ``physics_phrases``, no se supone nada: si no se dice hacia dónde va la onda, o
cómo se mueve el punto cuando hace falta para elegir la fase, no se propone.
"""

from __future__ import annotations

import math
import re

from academic_core.application import physics_detect as D
from academic_core.application.physics_phrases_topics import RULES
from academic_core.domain.circuits.physics.unidades import convertir

WAVE, CHARGES = "ecuacion_de_onda", "potencial_sistema_carregues_puntuals"
_E = 1.602176634e-19

_WANTS = r"(?:expresion|ecuacion|funcion)(?: matematica)?.{0,30}\bonda|fase inicial|desfase inicial"
_WANTS_THERE = r"(?:velocidad|elongacion|aceleracion|desplazamiento)(?: de (?:oscilacion|vibracion)| transversal)?.{0,30}\bpunto"
_ORDER = r"\b(?:calcul|hall|determin|obteng|encuentr|escrib|express?|expres|deduc|cual es|que )"
_RIGHT = r"sentido (?:positivo|\+ ?x|creciente|de las x (?:positivas|crecientes))|hacia (?:la derecha|\+ ?x|las x (?:positivas|crecientes))|(?:eje x|eje de abscisas) positivo|direccion \+ ?x"
_LEFT = r"sentido (?:negativo|[-−] ?x|decreciente|de las x (?:negativas|decrecientes))|hacia (?:la izquierda|[-−] ?x|las x (?:negativas|decrecientes))|(?:eje x|eje de abscisas) negativo|direccion [-−] ?x"
_UP = r"velocidad[^.;]{0,60}(?:positiva|hacia arriba|creciente)|\bsube|\bsubiendo|hacia arriba|\bascen"
_DOWN = r"velocidad[^.;]{0,60}(?:negativa|hacia abajo|decreciente)|\bbaja\b|\bbajando|hacia abajo|\bdescen"


def _whole(text: str, found: list[D.Amount], i: int) -> tuple[str, int]:
    """El enunciado con esa cantidad cambiada por «#» y las demás por «@», y dónde queda la marca."""
    out, at = [], 0
    for j, a in enumerate(found):
        k = text.index(a.text, at)
        out += [text[at:k], "#" if j == i else "@"]
        at = k + len(a.text)
    said = re.sub(r"\s+", " ", D.fold("".join(out) + text[at:]))
    return said, said.index("#")


def _how(said: str, amp: float, y: float | None) -> tuple[float, str] | None:
    """Elongación y hacia dónde va el punto; ``None`` si con lo que se dice caben dos ondas distintas."""
    up, down = bool(re.search(_UP, said)), bool(re.search(_DOWN, said))
    if y is None:
        for words, height in ((r"aceleracion (?:maxima y |maxima, )?(?:es )?(?:maxima )?(?:y )?positiva", -amp), (r"aceleracion (?:maxima y |maxima, )?(?:es )?(?:maxima )?(?:y )?negativa", amp),
                              (r"elongacion[^.,;@#]{0,30}(?:minima|maxima (?:y )?negativa)", -amp), (r"(?:elongacion[^.,;]{0,30}maxima|maxima elongacion)(?! (?:es |vale )?(?:de )?\d)", amp)):
            if re.search(words, said):
                return height, "sube"
        if re.search(r"velocidad (?:es )?maxima y positiva|velocidad maxima positiva", said):
            return 0.0, "sube"
        if re.search(r"velocidad (?:es )?maxima y negativa|velocidad maxima negativa", said):
            return 0.0, "baja"
        if not re.search(r"elongacion[^.,;]{0,30}(?:nula|cero)|elongacion es 0\b|\bequilibrio", said):
            return None
        y = 0.0
    if abs(abs(y) - amp) <= 1e-9 * amp:
        return y, "sube"
    return None if up == down else (y, "sube" if up else "baja")


_LAW = re.compile(r"\by\s?\(\s?t\s?\)\s*=\s*(\d+(?:[.,]\d+)?)\s*·?\s*(cos|sen|sin)\s?\(\s*(\d+(?:[.,]\d+)?)?\s*(π)?\s*·?\s*t\s*\)\s*\(?\s?(mm|cm|dm|m)\b", re.I)


def _unfolded(text: str) -> tuple[str, bool]:
    """«Un punto oscila según y(t) = 2,5·cos(10πt) cm», dicho con palabras: amplitud, frecuencia angular y cómo está en t = 0."""
    m = _LAW.search(text)
    if not m or not (m[3] or m[4]):
        return text, False
    up = m[2].lower() != "cos"
    return text[:m.start()] + f"una oscilación de amplitud {m[1]} {m[5]} y frecuencia angular {m[3] or 1}{m[4] or ''} rad/s, con elongación {'cero y subiendo' if up else 'máxima'} en el instante inicial" + text[m.end():], True


def wave(text: str) -> D.Reading | None:
    from academic_core.application.physics_phrases import Rule, _amounts, _place, _question      # aquí, porque ese módulo usa este

    text, law = _unfolded(text)
    said = re.sub(r"\s+", " ", D.fold(text))
    asked = _question(said)
    most = law and bool(re.search(r"(?:velocidad|aceleracion)[^.]{0,30}maxim|longitud de onda", asked))
    there = not most and bool(re.search(_WANTS_THERE, asked))
    if not re.search(r"\bonda", said) or not (there or most or re.search(_WANTS, asked)) or re.search(r"estacionari|interfer|\by ?\(x ?, ?t\) ?=|\bluz\b|electromagnetic", said):
        return None
    way = [w for w, how in (("+x", _RIGHT), ("-x", _LEFT)) if re.search(how, said)]
    if len(way) != 1:
        return None
    found = _amounts(text)
    base = Rule(*next(r for r in RULES if r[0] == "onda")[:2], **next(r for r in RULES if r[0] == "onda")[2])
    spots: dict[str, tuple[int, float]] = {}                # x0, t0, y0 del dato; x, t de lo que se pregunta
    rest: list[D.Amount] = []
    for i, a in enumerate(found):
        marked, at = _whole(text, found, i)
        near = marked[max(marked.rfind(c, 0, at) for c in ".?¿;") + 1:at + 1]
        kind = ("x" if a.sign == "x" or re.search(r"(?:situad[ao]|esta) (?:en|a) (?:x ?= ?)?\+? ?#$|\bx ?= ?#$", near) else "t" if a.sign == "t" or re.search(r"instante (?:de )?(?:t ?= ?)?#$|\bt ?= ?#$", near)
                else "y" if re.search(r"(?:elongacion|desplazamiento) (?!maxim)[^,;]{0,80}#$", near) else "")
        unit = {"x": "m", "y": "m", "t": "s"}.get(kind, "")
        size = convertir(a.value, a.unit, unit) if kind and a.unit else a.value if kind and not a.value else None
        if not kind:
            rest.append(a)
            continue
        if size is None:
            return None
        orders = [m.start() for m in re.finditer(_ORDER, marked[:at])]
        key = kind if there and kind != "y" and orders and not re.search(r"\b(?:si|sabiendo|cuando)\b", marked[orders[-1]:at]) else kind + "0"
        if key in spots:
            return None
        spots[key] = (i, size)
    plain = "".join(text)
    placed = _place(base, plain, found, [], [])
    if placed is None:
        return None
    here = {i for i, _x in spots.values()}
    got = {k: (i, x) for k, (i, x) in placed.items() if i not in here}
    if len(got) != len(rest):
        return None
    val = {k: x for k, (_i, x) in got.items()}
    if set(val) - {"A", "vm", "v", "f", "T", "w", "k", "lam"} or not ("A" in val) ^ ("vm" in val):
        return None
    if "k" in val:
        val["lam"] = 2 * math.pi / val.pop("k")
    pulse = {k: val[k] for k in ("f", "T", "w") if k in val}
    if len(pulse) > 1 or len(pulse) + ("lam" in val) + ("v" in val) != 2:
        return None
    per_second = next((x / (2 * math.pi) if k == "w" else 1 / x if k == "T" else x for k, x in pulse.items()), None) or val["v"] / val["lam"]
    amp = val["A"] if "A" in val else val["vm"] / (2 * math.pi * per_second)
    if "x0" not in spots and not re.search(r"\borigen\b", said) or "t0" not in spots and not re.search(r"instante inicial|inicialmente", said):
        return None
    how = _how(said, amp, spots["y0"][1] if "y0" in spots else None)
    if how is None or there and not {"x", "t"} <= set(spots):
        return None
    if "vm" in val:
        case, given = "vmax", {"velocidad_transversal_maxima_m_s": val["vm"], "frecuencia_hz": per_second, "longitud_onda_m": val.get("lam") or val["v"] / per_second}
    else:
        given = {"amplitud_m": amp}
        case = next((c for c, ks in (("f_lam", {"f", "lam"}), ("T_lam", {"T", "lam"}), ("f_v", {"f", "v"}), ("lam_v", {"lam", "v"}), ("w_v", {"w", "v"})) if ks <= set(val)), "")
        if not case:                                        # periodo y velocidad, o pulsación y longitud de onda: lo mismo con la frecuencia
            case, val = ("f_lam", val | {"f": per_second}) if "lam" in val else ("f_v", val | {"f": per_second})
        names = {"f": "frecuencia_hz", "T": "periodo_s", "w": "frecuencia_angular_omega_rad_s", "lam": "longitud_onda_m", "v": "velocidad_propagacion_m_s"}
        given |= {names[k]: val[k] for k in {"f_lam": ("f", "lam"), "T_lam": ("T", "lam"), "f_v": ("f", "v"), "lam_v": ("lam", "v"), "w_v": ("w", "v")}[case]}
    entry: dict[str, object] = {"sentido": way[0], **given, "x0_m": spots.get("x0", (0, 0.0))[1], "t0_s": spots.get("t0", (0, 0.0))[1], "elongacion_0_m": how[0], "se_mueve": how[1]}
    if there:
        entry |= {"x_posicion_m": spots["x"][1], "t_tiempo_s": spots["t"][1]}
    names = {"A": ("amplitud_m", "Amplitud"), "vm": ("velocidad_transversal_maxima_m_s", "Velocidad máxima de un punto"), "v": ("velocidad_propagacion_m_s", "Velocidad de la onda"), "f": ("frecuencia_hz", "Frecuencia"), "T": ("periodo_s", "Periodo"),
             "w": ("frecuencia_angular_omega_rad_s", "Frecuencia angular"), "k": ("longitud_onda_m", "Número de onda"), "lam": ("longitud_onda_m", "Longitud de onda"), "x0": ("x0_m", "Punto del que se sabe algo"), "t0": ("t0_s", "Instante en que se sabe"),
             "y0": ("elongacion_0_m", "Elongación en ese punto"), "x": ("x_posicion_m", "Punto que se pide"), "t": ("t_tiempo_s", "Instante que se pide")}
    taken = [D.Taken(*names[k], found[i].text, x, True) for k, (i, x) in sorted((got | spots).items(), key=lambda p: p[1][0])]
    taken.append(D.Taken("sentido", "Sentido de la onda", f"hacia {'+x' if way[0] == '+x' else '−x'}", 0.0, True))
    if "x0" not in spots:
        taken.append(D.Taken("x0_m", names["x0"][1], "el origen", 0.0, True))
    if "t0" not in spots:
        taken.append(D.Taken("t0_s", names["t0"][1], "el instante inicial", 0.0, True))
    if "y0" not in spots:
        taken.append(D.Taken("elongacion_0_m", "Elongación en ese punto", "máxima" if how[0] == amp else "mínima, el extremo de abajo" if how[0] == -amp else "cero", how[0], True))
    if abs(how[0]) != amp:
        taken.append(D.Taken("se_mueve", "Ese punto se mueve", f"hacia {'arriba' if how[1] == 'sube' else 'abajo'}", 0.0, True))
    return D.Reading(WAVE, case, "ecuación de una onda", entry, tuple(taken), (), ())


_NUM = r"[-−+]?\s?\d+(?:[.,]\d+)?"
_SPOT = re.compile(rf"\(\s*({_NUM})\s*[,;]\s*({_NUM})\s*\)(?:\s*(mm|cm|dm|km|nm|µm|μm|m)\b)?")
_PLACED = re.compile(r"\b(electron|positron|proton)(?:es)?\b(?! ?-?voltio)")


def _number(s: str) -> float:
    return float(s.replace(" ", "").replace("−", "-").replace(",", "."))


def charges(text: str) -> D.Reading | None:
    """Cargas en puntos del plano: campo y potencial en otro punto."""
    from academic_core.application.physics_phrases import _question

    said = re.sub(r"\s+", " ", D.fold(text))
    asked = _question(said)
    if not re.search(r"\bcampo(?: electrico)?\b|\bpotencial(?: electrico)?\b", asked) or re.search(r"trabajo|velocidad|\bfuerza|flujo|energia|magnetic|aceleracion|donde (?:se|es)|en que punto|dipolo|esfera|hilo|plano infinito|equilibrio", asked):
        return None
    spots = [(m, (_number(m[1]), _number(m[2])), m[3]) for m in _SPOT.finditer(text)]
    units = [u for _m, _p, u in spots if u]
    if len(spots) < 2 or not units or len(set(units)) > 1 and any(not u for _m, _p, u in spots):
        return None
    where = [tuple(convertir(x, u or units[-1], "m") for x in p) for _m, p, u in spots]
    bare = _SPOT.sub(" ", text)
    left = D.amounts(bare)
    loads = [(a.text, convertir(a.value, a.unit, "C")) for a in left if a.unit.endswith("C") and a.unit != "°C"]
    others = [a.text for a in left if not (a.unit.endswith("C") and a.unit != "°C") and a.unit]
    if not loads and not re.search(r"\d ?[a-zµμ]?c\b", D.fold(bare)):
        loads = [(f"la carga del {'electrón' if m[1] == 'electron' else 'positrón' if m[1] == 'positron' else 'protón'}", -_E if m[1] == "electron" else _E) for m in _PLACED.finditer(D.fold(re.split(r"[.;:]", text)[0]))]
    if len(loads) == 1 and re.search(r"\b(?:dos|tres|cuatro) cargas[^.]{0,40}iguales|cargas iguales", said):
        loads *= len(where) - (0 if re.search(r"\borigen\b", asked) else 1)
    if others or not loads or None in {q for _t, q in loads}:
        return None
    if len(where) == len(loads) + 1:
        spot, where, name = where[-1], where[:-1], spots[-1][0][0]
    elif len(where) == len(loads) and re.search(r"\borigen\b", asked):
        spot, name = (0.0, 0.0), "el origen"
    else:
        return None
    if len(loads) < 2 or spot in where:
        return None
    entry = {"cargas": [{"q": q, "pos": [*p, 0.0]} for (_t, q), p in zip(loads, where, strict=True)], "punto": [*spot, 0.0]}
    taken = [D.Taken("cargas", f"Carga {n}", f"{t}, en {m[0]}", q, True) for n, ((t, q), (m, _p, _u)) in enumerate(zip(loads, spots, strict=False), 1)]
    return D.Reading(CHARGES, "", "campo y potencial de varias cargas", entry, (*taken, D.Taken("punto", "Punto donde se pide", name, 0.0, True)), (), ())


__all__ = ["CHARGES", "WAVE", "charges", "wave"]
