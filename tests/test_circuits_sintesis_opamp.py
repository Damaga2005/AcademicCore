# SPDX-License-Identifier: MIT
"""L14 (2026-11-09, cuarta tanda): op-amps reales (A0, GBW) en la síntesis.

Oráculos **a mano** (no usan el MNA del motor), en racionales exactos:

* seguidor: H = A/(1 + A) con A(s) = A0/(1 + s·A0/GBW);
* Sallen-Key de ganancia 1 (de `materializa`, Q = 5): con el op-amp en seguidor
  v_o = k·v_b, k = A/(1 + A); nudos a (R1-R2-C1) y b (R2-C2-«+»):
  b·sC2 = (a − b)/R2 → a = b(1 + sR2C2);
  (v_in − a)/R1 + (b − a)/R2 + (k·b − a)·sC1 = 0 → b y v_o = k·b;
* solo A0 (sin GBW): k = A0/(1 + A0) constante.
* propiedades: A0 → ∞ tiende al ideal; la sensibilidad a tolerancias con op-amp
  real sigue siendo exacta (Möbius en cada R, C) y las R y C internas del
  macromodelo no llevan tolerancia.

No cubre: saturación, slew rate, offset, impedancias finitas, segundo polo.
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction as F

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import bode as B
from academic_core.domain.circuits.circuits import sintesis as S
from academic_core.domain.circuits.circuits import sintesis_opamp as SO
from academic_core.domain.circuits.circuits import sintesis_tolerancias as ST
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.math.rational import RationalComplex as RC
from academic_core.domain.circuits.units import parse_quantity as q

UNO = RC.one()
WS = (F(100), F(1000), F(3000), F(100000))


def _r(x) -> RC:
    return RC(F(x), F(0))


def _a(s: RC, a0, gbw) -> RC:
    a0 = _r(a0)
    return a0 if gbw is None else a0 / (UNO + s * a0 / _r(gbw))


def seguidor():
    c = Circuit("seg")
    c.add(Component("V1", "V", q("1 V"), {"+": "in", "-": "0"}))
    c.add(Component("O1", "O", None, {"+": "in", "-": "out", "o": "out"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "out", "2": "0"}))
    return c


@pytest.mark.parametrize("a0,gbw", [(F(10 ** 5), F(2 * 10 ** 6)), (F(1000), F(10 ** 4)),
                                    (F(200), None)])
def test_seguidor_a_mano(a0, gbw):
    e = SO.efecto_opamp(seguidor(), "out", a0, gbw, WS)
    assert e.exacto
    for w, h in zip(WS, e.real):
        a = _a(RC(F(0), w), a0, gbw)
        assert h == a / (UNO + a)                       # igualdad exacta
    assert all(h == UNO for h in e.ideal)
    assert all(d < 0 for d in e.desvio_db)              # |A/(1+A)| < 1


def _sk():
    h = B.FormaBode(F(1), (B.Esquina(F(1000), 2, False, F(5)),))
    return S.materializa(h)


def _valor(m, ref):
    return F(next(Decimal(c.value.to_base()) for c in m.circuito.components if c.ref == ref))


@pytest.mark.parametrize("a0,gbw", [(F(10 ** 5), F(2 * 10 ** 6)), (F(100), F(10 ** 5)),
                                    (F(50), None)])
def test_sallen_key_contra_las_ecuaciones_de_nudos_a_mano(a0, gbw):
    m = _sk()
    r1, r2, c1, c2 = (_valor(m, x) for x in ("R1", "R2", "C1", "C2"))
    e = SO.efecto_opamp(m.circuito, m.salida, a0, gbw, WS)
    for w, h in zip(WS, e.real):
        s = RC(F(0), w)
        a = _a(s, a0, gbw)
        k = a / (UNO + a)
        den = ((UNO + s * _r(r2 * c2)) * (_r(1 / r1 + 1 / r2) + s * _r(c1))
               - _r(1 / r2) - k * s * _r(c1))
        assert h == k * (_r(1 / r1) / den), w          # igualdad exacta
    # el pico de Q = 5 es sensible al op-amp: con A0 = 50 se nota a ω0
    if gbw is None:
        assert abs(e.desvio_db[1]) > Decimal("0.1")


def test_con_a0_enorme_tiende_al_ideal():
    m = _sk()
    e = SO.efecto_opamp(m.circuito, m.salida, F(10 ** 15), F(10 ** 20), WS)
    assert e.peor_db < Decimal("1e-8")
    assert all(abs(f) < Decimal("1e-8") for f in e.desvio_fase)
    e2 = SO.efecto_opamp(m.circuito, m.salida, F(10 ** 3), F(10 ** 6), WS)
    assert e2.peor_db > e.peor_db


def test_tolerancias_con_opamp_real():
    m = _sk()
    tol = {"R": F(1, 100), "C": F(1, 20)}
    ideal = ST.sensibilidad_tolerancias(m.circuito, m.salida, tol, WS)
    real = ST.sensibilidad_tolerancias(m.circuito, m.salida, tol, WS, opamp=(F(100), F(10 ** 5)))
    # mismas R y C del diseño, ninguna interna del macromodelo
    assert set(real.sensibilidades) == set(ideal.sensibilidades) == {"R1", "R2", "C1", "C2"}
    assert real.nominal != ideal.nominal
    assert any("op-amps reales" in n for n in real.comprobaciones)
    # la sensibilidad exacta contra el cociente incremental exacto (Möbius: el de
    # tres puntos es exacto; aquí se comprueba solo el orden de la derivada)
    x0 = _valor(m, "R1")
    circ, _, _ = SO.con_opamp_real(m.circuito, F(100), F(10 ** 5))
    e = F(1, 10 ** 12)
    (hp,) = ST._h_en(circ, m.salida, {"R1": x0 * (1 + e)}, (F(1000),))
    (hm,) = ST._h_en(circ, m.salida, {"R1": x0 * (1 - e)}, (F(1000),))
    (h0,) = ST._h_en(circ, m.salida, {}, (F(1000),))
    aprox = (hp - hm) / (h0 * _r(2 * e))
    s = real.sensibilidades["R1"][1]
    dif = (aprox - s).squared_modulus()
    assert dif < F(1, 10 ** 18) * max(s.squared_modulus(), F(1)), (aprox, s)
    _, _, internos = SO.con_opamp_real(m.circuito, F(100), F(10 ** 5))
    assert internos == {"E1", "E2", "R3", "C3"}
    with pytest.raises(EntradaInvalida, match="R3"):
        ST.sensibilidad_tolerancias(m.circuito, m.salida, {"R3": F(1, 100)}, WS,
                                    opamp=(F(100), F(10 ** 5)))


def test_entradas_invalidas():
    with pytest.raises(EntradaInvalida, match="float"):
        SO.con_opamp_real(seguidor(), 1e5, None)
    with pytest.raises(EntradaInvalida, match="A0 > 0"):
        SO.con_opamp_real(seguidor(), F(0), None)
    with pytest.raises(EntradaInvalida, match="GBW > 0"):
        SO.con_opamp_real(seguidor(), F(10), F(-1))
    with pytest.raises(EntradaInvalida, match="decimal finito"):
        SO.con_opamp_real(seguidor(), F(1, 3), None)
    sin = Circuit("r")
    sin.add(Component("V1", "V", q("1 V"), {"+": "in", "-": "0"}))
    sin.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "0"}))
    with pytest.raises(EntradaInvalida, match="no tiene op-amps"):
        SO.con_opamp_real(sin, F(10), None)


def test_a0_entre_gbw_no_decimal_va_redondeado_y_se_dice():
    c, exacto, _ = SO.con_opamp_real(seguidor(), F(10), F(3))
    assert not exacto
    e = SO.efecto_opamp(seguidor(), "out", F(10), F(3), WS)
    assert not e.exacto and "50 cifras" in e.comprobaciones[0]
