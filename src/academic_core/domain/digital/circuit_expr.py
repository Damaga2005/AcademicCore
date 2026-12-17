# SPDX-License-Identifier: MIT
"""Del circuito dibujado (``digital-design/1``) a expresiones booleanas (DL-0, §5.1).

«La tabla de verdad se genera desde una expresión **y** desde un circuito
dibujado, y ambas coinciden» (§18.2, criterio 4). Este módulo es el puente:
cada puerta se convierte en una :class:`BoolExpr` sobre las entradas, en orden
topológico (sin recursión), y la tabla sale de ``truth_table``.

Reglas:

- Solo se traduce un diseño **sin errores de DRC** (falla cerrado: un pin
  suelto o un bucle no tienen función booleana).
- Toda entrada (INPUT) es una variable, sea cual sea su estímulo.
- Nombre de variable: el id de la entrada si ya es un nombre válido (``A``,
  ``x1``); si no (``in1``), la primera letra libre ``A…Z``, ``a…z``. La
  correspondencia se devuelve para mostrarla.
- Salidas: si el diseño tiene salidas explícitas (``OUTPUT``, DL-3), esas y solo
  esas; si no, las puertas cuya salida no alimenta nada. ``todas=True`` devuelve
  también las intermedias.
- Las constantes (``CONST0``/``CONST1``, DL-3) son ``Const``, no variables. Los
  buses y las etiquetas de red no llegan aquí: ``esquema.aplanar`` los resuelve antes.
"""

from __future__ import annotations

import string
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from academic_core.domain.digital.boolean.expr import (
    VAR_RE,
    And,
    BoolExpr,
    Const,
    Nand,
    Nor,
    Not,
    Or,
    Var,
    Xnor,
    Xor,
    _natural,
)
from academic_core.domain.digital.mensajes import Compuesto as _Compuesto
from academic_core.domain.digital.mensajes import con_detalle, registrar
from academic_core.domain.digital.mensajes import junto as _junto
from academic_core.domain.digital.mensajes import m as _m
from academic_core.errors import ValidationError

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "dd.circuit_expr.demasiadas_entradas_nombrarlas_letra": "demasiadas entradas para nombrarlas con una letra",
    "dd.circuit_expr.diseno_tiene_bucle_combinacional": "el diseño tiene un bucle combinacional",
    "dd.circuit_expr.circuito_tiene_biestables_tiene": "el circuito tiene biestables: tiene estado y no define una "
                                                       "función de las entradas; simúlalo en «Temporización» o en el "
                                                       "modo en vivo, o analízalo en «Secuencial»",
    "dd.circuit_expr.circuito_tiene_tres_estados": "el circuito tiene tres estados, drenador abierto o pull-up: sus "
                                                   "redes pueden valer Z o X, así que no define una función 0/1 por sí "
                                                   "solo; simúlalo en «Temporización» o en el modo en vivo",
    "dd.circuit_expr.circuito_tiene_errores_diseno": "el circuito tiene errores de diseño y no define una función: ",
    "dd.circuit_expr.anade_menos_puerta": "añade al menos una puerta",
    "dd.circuit_expr.diseno_tiene_bucle_combinacional_2": "el diseño tiene un bucle combinacional",
}
registrar(TEXTOS)

INPUT = "INPUT"
OUTPUT = "OUTPUT"
CONSTS = {"CONST0": 0, "CONST1": 1}
_GATE = {"AND": And, "OR": Or, "XOR": Xor, "XNOR": Xnor, "NAND": Nand, "NOR": Nor}
_LETTERS = string.ascii_uppercase + string.ascii_lowercase


def _bad(msg: str) -> ValidationError:
    return con_detalle(ValidationError(f"INVALID_DESIGN: {msg}"), msg)


@dataclass(frozen=True)
class FuncionCircuito:
    """Resultado de traducir un diseño: expresión por salida y nombres de variables."""

    salidas: tuple[str, ...]                  # ids de puerta, en orden natural
    exprs: Mapping[str, BoolExpr]             # id de puerta → expresión
    variables: tuple[tuple[str, str], ...]    # (id de entrada, variable)

    @property
    def orden(self) -> tuple[str, ...]:
        return tuple(v for _, v in self.variables)

    def tabla(self):
        from academic_core.domain.digital.boolean.truth import truth_table
        return truth_table({s: self.exprs[s] for s in self.salidas}, self.orden)


def nombres_de_variables(input_ids: Iterable[str]) -> tuple[tuple[str, str], ...]:
    ids = sorted(input_ids, key=lambda s: (_natural(s), s))
    used = {i for i in ids if VAR_RE.fullmatch(i)}
    free = (c for c in _LETTERS if c not in used)
    out = []
    for i in ids:
        if VAR_RE.fullmatch(i):
            out.append((i, i))
        else:
            try:
                out.append((i, next(free)))
            except StopIteration:
                raise _bad(_m("dd.circuit_expr.demasiadas_entradas_nombrarlas_letra")) from None
    return tuple(out)


