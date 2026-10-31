# SPDX-License-Identifier: MIT
"""Cables y uniones explícitos (CI-4 A4, §6.3 y §7.2).

En el modelo canónico (P8) la conexión *es* el nombre de red: dos pines están
unidos si comparten red. El **cable explícito** es la otra mitad que pide
§3.8.1: el documento geométrico lleva los **tramos** ortogonales que se dibujan
y las **uniones** (puntos) donde dos o más tramos se juntan de verdad, de modo
que la conectividad se puede **deducir de la geometría** y comprobar que
coincide con la del netlist.

Reglas de §6.3(b): un cruce **sin** unión no conecta —dos cables pueden
cruzarse sin tocarse—; solo los extremos de un tramo y las uniones explícitas
unen. :func:`comprueba_conectividad` es la regla (c): si la conectividad
deducida de la geometría no coincide con la del circuito, se denuncia
``SCHEMATIC_NET_MISMATCH`` nombrando las dos redes en conflicto.

Todo es geometría pura (enteros de rejilla): nada de Qt ni de E/S, y nada del
convenio de tierra, que decide el llamador.
"""

from __future__ import annotations

Punto = tuple[int, int]

__all__ = ["cables_de_redes", "comprueba_conectividad", "grupos_de"]


# -- enrutado --------------------------------------------------------------------------
def _punto(v) -> Punto:
    return (int(v[0]), int(v[1]))


def _tramos(a: Punto, b: Punto):
    """Tramos ortogonales de ``a`` a ``b``: uno si están alineados, si no un codo.

    El codo va primero en horizontal (``(bx, ay)``): es determinista y siempre
    entero, así que el dibujo no depende de ningún flotante.
    """
    if a == b:
        return []
    if a[0] == b[0] or a[1] == b[1]:
        return [(a, b)]
    codo = (b[0], a[1])
    return [(a, codo), (codo, b)]


def cables_de_redes(redes: dict[str, list]) -> tuple[list[dict], list[list[int]]]:
    """Tramos y uniones de cada red, a partir de los anclajes de sus pines.

    ``redes`` es ``{red: [(x, y), …]}`` (los anclajes de los pines de esa red,
    sin la tierra, que se dibuja con símbolos). Cada red se recorre en una
    cadena que visita todos sus puntos ordenados; los puntos interiores llevan
    tramo a los dos lados, así que son **uniones** (un punto = conecta). Una red
    con menos de dos pines no dibuja cable.
    """
    puntos_de = {red: sorted({_punto(p) for p in redes[red]}) for red in sorted(redes)}
    por_red = {red: _cadena(pts) for red, pts in puntos_de.items() if len(pts) >= 2}
    # Si dos redes acaban unidas (pines alternados en la misma fila: la unión de una
    # cae sobre el cable de la otra), las redes en conflicto se reencaminan por un
    # raíl horizontal propio bajo todo el dibujo, con bajadas verticales. Las demás
    # conservan su trazado (auditoría 2026-10-17: 3 R en paralelo fallaban).
    todos = [p for pts in puntos_de.values() for p in pts]
    fondo = max((p[1] for p in todos), default=0)
    techo = min((p[1] for p in todos), default=0)
    abajo = arriba = 0
    con_rail: set[str] = set()
    for _ in range(4 * len(por_red) + 4):
        malas = _en_conflicto(por_red, puntos_de)
        if not malas:
            break
        # primero las que aún van en cadena: su codo puede caer en un pin ajeno
        red = sorted(malas, key=lambda r: (r in con_rail, r))[0]
        con_rail.add(red)
        # un raíl nuevo por debajo o por encima de todo: el que deje menos conflictos
        candidatos = []
        for j in range(1, 5):
            candidatos.append((abajo + j, 0, _por_rail(puntos_de[red], fondo + 2 * (abajo + j))))
            candidatos.append((0, arriba + j, _por_rail(puntos_de[red], techo - 2 * (arriba + j))))
        da, dr, mejor = min(candidatos, key=lambda c: len(
            _en_conflicto({**por_red, red: c[2]}, puntos_de)))
        abajo, arriba = max(abajo, da), max(arriba, dr)
        por_red[red] = mejor
    cables: list[dict] = []
    uniones: list[list[int]] = []
    for red in sorted(por_red):
        cs, us = por_red[red]
        cables += cs
        for u in us:
            if u not in uniones:
                uniones.append(u)
    return cables, uniones


def _cadena(puntos: list[Punto]) -> tuple[list[dict], list[list[int]]]:
    """La red como cadena por sus puntos ordenados: los interiores son uniones."""
    cables = [{"de": [u[0], u[1]], "a": [v[0], v[1]]}
              for a, b in zip(puntos, puntos[1:]) for u, v in _tramos(a, b)]
    return cables, [[p[0], p[1]] for p in puntos[1:-1]]


