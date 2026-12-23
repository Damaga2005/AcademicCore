# SPDX-License-Identifier: MIT
"""DL-9 (MSI y aritmética): los componentes del motor contra soluciones oficiales (regla 11).

Fuente: D. M. Harris y S. L. Harris, *Digital Design and Computer Architecture*, 2.ª ed.
(2012), soluciones de los ejercicios impares publicadas por los autores
(``ddca2e_solutions_odd.pdf``, © Elsevier, no se versiona; SHA-256 en
``docs/labs/DIGITAL_VALIDACION_OFICIAL.md``), capítulo 5.

En estos ejercicios la respuesta oficial es un **diseño** (un esquema y su código
SystemVerilog/VHDL), no un número. El caso transcribe ese código tal cual, como función de
Python (``_oficial_*``), y comprueba que el componente que construye el motor (``msi``, de
puertas, simulado puerta a puerta) da lo mismo. El test solo elige el componente y sus
parámetros con los datos del enunciado (número de entradas, anchura, desplazamiento lógico a
la izquierda, SLT como el bit de signo de la figura 5.15). Exhaustivo donde cabe; en la ALU
de 32 bits, muestras con semilla fija más todas las combinaciones de valores frontera.

Límite: coincidir con la solución oficial valida esos diseños en esos vectores, no la
biblioteca entera (AGENTS.md, reglas 1–2).
"""

from __future__ import annotations

import itertools
import random
from fractions import Fraction

import pytest

from academic_core.domain.digital import msi as M
from academic_core.domain.digital import msi_retardos as R

# --- transcripción del código de las soluciones -------------------------------------------


def _bit(x, i):
    return (x >> i) & 1


def _oficial_priorityckt(a: int) -> int:
    """Ej. 5.7, módulo ``priorityckt`` (SystemVerilog de la solución), línea a línea."""
    abar = [1 - _bit(a, i) for i in range(8)]
    x7 = abar[7]
    x76 = abar[6] & x7
    x54 = abar[4] & abar[5]
    x32 = abar[2] & abar[3]
    x75 = abar[5] & x76
    x74 = x54 & x76
    x31 = abar[1] & x32
    x73 = abar[3] & x74
    x72 = x32 & x74
    x71 = x31 & x74
    # y = {a[7], a[6]&x7, a[5]&x76, a[4]&x75, a[3]&x74, a[2]&x73, a[1]&x72, a[0]&x71}
    y = [_bit(a, 0) & x71, _bit(a, 1) & x72, _bit(a, 2) & x73, _bit(a, 3) & x74,
         _bit(a, 4) & x75, _bit(a, 5) & x76, _bit(a, 6) & x7, _bit(a, 7)]
    z2 = y[7] | y[6] | y[5] | y[4]
    z1 = y[7] | y[6] | y[3] | y[2]
    z0 = y[1] | y[3] | y[5] | y[7]
    return z2 << 2 | z1 << 1 | z0


def _oficial_alu32(a: int, b: int, f: int) -> dict:
    """Ej. 5.9 (Y) y 5.11 (Zero, Overflow), módulo ``alu32`` de la solución."""
    m = (1 << 32) - 1
    bout = (~b & m) if _bit(f, 2) else b
    s = (a + bout + _bit(f, 2)) & m
    y = [a & bout, a | bout, s, _bit(s, 31)][f & 3]
    zero = int(y == 0)
    a31, b31, s31 = _bit(a, 31), _bit(b, 31), _bit(s, 31)
    f21 = f >> 1
    if f21 == 0b01:
        ov = a31 & b31 & (1 - s31) | (1 - a31) & (1 - b31) & s31
    elif f21 == 0b11:
        ov = (1 - a31) & b31 & s31 | a31 & (1 - b31) & (1 - s31)
    else:
        ov = 0
    return {"Y": y, "Zero": zero, "Overflow": ov}


