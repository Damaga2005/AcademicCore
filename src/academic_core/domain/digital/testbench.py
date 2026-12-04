# SPDX-License-Identifier: MIT
"""Banco de pruebas y aserciones combinacionales (DL-4, §7.2, §11.1).

- **Vectores**: entradas y salidas esperadas (``None`` = no importa). Generadores:
  exhaustivo (contador binario, hasta 16 entradas), aleatorio **sembrado**
  (reproducible) y lectura de CSV (cabecera con entradas y salidas).
- **Ejecución**: sobre expresiones (``evaluate``) o sobre un diseño ``digital-design/1``
  simulado con el **motor certificado F8-Q**, vector a vector. Se marca ✔/✘ por vector
  y se señala el primer fallo.
- **Modelo de referencia**: las salidas esperadas pueden salir de una expresión (el
  «modelo dorado») en vez de escribirse.
- **Aserciones**: «siempre que P, Q» (``si A·B entonces Y``) se comprueba para todas las
  entradas (tabla, BDD o SAT, con contraejemplo mínimo). Las aserciones **temporales**
  (relojes, estabilidad entre flancos) necesitan el motor con tiempo y la lógica
  secuencial (DL-5, DL-8) y no están aquí.
"""

from __future__ import annotations

import csv
import io
import random
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

from academic_core.domain.digital.boolean.expr import BoolExpr, Not, and_, evaluate
from academic_core.errors import ValidationError

MAX_EXHAUSTIVO = 16
MAX_VECTORES = 65536


def _bad(msg: str) -> ValidationError:
    return ValidationError(f"INVALID_TESTBENCH: {msg}")


@dataclass(frozen=True)
class Vector:
    entradas: tuple[tuple[str, int], ...]
    esperadas: tuple[tuple[str, int | None], ...] = ()

    @property
    def env(self) -> dict[str, int]:
        return dict(self.entradas)


@dataclass(frozen=True)
class ResultadoVector:
    indice: int
    vector: Vector
    obtenidas: tuple[tuple[str, int], ...]
    ok: bool
    fallos: tuple[str, ...]            # salidas que no coinciden


@dataclass(frozen=True)
class InformeBanco:
    resultados: tuple[ResultadoVector, ...]
    motor: str                         # "expresión" o "F8-Q"

    @property
    def pasan(self) -> int:
        return sum(r.ok for r in self.resultados)

    @property
    def fallan(self) -> int:
        return len(self.resultados) - self.pasan

    @property
    def primer_fallo(self) -> ResultadoVector | None:
        return next((r for r in self.resultados if not r.ok), None)

    @property
    def sello(self) -> str:
        n = len(self.resultados)
        f = self.primer_fallo
        if f is None:
            return f"✔ {n}/{n} vectores correctos ({self.motor})"
        ent = ", ".join(f"{k}={v}" for k, v in f.vector.entradas)
        ob, es = dict(f.obtenidas), dict(f.vector.esperadas)
        s = f.fallos[0]
        return (f"✘ {self.fallan} de {n} vectores fallan; el primero es el {f.indice} ({ent}): "
                f"{s} vale {ob[s]} y se esperaba {es[s]}")

    def tabla(self) -> str:
        out = []
        for r in self.resultados:
            ent = " ".join(f"{k}={v}" for k, v in r.vector.entradas)
            ob = " ".join(f"{k}={v}" for k, v in r.obtenidas)
            es = " ".join(f"{k}={'X' if v is None else v}" for k, v in r.vector.esperadas)
            out.append(f"{'✔' if r.ok else '✘'} {r.indice:>4}  {ent}  →  {ob}   (esperado {es})")
        return "\n".join(out)


# -- generadores ---------------------------------------------------------------------------

def exhaustivo(nombres: Sequence[str]) -> list[Vector]:
    """Todas las combinaciones en orden binario (contador), hasta 16 entradas."""
    n = len(nombres)
    if not 1 <= n <= MAX_EXHAUSTIVO:
        raise _bad(f"el estímulo exhaustivo admite de 1 a {MAX_EXHAUSTIVO} entradas")
    return [Vector(tuple((v, (r >> (n - 1 - k)) & 1) for k, v in enumerate(nombres)))
            for r in range(1 << n)]


