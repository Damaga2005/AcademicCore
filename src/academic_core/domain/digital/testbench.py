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
from academic_core.domain.digital.mensajes import Compuesto as _Compuesto
from academic_core.domain.digital.mensajes import con_detalle, registrar
from academic_core.domain.digital.mensajes import junto as _junto
from academic_core.domain.digital.mensajes import lineas as _lineas
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import valor as _v
from academic_core.errors import ValidationError

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "dd.testbench.vectores_correctos": "✔ {n}/{n2} vectores correctos ({motor})",
    "dd.testbench.vectores_fallan_primero_vale": "✘ {fallan} de {n} vectores fallan; el primero es el {indice} "
                                                 "({ent}): {s} vale {v} y se esperaba {v2}",
    "dd.testbench.estimulo_exhaustivo_admite_1": "el estímulo exhaustivo admite de 1 a {max_exhaustivo} entradas",
    "dd.testbench.1_vectores": "de 1 a {max_vectores} vectores",
    "dd.testbench.csv_necesita_cabecera_menos": "el CSV necesita una cabecera y al menos un vector",
    "dd.testbench.falta_columna_cabecera": "falta la columna {v} en la cabecera",
    "dd.testbench.mas_vectores": "más de {max_vectores} vectores",
    "dd.testbench.linea_tiene_columnas_cabecera": "la línea {n} tiene {n2} columnas y la cabecera {n3}",
    "dd.testbench.linea": "línea {n}: {exc}",
    "dd.testbench.valor_no_valido_0": "valor «{s}» no válido (0, 1{v})",
    "dd.testbench.circuito_no_tiene_salida": "el circuito no tiene la salida {v}",
    "dd.testbench.circuito_tiene_errores_diseno": "el circuito tiene errores de diseño: ",
    "dd.testbench.vector_no_da_valor": "el vector no da valor a la entrada {v}",
    "dd.testbench.siempre": "«siempre que {v}, {v2}»",
    "dd.testbench.cumple_siempre": "✔ Se cumple siempre: {txt} ({detalle})",
    "dd.testbench.no_cumple_da_pero": "✘ No se cumple: con {asig} se da {v} pero no {v2}",
    # añadidas con el convertidor (DL-13 corte 21)
    "dd.testbench.a.no_concluyente": "⚠ No concluyente: {txt} ({detalle})",
    # añadidas con el convertidor (DL-13 corte 21)
    "dd.testbench.b.esperado": "{v} {indice}  {ent}  →  {ob}   (esperado {es})",
    "dd.testbench.w.expresion": "expresión",
}
registrar(TEXTOS)

MAX_EXHAUSTIVO = 16
MAX_VECTORES = 65536


def _bad(msg: str) -> ValidationError:
    return con_detalle(ValidationError(f"INVALID_TESTBENCH: {msg}"), msg)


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
    def nombre_motor(self) -> str:
        """El motor para mostrarlo: «expresión» con plantilla (se traduce); «F8-Q», un nombre."""
        return _m("dd.testbench.w.expresion") if self.motor == "expresión" else self.motor

    @property
    def sello(self) -> str:
        n = len(self.resultados)
        f = self.primer_fallo
        if f is None:
            return _m("dd.testbench.vectores_correctos", n=_v(n), n2=_v(n), motor=self.nombre_motor)
        ent = ", ".join(f"{k}={v}" for k, v in f.vector.entradas)
        ob, es = dict(f.obtenidas), dict(f.vector.esperadas)
        s = f.fallos[0]
        return (_m("dd.testbench.vectores_fallan_primero_vale", fallan=_v(self.fallan), n=_v(n), indice=_v(f.indice),
                   ent=_v(ent), s=_v(s), v=_v(ob[s]), v2=_v(es[s])))

    def tabla(self) -> str:
        out = []
        for r in self.resultados:
            ent = " ".join(f"{k}={v}" for k, v in r.vector.entradas)
            ob = " ".join(f"{k}={v}" for k, v in r.obtenidas)
            es = " ".join(f"{k}={'X' if v is None else v}" for k, v in r.vector.esperadas)
            out.append(_m("dd.testbench.b.esperado", v=_v('✔' if r.ok else '✘'), indice=format(r.indice, '>4'),
                          ent=_v(ent), ob=_v(ob), es=_v(es)))
        return _lineas(out)


# -- generadores ---------------------------------------------------------------------------

def exhaustivo(nombres: Sequence[str]) -> list[Vector]:
    """Todas las combinaciones en orden binario (contador), hasta 16 entradas."""
    n = len(nombres)
    if not 1 <= n <= MAX_EXHAUSTIVO:
        raise _bad(_m("dd.testbench.estimulo_exhaustivo_admite_1", max_exhaustivo=_v(MAX_EXHAUSTIVO)))
    return [Vector(tuple((v, (r >> (n - 1 - k)) & 1) for k, v in enumerate(nombres)))
            for r in range(1 << n)]


