# SPDX-License-Identifier: MIT
"""Lectura OCR local de tablas numéricas de laboratorio desde foto o captura (OpenCV + Tesseract).

Soporta tanto tablas con rejilla dibujada (``vision.celdas`` + ``vision.texto_de_celdas``)
como tablas sin bordes alineadas por columnas (``vision.texto_documento_con_confianza``).
Devuelve cabeceras, filas numéricas y texto CSV listo para ``Física › Datos medidos`` o
``Matemáticas › Regresión``. Falla cerrado si no hay al menos 2 filas numéricas.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from academic_core.infrastructure import vision as V

_NUM_RE = re.compile(r"^[+-]?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?$")


@dataclass(frozen=True)
class TablaOCR:
    cabeceras: tuple[str, ...]
    filas: tuple[tuple[str, ...], ...]
    csv_texto: str
    confianza_media: float
    estrategia: str
    avisos: tuple[str, ...]


def _limpia_celda_num(raw: str) -> str | None:
    s = raw.strip().replace(",", ".").replace("−", "-").replace("–", "-").replace("—", "-")
    s = re.sub(r"^O(?=\.)", "0", s)
    s = re.sub(r"^[lI](?=\d)", "1", s)
    s = re.sub(r"(\d)\s*[xX×·]\s*10\s*\^?\s*([+-]?\d+)$", r"\1e\2", s)
    return s if _NUM_RE.fullmatch(s) else None


def _parsear_filas(brutas: list[list[str]]) -> tuple[tuple[str, ...], tuple[tuple[str, ...], ...]]:
    cabeceras: tuple[str, ...] = ()
    filas_num: list[tuple[str, ...]] = []
    for row in brutas:
        limpias = [c.strip() for c in row if c.strip()]
        if len(limpias) < 2:
            continue
        nums = [_limpia_celda_num(c) for c in limpias]
        if all(n is not None for n in nums):
            filas_num.append(tuple(n for n in nums if n is not None))
        elif not filas_num and not cabeceras:
            cabeceras = tuple(limpias)
    if len(filas_num) < 2:
        raise ValueError("No se reconocieron al menos 2 filas numéricas válidas en la tabla.")
    n_cols = min(len(r) for r in filas_num)
    if n_cols < 2:
        raise ValueError("La tabla necesita al menos 2 columnas numéricas.")
    filas_norm = tuple(r[:n_cols] for r in filas_num)
    if cabeceras and len(cabeceras) >= n_cols:
        cabeceras = cabeceras[:n_cols]
    else:
        cabeceras = tuple(f"col{i}" for i in range(1, n_cols + 1))
    return cabeceras, filas_norm


def leer_tabla_imagen(datos: bytes) -> TablaOCR:
    """Lee una tabla de medidas desde una imagen PNG/JPG/BMP y devuelve el CSV listo para analizar."""
    if not isinstance(datos, (bytes, bytearray)) or not datos:
        raise ValueError("La imagen está vacía.")
    avisos: list[str] = ["Tabla reconocida automáticamente por OCR: revisa las cifras antes de ajustar."]

    # Intento 1: rejilla dibujada (celdas cerradas con OpenCV)
    try:
        gris = V.cargar(bytes(datos))
        rejilla = V.celdas(gris)
        if rejilla and len(rejilla) >= 2 and max(len(r) for r in rejilla) >= 2:
            celdas_txt = V.texto_de_celdas(gris, rejilla)
            brutas = [[c.texto if hasattr(c, "texto") else str(c or "") for c in fila] for fila in celdas_txt]
            cab, filas = _parsear_filas(brutas)
            csv_lines = [", ".join(cab), *( ", ".join(r) for r in filas)]
            return TablaOCR(cab, filas, "\n".join(csv_lines), 90.0, "rejilla", tuple(avisos))
    except Exception:  # noqa: BLE001 — caer a OCR de documento por líneas
        pass

    # Intento 2: tabla sin bordes o mixta mediante OCR multi-estrategia por líneas
    res = V.texto_documento_con_confianza(bytes(datos))
    brutas = []
    for ln in res.texto.splitlines():
        s = ln.strip()
        if not s:
            continue
        if "|" in s:
            partes = [p.strip() for p in s.split("|") if p.strip()]
        elif ";" in s:
            partes = [p.strip() for p in s.split(";") if p.strip()]
        elif "\t" in s:
            partes = [p.strip() for p in s.split("\t") if p.strip()]
        else:
            partes = re.split(r"\s{2,}|\s+", s)
        brutas.append(partes)
    cab, filas = _parsear_filas(brutas)
    if res.palabras_baja_confianza:
        avisos.append(f"Cifras con baja confianza: {', '.join(res.palabras_baja_confianza[:6])}")
    csv_lines = [", ".join(cab), *( ", ".join(r) for r in filas)]
    return TablaOCR(cab, filas, "\n".join(csv_lines), res.confianza_media, res.estrategia, tuple(avisos))


__all__ = ["TablaOCR", "leer_tabla_imagen"]