def _oficial_leftshift2_32(a: int) -> int:
    """Ej. 5.13: ``assign y = {a[29:0], 2'b0};``"""
    return (a & ((1 << 30) - 1)) << 2


def _oficial_shifter8(a: int, shamt: int) -> int:
    """Ej. 5.15, figura 5.4: desplazador a la izquierda de 8 bits con 24 MUX 2:1 en tres
    etapas (shamt0, shamt1, shamt2); por la derecha entran ceros. Transcripción de la
    figura etapa a etapa."""
    v = [_bit(a, i) for i in range(8)]
    for e in range(3):
        d = 1 << e
        v = [v[i - d] if i >= d else 0 for i in range(8)] if _bit(shamt, e) else v
    return sum(x << i for i, x in enumerate(v))


# --- casos ----------------------------------------------------------------------------------

def _frontera32():
    return [0, 1, 2, 0x7FFFFFFF, 0x80000000, 0x80000001, 0xFFFFFFFF, 0xFFFFFFFE,
            0x55555555, 0xAAAAAAAA, 0x0000FFFF, 0xFFFF0000]


def _vectores_alu():
    rng = random.Random(55)
    vs = [(rng.getrandbits(32), rng.getrandbits(32), f) for _ in range(2000) for f in range(8)]
    vs += [(a, b, f) for a, b in itertools.product(_frontera32(), repeat=2) for f in range(8)]
    # pares de signos iguales/distintos cerca del desbordamiento
    vs += [(0x7FFFFFFF - k, j, f) for k in range(3) for j in (1, 2, 3, 0x7FFFFFFF)
           for f in range(8)]
    return vs


def c_hh2e_5_7():
    c = M.prioridad(3)                              # 8 entradas → 3 bits
    vs = [{"D": a} for a in range(256)]
    obt = M.evaluar_lote(c, vs)
    return [(v["D"], o["Y"], _oficial_priorityckt(v["D"])) for v, o in zip(vs, obt, strict=True)
            if o["Y"] != _oficial_priorityckt(v["D"])]


def _alu_fallos(campos):
    c = M.alu(32, slt="bit_signo")                  # SLT = S31, como la figura 5.15
    vs = _vectores_alu()
    obt = M.evaluar_lote(c, [{"A": a, "B": b, "F": f} for a, b, f in vs])
    nombre = {"Y": "Y", "Zero": "Z", "Overflow": "V"}
    out = []
    for (a, b, f), o in zip(vs, obt, strict=True):
        esp = _oficial_alu32(a, b, f)
        for k in campos:
            if o[nombre[k]] != esp[k]:
                out.append((hex(a), hex(b), f, k, o[nombre[k]], esp[k]))
    return out


def c_hh2e_5_9():
    return _alu_fallos(["Y"])


def c_hh2e_5_11():
    return _alu_fallos(["Zero", "Overflow"])


def c_hh2e_5_13():
    c = M.desplazador(5, "logico", "izquierda")     # 32 bits, desplazamiento fijo de 2
    rng = random.Random(513)
    xs = [rng.getrandbits(32) for _ in range(5000)] + _frontera32()
    obt = M.evaluar_lote(c, [{"D": x, "S": 2} for x in xs])
    return [(hex(x), o["Y"]) for x, o in zip(xs, obt, strict=True)
            if o["Y"] != _oficial_leftshift2_32(x)]


def c_hh2e_5_15():
    c = M.desplazador(3, "logico", "izquierda")     # 8 bits, shamt de 3 bits
    vs = [{"D": a, "S": s} for a in range(256) for s in range(8)]
    obt = M.evaluar_lote(c, vs)
    return [(v, o) for v, o in zip(vs, obt, strict=True)
            if o["Y"] != _oficial_shifter8(v["D"], v["S"])]


# --- retardos (5.1 y 5.19): la solución da números y fórmulas -----------------------------
# Datos del enunciado de 5.1 tal como los usa la solución: N = 64, bloques de k = 4,
# puerta de 2 entradas 150 ps, sumador completo 450 ps.

