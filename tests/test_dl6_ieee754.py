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
from academic_core.errors import ValidationError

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


# -- cierre de lo no demostrado: NaN, pequeñez, formatos eXmY ------------------------------------

import operator
import platform

_MAQ = platform.machine().lower()
X86 = _MAQ in ("x86_64", "amd64", "i686", "i386")
ARM = _MAQ in ("arm64", "aarch64")
#: convenio declarado de cada FPU: (nan_prioridad, nan_defecto, pequenez). x86 SSE: el primer
#: NaN, «real indefinite» negativo, pequeñez tras redondear. AArch64 (FPCR.DN = 0): el NaN
#: señalizador primero, NaN por defecto positivo, pequeñez antes de redondear. Si la máquina no
#: hace lo declarado, la prueba falla (es la máquina la que decide, no el motor).
PERFIL = (("primero", "-", "despues") if X86 else ("senalizador", "+", "antes") if ARM else None)
con_fpu = pytest.mark.skipif(PERFIL is None,
                              reason=f"sin convenio declarado para la FPU «{_MAQ}»")
_OPS = {"+": operator.add, "-": operator.sub, "*": operator.mul, "/": operator.truediv}


def _orden_de_cpython(o: str) -> bool:
    """¿Pone el binario de CPython el operando izquierdo como primer operando de la FPU?

    Con dos NaN la FPU devuelve uno según su posición (x86: el registro destino), y en las
    operaciones conmutativas (+, *) esa posición la decide el **compilador** de CPython, no
    la FPU: la build de Ubuntu 24.04 de Python 3.12 la pone al revés que otras (encontrado
    al ejecutar ``digital.yml`` en un contenedor). Sonda: dos NaN **silenciosos** de carga
    distinta; con dos silenciosos, x86 y AArch64 devuelven los dos el primer operando, así
    que la sonda no depende de la prioridad señalizador/silencioso que se prueba."""
    qa, qb = 0x7FF8000000000AAA, 0x7FF8000000000BBB
    r = _f2pat(_OPS[o](_pat2f(qa, "double"), _pat2f(qb, "double")), "double")
    assert r in (qa, qb), hex(r)
    return r == qa


_EN_ORDEN = {o: _orden_de_cpython(o) for o in _OPS}
assert _EN_ORDEN["-"] and _EN_ORDEN["/"]          # no conmutativas: el orden es el escrito


def test_patrones_especiales_se_aceptan_tal_cual_y_sin_sello_falso():
    # antes: KeyError con un NaN señalizador
    for p, c in ((0x7F800001, "snan"), (0xFFC00123, "qnan"), (0xFF800000, "-inf"), (0x80000000, "-0")):
        r = I.codificar(f"0x{p:08X}", "single")
        assert r.datos["patron"] == p and I.clase(p, I.formato("single")) == c
        assert r.verificado is (None if c != "-0" else True), (c, r.sello)
    d = I.decodificar("0x7FA00005", "single")
    assert d.datos["clase"] == "snan" and d.datos["carga"] == 0x200005 and d.verificado is None
    assert I.decodificar("0x80000000").verificado is True        # −0: se recodifica
    assert I.codificar("-nan", "single").datos["patron"] == 0xFFC00000


@con_fpu
def test_propagacion_de_nan_en_double_como_la_maquina():
    rnd = random.Random(61)
    n = 0
    for _ in range(3000):
        def pat():
            if rnd.random() < 0.45:      # NaN con carga aleatoria (silencioso o señalizador)
                return (rnd.getrandbits(1) << 63) | (0x7FF << 52) | rnd.randrange(1, 1 << 52)
            return _f2pat(rnd.uniform(-1e3, 1e3), "double")
        pa, pb = pat(), pat()
        for o, fn in _OPS.items():
            x, y = _pat2f(pa, "double"), _pat2f(pb, "double")
            if o == "/" and y == 0:
                continue
            hw = _f2pat(fn(x, y), "double")
            a, b = (pa, pb) if _EN_ORDEN[o] else (pb, pa)       # orden real en la FPU
            r = I.operacion(f"0x{a:016X}", f"0x{b:016X}", o, "double", nan_defecto=PERFIL[1],
                            nan_prioridad=PERFIL[0])
            assert r.datos["patron"] == hw, (_MAQ, o, hex(pa), hex(pb), hex(hw), hex(r.datos["patron"]))
            n += 1
    assert n > 10000


