# SPDX-License-Identifier: MIT
"""DL-6, tercera vuelta: división mod 2, relleno de bits, formato mínimo de coma fija,
retardo de contaminación y propiedades de los formatos IEEE.

Cada función nueva se contrasta con un oráculo escrito aquí, distinto del camino del motor
(aritmética entera de Python, enumeración exhaustiva o `numpy`), y con sus entradas inválidas.
"""

from __future__ import annotations

import functools
import itertools
import random
from fractions import Fraction

import numpy as np
import pytest

from academic_core.domain.digital.calc import codigos as C
from academic_core.domain.digital.calc import ieee754 as I
from academic_core.domain.digital.calc import lineas as L
from academic_core.domain.digital.calc import varias as V
from academic_core.errors import ValidationError

# -- división de polinomios mod 2 ----------------------------------------------------------------


def _resto_entero(a: int, g: int) -> int:
    """Oráculo: resto de a entre g en GF(2)[x] con enteros (sin listas de bits)."""
    while a and a.bit_length() >= g.bit_length():
        a ^= g << (a.bit_length() - g.bit_length())
    return a


def test_division_mod2_frente_a_aritmetica_entera_y_al_crc():
    rnd = random.Random(71)
    for _ in range(600):
        gw = rnd.randrange(1, 12)
        g = (1 << gw) | rnd.getrandbits(gw)
        n = rnd.randrange(gw + 1, 40)
        a = rnd.getrandbits(n) | (1 << (n - 1))
        r = C.division_mod2(format(a, "b"), format(g, "b"))
        assert r.verificado is True
        assert int(r.datos["resto"], 2) == _resto_entero(a, g)
        assert len(r.datos["resto"]) == gw
        assert r.datos["multiplo"] is (_resto_entero(a, g) == 0)
    # el CRC (LFSR) es el resto del mensaje con w ceros añadidos
    for _ in range(300):
        w = rnd.randrange(1, 16)
        poly = rnd.getrandbits(w) | 1
        msg = "".join(rnd.choice("01") for _ in range(rnd.randrange(1, 40)))
        crc = C.crc(msg, width=w, poly=poly)
        d = C.division_mod2(msg + "0" * w, "1" + format(poly, f"0{w}b"))
        assert crc.datos["bits"] == d.datos["resto"]
        # y la trama transmitida es múltiplo del generador
        assert C.division_mod2(crc.datos["trama"], "1" + format(poly, f"0{w}b")).datos["multiplo"]


def test_division_mod2_entradas_invalidas_y_ceros_a_la_izquierda():
    assert C.division_mod2("1100", "0011").datos == C.division_mod2("1100", "11").datos
    for a, g in (("1010", "0"), ("1010", "000"), ("10", "1011"), ("1x1", "11"), ("", "11")):
        with pytest.raises(ValidationError):
            C.division_mod2(a, g)


# -- relleno de bits -----------------------------------------------------------------------------


def test_relleno_exhaustivo_hasta_10_bits():
    for k in range(1, 5):
        for n in range(1, 11):
            for t in itertools.product("01", repeat=n):
                bits = "".join(t)
                r = L.codificar_linea(bits, "nrz_i", relleno=k)
                b, ins = r.datos["bits_linea"], r.datos["rellenos"]
                assert r.verificado is True
                assert [x for i, x in enumerate(b) if i not in ins] == [int(c) for c in bits]
                assert all(b[i] == 1 and b[i - k:i] == [0] * k for i in ins)
                assert "0" * (k + 1) not in "".join(map(str, b))
    # sin relleno nada cambia, y el relleno vale para todos los códigos
    for codigo in L.CODIGOS_LINEA:
        r = L.codificar_linea("1000000001", codigo, relleno=3)
        assert r.verificado is True and r.datos["rellenos"] == [4, 8]
        assert L.codificar_linea("1000000001", codigo).datos["rellenos"] == []


@pytest.mark.parametrize("malo", [0, -1, 65, True, 2.5, "3"])
def test_relleno_invalido(malo):
    with pytest.raises(ValidationError):
        L.codificar_linea("0000", "nrz_i", relleno=malo)


# -- formato mínimo de coma fija -------------------------------------------------------------------


