# SPDX-License-Identifier: MIT
"""Lo común a las pantallas de Aeroespacial: leer los campos, escribir los números y describir una figura.

El separador decimal es cosa de la pantalla: se lo da al servicio con un `Text`. Sin él, punto decimal."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from decimal import Decimal


@dataclass(frozen=True)
class Text:
    normal: Callable[[str], str] = str               # lo escrito → con punto decimal
    show: Callable[[Decimal], str] = lambda x: format(x, "f")  # número → texto

    def read(self, form: dict, key: str, label: str) -> Decimal:
        text = str(form.get(key, "")).strip()
        try:
            value = Decimal(self.normal(text))
        except ArithmeticError:
            raise ValueError(f"{label}: «{text}» no es un número") from None
        if not value.is_finite():
            raise ValueError(f"{label}: «{text}» no es un número")
        return value

    def fmt(self, value, places: int = 3) -> str:
        """Redondeado a `places` decimales, sin ceros de cola."""
        text = format(Decimal(value).quantize(Decimal(1).scaleb(-places)), "f")
        if "." in text:
            text = text.rstrip("0").rstrip(".")
        return self.show(Decimal("0" if text == "-0" else text))


PLAIN = Text()


@dataclass(frozen=True)
class Line:
    name: str
    points: tuple                    # pares (x, y) de Decimal
    style: str = "continua"          # continua | discontinua | punteada | puntos


@dataclass(frozen=True)
class Figure:
    lines: tuple
    x: str = ""
    y: str = ""
    marks: tuple = field(default=())  # (x, y, rótulo)


def dec(value: float) -> Decimal:
    """Dato de dibujo o de lectura del cursor: cuatro decimales bastan."""
    return Decimal(repr(round(value, 4)))