@con_fpu
def test_propagacion_de_nan_en_single_como_numpy_float32():
    rnd = random.Random(62)
    f32 = np.float32
    ufs = {"+": np.add, "-": np.subtract, "*": np.multiply, "/": np.divide}
    # Sonda igual que _orden_de_cpython: en Windows/AVX, NumPy puede evaluar a+b o a*b como b+a
    qa, qb = 0x7FC00AAA, 0x7FC00BBB
    xa = np.array([qa], dtype=np.uint32).view(f32)
    xb = np.array([qb], dtype=np.uint32).view(f32)
    en_orden_f32 = {}
    for o, uf in ufs.items():
        with np.errstate(all="ignore"):
            en_orden_f32[o] = int(uf(xa, xb).view(np.uint32)[0]) == qa
    for _ in range(1500):
        def pat():
            if rnd.random() < 0.5:
                return (rnd.getrandbits(1) << 31) | (0xFF << 23) | rnd.randrange(1, 1 << 23)
            return int(np.array([rnd.uniform(-50, 50)], dtype=f32).view(np.uint32)[0])
        pa, pb = pat(), pat()
        a, b = (np.array([p], dtype=np.uint32).view(f32) for p in (pa, pb))
        for o, uf in ufs.items():
            with np.errstate(all="ignore"):
                hw = int(uf(a, b).view(np.uint32)[0])
            oa, ob = (pa, pb) if en_orden_f32[o] else (pb, pa)
            r = I.operacion(f"0x{oa:08X}", f"0x{ob:08X}", o, "single", nan_defecto=PERFIL[1],
                            nan_prioridad=PERFIL[0])
            assert r.datos["patron"] == hw, (_MAQ, o, hex(pa), hex(pb), hex(hw))


@con_fpu
def test_nan_por_defecto_y_bandera_invalida():
    inf = float("inf")
    for a, b, o in ((inf, inf, "-"), (0.0, inf, "*"), (inf, inf, "/"), (-inf, inf, "+")):
        hw = _f2pat(_OPS[o](a, b), "double")
        r = I.operacion(str(a), str(b), o, "double", nan_defecto=PERFIL[1])
        assert r.datos["patron"] == hw == (0xFFF8000000000000 if X86 else 0x7FF8000000000000)
        assert r.datos["banderas"]["invalida"]
        assert I.operacion(str(a), str(b), o, "double").datos["patron"] == 0x7FF8000000000000
    r = I.operacion("0/1", "0", "/", "single")
    assert r.datos["patron"] == 0x7FC00000 and r.datos["banderas"]["invalida"]
    # un NaN silencioso no levanta inválida; uno señalizador sí, y sale silenciado
    q = I.operacion("0x7FC00007", "1", "+", "single")
    assert q.datos["patron"] == 0x7FC00007 and not q.datos["banderas"]["invalida"]
    s = I.operacion("1", "0xFF800007", "*", "single")
    assert s.datos["patron"] == 0xFFC00007 and s.datos["banderas"]["invalida"] and s.datos["nan_de"] == "b"
    with pytest.raises(ValidationError):
        I.operacion("1", "2", "+", "single", nan_defecto="?")


def _hw_underflow(uf, a, b):
    with np.errstate(under="raise", over="ignore", invalid="ignore", divide="ignore"):
        try:
            r = uf(a, b)
            return int(r.view(np.uint32)[0]), False
        except FloatingPointError:
            pass
    with np.errstate(all="ignore"):
        return int(uf(a, b).view(np.uint32)[0]), True


