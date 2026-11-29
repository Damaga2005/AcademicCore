"""DL-6: IEEE 754 exacto frente a la máquina.

Oráculos independientes (solo en las pruebas; el motor no usa ``float``): ``struct`` (single y
double del hardware, redondeo al par), ``numpy.float16`` (half) y ``numpy.float32``, y la
aritmética ``float`` de Python (double). Half se decodifica entero (los 65 536 patrones).
"""

from __future__ import annotations

import math
import random
import struct
from fractions import Fraction

import pytest

from academic_core.domain.digital.calc import ieee754 as I

np = pytest.importorskip("numpy")


def _f2pat(x: float, fmt: str) -> int:
    if fmt == "single":
        return struct.unpack(">I", struct.pack(">f", x))[0]
    if fmt == "double":
        return struct.unpack(">Q", struct.pack(">d", x))[0]
    if fmt == "half":
        return int(np.array([x], dtype=np.float16).view(np.uint16)[0])
    raise AssertionError


def _pat2f(p: int, fmt: str) -> float:
    if fmt == "single":
        return struct.unpack(">f", struct.pack(">I", p))[0]
    if fmt == "double":
        return struct.unpack(">d", struct.pack(">Q", p))[0]
    if fmt == "half":
        return float(np.array([p], dtype=np.uint16).view(np.float16)[0])
    if fmt == "bfloat16":
        return struct.unpack(">f", struct.pack(">I", p << 16))[0]
    raise AssertionError


def test_half_todos_los_patrones_se_decodifican_como_numpy():
    f = I.formato("half")
    for p in range(1 << 16):
        c = I.clase(p, f)
        x = _pat2f(p, "half")
        if c in ("qnan", "snan"):
            assert math.isnan(x)
        elif c in ("+inf", "-inf"):
            assert math.isinf(x) and (x > 0) == (c == "+inf")
        else:
            assert I.valor_exacto(p, f) == Fraction(x)
            assert math.copysign(1, x) == (-1 if p >> 15 else 1)


def test_bfloat16_todos_los_patrones_y_muestras_de_single_y_double():
    f = I.formato("bfloat16")
    for p in range(1 << 16):
        x = _pat2f(p, "bfloat16")
        v = I.valor_exacto(p, f)
        if v is not None:
            assert v == Fraction(x)
    rng = random.Random(1)
    for fmt in ("single", "double"):
        F = I.formato(fmt)
        for _ in range(3000):
            p = rng.getrandbits(F.total)
            x = _pat2f(p, fmt)
            v = I.valor_exacto(p, F)
            if v is None:
                assert math.isinf(x) or math.isnan(x)
            else:
                assert v == Fraction(x)


def _decimales(rng, n):
    out = ["0.1", "0.2", "0.3", "1e-40", "1e-45", "1.4e-45", "7e-46", "3.4028235e38",
           "3.40282357e38", "65504", "65520", "6.1e-5", "5.96e-8", "2.98e-8", "1e-310",
           "123456789", "0.5", "1.5", "2.5", "-2.5", "16777217", "9007199254740993"]
    for _ in range(n):
        m = rng.randint(1, 10 ** rng.randint(1, 17))
        e = rng.randint(-330, 310)
        out.append(f"{'-' if rng.random() < 0.5 else ''}{m}e{e}")
    return out


@pytest.mark.parametrize("fmt", ["half", "single", "double"])
def test_codificar_rne_como_el_hardware(fmt):
    rng = random.Random(2)
    for t in _decimales(rng, 1500):
        r = I.codificar(t, fmt)
        assert r.verificado, t
        # oráculo: float(t) es el double RNE del decimal exacto; para half/single hay que
        # partir del decimal exacto, no del double (doble redondeo): se usa Decimal → Fraction
        if fmt == "double":
            assert r.datos["patron"] == _f2pat(float(t), "double"), t
        else:
            x = Fraction(__import__("decimal").Decimal(t))
            try:
                d = float(x)                           # double más cercano
            except OverflowError:
                continue
            if Fraction(d) == x:                       # sin doble redondeo posible
                assert r.datos["patron"] == _f2pat(d, fmt), t


