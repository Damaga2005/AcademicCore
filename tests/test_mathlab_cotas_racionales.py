# SPDX-License-Identifier: MIT
"""Cotas racionales rigurosas (ML-24): enclosures exactos sin floats."""

from __future__ import annotations

from fractions import Fraction as F

import pytest

from academic_core.domain.circuits.mathlab.cotas_racionales import (
    GAMMA,
    Enclosure,
    compara,
    e_bounds,
    enclosure,
    ln_bounds,
    pi_bounds,
    phi_bounds,
    sqrt_bounds,
)


def test_raiz_exacta_y_cota():
    assert sqrt_bounds(F(4)).exacto and sqrt_bounds(F(4)).lo == 2
    r = sqrt_bounds(F(2), 8)
    assert r.lo * r.lo <= 2 < r.hi * r.hi
    assert r.hi - r.lo < F(1, 10**7)


def test_arquetipos():
    pi = pi_bounds()
    assert pi.lo <= F(223, 71) and pi.hi >= F(22, 7)
    assert pi.lo < pi.hi
    pi2 = pi_bounds(12)
    assert pi2.lo > pi.lo and pi2.hi < pi.hi
    e = e_bounds()
    assert e.hi < 3
    assert e_bounds(12).hi - e_bounds(12).lo < e.hi - e.lo


def test_phi_ln_gamma():
    p = phi_bounds(12)
    assert p.lo < 1.61803398874989 < p.hi
    centro = float((p.lo + p.hi) / 2)
    assert abs(centro ** 2 - (centro + 1)) < 1e-5
    l = ln_bounds(F(2), 10)
    assert l.lo < (l.lo + l.hi) / 2 < l.hi
    assert abs(float((l.lo + l.hi) / 2) - 0.6931471805599453) < 1e-12
    assert GAMMA.lo < F(57721566495, 10**11) < GAMMA.hi


def test_comparacion_y_parser():
    a, b = enclosure("2*sqrt(2)", 8), enclosure("pi", 8)
    assert compara(a, b, "<") is True
    assert compara(b, a, "<") is False
    # Con poca precisión, √2 y 141421/100000 se solapan: no se decide.
    assert compara(enclosure("sqrt(2)", 2), enclosure("141421/100000", 6), "<") is None
    assert compara(enclosure("1", 6), enclosure("1", 6), "=") is True
    assert compara(enclosure("1", 6), enclosure("2", 6), "!=") is True


def test_parser_rechaza_formas_fuera():
    with pytest.raises(ValueError):
        enclosure("2^t", 6)
    with pytest.raises(ValueError):
        enclosure("sqrt(-1)", 6)
    with pytest.raises(ValueError):
        enclosure("ln(0)", 6)


def test_enclosure_rechaza_invertido():
    with pytest.raises(ValueError):
        Enclosure(F(2), F(1))
