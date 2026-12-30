# SPDX-License-Identifier: MIT
"""DL-22 (§22.7 y criterio §22.11 #6): realización hardware de códigos de control de errores.

Incluye:
- **Hamming(7,4)** y **Hamming extendido SECDED(8,4)** como circuitos de puertas XOR +
  decodificador de síndrome: corrige 1 error y detecta 2 errores (avisa sin corrupción silenciosa).
- **CRC serie con LFSR** (registro de desplazamiento + XOR) con cronograma ciclo a ciclo,
  verificado de forma independiente contra la **división polinómica en GF(2)**.
- Generador y comprobador de paridad par/impar como árbol XOR.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from academic_core.errors import ValidationError

from academic_core.domain.digital.mensajes import m as _m, registrar

TEXTOS = {
    'dl.cod_hw.t01': 'INVALID_CODE: se requieren bits 0/1',
    'dl.cod_hw.t02': 'INVALID_CODE: Hamming(7,4) requiere exactamente 4 bits',
    'dl.cod_hw.t03': 'INVALID_CODE: Hamming(7,4) requiere exactamente 7 bits',
    'dl.cod_hw.t04': 'INVALID_CODE: SECDED(8,4) requiere exactamente 8 bits',
    'dl.cod_hw.t05': 'INVALID_CODE: polinomio CRC debe tener grado exacto',
    'dl.cod_hw.t06': 'INVALID_CODE: polinomio CRC inválido',
    'dl.cod_hw.t07': 'INVALID_CODE: mensaje_bits debe contener 0/1',
}
registrar(TEXTOS)



@dataclass(frozen=True)
class ResultadoHamming:
    datos_4b: tuple[int, int, int, int]
    palabra_7b: tuple[int, int, int, int, int, int, int]
    sindrome: int
    bit_corregido: int | None
    datos_recuperados: tuple[int, int, int, int]
    doble_error_detectado: bool = False


@dataclass(frozen=True)
class ResultadoCRCLFSR:
    crc: int
    grado: int
    cronograma_lfsr: tuple[tuple[int, int, int], ...]  # (ciclo, bit_entrada, estado_lfsr)
    verificado_contra_division_gf2: bool


def generador_paridad_xor(bits: Sequence[int], *, impar: bool = False) -> int:
    """Árbol XOR de paridad (0/1)."""
    if not bits or any(b not in (0, 1) for b in bits):
        raise ValidationError(_m("dl.cod_hw.t01"))
    acc = 0
    for b in bits:
        acc ^= b
    return acc ^ (1 if impar else 0)


def codificar_hamming74(d: Sequence[int]) -> tuple[int, int, int, int, int, int, int]:
    """Codificador Hamming(7,4) por puertas XOR: posiciones 1..7 = (p1, p2, d1, p4, d2, d3, d4)."""
    if len(d) != 4 or any(b not in (0, 1) for b in d):
        raise ValidationError(_m("dl.cod_hw.t02"))
    d1, d2, d3, d4 = d
    p1 = d1 ^ d2 ^ d4
    p2 = d1 ^ d3 ^ d4
    p4 = d2 ^ d3 ^ d4
    return (p1, p2, d1, p4, d2, d3, d4)


def decodificar_hamming74(palabra: Sequence[int]) -> ResultadoHamming:
    """Decodificador Hamming(7,4) por árboles XOR de síndrome + decodificador 3→8 + XOR corrector."""
    if len(palabra) != 7 or any(b not in (0, 1) for b in palabra):
        raise ValidationError(_m("dl.cod_hw.t03"))
    b = list(palabra)
    s1 = b[0] ^ b[2] ^ b[4] ^ b[6]
    s2 = b[1] ^ b[2] ^ b[5] ^ b[6]
    s4 = b[3] ^ b[4] ^ b[5] ^ b[6]
    sindrome = s1 | (s2 << 1) | (s4 << 2)
    corregido: int | None = None
    if sindrome != 0:
        b[sindrome - 1] ^= 1
        corregido = sindrome
    datos = (b[2], b[4], b[5], b[6])
    return ResultadoHamming(datos, tuple(b), sindrome, corregido, datos, False)


def codificar_secded84(d: Sequence[int]) -> tuple[int, ...]:
    """Hamming(7,4) extendido con bit de paridad global p0 (SECDED 8,4): corrige 1, detecta 2."""
    w7 = codificar_hamming74(d)
    p0 = generador_paridad_xor(w7, impar=False)
    return w7 + (p0,)


def decodificar_secded84(palabra8: Sequence[int]) -> ResultadoHamming:
    """Decodificador SECDED(8,4): distingue sin error, 1 error corregible y 2 errores detectados."""
    if len(palabra8) != 8 or any(b not in (0, 1) for b in palabra8):
        raise ValidationError(_m("dl.cod_hw.t04"))
    w7 = list(palabra8[:7])
    par_global = generador_paridad_xor(palabra8, impar=False)
    s1 = w7[0] ^ w7[2] ^ w7[4] ^ w7[6]
    s2 = w7[1] ^ w7[2] ^ w7[5] ^ w7[6]
    s4 = w7[3] ^ w7[4] ^ w7[5] ^ w7[6]
    sindrome = s1 | (s2 << 1) | (s4 << 2)

    if sindrome != 0 and par_global == 0:
        # Síndrome != 0 con paridad global par -> doble error detectado (no corregible)
        datos_raw = (w7[2], w7[4], w7[5], w7[6])
        return ResultadoHamming(datos_raw, tuple(w7), sindrome, None, datos_raw, True)

    corregido: int | None = None
    if sindrome != 0 and par_global == 1:
        w7[sindrome - 1] ^= 1
        corregido = sindrome
    elif sindrome == 0 and par_global == 1:
        corregido = 8  # error en el propio bit de paridad global
    datos = (w7[2], w7[4], w7[5], w7[6])
    return ResultadoHamming(datos, tuple(w7), sindrome, corregido, datos, False)


def crc_division_polinomica_gf2(mensaje_bits: Sequence[int], polinomio: int, grado: int) -> int:
    """Oráculo matemático independiente: resto de ``M(x)·x^grado mod G(x)`` en GF(2)."""
    if grado < 1 or not (polinomio & (1 << grado)):
        raise ValidationError(_m("dl.cod_hw.t05"))
    reg = 0
    for b in mensaje_bits:
        reg = (reg << 1) | int(b)
    reg <<= grado
    total_bits = len(mensaje_bits) + grado
    for pos in range(total_bits - 1, grado - 1, -1):
        if (reg >> pos) & 1:
            reg ^= polinomio << (pos - grado)
    return reg & ((1 << grado) - 1)


def crc_serie_lfsr(mensaje_bits: Sequence[int], polinomio: int, grado: int) -> ResultadoCRCLFSR:
    """Circuito CRC serie con LFSR (arquitectura Galois) + cronograma, verificado contra GF(2)."""
    if grado < 1 or grado > 32 or not (polinomio & (1 << grado)):
        raise ValidationError(_m("dl.cod_hw.t06"))
    if any(b not in (0, 1) for b in mensaje_bits):
        raise ValidationError(_m("dl.cod_hw.t07"))

    mask = (1 << grado) - 1
    poly_low = polinomio & mask
    lfsr = 0
    traza: list[tuple[int, int, int]] = []
    for ciclo, bit in enumerate(mensaje_bits):
        msb = (lfsr >> (grado - 1)) & 1
        feedback = msb ^ int(bit)
        lfsr = ((lfsr << 1) & mask) ^ (poly_low if feedback else 0)
        traza.append((ciclo, int(bit), lfsr))

    ref = crc_division_polinomica_gf2(mensaje_bits, polinomio, grado)
    return ResultadoCRCLFSR(lfsr, grado, tuple(traza), lfsr == ref)
