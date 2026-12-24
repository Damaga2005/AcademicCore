# SPDX-License-Identifier: MIT
"""UART, SPI e I²C: tramas escritas a mano bit a bit, el otro codificador del motor, y muchas al azar. No hay problemas oficiales."""

from __future__ import annotations

import random
from decimal import Decimal as D

import pytest

from academic_core.domain.digital import dsp_hw
from academic_core.domain.digital import lineas_serie as S

SEG = D(10**9)


def linea(bits: str, paso=D(100), cola: int = 3) -> S.Linea:
    """Un carácter por paso; espacios fuera."""
    bits = bits.replace(" ", "")
    return S.Linea(tuple((paso * k, b) for k, b in enumerate(bits)), paso * (len(bits) + cola))


def valores(r: S.Lectura) -> list:
    return [t.valor for t in r.datos]


# -- UART
def test_uart_a_mano():
    # «A» = 0x41 = 0100 0001: arranque, 1000 0010 (el de menos peso primero), parada
    r = S.uart(linea("111 0 10000010 1 11"), SEG, SEG / 100)
    assert valores(r) == [0x41] and not r.fallos and not r.avisos
    assert [(t.tipo, t.desde, t.hasta) for t in r.trozos] == [("arranque", 300, 400), ("dato", 400, 1200), ("parada", 1200, 1300)]
    par = S.uart(linea("111 0 10000010 0 1 11"), SEG, SEG / 100, 8, "par")    # dos unos: la paridad par es 0
    assert valores(par) == [0x41] and not par.fallos
    impar = S.uart(linea("111 0 10000010 0 1 11"), SEG, SEG / 100, 8, "impar")
    assert valores(impar) == [0x41] and [t.tipo for t in impar.trozos if not t.bien] == ["paridad"]


def test_uart_invertida():
    r = S.uart(linea("000 1 01111101 0 00"), SEG, SEG / 100, invertida=True)
    assert valores(r) == [0x41] and not r.avisos


@pytest.mark.parametrize("paridad", S.PARIDADES)
def test_uart_contra_el_otro_codificador(paridad):
    for dato in range(256):
        for paradas in (1, 2):
            t = dsp_hw.codificar_trama_uart(dato, paridad=paridad, bits_stop=paradas)
            r = S.uart(linea("11" + "".join(map(str, t.bits)) + "1"), SEG, SEG / 100, 8, paridad, paradas)
            assert valores(r) == [dato] and not r.fallos


def test_uart_con_el_reloj_torcido():
    """Con un 4 % de error el último bit aún cae en su sitio; con un 7 %, ya no."""
    bits, datos = D(100), [0x55, 0xA3, 0x00, 0xFF]
    onda = S.onda_uart(datos, bits)
    assert valores(S.uart(onda, SEG, SEG / bits * D("1.04"))) == datos
    r = S.uart(onda, SEG, SEG / bits * D("1.07"))
    assert valores(r) != datos or r.fallos


def test_uart_al_azar_y_estimada():
    rng = random.Random(4)
    for _ in range(150):
        baud, bits = rng.choice(S.HABITUALES), rng.choice((7, 8, 9))
        paridad, paradas = rng.choice(S.PARIDADES), rng.choice((1, 2))
        datos = [rng.randrange(1 << bits) for _ in range(12)]
        onda = S.onda_uart(datos, SEG / baud, bits, paridad, paradas, rng.randrange(4))
        assert valores(S.uart(onda, SEG, D(baud), bits, paridad, paradas)) == datos
        r = S.uart(onda, SEG, None, bits, paridad, paradas)
        assert valores(r) == datos and r.estimado and abs(SEG / r.bit - baud) < 1


def test_uart_lo_que_no_es_un_dato():
    corte = S.uart(linea("111" + "0" * 14 + "11 0 10000010 1 1"), SEG, SEG / 100)
    assert ("corte", (D(300),)) in corte.avisos and valores(corte)[-1] == 0x41
    assert not next(t for t in corte.trozos if t.tipo == "parada").bien
    sin = S.uart(linea("111 0 10000010 0 11111"), SEG, SEG / 100)
    assert [a for a, _d in sin.avisos] == ["parada"] and sin.fallos == 1
    pico = S.Linea(((D(0), "1"), (D(300), "0"), (D(320), "1")), D(2000))
    assert [a for a, _d in S.uart(pico, SEG, SEG / 100).avisos] == ["pico"]
    assert [a for a, _d in S.uart(linea("111 0 1000", cola=0), SEG, SEG / 100).avisos] == ["cortada"]
    assert S.uart(linea("0011 0 10000010 1 1"), SEG, SEG / 100).avisos[0][0] == "empieza_baja"
    assert valores(S.uart(linea("111 0 10X00010 1 1"), SEG, SEG / 100)) == [None]
    assert S.uart(S.Linea(((D(0), "1"),), D(100)), SEG).avisos == (("sin_cambios", ()),)
    for malo in ({"bits": 4}, {"paridad": "rara"}, {"paradas": 3}, {"baudios": D(0)}):
        with pytest.raises(ValueError):
            S.uart(corte and linea("10"), SEG, **malo)


# -- SPI
def _spi(clk: str, mosi: str, cs: str, modo: int, **mas) -> S.Lectura:
    return S.spi(linea(clk, cola=1), {"mosi": linea(mosi, cola=1)}, linea(cs, cola=1) if cs else None, modo, **mas)