def _minimo_por_fuerza(lo, hi, r, con_signo):
    for n in range(1, 64):
        for p in range(n + 1):
            e = n - p
            q = Fraction(1, 1 << p)
            if q > r or (con_signo and e < 1):
                continue
            if con_signo:
                ok = -(1 << (e - 1)) <= lo and (1 << (e - 1)) - q >= hi
            else:
                ok = (1 << e) - q >= hi
            if ok:
                return n
    raise AssertionError("sin formato")


def test_formato_minimo_frente_a_la_busqueda_exhaustiva():
    rnd = random.Random(72)
    for _ in range(400):
        con_signo = rnd.random() < 0.7
        a = Fraction(rnd.randrange(-5000, 5000), rnd.choice([1, 4, 100, 1000]))
        b = Fraction(rnd.randrange(-5000, 5000), rnd.choice([1, 8, 100]))
        lo, hi = min(a, b), max(a, b)
        if not con_signo:
            lo, hi = abs(lo), abs(hi)
            lo, hi = min(lo, hi), max(lo, hi)
        r = Fraction(rnd.randrange(1, 1000), rnd.choice([10, 1000, 100000]))
        res = V.formato_minimo(lo, hi, r, con_signo)
        assert res.verificado is True
        assert res.datos["n"] == _minimo_por_fuerza(lo, hi, r, con_signo)
        # el formato devuelto representa los extremos con el LSB pedido
        assert res.datos["lsb"] <= r


def test_formato_minimo_fronteras_e_invalidos():
    # 127.99… cabe en 8 bits enteros con signo; 128 ya no
    assert V.formato_minimo(-128, Fraction(255, 2), Fraction(1, 2)).datos["n"] == 9
    assert V.formato_minimo(-128, 128, Fraction(1, 2)).datos["n"] == 10
    assert V.formato_minimo(0, 1, 1, con_signo=False).datos["n"] == 1
    for args in ((1, 0, "0.1"), (0, 1, "0"), (0, 1, "-1")):
        with pytest.raises(ValidationError):
            V.formato_minimo(*args)
    with pytest.raises(ValidationError):
        V.formato_minimo(-1, 1, "0.5", con_signo=False)


def test_coma_fija_da_el_rango():
    d = V.coma_fija("0", 2, 9).datos
    assert d["rango"] == (Fraction(-4), Fraction(2047, 512)) and d["lsb"] == Fraction(1, 512)
    d = V.coma_fija("0", 3, 2, con_signo=False).datos
    assert d["rango"] == (Fraction(0), Fraction(31, 4))


# -- retardo de contaminación ----------------------------------------------------------------------


def _circuito_aleatorio(rnd, n_in=3, n_g=8):
    els = {f"i{k}": {"type": "INPUT", "n": 0} for k in range(n_in)}
    wires = []
    fuentes = list(els)
    for k in range(n_g):
        t = rnd.choice(["AND", "OR", "NAND", "NOR", "XOR", "NOT"])
        n = 1 if t == "NOT" else 2
        g = f"g{k}"
        els[g] = {"type": t, "n": n}
        for p in range(n):
            wires.append((rnd.choice(fuentes), g, p))
        fuentes.append(g)
    salidas = rnd.sample([f"g{k}" for k in range(n_g)], 2)
    for j, s in enumerate(salidas):
        els[f"o{j}"] = {"type": "OUTPUT", "n": 1}
        wires.append((s, f"o{j}", 0))
    return els, wires


def _caminos(els, wires):
    """Oráculo: lista explícita de todos los caminos entrada → salida."""
    src = {}
    for s, d, _p in wires:
        src.setdefault(d, []).append(s)
    out = []

    def atras(g, cam):
        if els[g]["type"] == "INPUT":
            out.append(cam)
            return
        for s in src.get(g, []):
            atras(s, cam + [s])
    for o in (g for g, e in els.items() if e["type"] == "OUTPUT"):
        atras(o, [o])
    return out


def _suma(els, cam, tabla):
    return sum(tabla[els[g]["type"]] for g in cam if els[g]["type"] not in ("INPUT", "OUTPUT"))


