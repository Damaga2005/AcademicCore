# SPDX-License-Identifier: MIT
"""CI-2 ola 5 (§4.9): RPS con convenio declarado y sello.

El motor AC resuelve; aquí se comprueba el convenio, la física (divisor
capacitivo a mano) y la resonancia (fase cero en f0). Sin no lineales.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.fasores import solve_fasorial
from academic_core.domain.circuits.circuits.pasos import Traza
from academic_core.domain.circuits.units import parse_quantity as q


def comp(ref, tipo, valor, pines):
    if valor is None:
        return Component(ref, tipo, None, pines)
    return Component(ref, tipo, q(valor), pines)


def rc():
    c = Circuit("rc")
    c.add(comp("V1", "V", "10 V", {"+": "n1", "-": "0"}))
    c.add(comp("R1", "R", "1 kohm", {"1": "n1", "2": "n2"}))
    c.add(comp("C1", "C", "1 uF", {"1": "n2", "2": "0"}))
    return c


def test_divisor_capacitivo_a_mano():
    inf = solve_fasorial(rc(), "1 kHz", "pico", Traza())
    assert inf.sello is not None and inf.sello.ok
    mod, fase = inf.tensiones["n2"]
    # |V| = 10·159.15/1012.6, fase = −atan(1000/159.15)
    assert abs(mod - Decimal("1.5717672547758984")) < Decimal("1e-9")
    assert abs(fase - Decimal("-1.4129651365067378")) < Decimal("1e-9")


def test_eficaz_entre_raiz_de_dos():
    pico = solve_fasorial(rc(), "1 kHz", "pico", Traza())
    ef = solve_fasorial(rc(), "1 kHz", "eficaz", Traza())
    mp, me = pico.tensiones["n2"][0], ef.tensiones["n2"][0]
    assert abs(mp / me - Decimal(2).sqrt()) < Decimal("1e-9")


def test_potencia_se_conserva_en_numeros():
    inf = solve_fasorial(rc(), "1 kHz", "pico", Traza())
    pr = inf.potencias["R1"][0]
    pv = inf.potencias["V1"][0]
    assert pr > 0 and pv < 0 and abs(pr + pv) < Decimal("1e-12") + abs(
        inf.potencias["C1"][0])


def test_resonancia_serie_fase_cero():
    c = Circuit("rlc")
    c.add(comp("V1", "V", "1 V", {"+": "n1", "-": "0"}))
    c.add(comp("R1", "R", "10 ohm", {"1": "n1", "2": "n2"}))
    c.add(comp("L1", "L", "10 mH", {"1": "n2", "2": "n3"}))
    c.add(comp("C1", "C", "100 nF", {"1": "n3", "2": "0"}))
    # f0 = 1/(2π√(LC)) ≈ 5032.92 Hz
    inf = solve_fasorial(c, "5032.921 Hz", "pico", Traza())
    _m, fase = inf.corrientes["R1"]
    assert abs(fase) < Decimal("1e-3")


def test_diodo_sin_modelo_en_ac_se_niega_por_la_entrada():
    """2026-11-08 (L2): un diodo ya no se rehúsa por ser no lineal (va por pequeña
    señal, `test_circuits_fasores_no_lineales.py`); sin `Is`, `n`, `Vt` no hay punto
    de trabajo y se rehúsa por la entrada."""
    c = rc()
    c.add(comp("D1", "D", None, {"A": "n2", "K": "0"}))
    with pytest.raises(EntradaInvalida) as exc:
        solve_fasorial(c, "1 kHz", "pico", Traza())
    assert "Is" in str(exc.value)


def test_frecuencia_mala_se_niega():
    with pytest.raises(EntradaInvalida):
        solve_fasorial(rc(), "5 V", "pico", Traza())


def test_determinista_y_con_fases():
    a = solve_fasorial(rc(), "1 kHz", "pico", Traza())
    b = solve_fasorial(rc(), "1 kHz", "pico", Traza())
    assert a.digest == b.digest
    fases = [p.fase for p in a.traza.pasos]
    for f in ("ASSUME", "FORMULATE", "VERIFY", "RESULT"):
        assert f in fases
