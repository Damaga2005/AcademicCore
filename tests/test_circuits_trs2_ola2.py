# SPDX-License-Identifier: MIT
"""TR-S-2 ola 2: regla de Mason sobre el grafo de flujo de señal."""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from fractions import Fraction

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits import diagrama_bloques as db
from academic_core.domain.engineering.circuits import simbolico as S
from academic_core.domain.engineering.units import parse_quantity as q


def _rc():
    c = Circuit("d")
    c.add(Component("V1", "V", q("1 V"), {"+": "i", "-": "0"},
                    parameters={"ac_mag": q("1 V")})),
    c.add(Component("R1", "R", q("1 kohm"), {"1": "i", "2": "o"})),
    c.add(Component("C1", "C", q("1 uF"), {"1": "o", "2": "0"}))
    return c


def test_suma_se_evalua():
    e = S.Suma(S.Valor("a"), S.Valor("b"))
    assert S.evalua(e, {"a": Fraction(2), "b": Fraction(3)}) == Fraction(5)
    assert "a+b" in S.texto(e) or S.texto(e) == "a+b"


def test_mason_rc_coincide_con_el_transformado():
    c = _rc()
    d = db.construye_bloques(c, {})
    T = db.funcion_transferencia(d, "i", "o")
    vals = {"R1": Fraction(1000), "C1": Fraction(1, 1000000), "s": Fraction(8)}
    got = S.evalua(T, vals)
    R = Fraction(1000); C = Fraction(1, 1000000); s = Fraction(8)
    esp = Fraction(1) / (1 + s * R * C)
    assert got == esp


def test_mason_devuelve_expr():
    c = _rc()
    d = db.construye_bloques(c, {})
    T = db.funcion_transferencia(d, "i", "o")
    assert isinstance(T, S.Cociente) or hasattr(T, "izq")


def test_mason_varios_puntos_reales():
    c = _rc()
    d = db.construye_bloques(c, {})
    T = db.funcion_transferencia(d, "i", "o")
    R = Fraction(1000); C = Fraction(1, 1000000)
    for s in (Fraction(1, 80), Fraction(1, 8), Fraction(8), Fraction(800)):
        vals = {"R1": R, "C1": C, "s": s}
        got = S.evalua(T, vals)
        esp = Fraction(1) / (1 + s * R * C)
        assert got == esp


def test_mason_rl():
    c = Circuit("d")
    c.add(Component("V1", "V", q("1 V"), {"+": "i", "-": "0"}, parameters={"ac_mag": q("1 V")})),
    c.add(Component("R1", "R", q("1 kohm"), {"1": "i", "2": "o"})),
    c.add(Component("L1", "L", q("1 mH"), {"1": "o", "2": "0"}))
    d = db.construye_bloques(c, {})
    T = db.funcion_transferencia(d, "i", "o")
    vals = {"R1": Fraction(1000), "L1": Fraction(1, 1000), "s": Fraction(8)}
    got = S.evalua(T, vals)
    R = Fraction(1000); L = Fraction(1, 1000); s = Fraction(8)
    esp = (s * L) / (R + s * L)
    assert got == esp
