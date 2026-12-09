# SPDX-License-Identifier: MIT
"""Mensajes del dominio con su plantilla y sus datos aparte (DL-13 corte 18, §16.2).

Un :class:`Mensaje` **es** el texto en español de siempre (una subclase de ``str``: se compara,
se guarda y se concatena igual), pero recuerda la **clave** de su plantilla y los **campos**
con que se rellenó. La interfaz, al mostrarlo, toma la plantilla de su catálogo en el idioma
en uso y escribe los campos numéricos con los separadores de la región. El dominio no depende
de la interfaz ni usa ``float``.

Campos:
- **números**: ``int`` (no ``bool``), ``Decimal`` o ``Fraction`` con desarrollo decimal finito.
  En el texto español van con punto decimal; en la interfaz, con el formato de la región;
- **texto**: todo lo demás (bits, patrones, notación como «0.0(0011)», nombres). No se toca;
- otro :class:`Mensaje`: se muestra a su vez en el idioma en uso.

Lo que se pierde: una operación de ``str`` (``+``, ``strip``, ``join``…) devuelve un ``str``
normal, sin plantilla; se muestra en español y con punto. Por eso los textos que la interfaz
enseña sueltos (pasos, sellos, avisos, títulos) se dejan como ``Mensaje`` sin componer.

Las plantillas se registran por módulo con :func:`registrar`; una clave repetida es un error.
"""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal
from fractions import Fraction
from typing import Self

#: clave → plantilla en español (campos entre llaves, como ``str.format``)
PLANTILLAS: dict[str, str] = {}


def registrar(plantillas: Mapping[str, str]) -> None:
    """Añade plantillas al registro. Una clave ya registrada con otro texto es un error."""
    for clave, texto in plantillas.items():
        previo = PLANTILLAS.get(clave)
        if previo is not None and previo != texto:
            raise KeyError(f"plantilla repetida con otro texto: {clave!r}")
        PLANTILLAS[clave] = texto


def es_numero(v) -> bool:
    """Si el campo es un número que la interfaz puede escribir con la región."""
    if isinstance(v, bool):
        return False
    if isinstance(v, (int, Decimal)):
        return True
    if isinstance(v, Fraction):
        d = v.denominator
        for p in (2, 5):
            while d % p == 0:
                d //= p
        return d == 1
    return False


def decimal_de(v: Fraction | int | Decimal) -> Decimal:
    """El valor exacto de un número de desarrollo decimal finito como ``Decimal`` (exacto)."""
    if isinstance(v, Decimal):
        return v
    if isinstance(v, int):
        return Decimal(v)
    if not es_numero(v):
        raise ValueError(f"{v} no tiene desarrollo decimal finito")
    signo = "-" if v < 0 else ""
    v = abs(v)
    ent, resto = divmod(v.numerator, v.denominator)
    cifras = []
    while resto:
        resto *= 10
        c, resto = divmod(resto, v.denominator)
        cifras.append(str(c))
    return Decimal(f"{signo}{ent}" + ("." + "".join(cifras) if cifras else ""))


def texto_es(v) -> str:
    """Un campo escrito como en el texto español (números con punto, exactos)."""
    if isinstance(v, Decimal):
        return format(v, "f")
    if isinstance(v, Fraction) and es_numero(v):
        return format(decimal_de(v), "f")
    return str(v)


class Mensaje(str):
    """Texto en español con su clave de plantilla y sus campos (ver el módulo)."""

    clave: str
    campos: dict

    def __new__(cls, clave: str, **campos) -> Self:
        plantilla = PLANTILLAS[clave]                 # KeyError: clave sin registrar
        texto = plantilla.format(**{k: texto_es(v) for k, v in campos.items()})
        obj = super().__new__(cls, texto)
        obj.clave = clave
        obj.campos = dict(campos)
        return obj

    def __getnewargs_ex__(self):                      # copia y pickle conservan los datos
        return (self.clave,), dict(self.campos)

    def __repr__(self) -> str:
        return f"Mensaje({self.clave!r}, {str.__repr__(self)})"


def m(clave: str, **campos) -> Mensaje:
    """Atajo de :class:`Mensaje`."""
    return Mensaje(clave, **campos)


__all__ = ["PLANTILLAS", "Mensaje", "decimal_de", "es_numero", "m", "registrar", "texto_es"]
