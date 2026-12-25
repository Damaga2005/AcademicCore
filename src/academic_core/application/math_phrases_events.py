# SPDX-License-Identifier: MIT
"""Sucesos y aproximaciones como en un examen: «P(A) = 0,4, P(A∪B) = 0,75 y P(B|A) = 0,375. Calcula P(B)» y «aproxima por una normal…»."""

from __future__ import annotations

import re
from dataclasses import replace

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import Guess
from academic_core.application.math_phrases_numbers import _conditional

_P = r"p\s*\([^()=]*\)"
_GIVEN = rf"{_P}\s*=\s*[\d.,/]*\d"
_DATA = rf"(?P<data>{_GIVEN}(?:\s*(?:,|;|\by\b|\be\b)+\s*{_GIVEN})+)"
_ASK = rf"(?:(?:se pide |pide )?(?:calcular?|hallar?|determinar?|obten(?:er)?|cuanto vale|di|,)*\s*:?\s*(?:la probabilidad de |las probabilidades )?{_P}(?:\s*(?:,|\by\b|\be\b)+\s*{_P})*|(?:son|estudia si (?:a y b )?son|di si (?:a y b )?son)?\s*(?:los sucesos )?(?:a y b )?(?:son )?independientes(?: (?:los sucesos )?a y b)?)"
_NORMAL = r"(?:(?:,\s*)?(?:aproximandola |aproximando |aproximada |usando |utilizando |mediante |con |aproxima )(?:la )?(?:aproximacion )?(?:(?:por|a|con|de|mediante) )?(?:la |una )?(?:distribucion |ley )?normal(?: adecuada)?|(?:la )?aproximacion (?:por la |a la |por una )?normal (?:de|para)(?: la)?)"


def _approximated(g: dict) -> list[Guess]:
    """El mismo suceso de una binomial o una Poisson, por la normal y al lado del valor exacto."""
    from academic_core.application.math_phrases import asked, phrases

    rest = re.sub(r"(?i)^aproxima(?:r)?\s+(?:la |una )?", "", f"{g.get('one') or ''} {g.get('two') or ''}".strip(" ,.:"))
    found = phrases(asked(rest)) if rest else []
    return [replace(f, op="aproximacion_normal", why="La aproximación por la normal, al lado del valor exacto") for f in found
            if f.op == "variable_aleatoria" and f.entry.get("dist") in ("binomial", "poisson") and f.entry.get("suceso")]


def _asked(g: dict) -> list[Guess]:
    """Las probabilidades de dos sucesos, con las que se piden delante."""
    wanted = [re.sub(r"(?i)\b(?:no|not)\s*|¬", "no ", re.sub(r"(?i)^p\s*\(|\)$", "", w)).strip() for w in re.findall(rf"(?i){_P}", g["ask"])]
    if not wanted and "independientes" in g["ask"].lower():
        wanted = ["independientes"]
    before = plain(g.get("before") or "")
    if re.search(r"\bincompatibles|\bexcluyentes|\bno (?:son )?independientes|\bdependientes", before):
        return []
    known = {"independientes": True} if re.search(r"\bindependientes\b", before) else {}
    return [replace(f, entry=f.entry | known | ({"pide": ", ".join(wanted)} if wanted else {})) for f in _conditional(g)]


RULES = (
    (rf"(?P<before>[^=()]{{0,140}}?(?:\b(?:con|que|si|verifican|cumplen|dad[ao]s)\s+|[:,]\s*))?{_DATA}\s*[.,:;]*\s*¿?\s*(?P<ask>{_ASK})\s*[.?]*", _asked),
    (rf"(?P<one>.*?)\s*{_NORMAL}\s*(?P<two>.*)", _approximated),
    (r"aproxima(?:r)?\s+(?:la |una )?(?P<one>.*?)\s+(?:por|a|con|mediante)\s+(?:la |una )?(?:distribucion |ley )?normal\s*[,:]?\s*(?P<two>.*)", _approximated),
)

__all__ = ["RULES"]
