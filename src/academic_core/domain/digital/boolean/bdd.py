# SPDX-License-Identifier: MIT
"""Diagramas de decisión binarios reducidos y ordenados (ROBDD) (DL-4, §11.1).

Representación canónica: con un orden de variables fijo, dos funciones son iguales si y
solo si tienen el **mismo nodo**. Sirve para equivalencias con más de 20 variables (donde
la tabla no llega) y para contar soluciones o sacar un contraejemplo.

- Nodos ``0`` y ``1`` terminales; cada nodo interno es ``(nivel, bajo, alto)`` con la
  tabla única (no hay dos nodos iguales) y sin nodos redundantes (``bajo == alto``).
- ``ite(f, g, h)`` con caché; AND, OR, XOR y NOT salen de ``ite``.
- :meth:`BDD.desde_expr` construye desde una :class:`BoolExpr` sin recursión (pila
  explícita, memo por subexpresión).
- Tope de nodos ``MAX_NODOS``: si se supera, :class:`BDDDemasiadoGrande` y quien llama
  debe declarar el resultado **no concluyente** (falla cerrado).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from academic_core.domain.digital.boolean.expr import (
    And,
    BoolExpr,
    Const,
    Iff,
    Implies,
    Nand,
    Nor,
    Not,
    Or,
    Var,
    Xnor,
    Xor,
    variables,
)
from academic_core.domain.digital.mensajes import error as _err
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import registrar
from academic_core.domain.digital.mensajes import valor as _v
from academic_core.errors import ValidationError

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "dd.bool.bdd.variable_repetida_orden_bdd": "variable repetida en el orden del BDD",
    "dd.bool.bdd.variable_no_esta_orden": "la variable {name} no está en el orden del BDD",
    "dd.bool.bdd.operador_sin_bdd": "operador sin BDD: {name}",
}
registrar(TEXTOS)

MAX_NODOS = 500_000
CERO, UNO = 0, 1


class BDDDemasiadoGrande(ValidationError):
    """El BDD supera el tope de nodos: el resultado no es concluyente."""

    def __init__(self, tope: int):
        super().__init__(f"INCONCLUSIVE: el BDD supera {tope} nodos")


class BDD:
    """Gestor de nodos con un orden de variables fijo (``orden[0]`` arriba)."""

    def __init__(self, orden: Sequence[str], max_nodos: int = MAX_NODOS):
        self.orden = tuple(orden)
        if len(set(self.orden)) != len(self.orden):
            raise _err(ValidationError, "INVALID_EXPR", _m("dd.bool.bdd.variable_repetida_orden_bdd"))
        self.nivel = {v: i for i, v in enumerate(self.orden)}
        self.max_nodos = max_nodos
        # nodo k: (nivel, bajo, alto); los terminales tienen nivel = len(orden)
        self.nodos: list[tuple[int, int, int]] = [(len(self.orden), 0, 0),
                                                  (len(self.orden), 1, 1)]
        self.unica: dict[tuple[int, int, int], int] = {}
        self._ite: dict[tuple[int, int, int], int] = {}

    # -- núcleo ----------------------------------------------------------------------------
    def mk(self, nivel: int, bajo: int, alto: int) -> int:
        if bajo == alto:
            return bajo
        clave = (nivel, bajo, alto)
        k = self.unica.get(clave)
        if k is None:
            if len(self.nodos) >= self.max_nodos:
                raise BDDDemasiadoGrande(self.max_nodos)
            k = len(self.nodos)
            self.nodos.append(clave)
            self.unica[clave] = k
        return k

    def var(self, nombre: str) -> int:
        return self.mk(self.nivel[nombre], CERO, UNO)

    def _cof(self, f: int, nivel: int) -> tuple[int, int]:
        nv, lo, hi = self.nodos[f]
        return (lo, hi) if nv == nivel else (f, f)

    def ite(self, f: int, g: int, h: int) -> int:
        """Si-entonces-si no, iterativo (pila explícita) para no depender de la recursión."""
        resultado: dict[tuple[int, int, int], int] = {}
        pila = [(f, g, h, False)]
        while pila:
            f, g, h, expandido = pila.pop()
            clave = (f, g, h)
            if f == UNO:
                resultado[clave] = g
                continue
            if f == CERO:
                resultado[clave] = h
                continue
            if g == UNO and h == CERO:
                resultado[clave] = f
                continue
            if g == h:
                resultado[clave] = g
                continue
            if clave in self._ite:
                resultado[clave] = self._ite[clave]
                continue
            nivel = min(self.nodos[f][0], self.nodos[g][0], self.nodos[h][0])
            f0, f1 = self._cof(f, nivel)
            g0, g1 = self._cof(g, nivel)
            h0, h1 = self._cof(h, nivel)
            c0, c1 = (f0, g0, h0), (f1, g1, h1)
            if expandido:
                r = self.mk(nivel, resultado[c0], resultado[c1])
                self._ite[clave] = r
                resultado[clave] = r
                continue
            pila.append((f, g, h, True))
            for c in (c1, c0):
                if c not in resultado:
                    pila.append((*c, False))
        return resultado[(f, g, h)] if (f, g, h) in resultado else self._ite[(f, g, h)]

    def no(self, f: int) -> int:
        return self.ite(f, CERO, UNO)

    def y(self, f: int, g: int) -> int:
        return self.ite(f, g, CERO)

    def o(self, f: int, g: int) -> int:
        return self.ite(f, UNO, g)

    def xor(self, f: int, g: int) -> int:
        return self.ite(f, self.no(g), g)

    # -- construcción desde una expresión ---------------------------------------------------
    def desde_expr(self, e: BoolExpr) -> int:
        memo: dict[BoolExpr, int] = {}
        pila: list[tuple[BoolExpr, bool]] = [(e, False)]
        while pila:
            x, listo = pila.pop()
            if x in memo:
                continue
            if isinstance(x, Const):
                memo[x] = UNO if x.value else CERO
                continue
            if isinstance(x, Var):
                if x.name not in self.nivel:
                    raise _err(ValidationError, "INVALID_EXPR",
                               _m("dd.bool.bdd.variable_no_esta_orden", name=_v(x.name)))
                memo[x] = self.var(x.name)
                continue
            hijos = x.children
            if not listo:
                pila.append((x, True))
                pila.extend((c, False) for c in hijos if c not in memo)
                continue
            vs = [memo[c] for c in hijos]
            memo[x] = self._aplicar(x, vs)
        return memo[e]

    def _aplicar(self, x: BoolExpr, vs: list[int]) -> int:
        def reduce(op, xs):
            acc = xs[0]
            for v in xs[1:]:
                acc = op(acc, v)
            return acc
        t = type(x)
        if t is Not:
            return self.no(vs[0])
        if t is And:
            return reduce(self.y, vs)
        if t is Or:
            return reduce(self.o, vs)
        if t is Xor:
            return reduce(self.xor, vs)
        if t is Nand:
            return self.no(reduce(self.y, vs))
        if t is Nor:
            return self.no(reduce(self.o, vs))
        if t is Xnor:
            return self.no(reduce(self.xor, vs))
        if t is Implies:
            return self.o(self.no(vs[0]), vs[1])
        if t is Iff:
            return self.no(self.xor(vs[0], vs[1]))
        raise _err(ValidationError, "INVALID_EXPR", _m("dd.bool.bdd.operador_sin_bdd",
                                                       name=_v(t.__name__)))  # pragma: no cover

    # -- consultas -----------------------------------------------------------------------
    def tamano(self, f: int) -> int:
        vistos, pila = set(), [f]
        while pila:
            k = pila.pop()
            if k in vistos or k in (CERO, UNO):
                continue
            vistos.add(k)
            _, lo, hi = self.nodos[k]
            pila += [lo, hi]
        return len(vistos)

    def cuenta(self, f: int) -> int:
        """Número de asignaciones de las ``len(orden)`` variables que hacen ``f = 1``."""
        n = len(self.orden)
        memo: dict[int, int] = {CERO: 0, UNO: 1}
        orden_post: list[int] = []
        pila, vistos = [f], set()
        while pila:
            k = pila.pop()
            if k in vistos or k in memo:
                continue
            vistos.add(k)
            orden_post.append(k)
            _, lo, hi = self.nodos[k]
            pila += [lo, hi]
        # los hijos están en niveles más bajos del diagrama (número mayor): primero ellos
        for k in sorted(orden_post, key=lambda q: -self.nodos[q][0]):
            nv, lo, hi = self.nodos[k]
            memo[k] = (memo[lo] << (self.nodos[lo][0] - nv - 1)) + \
                      (memo[hi] << (self.nodos[hi][0] - nv - 1))
        return memo[f] << self.nodos[f][0] if f not in (CERO, UNO) else memo[f] << n

    def menor_solucion(self, f: int) -> dict[str, int] | None:
        """La asignación con ``f = 1`` de menor índice de fila (variable de más peso =
        ``orden[0]``): en cada nivel se prueba 0 antes que 1. ``None`` si ``f = 0``."""
        if f == CERO:
            return None
        asig = {v: 0 for v in self.orden}
        k = f
        while k != UNO:
            nv, lo, hi = self.nodos[k]
            if lo != CERO:
                k = lo
            else:
                asig[self.orden[nv]] = 1
                k = hi
        return asig


def bdd_de(exprs: Mapping[str, BoolExpr] | Sequence[BoolExpr], orden: Sequence[str] | None = None,
           max_nodos: int = MAX_NODOS) -> tuple[BDD, dict]:
    """BDD compartido para varias expresiones (orden por defecto: alfabético natural)."""
    items = dict(exprs) if isinstance(exprs, Mapping) else dict(enumerate(exprs))
    if orden is None:
        vs: set[str] = set()
        for e in items.values():
            vs |= set(variables(e))
        from academic_core.domain.digital.boolean.expr import _natural
        orden = sorted(vs, key=lambda s: (_natural(s), s))
    b = BDD(orden, max_nodos)
    return b, {k: b.desde_expr(e) for k, e in items.items()}
