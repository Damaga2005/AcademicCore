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
    cables: list[dict] = []
    uniones: list[list[int]] = []
    for red in sorted(redes):
        puntos = sorted({_punto(p) for p in redes[red]})
        if len(puntos) < 2:
            continue
        for a, b in zip(puntos, puntos[1:]):
            for u, v in _tramos(a, b):
                cables.append({"de": [u[0], u[1]], "a": [v[0], v[1]]})
        for p in puntos[1:-1]:
            if [p[0], p[1]] not in uniones:
                uniones.append([p[0], p[1]])
    return cables, uniones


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
