# SPDX-License-Identifier: MIT
"""«¿Es compacto el conjunto x²+y² ≤ 1, y ≥ 0?», «¿es abierto {(x,y) : xy < 1}?»: las condiciones de un conjunto de ℝⁿ, para clasificarlo."""

from __future__ import annotations

import re
from collections.abc import Callable

from academic_core.application.math_phrases_base import Guess, plain

_KIND = r"(?:abierto|cerrado|acotado|compacto|limitado)s?"
_BEFORE = re.compile(rf"^(?:¿\s*)?(?:(?:di|estudia|decide|justifica|comprueba|razona|determina|averigua|clasifica)\s+)?(?:si\s+)?(?:(?:es|son)\s+(?:un\s+(?:conjunto\s+)?)?{_KIND}(?:\s*(?:,|y|o|u)\s*{_KIND})*\s*,?\s*)?"
                     r"(?:topologicamente\s+)?(?:el\s+)?(?:conjunto\s+)?(?:[a-z]\s*=\s*)?(?:de\s+(?:los\s+)?puntos\s+)?(?:(?:con|que cumplen|tales que|dado por|definido por|:)\s+)?")
_AFTER = re.compile(rf"\s*,?\s*(?:(?:es|son)\s+(?:un\s+(?:conjunto\s+)?)?{_KIND}(?:\s*(?:,|y|o|u)\s*{_KIND})*)?\s*[?.]*\s*$")


def sets(raw: str, clean: Callable[[str], str]) -> list[Guess]:
    low = plain(raw)
    if len(low) != len(raw) or not re.search(rf"\b{_KIND}\b|clasifica (?:topologicamente )?(?:el )?conjunto", low) or not re.search(r"[<>≤≥=]", raw):
        return []
    if "{" in raw:
        m = re.search(r"\{(.*)\}", raw)
        if m is None or re.sub(_AFTER, "", re.sub(_BEFORE, "", low[:m.start()] + " " + low[m.end():], count=1), count=1).strip(" ,"):
            return []
        inside = re.sub(r"^\s*(?:\([^)]*\)|[a-z])\s*(?:(?:∈|en|in)\s*(?:R|ℝ)\s*(?:\^\s*\d|[²³ⁿ])?\s*)?(?:[:|]|\btal(?:es)? que\b)\s*(?=.*[<>≤≥=])", "", m[1])
    else:
        head = _BEFORE.match(low)
        start = head.end() if head else 0
        tail = _AFTER.search(low, start)
        inside = raw[start:tail.start() if tail else None]
    parts = [clean(p) for p in re.split(r"\s*[,;]\s*|(?<![-+*/·<>≤≥=(])\s+[ye]\s+(?![-+*/·^<>≤≥=)])(?=[^<>≤≥=]*[<>≤≥=])", inside) if p.strip()]
    if not parts or any(not re.search(r"[<>=≤≥]", p) or re.search(r"[a-zA-Z]{4,}", plain(p)) for p in parts):
        return []
    return [Guess("rn", {"calculo": "conjunto", "conjunto": parts}, "Si el conjunto es abierto, cerrado, acotado y compacto")]


__all__ = ["sets"]
