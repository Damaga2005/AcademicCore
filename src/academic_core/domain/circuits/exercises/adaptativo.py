# SPDX-License-Identifier: MIT
"""CI-13 ola 10: elección del siguiente ejercicio según los fallos recientes (§15.3.5).

Regla **determinista y simple** (una heurística de este laboratorio, no un modelo
validado con alumnos; el modelo bayesiano de maestría es aparte, F10/F11):

- Se miran los últimos ``VENTANA`` intentos de cada plantilla. El fallo pesa 1 si el
  veredicto es ``incorrecto`` y 1/2 si es ``parcial``.
- Se elige la plantilla con **más peso de fallo**; el empate lo decide el fallo más
  reciente y luego el id. Sin fallos en ninguna, la **menos practicada** (y, a igual,
  el id); sin historial, la primera por id.
- Nivel: el del último intento de esa plantilla; sube si los dos últimos fueron
  correctos, baja si los dos últimos fueron incorrectos, si no se queda.
- Con subida a nivel ≥ 3 se propone la primera trampa de la plantilla, si tiene.
"""

from __future__ import annotations

VENTANA = 5
PESO = {"incorrecto": 1.0, "parcial": 0.5, "correcto": 0.0}


def recomienda(intentos: list, plantillas: dict) -> dict:
    """``intentos``: más recientes primero (dicts con plantilla, nivel, veredicto,
    errores). ``plantillas``: id → objeto con ``trampas``. Devuelve
    ``{plantilla, nivel, trampas, motivo}``."""
    if not plantillas:
        raise ValueError("sin plantillas")
    por = {p: [] for p in plantillas}
    for pos, i in enumerate(intentos):
        if i["plantilla"] in por:
            por[i["plantilla"]].append(dict(i, _pos=pos))      # _pos: recencia global (0 = el último)
    for v in por.values():
        v[:] = v[:VENTANA]

    def peso(p):
        return sum(PESO.get(i["veredicto"], 1.0) for i in por[p])

    def ultimo_fallo(p):
        return min((i["_pos"] for i in por[p] if PESO.get(i["veredicto"], 1.0) > 0),
                   default=len(intentos) + 1)

    con_fallo = [p for p in por if peso(p) > 0]
    if con_fallo:
        eleg = min(con_fallo, key=lambda p: (-peso(p), ultimo_fallo(p), p))
        errores = sorted({e for i in por[eleg] for e in i.get("errores", [])})
        motivo = (f"{peso(eleg):g} de peso de fallo en los últimos {len(por[eleg])} intentos de {eleg}"
                  + (f"; errores típicos: {', '.join(errores)}" if errores else ""))
    else:
        eleg = min(por, key=lambda p: (len(por[p]), p))
        motivo = (f"sin fallos recientes; {eleg} es la menos practicada ({len(por[eleg])} intentos)"
                  if por[eleg] else "sin historial: se empieza por " + eleg)
    hist = por[eleg]
    nivel = hist[0]["nivel"] if hist else 1
    ultimos = [i["veredicto"] for i in hist[:2]]
    if len(ultimos) == 2 and all(v == "correcto" for v in ultimos):
        nivel = min(5, nivel + 1)
    elif len(ultimos) == 2 and all(v == "incorrecto" for v in ultimos):
        nivel = max(1, nivel - 1)
    trampas = ()
    if nivel >= 3 and len(ultimos) == 2 and all(v == "correcto" for v in ultimos) \
            and plantillas[eleg].trampas:
        trampas = (plantillas[eleg].trampas[0],)
    return {"plantilla": eleg, "nivel": nivel, "trampas": trampas, "motivo": motivo}
