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
        "el circuito no tiene red de referencia: añade un nudo «0» o «GND»")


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
    """Tensiones de nudo y corrientes de rama exactas (unidades base).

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
                f"el nudo {nodo!r} no está en la solución "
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
        s = str(x) + f"≈{Decimal(x.numerator) / Decimal(x.denominator):.6g}"
    return f"{s} {unidad}".rstrip()


__all__ = ["REFERENCIAS", "DOS_PINES", "LINEALES", "halla_ref", "a_fraccion",
           "ramas", "SolucionDC", "resuelve_sistema", "fmt_frac"]
