# SPDX-License-Identifier: MIT
"""DL-9: segundo demostrador para la prueba formal, independiente del BDD del repositorio.

``test_dl9_formal`` demuestra la equivalencia con el gestor ROBDD propio
(``boolean/bdd.py``): si ese gestor tuviera un fallo que diera el mismo nodo a dos funciones
distintas, la prueba pasaría sin serlo. Aquí se repite la demostración con otra técnica y
otro código:

- el circuito y la especificación se construyen con **las mismas funciones de la prueba**
  (``_bdd_circuito``, ``_spec``, la biblioteca ``V``) pero sobre :class:`Tseitin`, un gestor
  con la misma interfaz que en vez de nodos de BDD crea variables y cláusulas CNF (AIG con
  plegado de constantes y *hashing* estructural);
- la equivalencia se pregunta como *miter*: ¿existe una entrada en la que algún bit del
  circuito difiera de la especificación? Se resuelve con el SAT **DPLL de sympy**
  (``sympy.logic.algorithms.dpll2``), código de terceros que no comparte nada con el BDD;
- insatisfacible = equivalentes. Si el SAT encuentra un modelo, la prueba falla y lo
  enseña (contraejemplo); un mutante a mano se detecta así.

Límite: el SAT en Python puro no aguanta los *miters* grandes (multiplicadores, sumadores
de 32 bits); cubre **un tipo por cada familia de la prueba BDD en tamaños de hasta 8 bits**
(lista ``INSTANCIAS``), no las 2522 instancias. Los tamaños mayores siguen descansando solo
en el BDD.
"""

from __future__ import annotations

import pytest

from academic_core.domain.digital import msi as M

pytest.importorskip("sympy")
import test_dl9_formal as F
from sympy.logic.algorithms.dpll2 import SATSolver


class Tseitin:
    """Misma interfaz que ``BDD`` para lo que usa la prueba formal. Literal = 2·v (+1 si
    negado); 0 y 1 son las constantes falso y verdadero (como ``CERO`` y ``UNO``)."""

    def __init__(self, orden):
        self.orden = list(orden)
        self.nivel = {n: i for i, n in enumerate(self.orden)}
        self.clausulas: list[set[int]] = []
        self._n = 0
        self._vars: dict[str, int] = {}
        self._hash: dict[tuple, int] = {}

    def _nueva(self) -> int:
        self._n += 1
        return 2 * self._n

    @staticmethod
    def _dimacs(lit: int) -> int:
        v = lit >> 1
        return -v if lit & 1 else v

    def _cl(self, *lits):
        self.clausulas.append({self._dimacs(x) for x in lits})

    def var(self, nombre):
        if nombre not in self._vars:
            self._vars[nombre] = self._nueva()
        return self._vars[nombre]

    def no(self, a):
        return a ^ 1

    def y(self, a, b):
        if a == 0 or b == 0 or a == b ^ 1:
            return 0
        if a == 1:
            return b
        if b == 1 or a == b:
            return a
        k = ("y", min(a, b), max(a, b))
        if k not in self._hash:
            v = self._nueva()
            self._cl(v ^ 1, a)
            self._cl(v ^ 1, b)
            self._cl(v, a ^ 1, b ^ 1)
            self._hash[k] = v
        return self._hash[k]

    def o(self, a, b):
        return self.y(a ^ 1, b ^ 1) ^ 1

    def xor(self, a, b):
        if a in (0, 1):
            return b ^ a
        if b in (0, 1):
            return a ^ b
        if a == b:
            return 0
        if a == b ^ 1:
            return 1
        k = ("x", min(a, b), max(a, b))
        if k not in self._hash:
            v = self._nueva()
            self._cl(v ^ 1, a, b)
            self._cl(v ^ 1, a ^ 1, b ^ 1)
            self._cl(v, a ^ 1, b)
            self._cl(v, a, b ^ 1)
            self._hash[k] = v
        return self._hash[k]

    def ite(self, c, a, b):
        return self.o(self.y(c, a), self.y(c ^ 1, b))

    def nodos(self):
        return self._n

    def contraejemplo(self, pares):
        """Un modelo del miter (alguna salida distinta) o ``None`` si es insatisfacible."""
        dif = 0
        for obt, esp in pares:
            assert len(obt) == len(esp)
            for a, b in zip(obt, esp, strict=True):
                dif = self.o(dif, self.xor(a, b))
        if dif == 0:
            return None                      # idénticos ya por construcción
        if dif == 1:
            return {}                        # distintos en cualquier entrada
        clausulas = [*self.clausulas, {self._dimacs(dif)}]
        variables = {abs(x) for c in clausulas for x in c}
        modelo = next(SATSolver(clausulas, variables, set())._find_model(), None)
        if modelo is None:
            return None
        return {n: modelo.get(v >> 1) for n, v in self._vars.items()}


