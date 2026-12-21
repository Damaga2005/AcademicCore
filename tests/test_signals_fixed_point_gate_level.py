# SPDX-License-Identifier: MIT
"""Punto fijo de Signals frente al motor digital a nivel de puertas del proyecto (``circuits.digital``).

DigitalLab DL-20 no existe, pero el proyecto sí tiene un simulador lógico por eventos (``DigitalCircuit`` /
``DigitalSimulator``, puertas NOT/AND/OR/XOR/XNOR de retardo cero con ciclos delta). Aquí se describe en puertas
el hardware que materializa ``FIXED_POINT_CONVENTIONS`` y se simula de forma **exhaustiva** dentro de un alcance
finito declarado, comparando bit a bit con el motor de Signals:

* entrada: entero x en complemento a dos de W bits (todas las 2^W combinaciones);
* desplazamiento aritmético de s bits con redondeo (bits de guarda G, pegajoso S, LSB L y signo):
  floor → +0; truncation → +signo·(G ∨ S); nearest_even → +G·(S ∨ L); nearest_away → +G·(¬signo ∨ S),
  incrementador de acarreo en cadena sobre W − s + 1 bits (con extensión de signo, sin desbordar);
* reducción a B bits: wrap = bits bajos; saturate = multiplexor hacia max/min si los bits altos no son copia
  del signo; bandera de desbordamiento = OR de XOR con el signo.

Se compara con ``fixed_point_dsp._round_shift`` + ``_apply_overflow`` (la etapa de salida del FIR entero) y con
la entrada pública ``quantize_fixed_point(x / 2^(F+s), FixedPointFormat(B, F))``.

Alcance exhaustivo: W = 8 con s ∈ {1, 2, 3} y B ∈ {3, 5, W − s + 1}, y W = 10 con s = 2, B = 6;
4 redondeos × 2 desbordamientos. Fuera de ese alcance no se afirma nada por esta prueba. El modelo de puertas
es una descripción escrita aquí; es independiente del motor (otra formulación, otro simulador), no una
síntesis HDL ni hardware real.
"""
from __future__ import annotations

from decimal import Decimal as D
from fractions import Fraction

import pytest

from academic_core.domain.circuits.digital import (
    DigitalCircuit,
    DigitalComponent,
    DigitalSimulator,
    GateKind,
    LogicState,
    PatternStimulus,
)
from academic_core.domain.signals.fixed_point_dsp import (
    FIXED_POINT_CONVENTIONS,
    FixedPointFormat,
    _apply_overflow,
    _round_shift,
    quantize_fixed_point,
)

L0, H1 = LogicState.LOW, LogicState.HIGH


class _Builder:
    def __init__(self):
        self.c = DigitalCircuit()
        self.n = 0
        self.c.add_net("ZERO", L0)

    def net(self, name=None):
        self.n += 1
        nid = name or f"n{self.n}"
        self.c.add_net(nid, L0)
        return nid

    def gate(self, kind, *ins):
        if kind is not GateKind.NOT and len(ins) == 1:
            ins = (ins[0], "ZERO") if kind in (GateKind.OR, GateKind.XOR) else (ins[0], ins[0])
        out = self.net()
        self.c.add_component(DigitalComponent(f"g{self.n}", kind, tuple(ins), out))
        return out

    def NOT(self, a):
        return self.gate(GateKind.NOT, a)

    def AND(self, *a):
        return self.gate(GateKind.AND, *a)

    def OR(self, *a):
        return self.gate(GateKind.OR, *a)

    def XOR(self, *a):
        return self.gate(GateKind.XOR, *a)


