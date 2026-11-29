"""DL-6: Gray, BCD, paridad, Hamming, distancia, CRC, checksum, códigos de línea y UTF-8.

Oráculos independientes: fórmulas cerradas (g = b ⊕ b>>1), aritmética entera, ``binascii``
de la biblioteca estándar para CRC-32 y CRC-CCITT, el códec UTF-8 de Python, y enumeración
completa de errores simples y dobles en Hamming y en la paridad por filas y columnas.
"""

from __future__ import annotations

import binascii
import itertools
import random

import pytest

from academic_core.domain.digital.calc import codigos as C
from academic_core.domain.digital.calc import lineas as L
from academic_core.errors import ValidationError


def test_gray_exhaustivo_hasta_10_bits():
    for n in range(1, 11):
        for u in range(1 << n):
            b = format(u, f"0{n}b")
            g = C.bin_a_gray(b)
            assert g.verificado and int(g.valor, 2) == u ^ (u >> 1)
            back = C.gray_a_bin(g.valor)
            assert back.verificado and back.valor == b
        assert C.lista_gray(n).verificado


def test_bcd_todos_los_codigos_y_suma_con_correccion():
    for d in range(10):
        for cod in C.CODIGOS_BCD:
            assert C.bcd(str(d), cod).verificado
    assert C.bcd("1995", "exceso3").valor == "0100 1100 1100 1000"
    assert len({C.bcd(str(d), "2de5").valor for d in range(10)}) == 10
    for d in range(10):                      # Aiken es autocomplementario: 9 − d = ~d
        a, b = C.bcd(str(d), "aiken").valor, C.bcd(str(9 - d), "aiken").valor
        assert all(x != y for x, y in zip(a, b))
    rng = random.Random(3)
    for _ in range(500):
        a, b = rng.randint(0, 99999), rng.randint(0, 99999)
        r = C.suma_bcd(str(a), str(b))
        assert r.verificado and r.datos["valor"] == a + b
    assert any("corrección +6" in p for p in C.suma_bcd("8", "5").pasos)
    with pytest.raises(ValidationError):
        C.bcd("-3")


def test_paridad_par_e_impar():
    for n in range(1, 9):
        for u in range(1 << n):
            b = format(u, f"0{n}b")
            for impar in (False, True):
                r = C.paridad(b, impar)
                assert r.verificado
                assert (b.count("1") + int(r.valor)) % 2 == int(impar)


def _bloque(datos, impar, esquina):
    obj = 1 if impar else 0
    filas = [f + str((f.count("1") + obj) % 2) for f in datos]
    m = len(datos[0])
    ult = "".join(str((sum(int(f[j]) for f in datos) + obj) % 2) for j in range(m))
    if esquina:
        ult += str((sum(f.count("1") for f in filas) + ult.count("1") + obj) % 2)
    return filas + [ult]


@pytest.mark.parametrize("impar, esquina", [(False, False), (True, True), (False, True)])
def test_paridad_2d_corrige_todo_error_simple_y_detecta_dobles(impar, esquina):
    rng = random.Random(11)
    for _ in range(40):
        datos = ["".join(rng.choice("01") for _ in range(3)) for _ in range(3)]
        bloque = _bloque(datos, impar, esquina)
        assert C.paridad_2d(bloque, impar).datos["estado"] == "sin errores"
        celdas = [(i, j) for i, f in enumerate(bloque) for j in range(len(f))]
        for i, j in celdas:                                  # todo error simple
            mal = [list(f) for f in bloque]
            mal[i][j] = "1" if mal[i][j] == "0" else "0"
            r = C.paridad_2d(["".join(f) for f in mal], impar)
            assert r.verificado and r.datos["corregido"] == bloque, (i, j)
        if esquina:                                          # con esquina: todo doble se detecta
            for (i, j), (k, l) in itertools.combinations(celdas, 2):
                mal = [list(f) for f in bloque]
                for a, b in ((i, j), (k, l)):
                    mal[a][b] = "1" if mal[a][b] == "0" else "0"
                r = C.paridad_2d(["".join(f) for f in mal], impar)
                assert r.datos["estado"] != "sin errores"


def test_distancia_y_capacidad_de_un_codigo():
    rng = random.Random(4)
    for _ in range(300):
        n = rng.randint(1, 12)
        a, b = (format(rng.getrandbits(n), f"0{n}b") for _ in range(2))
        assert int(C.distancia(a, b).valor) == sum(x != y for x, y in zip(a, b))
    r = C.codigo(["0000000", "1110000", "0001111", "1111111"])
    assert (r.datos["dmin"], r.datos["detecta"], r.datos["corrige"]) == (3, 2, 1)
    assert r.datos["ambiguas"] == [] and r.verificado
    with pytest.raises(ValidationError):
        C.codigo(["01", "011"])