INSTANCIAS = [
    ("MUX", 3), ("DEMUX", 3), ("DEC", 3, True), ("DEC", 2, False), ("PRIO", 3),
    ("CMP", 6, False), ("CMP", 6, True), ("PARGEN", 8, "impar"), ("PARCHK", 8, "par"),
    ("BIN2GRAY", 8), ("GRAY2BIN", 8), ("SHIFT", 3, "rotar", "izquierda"),
    ("SHIFT", 3, "logico", "derecha"), ("SHIFT", 3, "aritmetico", "derecha"), ("HA",), ("FA",),
    ("RCA", 8), ("CLA", 8, 3, 1), ("CLA", 8, 2, 2), ("CSEL", 8, 3), ("PREFIX", 8, "sklansky"),
    ("PREFIX", 7, "kogge-stone"), ("ADDSUB", 6), ("ALU", 4, "con_signo"),
    ("ALU", 4, "bit_signo"), ("SEXT", 4, 8, True), ("SEXT", 3, 6, False), ("SCAN", 4),
    ("RAM", 2, 2), ("REGFILE", 2, 2, True), ("COUNT", 4), ("COUNTLD", 6, 4),
]


def _demostrar(c):
    t = Tseitin(F._orden(c))
    val = F._bdd_circuito(c, t)
    return t.contraejemplo(F._spec(c, t, F.V(t), val))


def test_las_instancias_cubren_cada_familia_de_la_prueba_bdd():
    assert {i[0] for i in INSTANCIAS} == {i[0] for i in F._dominio()}


@pytest.mark.parametrize("inst", INSTANCIAS, ids=lambda i: "-".join(map(str, i)))
def test_sat_independiente(inst):
    c = F._crea(*inst)
    assert _demostrar(c) is None


def test_el_sat_encuentra_el_contraejemplo_de_un_mutante():
    c = M.sumador_rizado(4)
    g = next(i for i, e in c.elements.items() if e["type"] == "XOR")
    c.elements[g] = {**c.elements[g], "type": "XNOR"}
    modelo = _demostrar(c)
    assert modelo                                           # hay contraejemplo
    a = sum(int(modelo.get(f"A{k}") or 0) << k for k in range(4))
    b = sum(int(modelo.get(f"B{k}") or 0) << k for k in range(4))
    cin = int(modelo.get("Cin") or 0)
    o = M.evaluar(c, A=a, B=b, Cin=cin)
    assert o["S"] + (o["Cout"] << 4) != a + b + cin         # y es de verdad un contraejemplo


def test_tseitin_contra_tablas_de_verdad():
    """El codificador mismo, contra la tabla de verdad de funciones de 3 variables."""
    for f in range(256):
        t = Tseitin(["a", "b", "c"])
        a, b, c = (t.var(x) for x in "abc")
        # f como suma de mintérminos con y/o/no/xor/ite mezclados
        r = 0
        for mt in range(8):
            if f >> mt & 1:
                lits = [v if mt >> k & 1 else t.no(v) for k, v in enumerate((a, b, c))]
                r = t.o(r, t.ite(lits[0], t.y(lits[1], lits[2]), 0))
        for mt in range(8):
            fijo = Tseitin(["a", "b", "c"])
            fijo.__dict__.update(t.__dict__)
            fijo.clausulas = list(t.clausulas)
            for k, x in enumerate("abc"):
                v = t._vars.get(x)
                if v is not None:
                    fijo._cl(v if mt >> k & 1 else v ^ 1)
            sat = fijo.contraejemplo([([r], [f >> mt & 1])])
            assert sat is None, (f, mt)
