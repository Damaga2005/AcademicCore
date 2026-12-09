"""DL-6: bases, enteros con signo, C2 con banderas, multiplicación y división.

Oráculos independientes: aritmética entera y ``Fraction`` de Python, ``int(x, base)`` y
``format``; enumeración completa de todos los patrones en anchuras pequeñas (alcance finito).
"""

from __future__ import annotations

import random
from fractions import Fraction

import pytest

from academic_core.domain.digital.calc import bases as B
from academic_core.domain.digital.calc import enteros as E
from academic_core.domain.digital.calc import multiplicacion as M
from academic_core.errors import ValidationError

# -- bases ------------------------------------------------------------------------------------

@pytest.mark.parametrize("texto, b1, b2, esperado", [
    ("37", 10, 16, "25"), ("-32768", 10, 16, "-8000"), ("DEADBEEF", 16, 2,
     "11011110101011011011111011101111"), ("0.1", 10, 2, "0.0(0011)"), ("0.625", 10, 2, "0.101"),
    ("0.1", 2, 10, "0.5"), ("10.(3)", 10, 3, "101.1"), ("Z", 36, 10, "35"), ("0", 10, 7, "0"),
    ("1/3", 10, 3, None),
])
def test_conversiones_conocidas(texto, b1, b2, esperado):
    if texto == "1/3":
        with pytest.raises(ValidationError):
            B.convertir(texto, b1, b2)
        return
    r = B.convertir(texto, b1, b2)
    assert r.valor == esperado and r.verificado


def test_conversion_aleatoria_frente_a_fraction_y_format():
    rng = random.Random(6)
    for _ in range(400):
        b1, b2 = rng.randint(2, 36), rng.randint(2, 36)
        v = Fraction(rng.randint(-10**6, 10**6), rng.choice([1, 2, 4, 8, 3, 5, 7, 10, 12, 1000]))
        # escribir v en b1 con el propio conversor desde base 10 y volver
        if _dec(v) is None:
            continue
        r1 = B.convertir(_dec(v), 10, b1, 200)
        assert B.leer(r1.valor, b1) == v or r1.datos["truncado"]
        r2 = B.convertir(r1.valor, b1, b2, 200)
        assert r2.verificado
        if not r1.datos["truncado"] and not r2.datos["truncado"]:
            assert B.leer(r2.valor, b2) == v
        if v.denominator == 1:
            assert int(r2.valor, b2) == v if b2 <= 36 else True


def _dec(v: Fraction) -> str | None:
    """Decimal exacto de v si su denominador solo tiene 2 y 5; si no, None."""
    d = v.denominator
    for p in (2, 5):
        while d % p == 0:
            d //= p
    if d != 1:
        return None
    from decimal import Decimal, localcontext
    with localcontext() as ctx:            # sin tocar la precisión global (contaminaba E0.1)
        ctx.prec = 80
        return format(Decimal(v.numerator) / Decimal(v.denominator), "f")


def test_conversion_truncada_lo_dice_y_acota_el_error():
    r = B.convertir("0.1", 10, 3, 8)
    assert r.datos["periodo"] or r.datos["truncado"]
    r = B.convertir("0.(09)", 10, 2, 5)                 # 1/11: periodo binario de 10 cifras
    assert r.datos["truncado"] and r.avisos and r.verificado
    assert abs(B.leer(r.valor, 2) - Fraction(1, 11)) < Fraction(1, 2 ** 5)
    assert B.convertir("0.(142857)", 10, 2, 5).valor == "0.(001)"   # 1/7: periodo 3


@pytest.mark.parametrize("bad", [("12", 2, 10), ("1G", 16, 2), ("", 10, 2), ("1", 1, 10),
                                 ("1", 10, 37), ("1(2)", 10, 2), ("0.1(2", 10, 2)])
def test_conversion_rechaza(bad):
    with pytest.raises(ValidationError):
        B.convertir(*bad)


def test_aritmetica_en_base_frente_a_enteros():
    rng = random.Random(7)
    for _ in range(600):
        base = rng.randint(2, 36)
        a, b = rng.randint(-5000, 5000), rng.randint(-5000, 5000)
        ta, tb = B.convertir(str(a), 10, base).valor, B.convertir(str(b), 10, base).valor
        for op, fn in (("+", lambda x, y: x + y), ("-", lambda x, y: x - y),
                       ("*", lambda x, y: x * y)):
            r = B.aritmetica(ta, tb, op, base)
            assert r.verificado and B.leer(r.valor, base) == fn(a, b), (a, b, op, base)
        if b:
            r = B.aritmetica(ta, tb, "/", base)
            q = abs(a) // abs(b) * (1 if (a >= 0) == (b >= 0) else -1)
            assert r.verificado and r.datos["cociente"] == q and r.datos["resto"] == a - q * b


def test_suma_con_acarreos_visibles():
    r = B.aritmetica("1011", "0110", "+", 2)
    assert r.valor == "10001"
    assert any("acarreo 1" in p for p in r.pasos) and "acarreo final 1" in r.pasos


