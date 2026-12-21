# SPDX-License-Identifier: MIT
"""DL-14 parte D: **registros diseñados con biestables** a partir de la tabla de excitación
(§22.3-D).

:func:`disenar_registro` recibe qué operación hace el registro con cada combinación de sus
entradas de control y sintetiza, **bit a bit**, la función de excitación de cada biestable
(D, T, JK o SR) con Quine-McCluskey sobre las variables que ese bit necesita (controles, su
propio Q, los vecinos, su entrada paralela y las entradas serie). Las combinaciones de
control que no se dan son indiferencias.

Convenios (los de ``seq.registros``): bits ``Q{n-1} … Q0`` (Q0 el de menos peso), entradas
paralelo ``I{n-1} … I0``. Desplazar a la **derecha** lleva cada bit hacia Q0 y entra la
serie derecha (por defecto ``R``) por Q(n−1); a la **izquierda**, hacia Q(n−1) y entra la
serie izquierda (``L``) por Q0. Operaciones: conservar, derecha, izquierda, cargar,
borrar, poner (todo a 1), rotar_derecha, rotar_izquierda y complementar.

:func:`simular_registro` aplica, flanco a flanco, las **ecuaciones sintetizadas** con la
característica de cada biestable (no la operación pedida): así la simulación comprueba la
síntesis. Cada paso da los controles, las entradas serie y paralelo que hagan falta (una que
no se da vale si el resultado no depende de ella; si depende, es un error) y, si se
quiere, el borrado asíncrono activo en ese flanco (el registro queda a 0).
"""

from __future__ import annotations

import itertools
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from academic_core.domain.digital.boolean.expr import evaluate, variables
from academic_core.domain.digital.boolean.qm import quine_mccluskey
from academic_core.domain.digital.mensajes import campo as _campo
from academic_core.domain.digital.mensajes import con_detalle, registrar
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.seq import biestables as B
from academic_core.domain.digital.seq import sintesis as S
from academic_core.errors import ValidationError

TEXTOS = {
    "rdis.e.n": "el registro tiene entre 1 y {n} bits",
    "rdis.e.controles": "entre 0 y {n} entradas de control con nombres válidos y distintos",
    "rdis.e.combinacion": "«{x}» no es una combinación de {n} controles",
    "rdis.e.operacion": "operación «{x}»: {lista}",
    "rdis.e.sin_operaciones": "hace falta al menos una operación",
    "rdis.e.nombre": "«{x}» choca con otro nombre o no es válido",
    "rdis.e.inicial": "el código inicial tiene que tener {n} bits",
    "rdis.e.falta": "falta el valor de {x} en el paso {k}",
    "rdis.e.valor": "{x} en el paso {k} tiene que ser 0 o 1",
    "rdis.e.paralelo": "la entrada paralelo del paso {k} tiene que tener {n} bits",
    "rdis.e.prohibida": "{x} recibe una combinación prohibida en el paso {k}",
    "rdis.e.qm": "la minimización de {f} no está certificada",
}
registrar(TEXTOS)

MAX_BITS = 8
MAX_CONTROLES = 3
OPERACIONES = ("conservar", "derecha", "izquierda", "cargar", "borrar", "poner",
               "rotar_derecha", "rotar_izquierda", "complementar")


def _bad(msg) -> ValidationError:
    return con_detalle(ValidationError(f"INVALID_REGISTER: {msg}"), msg)


def _nombre(x) -> str:
    s = str(x).strip()
    if not S.VAR_RE.match(s):
        raise _bad(_m("rdis.e.nombre", x=_campo(x)))
    return s


@dataclass(frozen=True)
class DisenoRegistro:
    n: int
    biestable: str
    bits: tuple[str, ...]                 # Q{n-1} … Q0
    controles: tuple[str, ...]
    operaciones: dict                     # combinación (cadena) → operación
    serie_derecha: str
    serie_izquierda: str
    paralelas: tuple[str, ...]            # I{n-1} … I0
    funciones: tuple                      # (función, pin, índice del bit k)
    variables: dict                       # función → variables que usa la minimización
    ecuaciones: dict                      # función → BoolExpr
    minimos: dict                         # función → ResultadoQM

    @property
    def coste(self) -> tuple[int, int]:
        return (sum(r.minima.coste.literales for r in self.minimos.values()),
                sum(r.minima.coste.terminos for r in self.minimos.values()))

    def entradas_usadas(self) -> tuple[str, ...]:
        usadas = set()
        for ex in self.ecuaciones.values():
            usadas |= set(variables(ex))
        orden = (*self.controles, self.serie_derecha, self.serie_izquierda, *self.paralelas)
        return tuple(x for x in orden if x in usadas)


