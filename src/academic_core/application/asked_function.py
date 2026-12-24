# SPDX-License-Identifier: MIT
"""La función tal como viene en un enunciado: «F = A·B», «F(A,B,C) = A·B», «Σm(1,3)» o «F = ΠM(0,2) + d(1)».

Una lista de números no dice sus variables: aquí se le dan las de aquello con lo que se compara, en el orden de su tabla."""

from __future__ import annotations

import re
from dataclasses import dataclass

from academic_core.domain.digital.boolean import parse_function
from academic_core.errors import ValidationError

_NAMED = re.compile(r"\s*([A-Za-z][A-Za-z0-9_]{0,15})\s*(?:\(([^()]*)\))?\s*=(?!>)(.*)\Z", re.DOTALL)
_LIST = re.compile(r"\s*(?:[Σ∑]\s*m?|[Π∏]\s*M?|[mM])\s*\(\s*[0-9\s,]*\)", re.DOTALL)
_LETTERS = "ABCDEFGHIJKLMNOPQRST"


@dataclass(frozen=True)
class Asked:
    name: str                                               # "" si no lo dice
    names: tuple[str, ...]                                  # las de la cabecera, si la hay
    body: str

    @property
    def listed(self) -> bool:
        return _LIST.match(self.body) is not None


def split(text: str) -> Asked:
    m = _NAMED.match(text)
    if m is None:
        return Asked("", (), text.strip())
    return Asked(m[1], tuple(x.strip() for x in (m[2] or "").split(",") if x.strip()), m[3].strip())


def rows(asked: Asked, inputs: tuple[str, ...]) -> tuple[tuple[str, ...], tuple[int, ...], tuple[int, ...]]:
    """De una lista de números: las variables, las filas a 1 y las que dan igual. ``inputs`` valen si la función no dice las suyas."""
    names = asked.names or inputs
    if not 1 <= len(names) <= len(_LETTERS):
        raise ValidationError("Escribe las variables de la función, como en F(A,B,C) = Σm(1,3).")
    if len(set(names)) != len(names):
        raise ValidationError("En la función hay una variable repetida.")
    spec = parse_function(f"F({','.join(_LETTERS[:len(names)])}) = {asked.body}")
    return names, spec.unos, spec.indiferentes


def moved(rows_: tuple[int, ...], had: tuple[str, ...], names: tuple[str, ...]) -> tuple[int, ...]:
    """Las filas de una tabla con las variables ``had``, contadas en otra con ``names``, que las tiene todas."""
    n, where = len(names), [names.index(x) for x in had]
    return tuple(m for m in range(1 << n) if int("".join(str(m >> (n - 1 - k) & 1) for k in where), 2) in set(rows_))


__all__ = ["Asked", "moved", "rows", "split"]