# -- enteros ----------------------------------------------------------------------------------

@pytest.mark.parametrize("n", [2, 3, 4, 5, 6, 8])
def test_todas_las_representaciones_exhaustivas(n):
    for rep in E.REPRESENTACIONES:
        lo, hi = E.rango(n, rep)
        vistos = set()
        for v in range(lo, hi + 1):
            r = E.codificar(v, n, rep)
            assert r.verificado
            b = r.datos["bits"]
            assert len(b) == n and E.decodificar_valor(b, rep) == v
            vistos.add(b)
        assert len(vistos) == hi - lo + 1               # inyectiva
        for v in (lo - 1, hi + 1):
            with pytest.raises(ValidationError):
                E.codificar(v, n, rep)
        for u in range(1 << n):                         # todo patrón se decodifica
            assert E.decodificar(format(u, f"0{n}b"), rep).verificado


def test_c2_como_modulo_2n_y_ceros_negativos():
    for n in range(2, 9):
        for v in range(-(1 << (n - 1)), 1 << (n - 1)):
            assert int(E.codificar(v, n, "c2").datos["bits"], 2) == v % (1 << n)
    assert E.decodificar("111", "c1").avisos and E.decodificar("100", "sm").avisos
    assert E.rango(8, "exceso") == (-128, 127) and E.rango(8, "exceso", 127) == (-127, 128)


@pytest.mark.parametrize("n", [2, 3, 4, 5, 6])
def test_suma_y_resta_c2_exhaustivas_con_banderas(n):
    lo, hi = -(1 << (n - 1)), (1 << (n - 1)) - 1
    for a in range(lo, hi + 1):
        for b in range(lo, hi + 1):
            for restar in (False, True):
                r = E.suma_c2(str(a), str(b), n, restar)
                exacto = a - b if restar else a + b
                d = r.datos
                assert r.verificado
                assert d["exacto"] == exacto and d["V"] == int(not lo <= exacto <= hi)
                assert d["valor"] == ((exacto - lo) % (1 << n)) + lo
                assert d["N"] == int(d["valor"] < 0) and d["Z"] == int(d["valor"] == 0)
                ua, ub = a % (1 << n), b % (1 << n)
                c_ref = (ua + ub) >> n if not restar else int(ua >= ub)
                assert d["C"] == c_ref


def test_extension_y_bits_necesarios():
    for n in range(2, 7):
        for u in range(1 << n):
            b = format(u, f"0{n}b")
            for rep in ("c2", "c1", "sm", "sin_signo"):
                assert E.extender(b, n + 3, rep).verificado
    for v in range(-300, 300):
        r = E.bits_necesarios(v)
        n = int(r.valor)
        assert -(1 << (n - 1)) <= v < (1 << (n - 1)) and not (n > 1 and -(1 << (n - 2)) <= v < (1 << (n - 2)))
        if v >= 0:
            assert int(E.bits_necesarios(v, False).valor) == max(1, v.bit_length())


# -- multiplicación y división -----------------------------------------------------------------

@pytest.mark.parametrize("n", [2, 3, 4, 5, 6])
def test_booth_y_suma_desplazamiento_exhaustivos(n):
    lo, hi = -(1 << (n - 1)), (1 << (n - 1)) - 1
    for a in range(lo, hi + 1):
        for b in range(lo, hi + 1):
            for radix in (2, 4):
                r = M.booth(str(a), str(b), n, radix)
                assert r.verificado and r.datos["producto"] == a * b, (a, b, radix)
    for a in range(1 << n):
        for b in range(1 << n):
            assert M.suma_desplazamiento(a, b, n).datos["producto"] == a * b


@pytest.mark.parametrize("n", [2, 3, 4, 5, 6])
def test_divisiones_exhaustivas(n):
    for a in range(1 << n):
        for b in range(1, 1 << n):
            for rest in (True, False):
                r = M.division(a, b, n, rest)
                assert r.verificado and (r.datos["cociente"], r.datos["resto"]) == divmod(a, b)
    with pytest.raises(ValidationError):
        M.division(3, 0, 4)


def test_signo_magnitud_de_un_bit_es_error_de_validacion():
    """Regresión (DL-13 corte 19): con un solo bit no hay magnitud que leer y el cálculo
    acababa en un ``ValueError`` de Python; ahora es un error de la calculadora."""
    for b in ("0", "1"):
        with pytest.raises(ValidationError, match="al menos 2 bits"):
            E.decodificar(b, "sm")


@pytest.mark.parametrize("a, b, op", [("", "1", "+"), ("1", "", "-"), ("1", "1", ""),
                                      ("1", "1", "+-")])
def test_aritmetica_con_operando_u_operacion_vacios(a, b, op):
    """Regresión (DL-13 corte 19): ``"" in "+-"`` es verdadero en Python; un operando vacío
    acababa en ``IndexError`` y una operación vacía o «+-» se tomaba por suma o resta."""
    with pytest.raises(ValidationError):
        B.aritmetica(a, b, op, 2)
