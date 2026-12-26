# SPDX-License-Identifier: MIT
"""Enunciados que dan la ecuación de una onda ya escrita, «y(x,t) = 0,02·sen(4πt − 2πx)», y preguntan lo que se saca de ella.

La ecuación la lee el motor (``leer_onda``). Aquí se mira en qué unidades va, qué se pregunta y para qué punto e instante. Si se pregunta
algo que no sale de la ecuación, o no se entienden las unidades, no se propone nada.
"""

from __future__ import annotations

import math
import re

from academic_core.application import physics_detect as D
from academic_core.domain.circuits.physics.contrato import ValidationError
from academic_core.domain.circuits.physics.leer_onda import leer_onda
from academic_core.domain.circuits.physics.unidades import convertir

OP, CASE = "ecuacion_de_onda", "escrita"
_START = re.compile(r"\b[yY]\s*(?:\(\s*[xt]\s*[,;]\s*[xt]\s*\))?\s*=\s*(?=[-−–(\d]|sen|sin|cos)")
_UNITS = {"cm": "cm", "centimetros": "cm", "mm": "mm", "milimetros": "mm", "m": "m", "metros": "m", "s": "s", "segundos": "s", "ms": "ms", "milisegundos": "ms"}
_U = r"(?:unidades de )?(cm|centimetros|mm|milimetros|m|metros|s|segundos|ms|milisegundos)\b"
#: (resultado del motor, cómo se pregunta)
_ASKS = (
    ("longitud_onda_m", r"longitud de (?:la )?onda"), ("periodo_s", r"\bperiodo"), ("frecuencia_angular_omega_rad_s", r"frecuencia angular|pulsacion"), ("frecuencia_hz", r"frecuencia(?! angular)"),
    ("numero_onda_k_rad_m", r"numero de ondas?"),
    ("velocidad_transversal_maxima_m_s", r"velocidad(?:es)? (?:transversal(?:es)? )?(?:de (?:oscilacion|vibracion) )?maxima|maxima velocidad|velocidad maxima|valor(?:es)? maximos? de la velocidad"),
    ("aceleracion_transversal_maxima_m_s2", r"aceleracion(?:es)? (?:transversal(?:es)? )?(?:de (?:oscilacion|vibracion) )?maxima|maxima aceleracion|(?:velocidad|velocidades) y (?:la )?aceleracion(?:es)? maximas?"),
    ("velocidad_propagacion_m_s", r"velocidad de (?:propagacion|fase|la onda)|velocidad (?:con (?:la )?que|a la que) se propaga|velocidad de avance|(?:cual es|calcula|halla|determina) su velocidad\s*[?.]?\s*$|a que velocidad (?:va|viaja|avanza)|(?<=[ea,] y la )velocidad\s*[?.]?\s*$|(?<=, la )velocidad\s*[?.]?\s*$|(?<=[ea] y su )velocidad\s*[?.]?\s*$"),
    ("sentido_de_la_onda", r"\bsentido\b|\bdireccion\b|hacia donde"), ("amplitud_m", r"\bamplitud"), ("fase_inicial_rad", r"fase inicial|desfase inicial"),
    ("desfase_entre_dos_puntos_rad", r"(?:diferencia de fase|desfase)[^.?]{0,60}(?:puntos|separad)"), ("desfase_entre_dos_instantes_rad", r"(?:diferencia de fase|desfase)[^.?]{0,60}(?:instantes|intervalo|tiempo)"),
    ("separacion_de_ese_desfase_m", r"distancia[^.?]{0,60}(?:puntos|desfas|diferencia de fase)"),
    ("elongacion_y_m", r"\belongacion|\bdesplazamiento"), ("velocidad_transversal_m_s", r"velocidad (?:transversal |de (?:oscilacion|vibracion|un punto|una particula|ese punto|la particula|cualquier punto)|del punto)(?!.{0,4}maxim)"),
    ("aceleracion_transversal_m_s2", r"aceleracion (?:transversal |de (?:oscilacion|vibracion|un punto|una particula|ese punto|la particula)|del punto)(?!.{0,4}maxim)"),
)
_THERE = ("elongacion_y_m", "velocidad_transversal_m_s", "aceleracion_transversal_m_s2")
#: lo que esta calculadora no da: si se pregunta, no se contesta a medias
_NOT = r"energia|potencia|intensidad|estacionari|interfer|superp|tension|tensa|cuantas|segunda onda|otra onda|en fase\b|represent|dibuj|\bgrafic|campo|electromagnetic|\bluz\b|indice|nodos?\b"
_THING = r"\by (?:la |el |su |sus )?(?:(?:velocidad|aceleracion|frecuencia|periodo|amplitud|longitud|sentido|direccion|fase|numero|elongacion)\b)"


def _units(tail: str) -> dict[str, str] | None:
    """En qué van y, x y t; ``None`` si se nombra una unidad y no se sabe de qué es."""
    out = {"y": "m", "x": "m", "t": "s"}
    if m := re.search(rf"\b([xyt]) ?(?:, ?| e | y )([xyt])\b[^.;]{{0,24}}?\ben {_U}", tail):
        out[m[1]] = out[m[2]] = _UNITS[m[3]]
        tail = tail[:m.start()] + tail[m.end():]
    for m in re.finditer(rf"\b([xyt])\b[^.;,xyt]{{0,24}}?\ben {_U}", tail):
        out[m[1]] = _UNITS[m[2]]
        tail = tail.replace(m[0], " ", 1)
    if re.search(r"\ben (?:unidades )?(?:de(?:l sistema)? )?(?:cm|centimetros|mm|milimetros|cgs|cegesimal)\b", tail):
        return None                                         # se nombra otra unidad y no se sabe de qué letra es
    if any((out[k] in ("s", "ms")) != (k == "t") for k in out):
        return None
    return out


