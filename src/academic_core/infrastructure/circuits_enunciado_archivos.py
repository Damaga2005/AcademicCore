# SPDX-License-Identifier: MIT
"""CI-13 §15.7: enunciado desde un PDF o una imagen.

``analiza_pdf`` lee la capa de texto de un PDF (pypdf, extra «pdf») y ``analiza_imagen`` usa OCR
si hay `tesseract` (prueba `spa+eng` y cae a `eng`); sin OCR disponible lo rehúsa declarando el
límite. El análisis del texto es el del dominio (``exercises.enunciado.analiza``).
"""

from __future__ import annotations

import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from academic_core.domain.circuits.exercises.enunciado import (
    Borrador,
    EnunciadoInvalido,
    analiza,
    con_prefijo_fuente,
    limpia_pdf,
)
from academic_core.infrastructure import vision as _vision

_WHICH_ORIG = shutil.which


def _busca_tesseract() -> str | None:
    """Localiza `tesseract` en PATH o en las rutas estándar de instalación de Windows."""
    ruta = shutil.which("tesseract")
    if ruta is not None:
        return ruta
    # Si un test parcheó shutil.which para simular ausencia, respetar el parche.
    if shutil.which is not _WHICH_ORIG:
        return None
    if sys.platform == "win32":
        for cand in (
            Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe"),
            Path(r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"),
        ):
            if cand.is_file():
                return str(cand)
    return None


def _render_pdf_paginas_png(contenido: bytes, max_paginas: int = 5) -> list[bytes]:
    """Renderiza las páginas de un PDF escaneado a PNG (200 DPI) usando PyMuPDF o pypdfium2."""
    try:
        import fitz  # PyMuPDF

        doc = fitz.open(stream=contenido, filetype="pdf")
        try:
            paginas = []
            for i in range(min(len(doc), max_paginas)):
                pix = doc[i].get_pixmap(dpi=200)
                paginas.append(pix.tobytes("png"))
            return paginas
        finally:
            doc.close()
    except ImportError:
        pass
    try:
        import pypdfium2 as pdfium

        doc = pdfium.PdfDocument(contenido)
        try:
            paginas = []
            for i in range(min(len(doc), max_paginas)):
                page = doc[i]
                bmp = page.render(scale=200 / 72)
                pil = bmp.to_pil()
                buf = io.BytesIO()
                pil.save(buf, format="PNG")
                paginas.append(buf.getvalue())
            return paginas
        finally:
            doc.close()
    except ImportError:
        return []


def analiza_pdf(contenido: bytes) -> Borrador:
    """Lee la capa de texto de un PDF (pypdf) y analiza el enunciado resultante.

    Si el PDF no tiene capa de texto (escaneado) e incluye páginas renderizables y Tesseract
    local está disponible, aplica OCR página a página; en caso contrario se rehúsa declarando
    el límite: no se inventa texto que no está."""
    if not isinstance(contenido, (bytes, bytearray)) or not contenido:
        raise EnunciadoInvalido("el PDF está vacío")
    try:
        from pypdf import PdfReader
    except ImportError:
        raise EnunciadoInvalido(
            "PDF: pypdf no está instalado (extra «pdf»); no se puede leer la capa de texto") from None
    try:
        lector = PdfReader(io.BytesIO(bytes(contenido)))
        texto = limpia_pdf("\n".join(p.extract_text() or "" for p in lector.pages))
    except Exception as e:  # noqa: BLE001 - pypdf lanza varias no tipadas
        raise EnunciadoInvalido(f"no se pudo leer el PDF: {e}") from None
    if len(texto.strip()) < 20:
        if _busca_tesseract() is not None:
            paginas = _render_pdf_paginas_png(bytes(contenido))
            if paginas:
                trozos = []
                for png in paginas:
                    try:
                        trozos.append(_vision.texto_documento(png))
                    except Exception:  # noqa: BLE001
                        continue
                ocr_txt = _normaliza_ocr_circuitos("\n".join(trozos)).strip()
                if len(ocr_txt) >= 10:
                    return con_prefijo_fuente(analiza(ocr_txt), "pdf-ocr")
        raise EnunciadoInvalido(
            "el PDF no tiene capa de texto (parece escaneado): hace falta OCR (tesseract) "
            "sobre las páginas, no disponible en el asistente")
    return con_prefijo_fuente(analiza(texto), "pdf")


_OCR_REF_L = re.compile(r"\b([RCLVI])l(?=\s*=)")
_OCR_KOHM = re.compile(r"\b([kKmM]?)0hm\b", re.IGNORECASE)
_OCR_OHM_SYM = re.compile(r"[ΩΩ]")


def _normaliza_ocr_circuitos(texto: str) -> str:
    """Corrige confusiones típicas de Tesseract (``Rl =`` -> ``R1 =``, ``k0hm`` -> ``kohm``) sin alterar ``RL =``."""
    limpio = texto.replace("\f", "\n").replace("−", "-").replace("–", "-").replace("—", "-")
    limpio = _OCR_REF_L.sub(r"\g<1>1", limpio)
    limpio = _OCR_KOHM.sub(r"\g<1>ohm", limpio)
    return _OCR_OHM_SYM.sub("ohm", limpio)


def analiza_imagen(contenido: bytes) -> Borrador:
    """OCR de una imagen de enunciado con `tesseract` (preprocesado con OpenCV si existe); sin él, se rehúsa.

    El OCR es heurístico: el borrador se confirma a mano igual que el texto (los conflictos
    y avisos de `analiza` siguen aplicando)."""
    if not isinstance(contenido, (bytes, bytearray)) or not contenido:
        raise EnunciadoInvalido("la imagen está vacía")
    ruta_tess = _busca_tesseract()
    if ruta_tess is None:
        raise EnunciadoInvalido(
            "OCR no disponible: tesseract no está en el PATH; instala tesseract o pega el "
            "enunciado como texto/tabla")
    try:
        texto = _vision.texto_documento(bytes(contenido))
    except Exception as exc:  # noqa: BLE001
        raise EnunciadoInvalido(str(exc)) from exc
    return con_prefijo_fuente(analiza(_normaliza_ocr_circuitos(texto)), "ocr")
