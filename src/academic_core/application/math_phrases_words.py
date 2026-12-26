# SPDX-License-Identifier: MIT
"""Lo que comparten los problemas de probabilidad contados con palabras: números, raíces de palabras y dónde empieza la pregunta."""

from __future__ import annotations

import re

ASK = r"(?:probabilidad(?:es)? (?:de|hay)|(?:que|cual es el|calcul[ae] el|hall[ae] el|determin[ae] el) (?:porcentaje|tanto por ciento|proporcion)|que proporcion)"

NEUTRAL = {"haya", "vaya", "vayan", "sean", "sera", "salga", "salgan", "sale", "menos", "como", "mucho", "minimo", "maximo", "exactamente", "justo", "solo", "solamente", "obtener", "tener", "tenga", "tengan", "entre", "ellos", "ellas", "esos", "esas", "elegidos",
            "elegidas", "azar", "sumo", "mismo", "encontrar", "exactamente", "sean", "estos", "estas", "resulten", "resulte", "total", "sacar", "todos", "todas", "veces", "ocasiones", "cada", "tiene", "tienen", "esta", "este", "probabilidad", "para", "estan", "esten"}


def num(text: str) -> str:
    return text.replace(",", ".")


def stem(w: str) -> str:
    """La raíz, para ver que «acierte» y «acertar» son lo mismo."""
    return re.sub(r"(?:[aeo]n?|[aei]r|s)$", "", re.sub("ue", "o", re.sub("ie", "e", w)))[:4]


def content(t: str) -> set[str]:
    return {stem(w) for w in re.findall(r"[a-zñ]{4,}", t) if w not in NEUTRAL}


__all__ = ["ASK", "NEUTRAL", "content", "num", "stem"]