def given_wave(text: str) -> D.Reading | None:
    from academic_core.application.physics_phrases import _amounts, _question      # aquí, porque ese módulo usa este

    m = _START.search(text)
    if not m or len(_START.findall(text)) > 1:
        return None
    try:
        first = leer_onda(text[m.start():m.start() + 300])
    except ValidationError:
        return None
    end = m.start() + first.fin
    law, rest = text[m.start():end], text[:m.start()] + " " + text[end:]
    said = re.sub(r"\s+", " ", D.fold(rest))
    if re.search(_NOT, said):
        return None
    units = _units(re.sub(r"\s+", " ", D.fold(text[end:])))
    if units is None:
        return None
    asked = _question(said)
    at = {key: hit.start() for key, how in _ASKS if (hit := re.search(how, asked))}
    if "velocidad_transversal_maxima_m_s" in at and at.get("velocidad_transversal_m_s") == at["velocidad_transversal_maxima_m_s"]:
        del at["velocidad_transversal_m_s"]
    if "desfase_entre_dos_puntos_rad" in at and "separacion_de_ese_desfase_m" in at:      # «la diferencia de fase entre dos puntos a una distancia de…»
        del at["separacion_de_ese_desfase_m" if at["desfase_entre_dos_puntos_rad"] < at["separacion_de_ese_desfase_m"] else "desfase_entre_dos_puntos_rad"]
    entry: dict[str, object] = {"ecuacion": re.sub(r"^[yY][^=]*=\s*", "", law).strip(), "unidad_y": units["y"], "unidad_x": units["x"], "unidad_t": units["t"]}
    taken = [D.Taken("ecuacion", "Ecuación", law.strip(), 0.0, True)]
    spots: dict[str, tuple[str, float]] = {}
    for a in _amounts(rest):
        if not a.unit and a.sign not in ("x", "t"):
            k = rest.find(a.text)
            turn = re.match(rf"{re.escape(a.text)}\s*π?\s*(?:/\s*\d+)?\s*rad", rest[k:])
            if not turn:
                return None                                 # un número que no se sabe qué es
            continue
        kind = "t" if a.sign == "t" or convertir(1.0, a.unit, "s") is not None and a.unit else "x" if a.sign == "x" or convertir(1.0, a.unit, "m") is not None else "g" if a.unit in ("°", "rad") else ""
        if not kind or kind in spots:
            return None
        size = a.value if not a.unit else math.radians(a.value) if a.unit == "°" else a.value if a.unit == "rad" else convertir(a.value, a.unit, "s" if kind == "t" else "m")
        if size is None:
            return None
        spots[kind] = (a.text, size)
    if "g" not in spots and (turn := re.search(r"(\d+(?:[.,]\d+)?)?\s*π\s*(?:/\s*(\d+))?\s*(?:rad|\b)", rest)):
        spots["g"] = (turn[0].strip(), float((turn[1] or "1").replace(",", ".")) * math.pi / float(turn[2] or 1))
    if re.search(r"\borigen\b|\bx ?= ?0\b", said) and "x" not in spots:
        spots["x"] = ("el origen", 0.0)
    if re.search(r"instante inicial|\bt ?= ?0\b", said) and "t" not in spots:
        spots["t"] = ("el instante inicial", 0.0)
    if any(k in at for k in _THERE):
        need = {"x": "x_posicion_m", "t": "t_tiempo_s"}
    elif "desfase_entre_dos_puntos_rad" in at:
        need = {"x": "separacion_m"}
    elif "desfase_entre_dos_instantes_rad" in at:
        need = {"t": "intervalo_s"}
    elif "separacion_de_ese_desfase_m" in at:
        need = {"g": "desfase_pedido_rad"}
    else:
        need = {}
    if not at or set(spots) != set(need):                   # falta el punto o el instante, o sobra algo
        return None
    names = {"x_posicion_m": "Punto que se pide", "t_tiempo_s": "Instante que se pide", "separacion_m": "Separación entre dos puntos", "intervalo_s": "Tiempo entre dos instantes", "desfase_pedido_rad": "Diferencia de fase dada"}
    for k, path in need.items():
        entry[path] = spots[k][1]
        taken.append(D.Taken(path, names[path], spots[k][0], spots[k][1], True))
    for k, name in (("y", "La elongación va en"), ("x", "La posición va en"), ("t", "El tiempo va en")):
        if units[k] not in ("m", "s"):
            taken.append(D.Taken(f"unidad_{k}", name, units[k], 0.0, True))
    if any(not any(h.start() <= p <= h.end() for p in at.values()) and not any(re.search(how, asked[h.start():h.end() + 40]) for _k, how in _ASKS) for h in re.finditer(_THING, asked)):
        return None                                         # se pide también algo que no se ha entendido
    entry["pide"] = ",".join(sorted(at, key=at.__getitem__))
    return D.Reading(OP, CASE, "la ecuación de una onda ya escrita", entry, tuple(taken), (), ())


__all__ = ["given_wave"]