@con_fpu
def test_pequenez_como_la_maquina_y_el_otro_convenio_distinto():
    """Productos exactos en (2^-126 − 2^-151, 2^-126): pequeños antes de redondear, no después.
    La bandera de underflow de la FPU (vía ``numpy.errstate``) decide cuál usa la máquina; el
    convenio declarado en ``PERFIL`` debe coincidir y el otro discrepar."""
    suyo = PERFIL[2]
    otro = "antes" if suyo == "despues" else "despues"
    rnd = random.Random(63)
    f = I.formato("single")
    lo, hi = Fraction(1, 2**126) - Fraction(1, 2**151), Fraction(1, 2**126)
    f32 = np.float32
    ventana = 0
    for _ in range(4000):
        pa = rnd.randrange(0x3F800000, 0x40000000)
        a = np.array([pa], dtype=np.uint32).view(f32)
        pb0 = int(np.array([f32(2.0**-126 / float(a[0]))], dtype=f32).view(np.uint32)[0])
        for pb in (pb0 - 1, pb0, pb0 + 1):
            if not lo < I.valor_exacto(pa, f) * I.valor_exacto(pb, f) < hi:
                continue
            ventana += 1
            b = np.array([pb], dtype=np.uint32).view(f32)
            hw, uf = _hw_underflow(np.multiply, a, b)
            rs = I.operacion(f"0x{pa:08X}", f"0x{pb:08X}", "*", "single", pequenez=suyo)
            ro = I.operacion(f"0x{pa:08X}", f"0x{pb:08X}", "*", "single", pequenez=otro)
            assert rs.datos["patron"] == ro.datos["patron"] == hw == 0x00800000
            assert rs.datos["banderas"]["underflow"] is uf, (_MAQ, hex(pa), hex(pb), uf)
            assert ro.datos["banderas"]["underflow"] is not uf    # el otro convenio de la norma
            assert (suyo == "antes") is uf
    assert ventana > 300
    # lejos de la frontera los dos convenios y la máquina coinciden
    for _ in range(1500):
        a = f32(rnd.uniform(0.5, 2))
        b = f32(2.0**-126 * rnd.uniform(0.01, 0.9) / float(a))
        pa, pb = (int(np.array([x], dtype=f32).view(np.uint32)[0]) for x in (a, b))
        hw, uf = _hw_underflow(np.multiply, np.array([a]), np.array([b]))
        for peq in I.PEQUENEZ:
            r = I.operacion(f"0x{pa:08X}", f"0x{pb:08X}", "*", "single", pequenez=peq)
            assert r.datos["patron"] == hw and r.datos["banderas"]["underflow"] is uf


def test_formatos_exmy():
    half, e5m10 = I.formato("half"), I.formato("e5m10")
    for p in range(0, 1 << 16, 7):
        assert I.valor_exacto(p, e5m10) == I.valor_exacto(p, half) and I.clase(p, e5m10) == I.clase(p, half)
    rnd = random.Random(64)
    for _ in range(300):
        x = rnd.uniform(-1e6, 1e6)
        assert I.codificar(repr(x), "e8m23").datos["patron"] == I.codificar(repr(x), "single").datos["patron"]
    # minifloat de 8 bits: los 256 patrones finitos se recodifican igual
    f = I.formato("e3m4")
    assert (f.bias, f.total, f.maximo) == (3, 8, Fraction(31, 2))
    for p in range(256):
        if I.clase(p, f) in ("normal", "subnormal", "+0", "-0"):
            r = I.decodificar(f"0x{p:02X}", "e3m4")
            assert r.verificado is True
    for malo in ("e1m4", "e3m0", "e21m2", "x", "e3m241"):
        with pytest.raises(ValidationError):
            I.formato(malo)


# -- prioridad del NaN: x86, AArch64 y canónico (RISC-V) -----------------------------------------

def test_prioridad_de_nan_reglas_declaradas():
    q, s = "0x7FC00011", "0x7F800022"          # silencioso con carga 0x11; señalizador 0x22
    prim = I.operacion(q, s, "+", "single")
    assert prim.datos["patron"] == 0x7FC00011 and prim.datos["nan_de"] == "a"
    senal = I.operacion(q, s, "+", "single", nan_prioridad="senalizador")
    assert senal.datos["patron"] == 0x7FC00022 and senal.datos["nan_de"] == "b"
    # dos señalizadores o dos silenciosos: el primero en ambos convenios
    for a, b in (("0x7F800033", "0x7F800044"), ("0x7FC00033", "0xFFC00044")):
        for pr in ("primero", "senalizador"):
            assert I.operacion(a, b, "*", "single", nan_prioridad=pr).datos["patron"] == \
                int(a, 16) | 0x00400000
    # canónico: nunca se propaga carga; inválida solo con señalizador
    for a, b, inv in ((q, "1", False), ("2", s, True), (q, s, True)):
        for nd, pat in (("+", 0x7FC00000), ("-", 0xFFC00000)):
            r = I.operacion(a, b, "-", "single", nan_defecto=nd, nan_prioridad="canonico")
            assert r.datos["patron"] == pat and r.datos["banderas"]["invalida"] is inv
            assert r.datos["nan_de"] == "defecto"
    with pytest.raises(ValidationError):
        I.operacion("1", "2", "+", "single", nan_prioridad="?")


