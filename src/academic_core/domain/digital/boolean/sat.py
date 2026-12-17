# SPDX-License-Identifier: MIT
"""SAT para equivalencias grandes (DL-4, §11.1): Tseitin + CDCL pequeño.

- :func:`tseitin`: CNF equisatisfacible de una o varias expresiones, con una variable
  por subexpresión compartida (los NOT no crean variable).
- :class:`CDCL`: literales vigilados (dos por cláusula), propagación unitaria, análisis
  de conflicto 1UIP con cláusula aprendida, salto atrás no cronológico, actividad de
  variables (tipo VSIDS) y reinicios Luby. Tope de conflictos: si se alcanza, el
  resultado es ``None`` (**no concluyente**; quien llama no lo convierte en éxito).
- :func:`menor_modelo`: el modelo de menor índice de fila sobre las variables pedidas
  (se fija cada variable a 0 si sigue siendo satisfacible), para dar el mismo
  contraejemplo que la tabla y el BDD.

Literales: enteros con signo (DIMACS), variables desde 1.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence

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
)
from academic_core.domain.digital.mensajes import error as _err
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import registrar
from academic_core.domain.digital.mensajes import valor as _v
from academic_core.errors import ValidationError

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "dd.bool.sat.operador_sin_cnf": "operador sin CNF: {name}",
}
registrar(TEXTOS)

MAX_CONFLICTOS = 200_000


class CNF:
    def __init__(self):
        self.nvars = 0
        self.clausulas: list[list[int]] = []
        self.entradas: dict[str, int] = {}

    def nueva(self) -> int:
        self.nvars += 1
        return self.nvars

    def add(self, *lits: int) -> None:
        self.clausulas.append(list(lits))


def tseitin(exprs: Mapping[object, BoolExpr], cnf: CNF | None = None,
            entradas: Mapping[str, int] | None = None) -> tuple[CNF, dict]:
    """Codifica cada expresión; devuelve la CNF y el literal de cada una (sin afirmarlo)."""
    cnf = cnf or CNF()
    if entradas:
        cnf.entradas.update(entradas)
    memo: dict[BoolExpr, int] = {}
    verdad = None

    def lit_const(v: int) -> int:
        nonlocal verdad
        if verdad is None:
            verdad = cnf.nueva()
            cnf.add(verdad)
        return verdad if v else -verdad

    def binop(kind: str, a: int, b: int) -> int:
        z = cnf.nueva()
        if kind == "and":
            cnf.add(-z, a)
            cnf.add(-z, b)
            cnf.add(z, -a, -b)
        elif kind == "or":
            cnf.add(z, -a)
            cnf.add(z, -b)
            cnf.add(-z, a, b)
        else:  # xor
            cnf.add(-z, a, b)
            cnf.add(-z, -a, -b)
            cnf.add(z, -a, b)
            cnf.add(z, a, -b)
        return z

    def nario(kind: str, xs: list[int]) -> int:
        if kind == "xor":
            acc = xs[0]
            for x in xs[1:]:
                acc = binop("xor", acc, x)
            return acc
        z = cnf.nueva()
        if kind == "and":
            for x in xs:
                cnf.add(-z, x)
            cnf.add(z, *(-x for x in xs))
        else:
            for x in xs:
                cnf.add(z, -x)
            cnf.add(-z, *xs)
        return z

    out = {}
    for clave, e in exprs.items():
        pila: list[tuple[BoolExpr, bool]] = [(e, False)]
        while pila:
            x, listo = pila.pop()
            if x in memo:
                continue
            if isinstance(x, Const):
                memo[x] = lit_const(x.value)
                continue
            if isinstance(x, Var):
                v = cnf.entradas.get(x.name)
                if v is None:
                    v = cnf.nueva()
                    cnf.entradas[x.name] = v
                memo[x] = v
                continue
            if not listo:
                pila.append((x, True))
                pila.extend((c, False) for c in x.children if c not in memo)
                continue
            vs = [memo[c] for c in x.children]
            t = type(x)
            if t is Not:
                memo[x] = -vs[0]
            elif t is And:
                memo[x] = nario("and", vs)
            elif t is Or:
                memo[x] = nario("or", vs)
            elif t is Xor:
                memo[x] = nario("xor", vs)
            elif t is Nand:
                memo[x] = -nario("and", vs)
            elif t is Nor:
                memo[x] = -nario("or", vs)
            elif t is Xnor:
                memo[x] = -nario("xor", vs)
            elif t is Implies:
                memo[x] = nario("or", [-vs[0], vs[1]])
            elif t is Iff:
                memo[x] = -nario("xor", vs)
            else:  # pragma: no cover
                raise _err(ValidationError, "INVALID_EXPR", _m("dd.bool.sat.operador_sin_cnf", name=_v(t.__name__)))
        out[clave] = memo[e]
    return cnf, out


def _luby(i: int) -> int:
    k = 1
    while (1 << k) - 1 < i:
        k += 1
    while True:
        if i == (1 << k) - 1:
            return 1 << (k - 1)
        i -= (1 << (k - 1)) - 1
        k = 1
        while (1 << k) - 1 < i:
            k += 1


class CDCL:
    def __init__(self, nvars: int, clausulas: Iterable[Sequence[int]],
                 max_conflictos: int = MAX_CONFLICTOS):
        self.n = nvars
        self.max_conflictos = max_conflictos
        self.valor: list[int] = [0] * (nvars + 1)      # 0 sin asignar, 1 cierto, -1 falso
        self.nivel: list[int] = [0] * (nvars + 1)
        self.razon: list[int | None] = [None] * (nvars + 1)
        self.actividad = [0] * (nvars + 1)        # enteros: el paquete no usa float
        self.fase = [False] * (nvars + 1)
        self.inc = 1
        self.traza: list[int] = []
        self.limites: list[int] = []
        self.cl: list[list[int]] = []
        self.vig: dict[int, list[int]] = {}
        self.conflictos = 0
        self.vacia = False
        self.unitarias: list[int] = []
        for c in clausulas:
            c = sorted(set(c), key=abs)
            if any(-x in c for x in c):
                continue                     # tautología
            if not c:
                self.vacia = True
            elif len(c) == 1:
                self.unitarias.append(c[0])
            else:
                self._anadir(list(c))

    def _anadir(self, c: list[int]) -> int:
        i = len(self.cl)
        self.cl.append(c)
        self.vig.setdefault(c[0], []).append(i)
        self.vig.setdefault(c[1], []).append(i)
        return i

    def _val(self, lit: int) -> int:
        v = self.valor[abs(lit)]
        return v if lit > 0 else -v

    def _asignar(self, lit: int, razon: int | None) -> None:
        x = abs(lit)
        self.valor[x] = 1 if lit > 0 else -1
        self.nivel[x] = len(self.limites)
        self.razon[x] = razon
        self.traza.append(lit)

    def _propagar(self, desde: int) -> int | None:
        """Devuelve el índice de la cláusula en conflicto, o ``None``."""
        q = desde
        while q < len(self.traza):
            lit = self.traza[q]
            q += 1
            falso = -lit
            lista = self.vig.get(falso, [])
            nueva: list[int] = []
            i = 0
            while i < len(lista):
                ci = lista[i]
                i += 1
                c = self.cl[ci]
                if c[0] == falso:
                    c[0], c[1] = c[1], c[0]
                if self._val(c[0]) == 1:
                    nueva.append(ci)
                    continue
                encontrado = False
                for k in range(2, len(c)):
                    if self._val(c[k]) != -1:
                        c[1], c[k] = c[k], c[1]
                        self.vig.setdefault(c[1], []).append(ci)
                        encontrado = True
                        break
                if encontrado:
                    continue
                nueva.append(ci)
                if self._val(c[0]) == -1:
                    nueva.extend(lista[i:])
                    self.vig[falso] = nueva
                    return ci
                self._asignar(c[0], ci)
            self.vig[falso] = nueva
        return None

    def _analizar(self, ci: int) -> tuple[list[int], int]:
        nivel_actual = len(self.limites)
        visto = [False] * (self.n + 1)
        aprendida: list[int] = []
        contador = 0
        lit = None
        idx = len(self.traza) - 1
        c = self.cl[ci]
        while True:
            for q in c:
                if lit is not None and q == lit:
                    continue
                x = abs(q)
                if not visto[x] and self.nivel[x] > 0:
                    visto[x] = True
                    self.actividad[x] += self.inc
                    if self.nivel[x] == nivel_actual:
                        contador += 1
                    else:
                        aprendida.append(q)
            while not visto[abs(self.traza[idx])]:
                idx -= 1
            lit = self.traza[idx]
            idx -= 1
            visto[abs(lit)] = False
            contador -= 1
            if contador == 0:
                break
            c = self.cl[self.razon[abs(lit)]]
        aprendida.insert(0, -lit)
        salto = max((self.nivel[abs(q)] for q in aprendida[1:]), default=0)
        self.inc += 1                              # las variables recientes pesan más
        return aprendida, salto

    def _retroceder(self, nivel: int) -> None:
        if len(self.limites) <= nivel:
            return
        corte = self.limites[nivel]
        for lit in self.traza[corte:]:
            x = abs(lit)
            self.fase[x] = lit > 0
            self.valor[x] = 0
            self.razon[x] = None
        del self.traza[corte:]
        del self.limites[nivel:]

    def resolver(self, supuestos: Sequence[int] = ()) -> bool | None:
        """``True`` (satisfacible), ``False`` (insatisfacible) o ``None`` (tope alcanzado)."""
        if self.vacia:
            return False
        for u in self.unitarias:
            v = self._val(u)
            if v == -1:
                return False
            if v == 0:
                self._asignar(u, None)
        if self._propagar(0) is not None:
            return False
        base = len(self.traza)
        reinicio, umbral = 1, 100 * _luby(1)
        en_reinicio = 0
        while True:
            # supuestos como decisiones de los primeros niveles
            if len(self.limites) < len(supuestos):
                s = supuestos[len(self.limites)]
                v = self._val(s)
                if v == -1:
                    return False
                self.limites.append(len(self.traza))
                if v == 0:
                    self._asignar(s, None)
                conf = self._propagar(self.limites[-1])
            else:
                x = self._elegir()
                if x is None:
                    return True
                self.limites.append(len(self.traza))
                self._asignar(x if self.fase[x] else -x, None)
                conf = self._propagar(self.limites[-1])
            while conf is not None:
                self.conflictos += 1
                en_reinicio += 1
                if self.conflictos > self.max_conflictos:
                    return None
                if len(self.limites) == 0:
                    return False
                if len(self.limites) <= len(supuestos):
                    return False             # los supuestos son contradictorios
                aprendida, salto = self._analizar(conf)
                salto = max(salto, 0)
                if salto < len(supuestos):
                    salto = min(len(self.limites) - 1, max(salto, len(supuestos)))
                self._retroceder(salto)
                if len(aprendida) == 1:
                    self._retroceder(0)
                    self.unitarias.append(aprendida[0])
                    if self._val(aprendida[0]) == -1:
                        return False
                    self._asignar(aprendida[0], None)
                    conf = self._propagar(len(self.traza) - 1)
                    if conf is not None and not self.limites:
                        return False
                    continue
                # el literal UIP vigilado en la posición 0 y el de mayor nivel en la 1
                k = max(range(1, len(aprendida)), key=lambda j: self.nivel[abs(aprendida[j])])
                aprendida[1], aprendida[k] = aprendida[k], aprendida[1]
                ci = self._anadir(aprendida)
                self._asignar(aprendida[0], ci)
                conf = self._propagar(len(self.traza) - 1)
            if en_reinicio >= umbral and len(self.limites) > len(supuestos):
                reinicio += 1
                umbral = 100 * _luby(reinicio)
                en_reinicio = 0
                self._retroceder(len(supuestos))
            _ = base

    def _elegir(self) -> int | None:
        mejor, act = None, -1
        for x in range(1, self.n + 1):
            if self.valor[x] == 0 and self.actividad[x] > act:
                mejor, act = x, self.actividad[x]
        return mejor

    def modelo(self) -> dict[int, bool]:
        return {x: self.valor[x] == 1 for x in range(1, self.n + 1)}


def resolver(cnf: CNF, supuestos: Sequence[int] = (),
             max_conflictos: int = MAX_CONFLICTOS) -> tuple[bool | None, dict[int, bool], int]:
    s = CDCL(cnf.nvars, cnf.clausulas, max_conflictos)
    r = s.resolver(supuestos)
    return r, (s.modelo() if r else {}), s.conflictos


def menor_modelo(cnf: CNF, objetivo: int, variables: Sequence[str],
                 max_conflictos: int = MAX_CONFLICTOS) -> tuple[bool | None, dict[str, int] | None,
                                                                int]:
    """¿Es satisfacible ``objetivo``? Si sí, el modelo de menor índice de fila sobre
    ``variables`` (en orden de más peso). ``None`` si se alcanza el tope de conflictos."""
    total = 0
    r, _, c = resolver(cnf, [objetivo], max_conflictos)
    total += c
    if r is not True:
        return r, None, total
    fijados = [objetivo]
    asig: dict[str, int] = {}
    for v in variables:
        x = cnf.entradas.get(v)
        if x is None:                 # la variable no aparece: 0
            asig[v] = 0
            continue
        r, _, c = resolver(cnf, [*fijados, -x], max_conflictos)
        total += c
        if r is None:
            return None, None, total
        if r:
            fijados.append(-x)
            asig[v] = 0
        else:
            fijados.append(x)
            asig[v] = 1
    return True, asig, total
