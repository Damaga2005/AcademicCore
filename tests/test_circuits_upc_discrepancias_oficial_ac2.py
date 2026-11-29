# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""Discrepancias motor-vs-oficial de ``test_circuits_ac2_upc_garcia.py`` como ``xfail`` estricto (regla 11).

Examen A, problema 2 (Bode de T(s) = (s+200)/(s^2+50 s+25e4)): se pasa por ``circuits.bode`` y se compara con lo impreso en la
solucion manuscrita (autoria de la letra NO comprobada; ver el original). ``xfail(strict=True)``.
NO MEDIBLE (no se convierte): C-i2 (examen C): el corchete de i_L2(0) se corta en el borde del escaneo; no hay cifra legible.
"""
from __future__ import annotations

from fractions import Fraction as F

import pytest

from tests import test_circuits_ac2_upc_garcia as T

B, FORMA = T.B, T.FORMA_A2
CATALOGO = []


def disc(clave, oficial, motor):
    def deco(fn):
        CATALOGO.append((clave, oficial, motor))
        # raises=AssertionError (2026-11-29): un error de otro tipo (un nombre que ya no existe, una
        # entrada rechazada) NO cuenta como «la discrepancia sigue»: falla la prueba
        return pytest.mark.xfail(strict=True, raises=AssertionError,
                                 reason=f"DISCREPANCIA {clave}: oficial {oficial}; {motor}")(fn)
    return deco


@disc("A-fase", "C = -90 grados en w = 2000 rad/s", "motor B.fase_asintotica = -54,2 grados (reparte -90/polo, ignora Q)")
def test_a_fase():
    assert abs(float(B.fase_asintotica(FORMA, F(2000))) - (-90)) < 5


@disc("A-200", "marca -59 dB en w = 200", "motor: asintota + error de esquina = -57,4 dB")
def test_a_200():
    errs = B.errores(FORMA)
    exacto_motor = float(B.magnitud_asintotica(FORMA, F(200))) + float(errs[(F(200), 1, True)][0])
    assert abs(exacto_motor - (-59)) < 0.5


def test_catalogo_cuenta():
    assert len(CATALOGO) == 2
