# SPDX-License-Identifier: MIT
"""Tabla de verdad, minitérminos, maxitérminos e indiferentes (DL-0, §5.1).

Convenio de filas: binario natural con la **primera variable como bit de más
peso** (``A B C`` → fila 5 = ``101``). Orden Gray disponible con ``gray_order``.

Implementación: cada salida se guarda como dos máscaras enteras de ``2**n``
bits (``unos`` e ``indiferentes``) y la expresión se evalúa **sobre todas las
filas a la vez** con operaciones de bits. Es un camino distinto de la
evaluación recursiva fila a fila de ``expr.evaluate``; las pruebas cruzan los
dos (y además contra el motor F8-Q y contra ``eval`` de Python).
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from functools import lru_cache

from academic_core.domain.digital.boolean.expr import (
    VAR_RE,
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
    _natural,
    to_text,
    variables,
    walk,
)
from academic_core.domain.digital.mensajes import campo as _campo
from academic_core.domain.digital.mensajes import con_detalle, registrar
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import palabra as _palabra
from academic_core.domain.digital.mensajes import valor as _v
from academic_core.errors import ValidationError

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "dd.bool.truth.demasiadas_variables_maximo_tabla": "demasiadas variables: {n} (máximo {max_variables} para una "
                                                       "tabla exhaustiva)",
    "dd.bool.truth.nombre_variable_no_valido": "nombre de variable no válido: {v}",
    "dd.bool.truth.variable_repetida": "variable repetida",
    "dd.bool.truth.variable_no_esta_entre": "la variable {name} no está entre las columnas de la tabla",
    "dd.bool.truth.nodo_desconocido": "nodo desconocido {name}",
    "dd.bool.truth.salidas_deben_tener_nombres": "las salidas deben tener nombres distintos y haber al menos una",
    "dd.bool.truth.mascara_unos_otra_indiferentes": "una máscara de unos y otra de indiferentes por salida",
    "dd.bool.truth.mascara_fuera_rango_filas": "máscara fuera del rango de filas",
    "dd.bool.truth.fila_no_puede_ser": "una fila no puede ser 1 e indiferente a la vez",
    "dd.bool.truth.hay_varias_salidas_indica": "hay varias salidas: indica cuál",
    "dd.bool.truth.no_existe_salida": "no existe la salida {output}",
    "dd.bool.truth.fila_fuera_rango_0": "fila {row} fuera de rango (0..{v})",
    "dd.bool.truth.orden_desconocido_binario_gray": "orden desconocido {order} (binario o gray)",
    "dd.bool.truth.numero_variables_fuera_rango": "número de variables fuera de rango: {n}",
    "dd.bool.truth.no_hay_ninguna_expresion": "no hay ninguna expresión",
    "dd.bool.truth.salida_no_boolexpr": "la salida {name} no es una BoolExpr",
    "dd.bool.truth.fuera_rango_0": "{what} {i} fuera de rango (0..{v})",
    "dd.bool.truth.repetido": "{what} {i} repetido",
    "dd.bool.truth.fila_no_puede_ser_2": "una fila no puede ser minitérmino e indiferente a la vez",
}
registrar(TEXTOS)

#: Tope de variables de una tabla exhaustiva (1 048 576 filas). Más allá, DL-4 (BDD/SAT).
MAX_VARIABLES = 20
SCHEMA = "dl-truth-table/1"


def _bad(msg: str) -> ValidationError:
    return con_detalle(ValidationError(f"INVALID_TABLE: {msg}"), msg)


def _check_vars(names: Sequence[str]) -> tuple[str, ...]:
    names = tuple(names)
    if len(names) > MAX_VARIABLES:
        raise _bad(_m("dd.bool.truth.demasiadas_variables_maximo_tabla", n=_v(len(names)),
                      max_variables=_v(MAX_VARIABLES)))
    for v in names:
        if not isinstance(v, str) or not VAR_RE.fullmatch(v):
            raise _bad(_m("dd.bool.truth.nombre_variable_no_valido", v=_campo(v, repr)))
    if len(set(names)) != len(names):
        raise _bad(_m("dd.bool.truth.variable_repetida"))
    return names


@lru_cache(maxsize=256)
def column_mask(n: int, k: int) -> int:
    """Máscara de la variable ``k`` (0 = más peso) en una tabla de ``n`` variables."""
    b = 1 << (n - 1 - k)            # longitud de cada bloque de ceros o unos
    unit = ((1 << b) - 1) << b       # «0…01…1» de longitud 2b (unos en las filas altas)
    reps = (1 << n) // (2 * b)
    return unit * (((1 << (2 * b * reps)) - 1) // ((1 << (2 * b)) - 1))


def _mask(e: BoolExpr, cols: Mapping[str, int], full: int, memo: dict) -> int:
    hit = memo.get(e)
    if hit is not None:
        return hit
    t = type(e)
    if t is Const:
        r = full if e.value else 0
    elif t is Var:
        try:
            r = cols[e.name]
        except KeyError:
            raise _bad(_m("dd.bool.truth.variable_no_esta_entre", name=_v(e.name))) from None
    elif t is Not:
        r = full ^ _mask(e.arg, cols, full, memo)
    else:
        ms = [_mask(a, cols, full, memo) for a in e.args]
        if t in (And, Nand):
            r = full
            for m in ms:
                r &= m
            if t is Nand:
                r ^= full
        elif t in (Or, Nor):
            r = 0
            for m in ms:
                r |= m
            if t is Nor:
                r ^= full
        elif t in (Xor, Xnor):
            r = 0
            for m in ms:
                r ^= m
            if t is Xnor:
                r ^= full
        elif t is Implies:
            r = (full ^ ms[0]) | ms[1]
        elif t is Iff:
            r = full ^ (ms[0] ^ ms[1])
        else:  # pragma: no cover
            raise _bad(_m("dd.bool.truth.nodo_desconocido", name=_v(t.__name__)))
    memo[e] = r
    return r


@dataclass(frozen=True)
class TruthTable:
    """Tabla de verdad de una o varias salidas sobre las mismas variables."""

    variables: tuple[str, ...]
    outputs: tuple[str, ...]
    ones: tuple[int, ...]          # máscara de filas a 1, por salida
    dont_care: tuple[int, ...]     # máscara de filas indiferentes (X), por salida

    def __post_init__(self):
        _check_vars(self.variables)
        if not self.outputs or len(set(self.outputs)) != len(self.outputs):
            raise _bad(_m("dd.bool.truth.salidas_deben_tener_nombres"))
        if not (len(self.ones) == len(self.dont_care) == len(self.outputs)):
            raise _bad(_m("dd.bool.truth.mascara_unos_otra_indiferentes"))
        full = self.full
        for o, d in zip(self.ones, self.dont_care):
            if o < 0 or d < 0 or o & ~full or d & ~full:
                raise _bad(_m("dd.bool.truth.mascara_fuera_rango_filas"))
            if o & d:
                raise _bad(_m("dd.bool.truth.fila_no_puede_ser"))

    # -- tamaño ------------------------------------------------------------------
    @property
    def n(self) -> int:
        return len(self.variables)

    @property
    def size(self) -> int:
        return 1 << self.n

    @property
    def full(self) -> int:
        return (1 << self.size) - 1

    def _o(self, output: str | None) -> int:
        if output is None:
            if len(self.outputs) != 1:
                raise _bad(_m("dd.bool.truth.hay_varias_salidas_indica"))
            return 0
        try:
            return self.outputs.index(output)
        except ValueError:
            raise _bad(_m("dd.bool.truth.no_existe_salida", output=_campo(output, repr))) from None

    # -- consultas ---------------------------------------------------------------
    def bits(self, row: int) -> tuple[int, ...]:
        if not 0 <= row < self.size:
            raise _bad(_m("dd.bool.truth.fila_fuera_rango_0", row=_v(row), v=_v(self.size - 1)))
        return tuple((row >> (self.n - 1 - k)) & 1 for k in range(self.n))

    def value(self, row: int, output: str | None = None) -> int | None:
        """0, 1 o ``None`` (indiferente, X)."""
        j = self._o(output)
        self.bits(row)
        if (self.dont_care[j] >> row) & 1:
            return None
        return (self.ones[j] >> row) & 1

    def minterms(self, output: str | None = None) -> tuple[int, ...]:
        return _indices(self.ones[self._o(output)])

    def dont_cares(self, output: str | None = None) -> tuple[int, ...]:
        return _indices(self.dont_care[self._o(output)])

    def maxterms(self, output: str | None = None) -> tuple[int, ...]:
        j = self._o(output)
        return _indices(self.full & ~(self.ones[j] | self.dont_care[j]))

    def rows(self, order: str = "binario") -> Iterator[tuple[int, tuple[int, ...],
                                                          tuple[int | None, ...]]]:
        """``(índice, bits de entrada, valores de salida)`` en orden binario o Gray."""
        idx: Iterable[int] = range(self.size) if order == "binario" else gray_order(self.n) \
            if order == "gray" else None
        if idx is None:
            raise _bad(_m("dd.bool.truth.orden_desconocido_binario_gray", order=_campo(order, repr)))
        for i in idx:
            yield i, self.bits(i), tuple(self.value(i, o) for o in self.outputs)

    def same_function(self, other: TruthTable) -> bool:
        """Mismas variables (en el mismo orden), salidas, unos e indiferentes."""
        return (self.variables, self.outputs, self.ones, self.dont_care) == (
            other.variables, other.outputs, other.ones, other.dont_care)

    # -- identidad reproducible --------------------------------------------------
    def canonical_json(self) -> str:
        return json.dumps({"schema": SCHEMA, "variables": list(self.variables),
                           "outputs": [{"name": o, "ones": format(m, "x"), "dc": format(d, "x")}
                                       for o, m, d in zip(self.outputs, self.ones,
                                                          self.dont_care)]},
                          sort_keys=True, separators=(",", ":"), ensure_ascii=False)

    def digest(self) -> str:
        return hashlib.sha256(SCHEMA.encode() + b"\x00" + self.canonical_json().encode()).hexdigest()

    def to_csv(self, order: str = "binario") -> str:
        """CSV (coma, ``\n``) con cabecera ``fila,<variables>,<salidas>``; X para indiferentes."""
        lines = [",".join(["fila", *self.variables, *self.outputs])]
        for i, bits, vals in self.rows(order):
            lines.append(",".join([str(i), *map(str, bits),
                                   *("X" if v is None else str(v) for v in vals)]))
        return "\n".join(lines) + "\n"

    def to_latex(self, order: str = "binario") -> str:
        """Entorno ``tabular`` de LaTeX (sin paquetes extra); ``\times`` para indiferentes."""
        cols = "r|" + "c" * self.n + "|" + "c" * len(self.outputs)
        esc = [x.replace("_", "\\_") for x in (*self.variables, *self.outputs)]
        head = " & ".join(["\\#", *esc]) + " \\\\ \\hline"
        lines = [f"\\begin{{tabular}}{{{cols}}}", head]
        for i, bits, vals in self.rows(order):
            cells = [str(i), *map(str, bits), *("$\\times$" if v is None else str(v) for v in vals)]
            lines.append(" & ".join(cells) + " \\\\")
        lines.append("\\end{tabular}")
        return "\n".join(lines)

    def to_markdown(self, order: str = "binario") -> str:
        head = ["#", *self.variables, *self.outputs]
        lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
        for i, bits, vals in self.rows(order):
            cells = [str(i), *map(str, bits), *("X" if v is None else str(v) for v in vals)]
            lines.append("| " + " | ".join(cells) + " |")
        return "\n".join(lines)


def _indices(mask: int) -> tuple[int, ...]:
    out = []
    while mask:
        low = mask & -mask
        out.append(low.bit_length() - 1)
        mask ^= low
    return tuple(out)


def gray_order(n: int) -> tuple[int, ...]:
    """Índices de fila en código Gray reflejado (``0,1,3,2,6,7,5,4`` para 3 variables)."""
    if not 0 <= n <= MAX_VARIABLES:
        raise _bad(_m("dd.bool.truth.numero_variables_fuera_rango", n=_v(n)))
    return tuple(i ^ (i >> 1) for i in range(1 << n))


def truth_table(expr: BoolExpr | Mapping[str, BoolExpr],
                variables_order: Sequence[str] | None = None) -> TruthTable:
    """Tabla de una expresión (salida ``F``) o de un dict ``{salida: expresión}``.

    ``variables_order`` fija las columnas (puede incluir variables que no
    aparecen); por defecto, las de la(s) expresión(es) en orden canónico.
    """
    exprs = {"F": expr} if isinstance(expr, BoolExpr) else dict(expr)
    if not exprs:
        raise _bad(_m("dd.bool.truth.no_hay_ninguna_expresion"))
    for name, e in exprs.items():
        if not isinstance(e, BoolExpr):
            raise _bad(_m("dd.bool.truth.salida_no_boolexpr", name=_campo(name, repr)))
    if variables_order is None:
        seen: set[str] = set()
        for e in exprs.values():
            seen.update(variables(e))
        variables_order = tuple(sorted(seen, key=lambda s: (_natural(s), s)))
    names = _check_vars(variables_order)
    n = len(names)
    full = (1 << (1 << n)) - 1
    cols = {v: column_mask(n, k) for k, v in enumerate(names)}
    memo: dict = {}
    ones = tuple(_mask(e, cols, full, memo) for e in exprs.values())
    return TruthTable(names, tuple(exprs), ones, tuple(0 for _ in ones))


def truth_table_from_indices(variables_order: Sequence[str], ones: Iterable[int],
                             dont_cares: Iterable[int] = (), output: str = "F") -> TruthTable:
    """Tabla desde listas de minitérminos e indiferentes (``Σm(…) + d(…)``)."""
    names = _check_vars(variables_order)
    size = 1 << len(names)
    masks = []
    for what, seq in (("minitérmino", ones), ("indiferente", dont_cares)):
        m = 0
        for i in seq:
            if isinstance(i, bool) or not isinstance(i, int) or not 0 <= i < size:
                raise _bad(_m("dd.bool.truth.fuera_rango_0", what=_palabra(what), i=_campo(i, repr), v=_v(size - 1)))
            if (m >> i) & 1:
                raise _bad(_m("dd.bool.truth.repetido", what=_palabra(what), i=_v(i)))
            m |= 1 << i
        masks.append(m)
    if masks[0] & masks[1]:
        raise _bad(_m("dd.bool.truth.fila_no_puede_ser_2"))
    return TruthTable(names, (output,), (masks[0],), (masks[1],))


def intermediate_columns(expr: BoolExpr, variables_order: Sequence[str] | None = None
                         ) -> tuple[tuple[str, tuple[int, ...]], ...]:
    """Columnas intermedias (§5.1): cada subexpresión no atómica, de dentro a fuera,
    con la lista de filas donde vale 1."""
    names = _check_vars(variables_order if variables_order is not None else variables(expr))
    n = len(names)
    full = (1 << (1 << n)) - 1
    cols = {v: column_mask(n, k) for k, v in enumerate(names)}
    memo: dict = {}
    subs = [e for e in walk(expr) if not isinstance(e, (Var, Const))]
    out, seen = [], set()
    for e in sorted(subs, key=lambda s: (s.depth, s)):
        if e in seen:
            continue
        seen.add(e)
        out.append((to_text(e), _indices(_mask(e, cols, full, memo))))
    return tuple(out)