def _siguiente(op: str, k: int, n: int, val: Mapping[str, int], q: Sequence[str],
               ser_d: str, ser_i: str, par: Sequence[str]) -> int:
    """Siguiente del bit k (índice por peso: q[k] es Qk) con la operación ``op``."""
    if op == "conservar":
        return val[q[k]]
    if op == "borrar":
        return 0
    if op == "poner":
        return 1
    if op == "complementar":
        return 1 - val[q[k]]
    if op == "cargar":
        return val[par[k]]
    if op == "derecha":
        return val[ser_d] if k == n - 1 else val[q[k + 1]]
    if op == "izquierda":
        return val[ser_i] if k == 0 else val[q[k - 1]]
    if op == "rotar_derecha":
        return val[q[(k + 1) % n]]
    return val[q[(k - 1) % n]]          # rotar_izquierda


def _necesita(op: str, k: int, n: int, q, ser_d, ser_i, par) -> set:
    if op in ("borrar", "poner"):
        return set()
    if op in ("conservar", "complementar"):
        return {q[k]}
    if op == "cargar":
        return {par[k]}
    if op == "derecha":
        return {ser_d if k == n - 1 else q[k + 1]}
    if op == "izquierda":
        return {ser_i if k == 0 else q[k - 1]}
    if op == "rotar_derecha":
        return {q[(k + 1) % n]}
    return {q[(k - 1) % n]}


def disenar_registro(n: int, operaciones: Mapping, controles: Sequence[str] = ("S1", "S0"),
                     biestable: str = "D", serie_derecha: str = "R", serie_izquierda: str = "L",
                     criterio: str = "literales") -> DisenoRegistro:
    """Registro de ``n`` bits que, con cada combinación de ``controles`` (cadena de bits,
    el primero el de más peso, o entero), hace la operación dada. Ver el docstring del
    módulo."""
    if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= MAX_BITS:
        raise _bad(_m("rdis.e.n", n=MAX_BITS))
    tipo = B.tipo_valido(biestable)
    ctr = tuple(_nombre(c) for c in controles)
    if len(ctr) > MAX_CONTROLES or len(set(ctr)) != len(ctr):
        raise _bad(_m("rdis.e.controles", n=MAX_CONTROLES))
    q = [f"Q{k}" for k in range(n)]          # q[k] = Qk
    par = [f"I{k}" for k in range(n)]
    ser_d, ser_i = _nombre(serie_derecha), _nombre(serie_izquierda)
    todos = list(ctr) + q + par + [ser_d, ser_i]
    if len(set(todos)) != len(todos):
        raise _bad(_m("rdis.e.nombre", x=_campo(", ".join(ctr + (ser_d, ser_i)))))
    ops: dict = {}
    nc = len(ctr)
    for kc, op in operaciones.items():
        if isinstance(kc, str):
            kk = kc.replace(" ", "")
            if len(kk) != nc or set(kk) - {"0", "1"}:
                raise _bad(_m("rdis.e.combinacion", x=_campo(kc), n=nc))
            kc = int(kk, 2) if kk else 0
        if isinstance(kc, bool) or not isinstance(kc, int) or not 0 <= kc < (1 << nc):
            raise _bad(_m("rdis.e.combinacion", x=_campo(kc, repr), n=nc))
        if op not in OPERACIONES:
            raise _bad(_m("rdis.e.operacion", x=_campo(op), lista=", ".join(OPERACIONES)))
        ops[kc] = op
    if not ops:
        raise _bad(_m("rdis.e.sin_operaciones"))
    funcs, vars_f, ecs, mins = [], {}, {}, {}
    for k in range(n - 1, -1, -1):
        loc = set()
        for op in ops.values():
            loc |= _necesita(op, k, n, q, ser_d, ser_i, par)
        loc.add(q[k])          # la excitación depende siempre del estado actual
        orden = [*ctr] + [x for x in (*reversed(q), ser_d, ser_i, *reversed(par)) if x in loc]
        for p in B.PINES[tipo]:
            f = f"{p}{k}"
            unos, indif = set(), set()
            for idx, bits in enumerate(itertools.product((0, 1), repeat=len(orden))):
                val = dict(zip(orden, bits, strict=True))
                comb = 0
                for c in ctr:
                    comb = (comb << 1) | val[c]
                op = ops.get(comb)
                if op is None:
                    indif.add(idx)
                    continue
                v = B.excitacion(tipo, val[q[k]], _siguiente(op, k, n, val, q, ser_d, ser_i, par))[p]
                if v is None:
                    indif.add(idx)
                elif v:
                    unos.add(idx)
            r = quine_mccluskey(len(orden), sorted(unos), sorted(indif - unos), nombres=tuple(orden),
                                criterio=criterio)
            if not r.certificado:
                raise _bad(_m("rdis.e.qm", f=f))
            funcs.append((f, p, k))
            vars_f[f] = tuple(orden)
            ecs[f] = r.minima.expr
            mins[f] = r
    return DisenoRegistro(n, tipo, tuple(reversed(q)), ctr,
                          {format(c, f"0{nc}b") if nc else "": op for c, op in sorted(ops.items())},
                          ser_d, ser_i, tuple(reversed(par)), tuple(funcs), vars_f, ecs, mins)


