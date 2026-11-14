# SPDX-License-Identifier: MIT
"""§6.9 (ola 53): colocar las etiquetas del esquema sin solaparlas.

Cada pieza pide sitio para su etiqueta (la referencia y, debajo o al lado, el
valor). La petición trae varias **posiciones candidatas**, cada una un grupo
de cajas (una por línea de texto); la primera es la de siempre, así que si no
choca nada el dibujo no cambia. Los **obstáculos** son cajas fijas (el cuerpo
de cada pieza, los nombres de red).

El método es voraz y determinista:

1. En el orden de las peticiones, cada etiqueta toma la candidata con menos
   área solapada (con obstáculos, con las ya colocadas y fuera del marco); en
   empate, la de menor índice.
2. Hasta ``REPASOS`` pasadas más (se para antes si ninguna se mueve): cada etiqueta, mirando ya a **todas** las
   demás, cambia de candidata solo si eso baja estrictamente su coste.

3. Si aún queda solape, las etiquetas se agrupan por **interacción** (dos
   interactúan si alguna candidata de una toca alguna de la otra). Cada grupo
   con solape y con a lo sumo ``LIMITE_EXHAUSTIVO`` combinaciones se resuelve
   **probándolas todas**: en ese grupo el resultado es el óptimo (menor área
   solapada; en empate, se queda lo del voraz y después el orden de índices).

Lo que **no** promete: el óptimo en un grupo con más combinaciones que el
límite (ahí queda lo del voraz), ni que no quede ningún solape cuando no hay
sitio libre. Las
cajas son las del texto según las métricas de la fuente, no los píxeles de
cada glifo.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

Caja = tuple[float, float, float, float]          # x0, y0, x1, y1 (x0 <= x1, y0 <= y1)

REPASOS = 20
LIMITE_EXHAUSTIVO = 4096


@dataclass(frozen=True)
class Peticion:
    clave: str
    candidatas: tuple[tuple[Caja, ...], ...]       # la primera es la de siempre


def solape(a: Caja, b: Caja) -> float:
    """Área de la intersección de dos cajas (0 si solo se tocan)."""
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    return w * h if w > 0 and h > 0 else 0.0


def _fuera(c: Caja, marco: Caja | None) -> float:
    if marco is None:
        return 0.0
    return (c[2] - c[0]) * (c[3] - c[1]) - solape(c, marco)


class _Rejilla:
    """Índice por celdas: cada caja se apunta en las celdas que toca."""

    def __init__(self, celda: float) -> None:
        self.celda = celda
        self.celdas: dict[tuple[int, int], list[tuple[str | None, Caja]]] = {}

    def _rango(self, c: Caja):
        k = self.celda
        for i in range(int(c[0] // k), int(c[2] // k) + 1):
            for j in range(int(c[1] // k), int(c[3] // k) + 1):
                yield i, j

    def pon(self, dueno: str | None, c: Caja) -> None:
        for ij in self._rango(c):
            self.celdas.setdefault(ij, []).append((dueno, c))

    def quita(self, dueno: str, c: Caja) -> None:
        for ij in self._rango(c):
            lista = self.celdas.get(ij)
            if lista is not None:
                lista.remove((dueno, c))

    def cerca(self, c: Caja, salvo: str | None = None) -> list[Caja]:
        vistas: dict[tuple, Caja] = {}
        for ij in self._rango(c):
            for dueno, d in self.celdas.get(ij, ()):
                if salvo is None or dueno != salvo:
                    vistas[(dueno, id(d))] = d
        return list(vistas.values())


def _coste(grupo: Sequence[Caja], rejilla: _Rejilla, marco: Caja | None,
           salvo: str | None = None) -> float:
    return sum(_fuera(c, marco) + sum(solape(c, f) for f in rejilla.cerca(c, salvo))
               for c in grupo)


def coloca(peticiones: Sequence[Peticion], obstaculos: Sequence[Caja] = (),
           marco: Caja | None = None) -> dict[str, int]:
    """Índice de la candidata elegida para cada petición (ver el docstring del módulo)."""
    elegida = voraz(peticiones, obstaculos, marco)
    return _exhaustivo(peticiones, elegida, tuple(obstaculos), marco)


def _exhaustivo(peticiones, elegida, obst, marco):
    import itertools
    pets = list(peticiones)
    n = len(pets)
    todas = [[c for g in p.candidatas for c in g] for p in pets]
    lados = sorted(max(c[2] - c[0], c[3] - c[1]) for t in todas for c in t)
    rej = _Rejilla(max(8.0, 2 * lados[len(lados) // 2]) if lados else 64.0)
    num = {p.clave: i for i, p in enumerate(pets)}
    for i, t in enumerate(todas):
        for c in t:
            rej.pon(pets[i].clave, c)
    vecinos: list[set[int]] = [set() for _ in range(n)]
    for i, t in enumerate(todas):
        for c in t:
            for ij in rej._rango(c):
                for dueno, d in rej.celdas.get(ij, ()):
                    j = num[dueno]
                    if j != i and j not in vecinos[i] and solape(c, d) > 0:
                        vecinos[i].add(j)
                        vecinos[j].add(i)
    rej_o = _Rejilla(rej.celda)
    for k, o in enumerate(obst):
        rej_o.pon(f"\0obstáculo {k}", tuple(o))
    propio = [[sum(_fuera(c, marco) + sum(solape(c, o) for o in rej_o.cerca(c)) for c in g)
               for g in p.candidatas] for p in pets]

    def total(idx, asig):
        t = sum(propio[i][asig[i]] for i in idx)
        for a, i in enumerate(idx):
            gi = pets[i].candidatas[asig[i]]
            for j in idx[a + 1:]:
                if j in vecinos[i]:
                    gj = pets[j].candidatas[asig[j]]
                    t += sum(solape(x, y) for x in gi for y in gj)
        return t

    actual = [elegida[p.clave] for p in pets]
    visto = [False] * n
    for i0 in range(n):
        if visto[i0]:
            continue
        grupo, pila = [], [i0]
        visto[i0] = True
        while pila:
            i = pila.pop()
            grupo.append(i)
            for j in vecinos[i]:
                if not visto[j]:
                    visto[j] = True
                    pila.append(j)
        grupo.sort()
        if total(grupo, actual) <= 0:
            continue
        combis = 1
        for i in grupo:
            combis *= len(pets[i].candidatas)
        if combis > LIMITE_EXHAUSTIVO:
            continue
        mejor = tuple(actual[i] for i in grupo)
        mejor_t = total(grupo, actual)
        prueba = list(actual)
        for combo in itertools.product(*(range(len(pets[i].candidatas)) for i in grupo)):
            for i, k in zip(grupo, combo):
                prueba[i] = k
            t = total(grupo, prueba)
            if t < mejor_t - 1e-9:
                mejor, mejor_t = combo, t
        for i, k in zip(grupo, mejor):
            actual[i] = k
    return {p.clave: actual[i] for i, p in enumerate(pets)}


def voraz(peticiones: Sequence[Peticion], obstaculos: Sequence[Caja] = (),
          marco: Caja | None = None) -> dict[str, int]:
    """Pasos 1 y 2 del módulo (sin la búsqueda exhaustiva)."""
    vistos: set[str] = set()
    lados: list[float] = []
    for pet in peticiones:
        if not pet.candidatas:
            raise ValueError(f"la etiqueta {pet.clave} no tiene ninguna posición candidata")
        if pet.clave in vistos:
            raise ValueError(f"etiqueta repetida: {pet.clave}")
        vistos.add(pet.clave)
        for grupo in pet.candidatas:
            for c in grupo:
                if c[0] > c[2] or c[1] > c[3]:
                    raise ValueError(f"caja mal formada en {pet.clave}: {c}")
                lados.append(max(c[2] - c[0], c[3] - c[1]))
    lados.sort()
    rejilla = _Rejilla(max(8.0, 2 * lados[len(lados) // 2]) if lados else 64.0)
    for i, o in enumerate(obstaculos):
        rejilla.pon(f"\0obstáculo {i}", tuple(o))   # dueño propio: dos iguales cuentan dos
    elegida: dict[str, int] = {}
    for pet in peticiones:
        costes = [_coste(g, rejilla, marco) for g in pet.candidatas]
        k = min(range(len(costes)), key=lambda i: (costes[i], i))
        elegida[pet.clave] = k
        for c in pet.candidatas[k]:
            rejilla.pon(pet.clave, c)
    for _ in range(REPASOS):
        movida = False
        for pet in peticiones:
            yo = pet.clave
            costes = [_coste(g, rejilla, marco, salvo=yo) for g in pet.candidatas]
            ahora = costes[elegida[yo]]
            k = min(range(len(costes)), key=lambda i: (costes[i], i))
            if costes[k] < ahora:
                for c in pet.candidatas[elegida[yo]]:
                    rejilla.quita(yo, c)
                for c in pet.candidatas[k]:
                    rejilla.pon(yo, c)
                elegida[yo] = k
                movida = True
        if not movida:
            break
    return elegida


def solape_total(peticiones: Sequence[Peticion], elegida: dict[str, int],
                 obstaculos: Sequence[Caja] = ()) -> float:
    """Suma de los solapes etiqueta-obstáculo y etiqueta-etiqueta (cada par una vez)."""
    grupos = [pet.candidatas[elegida[pet.clave]] for pet in peticiones]
    total = 0.0
    for i, g in enumerate(grupos):
        for c in g:
            total += sum(solape(c, o) for o in obstaculos)
            for h in grupos[i + 1:]:
                total += sum(solape(c, d) for d in h)
    return total


__all__ = ["Caja", "LIMITE_EXHAUSTIVO", "Peticion", "REPASOS", "coloca", "solape",
           "solape_total", "voraz"]