def _igual(obtenido, oficial):
    return [] if obtenido == oficial else [(obtenido, oficial)]


def c_hh2e_5_1a():
    t, _ = R.sta(*R.red_rizado(64))
    return _igual(t.valor(t_FA=450), Fraction(28800))            # 28.8 ns


def c_hh2e_5_1b():
    f = R.en_puertas(R.formula_cla(64, 4), 4)                    # ec. 5.6 del libro
    return _igual(f.valor(t_puerta=150, t_FA=450), Fraction(7350))   # 7.35 ns


def c_hh2e_5_1b_nota():
    t, _ = R.sta(*R.red_cla_bloques(64, 4))                      # la red de la fig. 5.6
    return _igual(t.valor(t_puerta=150, t_FA=450), Fraction(7200))   # «only 7.2 ns»


def c_hh2e_5_1c():
    t, _ = R.sta(*R.red_prefijo(64))
    return _igual(t.valor(t_puerta=150), Fraction(2100))         # 2.1 ns


def c_hh2e_5_19():
    """tpd_DIV4 = 16 tFA + 4 tMUX y tpd_DIVN = N² tFA + N tMUX (la solución razona fila a
    fila: N filas de N·tFA + tMUX). El motor: modelo por filas de su red de una fila."""
    fallos = _igual(R.por_etapas(*R.red_fila_divisor(4), 4).coeficientes,
                    {"t_FA": 16, "t_MUX": 4})
    for n in range(1, 17):
        fallos += _igual(R.por_etapas(*R.red_fila_divisor(n), n).coeficientes,
                         {"t_FA": n * n, "t_MUX": n})
    return fallos


def c_hh2e_5_19_exacto():
    """El camino exacto de la red del divisor (no el modelo por filas) contra la misma
    respuesta: el motor da 13 tFA + 4 tMUX para N = 4 porque la primera celda de cada fila
    recibe un bit del dividendo que llega en 0. Discrepa (ver el catálogo)."""
    t, _ = R.sta(*R.red_divisor(4))
    return _igual(t.coeficientes, {"t_FA": 16, "t_MUX": 4})


# --- 5.5 y 5.41: las redes de prefijos dibujadas en la solución ------------------------------
# Transcripción de las figuras fila a fila (celdas «i:j»); el motor las lee de su red.

def _filas(*filas):
    return tuple(frozenset(f.split()) for f in filas)


OFICIAL_5_5 = _filas(
    "14:13 12:11 10:9 8:7 6:5 4:3 2:1 0:-1",
    "14:11 13:11 10:7 9:7 6:3 5:3 2:-1 1:-1",
    "14:7 13:7 12:7 11:7 6:-1 5:-1 4:-1 3:-1",
    "14:-1 13:-1 12:-1 11:-1 10:-1 9:-1 8:-1 7:-1")

OFICIAL_5_41A = _filas(
    "30:29 28:27 26:25 24:23 22:21 20:19 18:17 16:15 14:13 12:11 10:9 8:7 6:5 4:3 2:1 0:-1",
    "30:27 29:27 26:23 25:23 22:19 21:19 18:15 17:15 14:11 13:11 10:7 9:7 6:3 5:3 2:-1 1:-1",
    "30:23 29:23 28:23 27:23 22:15 21:15 20:15 19:15 14:7 13:7 12:7 11:7 6:-1 5:-1 4:-1 3:-1",
    "30:15 29:15 28:15 27:15 26:15 25:15 24:15 23:15 14:-1 13:-1 12:-1 11:-1 10:-1 9:-1 8:-1 7:-1",
    "30:-1 29:-1 28:-1 27:-1 26:-1 25:-1 24:-1 23:-1 22:-1 21:-1 20:-1 19:-1 18:-1 17:-1 "
    "16:-1 15:-1")


