# SPDX-License-Identifier: MIT
"""CI-7 reverificación (2026-10-31): T8-8 y T8-9 de §8.16.

* T8-8: el voltímetro de 10 MΩ en un punto de R_th = 1 MΩ mide −9,1 %. Lo
  calcula `instrumentos.calc_intrusismo` (calculadora de CI-8); el oráculo
  es la fórmula cerrada −R_th/(R_th + R_v). El multímetro **del laboratorio
  virtual** no carga el circuito: eso sigue sin hacer (gate CI-7, §5).
* T8-9: la exportación CSV de `ui/plot.py` se vuelve a leer y da los mismos
  números, también con comas y comillas en el nombre de la curva (antes
  partían la fila: defecto corregido).
"""

from __future__ import annotations

import csv
import io
import os
from decimal import Decimal
from fractions import Fraction

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.mark.parametrize("rth, rv", [("1 Mohm", "10 Mohm"), ("100 kohm", "1 Mohm"),
                                     ("47 kohm", "10 Mohm")])
def test_t8_8_voltimetro_con_carga(rth, rv):
    from academic_core.domain.circuits.circuits.instrumentos import calc_intrusismo
    from academic_core.domain.circuits.units import parse_quantity as q
    r = calc_intrusismo("voltimetro", "1 V", rth, rv)
    a, b = q(rth).to_base(), q(rv).to_base()
    esperado = -Fraction(a) / (Fraction(a) + Fraction(b))
    obtenido = r.valor["error_relativo"]
    assert abs(obtenido - Decimal(esperado.numerator) / esperado.denominator) < Decimal("1e-20")
    if rth == "1 Mohm":
        assert abs(obtenido * 100 - Decimal("-9.1")) <= Decimal("0.1")   # aceptación T8-8


@pytest.mark.parametrize("nombre", ["V(out)", "V(out), medida", 'dice "hola"', "a\tb"])
def test_t8_9_csv_vuelve_a_leerse_igual(qtbot, nombre):
    from academic_core.ui.plot import Curva, Ejes, PlotWidget
    w = PlotWidget()
    qtbot.addWidget(w)
    puntos = ((Decimal("0"), Decimal("1.000000000000000000001")),
              (Decimal("1e-9"), Decimal("-3.5")), (Decimal("2.5"), Decimal("1E+6")))
    w.fijar(Ejes(), (Curva(nombre=nombre, puntos=puntos), Curva(nombre="otra", puntos=puntos)))
    filas = list(csv.reader(io.StringIO(w.a_csv())))
    assert filas[0] == ["x", "curva", "y"]
    leidas = [(Decimal(x), c, Decimal(y)) for x, c, y in filas[1:]]
    assert leidas == [(x, nombre, y) for x, y in puntos] + [(x, "otra", y) for x, y in puntos]
