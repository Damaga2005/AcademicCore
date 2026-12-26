# SPDX-License-Identifier: MIT
"""CI-8 ola 1 (§14.2.1–14.2.2, base): calculadoras con segundo camino.

Cada calculadora cumple el contrato CI-0 de verdad: entrada con unidades
estrictas (se lee `4k7`), convención declarada donde toca, resultado con
fórmula/sustitución/pasos/motivo, `float` prohibido, método alterno
EJECUTADO (no declarado) con sello, validez declarada y digest. Registro
`CALC` con buscador por magnitud/asignatura/palabra (§14.4).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.circuits.contrato import (
    DIFIERE, VERIFICADO, Resultado, Sello, Traza,
    magnitud,
)
from academic_core.domain.circuits.units import Quantity


@dataclass(frozen=True)
class Calculadora:
    """Ficha B.4 de una calculadora."""

    id: str          # CI-CALC-<nombre>
    area: str
    titulo: str
    entradas: tuple  # ((nombre, unidad), ...)
    salidas: tuple
    convencion: str
    validez: str
    metodo_alt: str
    asignatura: str


CALC: dict[str, Calculadora] = {}


def registra(c: Calculadora) -> Calculadora:
    CALC[c.id] = c
    return c


def busca(q: str) -> list[Calculadora]:
    """Buscador §14.4: por id, magnitud, asignatura o palabra del título.

    Sin tildes ni mayúsculas, y con los términos dobles de §17.8 («ripple» encuentra
    «rizado», `glosario.TERMINOS_DOBLES`)."""
    from academic_core.domain.circuits.circuits.glosario import normaliza, variantes
    ts = variantes(q)
    return [c for c in CALC.values()
            if any(t in normaliza(campo) for t in ts
                   for campo in (c.id, c.titulo, c.asignatura, c.area))]


_PENDIENTE = re.compile(r"\s*([-+]?[\d.,]+(?:[eE][-+]?\d+)?)\s*(k|M)?V/(ms|us|µs|μs|ns)\s*")


def _mag(texto, unidad: str, que: str):
    """El slew-rate de las hojas de datos va en ``V/µs`` y el lector de unidades solo conoce ``V/s``."""
    if unidad == "V/s" and (m := _PENDIENTE.fullmatch(str(texto))):
        exponente = {"ms": 3, "ns": 9}.get(m.group(3), 6) + {"k": 3, "M": 6}.get(m.group(2), 0)
        q = magnitud(m.group(1), unidad, que)
        return _q(_base(q) * Decimal(10) ** exponente, unidad)
    return magnitud(texto, unidad, que)


def _q(valor: Fraction | Decimal, unidad: str) -> Quantity:
    from academic_core.domain.circuits.units import parse_unit
    if isinstance(valor, Fraction):
        valor = Decimal(valor.numerator) / Decimal(valor.denominator)
    return Quantity(valor, parse_unit(unidad))


def _base(q: Quantity) -> Decimal:
    return q.to_base()


def _res(calc: Calculadora, formula: str, valor, sustitucion: str,
         traza: Traza, ok: bool, detalle: str, unidades: str = "",
         hipotesis: tuple = (), conv: tuple = (),
         validez: str = "") -> Resultado:
    sello = Sello(VERIFICADO if ok else DIFIERE, calc.metodo_alt, detalle)
    return Resultado(calc.id, formula, valor, traza, sello, sustitucion,
                     hipotesis, validez or calc.validez, unidades, conv)


__all__ = ["Calculadora", "CALC", "registra", "busca"]
