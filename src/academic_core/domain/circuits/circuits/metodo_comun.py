# SPDX-License-Identifier: MIT
"""CI-1 (§4): base común de los métodos DC.

Convenio único de corrientes (el mismo que informa `mna/solver.py`): cada
rama de dos pines lleva su corriente **del primer pin al segundo** (R:
``1→2``; V/I: ``+→−``). Para la fuente de corriente eso da ``−Is``: la
fuente entrega ``Is`` en el ``+`` hacia el circuito, al revés del sentido
informado. Para la de tensión, la incógnita ya va en ese sentido.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction
from functools import lru_cache

from academic_core.domain.circuits.circuit import Circuit
from academic_core.domain.circuits.circuits.canonicos import gauss
from academic_core.domain.circuits.mna.errors import (
    MissingReferenceError,
)
from academic_core.domain.circuits.units import Quantity

#: redes de referencia aceptadas, en orden de preferencia
REFERENCIAS = ("0", "GND")

#: tipos con dos pines que llevan corriente pin→pin
DOS_PINES = ("R", "C", "L", "V", "I", "D", "E", "G", "H", "F")

#: dominio lineal DC de CI-1 (sin C/L: van a CI-2; sin D/Q/M/J: a CI-9)
LINEALES = ("R", "V", "I", "E", "G", "H", "F", "O", "T")


def halla_ref(circuito: Circuit) -> str:
    """La red de referencia (0 o GND, insensible a mayúsculas)."""
    for net in circuito.nets:
        if str(net).strip().upper() in REFERENCIAS:
            return net
    raise MissingReferenceError(
        "el circuito no tiene red de referencia: añade un nodo «0» o «GND»")


def a_fraccion(q: Quantity, que: str = "el valor") -> Fraction:
    """Quantity a Fraction exacta (Fraction(Decimal) no pierde nada)."""
    if not isinstance(q, Quantity):
        raise ValueError(f"{que} no es una magnitud con unidades")
    try:
        return _fraccion_de(q)
    except TypeError:             # p. ej. sNaN no se puede usar de clave
        return Fraction(q.to_base())


@lru_cache(maxsize=4096)
def _fraccion_de(q: Quantity) -> Fraction:
    # 2026-11-12 (CI-6 §8.15): la misma pieza se convierte varias veces por
    # pasada (plan, reparto, KCL, KVL); Quantity es inmutable y Fraction
    # también, así que la conversión se recuerda.
    return Fraction(q.to_base())


def ramas(circuito: Circuit):
    """(componente, red_a, red_b) por cada rama de dos pines, en pin-orden."""
    out = []
    for c in sorted(circuito.components, key=lambda c: c.ref.upper()):
        if c.type.upper() in DOS_PINES:
            redes = list(c.pins.values())
            if len(redes) >= 2 and redes[0] != redes[1]:
                out.append((c, redes[0], redes[1]))
    return out


@dataclass
class SolucionDC:
    """Tensiones de nodo y corrientes de rama exactas (unidades base).

    Corrientes en convenio pin→pin (ver el módulo). Las fuentes de tensión
    ideales llevan su incógnita; las de corriente, −Is.
    """

    tensiones: dict = field(default_factory=dict)   # nodo -> Fraction (V)
    corrientes: dict = field(default_factory=dict)  # ref -> Fraction (A)
    metodo: str = ""

    def tension(self, nodo: str) -> Fraction:
        try:
            return self.tensiones[nodo]
        except KeyError:
            raise KeyError(
                f"el nodo {nodo!r} no está en la solución "
                f"(hay {sorted(self.tensiones)})") from None

    def corriente(self, ref: str) -> Fraction:
        try:
            return self.corrientes[ref.upper()]
        except KeyError:
            raise KeyError(
                f"la rama {ref!r} no está en la solución") from None


def resuelve_sistema(a: list, b: list[Fraction],
                     que: str) -> list[Fraction]:
    """Gauss propio de CI-0; el pivote nulo es sistema singular.

    `a`: filas densas (listas) o dispersas (diccionarios columna -> valor)."""
    from academic_core.domain.circuits.mna.errors import SingularSystemError
    try:
        return gauss(a, b)
    except ZeroDivisionError as exc:
        raise SingularSystemError(
            f"sistema singular al resolver {que}: {exc}") from None


def fmt_frac(x: Fraction, unidad: str = "") -> str:
    """Como lo escribiría un alumno: entero o fracción, con unidad.

    Solo presentación: el aproximado va por Decimal (un float reventaría
    con OverflowError en valores enormes, como ya se vio en CI-0).
    """
    if x.denominator == 1:
        s = str(x.numerator)
    else:
        # str(x) es lo que da f"{x}" sin pasar por el analizador de formatos (§8.15)
        corta, cerca = fraccion_corta(x), f"{Decimal(x.numerator) / Decimal(x.denominator):.6g}"
        s = cerca if corta == cerca else f"{corta}≈{cerca}"
    return f"{s} {unidad}".rstrip()


MAX_SISTEMA_ESCRITO = 12


CIFRAS_DE_FRACCION = 6


def fraccion_corta(x: Fraction) -> str:
    """``22/3`` tal cual; una fracción que nadie escribiría (``9187…/1116…``), en decimal con 6 cifras."""
    if x.denominator == 1 or max(len(str(abs(x.numerator))), len(str(x.denominator))) <= CIFRAS_DE_FRACCION:
        return str(x)
    return f"{Decimal(x.numerator) / Decimal(x.denominator):.6g}"


def _coef(x: Fraction) -> str:
    return fraccion_corta(abs(x))


def ecuacion_de_fila(fila, incognitas: list, rhs: Fraction) -> str:
    """Una fila de ``A·x = b`` como la escribiría un alumno: ``11/6000·V(B) − 1/3000·V(C) = 0``.

    `fila`: lista densa o diccionario columna -> coeficiente; los ceros no se escriben."""
    pares = sorted(fila.items()) if isinstance(fila, dict) else enumerate(fila)
    partes = []
    for j, c in pares:
        if c == 0:
            continue
        signo = "−" if c < 0 else "+"
        termino = incognitas[j] if abs(c) == 1 else f"{_coef(c)}·{incognitas[j]}"
        partes.append((signo, termino))
    if not partes:
        izq = "0"
    else:
        izq = ("−" if partes[0][0] == "−" else "") + partes[0][1]
        izq += "".join(f" {s} {t}" for s, t in partes[1:])
    return f"{izq} = {'−' if rhs < 0 else ''}{_coef(rhs)}"


def paso_sistema(traza, metodo: str, regla: str, incognitas: list, a: list, b: list,
                 motivo: str, maximo: int = MAX_SISTEMA_ESCRITO):
    """CI-14 (§16.1): la matriz del sistema que se resuelve, fila a fila, en la traza.

    Hasta `maximo` incógnitas se escribe entera; por encima, solo su tamaño y los no nulos
    (una matriz de 300×300 en un paso no la lee nadie)."""
    n = len(incognitas)
    nnz = sum(sum(1 for v in (f.values() if isinstance(f, dict) else f) if v != 0) for f in a)
    if n > maximo:
        despues = (f"matriz {n}×{n} con {nnz} coeficientes no nulos "
                   f"(se escribe fila a fila hasta {maximo} incógnitas)")
    else:
        despues = "; ".join(f"[{i + 1}] {ecuacion_de_fila(a[i], incognitas, b[i])}"
                            for i in range(n))
    return traza.anade("FORMULATE", metodo, regla,
                       antes=f"incógnitas ({n}): {', '.join(incognitas)}",
                       despues=despues, motivo=motivo)


__all__ = ["REFERENCIAS", "DOS_PINES", "LINEALES", "halla_ref", "a_fraccion",
           "ramas", "SolucionDC", "resuelve_sistema", "fmt_frac", "fraccion_corta", "ecuacion_de_fila",
           "paso_sistema", "MAX_SISTEMA_ESCRITO"]
