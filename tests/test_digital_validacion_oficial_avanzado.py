# SPDX-License-Identifier: MIT
"""Validación Regla 11 (fuentes publicadas de referencia) para los 6 bloques avanzados de Lógica digital:
- Scan chain (Bushnell & Agrawal, Essentials of Electronic Testing, Ch. 14)
- Autoprueba BIST / LFSR maximal (Bushnell & Agrawal, Ch. 15; Weste & Harris, 4th ed. §15.5)
- Cruce de dos relojes / código Gray (C. Cummings, SNUG 2002 Async FIFO)
- Cables que se tocan / bridging wired-AND y wired-OR (Bushnell & Agrawal, Ch. 4)
- Tablas de páginas multinivel x86-64, RISC-V Sv32 y Sv39 (Intel SDM Vol. 3A §4.5; RISC-V Priv. ISA §4.3–4.4)
- Varias máquinas concurrentes (protocolo petición-acuse / interbloqueo; Lee & Seshia, Ch. 6)
"""

from __future__ import annotations

import pytest

from academic_core.application import (
    logic_bridges as LB,
    logic_concurrent as LC,
    logic_crossing as LX,
    logic_faults as LF,
    logic_scan as LS,
    logic_selftest as LT,
    logic_walk as LW,
)


# 1. Scan chain — Bushnell & Agrawal, Ch. 14: N_cycles = (L + 1) * T + L
@pytest.mark.parametrize("flips, tests, expected", [
    (4, 3, 19),     # (4+1)*3 + 4 = 19
    (10, 5, 65),    # (10+1)*5 + 10 = 65
    (8, 1, 17),     # (8+1)*1 + 8 = 17
])
def test_regla11_scan_cycles_bushnell_agrawal(flips, tests, expected):
    assert LS.cycles(flips, tests) == expected


# 2. BIST LFSR periodo maximal — Weste & Harris §15.5: 2^w - 1 (y regresión: taps no reversibles nunca cuelgan)
def test_regla11_bist_lfsr_maximal_period_weste_harris():
    assert LT.period(LT.full(3), 3) == 7
    assert LT.period(LT.full(4), 4) == 15
    assert LT.period(LT.full(5), 5) == 31
    assert LT.period(0b10010, 5) == 0  # regresión: antes entraba en bucle infinito


# 3. Cruce de relojes (CDC) — C. Cummings, SNUG 2002: tabla oficial código Gray 0..15 y distancia de Hamming = 1
def test_regla11_cdc_gray_cummings_snug2002():
    expected = [0, 1, 3, 2, 6, 7, 5, 4, 12, 13, 15, 14, 10, 11, 9, 8]
    got = [LX.gray(i) for i in range(16)]
    assert got == expected
    for a, b in zip(got, got[1:] + [got[0]]):
        assert (a ^ b).bit_count() == 1


# 4. Cables que se tocan (bridging wired-AND / wired-OR) — Bushnell & Agrawal, Ch. 4
def test_regla11_bridging_wired_and_or_bushnell_agrawal():
    # Circuito de 2 entradas A, B con dos salidas Y = AND(A, B), Z = OR(A, B)
    circ = LF.read("Y = AND(A, B)\nZ = OR(A, B)")
    # Con A=1, B=0: en circuito sano Y=0, Z=1.
    # Cortocircuito wired-AND entre A y B fuerza A'=B'=0 -> Y=0, Z=0 (detectable en Z!)
    # Cortocircuito wired-OR entre A y B fuerza A'=B'=1 -> Y=1, Z=1 (detectable en Y!)
    base = {"A": 1, "B": 0}
    good = (0, 1)
    eff_and = LB.effect(circ, base, good, LB.Bridge("A", "B", "and"))
    eff_or = LB.effect(circ, base, good, LB.Bridge("A", "B", "or"))
    assert eff_and.outs == (0, 0) and eff_and.seen == 1
    assert eff_or.outs == (1, 1) and eff_or.seen == 1


# 5. Tablas de páginas multinivel — Intel SDM Vol. 3A §4.5 (x86-64: 9-9-9-9-12) & RISC-V Priv. ISA §4.3-4.4 (Sv32: 10-10-12, Sv39: 9-9-9-12)
def test_regla11_page_table_formats_intel_sdm_and_riscv():
    by_key = {f.key: f for f in LW.FORMATS}
    assert by_key["x64"].split == (9, 9, 9, 9) and by_key["x64"].low == 12 and by_key["x64"].entry == 8
    assert by_key["sv32"].split == (10, 10) and by_key["sv32"].low == 12 and by_key["sv32"].entry == 4
    assert by_key["sv39"].split == (9, 9, 9) and by_key["sv39"].low == 12 and by_key["sv39"].entry == 8


# 6. Varias máquinas concurrentes — Lee & Seshia Ch. 6: protocolo 4-fases sin interbloqueo vs interbloqueo clásico (filósofos / AB-BA)
def test_regla11_concurrent_fsms_deadlock_vs_safe():
    by_name = dict(LC.EXAMPLES)
    safe_sys = LC.read(by_name["Petición y acuse"])
    safe_rep = LC.explore(safe_sys)
    assert not safe_rep.dead

    dead_sys = LC.read(by_name["Se esperan para siempre"])
    dead_rep = LC.explore(dead_sys)
    assert dead_rep.dead is not None