@pytest.mark.parametrize("modo,clk,mosi", [
    # 1010 con cuatro bits; dos caracteres por bit. Fase 0: el dato está antes del primer flanco. Fase 1: cambia en el primero.
    (0, "0 01010101 00", "0 11001100 00"), (1, "0 10101010 00", "0 11001100 00"),
    (2, "1 10101010 11", "0 11001100 00"), (3, "1 01010101 11", "0 11001100 00")])
def test_spi_a_mano(modo, clk, mosi):
    r = _spi(clk, mosi, "00000000001", modo, bits=4)
    assert valores(r) == [0b1010], modo
    assert "reposo" not in [a for a, _d in r.avisos]
    assert valores(_spi(clk, mosi, "00000000001", modo, bits=4, alto_primero=False)) == [0b0101]


def test_spi_al_azar():
    rng = random.Random(5)
    for _ in range(120):
        modo, bits, alto = rng.randrange(4), rng.choice((4, 8, 12, 16, 32)), rng.random() < 0.5
        datos = {k: [rng.randrange(1 << bits) for _ in range(5)] for k in ("MOSI", "MISO")}
        w = S.onda_spi(datos, D(80), modo, bits, alto)
        for cs in (w["CS"], None):
            r = S.spi(w["CLK"], {k: w[k] for k in datos}, cs, modo, bits, alto)
            assert {k: [t.valor for t in r.datos if t.linea == k] for k in datos} == datos and not r.avisos


def test_spi_avisos():
    w = S.onda_spi({"MOSI": [0x9F, 3]}, D(100), 0)
    avisos = lambda *a, **k: [x for x, _d in S.spi(w["CLK"], {"MOSI": w["MOSI"]}, *a, **k).avisos]  # noqa: E731
    assert avisos(w["CS"], 2) == ["reposo", "justo"]        # el reloj descansa a 0 y el modo 2 pide 1; además lee donde el dato cambia
    assert "justo" in avisos(w["CS"], 1)                    # se lee en el flanco en que cambia
    assert avisos(w["CS"], 0, 12) == ["sobran"]
    assert avisos(S.Linea(((D(0), "1"),), w["CLK"].fin), 0) == ["sin_seleccion"]


# -- I²C
def _i2c(texto: str) -> tuple[S.Linea, S.Linea]:
    """«S 1 0 … P», cada símbolo dibujado como en la norma: SDA solo cambia con SCL a 0, salvo en S y P."""
    scl, sda = "11", "11"
    for c in texto.replace(" ", ""):
        a, b = {"S": ("110", "100"), "R": ("0110", "1100"), "P": ("0111", "0011")}.get(c, ("0110", c * 4))
        scl, sda = scl + a, sda + b
    return linea(scl), linea(sda)


def test_i2c_a_mano():
    # escribir 0x5A en la dirección 0x50: 1010000 0, contesta; 01011010, contesta
    r = S.i2c(*_i2c("S 1010000 0 0 01011010 0 P"))
    assert [(t.tipo, t.valor) for t in r.trozos] == [("inicio", None), ("direccion", 0x50), ("ack", None), ("dato", 0x5A), ("ack", None), ("final", None)] and not r.avisos
    # inicio repetido y lectura; el último dato, sin respuesta de quien lee
    r = S.i2c(*_i2c("S 1010000 0 0 00000001 0 R 1010000 1 0 11111111 0 00000000 1 P"))
    assert [t.tipo for t in r.trozos] == ["inicio", "direccion", "ack", "dato", "ack", "repetido", "direccion", "ack", "dato", "ack", "dato", "nack", "final"]
    assert valores(r) == [1, 255, 0] and [t.lee for t in r.trozos if t.tipo == "direccion"] == [False, True] and not r.fallos


def test_i2c_de_diez_bits_y_nadie_contesta():
    r = S.i2c(*_i2c("S 11110 10 0 0 00110011 0 00001111 0 P"))
    assert [t.valor for t in r.trozos if t.tipo == "direccion"][-1] == 0b10_00110011 and valores(r) == [0x0F]
    r = S.i2c(*_i2c("S 0100111 0 1 P"))
    assert [t.tipo for t in r.trozos] == ["inicio", "direccion", "nack", "final"] and r.fallos == 1


def test_i2c_a_medias():
    scl, sda = _i2c("S 1010000 0 0 0101 P")
    assert ("a_medias" in [a for a, _d in S.i2c(scl, sda).avisos]) and valores(S.i2c(scl, sda)) == []
    assert [a for a, _d in S.i2c(*_i2c("S 1010000 0 0")).avisos] == ["sin_final"]
    assert [a for a, _d in S.i2c(linea("1111"), linea("1111")).avisos] == ["sin_inicio"]


def test_i2c_al_azar():
    rng = random.Random(6)
    for _ in range(100):
        mensajes = [(rng.randrange(8, 0x78), rng.random() < 0.5, [rng.randrange(256) for _ in range(rng.randrange(1, 5))]) for _ in range(rng.randrange(1, 4))]
        w = S.onda_i2c(mensajes, D(1000))
        r = S.i2c(w["SCL"], w["SDA"])
        assert [(t.valor, t.lee) for t in r.trozos if t.tipo == "direccion"] == [(d, le) for d, le, _o in mensajes]
        assert valores(r) == [o for _d, _l, os in mensajes for o in os] and not r.avisos and not r.fallos
