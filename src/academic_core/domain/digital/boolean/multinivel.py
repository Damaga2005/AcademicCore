# SPDX-License-Identifier: MIT
"""Factorización multinivel (DL-2, §5.6): división algebraica y subexpresiones comunes.

Una SOP se trata como conjunto de cubos (cada cubo, un conjunto de literales). Con la
**división algebraica** ``F = Q·D + R`` (sin usar ``x·x' = 0`` ni ``x·x = x``):

- :func:`kernels`: núcleos (*kernels*) de la SOP: cocientes libres de cubo de dividir
  por un cubo (co-núcleo). Algoritmo recursivo clásico por literales.
- :func:`factorizar`: elige el divisor (núcleo o literal) que más literales ahorra,
  ``F = factor(Q)·factor(D) + factor(R)``, y repite. Heurística: no garantiza la
  factorización mínima, y se dice.
- :func:`extraer_comunes`: entre varias salidas, saca como nodo ``T1, T2…`` el núcleo
  común que más ahorra, mientras ahorre.

Todo resultado se **verifica por tabla** contra la SOP de partida (sustituyendo los
nodos), y se compara el coste de dos niveles con el multinivel (literales y puertas).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

from academic_core.domain.digital.boolean.expr import (
    And,
    BoolExpr,
    Const,
    Not,
    Or,
    Var,
    and_,
    or_,
    to_text,
    variables,
)
from academic_core.domain.digital.boolean.truth import truth_table
from academic_core.domain.digital.mensajes import con_detalle, registrar
from academic_core.domain.digital.mensajes import error as _err
from academic_core.domain.digital.mensajes import lineas as _lineas
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import valor as _v
from academic_core.errors import ValidationError

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "dd.bool.multinivel.factorizacion_parte_suma_productos": "la factorización parte de una suma de productos de "
                                                             "literales",
    "dd.bool.multinivel.mas_terminos": "más de {max_cubos} términos",
    "dd.bool.multinivel.dos_niveles_f_literales": "Dos niveles: F = {v}  ({lit_dos_niveles} literales, "
                                                  "{puertas_dos_niveles} puertas)\nMultinivel:  F = {v2}  "
                                                  "({lit_multinivel} literales, {puertas_multinivel} puertas)\n✔ "
                                                  "Equivalentes (tabla). Factorización heurística (división algebraica "
                                                  "por núcleos): no se garantiza la mínima.",
    "dd.bool.multinivel.factorizacion_no_equivale": "la factorización no equivale",
    "dd.bool.multinivel.literales_dos_niveles_separado": "Literales: {lit_antes} en dos niveles por separado → "
                                                         "{lit_despues} con los nodos compartidos",
    "dd.bool.multinivel.cada_salida_equivale_su": "✔ Cada salida equivale a su SOP de partida (tabla, sustituyendo los "
                                                  "nodos)",
    "dd.bool.multinivel.hace_falta_menos_funcion": "hace falta al menos una función",
    "dd.bool.multinivel.no_queda_letra_libre": "no queda una letra libre para nombrar los nodos",
    "dd.bool.multinivel.salida_no_equivale": "la salida {s} no equivale",
}
registrar(TEXTOS)

Lit = tuple[str, int]          # (variable, 1 directa / 0 negada)
Cubo = frozenset               # frozenset[Lit]
MAX_CUBOS = 64
MAX_NODOS = 8


def _bad(msg: str) -> ValidationError:
    return con_detalle(ValidationError(f"INVALID_EXPR: {msg}"), msg)


# -- SOP como conjunto de cubos -----------------------------------------------------------

def cubos_de(e: BoolExpr) -> list[Cubo]:
    """Cubos de una suma de productos de literales (o error si no lo es)."""
    if isinstance(e, Const):
        if e.value == 0:
            return []
        return [frozenset()]
    terms = e.args if isinstance(e, Or) else (e,)
    out = []
    for t in terms:
        lits = t.args if isinstance(t, And) else (t,)
        c = set()
        for x in lits:
            if isinstance(x, Var):
                c.add((x.name, 1))
            elif isinstance(x, Not) and isinstance(x.arg, Var):
                c.add((x.arg.name, 0))
            else:
                raise _bad(_m("dd.bool.multinivel.factorizacion_parte_suma_productos"))
        out.append(frozenset(c))
    if len(out) > MAX_CUBOS:
        raise _bad(_m("dd.bool.multinivel.mas_terminos", max_cubos=_v(MAX_CUBOS)))
    return sorted(set(out), key=_clave_cubo)


def _clave_cubo(c: Cubo):
    return (len(c), sorted(c))


def _lit_expr(lit: Lit) -> BoolExpr:
    v, p = lit
    return Var(v) if p else Not(Var(v))


def _cubo_expr(c: Cubo) -> BoolExpr:
    return and_(*(_lit_expr(x) for x in sorted(c)))


def sop_expr(cs: Iterable[Cubo]) -> BoolExpr:
    cs = sorted(cs, key=_clave_cubo)
    return or_(*(_cubo_expr(c) for c in cs)) if cs else Const(0)


def _lits(cs: Iterable[Cubo]) -> int:
    return sum(len(c) for c in cs)


def dividir(F: Sequence[Cubo], D: Sequence[Cubo]) -> tuple[list[Cubo], list[Cubo]]:
    """División algebraica: (cociente Q, resto R) con ``F = Q·D + R``."""
    Q: set[Cubo] | None = None
    for d in D:
        q = {c - d for c in F if d <= c}
        Q = q if Q is None else Q & q
        if not Q:
            return [], list(F)
    Q = Q or set()
    producto = {q | d for q in Q for d in D}
    R = [c for c in F if c not in producto]
    return sorted(Q, key=_clave_cubo), R


def _cubo_comun(F: Sequence[Cubo]) -> Cubo:
    return frozenset.intersection(*F) if F else frozenset()


def kernels(F: Sequence[Cubo]) -> list[tuple[Cubo, tuple[Cubo, ...]]]:
    """(co-núcleo, núcleo) de la SOP, incluida ella misma si es libre de cubo."""
    out: dict[tuple[Cubo, ...], Cubo] = {}
    lits = sorted({x for c in F for x in c})

    def rec(G: list[Cubo], co: Cubo, desde: int):
        for i in range(desde, len(lits)):
            lit = lits[i]
            con = [c for c in G if lit in c]
            if len(con) < 2:
                continue
            comun = _cubo_comun(con)
            if any(lits.index(x) < i for x in comun if x != lit and x in lits):
                continue            # ya se vio por un literal anterior
            K = sorted({c - comun for c in con}, key=_clave_cubo)
            clave = tuple(K)
            if clave not in out:
                out[clave] = co | comun
            rec(K, co | comun, i + 1)

    base = list(F)
    comun = _cubo_comun(base)
    libre = sorted({c - comun for c in base}, key=_clave_cubo)
    if len(libre) >= 2:
        out[tuple(libre)] = comun
    rec(libre, comun, 0)
    return [(co, k) for k, co in out.items() if len(k) >= 2]


# -- factorización -------------------------------------------------------------------------

def _factor(F: list[Cubo]) -> BoolExpr:
    if not F:
        return Const(0)
    if len(F) == 1:
        return _cubo_expr(F[0])
    comun = _cubo_comun(F)
    if comun:
        resto = [c - comun for c in F]
        return and_(_cubo_expr(comun), _factor(resto)) if any(resto) else _cubo_expr(comun)
    mejor = None
    candidatos = [list(k) for _, k in kernels(F)]
    lits = sorted({x for c in F for x in c})
    candidatos += [[frozenset([x])] for x in lits]
    for D in candidatos:
        if D == F:
            continue
        Q, R = dividir(F, D)
        if not Q or (len(Q) == 1 and len(D) == 1 and not Q[0]):
            continue
        ahorro = _lits(F) - (_lits(Q) + _lits(D) + _lits(R))
        clave = (ahorro, -len(R), [sorted(c) for c in D])
        if ahorro > 0 and (mejor is None or clave > mejor[0]):
            mejor = (clave, Q, D, R)
    if mejor is None:
        return sop_expr(F)
    _, Q, D, R = mejor
    prod = and_(_factor(Q), _factor(D))
    return or_(prod, _factor(R)) if R else prod


def _puertas(e: BoolExpr) -> int:
    """Puertas AND/OR de la expresión como árbol (los NOT de variables no cuentan)."""
    if isinstance(e, (Var, Const)) or (isinstance(e, Not) and isinstance(e.arg, Var)):
        return 0
    return 1 + sum(_puertas(a) for a in e.children)


def _literales(e: BoolExpr) -> int:
    if isinstance(e, Var):
        return 1
    if isinstance(e, Const):
        return 0
    return sum(_literales(a) for a in e.children)


@dataclass(frozen=True)
class Factorizacion:
    original: BoolExpr
    factorizada: BoolExpr
    lit_dos_niveles: int
    lit_multinivel: int
    puertas_dos_niveles: int
    puertas_multinivel: int

    def explicacion(self) -> str:
        return (_m("dd.bool.multinivel.dos_niveles_f_literales", v=_v(to_text(self.original)),
                   lit_dos_niveles=_v(self.lit_dos_niveles), puertas_dos_niveles=_v(self.puertas_dos_niveles),
                   v2=_v(to_text(self.factorizada)), lit_multinivel=_v(self.lit_multinivel),
                   puertas_multinivel=_v(self.puertas_multinivel)))


def _iguales(a: BoolExpr, b: BoolExpr) -> bool:
    names = tuple(sorted(set(variables(a)) | set(variables(b))))
    if not names:
        return a == b
    return truth_table(a, names).minterms() == truth_table(b, names).minterms()


def factorizar(sop: BoolExpr) -> Factorizacion:
    """Factoriza una SOP; comprueba la equivalencia por tabla."""
    from academic_core.domain.digital.boolean.canonical import StepVerificationError
    F = cubos_de(sop)
    e = _factor(F)
    if not _iguales(e, sop):  # pragma: no cover - la división algebraica es exacta
        raise _err(StepVerificationError, "INTERNAL", _m("dd.bool.multinivel.factorizacion_no_equivale"))
    base = sop_expr(F)
    return Factorizacion(base, e, _literales(base), _literales(e), _puertas(base), _puertas(e))


# -- subexpresiones comunes entre salidas ---------------------------------------------------

@dataclass(frozen=True)
class Multinivel:
    nodos: tuple[tuple[str, BoolExpr], ...]        # T1 = …
    salidas: tuple[tuple[str, BoolExpr], ...]      # F = … (puede usar T1…)
    lit_antes: int
    lit_despues: int

    def explicacion(self) -> str:
        out = [f"{n} = {to_text(e)}" for n, e in self.nodos]
        out += [f"{s} = {to_text(e)}" for s, e in self.salidas]
        out.append(_m("dd.bool.multinivel.literales_dos_niveles_separado", lit_antes=_v(self.lit_antes),
                      lit_despues=_v(self.lit_despues)))
        out.append(_m("dd.bool.multinivel.cada_salida_equivale_su"))
        return _lineas(out)


def _sustituir(e: BoolExpr, nodos: Mapping[str, BoolExpr]) -> BoolExpr:
    if isinstance(e, Var):
        return nodos.get(e.name, e)
    if isinstance(e, Const):
        return e
    if isinstance(e, Not):
        return Not(_sustituir(e.arg, nodos))
    return type(e)(*(_sustituir(a, nodos) for a in e.args))


def extraer_comunes(funciones: Sequence[tuple[str, BoolExpr]]) -> Multinivel:
    """Saca núcleos comunes a varias salidas como nodos ``T1, T2…`` y factoriza el resto."""
    from academic_core.domain.digital.boolean.canonical import StepVerificationError
    if not funciones:
        raise _bad(_m("dd.bool.multinivel.hace_falta_menos_funcion"))
    usados = set()
    for _, e in funciones:
        usados |= set(variables(e))
    letra = next((c for c in "TUWZYXSRQP" if not any(v.startswith(c) for v in usados)), None)
    if letra is None:  # pragma: no cover
        raise _bad(_m("dd.bool.multinivel.no_queda_letra_libre"))
    sops = {s: cubos_de(e) for s, e in funciones}
    antes = sum(_lits(F) for F in sops.values())
    nodos: list[tuple[str, list[Cubo]]] = []
    while len(nodos) < MAX_NODOS:
        cand: dict[tuple[Cubo, ...], int] = {}
        for F in sops.values():
            for _, k in kernels(F):
                cand[k] = 0
        mejor = None
        for k in sorted(cand, key=lambda k: [sorted(c) for c in k]):
            K = list(k)
            ahorro, quien = 0, 0
            for F in sops.values():
                Q, R = dividir(F, K)
                if Q:
                    ahorro += _lits(F) - (_lits(Q) + len(Q) + _lits(R))
                    quien += 1
            ahorro -= _lits(K)
            if quien >= 2 and ahorro > 0 and (mejor is None or ahorro > mejor[0]):
                mejor = (ahorro, K)
        if mejor is None:
            break
        _, K = mejor
        nombre = f"{letra}{len(nodos) + 1}"
        nodos.append((nombre, K))
        t = frozenset([(nombre, 1)])
        for s, F in list(sops.items()):
            Q, R = dividir(F, K)
            if Q:
                sops[s] = sorted({q | t for q in Q} | set(R), key=_clave_cubo)
    nodos_e = tuple((n, _factor(K)) for n, K in nodos)
    salidas = tuple((s, _factor(sops[s])) for s, _ in funciones)
    sub = dict(nodos_e)
    for (s, original), (_, e) in zip(funciones, salidas):
        expandida = e
        for _ in range(len(nodos_e) + 1):
            expandida = _sustituir(expandida, sub)
        if not _iguales(expandida, original):  # pragma: no cover
            raise _err(StepVerificationError, "INTERNAL", _m("dd.bool.multinivel.salida_no_equivale", s=_v(s)))
    despues = sum(_literales(e) for _, e in nodos_e) + sum(_literales(e) for _, e in salidas)
    return Multinivel(nodos_e, salidas, antes, despues)
