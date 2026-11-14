# SPDX-License-Identifier: MIT
"""CI-7 ola 43 (§8.9.3, «Exportación … MAT opcional»): un escritor mínimo de
ficheros **MAT de nivel 5** (el formato de MATLAB ≤ 7.2, que también leen GNU
Octave y ``scipy.io.loadmat``), sin dependencias (D11: nada de NumPy en ``src``).

Solo escribe lo que necesita la exportación de una gráfica:

* matrices reales ``double`` ``filas × columnas`` (``miDOUBLE``, por columnas);
* textos como matrices ``char`` ``1 × n`` en ``miUINT16`` con ``n`` unidades
  UTF-16 (como guarda MATLAB sus ``char``). Comprobado con GNU Octave 8.4 y con
  ``scipy.io.loadmat(…, uint16_codec="utf-16")``; con su códec por defecto,
  ``scipy`` decodifica mal µ, Ω o «—». Se probó también ``miUTF8``: ``scipy``
  cuenta caracteres y Octave bytes, así que corta el texto; por eso no se usa.
  No se ha probado en MATLAB.

Sin compresión, *little endian*. Los números se guardan en IEEE-754 doble: el
``Decimal`` de 50 cifras del laboratorio **pierde precisión** al pasar a MAT
(el CSV y el pgfplots conservan los datos exactos). Los nombres de variable se
sanean a identificadores válidos de MATLAB (letra inicial, ``[A-Za-z0-9_]``,
como mucho 63 caracteres) y sin repetir: :func:`nombre_variable`.
"""

from __future__ import annotations

import re
import struct

MI_INT8, MI_UINT16, MI_INT32, MI_UINT32, MI_DOUBLE, MI_MATRIX = 1, 4, 5, 6, 9, 14
MX_CHAR, MX_DOUBLE = 4, 6
LARGO_MAXIMO = 63


def _relleno(datos: bytes) -> bytes:
    return datos + b"\0" * (-len(datos) % 8)


def _elemento(tipo: int, datos: bytes) -> bytes:
    return struct.pack("<II", tipo, len(datos)) + _relleno(datos)


def nombre_variable(texto: str, usados: set) -> str:
    """Un identificador válido de MATLAB a partir de ``texto``, que no esté en
    ``usados`` (y se añade)."""
    base = re.sub(r"[^A-Za-z0-9_]", "_", str(texto)).strip("_") or "curva"
    if not base[0].isalpha():
        base = "c_" + base
    base = base[:LARGO_MAXIMO]
    nombre, k = base, 2
    while nombre.lower() in {u.lower() for u in usados}:
        sufijo = f"_{k}"
        nombre = base[:LARGO_MAXIMO - len(sufijo)] + sufijo
        k += 1
    usados.add(nombre)
    return nombre


def _matriz(nombre: str, clase: int, filas: int, columnas: int, datos: bytes,
            tipo_datos: int) -> bytes:
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,62}", nombre):
        raise ValueError(f"nombre de variable MAT no válido: {nombre!r}")
    cuerpo = (_elemento(MI_UINT32, struct.pack("<II", clase, 0))
              + _elemento(MI_INT32, struct.pack("<ii", filas, columnas))
              + _elemento(MI_INT8, nombre.encode("ascii"))
              + _elemento(tipo_datos, datos))
    return struct.pack("<II", MI_MATRIX, len(cuerpo)) + cuerpo


def matriz_double(nombre: str, filas) -> bytes:
    """``filas``: secuencia de filas de números (todas del mismo largo)."""
    filas = [tuple(float(v) for v in f) for f in filas]
    n_col = len(filas[0]) if filas else 0
    if any(len(f) != n_col for f in filas):
        raise ValueError("todas las filas tienen que tener el mismo número de columnas")
    por_columnas = [filas[i][j] for j in range(n_col) for i in range(len(filas))]
    datos = struct.pack(f"<{len(por_columnas)}d", *por_columnas)
    return _matriz(nombre, MX_DOUBLE, len(filas), n_col, datos, MI_DOUBLE)


def matriz_char(nombre: str, texto: str) -> bytes:
    """Un texto ``1 × n`` (``n`` unidades UTF-16) en ``miUINT16``; el texto
    vacío es ``0 × 0`` (MATLAB no distingue ``''`` de una matriz vacía)."""
    unidades = str(texto).encode("utf-16-le")
    n = len(unidades) // 2
    filas, cols = (1, n) if n else (0, 0)
    return _matriz(nombre, MX_CHAR, filas, cols, unidades, MI_UINT16)


def cabecera(descripcion: str = "MATLAB 5.0 MAT-file, generado por AcademicCore") -> bytes:
    texto = descripcion.encode("ascii", "replace")[:116].ljust(116, b" ")
    return texto + b"\0" * 8 + struct.pack("<H", 0x0100) + b"IM"


def fichero(variables) -> bytes:
    """``variables``: secuencia de elementos ya codificados (``matriz_*``)."""
    return cabecera() + b"".join(variables)


__all__ = ["cabecera", "fichero", "matriz_char", "matriz_double", "nombre_variable"]
