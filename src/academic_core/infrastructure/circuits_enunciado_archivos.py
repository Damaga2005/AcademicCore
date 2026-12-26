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


def analiza_pdf(contenido: bytes) -> Borrador:
    """Lee la capa de texto de un PDF (pypdf) y analiza el enunciado resultante.

    Sin pypdf (extra «pdf») o sin capa de texto (PDF escaneado) se rehúsa declarando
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
        raise EnunciadoInvalido(
            "el PDF no tiene capa de texto (parece escaneado): hace falta OCR (tesseract) "
            "sobre las páginas, no disponible en el asistente")
    return con_prefijo_fuente(analiza(texto), "pdf")


_OCR_REF_L = re.compile(r"\b([RCLVI])l(?=\s*=)")
_OCR_KOHM = re.compile(r"\b([kKmM]?)0hm\b", re.IGNORECASE)


def _normaliza_ocr_circuitos(texto: str) -> str:
    """Corrige confusiones típicas de Tesseract (``Rl =`` -> ``R1 =``, ``k0hm`` -> ``kohm``) sin alterar ``RL =``."""
    limpio = texto.replace("\f", "\n")
    limpio = _OCR_REF_L.sub(r"\g<1>1", limpio)
    return _OCR_KOHM.sub(r"\g<1>ohm", limpio)


def analiza_imagen(contenido: bytes) -> Borrador:
    """OCR de una imagen de enunciado con `tesseract` si está en el PATH; sin él, se rehúsa.

    El OCR es heurístico: el borrador se confirma a mano igual que el texto (los conflictos
    y avisos de `analiza` siguen aplicando)."""
    if not isinstance(contenido, (bytes, bytearray)) or not contenido:
        raise EnunciadoInvalido("la imagen está vacía")
    ruta_tess = _busca_tesseract()
    if ruta_tess is None:
        raise EnunciadoInvalido(
            "OCR no disponible: tesseract no está en el PATH; instala tesseract o pega el "
            "enunciado como texto/tabla")
    cabecera = bytes(contenido)
    if cabecera.startswith(b"\x89PNG"):
        sufijo = ".png"
    elif cabecera.startswith(b"\xff\xd8"):
        sufijo = ".jpg"
    elif cabecera[:4] == b"GIF8":
        sufijo = ".gif"
    elif cabecera[:2] == b"BM":
        sufijo = ".bmp"
    elif cabecera[:4] in (b"II*\x00", b"MM\x00*"):
        sufijo = ".tiff"
    else:
        sufijo = ".png"
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(suffix=sufijo, delete=False) as fh:
            fh.write(bytes(contenido))
            tmp = fh.name
        r = None
        for lang in ("spa+eng", "eng", None):
            cmd = [ruta_tess, tmp, "stdout"] + (["-l", lang] if lang else [])
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=120, check=False)
            if r.returncode == 0 and r.stdout.strip():
                break
        if r is None or r.returncode != 0:
            detalle = (r.stderr.strip()[:200] if r is not None else "")
            raise EnunciadoInvalido(f"tesseract falló: {detalle}")
    except subprocess.TimeoutExpired:
        raise EnunciadoInvalido("tesseract tardó más de 120 s") from None
    finally:
        if tmp is not None:
            try:
                os.unlink(tmp)
            except OSError:
                pass
    return con_prefijo_fuente(analiza(_normaliza_ocr_circuitos(r.stdout)), "ocr")