def c_hh2e_5_5():
    return _igual(R.celdas_prefijo(16), OFICIAL_5_5)


def c_hh2e_5_41a():
    return _igual(R.celdas_prefijo(32), OFICIAL_5_41A)


def c_hh2e_5_41c():
    """Puertas de 2 entradas de 100 ps (enunciado) → t_PA = 1.2 ns."""
    t, _ = R.sta(*R.red_prefijo(32))
    return _igual(t.valor(t_puerta=100), Fraction(1200))


def c_hh2e_5_41d():
    """Registros entre cada fila del sumador de 32 bits; t_pq + t_setup = 80 ps y puertas
    de 100 ps (datos del enunciado tal como los usa la solución): «each cycle is 280 ps and
    the design can run at 3.57 GHz». La frecuencia se compara con la cifra impresa, que
    lleva 3 cifras significativas: tolerancia ±0,005 GHz (media unidad de la última)."""
    nodos, salidas = R.red_prefijo(32)
    tc, f = R.ciclo_segmentado(nodos, salidas, R.etapas_prefijo(32), 80, t_puerta=100)
    fallos = _igual(tc, Fraction(280))
    if abs(f - Fraction("3.57")) > Fraction("0.005"):
        fallos.append((float(f), 3.57))
    return fallos


# --- 5.41(b): el SystemVerilog estructural del sumador de prefijos de 32 bits ------------------
# Transcripción línea a línea. Un bus es una lista indexada por el número de bit; ``_cat``
# es la concatenación {…} de SystemVerilog (el primer trozo es el de más peso).

def _b(bus, i):
    return [bus[i]]


def _r(bus, hi, lo):
    return [bus[k] for k in range(hi, lo - 1, -1)]


def _rep(n, trozo):
    return trozo * n


def _cat(*trozos):
    msb = [x for t in trozos for x in t]
    return msb[::-1]                       # índice = número de bit


def _blackbox(pleft, pright, gleft, gright):
    pnext = [pleft[i] & pright[i] for i in range(16)]
    gnext = [pleft[i] & gright[i] | gleft[i] for i in range(16)]
    return pnext, gnext


