# SPDX-License-Identifier: MIT
"""Extractor limpio de problemas de exámenes PDF (salta cabeceras UPC/ETSETB/ATENEA y páginas de solución manuscrita)."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass


def clean_pdf_math_unicode(text: str) -> str:
    """Limpia glifos matemáticos Unicode (U+1D400..U+1D7FF) y duplicados fake-bold típicos de PDFs Word/LaTeX.

    Ej.: ``𝑥𝑥[𝑛𝑛]`` -> ``x[n]``, ``𝑓𝑓𝑚𝑚`` -> ``fm``, ``𝑁𝑁 = 2000`` -> ``N = 2000``, sin tocar letras ASCII normales.
    """
    out: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        code = ord(ch)
        if 0x1D400 <= code <= 0x1D7FF:
            # Saltar duplicado consecutivo idéntico de fake-bold en PDF
            if i + 1 < n and text[i + 1] == ch:
                i += 1
            out.append(unicodedata.normalize("NFKC", ch))
        else:
            out.append(ch)
        i += 1
    return "".join(out)

_HEADER_LINE = re.compile(
    r"(?i)^(?:"
    r"\s*universitat\s+polit[eè]cnica\s+de\s+catalunya.*|"
    r"\s*departament\s+d['’]?(?:enginyeria|f[ií]sica).*|"
    r"\s*e\.?t\.?s\.?(?:e\.?t\.?b\.?)?\s*.*|"
    r"\s*(?:fisica\s+)?greelec\b.*|"
    r"\s*grau\s+en\s+enginyeria.*|"
    r"\s*grado\s+(?:de|en)\s+ingenier[ií]a.*|"
    r"\s*(?:electr[oó]nica\s+)?electromagnetismo\s+aplicado.*|"
    r"\s*y\s+sistemas\s+fot[oó]nicos.*|"
    r"\s*ejercicio\s+evaluaci[oó]n\s+continua.*|"
    r"\s*(?:publicaci[oó]n?|al[·.]?legacions|revisi[oó]n?|consulta\s+de\s+la\s+correcci[oó]n?).*|"
    r"\s*(?:nom\s+i\s+cognoms|cognoms\s+i\s+nom|apellidos\s+y\s+nombre|nombre\s*:|dni|titulaci[oó]|assignatura|p[aà]gina\s+\d+|lloc\s*:).*|"
    r"\s*(?:durada|duraci[oó]n|professors?|curs\s+\d{4}|examen\s+(?:final|parcial)|control\s+de\s+teoria).*|"
    r"\s*(?:cal\s+tenir\s+la\s+c[aà]mera|identificaci[oó]\s+amb|cal\s+lliurar|cronograma\s+del\s+problema).*|"
    r"\s*[\d\s/\-.de]+$"
    r")$"
)


def is_ocr_garbage(text: str) -> bool:
    """Detecta ruido OCR severo (páginas escaneadas ilegibles) para fallar cerrado."""
    s = text.strip()
    if len(s) < 25:
        return True
    letters = sum(1 for c in s if c.isalpha())
    weird = sum(1 for c in s if not (c.isalnum() or c.isspace() or c in ".,;:?!¿¡()[]{}+-*/=<>^_%'\"°·−×÷√πΩμµλαβγδεζηθικνξρστφχψω"))
    if letters < 12 or (letters / max(1, len(s))) < 0.35:
        return True
    if (weird / max(1, len(s))) > 0.03:
        return True
    if "....." in s or "• •" in s or "➔" in s or "• (" in s:
        return True
    return False

_PROBLEM_SPLIT = re.compile(
    r"(?:^|\n)\s*(?P<hdr>(?:Problema|Exercici|Ejercicio|Q[üu]esti[oó]|Cuesti[oó]n|P)\s*\d+\b(?:\s*\([^)]*\))?\.?)",
    re.I,
)

_SOLUTION_START = re.compile(r"(?:^|\n)\s*(?:Soluci[oó]n?)\b", re.I)


_POINTS_RE = re.compile(r"\(\s*(\d+(?:[.,]\d+)?)\s*(?:punts?|puntos?|pts?|%)\s*\)", re.I)


def detect_exam_language(text: str) -> str:
    """Mejora 31: detecta automáticamente el idioma predominante del examen ('ca', 'es' o 'en')."""
    low = f" {text.lower()} "
    ca_hits = sum(low.count(w) for w in (" calculeu ", " trobeu ", " obtingueu ", " sigui ", " amb ", " dels ", " les ", " freqüència ", " l'angle ", " alçada ", " punts)"))
    es_hits = sum(low.count(w) for w in (" calcula ", " calcule ", " halla ", " obtén ", " sea ", " con ", " los ", " las ", " frecuencia ", " ángulo ", " puntos)"))
    en_hits = sum(low.count(w) for w in (" calculate ", " find ", " compute ", " given ", " the ", " with ", " points)"))
    if ca_hits >= es_hits and ca_hits > en_hits and ca_hits >= 1:
        return "ca"
    if en_hits > es_hits and en_hits >= 2:
        return "en"
    return "es"


def extract_problem_points(text: str) -> float | None:
    """Mejora 32: extrae la puntuación asignada a un problema (p. ej. '(2.5 punts)' -> 2.5)."""
    m = _POINTS_RE.search(text)
    if not m:
        return None
    try:
        return float(m[1].replace(",", "."))
    except ValueError:
        return None


def is_formula_sheet_or_duplicate(page_text: str, seen_hashes: set[str] | None = None) -> bool:
    """Mejora 33: detecta páginas duplicadas o anexos de formulario sin enunciado."""
    import hashlib

    clean = re.sub(r"\s+", " ", (page_text or "").strip()).lower()
    if not clean:
        return True
    if seen_hashes is not None:
        h = hashlib.sha1(clean.encode("utf-8", errors="ignore")).hexdigest()
        if h in seen_hashes:
            return True
        seen_hashes.add(h)
    if re.search(r"^(?:formulari(?:o)?|taula\s+de\s+transformades|tabla\s+de\s+transformadas|anexo\s+de\s+f[oó]rmulas)\b", clean):
        return True
    return False


def classify_problem_type(text: str, has_figure_ref: bool = False) -> str:
    """Mejora 34: clasifica un enunciado en 'proof', 'schematic', 'numeric' o 'conceptual'."""
    low = (text or "").lower()
    if re.search(r"\b(?:demuestra|demostreu|demostrar|prueba\s+que|prova\s+que|por\s+inducci[oó]n)\b", low):
        return "proof"
    if has_figure_ref or re.search(r"\b(?:de\s+la\s+figura|seg[uú]ent\s+circuit|siguiente\s+circuito|cronograma)\b", low):
        return "schematic"
    if re.search(r"\d+(?:[.,]\d+)?\s*(?:v|a|w|ω|ohm|hz|khz|mhz|ghz|m|cm|mm|km|kg|s|ms|ns|f|nf|pf|µf|h|mh|db|°|%|bits?)\b", low):
        return "numeric"
    return "conceptual"


@dataclass(frozen=True)
class ExtractedProblem:
    title: str
    text: str
    has_figure_ref: bool
    language: str = "es"
    points: float | None = None
    problem_type: str = "numeric"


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
    seen: set[str] = set()
    kept_pages = [
        strip_exam_headers(clean_pdf_math_unicode(p))
        for p in pages
        if p and p.strip() and not is_formula_sheet_or_duplicate(p, seen)
    ]
    full = "\n".join(p for p in kept_pages if p.strip())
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
            if len(chunk) < 35 or is_ocr_garbage(chunk):
                continue
            has_fig = bool(re.search(r"(?i)\b(?:de\s+la\s+figura|seg[uú]ent\s+circuit|siguiente\s+circuito|fig\.\s*\d|cronograma|esquema\s+de\s+la\s+figura)\b", chunk))
            out.append(ExtractedProblem(
                title=m["hdr"].strip(),
                text=chunk,
                has_figure_ref=has_fig,
                language=detect_exam_language(chunk),
                points=extract_problem_points(chunk),
                problem_type=classify_problem_type(chunk, has_fig),
            ))
    elif len(full) >= 40:
        clean = re.sub(r"\s+", " ", full).strip()
        if not is_ocr_garbage(clean):
            has_fig = bool(re.search(r"(?i)\b(?:de\s+la\s+figura|seg[uú]ent\s+circuit|siguiente\s+circuito|fig\.\s*\d|cronograma)\b", clean))
            out.append(ExtractedProblem(
                title="Enunciado",
                text=clean[:1500],
                has_figure_ref=has_fig,
                language=detect_exam_language(clean),
                points=extract_problem_points(clean),
                problem_type=classify_problem_type(clean, has_fig),
            ))
    return out


__all__ = [
    "ExtractedProblem",
    "clean_pdf_math_unicode",
    "classify_problem_type",
    "detect_exam_language",
    "extract_problem_points",
    "extract_problems",
    "is_formula_sheet_or_duplicate",
    "is_ocr_garbage",
    "strip_exam_headers",
]
