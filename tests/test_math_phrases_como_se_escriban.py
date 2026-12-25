# SPDX-License-Identifier: MIT
"""Cada frase de las pruebas, escrita sin tildes, con la primera en mayúscula o con dos espacios, tiene que pedir lo mismo.

No dice que la lectura sea buena: dice que no cambia con cosas que no significan nada. Así salió que «mínimo común múltiplo», con
tilde, daba el máximo común divisor."""

from __future__ import annotations

import ast
import re
import unicodedata
from pathlib import Path

import pytest

from academic_core.application.math_detect import detect

HERE = Path(__file__).parent
FILES = sorted({*HERE.glob("test_math_phrases*.py"), *HERE.glob("test_mathlab_*palabras*.py"), *HERE.glob("test_mathlab_*frases*.py"), *HERE.glob("test_mathlab_problemas*.py"), *HERE.glob("test_mathlab_triangulos*.py"), *HERE.glob("test_mathlab_*personas*.py"), *HERE.glob("test_mathlab_*edades*.py")})


def _phrases() -> list[str]:
    out = set()
    for f in FILES:
        for n in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and 12 < len(n.value) < 400 and "\n" not in n.value and len(re.findall(r"[a-zñáéíóú]{3,}", n.value)) >= 2:
                out.add(n.value)
    return sorted(out)


def _bare(text: str) -> str:
    return unicodedata.normalize("NFC", "".join(c for c in unicodedata.normalize("NFD", text) if c != "\u0301"))


def _read(text: str):
    g = detect(text)
    return (g[0].op, _bare(str(g[0].entry)).lower()) if g else None


CHUNKS = 12


@pytest.mark.parametrize("part", range(CHUNKS))
def test_the_same_question_however_it_is_typed(part):
    seen, wrong = 0, []
    for text in _phrases()[part::CHUNKS]:
        want = _read(text)
        if want is None:
            continue
        seen += 1
        for other in (_bare(text), text[0].upper() + text[1:], text.replace(" ", "  ")):
            if other != text and (got := _read(other)) != want:
                wrong.append((other, want, got))
    assert seen > 10 and not wrong, wrong[:3]


VERBS = ("calcula", "halla", "determina", "encuentra", "obtén", "calcular", "obtener")
ORDER = re.compile(r"(?:calcula|halla|determina|encuentra|obtén|calcular|hallar) ", re.I)
THING = re.compile(r"(?:determinante|inversa|derivada|integral|límite|área|volumen|media|mediana|varianza|rango|autovalores|dominio|asíntotas|distancia|ángulo|mcd|mcm|producto|probabilidad|núcleo|matriz|ecuación|longitud|módulo|focos?|incentro|energía|densidad|VAN|TIR|cuota|perímetro|diagonal|centro|simétrico|dimensión|coeficiente|recta|periodo)\b")


@pytest.mark.parametrize("part", range(4))
def test_the_verb_that_orders_it_does_not_matter(part):
    seen, wrong = 0, []
    for text in [t for t in _phrases() if ORDER.match(t) or THING.match(t)][part::4]:
        if (want := _read(text)) is None:
            continue
        seen += 1
        rest = ORDER.sub("", text, count=1)
        wrong += [(f"{v} {rest}", want, got) for v in VERBS if (got := _read(f"{v} {rest}")) != want]
    assert seen > 10 and not wrong, wrong[:3]
