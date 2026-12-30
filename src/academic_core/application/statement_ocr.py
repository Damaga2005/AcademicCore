# SPDX-License-Identifier: MIT
"""Lectura OCR de enunciados para los 6 laboratorios (Circuitos, Física, Matemáticas, Señales, Lógica digital, Aeroespacial).

Usa el OCR multi-estrategia local de ``infrastructure/vision.py`` (OpenCV + Tesseract ``spa+eng``,
sin red), aplica normalizadores especializados por dominio científico y enruta el texto limpio
mediante ``statement_where``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from academic_core.application.palette import Entry
from academic_core.application.statement_where import where
from academic_core.infrastructure import circuits_enunciado_archivos as _archivos
from academic_core.infrastructure import vision as _vision

# -- patrones compartidos
_OCR_OPEN_Q = re.compile(r"(?:^|(?<=[\s,.;:]))[dQé¢][,.\s]*(?=(?:qu[eé]|cu[aá]l|cu[aá]nt|a qu[eé]|d[oó]nde)\b)", re.IGNORECASE)
_OCR_IO_NUM = re.compile(r"\bIO(?=\s*(?:[kKmM]?Hz|[kKmM]?ohm|Ω|V|mV|A|mA|s|ms|m/s|kg|cm|mm|m|dB|bits?)\b)")
_OCR_I_DIGIT = re.compile(r"\bI(\d)\b")
_OCR_O_DEC = re.compile(r"\bO([.,]\d+)")
_OCR_SEFAL = re.compile(r"\bse[fñ]al\b", re.IGNORECASE)
_OCR_MULTI_NL = re.compile(r"\n{3,}")
_OCR_SPACES = re.compile(r"[ \t]{2,}")

# -- circuitos y electrónica
_OCR_REF_L = re.compile(r"\b([RCLVIQDMO])[li](?=\s*=)")
_OCR_REF_ZERO = re.compile(r"\b([ZRVCIG])O(?=\s*=)")
_OCR_KOHM = re.compile(r"\b([kKmM]?)0hm\b", re.IGNORECASE)
_OCR_OHM_Q = re.compile(r"(\d+(?:[.,]\d+)?)\s*([kKmM]?)(?:Ω|0hm|Q)\b")
_OCR_OHM_ZERO = re.compile(r"(\b(?:Z[0L]|R\d*|R[a-z]?)\s*=\s*\d+(?:[.,]\d+)?)\s+([kKmM]?)[0O](?=\s*[.,;)?\n]|\s|$)")
_OCR_MICRO_U = re.compile(r"(\d+(?:[.,]\d+)?)\s*u([FHAVΩ]|ohm)\b")

# -- física
_OCR_MS2 = re.compile(r"\bm\s*/\s*s\s*(?:\^?2|²)\b")
_OCR_SCI = re.compile(r"(\d+(?:[.,]\d+)?)\s*[xX×·]\s*10\s*\^?\s*([-−+]?\d+)")

# -- matemáticas
_OCR_MATH_FUNCS = (
    (re.compile(r"\b1n\s*\("), "ln("),
    (re.compile(r"\b1og\s*\("), "log("),
    (re.compile(r"\bc0s\s*\("), "cos("),
    (re.compile(r"\bs1n\s*\("), "sin("),
    # Probabilidad condicional leída por Tesseract como I, l, 1, J o / en lugar de |
    (re.compile(r"\bP\s*\(\s*([A-Z])\s*[Il1J/]\s*([A-Z](?:c|'|̅)?)\s*\)"), r"P(\1|\2)"),
    (re.compile(r"\bEm\s*\("), "Σm("),
)

# -- señales y sistemas
_OCR_SIG_KHZ = re.compile(r"\b([kKmMgG])H[2zZ]\b")
_OCR_SIG_DB = re.compile(r"\bd8\b")
_OCR_SIG_ZN = re.compile(r"\bz\s*\^\s*[-−]1\b")

# -- lógica digital
_OCR_HEX_0X = re.compile(r"\bO[xX]([0-9a-fA-F]+)\b")
_OCR_BIN_0B = re.compile(r"\bO[bB]([01]+)\b")

# -- aeroespacial
_OCR_AERO_UNITS = (
    (re.compile(r"\bd8W\b"), "dBW"),
    (re.compile(r"\bd8i\b"), "dBi"),
    (re.compile(r"\bd8Hz\b"), "dBHz"),
    (re.compile(r"\bE1RP\b"), "EIRP"),
    (re.compile(r"\bC/N0\b|\bC/NO\b"), "C/N0"),
    (re.compile(r"\bEb/NO\b"), "Eb/N0"),
)


@dataclass(frozen=True)
class OcrEnunciado:
    texto_bruto: str
    texto: str
    fuente: str                                             # "ocr", "pdf" o "pdf-ocr"
    entradas: tuple[Entry, ...]
    confianza_media: float = 100.0
    estrategia: str = "directa"
    palabras_baja_confianza: tuple[str, ...] = ()


def normalizar_ocr_circuitos(texto: str) -> str:
    """Corrige confusiones OCR propias de Circuitos y Electrónica (sin alterar ``RL``, ``CL``, ``VL``)."""
    t = _OCR_REF_L.sub(r"\g<1>1", texto)
    t = _OCR_REF_ZERO.sub(r"\g<1>0", t)
    t = _OCR_KOHM.sub(r"\g<1>ohm", t)
    t = _OCR_OHM_Q.sub(r"\1 \2ohm", t)
    t = _OCR_OHM_ZERO.sub(r"\1 \2ohm", t)
    t = _OCR_MICRO_U.sub(r"\1 µ\2", t)
    return t


def normalizar_ocr_fisica(texto: str) -> str:
    """Corrige confusiones OCR propias de Física (unidades compuestas y notación científica)."""
    t = _OCR_MS2.sub("m/s²", texto)
    t = _OCR_SCI.sub(r"\1·10^\2", t)
    return t


def normalizar_ocr_matematicas(texto: str) -> str:
    """Corrige confusiones OCR propias de Matemáticas (``1n(`` → ``ln(``, ``c0s(`` → ``cos(``)."""
    t = texto
    for pat, rep in _OCR_MATH_FUNCS:
        t = pat.sub(rep, t)
    return t


def normalizar_ocr_senales(texto: str) -> str:
    """Corrige confusiones OCR propias de Señales y Sistemas (``kH2`` → ``kHz``, ``d8`` → ``dB``)."""
    t = _OCR_SIG_KHZ.sub(r"\1Hz", texto)
    t = _OCR_SIG_DB.sub("dB", t)
    t = _OCR_SIG_ZN.sub("z^-1", t)
    return t


def normalizar_ocr_digital(texto: str) -> str:
    """Corrige confusiones OCR propias de Lógica digital (``Ox3F`` → ``0x3F``, ``Ob1010`` → ``0b1010``)."""
    t = _OCR_HEX_0X.sub(r"0x\1", texto)
    t = _OCR_BIN_0B.sub(r"0b\1", t)
    return t


def normalizar_ocr_aero(texto: str) -> str:
    """Corrige confusiones OCR propias de Aeroespacial (``d8W`` → ``dBW``, ``C/NO`` → ``C/N0``)."""
    t = texto
    for pat, rep in _OCR_AERO_UNITS:
        t = pat.sub(rep, t)
    return t


def normalizar_texto_cientifico(texto: str, dominio: str = "todos") -> str:
    """Limpia artefactos frecuentes de Tesseract en enunciados técnicos de todos los laboratorios."""
    t = texto.replace("\f", "\n").replace("\r\n", "\n").replace("\r", "\n")
    t = t.replace("–", "-").replace("—", "-")
    t = _OCR_OPEN_Q.sub("¿", t)
    t = _OCR_O_DEC.sub(r"0\1", t)
    t = _OCR_SEFAL.sub("señal", t)
    if dominio in ("todos", "circuitos"):
        t = normalizar_ocr_circuitos(t)
    if dominio in ("todos", "fisica"):
        t = normalizar_ocr_fisica(t)
    if dominio in ("todos", "matematicas"):
        t = normalizar_ocr_matematicas(t)
    if dominio in ("todos", "senales"):
        t = normalizar_ocr_senales(t)
    if dominio in ("todos", "digital"):
        t = normalizar_ocr_digital(t)
    if dominio in ("todos", "aero"):
        t = normalizar_ocr_aero(t)
    t = _OCR_IO_NUM.sub("10", t)
    t = _OCR_I_DIGIT.sub(r"1\1", t)
    t = _OCR_SPACES.sub(" ", t)
    t = _OCR_MULTI_NL.sub("\n\n", t)
    return t.strip()


def leer_enunciado_imagen(contenido: bytes, *, preprocesar: bool = True, dominio: str = "todos") -> OcrEnunciado:
    """Ejecuta OCR local multi-estrategia sobre una imagen y devuelve texto limpio, confianza y entradas."""
    res = _vision.texto_documento_con_confianza(contenido, preprocesar=preprocesar)
    limpio = normalizar_texto_cientifico(res.texto, dominio=dominio)
    plano = re.sub(r"\s*\n\s*", " ", limpio).strip()
    entradas = tuple(where(plano)) if plano else ()
    return OcrEnunciado(
        texto_bruto=res.texto,
        texto=limpio,
        fuente="ocr",
        entradas=entradas,
        confianza_media=res.confianza_media,
        estrategia=res.estrategia,
        palabras_baja_confianza=res.palabras_baja_confianza,
    )


def leer_enunciado_pdf(contenido: bytes, *, max_paginas: int = 5, dominio: str = "todos") -> OcrEnunciado:
    """Extrae texto de un PDF (con respaldo OCR multi-estrategia si está escaneado) y detecta el laboratorio."""
    import io

    from pypdf import PdfReader

    lector = PdfReader(io.BytesIO(bytes(contenido)))
    bruto = "\n".join(p.extract_text() or "" for p in lector.pages)
    fuente = "pdf"
    conf = 100.0
    estrategia = "capa_texto"
    bajas: tuple[str, ...] = ()
    if len(bruto.strip()) < 20:
        paginas = _archivos._render_pdf_paginas_png(bytes(contenido), max_paginas=max_paginas)
        if not paginas:
            raise _vision.VisionNoDisponible("PDF escaneado sin motor de renderizado de páginas")
        resultados = [_vision.texto_documento_con_confianza(png) for png in paginas]
        bruto = "\n".join(r.texto for r in resultados)
        conf = sum(r.confianza_media for r in resultados) / len(resultados) if resultados else 0.0
        estrategia = resultados[0].estrategia if resultados else "ocr"
        bajas = tuple(w for r in resultados for w in r.palabras_baja_confianza)[:12]
        fuente = "pdf-ocr"
    limpio = normalizar_texto_cientifico(bruto, dominio=dominio)
    plano = re.sub(r"\s*\n\s*", " ", limpio).strip()
    entradas = tuple(where(plano)) if plano else ()
    return OcrEnunciado(
        texto_bruto=bruto,
        texto=limpio,
        fuente=fuente,
        entradas=entradas,
        confianza_media=conf,
        estrategia=estrategia,
        palabras_baja_confianza=bajas,
    )


__all__ = [
    "OcrEnunciado",
    "leer_enunciado_imagen",
    "leer_enunciado_pdf",
    "normalizar_ocr_aero",
    "normalizar_ocr_circuitos",
    "normalizar_ocr_digital",
    "normalizar_ocr_fisica",
    "normalizar_ocr_matematicas",
    "normalizar_ocr_senales",
    "normalizar_texto_cientifico",
]
