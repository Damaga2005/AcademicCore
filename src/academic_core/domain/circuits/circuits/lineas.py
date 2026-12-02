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


def con_distorsion(circuito: Circuit) -> list:
    """Las líneas con pérdidas y distorsión (R/L ≠ G/C): Branin no es exacto."""
    from academic_core.domain.circuits.mna.linea import parametros
    return sorted(c.ref for c in circuito.components
                  if c.type.upper() == "Z" and not parametros(c).sin_distorsion)


def celdas_auto(circuito: Circuit, h: Decimal) -> int:
    """Tramos por línea con distorsión para el transitorio: hasta
    `TRAMOS_POR_DEFECTO`, sin pasar de TD/(2h) (el doble de tramos, la
    comprobación, sigue teniendo retardos ≥ h, que Branin exige) y, si TD es
    múltiplo de h, con TD/(2n) también múltiplo de h: así ni los n tramos ni los
    2n interpolan su historia (interpolar en cada tramo acumula el error). Al
    menos 1."""
    from academic_core.domain.circuits.mna.linea import parametros
    tds = [parametros(c).td for c in circuito.components
           if c.type.upper() == "Z" and not parametros(c).sin_distorsion]
    if not tds:
        return TRAMOS_POR_DEFECTO
    tope = max(1, min(TRAMOS_POR_DEFECTO,
                      int((min(tds) / (2 * h)).to_integral_value(rounding="ROUND_FLOOR"))))
    pasos = [td / h for td in tds]
    if all(p == p.to_integral_value() for p in pasos):
        for n in range(tope, 0, -1):
            if all(int(p) % (2 * n) == 0 for p in pasos):
                return n
    return tope


#: tramos por defecto de una línea con distorsión (ver `en_celdas`)
TRAMOS_POR_DEFECTO = 8


def en_celdas(circuito: Circuit, n: int, solo: set | None = None) -> tuple:
    """El circuito con cada línea con distorsión (o las de `solo`) partida en `n`
    tramos **sin pérdidas** (retardo TD/n, Z0) con las pérdidas concentradas
    entre ellos: R/2n en serie a cada lado de cada tramo y la conductancia G/n en
    cada unión (G/2n en los extremos). Es el modelo «línea sin pérdidas más
    pérdidas concentradas»: el frente de onda viaja con el retardo exacto (los
    tramos van por Branin, sin la oscilación de Gibbs de una escalera LC) y el
    error es el de concentrar las pérdidas, O(1/n²) en (αℓ)². Quien lo use
    compara con 2n (`sim_transitorio.corre_tran`). Si los retornos de los puertos
    son redes distintas, un transformador 1:1 aísla el puerto 2. Devuelve
    (circuito, redes internas)."""
    from academic_core.domain.circuits.mna.linea import parametros
    if n < 1:
        raise ValueError("n ≥ 1")
    usados = {c.ref.upper() for c in circuito.components}
    redes = set(circuito.nets)
    internas: set = set()
    out = Circuit(f"{circuito.name}+tramos{n}")
    ohm, uno, segundo = parse_unit("ohm"), parse_unit("1"), parse_unit("s")
    objetivo = set(con_distorsion(circuito)) if solo is None else set(solo)
    for c in circuito.components:
        if c.type.upper() != "Z" or c.ref not in objetivo:
            out.add(c)
            continue
        p = parametros(c)
        a1, a2, b1, b2 = c.pins["1"], c.pins["2"], c.pins["3"], c.pins["4"]
        fin = b1
        if a2 != b2:
            fin = _red_libre(redes, f"{c.ref}_p2")
            internas.add(fin)
            out.add(Component(_libre(usados, "T"), "T", Quantity(Decimal(1), uno),
                              {"1": fin, "2": a2, "3": b1, "4": b2}, {},
                              {"linea": c.ref, "modelo": "aislamiento del puerto 2"}))
        meta = {"linea": c.ref, "modelo": f"{n} tramos sin pérdidas y pérdidas concentradas"}

        def nueva():
            red = _red_libre(redes, f"{c.ref}_tramo")
            internas.add(red)
            return red
        r_media, g_tramo = p.r / (2 * n), p.g / n
        izq = a1
        uniones = [a1]
        for k in range(n):
            ultimo = k == n - 1
            ent = izq
            if r_media > 0:
                ent = nueva()
                out.add(Component(_libre(usados, "R"), "R", Quantity(r_media, ohm),
                                  {"1": izq, "2": ent}, {}, dict(meta)))
            sal = nueva() if (r_media > 0 or not ultimo) else fin
            out.add(Component(_libre(usados, "Z"), "Z", None,
                              {"1": ent, "2": a2, "3": sal, "4": a2},
                              {"Z0": Quantity(p.z0, ohm), "TD": Quantity(p.td / n, segundo)},
                              dict(meta)))
            der = sal
            if r_media > 0:
                der = fin if ultimo else nueva()
                out.add(Component(_libre(usados, "R"), "R", Quantity(r_media, ohm),
                                  {"1": sal, "2": der}, {}, dict(meta)))
            uniones.append(der)
            izq = der
        if g_tramo > 0:
            for k, nodo in enumerate(uniones):
                frac = Decimal(1) if 0 < k < n else Decimal(1) / 2
                out.add(Component(_libre(usados, "R"), "R", Quantity(1 / (g_tramo * frac), ohm),
                                  {"1": nodo, "2": a2}, {}, dict(meta)))
    return out, internas


__all__ = ["TRAMOS_POR_DEFECTO", "con_distorsion", "celdas_auto", "en_celdas", "en_continua",
           "tiene_lineas"]
