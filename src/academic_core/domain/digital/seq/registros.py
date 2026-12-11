# SPDX-License-Identifier: MIT
"""Registros (§8.2) como circuitos síncronos con biestables D (``circuito.crear``).

Bits ``Q{n-1} … Q0`` (Q0 el de menos peso); las entradas paralelo son ``I{n-1} … I0``.
Las ecuaciones de cada D son multiplexores escritos como suma de productos.

- :func:`paralelo`: PIPO; con ``carga`` añade la entrada L (L = 1 carga, L = 0 conserva).
- :func:`desplazamiento`: SISO, SIPO, PISO o PIPO por la **derecha** (de Q(n−1) hacia Q0):
  la entrada serie ``E`` entra por Q(n−1) y la salida serie es Q0.
  PISO y PIPO tienen L: con L = 1 cargan I, con L = 0 desplazan.
- :func:`universal`: selección S1 S0 = 00 conserva, 01 desplaza a la derecha (entra ``R``
  por Q(n−1)), 10 desplaza a la izquierda (entra ``L`` por Q0), 11 carga I. Es el convenio
  de este módulo; no se dice que coincida pin a pin con ningún circuito comercial.

Entradas como mucho 8 (las del analizador): universal hasta 4 bits, PISO/PIPO de
desplazamiento hasta 6 y paralelo con carga hasta 7.
La referencia de las pruebas es una lista de Python desplazada a mano (no estas ecuaciones).
"""

from __future__ import annotations

from academic_core.domain.digital.boolean.expr import And, BoolExpr, Not, Or, Var
from academic_core.domain.digital.mensajes import con_detalle, registrar, valor
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.seq import circuito as C
from academic_core.errors import ValidationError

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "sreg.numero_bits_tiene_ser": "el número de bits tiene que ser un entero entre 1 y {maximo}",
    "sreg.modo": "modo «{modo}»: {v}",
    "sreg.registro_desplazamiento_necesita_menos": "un registro de desplazamiento necesita al menos 2 bits",
}
registrar(TEXTOS)

MODOS = ("SISO", "SIPO", "PISO", "PIPO")


def _bad(msg: str) -> ValidationError:
    return con_detalle(ValidationError(f"INVALID_REGISTER: {msg}"), msg)


def _n(n, maximo: int) -> int:
    if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= maximo:
        raise _bad(_m("sreg.numero_bits_tiene_ser", maximo=valor(maximo)))
    return n


def _mux2(sel: BoolExpr, si0: BoolExpr, si1: BoolExpr) -> BoolExpr:
    return Or(And(Not(sel), si0), And(sel, si1))


def _q(k: int) -> Var:
    return Var(f"Q{k}")


def _regs(n: int, d) -> list:
    return [(f"Q{k}", "D", {"D": d(k)}) for k in range(n - 1, -1, -1)]


def _salidas_bits(n: int) -> dict:
    return {f"Y{k}": _q(k) for k in range(n - 1, -1, -1)}


def paralelo(n: int, carga: bool = True) -> C.CircuitoSecuencial:
    n = _n(n, 7 if carga else 8)
    ent = (["L"] if carga else []) + [f"I{k}" for k in range(n - 1, -1, -1)]
    if carga:
        return C.crear(ent, _regs(n, lambda k: _mux2(Var("L"), _q(k), Var(f"I{k}"))),
                       _salidas_bits(n))
    return C.crear(ent, _regs(n, lambda k: Var(f"I{k}")), _salidas_bits(n))


def desplazamiento(n: int, modo: str = "SISO") -> C.CircuitoSecuencial:
    if modo not in MODOS:
        raise _bad(_m("sreg.modo", modo=valor(modo), v=valor(', '.join(MODOS))))
    paral = modo in ("PISO", "PIPO")
    n = _n(n, 6 if paral else 12)
    if n < 2 and modo != "PIPO":
        raise _bad(_m("sreg.registro_desplazamiento_necesita_menos"))

    def serie(k: int) -> BoolExpr:
        return Var("E") if k == n - 1 else _q(k + 1)

    if paral:
        ent = ["L", "E"] + [f"I{k}" for k in range(n - 1, -1, -1)]
        d = lambda k: _mux2(Var("L"), serie(k), Var(f"I{k}"))  # noqa: E731
    else:
        ent = ["E"]
        d = serie
    sal = _salidas_bits(n) if modo in ("SIPO", "PIPO") else {"S": _q(0)}
    return C.crear(ent, _regs(n, d), sal)


def universal(n: int) -> C.CircuitoSecuencial:
    n = _n(n, 4)
    s1, s0 = Var("S1"), Var("S0")

    def d(k: int) -> BoolExpr:
        der = Var("R") if k == n - 1 else _q(k + 1)
        izq = Var("L") if k == 0 else _q(k - 1)
        return Or(And(Not(s1), Not(s0), _q(k)), And(Not(s1), s0, der),
                  And(s1, Not(s0), izq), And(s1, s0, Var(f"I{k}")))

    ent = ["S1", "S0", "R", "L"] + [f"I{k}" for k in range(n - 1, -1, -1)]
    return C.crear(ent, _regs(n, d), _salidas_bits(n))
