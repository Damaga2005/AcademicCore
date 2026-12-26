# SPDX-License-Identifier: MIT
"""Lectura OCR de enunciados de cualquier laboratorio (Matemáticas, Física, Circuitos, Señales, Lógica digital).

Usa el OCR local de ``infrastructure/vision.py`` (OpenCV + Tesseract, sin red), normaliza
confusiones habituales de notación técnica y pasa el texto limpio al enrutador ``statement_where``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from academic_core.application.palette import Entry
from academic_core.application.statement_where import where
from academic_core.infrastructure import circuits_enunciado_archivos as _archivos
from academic_core.infrastructure import vision as _vision

_OCR_REF_L = re.compile(r"\b([RCLVI])l(?=\s*=)")
_OCR_KOHM = re.compile(r"\b([kKmM]?)0hm\b", re.IGNORECASE)
_OCR_OPEN_Q = re.compile(r"(?:^|(?<=[\s,.;:]))[dQé¢][,.\s]*(?=(?:qu[eé]|cu[aá]l|cu[aá]nt|a qu[eé]|d[oó]nde)\b)", re.IGNORECASE)
_OCR_IO_NUM = re.compile(r"\bIO(?=\s*(?:[kKmM]?Hz|[kKmM]?ohm|Ω|V|mV|A|mA|s|ms|m/s|kg|cm|mm|m)\b)")
_OCR_I_DIGIT = re.compile(r"\bI(\d)\b")
_OCR_SEFAL = re.compile(r"\bsefal\b", re.IGNORECASE)
_OCR_MULTI_NL = re.compile(r"\n{3,}")
_OCR_SPACES = re.compile(r"[ \t]{2,}")


@dataclass(frozen=True)
class OcrEnunciado:
    texto_bruto: str
    texto: str
    fuente: str                                             # "ocr" o "pdf-ocr"
    entradas: tuple[Entry, ...]


def normalizar_texto_cientifico(texto: str) -> str:
    """Limpia artefactos frecuentes de Tesseract en enunciados técnicos y científicos."""
    t = texto.replace("\f", "\n").replace("\r\n", "\n").replace("\r", "\n")
    t = t.replace("–", "-").replace("—", "-")
    t = _OCR_REF_L.sub(r"\g<1>1", t)
    t = _OCR_KOHM.sub(r"\g<1>ohm", t)
    t = _OCR_OPEN_Q.sub("¿", t)
    t = _OCR_IO_NUM.sub("10", t)
    t = _OCR_I_DIGIT.sub(r"1\1", t)
    t = _OCR_SEFAL.sub("señal", t)
    t = _OCR_SPACES.sub(" ", t)
    t = _OCR_MULTI_NL.sub("\n\n", t)
    return t.strip()


def leer_enunciado_imagen(contenido: bytes, *, preprocesar: bool = True) -> OcrEnunciado:
    """Ejecuta OCR local sobre una imagen y devuelve el texto limpio más las entradas detectadas."""
    bruto = _vision.texto_documento(contenido, preprocesar=preprocesar)
    limpio = normalizar_texto_cientifico(bruto)
    plano = re.sub(r"\s*\n\s*", " ", limpio).strip()
    entradas = tuple(where(plano)) if plano else ()
    return OcrEnunciado(texto_bruto=bruto, texto=limpio, fuente="ocr", entradas=entradas)


def leer_enunciado_pdf(contenido: bytes, *, max_paginas: int = 5) -> OcrEnunciado:
    """Extrae texto de un PDF (con respaldo OCR si está escaneado) y detecta el laboratorio."""
    import io

    from pypdf import PdfReader

    lector = PdfReader(io.BytesIO(bytes(contenido)))
    bruto = "\n".join(p.extract_text() or "" for p in lector.pages)
    fuente = "pdf"
    if len(bruto.strip()) < 20:
        paginas = _archivos._render_pdf_paginas_png(bytes(contenido), max_paginas=max_paginas)
        if not paginas:
            raise _vision.VisionNoDisponible("PDF escaneado sin motor de renderizado de páginas")
        bruto = "\n".join(_vision.texto_documento(png) for png in paginas)
        fuente = "pdf-ocr"
    limpio = normalizar_texto_cientifico(bruto)
    plano = re.sub(r"\s*\n\s*", " ", limpio).strip()
    entradas = tuple(where(plano)) if plano else ()
    return OcrEnunciado(texto_bruto=bruto, texto=limpio, fuente=fuente, entradas=entradas)


__all__ = ["OcrEnunciado", "leer_enunciado_imagen", "leer_enunciado_pdf", "normalizar_texto_cientifico"]