def build_quantizer(w: int, s: int, b: int, rounding: str, overflow: str):
    """Circuito de puertas: x[W] → round-shift s → B bits. Devuelve (circuito, nets x, nets salida, net ovf)."""
    g = _Builder()
    x = [g.net(f"x{i}") for i in range(w)]
    sign = x[w - 1]
    q = x[s:] + [sign]                       # desplazamiento aritmético + 1 bit de extensión de signo
    guard = x[s - 1]
    sticky = g.OR(*x[: s - 1]) if s > 1 else "ZERO"
    lsb = x[s]
    if rounding == "floor":
        inc = "ZERO"
    elif rounding == "truncation":
        inc = g.AND(sign, g.OR(guard, sticky))
    elif rounding == "nearest_even":
        inc = g.AND(guard, g.OR(sticky, lsb))
    elif rounding == "nearest_away":
        inc = g.AND(guard, g.OR(g.NOT(sign), sticky))
    else:
        raise AssertionError(rounding)
    r, carry = [], inc                       # incrementador de acarreo en cadena
    for qi in q:
        r.append(g.XOR(qi, carry))
        carry = g.AND(qi, carry)
    wr = len(r)
    rs = r[wr - 1]
    if b < wr:
        ovf = g.OR(*[g.XOR(r[j], rs) for j in range(b - 1, wr - 1)])
    else:
        ovf = "ZERO"
    if overflow == "wrap":
        out = r[:b]
    else:
        nov = g.NOT(ovf)
        sat = [g.NOT(rs)] * (b - 1) + [rs]   # max = 0111…, min = 1000…
        out = [g.OR(g.AND(r[i], nov), g.AND(sat[i], ovf)) for i in range(b)]
    return g.c, x, out, ovf


def simulate_all(w: int, s: int, b: int, rounding: str, overflow: str):
    """Aplica las 2^W entradas en t = 1, 2, … y lee la salida tras los ciclos delta de cada instante."""
    circuit, x, out, ovf = build_quantizer(w, s, b, rounding, overflow)
    values = list(range(-(1 << (w - 1)), 1 << (w - 1)))
    for i, net in enumerate(x):
        states = tuple(H1 if (v >> i) & 1 else L0 for v in values)
        circuit.add_stimulus(PatternStimulus(f"s_{net}", net, D(1), D(1), states))
    sim = DigitalSimulator(circuit)
    results = []
    for k, v in enumerate(values, start=1):
        sim.run_until(D(k))
        bits = [int(circuit.state(n)) for n in out]
        code = sum(bit << i for i, bit in enumerate(bits))
        if bits[-1]:
            code -= 1 << b
        results.append((v, code, bool(int(circuit.state(ovf))) if ovf != "ZERO" else False))
    return results


CONFIGS = [(8, s, b) for s in (1, 2, 3) for b in sorted({3, 5, 8 - s + 1})] + [(10, 2, 6)]
MODES = FIXED_POINT_CONVENTIONS["rounding"]
OVERFLOWS = FIXED_POINT_CONVENTIONS["overflow"]


@pytest.mark.parametrize("overflow", OVERFLOWS)
@pytest.mark.parametrize("rounding", MODES)
@pytest.mark.parametrize("w,s,b", CONFIGS)
def test_gate_level_quantizer_matches_signals_engine_exhaustively(w, s, b, rounding, overflow):
    fmt_int = FixedPointFormat(total_bits=b, frac_bits=0)
    frac = min(b, 2)
    fmt_q = FixedPointFormat(total_bits=b, frac_bits=frac)
    for v, code, ovf in simulate_all(w, s, b, rounding, overflow):
        # etapa de salida del FIR entero (desplazamiento + desbordamiento)
        exp_code, exp_ovf = _apply_overflow(_round_shift(v, s, rounding), fmt_int, overflow)
        assert (code, ovf) == (exp_code, exp_ovf), (v, w, s, b, rounding, overflow)
        # entrada pública: el mismo x leído como valor diádico con s bits fraccionarios de más
        val = float(Fraction(v, 1 << (frac + s)))
        got = quantize_fixed_point(val, fmt_q, rounding=rounding, overflow=overflow)
        assert (got.code, got.overflowed) == (code, ovf), (v, val, rounding, overflow)


def test_gate_model_is_not_vacuous():
    """Un modelo de puertas con otra regla de redondeo debe discrepar del motor en algún punto."""
    res = simulate_all(8, 2, 7, "floor", "wrap")
    assert any(code != _apply_overflow(_round_shift(v, 2, "nearest_even"), FixedPointFormat(7, 0), "wrap")[0]
               for v, code, _ in res)
    assert len(res) == 256 and {v for v, *_ in res} == set(range(-128, 128))