def _por_rail(puntos: list[Punto], y: int) -> tuple[list[dict], list[list[int]]]:
    """Bajada vertical de cada pin a un raíl horizontal en ``y``. El raíl se parte
    en tramos entre bajadas consecutivas: cada pin queda unido por extremos de
    tramo, y solo se marcan uniones donde se juntan tres tramos."""
    xs = sorted({p[0] for p in puntos})
    cables = [{"de": [p[0], p[1]], "a": [p[0], y]} for p in puntos if p[1] != y]
    cables += [{"de": [a, y], "a": [b, y]} for a, b in zip(xs, xs[1:])]
    uniones = [[x, y] for x in xs[1:-1]]
    return cables, uniones


def _en_conflicto(por_red: dict, puntos_de: dict) -> set[str]:
    """Redes cuyos pines la geometría no deja como en el netlist."""
    cables = [c for cs, _ in por_red.values() for c in cs]
    uniones = [u for _, us in por_red.values() for u in us]
    raiz = grupos_de(cables, uniones)
    dueno: dict[Punto, str] = {}
    malas: set[str] = set()
    for red, pts in puntos_de.items():
        raices = {raiz.get(p, p) for p in pts}
        if len(raices) > 1:
            malas.add(red)
        for r in raices:
            if r in dueno and dueno[r] != red:
                malas |= {red, dueno[r]}
            dueno.setdefault(r, red)
    return malas


# -- conectividad deducida de la geometría ---------------------------------------------
def _contiene(seg: dict, p: Punto) -> bool:
    """¿El punto ``p`` cae sobre el tramo (extremos incluidos)?"""
    ax, ay = _punto(seg["de"])
    bx, by = _punto(seg["a"])
    if ax == bx:
        return p[0] == ax and min(ay, by) <= p[1] <= max(ay, by)
    if ay == by:
        return p[1] == ay and min(ax, bx) <= p[0] <= max(ax, bx)
    return False


def grupos_de(cables: list[dict], uniones: list) -> dict[Punto, Punto]:
    """Raíz de cada punto: los pines con la misma raíz están unidos por cables.

    Los tramos unen sus dos extremos. Una **unión** une todo tramo que pase por
    ella (extremo o interior): es la regla «punto = conecta». Dos tramos que se
    cruzan sin unión **no** se unen (cada punto queda en su propio grupo).
    """
    padre: dict[Punto, Punto] = {}

    def find(x: Punto) -> Punto:
        padre.setdefault(x, x)
        r = x
        while padre[r] != r:
            r = padre[r]
        while padre[x] != r:
            padre[x], x = r, padre[x]
        return r

    def union(a: Punto, b: Punto) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            padre[rb] = ra

    for c in cables:
        union(_punto(c["de"]), _punto(c["a"]))
    for u in uniones:
        j = _punto(u)
        find(j)
        for c in cables:
            if _contiene(c, j):
                union(j, _punto(c["de"]))
    return {x: find(x) for x in list(padre)}


def comprueba_conectividad(cables: list[dict], uniones: list,
                           anclas: dict[str, Punto],
                           red_de_pin: dict[str, str]) -> list[str]:
    """Errores de §6.3(c): la geometría y el netlist no dicen lo mismo.

    ``anclas`` es ``{"R1.1": (x, y)}`` y ``red_de_pin`` ``{"R1.1": "N1"}`` (sin
    la tierra, que no dibuja cables). Dos pines de la **misma** red que no
    quedan unidos, o dos de **redes distintas** que la geometría une, producen
    un ``SCHEMATIC_NET_MISMATCH`` con las dos redes en conflicto.
    """
    raiz = grupos_de(cables, uniones)

    def grupo(pin: str) -> Punto:
        p = _punto(anclas[pin])
        return raiz.get(p, p)

    pines = sorted(red_de_pin)
    fallos: list[str] = []
    for i, a in enumerate(pines):
        for b in pines[i + 1:]:
            misma = red_de_pin[a] == red_de_pin[b]
            unidos = grupo(a) == grupo(b)
            if misma and not unidos:
                fallos.append(
                    f"SCHEMATIC_NET_MISMATCH: {a} y {b} comparten la red "
                    f"{red_de_pin[a]!r} pero la geometría no los une")
            elif unidos and not misma:
                fallos.append(
                    f"SCHEMATIC_NET_MISMATCH: {a} ({red_de_pin[a]!r}) y "
                    f"{b} ({red_de_pin[b]!r}) están unidos por cables pero "
                    "van a redes distintas")
    return fallos
