# SPDX-License-Identifier: MIT
"""Preguntas de Lógica digital con palabras. Lo esperado sale de Python (``int``, ``struct``, ``zlib``) o está hecho a mano; no son exámenes oficiales."""

from __future__ import annotations

import json
import struct
import zlib

import pytest

from academic_core.application import logic_calcs as L
from academic_core.application.statement_logic import digital


def _asked(text):
    found = list(digital(text))
    assert len(found) == 1, text
    kind, _bar, args = found[0].go.partition("|")
    return kind.removeprefix("tell:"), json.loads(args)


def _headline(text):
    kind, (tool, texts) = _asked(text)
    assert kind == "digital"
    return L.run(tool, json.loads(texts)).headline.replace(" ", "")


def _bits(n, wide):
    return format(n % (1 << wide), f"0{wide}b")


@pytest.mark.parametrize("text, expected", [
    ("Pasa 45 a binario", format(45, "b")), ("Convierte el número decimal 156 a hexadecimal", format(156, "X")), ("¿Cómo se escribe 200 en hexadecimal?", format(200, "X")),
    ("Pasa 0x3F a binario", format(0x3F, "b")), ("FF en decimal", str(0xFF)), ("¿Cuánto vale 1A3 hexadecimal en decimal?", str(0x1A3)), ("Pasa a octal el número 100", format(100, "o")),
    ("Quiero pasar 10110 de binario a hexadecimal", format(0b10110, "X")), ("Convierte 377 octal a binario", format(0o377, "b")), ("Convierte (2F)16 a binario", format(0x2F, "b")),
    ("¿Cuál es el equivalente decimal de 110101?", str(0b110101)), ("110011 en hexadecimal", format(0b110011, "X")), ("Pasa 0.625 a binario", "0,101"), ("Cambia 1010,11 de base 2 a base 10", "10,75"),
    ("Escribe -5 en complemento a dos con 8 bits", _bits(-5, 8)), ("-12 en complemento a 2 de seis bits", _bits(-12, 6)), ("Representa el -37 en signo y magnitud usando 8 bits", "1" + format(37, "07b")),
    ("¿Qué número es 11110110 en complemento a 2?", "−10"), ("¿Qué número representa 10110 en complemento a uno?", "−9"),
    ("Convierte 1101 a código Gray", _bits(0b1101 ^ 0b110, 4)), ("Pasa 1110 de Gray a binario", "1011"), ("Escribe 25 en BCD", "00100101"), ("Codifica 93 en exceso 3", "11000110"),
    ("¿Cuántos bits necesito para escribir el 300?", str((300).bit_length())), ("Distancia de Hamming entre 10110 y 11011", str((0b10110 ^ 0b11011).bit_count())),
    ("Bit de paridad impar de 1100101", "1"), ("¿Cuántos chips de 16K x 4 hacen falta para una memoria de 64K x 8?", "8chips"),
])
def test_the_calculator_answers(text, expected):
    assert _headline(text).replace(" ", "") == expected


@pytest.mark.parametrize("text, starts", [
    ("Representa 5.75 en IEEE 754", "0x" + struct.pack(">f", 5.75).hex().upper()), ("Convierte -0,1 a IEEE 754 de doble precisión", "0x" + struct.pack(">d", -0.1).hex().upper()),
    ("0xC1480000 en IEEE 754, ¿qué número es?", "−12,5"), ('CRC-32 de "hola"', f"0x{zlib.crc32(b'hola'):08X}"), ("Pasa a UTF-8 la palabra año", "año".encode().hex().upper()),
    ("¿Cuántos bits hacen falta para representar 1000 valores?", "10biestables"), ("¿Cuántos flip-flops necesita un contador que cuente hasta 100?", "7biestables"),
    ("¿Cuántas líneas de dirección tiene una memoria de 64 KB?", "16líneas"), ("Una memoria tiene 14 líneas de dirección y 8 de datos. ¿Qué capacidad tiene?", f"14líneasdedirección,{(1 << 14) * 8}bits"),
    ("Suma 1011 y 0110 en complemento a 2 con 4 bits", "0001"), ("Resta 5 - 9 en complemento a 2 con 4 bits", "1100"),
    ("Un flip-flop tiene tsetup 2 ns, tclk-q 3 ns y la lógica tarda 5 ns. ¿Frecuencia máxima?", "T_min=10ns,f_max=100MHz"), ("¿Qué frecuencia tiene un reloj de periodo 20 ns?", "f=50MHz"),
])
def test_the_answer_starts_like_this(text, starts):
    assert _headline(text).startswith(starts)


@pytest.mark.parametrize("text, kind, args", [
    ("Diseña un contador módulo 10", "counter", ["0..9", ""]), ("Haz un contador descendente módulo 8", "counter", ["7..0", ""]), ("Contador ascendente que cuente de 0 a 9", "counter", ["0..9", ""]),
    ("Quiero un circuito que detecte la secuencia 110", "detector", ["110", "1", "moore"]), ("Detecta 1001 con una máquina de Mealy sin solapamiento", "detector", ["1001", "", "mealy"]),
    ("Tabla de verdad de una puerta NAND de 3 entradas", "logic", ["NAND(A, B, C)"]),
])
def test_the_screen_it_opens(text, kind, args):
    assert _asked(text) == (kind, args)


@pytest.mark.parametrize("text", [
    "1010 en hexadecimal",                                  # ¿mil diez o diez?
    "Pasa 45 a decimal", "Pasa 9 de octal a binario", "-5 en complemento a dos", "200 en complemento a 2 con 8 bits", "Suma 3, 4 y 5 en complemento a 2 con 8 bits",
    "La paridad del poder adquisitivo de 2020", "Un contador de agua marca 10", "¿Cuántos bits tiene una memoria?", "Pasa 3 y 5 a binario", "El tren pasa a las 10 en punto", "Un coche pasa de 10 a 20 m/s en 5 s",
    "Diseña un contador módulo 10 que se pare en 7", "3 en raya", "Pasa 20 km a metros",
])
def test_what_is_not_clear_is_not_offered(text):
    assert list(digital(text)) == []
