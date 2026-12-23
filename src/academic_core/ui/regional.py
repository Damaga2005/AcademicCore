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

import re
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


def entrada(texto: str, loc: QLocale | None = None) -> str:
    """Un número que el usuario escribió con los separadores de la región, pasado a la forma
    de los datos (punto decimal, sin separador de miles), para un campo de **un solo
    número**: en ``es_ES``, «0,5» → «0.5» y «1.234,5» → «1234.5».

    - El punto decimal vale siempre: «0.5» se deja igual (y «1.234», sin coma, es 1,234).
    - Admite un sufijo de unidad pegado («2,5n»), que se deja igual.
    - Lo demás (listas, expresiones, texto vacío, una región con punto decimal) se devuelve
      igual, para que el motor dé el error de siempre. No usar en campos de listas: allí
      la coma separa elementos."""
    loc = _locale(loc)
    if loc.decimalPoint() != ",":
        return texto
    miles = re.escape(loc.groupSeparator())
    m = re.fullmatch(rf"(\s*[+-]?)(\d{{1,3}}(?:{miles}\d{{3}})+|\d+),(\d+)([A-Za-zµμ]*\s*)", texto)
    if not m:
        return texto
    return m[1] + re.sub(miles, "", m[2]) + "." + m[3] + m[4]


#: en una lista de pares («AND=2,5 OR=3», «not1=1,5/2», «CLK=0/2,5@5»), un número con coma
#: justo tras «=», «/» o «@» y seguido de un separador o del final
_PAR_DECIMAL = re.compile(r"([=/@]\s*[+-]?)(\d+),(\d+)(?=[\s,;/@\[\]]|$)")


def entrada_pares(texto: str, loc: QLocale | None = None) -> str:
    """Una lista de pares ``NOMBRE=valor`` (retardos por puerta o por tipo, fases, límites)
    con la coma decimal de la región pasada a punto: en ``es_ES``, «AND=2,5 OR=3» →
    «AND=2.5 OR=3» y «not1=1,5/2» → «not1=1.5/2».

    Solo cambia el número que va justo tras «=», «/» o «@» y al que sigue un separador o el
    final, así que la coma que separa pares sigue valiendo: «and1=2, not1=3» y
    «and1=2,not1=3» no cambian. Sin separador de miles. Con punto decimal, igual."""
    if _locale(loc).decimalPoint() != ",":
        return texto
    return _PAR_DECIMAL.sub(r"\1\2.\3", texto)


def entrada_lista(texto: str, loc: QLocale | None = None) -> str:
    """Una lista de números (instantes, …) con la coma decimal de la región.

    En una región con coma decimal la coma es ambigua: «1,2» puede ser 1,2 o la lista 1 y 2.
    Para no cambiar el sentido de lo que ya se escribía, la coma solo es decimal si la lista
    se separa con «;»: «9,9; 30,5» → «9.9 30.5». Sin «;», el texto se devuelve igual (la coma
    separa elementos, como siempre). Un elemento que no es un número se deja igual para que el
    motor dé su error."""
    if _locale(loc).decimalPoint() != "," or ";" not in texto:
        return texto
    return " ".join(entrada(x.strip(), loc) for x in texto.split(";") if x.strip())


def separador_lista(loc: QLocale | None = None) -> str:
    """El separador de una lista de números al **mostrarla**: «; » con coma decimal (la forma
    que :func:`entrada_lista` acepta sin ambigüedad), «, » con punto decimal."""
    return "; " if _locale(loc).decimalPoint() == "," else ", "


def leyenda_separadores(loc: QLocale | None = None) -> str:
    """«coma decimal» o «punto decimal», para las ayudas."""
    return "coma decimal" if _locale(loc).decimalPoint() == "," else "punto decimal"


__all__ = ["entrada", "entrada_lista", "entrada_pares", "leyenda_separadores", "numero",
           "separador_lista"]
