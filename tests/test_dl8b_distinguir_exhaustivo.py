# SPDX-License-Identifier: MIT
"""DL-8b, 2026-12-04 (tercera ronda): ``fsm.verificar_distincion`` y ``fsm.distinguir``
comprobados **exhaustivamente dentro de un alcance finito definido**.

Alcance (todo, sin muestreo):

- máquinas de 1 y 2 estados, con 0 o 1 bit de entrada y 1 bit de salida, Moore y Mealy:
  todas las tablas de transición y de salida;
- todos los pares (a, b) con las mismas entradas: Moore–Moore, Mealy–Mealy y las dos mezclas;
- estado de partida: el primero de cada máquina. Sin pérdida: el conjunto de tablas es
  cerrado por renombrar estados, así que partir del segundo es partir del primero de otra
  máquina enumerada;
- certificados candidatos: **todos** los subconjuntos de pares de estados (rama
  «equivalentes») y **todas** las secuencias de longitud 0 a |Qa|·|Qb| + 1 (rama «secuencia»).

Oráculo (semántica por fuerza bruta, escrito aquí): una secuencia distingue si cambia la
salida observada (Moore: la del estado alcanzado; Mealy o mezcla: la del último paso). Si dos
estados se distinguen, la secuencia más corta pasa por pares distintos antes del último paso,
así que mide como mucho |Qa|·|Qb| (palomar): enumerar hasta ahí decide la equivalencia.

Se comprueba: ``acepta(P)`` ⇒ equivalentes; si son equivalentes, se acepta el conjunto de
pares alcanzables; ``acepta(s)`` ⇔ s distingue y su longitud es la mínima; y ``distinguir`` da
``None`` exactamente si son equivalentes y, si no, una secuencia de longitud mínima.

Fuera de este alcance (más estados, más bits): la demostración mecanizada en Coq de
``formal/coq/Distinguir.v`` (``test_dl8b_distinguir_coq.py``), sobre un modelo del
comprobador cuya igualdad con el código Python se contrasta, no se demuestra.
"""

from __future__ import annotations

from itertools import chain, combinations, product

import pytest

from academic_core.domain.digital.seq import fsm as F


def _maquinas(tipo: str, bits_entrada: int):
    entradas = ("I",) if bits_entrada else ()
    nc = 1 << bits_entrada
    for n in (1, 2):
        estados = tuple(f"S{i}" for i in range(n))
        claves = [(e, c) for e in estados for c in range(nc)]
        for destinos in product(estados, repeat=len(claves)):
            sig = dict(zip(claves, destinos, strict=True))
            if tipo == "moore":
                salidas = (dict(zip(estados, o, strict=True))
                           for o in product("01", repeat=n))
            else:
                salidas = (dict(zip(claves, o, strict=True))
                           for o in product("01", repeat=len(claves)))
            for sal in salidas:
                yield F.FSM(tipo, entradas, ("Z",), estados, estados[0], sig, sal)


def _distingue(a, b, s) -> bool:
    x, y = a.inicial, b.inicial
    if a.tipo == b.tipo == "moore":
        for c in s:
            x, y = a.siguiente[(x, c)], b.siguiente[(y, c)]
        return a.salida[x] != b.salida[y]
    if not s:
        return False
    for c in s[:-1]:
        x, y = a.siguiente[(x, c)], b.siguiente[(y, c)]
    ox = a.salida[x] if a.tipo == "moore" else a.salida[(x, s[-1])]
    oy = b.salida[y] if b.tipo == "moore" else b.salida[(y, s[-1])]
    return ox != oy


def _alcanzables(a, b):
    vistos, pila = {(a.inicial, b.inicial)}, [(a.inicial, b.inicial)]
    while pila:
        x, y = pila.pop()
        for c in range(a.n_comb):
            p = (a.siguiente[(x, c)], b.siguiente[(y, c)])
            if p not in vistos:
                vistos.add(p)
                pila.append(p)
    return frozenset(vistos)


_CASOS = [(ta, tb, k) for k in (0, 1) for ta in ("moore", "mealy") for tb in ("moore", "mealy")]


@pytest.mark.parametrize(("ta", "tb", "k"), _CASOS)
def test_comprobador_y_distinguir_exhaustivo(ta, tb, k):
    nc = 1 << k
    maq_a, maq_b = list(_maquinas(ta, k)), list(_maquinas(tb, k))
    hasta = 2 * 2 + 1                          # |Qa|·|Qb| + 1 con 2 estados
    secuencias = {L: list(product(range(nc), repeat=L)) for L in range(hasta + 1)}
    cuenta = {"pares": 0, "equivalentes": 0, "certificados": 0, "secuencias": 0}
    for a in maq_a:
        for b in maq_b:
            cuenta["pares"] += 1
            dist = {L: [s for s in secuencias[L] if _distingue(a, b, s)]
                    for L in range(hasta + 1)}
            m = next((L for L in range(hasta + 1) if dist[L]), None)
            equivalentes = m is None
            assert m is None or m <= len(a.estados) * len(b.estados)   # el palomar
            # rama «equivalentes»: todos los subconjuntos de pares
            todos = [(x, y) for x in a.estados for y in b.estados]
            for P in chain.from_iterable(combinations(todos, r) for r in range(len(todos) + 1)):
                cuenta["certificados"] += 1
                if F.verificar_distincion(a, b, a.inicial, b.inicial, None, frozenset(P)):
                    assert equivalentes, (a, b, P)
            assert not F.verificar_distincion(a, b, a.inicial, b.inicial, None, None)
            if equivalentes:
                cuenta["equivalentes"] += 1
                assert F.verificar_distincion(a, b, a.inicial, b.inicial, None,
                                              _alcanzables(a, b))
            # rama «secuencia»: todas las secuencias hasta la cota
            for L in range(hasta + 1):
                for s in secuencias[L]:
                    cuenta["secuencias"] += 1
                    acepta = F.verificar_distincion(a, b, a.inicial, b.inicial, list(s), None)
                    assert acepta == (s in dist[L] and L == m), (a, b, s, m)
            # la búsqueda
            r = F.distinguir(a, b)
            if equivalentes:
                assert r is None
            else:
                assert r is not None and len(r) == m and tuple(r) in dist[m]
    # el alcance es el que dice el docstring (y no se ha vaciado por un error del generador)
    por_tipo = {("moore", 0): 2 + 4 * 4, ("mealy", 0): 2 + 4 * 4,
                ("moore", 1): 2 + 16 * 4, ("mealy", 1): 4 + 16 * 16}
    assert cuenta["pares"] == por_tipo[(ta, k)] * por_tipo[(tb, k)]
    assert 0 < cuenta["equivalentes"] < cuenta["pares"]


def test_secuencia_con_simbolo_fuera_de_rango_se_rechaza():
    a = next(_maquinas("mealy", 1))
    assert not F.verificar_distincion(a, a, "S0", "S0", [2], None)
    assert not F.verificar_distincion(a, a, "S0", "S0", [-1], None)
    assert not F.verificar_distincion(a, a, "S0", "S0", ["0"], None)
