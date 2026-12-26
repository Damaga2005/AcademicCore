# SPDX-License-Identifier: MIT
"""Lector de la respuesta numérica del alumno (§15.4.1, punto 1).

Admite, además de lo que ya lee `units.parse_quantity`:

- coma decimal (``3,2 mA``); si aparecen coma **y** punto, o más de una coma,
  la respuesta es ambigua y se rehúsa (no se adivina un separador de miles);
- potencias de diez escritas a mano: ``3.2×10^-3``, ``3.2·10^(-3)``,
  ``3.2*10^-3``, ``3.2x10^-3``, ``3.2×10⁻³``;
- código RKM: ``4k7`` = 4,7 k, ``2u2`` = 2,2 µ, ``4R7`` = 4,7 (Ω);
- unidades especiales que el sistema de unidades no tiene: ``dB`` y los
  ángulos en grados (``°``, ``º``, ``deg``, ``grados``); ``rad`` sí existe
  (adimensional) y se marca para poder pasarlo a grados.

Nunca se evalúa el texto: todo es expresión regular y `Decimal`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from academic_core.domain.circuits.units import (
    DIMENSIONLESS, Quantity, Unit, UnitError, parse_unit,
)


class RespuestaIlegible(ValueError):
    """La respuesta no se puede leer sin adivinar."""


UNO = Unit("1", "1", "", DIMENSIONLESS, Decimal(1))

#: Unidades «especiales»: no son del sistema de unidades, el corrector las trata.
ESPECIALES = {"dB": "dB", "db": "dB", "DB": "dB",
              "°": "deg", "º": "deg", "deg": "deg", "grados": "deg", "grado": "deg"}

_SUPER = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺", "0123456789-+")
_MAX_LONGITUD = 64

_NUM = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)"
_POT10 = re.compile(
    rf"^\s*({_NUM})\s*(?:[×x·*]|\\times|\\cdot)\s*10\s*\^?\s*\(?\s*([+-]?\d+)\s*\)?\s*(.*?)\s*$")
_EXP = re.compile(rf"^\s*({_NUM})(?:[eE]([+-]?\d+))?\s*(.*?)\s*$")
_RKM = re.compile(r"^\s*([+-]?)(\d+)([pnuµmkMGR])(\d+)\s*(.*?)\s*$")
_SOLO_PREFIJO = ("p", "n", "u", "µ", "k", "M", "G")
_PREFIJO_RKM = {"p": "p", "n": "n", "u": "u", "µ": "u", "m": "m",
                "k": "k", "M": "M", "G": "G", "R": ""}


@dataclass(frozen=True)
class Respuesta:
    """Una respuesta leída. ``valor`` está en ``unidad`` (o en dB/grados)."""

    texto: str
    valor: Decimal
    unidad: Unit | None      # None: el alumno no escribió unidad
    especial: str | None     # "dB", "deg" o "rad" (rad sí está en `unidad`)
    cifras: int              # cifras significativas escritas (mínimo seguro)
    prefijo: bool = False    # sin unidad, pero con prefijo («2k», «4k7»): el
                             # valor ya está multiplicado y va en unidad SI base

    @property
    def sin_unidad(self) -> bool:
        return self.unidad is None and self.especial is None

    def a_base(self) -> Decimal:
        """Valor en la unidad SI base (para las magnitudes del sistema)."""
        if self.unidad is None:
            return self.valor
        return Quantity(self.valor, self.unidad).to_base()


def cuenta_cifras(mantisa: str) -> int:
    """Cifras significativas de una mantisa escrita.

    Los ceros finales de un entero sin punto (``1200``) son ambiguos; se
    cuentan como **no** significativos (mínimo seguro). Un cero solo cuenta 1.
    """
    m = mantisa.lstrip("+-")
    entero, _, decimales = m.partition(".")
    digitos = (entero + decimales)
    sin_ceros_izq = digitos.lstrip("0")
    if not sin_ceros_izq:
        return 1
    if "." in m:
        return len(sin_ceros_izq)
    return len(sin_ceros_izq.rstrip("0")) or 1


def _decimal(txt: str) -> Decimal:
    try:
        d = Decimal(txt)
    except InvalidOperation:
        raise RespuestaIlegible(f"número ilegible: {txt!r}") from None
    if not d.is_finite():
        raise RespuestaIlegible(f"número no finito: {txt!r}")
    return d


def _unidad(txt: str):
    """(Unit | None, especial | None) de un texto de unidad."""
    u = txt.strip()
    if not u:
        return None, None
    if u in ESPECIALES:
        return None, ESPECIALES[u]
    if u.lower() == "rad":
        return parse_unit("rad"), "rad"
    try:
        return parse_unit(u), None
    except (UnitError, ValueError):
        raise RespuestaIlegible(f"unidad desconocida: {u!r}") from None


def lee(texto: str) -> Respuesta:
    """Lee una respuesta escrita por el alumno. Rehúsa lo ambiguo."""
    if not isinstance(texto, str):
        raise RespuestaIlegible("la respuesta debe ser texto")
    t = texto.strip()
    if not t:
        raise RespuestaIlegible("respuesta vacía")
    if len(t) > _MAX_LONGITUD:
        raise RespuestaIlegible("respuesta demasiado larga")
    t = t.replace("\u03bc", "\u00b5").replace("−", "-").replace(" ", " ").translate(_SUPER)
    if "," in t:
        if "." in t or t.count(",") > 1:
            raise RespuestaIlegible(
                f"separador decimal ambiguo en {texto!r}: usa solo coma o solo punto")
        t = t.replace(",", ".")

    m = _RKM.match(t)
    if m:
        signo, ent, pre, dec, resto = m.groups()
        mantisa = f"{signo}{ent}.{dec}"
        valor = _decimal(mantisa)
        uni, esp = _unidad(resto)
        if esp is not None:
            raise RespuestaIlegible("el código RKM no admite dB ni grados")
        prefijo = _PREFIJO_RKM[pre]
        if pre == "R" and uni is not None and uni.base != "ohm":
            raise RespuestaIlegible("el código R solo vale para resistencias")
        if uni is None:
            if pre == "R":
                uni = parse_unit("ohm")
            else:
                # 4k7 sin unidad: valor con el prefijo, en unidad sin dimensión.
                valor = valor.scaleb(_exp_prefijo(prefijo))
                return Respuesta(texto, valor, None, None, cuenta_cifras(mantisa), True)
        elif uni.prefix:
            raise RespuestaIlegible("prefijo repetido (código RKM y unidad)")
        else:
            uni = parse_unit(prefijo + uni.base) if prefijo else uni
        return Respuesta(texto, valor, uni, None, cuenta_cifras(mantisa))

    m = _POT10.match(t)
    if m:
        mantisa, exp, resto = m.groups()
        valor = _decimal(mantisa).scaleb(int(exp))
    else:
        m = _EXP.match(t)
        if not m:
            raise RespuestaIlegible(f"no se entiende {texto!r}")
        mantisa, exp, resto = m.groups()
        valor = _decimal(mantisa)
        if exp is not None:
            valor = valor.scaleb(int(exp))
    if resto.strip() in _SOLO_PREFIJO:
        # «2k», «10 µ»: prefijo sin unidad. «m» no está: es el metro.
        valor = valor.scaleb(_exp_prefijo(_PREFIJO_RKM[resto.strip()]))
        return Respuesta(texto, valor, None, None, cuenta_cifras(mantisa), True)
    uni, esp = _unidad(resto)
    return Respuesta(texto, valor, uni, esp, cuenta_cifras(mantisa))


def _exp_prefijo(prefijo: str) -> int:
    from academic_core.domain.circuits.units import PREFIXES
    return int(PREFIXES[prefijo])