def aleatorio(nombres: Sequence[str], cantidad: int, semilla: int) -> list[Vector]:
    """Vectores aleatorios reproducibles: la misma semilla da los mismos vectores."""
    if not 1 <= cantidad <= MAX_VECTORES:
        raise _bad(_m("dd.testbench.1_vectores", max_vectores=_v(MAX_VECTORES)))
    rng = random.Random(semilla)
    return [Vector(tuple((v, rng.randint(0, 1)) for v in nombres)) for _ in range(cantidad)]


def leer_csv(texto: str, entradas: Sequence[str], salidas: Sequence[str]) -> list[Vector]:
    """CSV con cabecera; las columnas de ``entradas`` son estímulos y las de ``salidas``
    valores esperados (``0``, ``1`` o ``X``/``-`` = no importa). Otras columnas (``fila``)
    se ignoran."""
    filas = list(csv.reader(io.StringIO(texto.strip())))
    if len(filas) < 2:
        raise _bad(_m("dd.testbench.csv_necesita_cabecera_menos"))
    cab = [c.strip() for c in filas[0]]
    falta = [x for x in (*entradas, *salidas) if x not in cab]
    if falta:
        raise _bad(_m("dd.testbench.falta_columna_cabecera", v=_v(falta[0])))
    if len(filas) - 1 > MAX_VECTORES:
        raise _bad(_m("dd.testbench.mas_vectores", max_vectores=_v(MAX_VECTORES)))
    out = []
    for n, fila in enumerate(filas[1:], 2):
        if len(fila) != len(cab):
            raise _bad(_m("dd.testbench.linea_tiene_columnas_cabecera", n=_v(n), n2=_v(len(fila)), n3=_v(len(cab))))
        val = dict(zip(cab, (c.strip() for c in fila)))
        try:
            ent = tuple((x, _bit(val[x], False)) for x in entradas)
            esp = tuple((x, _bit(val[x], True)) for x in salidas)
        except ValueError as exc:
            raise _bad(_m("dd.testbench.linea", n=_v(n), exc=_v(exc))) from None
        out.append(Vector(ent, esp))
    return out


def _bit(s: str, admite_x: bool) -> int | None:
    if s in ("0", "1"):
        return int(s)
    if admite_x and s.upper() in ("X", "-"):
        return None
    raise ValueError(_m("dd.testbench.valor_no_valido_0", s=_v(s), v=_v(' o X' if admite_x else '')))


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
            raise _bad(_m("dd.testbench.circuito_no_tiene_salida", v=_v(faltan[0])))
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
        raise _bad(_junto(_m("dd.testbench.circuito_tiene_errores_diseno"),
                          _Compuesto((f"{h.elemento}: {h.mensaje}" for h in errores[:3]), "; ")))
    src = {(d, p): s for s, d, p in wires}
    ins = [e for e, d in elements.items() if d["type"] == "INPUT"]

    def obtener(v: Vector) -> dict[str, int]:
        env = v.env
        falta = [i for i in ins if i not in env]
        if falta:
            raise _bad(_m("dd.testbench.vector_no_da_valor", v=_v(falta[0])))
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
        txt = _m("dd.testbench.siempre", v=_v(to_text(self.antecedente)), v2=_v(to_text(self.consecuente)))
        if r.equivalentes is None:
            return _m("dd.testbench.a.no_concluyente", txt=_v(txt), detalle=_v(r.detalle))
        if r.equivalentes:
            return _m("dd.testbench.cumple_siempre", txt=_v(txt), detalle=_v(r.detalle))
        asig = ", ".join(f"{v}={r.contraejemplo[v]}" for v in r.variables)
        return _m("dd.testbench.no_cumple_da_pero", asig=_v(asig), v=_v(to_text(self.antecedente)),
                  v2=_v(to_text(self.consecuente)))


def comprobar_asercion(antecedente: BoolExpr, consecuente: BoolExpr, metodo: str = "auto",
                       nombres: Sequence[str] | None = None) -> Asercion:
    """«Siempre que ``antecedente``, ``consecuente``»: se cumple si ``P·Q'`` no tiene
    solución. El contraejemplo es la combinación de menor índice que la viola."""
    from academic_core.domain.digital.boolean.equiv import equivalencia
    from academic_core.domain.digital.boolean.expr import Const
    r = equivalencia(and_(antecedente, Not(consecuente)), Const(0), metodo, nombres=nombres)
    return Asercion(antecedente, consecuente, r)