def exprs_sin_comprobar(elements: Mapping[str, Mapping], wires: Iterable) -> FuncionCircuito:
    """Traducción sin pasar el DRC (lo usa el propio DRC). Supone un diseño válido."""
    names = nombres_de_variables(e for e, d in elements.items() if d.get("type") == INPUT)
    var_of = dict(names)
    src: dict[tuple[str, int], str] = {}
    fanout: dict[str, int] = {}
    for s, d, p in wires:
        src[(d, p)] = s
        fanout[s] = fanout.get(s, 0) + 1
    hojas = {e for e, d in elements.items() if d.get("type") == INPUT or d.get("type") in CONSTS}
    gates = {g: e for g, e in elements.items() if g not in hojas}

    def aridad(e) -> int:
        return 1 if e.get("type") == OUTPUT else int(e["n"])

    conjunto = set(gates)                    # una sola vez (antes, una por puerta: cuadrático)
    deps = {g: {src[(g, p)] for p in range(aridad(e))} & conjunto for g, e in gates.items()}
    exprs: dict[str, BoolExpr] = {}
    ready = sorted((g for g, d in deps.items() if not d), key=lambda s: (_natural(s), s))
    pending = {g: set(d) for g, d in deps.items()}
    users: dict[str, list[str]] = {g: [] for g in gates}
    for g, d in deps.items():
        for x in d:
            users[x].append(g)

    def hoja(s: str) -> BoolExpr:
        t = elements[s].get("type")
        return Const(CONSTS[t]) if t in CONSTS else Var(var_of[s])

    while ready:
        g = ready.pop()
        e = gates[g]
        ins = [exprs[s] if s in gates else hoja(s) for s in
               (src[(g, p)] for p in range(aridad(e)))]
        if e["type"] == OUTPUT:
            exprs[g] = ins[0]
        else:
            exprs[g] = Not(ins[0]) if e["type"] == "NOT" else _GATE[e["type"]](*ins)
        for u in users[g]:
            pending[u].discard(g)
            if not pending[u]:
                ready.append(u)
    if len(exprs) != len(gates):
        raise _bad(_m("dd.circuit_expr.diseno_tiene_bucle_combinacional"))
    explicitas = [g for g, e in gates.items() if e.get("type") == OUTPUT]
    outs = tuple(sorted(explicitas or (g for g in gates if fanout.get(g, 0) == 0),
                        key=lambda s: (_natural(s), s)))
    return FuncionCircuito(outs, exprs, names)


def _comprobar(elements: Mapping[str, Mapping], wires: list, *, semantica: bool = True) -> None:
    from academic_core.domain.digital.drc import (
        check_design,
        cinco_valores,
        secuenciales,
    )

    if secuenciales(elements):
        raise _bad(_m("dd.circuit_expr.circuito_tiene_biestables_tiene"))
    if cinco_valores(elements):
        raise _bad(_m("dd.circuit_expr.circuito_tiene_tres_estados"))
    errores = [h for h in check_design(elements, wires, semantica=semantica)
               if h.gravedad == "error"]
    if errores:
        raise _bad(_junto(_m("dd.circuit_expr.circuito_tiene_errores_diseno"),
                          _Compuesto((f"{h.elemento}: {h.mensaje}" for h in errores[:4]), "; ")))
    if not any(e.get("type") in _GATE or e.get("type") == "NOT" or e.get("type") == OUTPUT
               for e in elements.values()):
        raise _bad(_m("dd.circuit_expr.anade_menos_puerta"))


def design_to_exprs(elements: Mapping[str, Mapping], wires: Iterable, *,
                    todas: bool = False) -> FuncionCircuito:
    """Expresiones del circuito. Lanza ``ValidationError`` si el DRC da algún error."""
    wires = list(wires)
    _comprobar(elements, wires)
    f = exprs_sin_comprobar(elements, wires)
    if todas:
        allg = tuple(sorted(f.exprs, key=lambda s: (_natural(s), s)))
        return FuncionCircuito(allg, f.exprs, f.variables)
    return f



def evaluar_plano(elements: Mapping[str, Mapping], wires: Iterable,
                  entradas: Mapping[str, int]) -> dict[str, int]:
    """Valor 0/1 de cada elemento de un diseño plano combinacional con las entradas dadas
    (id → 0/1; las que faltan, 0), puerta a puerta en orden topológico. Mismas
    comprobaciones que :func:`design_to_exprs` (falla cerrado), pero sin construir
    expresiones: sirve para redes grandes (los bloques de DL-9) en las que las expresiones
    en árbol no caben."""
    wires = list(wires)
    _comprobar(elements, wires, semantica=False)  # DRC-10 semántico solo avisa
    src = {(d, p): s for s, d, p in wires}
    val: dict[str, int] = {}
    pend = []
    for eid, e in elements.items():
        t = e.get("type")
        if t == INPUT:
            val[eid] = int(entradas.get(eid, 0)) & 1
        elif t in CONSTS:
            val[eid] = CONSTS[t]
        else:
            pend.append(eid)
    usuarios: dict[str, list[str]] = {}
    faltan: dict[str, int] = {}
    for g in pend:
        e = elements[g]
        n = 1 if e["type"] in (OUTPUT, "NOT") else int(e["n"])
        ins = [src[(g, p)] for p in range(n)]
        faltan[g] = sum(1 for i in ins if i not in val)
        for i in ins:
            if i not in val:
                usuarios.setdefault(i, []).append(g)
    listos = [g for g in pend if faltan[g] == 0]
    while listos:
        g = listos.pop()
        e = elements[g]
        t = e["type"]
        n = 1 if t in (OUTPUT, "NOT") else int(e["n"])
        xs = [val[src[(g, p)]] for p in range(n)]
        if t == OUTPUT:
            v = xs[0]
        elif t == "NOT":
            v = 1 - xs[0]
        elif t in ("AND", "NAND"):
            v = int(all(xs))
        elif t in ("OR", "NOR"):
            v = int(any(xs))
        else:
            v = sum(xs) & 1
        if t in ("NAND", "NOR", "XNOR"):
            v = 1 - v
        val[g] = v
        for u in usuarios.get(g, ()):
            faltan[u] -= 1
            if faltan[u] == 0:
                listos.append(u)
    if len(val) != len(elements):
        raise _bad(_m("dd.circuit_expr.diseno_tiene_bucle_combinacional_2"))
    return val
