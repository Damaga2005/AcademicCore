# SPDX-License-Identifier: MIT
"""CI-2 ola 6 (§5, Bode): asíntotas, curva real con error y síntesis.

La asíntota se verifica contra la curva exacta (3 dB en esquina simple) y
la síntesis contra su propia fase; H(s) declara su ambigüedad en vez de
fingir unicidad.
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

import pytest

from academic_core.domain.engineering.circuits import bode as B
from academic_core.domain.engineering.circuits import sintesis as S
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.circuits.pasos import Traza


def test_polo_simple_3db_en_esquina():
    h = B.FormaBode(Fraction(10), (B.Esquina(Fraction(100)),))
    assert B.magnitud_asintotica(h, Fraction(10)) == 20
    mag, _fase = B.magnitud_real(h, Fraction(100))
    assert abs(mag - Decimal("16.9897")) < Decimal("1e-3")  # 20 − 3.01
    errs = B.errores(h)
    (_w, _o, _c), (err, _esp, ok) = next(iter(errs.items()))
    assert ok and abs(err - 3) < Decimal("0.02")


def test_fase_asintotica_reparte_90():
    h = B.FormaBode(Fraction(1), (B.Esquina(Fraction(100)),))
    assert B.fase_asintotica(h, Fraction(10)) == 0
    assert B.fase_asintotica(h, Fraction(1000)) == -90
    assert B.fase_asintotica(h, Fraction(100)) == -45


def test_cero_invierte_pendiente():
    h = B.FormaBode(Fraction(1), (B.Esquina(Fraction(10), cero=True),
                                  B.Esquina(Fraction(1000))))
    m1 = B.magnitud_asintotica(h, Fraction(1000))
    m2 = B.magnitud_asintotica(h, Fraction(10000))
    assert m1 == m2  # +20 − 20: plano después del polo


def test_sintesis_lee_pendientes():
    h = S.sintesis_inversa([(Fraction(10), -20), (Fraction(1000), 20)],
                           Fraction(100), Decimal(20))
    assert h.forma.k == 100
    assert "fase mínima" in h.nota  # sin fase: ambigüedad declarada


def test_sintesis_avisa_si_la_fase_no_cuadra():
    h = S.sintesis_inversa([(Fraction(10), -20)], Fraction(100), Decimal(0),
                           fase_ref=Decimal(0))
    assert "no coincide" in h.nota  # el polo da −90, no 0


def test_sintesis_rechaza_pendiente_rara():
    with pytest.raises(EntradaInvalida):
        S.sintesis_inversa([(Fraction(10), -15)], Fraction(100), Decimal(0))


def test_sketch_rc_con_hipotesis():
    h = S.sintesis_inversa([(Fraction(10), -20)], Fraction(1), Decimal(0))
    etapas = S.sketch_rc(h)
    assert any("RC a masa" in e for e in etapas)
    assert any("hipótesis" in e for e in etapas)


def test_traza_y_determinismo():
    t = Traza()
    B.errores(B.FormaBode(Fraction(10), (B.Esquina(Fraction(100)),)), t)
    assert any(p.metodo == "BODE" for p in t.pasos)
