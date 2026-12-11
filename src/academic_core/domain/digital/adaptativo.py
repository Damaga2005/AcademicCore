# SPDX-License-Identifier: MIT
"""DL-12 §15.4: elegir el siguiente ejercicio digital según los intentos (determinista).

``recomienda(intentos, plantillas)``. ``intentos`` va en orden cronológico; cada uno con
``plantilla``, ``nivel``, ``veredicto`` y ``pista``. La regla es esta, y nada más:

1. Solo cuentan los intentos **decididos**: ``correcto`` (éxito, salvo con pista 2 o 3,
   que no cuenta como éxito), ``incorrecto`` e ``incumple`` (fallo). ``ilegible`` y
   ``sin_verificar`` no cuentan.
2. **Plantilla**: si en alguna el último intento decidido es un fallo, la del fallo más
   reciente («repasa lo que fallaste»). Si no, la que menos intentos decididos tiene; a
   igualdad, la primera en el orden de ``plantillas``.
3. **Nivel**: el del último intento decidido de esa plantilla (1 si no hay). Si los dos
   últimos intentos de ese nivel son éxitos, sube uno (máximo 3); si son fallos, baja uno
   (mínimo 1).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence

from academic_core.domain.digital.mensajes import junto as _junto
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import registrar

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "dd.adaptativo.no_hay_plantillas": "no hay plantillas",
    "dd.adaptativo.repasa_lo_fallaste_tu": "repasa lo que fallaste en tu último intento de esta plantilla",
    "dd.adaptativo.plantilla_menos_has_practicado": "la plantilla que menos has practicado",
    "dd.adaptativo.subes_nivel_tras_dos": "; subes de nivel tras dos aciertos seguidos",
    "dd.adaptativo.bajas_nivel_tras_dos": "; bajas de nivel tras dos fallos seguidos",
    # añadidas con el convertidor (DL-13 corte 21)
    "dd.adaptativo.a.empezar": "para empezar",
}
registrar(TEXTOS)

DECIDIDOS = ("correcto", "incorrecto", "incumple")
NIVEL_MIN, NIVEL_MAX = 1, 3


def exito(intento: Mapping) -> bool:
    return intento["veredicto"] == "correcto" and int(intento.get("pista", 0)) < 2


def recomienda(intentos: Iterable[Mapping], plantillas: Sequence[str]) -> dict:
    plantillas = list(plantillas)
    if not plantillas:
        raise ValueError(_m("dd.adaptativo.no_hay_plantillas"))
    hist: dict[str, list[Mapping]] = {p: [] for p in plantillas}
    ultimo_fallo: dict[str, int] = {}
    for k, it in enumerate(intentos):
        p = it.get("plantilla")
        if p not in hist or it.get("veredicto") not in DECIDIDOS:
            continue
        hist[p].append(it)
        if exito(it):
            ultimo_fallo.pop(p, None)
        else:
            ultimo_fallo[p] = k
    if ultimo_fallo:
        p = max(ultimo_fallo, key=ultimo_fallo.get)
        motivo = _m("dd.adaptativo.repasa_lo_fallaste_tu")
    else:
        p = min(plantillas, key=lambda x: (len(hist[x]), plantillas.index(x)))
        motivo = (_m("dd.adaptativo.plantilla_menos_has_practicado") if any(hist.values())
                  else _m("dd.adaptativo.a.empezar"))
    h = hist[p]
    nivel = int(h[-1]["nivel"]) if h else NIVEL_MIN
    mismos = [it for it in h if int(it["nivel"]) == nivel][-2:]
    sube = len(mismos) == 2 and all(exito(it) for it in mismos)
    baja = len(mismos) == 2 and not any(exito(it) for it in mismos)
    if sube and nivel < NIVEL_MAX:
        nivel += 1
        motivo = _junto(motivo, _m("dd.adaptativo.subes_nivel_tras_dos"))
    elif baja and nivel > NIVEL_MIN:
        nivel -= 1
        motivo = _junto(motivo, _m("dd.adaptativo.bajas_nivel_tras_dos"))
    return {"plantilla": p, "nivel": nivel, "motivo": motivo}
