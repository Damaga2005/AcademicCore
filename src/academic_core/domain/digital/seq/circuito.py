# SPDX-License-Identifier: MIT
"""Circuitos síncronos con registros descritos por ecuaciones, y análisis circuito → FSM.

Un :class:`CircuitoSecuencial` tiene entradas, registros (biestables D, T, JK o SR con un
reloj común, flanco ascendente) y salidas. Cada pin de un registro y cada salida es una
expresión booleana sobre las entradas y las salidas Q de los registros (lector de DL-0:
los nombres son una letra con subíndice opcional, p. ej. ``S0``, ``Q1``, ``X``).

:func:`analizar` enumera **todos** los códigos de estado (2^registros) y todas las
combinaciones de entrada: los estados se llaman por su código (bits de los registros en el
orden dado) y la máquina es Moore si ninguna salida depende de las entradas (comprobado
fila a fila), Mealy si no. Una combinación prohibida de un SR (S = R = 1) es un error.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field

from academic_core.domain.digital.boolean.expr import BoolExpr, evaluate, variables
from academic_core.domain.digital.boolean.parse import parse_expr
from academic_core.domain.digital.mensajes import campo as _campo
from academic_core.domain.digital.mensajes import con_detalle, detalle, registrar
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.seq import biestables as B
from academic_core.domain.digital.seq.fsm import FSM
from academic_core.domain.entities import DomainError
from academic_core.errors import ValidationError

#: textos (DL-13 corte 20)
TEXTOS = {
    "scir.prohibida": "{nombre} (SR) recibe S = R = 1 en el estado {estado}",
    "scir.e.expr": "{que}: {msg}",
    "scir.que.salida": "salida {k}",
    "scir.e.max_entradas": "como mucho {n} entradas",
    "scir.e.inicial": "valor inicial de {n} tiene que ser 0 o 1",
    "scir.e.pines": "{n} ({tipo}) necesita exactamente los pines {lista}",
    "scir.e.sin_registros": "hace falta al menos un registro",
    "scir.e.max_registros": "como mucho {n} registros",
    "scir.e.repetidos": "nombres de entradas y registros repetidos",
    "scir.e.raras": "{que} usa nombres que no son entradas ni registros: {lista}",
}
registrar(TEXTOS)

MAX_REGISTROS = 12
MAX_ENTRADAS = 8


def _bad(msg: str) -> ValidationError:
    return con_detalle(ValidationError(f"INVALID_SEQ_CIRCUIT: {msg}"), msg)


def _expr(x, que: str) -> BoolExpr:
    if isinstance(x, BoolExpr):
        return x
    try:
        return parse_expr(str(x))
    except ValidationError as exc:
        raise _bad(_m("scir.e.expr", que=que, msg=detalle(exc))) from None


@dataclass(frozen=True)
class Registro:
    nombre: str
    tipo: str
    pines: dict = field(hash=False)   # pin → BoolExpr
    inicial: int = 0


@dataclass
class CircuitoSecuencial:
    entradas: tuple[str, ...]
    registros: tuple[Registro, ...]
    salidas: dict          # nombre → BoolExpr

    @property
    def nombres_registros(self) -> tuple[str, ...]:
        return tuple(r.nombre for r in self.registros)


def crear(entradas: Sequence[str], registros: Iterable[tuple], salidas: Mapping[str, object]
          ) -> CircuitoSecuencial:
    """``registros``: tuplas (nombre, tipo, {pin: expresión}[, inicial])."""
    entradas = tuple(str(e) for e in entradas)
    if len(entradas) > MAX_ENTRADAS:
        raise _bad(_m("scir.e.max_entradas", n=MAX_ENTRADAS))
    regs = []
    for t in registros:
        nombre, tipo, pines = t[0], B.tipo_valido(t[1]), dict(t[2])
        ini = t[3] if len(t) > 3 else 0
        if ini not in (0, 1) or isinstance(ini, bool):
            raise _bad(_m("scir.e.inicial", n=nombre))
        if set(pines) != set(B.PINES[tipo]):
            raise _bad(_m("scir.e.pines", n=nombre, tipo=tipo, lista=", ".join(B.PINES[tipo])))
        regs.append(Registro(str(nombre), tipo,
                             {p: _expr(v, f"{nombre}.{p}") for p, v in pines.items()}, ini))
    if not regs:
        raise _bad(_m("scir.e.sin_registros"))
    if len(regs) > MAX_REGISTROS:
        raise _bad(_m("scir.e.max_registros", n=MAX_REGISTROS))
    nombres = list(entradas) + [r.nombre for r in regs]
    if len(set(nombres)) != len(nombres):
        raise _bad(_m("scir.e.repetidos"))
    sal = {str(k): _expr(v, _m("scir.que.salida", k=_campo(k))) for k, v in salidas.items()}
    conocidas = set(nombres)
    for que, e in [(f"{r.nombre}.{p}", x) for r in regs for p, x in r.pines.items()] + list(sal.items()):
        raras = set(variables(e)) - conocidas
        if raras:
            raise _bad(_m("scir.e.raras", que=que, lista=", ".join(sorted(raras))))
    return CircuitoSecuencial(entradas, tuple(regs), sal)


def _env(c: CircuitoSecuencial, codigo: int, comb: int) -> dict:
    nr, ne = len(c.registros), len(c.entradas)
    env = {r.nombre: (codigo >> (nr - 1 - k)) & 1 for k, r in enumerate(c.registros)}
    env.update({e: (comb >> (ne - 1 - k)) & 1 for k, e in enumerate(c.entradas)})
    return env


def paso(c: CircuitoSecuencial, codigo: int, comb: int) -> tuple[int, str]:
    """(código siguiente, salidas) desde ``codigo`` con la entrada ``comb``."""
    env = _env(c, codigo, comb)
    sig = 0
    for r in c.registros:
        q = env[r.nombre]
        pins = {p: evaluate(e, env) for p, e in r.pines.items()}
        qn = B.caracteristica(r.tipo, q, pins)
        if qn is None:
            msg = _m("scir.prohibida", nombre=r.nombre, estado=format(codigo, f"0{len(c.registros)}b"))
            raise con_detalle(DomainError(f"FORBIDDEN_INPUT: {msg}", code="AC-DOM-001"), msg)
        sig = (sig << 1) | qn
    out = "".join(str(evaluate(e, env)) for e in c.salidas.values())
    return sig, out


def simular(c: CircuitoSecuencial, secuencia: Iterable[int], codigo: int | None = None
            ) -> list[tuple[int, int, str, int]]:
    """(código, entrada, salidas, código siguiente) en cada ciclo."""
    if codigo is None:
        codigo = 0
        for r in c.registros:
            codigo = (codigo << 1) | r.inicial
    out = []
    for x in secuencia:
        s, o = paso(c, codigo, x)
        out.append((codigo, x, o, s))
        codigo = s
    return out


def analizar(c: CircuitoSecuencial, solo_alcanzables: bool = False) -> FSM:
    """FSM del circuito. Con ``solo_alcanzables`` solo se recorren los códigos alcanzables
    desde el inicial (un SR prohibido en un código inalcanzable no es entonces un error)."""
    nr, ne = len(c.registros), len(c.entradas)
    ini = 0
    for r in c.registros:
        ini = (ini << 1) | r.inicial
    if solo_alcanzables:
        orden, vistos, i = [ini], {ini}, 0
        while i < len(orden):
            for comb in range(1 << ne):
                s, _ = paso(c, orden[i], comb)
                if s not in vistos:
                    vistos.add(s)
                    orden.append(s)
            i += 1
        codigos = sorted(orden)
    else:
        codigos = list(range(1 << nr))
    nom = {k: format(k, f"0{nr}b") for k in codigos}
    sig, sal = {}, {}
    moore = True
    for k in codigos:
        outs = set()
        for comb in range(1 << ne):
            s, o = paso(c, k, comb)
            sig[(nom[k], comb)] = nom[s]
            sal[(nom[k], comb)] = o
            outs.add(o)
        if len(outs) > 1:
            moore = False
    if moore:
        sal = {nom[k]: sal[(nom[k], 0)] for k in codigos}
    return FSM("moore" if moore else "mealy", c.entradas, tuple(c.salidas),
               tuple(nom[k] for k in codigos), nom[ini], sig, sal)
