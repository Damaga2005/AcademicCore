# SPDX-License-Identifier: MIT
"""Lo que se pregunta de un grafo dibujado: grados, si se puede recorrer sin levantar el lápiz (Euler) y si se pinta con dos colores."""

from __future__ import annotations

from collections import Counter

from academic_core.domain.circuits.mathlab.grafos import Grafo, _error, componentes
from academic_core.domain.circuits.mathlab.trace import Trace


def grados(G: Grafo) -> dict[str, int]:
    """Un lazo cuenta dos veces."""
    cuenta = Counter({n: 0 for n in G.nodos})
    for a, b, _w in G.aristas:
        cuenta[a] += 1
        cuenta[b] += 1
    return dict(cuenta)


def _recorre(G: Grafo, inicio: str) -> list[str]:
    """Hierholzer: se avanza mientras quedan aristas y, al atascarse, se retrocede."""
    libres = {n: [] for n in G.nodos}
    for i, (a, b, _w) in enumerate(G.aristas):
        libres[a].append((b, i))
        if not G.dirigido and a != b:
            libres[b].append((a, i))
    for lista in libres.values():
        lista.reverse()
    usadas, pila, camino = set(), [inicio], []
    while pila:
        u = pila[-1]
        while libres[u] and libres[u][-1][1] in usadas:
            libres[u].pop()
        if libres[u]:
            v, i = libres[u].pop()
            usadas.add(i)
            pila.append(v)
        else:
            camino.append(pila.pop())
    return camino[::-1]


def _gasta_todas(G: Grafo, camino: list[str]) -> bool:
    def par(a: str, b: str):
        return (a, b) if G.dirigido else tuple(sorted((a, b)))
    return Counter(par(a, b) for a, b in zip(camino, camino[1:])) == Counter(par(a, b) for a, b, _w in G.aristas)


def euler(G: Grafo, trace: Trace) -> dict[str, str]:
    if not G.aristas:
        raise _error("BAD_INPUT", "el grafo no tiene aristas")
    trace.metodo("grafo.euler", "Se cuentan las aristas que llegan a cada vértice",
                 why="cada vez que se pasa por un vértice se gastan dos aristas, una para entrar y otra para salir: solo pueden sobrar en el primero y en el último")
    gr = grados(G)
    con_aristas = [n for n in G.nodos if gr[n]]
    unido = sum(1 for c in componentes(G) if any(n in con_aristas for n in c)) == 1
    if G.dirigido:
        saldo = {n: sum(a == n for a, _b, _w in G.aristas) - sum(b == n for _a, b, _w in G.aristas) for n in G.nodos}
        raros = [n for n in G.nodos if saldo[n]]
        ciclo, camino = not raros, sorted(saldo[n] for n in raros) == [-1, 1]
        inicio = next((n for n in raros if saldo[n] == 1), con_aristas[0])
        cuenta = {"Salen menos entran": ", ".join(f"{n}: {saldo[n]}" for n in G.nodos)}
    else:
        raros = [n for n in G.nodos if gr[n] % 2]
        ciclo, camino = not raros, len(raros) == 2
        inicio = raros[0] if raros else con_aristas[0]
        cuenta = {"Grados": ", ".join(f"{n}: {gr[n]}" for n in G.nodos), "De grado impar": ", ".join(raros) or "ninguno"}
    trace.regla("grafo.cuenta", "; ".join(f"{k}: {v}" for k, v in cuenta.items()))
    if unido and (ciclo or camino):
        ruta = _recorre(G, inicio)
        if not _gasta_todas(G, ruta) or (ruta[0] == ruta[-1]) != ciclo:
            raise _error("DISCREPANT", "el recorrido escrito no pasa una vez por cada arista")
        trace.verificacion("grafo.gasta_todas", f"el recorrido pasa una sola vez por cada una de las {len(G.aristas)} aristas")
        return {"Euleriano": "sí: se recorren todas las aristas y se vuelve al principio" if ciclo else "no, pero hay un camino que pasa una vez por cada arista",
                "Circuito" if ciclo else "Camino": " → ".join(ruta), **cuenta}
    # si no se puede, se comprueba que el algoritmo tampoco lo encuentra saliendo de ningún sitio
    if any(_gasta_todas(G, _recorre(G, n)) for n in con_aristas):
        raise _error("DISCREPANT", "los grados dicen que no y sin embargo hay un recorrido")
    return {"Euleriano": "no: " + ("el grafo está en trozos separados" if not unido else f"hay {len(raros)} vértices {'donde no entran tantas como salen' if G.dirigido else 'de grado impar'}, y tampoco hay camino"), **cuenta}


def dos_colores(G: Grafo, trace: Trace) -> dict[str, str]:
    """Bipartito: dos grupos sin aristas por dentro, o un ciclo de longitud impar que lo impide."""
    trace.metodo("grafo.bipartito", "Se pinta un vértice, sus vecinos del otro color, y así", why="si dos vecinos acaban del mismo color hay un ciclo de longitud impar y no se puede")
    color: dict[str, int] = {}
    sin_sentido = Grafo(G.nodos, G.aristas, False)
    padre: dict[str, str | None] = {}
    for raiz in G.nodos:
        if raiz in color:
            continue
        color[raiz], padre[raiz], cola = 0, None, [raiz]
        for u in cola:
            for v, _w in sin_sentido.vecinos(u):
                if v not in color:
                    color[v], padre[v] = 1 - color[u], u
                    cola.append(v)
                elif color[v] == color[u]:
                    def sube(n):
                        out = [n]
                        while padre[out[-1]] is not None:
                            out.append(padre[out[-1]])
                        return out
                    a, b = sube(u), sube(v)
                    comun = next(n for n in a if n in b)
                    ciclo = a[:a.index(comun) + 1][::-1] + b[:b.index(comun)]
                    parejas = {frozenset((x, y)) for x, y, _w in G.aristas}
                    if len(ciclo) % 2 == 0 or any(frozenset((x, y)) not in parejas for x, y in zip(ciclo, [*ciclo[1:], ciclo[0]])):
                        raise _error("DISCREPANT", "el ciclo impar encontrado no lo es")
                    return {"Bipartito": "no", "Ciclo impar": " → ".join([*ciclo, ciclo[0]])}
    grupos = [[n for n in G.nodos if color[n] == c] for c in (0, 1)]
    if any(color[a] == color[b] for a, b, _w in G.aristas):
        raise _error("DISCREPANT", "queda una arista dentro de un grupo")
    trace.verificacion("grafo.sin_aristas_dentro", "ninguna arista une dos vértices del mismo grupo")
    return {"Bipartito": "sí", "Grupos": " y ".join("{" + ", ".join(g) + "}" for g in grupos)}


__all__ = ["dos_colores", "euler", "grados"]
