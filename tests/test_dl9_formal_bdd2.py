# SPDX-License-Identifier: MIT
"""DL-9: la prueba formal de todas las instancias, repetida con un **segundo gestor de BDD**
escrito aquí desde cero.

``test_dl9_formal`` usa el ROBDD del repositorio (``boolean/bdd.py``: un único ``ite``
iterativo con pila explícita y caché ``(f, g, h)``). Aquí :class:`Apply` es otra
implementación: el algoritmo *apply* de Bryant, recursivo, con una caché por operación
binaria y tablas de verdad de dos bits para los terminales; ``ite`` y la negación se derivan
de él. No comparte código con el gestor del repositorio: un fallo de canonicidad en uno de
los dos daría un desacuerdo aquí.

Se reconstruyen las **mismas 2522 instancias** con las mismas funciones de la prueba
(``_bdd_circuito``, ``_spec``, ``V``). Lo que es común a las dos pruebas, y por tanto no queda
contrastado por esta, es la especificación por palabras (contrastada con enteros en
``test_la_biblioteca_de_la_prueba``) y el orden de variables, que solo afecta al tamaño. Un
tercer contraste, con un SAT de terceros, está en ``test_dl9_formal_sat`` (hasta 8 bits).
"""

from __future__ import annotations

import sys

import pytest
import test_dl9_formal as F

sys.setrecursionlimit(max(sys.getrecursionlimit(), 20_000))

_Y = (0, 0, 0, 1)        # tabla de verdad de (a, b) → índice 2a + b
_O = (0, 1, 1, 1)
_X = (0, 1, 1, 0)


class Apply:
    TOPE = 3_000_000

    def __init__(self, orden):
        self.orden = list(orden)
        self.nivel = {n: i for i, n in enumerate(self.orden)}
        n = len(self.orden)
        self.v = [n, n]                     # nivel de cada nodo; 0 y 1 son terminales
        self.lo = [0, 1]
        self.hi = [0, 1]
        self._u: dict[tuple[int, int, int], int] = {}
        self._c: dict[tuple, int] = {}

    def _mk(self, nv, lo, hi):
        if lo == hi:
            return lo
        k = (nv, lo, hi)
        r = self._u.get(k)
        if r is None:
            if len(self.v) >= self.TOPE:
                raise RuntimeError("segundo BDD: tope de nodos")
            r = len(self.v)
            self.v.append(nv)
            self.lo.append(lo)
            self.hi.append(hi)
            self._u[k] = r
        return r

    def var(self, nombre):
        return self._mk(self.nivel[nombre], 0, 1)

    def _apply(self, tabla, a, b):
        if a < 2 and b < 2:
            return tabla[2 * a + b]
        if tabla is _Y:
            if a == 0 or b == 0:
                return 0
            if a == 1 or a == b:
                return b
            if b == 1:
                return a
        elif tabla is _O:
            if a == 1 or b == 1:
                return 1
            if a == 0 or a == b:
                return b
            if b == 0:
                return a
        elif a == b:                         # xor
            return 0
        if a > b:                            # las tres son conmutativas
            a, b = b, a
        k = (tabla, a, b)
        r = self._c.get(k)
        if r is not None:
            return r
        va, vb = self.v[a], self.v[b]
        nv = min(va, vb)
        a0, a1 = (self.lo[a], self.hi[a]) if va == nv else (a, a)
        b0, b1 = (self.lo[b], self.hi[b]) if vb == nv else (b, b)
        r = self._mk(nv, self._apply(tabla, a0, b0), self._apply(tabla, a1, b1))
        self._c[k] = r
        return r

    def y(self, a, b):
        return self._apply(_Y, a, b)

    def o(self, a, b):
        return self._apply(_O, a, b)

    def xor(self, a, b):
        return self._apply(_X, a, b)

    def no(self, a):
        return self._apply(_X, a, 1)

    def ite(self, c, a, b):
        return self.o(self.y(c, a), self.y(self.no(c), b))

    def nodos(self):
        return len(self.v)


def _evalua(m: Apply, f: int, valores: dict[str, int]) -> int:
    while f > 1:
        f = m.hi[f] if valores[m.orden[m.v[f]]] else m.lo[f]
    return f


def test_el_segundo_bdd_es_canonico_y_correcto():
    """Todas las funciones de 3 variables construidas de dos formas distintas dan el mismo
    nodo, y el nodo evalúa la tabla de verdad."""
    import itertools
    for f in range(256):
        m = Apply(["a", "b", "c"])
        a, b, c = (m.var(x) for x in "abc")
        suma = 0
        prod = 1
        for mt in range(8):
            lits = [v if mt >> k & 1 else m.no(v) for k, v in enumerate((a, b, c))]
            if f >> mt & 1:
                suma = m.o(suma, m.y(m.y(lits[0], lits[1]), lits[2]))
            else:
                prod = m.y(prod, m.no(m.ite(lits[0], m.y(lits[1], lits[2]), 0)))
        assert suma == prod, f
        for xs in itertools.product((0, 1), repeat=3):
            mt = xs[0] | xs[1] << 1 | xs[2] << 2
            assert _evalua(m, suma, dict(zip("abc", xs, strict=True))) == f >> mt & 1


@pytest.mark.parametrize("grupo", sorted(F.GRUPOS))
def test_segundo_bdd_todas_las_instancias(grupo):
    malos = []
    for inst in F.GRUPOS[grupo]:
        c = F._crea(*inst)
        m = Apply(F._orden(c))
        val = F._bdd_circuito(c, m)
        for obt, esp in F._spec(c, m, F.V(m), val):
            if list(obt) != list(esp):
                malos.append(inst)
                break
    assert malos == [], f"no coinciden: {malos[:5]}"


@pytest.mark.parametrize("inst", [("RCA", 16), ("ALU", 32, "con_signo"), ("CLA", 32, 4, 2),
                                  ("PREFIX", 32, "kogge-stone"), ("CMP", 16, True),
                                  ("REGFILE", 3, 4, True), ("SCAN", 8)],
                         ids=lambda i: "-".join(map(str, i)))
def test_segundo_bdd_detecta_mutantes_grandes(inst):
    """Cambiar una puerta (AND ↔ OR, XOR → XNOR) en instancias grandes da desacuerdo."""
    import random
    rng = random.Random(str(inst))

    def ok(c):
        m = Apply(F._orden(c))
        val = F._bdd_circuito(c, m)
        return all(list(o) == list(e) for o, e in F._spec(c, m, F.V(m), val))
    c = F._crea(*inst)
    assert ok(c)
    puertas = [i for i, e in c.elements.items() if e["type"] in ("AND", "OR", "XOR")]
    for g in rng.sample(puertas, min(5, len(puertas))):
        mut = F._crea(*inst)
        t = mut.elements[g]["type"]
        mut.elements[g] = {**mut.elements[g], "type": {"AND": "OR", "OR": "AND", "XOR": "XNOR"}[t]}
        assert not ok(mut), g