@pytest.mark.parametrize("modo", I.MODOS)
def test_todos_los_modos_cumplen_su_propiedad_y_rodean_al_exacto(modo):
    rng = random.Random(3)
    for fmt in ("half", "bfloat16", "single"):
        for t in _decimales(rng, 300):
            r = I.codificar(t, fmt, modo)
            assert r.verificado, (t, fmt, modo)
            v, q = r.datos["valor"], r.datos["redondeado"]
            if q is None:
                continue
            if modo == "rtz":
                assert abs(q) <= abs(v)
            elif modo == "rup":
                assert q >= v
            elif modo == "rdn":
                assert q <= v
    # empates: rne al par, rna lejos del cero
    assert I.codificar("2049", "half", "rne").datos["redondeado"] == 2048
    assert I.codificar("2049", "half", "rna").datos["redondeado"] == 2050
    assert I.codificar("2051", "half", "rne").datos["redondeado"] == 2052


def test_operaciones_double_como_python_y_single_como_numpy():
    rng = random.Random(4)
    for _ in range(2500):
        a, b = (struct.unpack(">d", struct.pack(">Q", rng.getrandbits(64)))[0] for _ in range(2))
        if math.isnan(a) or math.isnan(b):
            continue
        for op, fn in (("+", lambda x, y: x + y), ("-", lambda x, y: x - y),
                       ("*", lambda x, y: x * y), ("/", lambda x, y: x / y if y else None)):
            ref = fn(a, b)
            if ref is None:
                continue
            r = I.operacion(f"0x{_f2pat(a, 'double'):016X}", f"0x{_f2pat(b, 'double'):016X}", op,
                            "double")
            assert r.verificado
            if math.isnan(ref):
                assert I.clase(r.datos["patron"], I.formato("double")) == "qnan"
            else:
                assert r.datos["patron"] == _f2pat(ref, "double"), (a, b, op)
    for _ in range(2500):
        a, b = (np.float32(struct.unpack(">f", struct.pack(">I", rng.getrandbits(32)))[0])
                for _ in range(2))
        if np.isnan(a) or np.isnan(b):
            continue
        with np.errstate(all="ignore"):
            for op, ref in (("+", a + b), ("*", a * b), ("-", a - b)):
                r = I.operacion(f"0x{_f2pat(float(a), 'single'):08X}",
                                f"0x{_f2pat(float(b), 'single'):08X}", op, "single")
                if np.isnan(ref):
                    assert "nan" in I.clase(r.datos["patron"], I.formato("single"))
                else:
                    assert r.datos["patron"] == _f2pat(float(ref), "single"), (a, b, op)


def test_casos_especiales_y_banderas():
    r = I.operacion("inf", "-inf", "+", "single")
    assert r.datos["banderas"]["invalida"] and "NaN" in r.valor or "nan" in r.valor
    assert I.operacion("1", "0", "/", "single").datos["banderas"]["div_cero"]
    assert I.operacion("0", "inf", "*", "single").datos["banderas"]["invalida"]
    assert I.operacion("1", "-1", "+", "single", "rdn").datos["bits"][0] == "1"   # −0 en rdn
    assert I.operacion("1", "-1", "+", "single", "rne").datos["bits"][0] == "0"
    assert I.codificar("1e39", "single").datos["banderas"]["overflow"]
    assert I.codificar("1e39", "single", "rtz").valor.startswith("0x7F7FFFFF")
    assert I.codificar("1e-46", "single").datos["banderas"]["underflow"]
    d = I.decodificar("0x00000001", "single")
    assert d.datos["clase"] == "subnormal" and d.verificado
    assert I.decodificar("0x7FC00000", "single").datos["clase"] == "qnan"
    assert I.decodificar("0x7F800001", "single").datos["clase"] == "snan"
    assert I.decimal_exacto(I.valor_exacto(0x3DCCCCCD, I.formato("single"))) == "0.100000001490116119384765625"
