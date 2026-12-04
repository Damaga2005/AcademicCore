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

import pytest

from academic_core.domain.digital import msi as M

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


CASOS = {
    "HH2E-5-7": c_hh2e_5_7,
    "HH2E-5-9": c_hh2e_5_9,
    "HH2E-5-11": c_hh2e_5_11,
    "HH2E-5-13": c_hh2e_5_13,
    "HH2E-5-15": c_hh2e_5_15,
}
DL9_IDS = list(CASOS)


@pytest.mark.parametrize("cid", DL9_IDS)
def test_caso_oficial(cid):
    fallos = CASOS[cid]()
    assert fallos == [], f"{cid}: {len(fallos)} discrepancias, p.ej. {fallos[:3]}"


def test_las_transcripciones_no_son_un_eco_del_motor():
    """Los oráculos transcritos distinguen la variante: la ALU con SLT corregido (la de
    serie del motor) **sí** difiere de la oficial de 2.ª ed. cuando la resta desborda, y el
    desplazamiento a la derecha difiere del de la figura 5.4."""
    c = M.alu(32)                                   # slt="con_signo"
    a, b = 0x7FFFFFFF, 0xFFFFFFFF                   # A − B = 2^31: desborda
    assert M.evaluar(c, A=a, B=b, F=7)["Y"] != _oficial_alu32(a, b, 7)["Y"]
    d = M.desplazador(3, "logico", "derecha")
    assert M.evaluar(d, D=0b1, S=1)["Y"] != _oficial_shifter8(0b1, 1)