@pytest.mark.parametrize("k", [1, 2, 4, 7, 11, 16])
def test_hamming_corrige_todo_error_simple(k):
    rng = random.Random(k)
    for _ in range(30):
        d = format(rng.getrandbits(k), f"0{k}b")
        for ext in (False, True):
            cod = C.hamming_codificar(d, ext)
            assert cod.verificado
            w = cod.valor
            for i in range(len(w)):
                mal = w[:i] + ("1" if w[i] == "0" else "0") + w[i + 1:]
                r = C.hamming_decodificar(mal, ext)
                assert r.verificado and r.datos["datos"] == d and "corregido" in r.datos["estado"]


@pytest.mark.parametrize("k", [4, 11])
def test_secded_detecta_todo_error_doble(k):
    rng = random.Random(k + 100)
    for _ in range(10):
        d = format(rng.getrandbits(k), f"0{k}b")
        w = C.hamming_codificar(d, True).valor
        for i, j in itertools.combinations(range(len(w)), 2):
            mal = list(w)
            for x in (i, j):
                mal[x] = "1" if mal[x] == "0" else "0"
            r = C.hamming_decodificar("".join(mal), True)
            assert "doble" in r.datos["estado"] or "más de un error" in r.datos["estado"]


def test_hamming_7_4_conocido():
    r = C.hamming_codificar("1011")
    assert r.valor == "0110011" and r.datos["n"] == 7


def test_crc_frente_a_binascii_y_catalogo():
    rng = random.Random(5)
    for _ in range(200):
        data = bytes(rng.getrandbits(8) for _ in range(rng.randint(0, 40)))
        r = C.crc(data.hex(), "hex", preset="CRC-32")
        assert r.verificado and r.datos["crc"] == binascii.crc32(data)
        r = C.crc(data.hex(), "hex", preset="CRC-16/CCITT-FALSE")
        assert r.verificado and r.datos["crc"] == binascii.crc_hqx(data, 0xFFFF)
    # valores «check» del catálogo de CRC (mensaje "123456789")
    esperado = {"CRC-32": 0xCBF43926, "CRC-16/CCITT-FALSE": 0x29B1, "CRC-16/ARC": 0xBB3D,
                "CRC-8": 0xF4}
    for nombre, chk in esperado.items():
        assert C.crc("123456789", "texto", preset=nombre).datos["crc"] == chk, nombre


def test_crc_en_bits_coincide_con_mathlab_y_la_trama_da_resto_cero():
    rng = random.Random(8)
    for _ in range(200):
        w = rng.randint(3, 12)
        poly = rng.getrandbits(w) | 1
        msg = format(rng.getrandbits(20), "020b")
        r = C.crc(msg, "bits", w, poly)
        assert r.verificado
        trama = msg + r.datos["bits"]
        assert C.crc(trama, "bits", w, poly).datos["crc"] == 0


def test_checksum_de_internet():
    r = C.checksum("4500 0073 0000 4000 4011 0000 C0A8 0001 C0A8 00C7")
    assert r.verificado and r.valor == "0xB861"


@pytest.mark.parametrize("codigo", L.CODIGOS_LINEA)
def test_codigos_de_linea_ida_y_vuelta(codigo):
    rng = random.Random(9)
    for _ in range(50):
        b = "".join(rng.choice("01") for _ in range(rng.randint(1, 24)))
        for conv in ("ieee", "thomas"):
            r = L.codificar_linea(b, codigo, conv)
            assert r.verificado
            niv = r.datos["niveles"]
            if codigo in ("manchester", "manchester_dif"):
                assert all(niv[i] != niv[i + 1] for i in range(0, len(niv), 2))
            if codigo == "ami":
                unos = [v for v in niv[::2] if v]
                assert all(unos[i] == -unos[i + 1] for i in range(len(unos) - 1))
    assert L.codificar_linea("10", "manchester").datos["niveles"] == [-1, 1, 1, -1]


def test_utf8_frente_al_codec_de_python():
    for s in ["A", "ñ", "€", "𝄞", "Hola, mundo", "日本語", "\x00\x7f߿ࠀ￿\U00010000"]:
        r = L.texto_a_bytes(s)
        assert r.verificado and bytes(r.datos["bytes"]) == s.encode("utf-8")
        assert L.bytes_a_texto(r.valor).valor == s
    for malo in ["80", "C0AF", "E080AF", "EDA080", "F4908080", "C3", "FF"]:
        with pytest.raises(ValidationError):
            L.bytes_a_texto(malo)