@con_fpu
def test_el_convenio_ajeno_discrepa_de_la_maquina():
    """Con un NaN silencioso primero y uno señalizador después, x86 y AArch64 se separan: la
    máquina debe coincidir con su convenio y discrepar del otro (si no, el test no distingue)."""
    ajeno = "senalizador" if PERFIL[0] == "primero" else "primero"
    rnd = random.Random(65)
    distinguidas = 0
    for _ in range(500):
        pa = (rnd.getrandbits(1) << 63) | (0xFFF << 51) | rnd.randrange(1, 1 << 51)
        pb = (rnd.getrandbits(1) << 63) | (0x7FF << 52) | rnd.randrange(1, 1 << 51)
        for o, fn in _OPS.items():
            hw = _f2pat(fn(_pat2f(pa, "double"), _pat2f(pb, "double")), "double")
            a, b = (pa, pb) if _EN_ORDEN[o] else (pb, pa)       # orden real en la FPU
            arg = (f"0x{a:016X}", f"0x{b:016X}", o, "double")
            assert I.operacion(*arg, nan_prioridad=PERFIL[0]).datos["patron"] == hw
            if _EN_ORDEN[o]:
                # silencioso primero y señalizador después: los dos convenios se separan
                # (con el orden invertido, el señalizador va primero y coinciden)
                assert I.operacion(*arg, nan_prioridad=ajeno).datos["patron"] != hw
                distinguidas += 1
    assert distinguidas >= 1000            # al menos «-» y «/» siempre distinguen


# --- reales escritos en binario con subíndice (2026-12-04) ---------------------------------
# Oráculo independiente: el valor con ``Decimal`` (suma de potencias de 2 cifra a cifra) y el
# redondeo a single de la FPU (``struct``, doble → simple, al par más cercano). Con ≤ 40 bits
# significativos el doble es exacto, así que ``struct`` redondea el valor exacto.

def _decimal_binario(signo: str, ent: str, frac: str):
    from decimal import Decimal, localcontext
    with localcontext() as ctx:          # sin tocar el contexto global (lo usan otras pruebas)
        ctx.prec = 60
        v = Decimal(0)
        for k, c in enumerate(reversed(ent)):
            v += int(c) * Decimal(2) ** k
        for k, c in enumerate(frac, start=1):
            v += int(c) * Decimal(2) ** -k
        return -v if signo == "-" else v


def test_real_en_binario_con_subindice_contra_la_fpu():
    rng = random.Random(20261204)
    for _ in range(3000):
        signo = rng.choice(("", "-", "+"))
        ent = "".join(rng.choice("01") for _ in range(rng.randint(0, 20))) or "0"
        frac = "".join(rng.choice("01") for _ in range(rng.randint(0, 20)))
        suf = rng.choice(("₂", "(2)"))
        texto = f"{signo}{ent}" + (f".{frac}" if frac else "") + suf
        v = _decimal_binario(signo, ent, frac)
        esperado = struct.unpack(">I", struct.pack(">f", float(v)))[0]
        if v == 0 and signo == "-":
            esperado = 0x80000000
        assert I.codificar(texto, "single").datos["patron"] == esperado, texto


def test_real_en_binario_errores():
    for malo in ("1.2₂", "₂", "-₂", "1.0.1₂", "0b101.01", "0x1.8"):
        with pytest.raises(ValidationError):
            I.codificar(malo, "single")
    # y en una operación, la misma lectura
    assert I.operacion("1.1₂", "0.1(2)", "+", "single").datos["valor"] == 2
