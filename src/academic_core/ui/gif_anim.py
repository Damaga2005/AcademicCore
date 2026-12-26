# SPDX-License-Identifier: MIT
"""Ola 51 (§6.12): un codificador GIF89a animado, en Python puro y sin dependencias.

Qt lee GIF pero no los escribe, y Pillow no es dependencia del proyecto. Para la
exportación «GIF de la animación» del paso a paso basta un codificador pequeño:

- **Paleta.** Si los fotogramas usan 256 colores o menos, la paleta es exacta
  (sin pérdida). Si usan más (el dibujo con antialias), se cuantiza a una
  paleta fija: el cubo 6×6×6 (216 colores) más 40 grises. Cada canal va al
  nivel más cercano, sin tramado.
- **Compresión.** LZW de longitud variable (2..12 bits) con código de borrado
  al llenarse la tabla, como pide la especificación GIF89a.
- **Animación.** Bloque NETSCAPE2.0 (bucle) y un control gráfico por fotograma
  con su duración, en centésimas de segundo (lo que admite el formato).

No hay fotogramas intermedios ni optimización entre fotogramas: cada fotograma
es la imagen completa. El oráculo de las pruebas es otro decodificador (Pillow),
que debe devolver exactamente los índices de color que aquí se codifican.
"""

from __future__ import annotations

import struct
from collections.abc import Sequence

#: niveles del cubo de color 6×6×6 (los de la «paleta web»)
_NIVELES = (0, 51, 102, 153, 204, 255)
#: los 40 grises que completan la paleta fija hasta 256 entradas
_GRISES = tuple(round(i * 255 / 41) for i in range(1, 41))


def paleta_fija() -> list[tuple[int, int, int]]:
    """La paleta de respaldo: cubo 6×6×6 más 40 grises (256 colores)."""
    cubo = [(r, g, b) for r in _NIVELES for g in _NIVELES for b in _NIVELES]
    return cubo + [(v, v, v) for v in _GRISES]


def _nivel(v: int) -> int:
    return min(range(6), key=lambda i: abs(_NIVELES[i] - v))


_TABLA_NIVEL = bytes(_nivel(v) for v in range(256))


def _indice_fijo(r: int, g: int, b: int) -> int:
    """Índice de la paleta fija más cercano (el cubo o, si es gris, el gris)."""
    i = _TABLA_NIVEL[r] * 36 + _TABLA_NIVEL[g] * 6 + _TABLA_NIVEL[b]
    if r == g == b:
        cr = _NIVELES[_TABLA_NIVEL[r]]
        k = min(range(40), key=lambda j: abs(_GRISES[j] - r))
        if abs(_GRISES[k] - r) < abs(cr - r):
            return 216 + k
    return i


def cuantiza(fotogramas: Sequence[Sequence[tuple[int, int, int]]]
             ) -> tuple[list[tuple[int, int, int]], list[bytes], bool]:
    """``(paleta, índices por fotograma, exacta)`` para unos fotogramas RGB.

    Cada fotograma es la lista de sus píxeles ``(r, g, b)`` por filas.
    """
    colores: dict = {}
    for f in fotogramas:
        for px in f:
            if px not in colores:
                colores[px] = len(colores)
                if len(colores) > 256:
                    break
        if len(colores) > 256:
            break
    if len(colores) <= 256:
        paleta = list(colores)
        return paleta, [bytes(colores[px] for px in f) for f in fotogramas], True
    paleta = paleta_fija()
    cache: dict = {}
    out = []
    for f in fotogramas:
        idx = bytearray(len(f))
        for k, px in enumerate(f):
            v = cache.get(px)
            if v is None:
                v = cache[px] = _indice_fijo(*px)
            idx[k] = v
        out.append(bytes(idx))
    return paleta, out, False


