# SPDX-License-Identifier: MIT
"""Tolerancia por tipo de magnitud (§15.4.1, punto 3).

Valores por defecto de la tabla del spec; cada objetivo puede fijar la suya.
Una tolerancia es **relativa** (``"1%"``) o **absoluta** con unidad
(``"0.5 dB"``, ``"2°"``, ``"10 mV"``). Un número sin ``%`` ni unidad es
ambiguo (¿fracción? ¿en qué unidad?) y se rehúsa.

Lo que no se implementa aquí: la tolerancia «por celda de rejilla» de las
lecturas gráficas (necesita la gráfica, CI-13 posterior) y la regla «5 % y k
correcto» de la incertidumbre (necesita el tipo ``incertidumbre``): para
``incertidumbre`` solo se aplica el 5 % al valor.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from academic_core.domain.circuits.exercises.respuesta import (
    RespuestaIlegible, lee,
)

#: tipo de magnitud -> tolerancia por defecto (texto, como en el spec).
POR_DEFECTO = {
    "dc": "1%",             # resistencias, tensiones, corrientes de cálculo DC
    "modelo": "5%",         # pequeña señal, h_fe
    "grafica": "5%",        # lecturas de Bode/Smith (sin la regla de rejilla)
    "db": "0.5 dB",
    "fase": "2°",
    "quiebro": "10%",       # frecuencias de quiebro
    "incertidumbre": "5%",  # solo el valor (sin la comprobación de k)
    "serie-e": "0%",        # valor normalizado: exacto
}

#: tipo de magnitud -> unidad especial que exige (los demás: la del sistema).
ESPECIAL_DE = {"db": "dB", "fase": "deg"}


class ToleranciaInvalida(ValueError):
    pass


@dataclass(frozen=True)
class Tolerancia:
    relativa: Decimal | None = None   # fracción (0.01 = 1 %)
    absoluta: Decimal | None = None   # en unidad SI base, dB o grados
    texto: str = ""
    dimension: tuple | None = None    # de la absoluta con unidad del sistema

    def acepta(self, dado: Decimal, esperado: Decimal, *, ciclica: bool = False) -> bool:
        """``|dado − esperado| ≤ tol``; con ``ciclica``, la diferencia de fase
        se lleva a (−180°, 180°]."""
        d = dado - esperado
        if ciclica:
            d = _envuelve(d)
        d = abs(d)
        if self.relativa is not None:
            return d <= self.relativa * abs(esperado)
        return d <= self.absoluta

    def anchura(self, esperado: Decimal) -> Decimal:
        if self.relativa is not None:
            return self.relativa * abs(esperado)
        return self.absoluta


def _envuelve(d: Decimal) -> Decimal:
    d = d % Decimal(360)          # signo del dividendo en Decimal
    if d > 180:
        d -= 360
    elif d <= -180:
        d += 360
    return d


def lee_tolerancia(texto: str, tipo: str) -> Tolerancia:
    """Lee la tolerancia de un objetivo de tipo ``tipo``."""
    if tipo not in POR_DEFECTO:
        raise ToleranciaInvalida(f"tipo de magnitud desconocido: {tipo!r}")
    t = (texto or POR_DEFECTO[tipo]).strip()
    if t.endswith("%"):
        try:
            r = Decimal(t[:-1].strip().replace(",", "."))
        except InvalidOperation:
            raise ToleranciaInvalida(f"tolerancia ilegible: {texto!r}") from None
        if not r.is_finite() or r < 0 or r >= 100:
            raise ToleranciaInvalida(f"tolerancia relativa fuera de [0, 100): {texto!r}")
        return Tolerancia(relativa=r / 100, texto=t)
    try:
        r = lee(t)
    except RespuestaIlegible as e:
        raise ToleranciaInvalida(f"tolerancia ilegible: {texto!r} ({e})") from None
    if r.sin_unidad:
        raise ToleranciaInvalida(
            f"tolerancia ambigua {texto!r}: escribe '%' o una unidad")
    if r.valor < 0:
        raise ToleranciaInvalida(f"tolerancia negativa: {texto!r}")
    esperada = ESPECIAL_DE.get(tipo)
    if esperada is not None and r.especial != esperada:
        raise ToleranciaInvalida(
            f"una tolerancia de tipo {tipo!r} va en {esperada}: {texto!r}")
    if esperada is None and r.especial is not None:
        raise ToleranciaInvalida(f"unidad {r.especial} no vale para {tipo!r}")
    dim = r.unidad.dimension if r.unidad is not None else None
    return Tolerancia(absoluta=r.a_base(), texto=t, dimension=dim)