def test_contaminacion_frente_a_todos_los_caminos():
    rnd = random.Random(73)
    for _ in range(300):
        els, wires = _circuito_aleatorio(rnd)
        tp = {t: rnd.randrange(2, 9) for t in ("AND", "OR", "NAND", "NOR", "XOR", "NOT")}
        tc = {t: rnd.randrange(1, tp[t] + 1) for t in tp}
        r = V.retardo(els, wires, tp, tc, t_estable=5)
        caminos = _caminos(els, wires)

        assert r.verificado is True
        assert r.datos["total"] == max(_suma(els, c, tp) for c in caminos)
        assert r.datos["t_cd"] == min(_suma(els, c, tc) for c in caminos)
        assert r.datos["periodo_entradas"] == r.datos["total"] - r.datos["t_cd"] + 5


def test_contaminacion_subida_y_faltas():
    els = {"a": {"type": "INPUT", "n": 0}, "n": {"type": "NOT", "n": 1},
           "g": {"type": "NAND", "n": 2}, "o": {"type": "OUTPUT", "n": 1}}
    wires = [("a", "n", 0), ("n", "g", 0), ("a", "g", 1), ("g", "o", 0)]
    r = V.retardo(els, wires, {"NOT": 1, "NAND": 2}, {"NOT": 1, "NAND": 1}, {"NAND": "1.2"})
    assert (r.datos["total"], r.datos["t_cd"]) == (3, 1)
    assert r.datos["subida"] == {"o": Fraction(6, 5)}
    assert "periodo_entradas" not in r.datos
    with pytest.raises(ValidationError):
        V.retardo(els, wires, {"NOT": 1, "NAND": 2}, {"NOT": 1})     # falta t_cd de NAND


# -- propiedades de los formatos IEEE --------------------------------------------------------------


def test_minimo_normal_y_significando_frente_a_numpy():
    for nombre, tipo in (("half", np.float16), ("single", np.float32), ("double", np.float64)):
        f = I.formato(nombre)
        info = np.finfo(tipo)
        assert f.minimo_normal == Fraction(float(info.tiny))
        assert f.maximo == Fraction(float(info.max))
        assert f.maximo == f.significando_max * Fraction(2) ** f.emax
    f = I.formato("e3m4")
    assert f.minimo_normal == Fraction(1, 4) and f.significando_max == Fraction(31, 16)


# -- cuarta vuelta: aritmética en coma fija, UTF-8 con saltos, rango dinámico ---------------------

import math


def _cadena(rnd, con_signo):
    e = rnd.randrange(1, 5)
    f = rnd.randrange(0, 6)
    b = "".join(rnd.choice("01") for _ in range(e + f))
    return b[:e] + ("." + b[e:] if f else ""), e, f


def _valor(t, con_signo):
    ent, _, fr = t.partition(".")
    u = int(ent + fr, 2)
    if con_signo and (ent + fr)[0] == "1":
        u -= 1 << len(ent + fr)
    return Fraction(u, 1 << len(fr))


def test_fx_operacion_frente_a_fraction():
    rnd = random.Random(74)
    for _ in range(2000):
        con_signo = rnd.random() < 0.7
        (a, _ea, fa), (b, _eb, fb) = _cadena(rnd, con_signo), _cadena(rnd, con_signo)
        va, vb = _valor(a, con_signo), _valor(b, con_signo)
        op = rnd.choice("+-*/")
        if op == "/" and vb == 0:
            with pytest.raises(ValidationError):
                V.fx_operacion(a, b, op, con_signo, 3)
            continue
        if not con_signo and op == "-" and va < vb:
            with pytest.raises(ValidationError):
                V.fx_operacion(a, b, op, con_signo)
            continue
        x = rnd.randrange(0, 7)
        r = V.fx_operacion(a, b, op, con_signo, x if op == "/" else None)
        d = r.datos
        assert r.verificado is True
        if op == "+":
            assert d["valor"] == va + vb and d["fraccionarios"] == max(fa, fb)
        elif op == "-":
            assert d["valor"] == va - vb and d["fraccionarios"] == max(fa, fb)
        elif op == "*":
            assert d["valor"] == va * vb and d["fraccionarios"] == fa + fb
        else:
            q = va / vb
            assert d["fraccionarios"] == x
            assert abs(q - d["valor"]) < Fraction(1, 1 << x) and abs(d["valor"]) <= abs(q)
        # el patrón devuelto se lee como el valor y no le sobra ningún bit entero
        assert _valor(d["bits"], con_signo) == d["valor"]
        ent = d["bits"].partition(".")[0]
        if len(ent) > 1:
            menos = d["bits"][1:]
            assert _valor(menos, con_signo) != d["valor"]


