# SPDX-License-Identifier: MIT
"""Lo común de las calculadoras de DL-6 (§10): resultado con pasos, sello y entradas.

Toda calculadora devuelve un :class:`Resultado`: el valor (texto listo para copiar), los
**pasos** (cómo se llega, uno por línea), la **verificación por un método alternativo**
(§10: «verificación por método alternativo») y datos estructurados para la interfaz y las
pruebas. Exactitud: enteros y ``Fraction``; nunca ``float`` (el paquete lo prohíbe).

Sellos (mismo lenguaje que §11.4 y ``MATH_LAB`` §5.9): ``✔ Verificado (método)`` si el
segundo camino da lo mismo, ``✘ Discrepa`` si no. Un resultado sin segundo camino lo dice
(``sin verificación independiente``): nunca se presenta como verificado.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from fractions import Fraction

from academic_core.domain.digital.mensajes import campo as _campo
from academic_core.domain.digital.mensajes import con_detalle, registrar
from academic_core.domain.digital.mensajes import lineas as _lineas
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import valor as _v
from academic_core.errors import ValidationError

DIGITOS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
MAX_BITS = 256            # anchura máxima de palabra en las calculadoras de enteros
MAX_CIFRAS = 4096

#: sellos y textos comunes (DL-13 corte 18, ver ``domain/digital/mensajes.py``)
TEXTOS = {
    "calc.sello.sin": "· Sin verificación independiente",
    "calc.sello.ok": "✔ Verificado ({metodo})",
    "calc.sello.mal": "✘ Discrepa ({metodo})",
    "calc.valor": "{v}",
    "calc.e.entero": "{que} debe ser un entero",
    "calc.e.no_entero": "{que}: «{x}» no es un entero",
    "calc.e.minimo": "{que} debe ser ≥ {lo}",
    "calc.e.maximo": "{que} debe ser ≤ {hi}",
    "calc.e.no_numero": "{que}: «{x}» no es un número",
    "calc.e.no_finito": "{que}: «{x}» no es un número finito",
    "calc.e.solo_bits": "{que}: escribe solo 0 y 1",
    "calc.e.ancho": "{que}: hacen falta {ancho} bits, hay {n}",
    "calc.que.numero": "el número",
    "calc.que.bits": "los bits",
    # añadidas con el convertidor (DL-13 corte 21)
    "calc.b.aviso": "Aviso: {a}",
}
registrar(TEXTOS)


def error(msg: str) -> ValidationError:
    """El error de una calculadora. ``detalle`` guarda el mensaje tal cual (un ``Mensaje``
    conserva su plantilla para que la interfaz lo muestre en el idioma en uso)."""
    return con_detalle(ValidationError(f"INVALID_CALC: {msg}"), msg)


@dataclass
class Resultado:
    titulo: str
    valor: str
    pasos: list[str] = field(default_factory=list)
    verificado: bool | None = None          # None: sin segundo camino
    metodo: str = ""                        # cómo se verificó
    datos: dict = field(default_factory=dict)
    avisos: list[str] = field(default_factory=list)

    @property
    def sello(self) -> str:
        if self.verificado is None:
            return _m("calc.sello.sin")
        return _m("calc.sello.ok" if self.verificado else "calc.sello.mal", metodo=self.metodo)

    def texto(self) -> str:
        partes = [f"{self.titulo}: {self.valor}", self.sello]
        if self.avisos:
            partes += [_m("calc.b.aviso", a=_v(a)) for a in self.avisos]
        if self.pasos:
            partes.append("Pasos:")
            partes += [f"  {p}" for p in self.pasos]
        return _lineas(partes)


def verificar(res: Resultado, ok: bool, metodo: str) -> Resultado:
    res.verificado = bool(ok)
    res.metodo = metodo
    return res


def entero(x, que: str | None = None, lo: int | None = None, hi: int | None = None) -> int:
    que = _m("calc.que.numero") if que is None else que
    if isinstance(x, bool):
        raise error(_m("calc.e.entero", que=que))
    if isinstance(x, int):
        v = x
    else:
        s = str(x).strip().replace("_", "")
        try:
            v = int(s, 0) if s.lower().startswith(("0x", "0b", "0o", "-0x", "-0b", "-0o")) else int(s)
        except ValueError:
            raise error(_m("calc.e.no_entero", que=que, x=_campo(x))) from None
    if lo is not None and v < lo:
        raise error(_m("calc.e.minimo", que=que, lo=lo))
    if hi is not None and v > hi:
        raise error(_m("calc.e.maximo", que=que, hi=hi))
    return v


def racional(x, que: str | None = None) -> Fraction:
    """Decimal exacto («0.1» es 1/10, no el doble más cercano), entero o fracción «a/b»."""
    que = _m("calc.que.numero") if que is None else que
    if isinstance(x, Fraction):
        return x
    if isinstance(x, int) and not isinstance(x, bool):
        return Fraction(x)
    s = str(x).strip().replace(",", ".").replace("_", "")
    try:
        if "/" in s:
            a, b = s.split("/", 1)
            return Fraction(int(a), int(b))
        d = Decimal(s)
    except (InvalidOperation, ValueError, ZeroDivisionError):
        raise error(_m("calc.e.no_numero", que=que, x=_campo(x))) from None
    if not d.is_finite():
        raise error(_m("calc.e.no_finito", que=que, x=_campo(x)))
    return Fraction(d)


def bits_de(texto: str, que: str | None = None, ancho: int | None = None) -> list[int]:
    que = _m("calc.que.bits") if que is None else que
    s = str(texto).replace(" ", "").replace("_", "")
    if not s or any(c not in "01" for c in s):
        raise error(_m("calc.e.solo_bits", que=que))
    if ancho is not None and len(s) != ancho:
        raise error(_m("calc.e.ancho", que=que, ancho=ancho, n=len(s)))
    return [int(c) for c in s]


def a_bits(v: int, n: int) -> str:
    """Los ``n`` bits bajos de ``v`` (módulo 2^n), bit de más peso a la izquierda."""
    return format(v % (1 << n), f"0{n}b") if n else ""


def agrupa(bits: str, g: int = 4) -> str:
    """Agrupa desde la derecha en bloques de ``g`` (``0001 1010``)."""
    if g <= 0:
        return bits
    cab = len(bits) % g
    trozos = ([bits[:cab]] if cab else []) + [bits[i:i + g] for i in range(cab, len(bits), g)]
    return " ".join(trozos)


__all__ = [
    "DIGITOS",
    "MAX_BITS",
    "MAX_CIFRAS",
    "Resultado",
    "a_bits",
    "agrupa",
    "bits_de",
    "entero",
    "error",
    "racional",
    "verificar",
]