def _oficial_prefixadd(a_: int, b_: int, cin: int) -> tuple[int, int]:
    a = [_bit(a_, i) for i in range(32)]
    b = [_bit(b_, i) for i in range(32)]
    p = [a[i] | b[i] for i in range(31)]                     # pandg row0
    g = [a[i] & b[i] for i in range(31)]
    p1, g1 = _blackbox(
        _cat(*[_b(p, i) for i in range(30, -1, -2)]),
        _cat(*[_b(p, i) for i in range(29, 0, -2)], [0]),
        _cat(*[_b(g, i) for i in range(30, -1, -2)]),
        _cat(*[_b(g, i) for i in range(29, 0, -2)], [cin]))
    p2, g2 = _blackbox(
        _cat(_b(p1, 15), _b(p, 29), _b(p1, 13), _b(p, 25), _b(p1, 11),
             _b(p, 21), _b(p1, 9), _b(p, 17), _b(p1, 7), _b(p, 13),
             _b(p1, 5), _b(p, 9), _b(p1, 3), _b(p, 5), _b(p1, 1), _b(p, 1)),
        _cat(_rep(2, _b(p1, 14)), _rep(2, _b(p1, 12)), _rep(2, _b(p1, 10)),
             _rep(2, _b(p1, 8)), _rep(2, _b(p1, 6)), _rep(2, _b(p1, 4)),
             _rep(2, _b(p1, 2)), _rep(2, _b(p1, 0))),
        _cat(_b(g1, 15), _b(g, 29), _b(g1, 13), _b(g, 25), _b(g1, 11),
             _b(g, 21), _b(g1, 9), _b(g, 17), _b(g1, 7), _b(g, 13),
             _b(g1, 5), _b(g, 9), _b(g1, 3), _b(g, 5), _b(g1, 1), _b(g, 1)),
        _cat(_rep(2, _b(g1, 14)), _rep(2, _b(g1, 12)), _rep(2, _b(g1, 10)),
             _rep(2, _b(g1, 8)), _rep(2, _b(g1, 6)), _rep(2, _b(g1, 4)),
             _rep(2, _b(g1, 2)), _rep(2, _b(g1, 0))))
    p3, g3 = _blackbox(
        _cat(_b(p2, 15), _b(p2, 14), _b(p1, 14), _b(p, 27), _b(p2, 11),
             _b(p2, 10), _b(p1, 10), _b(p, 19), _b(p2, 7), _b(p2, 6),
             _b(p1, 6), _b(p, 11), _b(p2, 3), _b(p2, 2), _b(p1, 2), _b(p, 3)),
        _cat(_rep(4, _b(p2, 13)), _rep(4, _b(p2, 9)), _rep(4, _b(p2, 5)), _rep(4, _b(p2, 1))),
        _cat(_b(g2, 15), _b(g2, 14), _b(g1, 14), _b(g, 27), _b(g2, 11),
             _b(g2, 10), _b(g1, 10), _b(g, 19), _b(g2, 7), _b(g2, 6),
             _b(g1, 6), _b(g, 11), _b(g2, 3), _b(g2, 2), _b(g1, 2), _b(g, 3)),
        _cat(_rep(4, _b(g2, 13)), _rep(4, _b(g2, 9)), _rep(4, _b(g2, 5)), _rep(4, _b(g2, 1))))
    p4, g4 = _blackbox(
        _cat(_r(p3, 15, 12), _r(p2, 13, 12), _b(p1, 12), _b(p, 23), _r(p3, 7, 4),
             _r(p2, 5, 4), _b(p1, 4), _b(p, 7)),
        _cat(_rep(8, _b(p3, 11)), _rep(8, _b(p3, 3))),
        _cat(_r(g3, 15, 12), _r(g2, 13, 12), _b(g1, 12), _b(g, 23), _r(g3, 7, 4),
             _r(g2, 5, 4), _b(g1, 4), _b(g, 7)),
        _cat(_rep(8, _b(g3, 11)), _rep(8, _b(g3, 3))))
    _p5, g5 = _blackbox(
        _cat(_r(p4, 15, 8), _r(p3, 11, 8), _r(p2, 9, 8), _b(p1, 8), _b(p, 15)),
        _cat(_rep(16, _b(p4, 7))),
        _cat(_r(g4, 15, 8), _r(g3, 11, 8), _r(g2, 9, 8), _b(g1, 8), _b(g, 15)),
        _cat(_rep(16, _b(g4, 7))))
    gs = _cat(_r(g5, 15, 0), _r(g4, 7, 0), _r(g3, 3, 0), _r(g2, 1, 0), _b(g1, 0), [cin])
    s = sum((a[i] ^ b[i] ^ gs[i]) << i for i in range(32))   # sum row6
    cout = (a[31] & b[31]) | (g5[15] & (a[31] | b[31]))
    return s, cout


def c_hh2e_5_41b():
    c = M.sumador_prefijo(32)                        # el sumador de prefijos del motor
    rng = random.Random(541)
    vs = [(rng.getrandbits(32), rng.getrandbits(32), rng.randrange(2)) for _ in range(3000)]
    vs += [(a, b, ci) for a, b in itertools.product(_frontera32(), repeat=2) for ci in (0, 1)]
    obt = M.evaluar_lote(c, [{"A": a, "B": b, "Cin": ci} for a, b, ci in vs])
    return [(hex(a), hex(b), ci) for (a, b, ci), o in zip(vs, obt, strict=True)
            if (o["S"], o["Cout"]) != _oficial_prefixadd(a, b, ci)]


# --- 5.21 y 5.47: módulos de la solución ---------------------------------------------------