def aleatorio(nombres: Sequence[str], cantidad: int, semilla: int) -> list[Vector]:
    """Vectores aleatorios reproducibles: la misma semilla da los mismos vectores."""
    if not 1 <= cantidad <= MAX_VECTORES:
        raise _bad(f"de 1 a {MAX_VECTORES} vectores")
    rng = random.Random(semilla)
    return [Vector(tuple((v, rng.randint(0, 1)) for v in nombres)) for _ in range(cantidad)]


def leer_csv(texto: str, entradas: Sequence[str], salidas: Sequence[str]) -> list[Vector]:
    """CSV con cabecera; las columnas de ``entradas`` son estímulos y las de ``salidas``
    valores esperados (``0``, ``1`` o ``X``/``-`` = no importa). Otras columnas (``fila``)
    se ignoran."""
    filas = list(csv.reader(io.StringIO(texto.strip())))
    if len(filas) < 2:
        raise _bad("el CSV necesita una cabecera y al menos un vector")
    cab = [c.strip() for c in filas[0]]
    falta = [x for x in (*entradas, *salidas) if x not in cab]
    if falta:
        raise _bad(f"falta la columna {falta[0]} en la cabecera")
    if len(filas) - 1 > MAX_VECTORES:
        raise _bad(f"más de {MAX_VECTORES} vectores")
    out = []
    for n, fila in enumerate(filas[1:], 2):
        if len(fila) != len(cab):
            raise _bad(f"la línea {n} tiene {len(fila)} columnas y la cabecera {len(cab)}")
        val = dict(zip(cab, (c.strip() for c in fila)))
        try:
            ent = tuple((x, _bit(val[x], False)) for x in entradas)
            esp = tuple((x, _bit(val[x], True)) for x in salidas)
        except ValueError as exc:
            raise _bad(f"línea {n}: {exc}") from None
        out.append(Vector(ent, esp))
    return out


def _bit(s: str, admite_x: bool) -> int | None:
    if s in ("0", "1"):
        return int(s)
    if admite_x and s.upper() in ("X", "-"):
        return None
    raise ValueError(f"valor «{s}» no válido (0, 1{' o X' if admite_x else ''})")


def con_referencia(vectores: Iterable[Vector], referencia: Mapping[str, BoolExpr]) -> list[Vector]:
    """Rellena las salidas esperadas con un modelo de referencia (expresiones)."""
    return [Vector(v.entradas, tuple((s, evaluate(e, v.env)) for s, e in referencia.items()))
            for v in vectores]


# -- ejecución -----------------------------------------------------------------------------

def _juzgar(vectores: Sequence[Vector], obtener, motor: str) -> InformeBanco:
    res = []
    for i, v in enumerate(vectores):
        ob = obtener(v)
        fallos = tuple(s for s, e in v.esperadas if e is not None and ob.get(s) != e)
        faltan = [s for s, _ in v.esperadas if s not in ob]
        if faltan:
            raise _bad(f"el circuito no tiene la salida {faltan[0]}")
        res.append(ResultadoVector(i, v, tuple((s, ob[s]) for s, _ in v.esperadas), not fallos,
                                   fallos))
    return InformeBanco(tuple(res), motor)


def ejecutar_expr(salidas: Mapping[str, BoolExpr], vectores: Sequence[Vector]) -> InformeBanco:
    """Banco sobre expresiones (evaluación recursiva)."""
    return _juzgar(vectores, lambda v: {s: evaluate(e, v.env) for s, e in salidas.items()},
                   "expresión")