@pytest.mark.parametrize("a,b,op,x", [("1.2", "1", "+", None), ("", "1", "+", None), ("1..0", "1", "+", None),
                                      (".1", "1", "+", None), ("1", "1", "%", None), ("1", "1", "/", None)])
def test_fx_operacion_invalida(a, b, op, x):
    with pytest.raises(ValidationError):
        V.fx_operacion(a, b, op, True, x)


def test_utf8_saltar_frente_al_codec_con_ignore():
    rnd = random.Random(75)
    trozos = [b"A", "é".encode(), "€".encode(), "😀".encode(), b"\x80", b"\xbf", b"\xc3", b"\xe2\x82",
              b"\xf0\x9f", b"\xff", b"\xc0\xaf", b"\xed\xa0\x80"]
    for _ in range(2000):
        data = b"".join(rnd.choice(trozos) for _ in range(rnd.randrange(1, 8)))
        r = L.bytes_a_texto(data.hex(), "saltar")
        assert r.verificado is True
        assert r.valor == data.decode("utf-8", errors="ignore")
        if not r.datos["saltados"]:
            assert r.valor == data.decode("utf-8")
    with pytest.raises(ValidationError):
        L.bytes_a_texto("C3", "parar")
    with pytest.raises(ValidationError):
        L.bytes_a_texto("41", "otro")


def test_rango_dinamico_db():
    for m in range(10):
        for n in range(10):
            if m + n == 0:
                continue
            d = V.coma_fija("0", m, n).datos
            assert abs(float(d["rango_dinamico_db"]) - 20 * math.log10(2 ** (m + n))) < 1e-4
            u = V.coma_fija("0", m, n, con_signo=False).datos
            assert abs(float(u["rango_dinamico_db"]) - 20 * math.log10(2 ** (m + n) - 1)) < 1e-4 \
                if 2 ** (m + n) > 1 else u["rango_dinamico_db"] is None


def test_linealidad_de_un_codigo_frente_al_subespacio_generado():
    """Oráculo: un código generado por una matriz (todas las combinaciones ⊕ de sus filas,
    con enteros) es lineal; quitarle una palabra no nula lo deja de ser; y en conjuntos al azar
    la respuesta coincide con la definición (cierre para ⊕ comprobado aquí con enteros)."""
    rnd = random.Random(31)
    for _ in range(300):
        n, k = rnd.randrange(3, 9), rnd.randrange(1, 4)
        filas = [rnd.randrange(1, 2 ** n) for _ in range(k)]
        span = sorted({0} | {
            functools.reduce(lambda x, y: x ^ y, comb, 0)
            for r in range(1, k + 1) for comb in itertools.combinations(filas, r)})
        if len(span) < 4:
            continue
        palabras = [format(v, f"0{n}b") for v in span]
        r = C.codigo(palabras)
        assert r.verificado is True and r.datos["lineal"] is True
        assert r.datos["testigo_no_lineal"] is None
        quitada = palabras[:]
        quitada.remove(format(rnd.choice([v for v in span if v]), f"0{n}b"))
        q = C.codigo(quitada)
        assert q.datos["lineal"] is False
        a, b = q.datos["testigo_no_lineal"]
        assert format(int(a, 2) ^ int(b, 2), f"0{n}b") not in quitada
    for _ in range(300):
        n = rnd.randrange(2, 7)
        palabras = sorted({format(rnd.randrange(2 ** n), f"0{n}b") for _ in range(rnd.randrange(2, 9))})
        if len(palabras) < 2:
            continue
        ints = {int(p, 2) for p in palabras}
        cerrado = all((x ^ y) in ints for x in ints for y in ints)
        assert C.codigo(palabras).datos["lineal"] is cerrado
