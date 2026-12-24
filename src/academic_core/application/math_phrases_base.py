# SPDX-License-Identifier: MIT
"""Lo que propone «Detectar»: una operación, su entrada y por qué."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Guess:
    op: str
    entry: object
    why: str


__all__ = ["Guess"]