def _oficial_signext4_8(a: int) -> int:
    """Ej. 5.21: ``assign y = { {4{a[3]}}, a};``"""
    return ((0xF if _bit(a, 3) else 0) << 4) | a


def c_hh2e_5_21():
    c = M.extension(4, 8)                            # de 4 a 8 bits, con signo
    obt = M.evaluar_lote(c, [{"A": a} for a in range(16)])
    return [(a, o["Y"]) for a, o in zip(range(16), obt, strict=True)
            if o["Y"] != _oficial_signext4_8(a)]


def _oficial_scanflop4(pasos):
    """Ej. 5.47, módulo ``scanflop4``: ``if (test) q <= d; else q <= {q[2:0], sin};``
    ``assign sout = q[3];``. Devuelve (q, sout) antes de cada flanco."""
    q, out = 0, []
    for p in pasos:
        out.append((q, _bit(q, 3)))
        q = p["D"] if p["TEST"] else ((q << 1) & 0xF) | p["SIN"]
    return out


def c_hh2e_5_47():
    c = M.registro_scan(4)
    rng = random.Random(547)
    pasos = [{"D": rng.randrange(16), "TEST": rng.randrange(2), "SIN": rng.randrange(2)}
             for _ in range(3000)]
    obt, _ = M.simular_ciclos(c, pasos)
    esp = _oficial_scanflop4(pasos)
    return [(k, o, e) for k, (o, e) in enumerate(zip(obt, esp, strict=True))
            if (o["Q"], o["SOUT"]) != e]


# --- 5.23, 5.43 y 5.45 --------------------------------------------------------------------

def c_hh2e_5_23():
    """Ej. 5.23: la división en coma fija de la solución (no está el enunciado en el PDF: los
    operandos se transcriben de la cuenta resuelta, ``1100 ⟌ 111001.000``) da ``100.110``
    con resto 0."""
    q, r = M.dividir_fijo("111001.000", "1100")
    return [] if q == "100.110" and set(r) <= {"0", "."} else [(q, r)]


def _oficial_fig5_7(n, pasos):
    """Ej. 5.43, figura 5.7 tal como está dibujada: multiplexor con la entrada 1 a tierra
    (N ceros) y la 0 a VDD (N unos), selección UP; sumador Q + mux con C_in a VDD; registro
    con puesta a 0 ``r`` (la figura no dice si es síncrona: se toma síncrona) y CLK. Devuelve
    Q antes de cada flanco."""
    q, out = 0, []
    for p in pasos:
        out.append(q)
        mux = 0 if p["UP"] else (1 << n) - 1
        q = 0 if p["RESET"] else (q + mux + 1) % (1 << n)
    return out


def _pasos_contador(rng, k, n_ciclos):
    return [{**{c: rng.randrange(2) for c in k}, "RESET": int(rng.random() < 0.05)}
            for _ in range(n_ciclos)]


def c_hh2e_5_43():
    """El motor construye el contador ascendente/descendente que pide el ejercicio y se
    compara con la figura de la solución, N = 1 … 8."""
    fallos = []
    for n in range(1, 9):
        pasos = _pasos_contador(random.Random(543 + n), ("UP",), 400)
        obt, _ = M.simular_ciclos(M.contador(n), pasos)
        esp = _oficial_fig5_7(n, pasos)
        fallos += [(n, k, o["Q"], e) for k, (o, e) in enumerate(zip(obt, esp, strict=True))
                   if o["Q"] != e]
    return fallos


def _oficial_fig5_8(pasos):
    """Ej. 5.45, figura 5.8: sumador Q + 4 (32 bits); multiplexor con PCSrc (1 = D,
    0 = Q + 4); registro de 32 bits con puesta a 0 (tomada síncrona) y CLK."""
    q, out = 0, []
    for p in pasos:
        out.append(q)
        q = 0 if p["RESET"] else (p["D"] if p["PCSRC"] else (q + 4) % (1 << 32))
    return out


