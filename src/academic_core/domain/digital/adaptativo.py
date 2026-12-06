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

DECIDIDOS = ("correcto", "incorrecto", "incumple")
NIVEL_MIN, NIVEL_MAX = 1, 3


def exito(intento: Mapping) -> bool:
    return intento["veredicto"] == "correcto" and int(intento.get("pista", 0)) < 2


def recomienda(intentos: Iterable[Mapping], plantillas: Sequence[str]) -> dict:
    plantillas = list(plantillas)
    if not plantillas:
        raise ValueError("no hay plantillas")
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
        motivo = "repasa lo que fallaste en tu último intento de esta plantilla"
    else:
        p = min(plantillas, key=lambda x: (len(hist[x]), plantillas.index(x)))
        motivo = ("la plantilla que menos has practicado" if any(hist.values())
                  else "para empezar")
    h = hist[p]
    nivel = int(h[-1]["nivel"]) if h else NIVEL_MIN
    mismos = [it for it in h if int(it["nivel"]) == nivel][-2:]
    sube = len(mismos) == 2 and all(exito(it) for it in mismos)
    baja = len(mismos) == 2 and not any(exito(it) for it in mismos)
    if sube and nivel < NIVEL_MAX:
        nivel += 1
        motivo += "; subes de nivel tras dos aciertos seguidos"
    elif baja and nivel > NIVEL_MIN:
        nivel -= 1
        motivo += "; bajas de nivel tras dos fallos seguidos"
    return {"plantilla": p, "nivel": nivel, "motivo": motivo}
