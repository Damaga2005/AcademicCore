# SPDX-License-Identifier: MIT
"""Números en la presentación según la configuración regional (DL-13, §16.2).

Solo para **mostrar**: los ficheros, las trazas y los datos exactos siguen con el punto
decimal y sin separador de miles. El formato es **exacto**: no pasa por ``float`` ni
redondea; cambia solo los separadores. La parte entera la escribe ``QLocale.toString``
(sus reglas de agrupación: en ``es_ES``, «1234» y «12.345»); la decimal se copia tal
cual tras la coma o el punto de la región.

La región es la de ``QLocale()`` (la del sistema, o la que fije la aplicación con
``QLocale.setDefault``).
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

from PySide6.QtCore import QLocale


def _locale(loc: QLocale | None) -> QLocale:
    return loc if loc is not None else QLocale()


def numero(valor, loc: QLocale | None = None) -> str:
    """``valor`` (entero, ``Decimal``, fracción decimal exacta o texto como «-12.50»)
    escrito con los separadores de la región. Lo que no es un número se devuelve igual."""
    if isinstance(valor, bool):
        valor = int(valor)
    if isinstance(valor, Fraction):
        if valor.denominator != 1:
            return str(valor)                       # 1/3 se queda como fracción
        valor = valor.numerator
    if isinstance(valor, float):
        valor = Decimal(repr(valor))                # sin la expansión binaria
    texto = format(valor, "f") if isinstance(valor, Decimal) else str(valor)
    signo = ""
    cuerpo = texto.strip()
    if cuerpo[:1] in "+-":
        signo, cuerpo = cuerpo[0], cuerpo[1:]
    entero, punto, dec = cuerpo.partition(".")
    if not entero.isdigit() or (punto and not dec.isdigit()):
        return texto                                # «X», «12e3», «abc»: tal cual
    loc = _locale(loc)
    ent = loc.toString(int(entero)) if len(entero) < 19 else entero
    return signo + ent + (loc.decimalPoint() + dec if punto else "")


def leyenda_separadores(loc: QLocale | None = None) -> str:
    """«coma decimal» o «punto decimal», para las ayudas."""
    return "coma decimal" if _locale(loc).decimalPoint() == "," else "punto decimal"


__all__ = ["leyenda_separadores", "numero"]