def c_hh2e_5_45():
    c = M.contador_carga(32, 4)                      # 32 bits, suma 4 o carga D
    rng = random.Random(545)
    pasos = []
    for _ in range(3000):
        d = rng.choice([rng.randrange(1 << 32), (1 << 32) - 4, (1 << 32) - 1, (1 << 32) - 8,
                        0, 0x7FFFFFFC])
        pasos.append({"D": d, "PCSRC": int(rng.random() < 0.3),
                      "RESET": int(rng.random() < 0.02)})
    obt, _ = M.simular_ciclos(c, [{"D": p["D"], "CARGA": p["PCSRC"], "RESET": p["RESET"]}
                                  for p in pasos])
    esp = _oficial_fig5_8(pasos)
    return [(k, o["Q"], e) for k, (o, e) in enumerate(zip(obt, esp, strict=True))
            if o["Q"] != e]


# --- 5.51 y 5.53: ROM ----------------------------------------------------------------------
# El enunciado no está en el PDF de soluciones; se transcribe de listados de terceros
# (Vaia, Numerade; ver el catálogo). 5.51: «Implement the following functions using a single
# 16 × 3 ROM»: X = AB + BC̄D + ĀB̄, Z = A + B + C + D (Y queda fuera: en los listados la
# barra no se ve). 5.53: «Specify the size of a ROM that you could use to program each of the
# following combinational circuits: (a) a 16-bit adder/subtractor with Cin and Cout, (b) an
# 8 × 8 multiplier, (c) a 16-bit priority encoder».

#: Fig. de la solución de 5.51: las direcciones ABCD con punto en cada columna.
_FIG_5_51 = {"X": {0b0000, 0b0001, 0b0010, 0b0011, 0b0101, 0b1100, 0b1101, 0b1110, 0b1111},
             "Z": set(range(1, 16))}


def _c_5_51(salida):
    def caso():
        c = M.rom_de_funciones({"X": "AB + BC̄D + ĀB̄", "Z": "A + B + C + D"}, "ABCD")
        j = ["X", "Z"].index(salida)
        puntos = {i for i in range(16) if M.evaluar(c, A=i)["D"] >> j & 1}
        return [] if puntos == _FIG_5_51[salida] else [(sorted(puntos), sorted(_FIG_5_51[salida]))]
    return caso


def _c_5_53(componente, oficial):
    def caso():
        t = M.tamano_rom(componente())
        return [] if t == oficial else [(t, oficial)]
    return caso


c_hh2e_5_51x = _c_5_51("X")
c_hh2e_5_51z = _c_5_51("Z")
c_hh2e_5_53a = _c_5_53(lambda: M.sumador_restador(16), (2 ** 33, 17))
c_hh2e_5_53b = _c_5_53(lambda: M.multiplicador(8), (2 ** 16, 16))
c_hh2e_5_53c = _c_5_53(lambda: M.prioridad(4), (2 ** 16, 4))


