# SPDX-License-Identifier: MIT
"""Helpers y constantes compartidos, en el bloque escindido de ``codigos.py`` (§17).

Spec: MATH_LAB ML-17, bloques 9-10 (§8.2) (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``codigos.py``; el código se mueve sin cambios.

Incluye: Helpers compartidos: _error, _no, _Q, _ent, _letra, _al_num, _a_texto.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.errors import UnsupportedError, ValidationError

AVISO_PEDAGOGICO = "material pedagógico: nunca para seguridad real"


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


def _no(mensaje: str) -> UnsupportedError:
    return UnsupportedError(f"UNSUPPORTED: {mensaje}")


def _Q(x) -> Fraction:
    if isinstance(x, Fraction):
        return x
    if isinstance(x, int):
        return Fraction(x)
    s = str(x).strip().replace(",", ".")
    try:
        return Fraction(s)
    except (ValueError, ZeroDivisionError):
        raise _error("BAD_INPUT", f"«{x}» no es un número racional")


def _ent(x, que="n") -> int:
    q = _Q(x)
    if q.denominator != 1:
        raise _error("BAD_INPUT", f"{que} ha de ser entero")
    return q.numerator


# ---------------------------------------------------------------------------
# alfabeto y cifrado clásico (E: César 3/7 finales APR)
# ---------------------------------------------------------------------------

def _letra(c: str) -> int:
    c = c.upper()
    if len(c) != 1 or not ("A" <= c <= "Z"):
        raise _error("BAD_INPUT", f"alfabeto cerrado A-Z sin ñ ni tildes: «{c}»")
    return ord(c) - 65


def _al_num(texto: str) -> list[int]:
    return [_letra(c) for c in texto if not _signo(c)]


def _con_lo_demas(texto: str, cifrado: str) -> str:
    """El cifrado, con los espacios y los signos del texto en su sitio."""
    letras = iter(cifrado)
    return "".join(c if _signo(c) else next(letras) for c in texto)


def _signo(c: str) -> bool:
    return not c.isalpha()


def _a_texto(xs: list[int]) -> str:
    return "".join(chr(x % 26 + 65) for x in xs)
