# SPDX-License-Identifier: MIT
"""CI-7 (ola 7): la curva de Nyquist.

La trayectoria sale del Bode que la corrida ya trae (magnitud y fase ✓): no
hace falta otro motor ✓.  El oráculo es la **propiedad del módulo** ✓:
``|H| = 10^(dB/20)`` ✓ y ``H = |H|·(cos φ + j sin φ)`` ✓ — comprobado contra
esa cuenta a mano ✓.
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from decimal import Decimal

import pytest

from academic_core.domain.engineering.circuits.nyquist import (
    nyquist_desde_bode,
    puntos_nyquist,
)
from academic_core.domain.engineering.lab.model import BodeData, BodePointData


def _bode(puntos=((10, Decimal(0), Decimal(0)),
                   (1000, Decimal(-20), Decimal("1.5707963267948966")))):
    return BodeData(tuple(
        BodePointData(Decimal(f), db, None, fase) for f, db, fase in puntos),
        None, None, None, "prueba")


def test_los_puntos_salen_del_bode():
    # Con 0 dB y 0 rad, H = 1 (todo real) ✓.
    puntos = puntos_nyquist(_bode())
    assert len(puntos) == 2
    assert abs(puntos[0].re - Decimal(1)) < Decimal("1e-12")
    assert abs(puntos[0].im) < Decimal("1e-12")


def test_el_punto_se_calcula_a_mano():
    # Con -20 dB: |H| = 10^(-1) = 0,1; con fase 90 grados: H = j*0,1 ✓.
    puntos = puntos_nyquist(_bode())
    segundo = puntos[1]
    assert abs(segundo.re) < Decimal("1e-12")
    assert abs(segundo.im - Decimal("0.1")) < Decimal("1e-9")


def test_los_puntos_sin_datos_se_saltan():
    datos = BodeData((BodePointData(Decimal(10), None, None, None),
                       BodePointData(Decimal(100), Decimal(0), None, None)),)
    assert puntos_nyquist(datos) == ()


def test_el_punto_de_partida_es_el_primero():
    resultado = nyquist_desde_bode(_bode())
    assert resultado.inicio is not None
    assert resultado.inicio == (resultado.puntos[0].re, resultado.puntos[0].im)


def test_el_critico_es_el_menos_uno():
    resultado = nyquist_desde_bode(_bode())
    assert resultado.critico == (Decimal(-1), Decimal(0))


# --------------------------------------------------------------------------- #
# La vista
# --------------------------------------------------------------------------- #

@pytest.fixture()
def nyquist(qtbot):
    from academic_core.ui.nyquist import NyquistPlot
    w = NyquistPlot()
    qtbot.addWidget(w)
    return w


def test_la_vista_pinta_la_trayectoria_y_los_marcadores(nyquist):
    nyquist.fijar(nyquist_desde_bode(_bode()))
    assert not nyquist.grafica.trazo().vacio
    assert len(nyquist.grafica.curvas) == 1
    # los dos marcadores: el -1 critico y el punto de arranque ✓
    etiquetas = [m.etiqueta for m in nyquist.grafica.marcadores]
    assert "−1" in etiquetas
    assert "ω→0" in etiquetas


def test_la_vista_resume_la_trayectoria(nyquist):
    nyquist.fijar(nyquist_desde_bode(_bode()))
    texto = nyquist.etiqueta.text()
    assert "2 puntos" in texto
    assert "empieza en" in texto


def test_sin_puntos_se_dice(nyquist):
    from academic_core.domain.engineering.circuits.nyquist import ResultadoNyquist
    nyquist.fijar(ResultadoNyquist())
    assert nyquist.grafica.curvas == ()
    assert "sin puntos" in nyquist.etiqueta.text()