CASOS = {
    "HH2E-5-7": c_hh2e_5_7,
    "HH2E-5-9": c_hh2e_5_9,
    "HH2E-5-11": c_hh2e_5_11,
    "HH2E-5-13": c_hh2e_5_13,
    "HH2E-5-15": c_hh2e_5_15,
    "HH2E-5-1A": c_hh2e_5_1a,
    "HH2E-5-1B": c_hh2e_5_1b,
    "HH2E-5-1B-NOTA": c_hh2e_5_1b_nota,
    "HH2E-5-1C": c_hh2e_5_1c,
    "HH2E-5-19": c_hh2e_5_19,
    "HH2E-5-19-EXACTO": c_hh2e_5_19_exacto,
    "HH2E-5-5": c_hh2e_5_5,
    "HH2E-5-41A": c_hh2e_5_41a,
    "HH2E-5-41B": c_hh2e_5_41b,
    "HH2E-5-41C": c_hh2e_5_41c,
    "HH2E-5-41D": c_hh2e_5_41d,
    "HH2E-5-21": c_hh2e_5_21,
    "HH2E-5-47": c_hh2e_5_47,
    "HH2E-5-23": c_hh2e_5_23,
    "HH2E-5-43": c_hh2e_5_43,
    "HH2E-5-45": c_hh2e_5_45,
    "HH2E-5-51X": c_hh2e_5_51x,
    "HH2E-5-51Z": c_hh2e_5_51z,
    "HH2E-5-53A": c_hh2e_5_53a,
    "HH2E-5-53B": c_hh2e_5_53b,
    "HH2E-5-53C": c_hh2e_5_53c,
}
DL9_IDS = list(CASOS)
DL9_DISCREPAN = {
    "HH2E-5-19-EXACTO": "el camino exacto de la red del divisor es 13 tFA + 4 tMUX (N = 4): "
                        "la solución cuenta N·tFA en todas las filas (cota por filas)",
    "HH2E-5-43": "la figura 5.7 lleva C_in a VDD: con UP = 0 suma (2^N − 1) + 1 y Q se "
                 "queda igual; el contador del motor baja (Q − 1). Con UP = 1 coinciden",
    "HH2E-5-53A": "el sumador/restador del motor (A, B, M) saca S, C y V: 2^33 × 18; la "
                  "solución cuenta 16 + 1 salidas (sin V)",
    "HH2E-5-53C": "el codificador de prioridad del motor saca Y (4 bits) y V: 2^16 × 5; la "
                  "solución cuenta 4 salidas (sin V)",
}


@pytest.mark.parametrize("cid", [
    pytest.param(c, marks=pytest.mark.xfail(strict=True, reason=DL9_DISCREPAN[c]))
    if c in DL9_DISCREPAN else c for c in DL9_IDS])
def test_caso_oficial(cid):
    fallos = CASOS[cid]()
    assert fallos == [], f"{cid}: {len(fallos)} discrepancias, p.ej. {fallos[:3]}"


def test_5_43_discrepa_solo_al_bajar():
    """La discrepancia de 5.43 está acotada: con UP = 1 siempre (y puestas a 0) el motor y
    la figura coinciden; con UP = 0 la figura se queda quieta y el motor baja."""
    for n in range(1, 9):
        rng = random.Random(n)
        pasos = [{"UP": 1, "RESET": int(rng.random() < 0.05)} for _ in range(300)]
        obt, _ = M.simular_ciclos(M.contador(n), pasos)
        assert [o["Q"] for o in obt] == _oficial_fig5_7(n, pasos)
        bajar = [{"UP": 1, "RESET": 0}] * 3 + [{"UP": 0, "RESET": 0}] * 3
        obt, _ = M.simular_ciclos(M.contador(n), bajar)
        m = (1 << n) - 1
        assert [o["Q"] for o in obt] == [0, 1 & m, 2 & m, 3 & m, 2 & m, 1 & m]
        assert _oficial_fig5_7(n, bajar) == [0, 1 & m, 2 & m, 3 & m, 3 & m, 3 & m]


def test_las_transcripciones_no_son_un_eco_del_motor():
    """Los oráculos transcritos distinguen la variante: la ALU con SLT corregido (la de
    serie del motor) **sí** difiere de la oficial de 2.ª ed. cuando la resta desborda, y el
    desplazamiento a la derecha difiere del de la figura 5.4."""
    c = M.alu(32)                                   # slt="con_signo"
    a, b = 0x7FFFFFFF, 0xFFFFFFFF                   # A − B = 2^31: desborda
    assert M.evaluar(c, A=a, B=b, F=7)["Y"] != _oficial_alu32(a, b, 7)["Y"]
    d = M.desplazador(3, "logico", "derecha")
    assert M.evaluar(d, D=0b1, S=1)["Y"] != _oficial_shifter8(0b1, 1)
