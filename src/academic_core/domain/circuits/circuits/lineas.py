# SPDX-License-Identifier: MIT
"""CI-6 §8.13: la línea de transmisión `Z` en los análisis de continua.

`en_continua(circuito)` devuelve el circuito con cada línea sustituida por su
equivalente **exacto** en continua (ω = 0; `mna.linea.abcd`), hecho con
piezas que todos los motores de continua conocen (CI-1, `sim_op`,
sensibilidad, Monte Carlo, peor caso):

* sin pérdidas: A = D = 1, B = C = 0, el **transformador ideal 1:1** (T);
* con pérdidas: el π de resistencias de su ABCD real, serie ``B`` y paralelo
  ``(A − 1)/B`` a cada lado (con G = 0, solo la serie R; con R = 0, solo la
  conductancia G), más un **transformador 1:1** que aísla el puerto 2 cuando
  sus retornos (pines 2 y 4) son redes distintas: el π es de tres terminales y
  la línea de cuatro.

Comprobación (pruebas): la ABCD del sustituto coincide con la de la línea en
ω = 0, y el OP con la línea coincide con el de la forma cerrada.
"""

from __future__ import annotations

from decimal import Decimal

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.units import Quantity, parse_unit


def tiene_lineas(circuito: Circuit) -> list:
    return sorted(c.ref for c in circuito.components if c.type.upper() == "Z")


def _libre(usados: set, letra: str, desde: int = 9100) -> str:
    k = desde
    while f"{letra}{k}".upper() in usados:
        k += 1
    usados.add(f"{letra}{k}".upper())
    return f"{letra}{k}"


def _red_libre(redes: set, base: str) -> str:
    k = 0
    while f"{base}_{k}" in redes:
        k += 1
    redes.add(f"{base}_{k}")
    return f"{base}_{k}"


def en_continua(circuito: Circuit) -> Circuit:
    """El circuito con cada línea `Z` cambiada por su equivalente en continua."""
    if not tiene_lineas(circuito):
        return circuito
    from academic_core.domain.circuits.math.trig import make_context
    from academic_core.domain.circuits.mna.linea import abcd, parametros
    usados = {c.ref.upper() for c in circuito.components}
    redes = set(circuito.nets)
    out = Circuit(f"{circuito.name}+continua")
    ohm, uno = parse_unit("ohm"), parse_unit("1")
    for c in circuito.components:
        if c.type.upper() != "Z":
            out.add(c)
            continue
        p = parametros(c)
        a1, a2, b1, b2 = c.pins["1"], c.pins["2"], c.pins["3"], c.pins["4"]
        if not p.con_perdidas:
            out.add(Component(_libre(usados, "T"), "T", Quantity(Decimal(1), uno),
                              {"1": a1, "2": a2, "3": b1, "4": b2}, {},
                              {"linea": c.ref, "modelo": "continua sin pérdidas"}))
            continue
        a, b, c_, _d = (z.re for z in abcd(p, Decimal(0), make_context()))
        # el lado 2 del π: el puerto 2 si comparte retorno; si no, una red nueva
        # aislada por un transformador 1:1 hacia el puerto 2
        if a2 == b2:
            x1 = b1
        else:
            x1 = _red_libre(redes, f"{c.ref}_p2")
            out.add(Component(_libre(usados, "T"), "T", Quantity(Decimal(1), uno),
                              {"1": x1, "2": a2, "3": b1, "4": b2}, {},
                              {"linea": c.ref, "modelo": "aislamiento del puerto 2"}))
        meta = {"linea": c.ref, "modelo": "π de continua con pérdidas"}
        if b > 0:
            out.add(Component(_libre(usados, "R"), "R", Quantity(b, ohm),
                              {"1": a1, "2": x1}, {}, dict(meta)))
            g_lado = (a - 1) / b
            if g_lado > 0:
                for nodo in (a1, x1):
                    out.add(Component(_libre(usados, "R"), "R", Quantity(1 / g_lado, ohm),
                                      {"1": nodo, "2": a2}, {}, dict(meta)))
        else:
            # R = 0: A = D = 1, B = 0, C = G: puerto 1 y 2 unidos con la conductancia
            out.add(Component(_libre(usados, "R"), "R", Quantity(1 / c_, ohm),
                              {"1": a1, "2": a2}, {}, dict(meta)))
            out.add(Component(_libre(usados, "T"), "T", Quantity(Decimal(1), uno),
                              {"1": a1, "2": a2, "3": x1, "4": a2}, {},
                              {"linea": c.ref, "modelo": "continua sin caída serie"}))
    return out


__all__ = ["en_continua", "tiene_lineas"]