@dataclass(frozen=True)
class PasoRegistro:
    codigo: str               # Q{n-1} … Q0 tras el flanco
    operacion: str | None     # la pedida con esos controles (None: combinación no especificada)
    borrado: bool


def simular_registro(d: DisenoRegistro, pasos: Sequence[Mapping], inicial: str | None = None
                     ) -> tuple[PasoRegistro, ...]:
    """Cada paso: valores de los controles y de las entradas serie (por nombre), la entrada
    paralelo como ``"I": "0110"`` (I{n-1} … I0) o bit a bit (``"I3": 1``), y
    ``"borrado": 1`` para el borrado asíncrono activo en ese flanco."""
    n = d.n
    c = inicial if inicial is not None else "0" * n
    c = str(c).replace(" ", "")
    if len(c) != n or set(c) - {"0", "1"}:
        raise _bad(_m("rdis.e.inicial", n=n))
    out = []
    for i, p in enumerate(pasos, start=1):
        val = {f"Q{n - 1 - j}": int(ch) for j, ch in enumerate(c)}
        for nm, v in p.items():
            if nm == "borrado":
                continue
            if nm == "I":
                s = str(v).replace(" ", "")
                if len(s) != n or set(s) - {"0", "1"}:
                    raise _bad(_m("rdis.e.paralelo", k=i, n=n))
                for j, ch in enumerate(s):
                    val[f"I{n - 1 - j}"] = int(ch)
                continue
            if v not in (0, 1) or isinstance(v, bool):
                raise _bad(_m("rdis.e.valor", x=_campo(nm), k=i))
            val[str(nm)] = v
        borrado = bool(p.get("borrado", 0))
        comb = 0
        for x in d.controles:
            if x not in val:
                raise _bad(_m("rdis.e.falta", x=x, k=i))
            comb = (comb << 1) | val[x]
        op = d.operaciones.get(format(comb, f"0{len(d.controles)}b") if d.controles else "")
        if borrado:
            c = "0" * n
            out.append(PasoRegistro(c, op, True))
            continue
        nuevo = ""
        for k in range(n - 1, -1, -1):
            # las entradas que no da el paso: valen si el siguiente no depende de ellas
            fk = [(f, pp) for f, pp, kk in d.funciones if kk == k]
            faltan = sorted({v for f, _ in fk for v in variables(d.ecuaciones[f])} - set(val))
            if len(faltan) > 10:
                raise _bad(_m("rdis.e.falta", x=", ".join(faltan), k=i))
            resultados = set()
            for bits in itertools.product((0, 1), repeat=len(faltan)):
                env = {**val, **dict(zip(faltan, bits, strict=True))}
                pins = {pp: evaluate(d.ecuaciones[f], env) for f, pp in fk}
                resultados.add(B.caracteristica(d.biestable, val[f"Q{k}"], pins))
            if len(resultados) > 1:
                raise _bad(_m("rdis.e.falta", x=", ".join(faltan), k=i))
            qn = resultados.pop()
            if qn is None:
                raise _bad(_m("rdis.e.prohibida", x=f"Q{k}", k=i))
            nuevo += str(qn)
        c = nuevo
        out.append(PasoRegistro(c, op, False))
    return tuple(out)


__all__ = [
    "MAX_BITS",
    "MAX_CONTROLES",
    "OPERACIONES",
    "DisenoRegistro",
    "PasoRegistro",
    "disenar_registro",
    "simular_registro",
]