def ejecutar_diseno(elements: Mapping[str, Mapping], wires: Iterable,
                    vectores: Sequence[Vector]) -> InformeBanco:
    """Banco sobre un diseño, **simulado con el motor certificado F8-Q** vector a vector.
    Las entradas del vector se nombran por el id del bloque INPUT; las salidas, por el id
    de la puerta o de la salida explícita (OUTPUT)."""
    from academic_core.domain.circuits.digital import (
        DigitalCircuit,
        DigitalComponent,
        DigitalSimulator,
        GateKind,
        LogicState,
    )
    from academic_core.domain.digital.drc import check_design
    wires = list(wires)
    errores = [h for h in check_design(elements, wires) if h.gravedad == "error"]
    if errores:
        raise _bad("el circuito tiene errores de diseño: "
                   + "; ".join(f"{h.elemento}: {h.mensaje}" for h in errores[:3]))
    src = {(d, p): s for s, d, p in wires}
    ins = [e for e, d in elements.items() if d["type"] == "INPUT"]

    def obtener(v: Vector) -> dict[str, int]:
        env = v.env
        falta = [i for i in ins if i not in env]
        if falta:
            raise _bad(f"el vector no da valor a la entrada {falta[0]}")
        c = DigitalCircuit()
        for i in ins:
            c.add_net(i, LogicState.HIGH if env[i] else LogicState.LOW)
        for g, e in elements.items():
            if e["type"] in ("CONST0", "CONST1"):      # DL-3: red fija, sin fuente
                c.add_net(g, LogicState.HIGH if e["type"] == "CONST1" else LogicState.LOW)
            elif e["type"] not in ("INPUT", "OUTPUT"):
                c.add_net(g, LogicState.LOW)
        for g, e in elements.items():
            if e["type"] not in ("INPUT", "OUTPUT", "CONST0", "CONST1"):
                c.add_component(DigitalComponent(
                    f"c_{g}", GateKind(e["type"]),
                    tuple(src[(g, p)] for p in range(int(e["n"]))), g))
        DigitalSimulator(c).run()
        out = {g: int(c.state(g) == LogicState.HIGH) for g, e in elements.items()
               if e["type"] not in ("INPUT", "OUTPUT", "CONST0", "CONST1")}
        for g, e in elements.items():               # DL-3: una salida lee la red de su fuente
            if e["type"] == "OUTPUT":
                out[g] = int(c.state(src[(g, 0)]) == LogicState.HIGH)
        return out

    return _juzgar(vectores, obtener, "F8-Q")


# -- aserciones ----------------------------------------------------------------------------

@dataclass(frozen=True)
class Asercion:
    antecedente: BoolExpr
    consecuente: BoolExpr
    resultado: object                 # equiv.Equivalencia de P·Q' frente a 0

    @property
    def cumple(self) -> bool | None:
        return self.resultado.equivalentes

    @property
    def sello(self) -> str:
        from academic_core.domain.digital.boolean.expr import to_text
        r = self.resultado
        txt = f"«siempre que {to_text(self.antecedente)}, {to_text(self.consecuente)}»"
        if r.equivalentes is None:
            return f"⚠ No concluyente: {txt} ({r.detalle})"
        if r.equivalentes:
            return f"✔ Se cumple siempre: {txt} ({r.detalle})"
        asig = ", ".join(f"{v}={r.contraejemplo[v]}" for v in r.variables)
        return f"✘ No se cumple: con {asig} se da {to_text(self.antecedente)} pero no " \
               f"{to_text(self.consecuente)}"


def comprobar_asercion(antecedente: BoolExpr, consecuente: BoolExpr, metodo: str = "auto",
                       nombres: Sequence[str] | None = None) -> Asercion:
    """«Siempre que ``antecedente``, ``consecuente``»: se cumple si ``P·Q'`` no tiene
    solución. El contraejemplo es la combinación de menor índice que la viola."""
    from academic_core.domain.digital.boolean.equiv import equivalencia
    from academic_core.domain.digital.boolean.expr import Const
    r = equivalencia(and_(antecedente, Not(consecuente)), Const(0), metodo, nombres=nombres)
    return Asercion(antecedente, consecuente, r)