def _lzw(indices: bytes, min_bits: int) -> bytes:
    """Compresión LZW de GIF: códigos de longitud variable, LSB primero."""
    borrar = 1 << min_bits
    fin = borrar + 1
    salida = bytearray()
    acumulado = 0
    nbits = 0
    ancho = min_bits + 1

    def emite(codigo: int) -> None:
        nonlocal acumulado, nbits
        acumulado |= codigo << nbits
        nbits += ancho
        while nbits >= 8:
            salida.append(acumulado & 0xFF)
            acumulado >>= 8
            nbits -= 8

    tabla: dict = {}                    # (código del prefijo, byte) -> código
    siguiente = fin + 1
    emite(borrar)
    if not indices:
        emite(fin)
        if nbits:
            salida.append(acumulado & 0xFF)
        return bytes(salida)
    actual = indices[0]
    for b in indices[1:]:
        cod = tabla.get((actual, b))
        if cod is not None:
            actual = cod
            continue
        emite(actual)
        if siguiente < 4096:
            tabla[(actual, b)] = siguiente
            siguiente += 1
            # el decodificador ensancha cuando su próximo código llega a 2^ancho
            if siguiente > (1 << ancho) and ancho < 12:
                ancho += 1
        else:
            emite(borrar)
            tabla = {}
            siguiente = fin + 1
            ancho = min_bits + 1
        actual = b
    emite(actual)
    emite(fin)
    if nbits:
        salida.append(acumulado & 0xFF)
    return bytes(salida)


def _subbloques(datos: bytes) -> bytes:
    out = bytearray()
    for i in range(0, len(datos), 255):
        trozo = datos[i:i + 255]
        out.append(len(trozo))
        out += trozo
    out.append(0)
    return bytes(out)


def codifica(ancho: int, alto: int, paleta: Sequence[tuple[int, int, int]],
             fotogramas: Sequence[bytes], duraciones_ms: Sequence[int],
             bucle: int = 0, zonas: Sequence[tuple[int, int, int, int]] | None = None) -> bytes:
    """Un GIF89a animado con los fotogramas ya indexados en ``paleta``.

    Con ``zonas`` (x, y, ancho, alto por fotograma), cada uno trae solo ese trozo y lo
    demás se queda como estaba en el anterior; el primero ha de ser entero.

    ``duraciones_ms`` se redondea a centésimas (mínimo 2 cs: los navegadores
    tratan 0 y 1 cs como «lo más rápido posible»). ``bucle = 0`` repite sin fin.
    """
    if ancho <= 0 or alto <= 0 or ancho > 0xFFFF or alto > 0xFFFF:
        raise ValueError("tamaño fuera del rango de GIF (1..65535)")
    if not fotogramas:
        raise ValueError("un GIF necesita al menos un fotograma")
    if len(duraciones_ms) != len(fotogramas):
        raise ValueError("una duración por fotograma")
    if not 1 <= len(paleta) <= 256:
        raise ValueError("la paleta tiene de 1 a 256 colores")
    zonas = zonas or [(0, 0, ancho, alto)] * len(fotogramas)
    if len(zonas) != len(fotogramas) or zonas[0] != (0, 0, ancho, alto) or any(x < 0 or y < 0 or w < 1 or h < 1 or x + w > ancho or y + h > alto for x, y, w, h in zonas):
        raise ValueError("una zona por fotograma, dentro de la imagen, y la primera entera")
    for f, (_x, _y, w, h) in zip(fotogramas, zonas):
        if len(f) != w * h:
            raise ValueError("cada fotograma tiene ancho·alto índices")
        if f and max(f) >= len(paleta):
            raise ValueError("índice de color fuera de la paleta")
    bits = max(1, (len(paleta) - 1).bit_length())
    tam = 1 << bits
    tabla = bytearray()
    for r, g, b in paleta:
        tabla += bytes((r, g, b))
    tabla += bytes(3 * (tam - len(paleta)))
    min_bits = max(2, bits)

    out = bytearray(b"GIF89a")
    out += struct.pack("<HHBBB", ancho, alto, 0x80 | 0x70 | (bits - 1), 0, 0)
    out += tabla
    out += b"\x21\xFF\x0BNETSCAPE2.0\x03\x01" + struct.pack("<H", bucle) + b"\x00"
    for f, ms, zona in zip(fotogramas, duraciones_ms, zonas):
        cs = max(2, round(int(ms) / 10))
        out += b"\x21\xF9\x04\x04" + struct.pack("<H", min(cs, 0xFFFF)) + b"\x00\x00"
        out += b"\x2C" + struct.pack("<HHHHB", *zona, 0)
        out.append(min_bits)
        out += _subbloques(_lzw(f, min_bits))
    out += b"\x3B"
    return bytes(out)


__all__ = ["paleta_fija", "cuantiza", "codifica"]
