# SPDX-License-Identifier: MIT
"""Extractor limpio de problemas de exámenes PDF (salta cabeceras UPC/ETSETB/ATENEA y páginas de solución manuscrita)."""

from __future__ import annotations

import re
from dataclasses import dataclass

_HEADER_LINE = re.compile(
    r"(?i)^(?:"
    r"\s*universitat\s+polit[eè]cnica\s+de\s+catalunya.*|"
    r"\s*departament\s+d['’]enginyeria.*|"
    r"\s*e\.?t\.?s\.?(?:e\.?t\.?b\.?)?\s*.*|"
    r"\s*grau\s+en\s+enginyeria.*|"
    r"\s*grado\s+(?:de|en)\s+ingenier[ií]a.*|"
    r"\s*(?:publicaci[oó]n?|al[·.]?legacions|revisi[oó]n?|consulta\s+de\s+la\s+correcci[oó]n?).*|"
    r"\s*(?:cognoms\s+i\s+nom|apellidos\s+y\s+nombre|dni|titulaci[oó]|assignatura|p[aà]gina\s+\d+).*|"
    r"\s*(?:durada|duraci[oó]n|professors?|curs\s+\d{4}|examen\s+(?:final|parcial)|control\s+de\s+teoria).*|"
    r"\s*(?:cal\s+tenir\s+la\s+c[aà]mera|identificaci[oó]\s+amb|cal\s+lliurar|cronograma\s+del\s+problema).*|"
    r"\s*[\d\s/\-.de]+$"
    r")$"
)

_PROBLEM_SPLIT = re.compile(
    r"(?:^|\n)\s*(?P<hdr>(?:Problema|Exercici|Ejercicio|Q[üu]esti[oó]|Cuesti[oó]n|P)\s*\d+\b(?:\s*\([^)]*\))?\.?)",
    re.I,
)

_SOLUTION_START = re.compile(r"(?:^|\n)\s*(?:Soluci[oó]n?)\b", re.I)


@dataclass(frozen=True)
class ExtractedProblem:
    title: str
    text: str
    has_figure_ref: bool


def strip_exam_headers(raw: str) -> str:
    """Elimina líneas administrativas típicas de portadas de exámenes UPC/ETSETB/ATENEA."""
    kept: list[str] = []
    for line in raw.splitlines():
        s = line.strip()
        if not s:
            continue
        if _HEADER_LINE.match(s):
            continue
        kept.append(s)
    return "\n".join(kept)


def extract_problems(pages: list[str] | tuple[str, ...]) -> list[ExtractedProblem]:
    """Extrae problemas individuales limpios a partir de las páginas de texto de un examen PDF."""
    full = "\n".join(strip_exam_headers(p) for p in pages if p and p.strip())
    if not full.strip():
        return []
    # Si el documento incluye una sección explícita de "Solució / Solución", quedarnos con los enunciados previos
    if sm := _SOLUTION_START.search(full):
        if sm.start() > 120:
            full = full[:sm.start()].strip()

    matches = list(_PROBLEM_SPLIT.finditer(full))
    out: list[ExtractedProblem] = []
    if matches:
        for i, m in enumerate(matches):
            start = m.start()
            end = matches[i + 1].start() if i + 1 < len(matches) else len(full)
            chunk = re.sub(r"\s+", " ", full[start:end]).strip()
            if len(chunk) < 35:
                continue
            has_fig = bool(re.search(r"(?i)\b(?:de\s+la\s+figura|seg[uú]ent\s+circuit|siguiente\s+circuito|fig\.\s*\d|cronograma|esquema\s+de\s+la\s+figura)\b", chunk))
            out.append(ExtractedProblem(title=m["hdr"].strip(), text=chunk, has_figure_ref=has_fig))
    elif len(full) >= 40:
        clean = re.sub(r"\s+", " ", full).strip()
        has_fig = bool(re.search(r"(?i)\b(?:de\s+la\s+figura|seg[uú]ent\s+circuit|siguiente\s+circuito|fig\.\s*\d|cronograma)\b", clean))
        out.append(ExtractedProblem(title="Enunciado", text=clean[:1500], has_figure_ref=has_fig))
    return out


__all__ = ["ExtractedProblem", "extract_problems", "strip_exam_headers"]
