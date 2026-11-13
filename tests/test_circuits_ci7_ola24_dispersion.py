# SPDX-License-Identifier: MIT
"""CI-7 ola 24 (§8.9.1): dispersión de un Monte Carlo (parámetro frente a observable).

Oráculos que no son el código probado:

* pendiente y ordenada: mínimos cuadrados con `Fraction` (exactos);
  ``r² = Sxy²/(Sxx·Syy)`` con `Fraction` (exacto; ``r`` lleva una raíz);
* ``statistics.correlation`` y ``statistics.linear_regression`` (float);
* el intervalo de Fisher con `mpmath` (``atanh``/``tanh``);
* en la página: ``V(n2) = 5·R2/(R1 + R2)`` exacto en **cada** iteración con los
  R muestreados que dan las sondas de parámetro (comprueba que los pares
  están alineados por iteración); y la estadística de primer orden del
  divisor (``r = −1/√2``, pendiente ``−5/4000`` V/Ω) con la tolerancia
  declarada (3 errores típicos con n = 200).
"""

from __future__ import annotations

import os
import random
import statistics
from decimal import Decimal
from fractions import Fraction
from types import SimpleNamespace as NS

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import mpmath
import pytest

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.dispersion_mc import (
    AVISO_PENDIENTE,
    dispersion,
    texto_dispersion,
)

D = Decimal


@pytest.fixture(autouse=True)
def _precision_mpmath():
    # otros ficheros cambian mpmath.mp.dps al importarse: aquí se fija en cada prueba
    with mpmath.workdps(50):
        yield


def _datos(semilla, n=60, pendiente="0.37", ruido=True):
    azar = random.Random(semilla)
    xs = [D(azar.randint(-5000, 5000)) / 100 for _ in range(n)]
    ys = [D(pendiente) * x + D(3) + (D(azar.randint(-300, 300)) / 100 if ruido else 0)
          for x in xs]
    return xs, ys


def _f(x):
    return Fraction(str(x))


@pytest.mark.parametrize("semilla", range(5))
def test_recta_y_r2_exactos_con_fraction(semilla):
    xs, ys = _datos(semilla)
    d = dispersion(xs, ys)
    fx, fy = [_f(x) for x in xs], [_f(y) for y in ys]
    n = len(fx)
    mx, my = sum(fx) / n, sum(fy) / n
    sxx = sum((x - mx) ** 2 for x in fx)
    syy = sum((y - my) ** 2 for y in fy)
    sxy = sum((x - mx) * (y - my) for x, y in zip(fx, fy))
    assert abs(_f(d.pendiente) - sxy / sxx) < Fraction(1, 10**35)
    assert abs(_f(d.ordenada) - (my - sxy / sxx * mx)) < Fraction(1, 10**35)
    assert abs(_f(d.r2) - sxy ** 2 / (sxx * syy)) < Fraction(1, 10**35)
    assert (d.r > 0) == (sxy > 0)
    # oráculo independiente en coma flotante
    fl = statistics.linear_regression([float(x) for x in xs], [float(y) for y in ys])
    assert abs(float(d.pendiente) - fl.slope) < 1e-12
    assert abs(float(d.r) - statistics.correlation([float(x) for x in xs],
                                                   [float(y) for y in ys])) < 1e-12
    assert d.recta[0][0] == min(xs) and d.recta[1][0] == max(xs)
    b, a = sxy / sxx, my - sxy / sxx * mx
    for (px, py) in d.recta:                    # los extremos están sobre la recta
        assert abs(_f(py) - (a + b * _f(px))) < Fraction(1, 10**34)


@pytest.mark.parametrize("n", [4, 10, 200])
def test_intervalo_de_fisher_contra_mpmath(n):
    xs, ys = _datos(11, n)
    d = dispersion(xs, ys)
    r = mpmath.mpf(str(d.r))
    z = mpmath.atanh(r)
    dz = mpmath.mpf("1.959963984540054") / mpmath.sqrt(n - 3)
    assert abs(mpmath.mpf(str(d.r_intervalo[0])) - mpmath.tanh(z - dz)) < mpmath.mpf("1e-35")
    assert abs(mpmath.mpf(str(d.r_intervalo[1])) - mpmath.tanh(z + dz)) < mpmath.mpf("1e-35")
    assert d.r_intervalo[0] < d.r < d.r_intervalo[1]


def test_recta_exacta_r_uno_sin_intervalo():
    xs, ys = _datos(2, 20, pendiente="-2.5", ruido=False)
    d = dispersion(xs, ys)
    assert d.pendiente == D("-2.5") and d.ordenada == 3
    assert d.r == -1 and d.r2 == 1 and d.r_intervalo == ()


def test_los_pares_con_fallo_se_omiten_y_cuentan():
    xs, ys = _datos(3, 30)
    xs2 = list(xs) + [None, D(1)]
    ys2 = list(ys) + [D(2), None]
    d = dispersion(xs2, ys2)
    ref = dispersion(xs, ys)
    assert d.n == 30 and d.omitidos == 2
    assert d.pendiente == ref.pendiente and d.r == ref.r
    assert any("fallo" in a for a in d.avisos)


@pytest.mark.parametrize("xs, ys, aviso, con_recta", [
    ([D(1)] * 5, [D(i) for i in range(5)], "x no varía", False),
    ([D(i) for i in range(5)], [D(7)] * 5, "y no varía", True),
    ([D(1)], [D(2)], "un solo par", False),
    ([None, None], [D(1), D(2)], "ningún par", False),
])
def test_casos_degenerados(xs, ys, aviso, con_recta):
    d = dispersion(xs, ys)
    assert any(aviso in a for a in d.avisos)
    assert d.r is None and (d.recta != ()) == con_recta
    if con_recta:
        assert d.pendiente == 0


def test_tres_pares_r_sin_intervalo():
    d = dispersion([D(0), D(1), D(2)], [D(0), D(1), D(3)])
    assert d.r is not None and d.r_intervalo == ()


@pytest.mark.parametrize("xs, ys, mensaje", [
    ([D(1), D(2)], [D(1)], "2 valores de x y 1 de y"),
    ([D("NaN"), D(1)], [D(1), D(2)], "no finitos"),
    ([D(1), D(2)], [D("Infinity"), D(2)], "no finitos"),
])
def test_rechazos(xs, ys, mensaje):
    with pytest.raises(EntradaInvalida, match=mensaje):
        dispersion(xs, ys)


def test_texto():
    d = dispersion(*_datos(4, 40, pendiente="-0.5"))
    t = texto_dispersion(d, "R1", "V")
    assert "V ≈" in t and "− " in t and "·R1" in t and AVISO_PENDIENTE in t
    assert "ningún par" in texto_dispersion(dispersion([], []))


# ---------------------------------------------------------------------------
# vista y página
# ---------------------------------------------------------------------------

def test_la_vista_pinta_puntos_recta_y_cambia_de_eje(qtbot):
    from academic_core.ui.dispersion import DispersionPlot
    v = DispersionPlot()
    qtbot.addWidget(v)
    xs, ys = _datos(5, 50)
    zs = [D(i) for i in range(50)]
    v.fijar(NS(values=tuple(ys), unit_label="V"),
            {"A": NS(values=tuple(xs), unit_label="ohm"),
             "B": NS(values=tuple(zs), unit_label="")}, "V(n2)")
    assert [c.nombre for c in v.grafica.curvas] == ["iteraciones", "mínimos cuadrados"]
    assert v.grafica.curvas[0].estilo == "puntos"
    assert v.grafica.curvas[0].puntos == tuple(zip(xs, ys))
    assert "·A" in v.etiqueta.text()
    v.eje_x.setCurrentIndex(1)
    assert v.grafica.curvas[0].puntos == tuple(zip(zs, ys))
    assert "·B" in v.etiqueta.text()
    # al volver a fijar se conserva el eje elegido
    v.fijar(NS(values=tuple(ys), unit_label="V"),
            {"A": NS(values=tuple(xs), unit_label=""),
             "B": NS(values=tuple(zs), unit_label="")})
    assert v.eje_x.currentText() == "B"


def test_la_vista_dice_si_las_longitudes_no_casan(qtbot):
    from academic_core.ui.dispersion import DispersionPlot
    v = DispersionPlot()
    qtbot.addWidget(v)
    v.fijar(NS(values=(D(1), D(2)), unit_label=""), {"x": NS(values=(D(1),), unit_label="")})
    assert v.dispersion is None and "1 valores de x y 2 de y" in v.etiqueta.text()
    v.fijar(NS(values=(D(1),), unit_label=""), {})
    assert "sin magnitud" in v.etiqueta.text()


@pytest.fixture
def panel(qtbot, tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path)
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.simulation import SimulationPanel
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    p = SimulationPanel(app)
    qtbot.addWidget(p)
    return p


def test_la_pagina_pinta_la_dispersion_alineada_por_iteracion(panel):
    assert panel.dispersion.isHidden()
    res = panel._execute("MONTE_CARLO", "", None, None)
    panel._on_result(res)
    assert not panel.dispersion.isHidden() and not panel.histograma.isHidden()
    lect = {r.key: r.data for r in res[0].run.readings}
    v, r1, r2 = lect["mc"].values, lect["mc_R1"].values, lect["mc_R2"].values
    assert len(v) == len(r1) == len(r2) == 200
    for vi, a, b in zip(v, r1, r2):                   # V = 5·R2/(R1+R2) en cada iteración
        assert abs(_f(vi) - 5 * _f(b) / (_f(a) + _f(b))) < Fraction(1, 10**30)
    d = panel.dispersion.dispersion
    assert [panel.dispersion.eje_x.itemText(i) for i in range(2)] == ["R1", "R2"]
    assert d.n == 200 and d.puntos == tuple(zip(r1, v))
    # primer orden: r = −1/√2 (σ_r ≈ (1 − r²)/√n ≈ 0,035) y b = −5/4000 V/Ω
    # (error típico ≈ |b|/√n); tolerancia de 3 errores típicos
    assert abs(float(d.r) + 2 ** -0.5) < 3 * 0.5 / 200 ** 0.5
    assert abs(float(d.pendiente) + 5 / 4000) < 3 * (5 / 4000) / 200 ** 0.5
    panel.dispersion.eje_x.setCurrentIndex(1)
    assert panel.dispersion.dispersion.pendiente > 0          # R2 sube V(n2)
    assert "V(n2) ≈" in panel.dispersion.etiqueta.text()
    panel._on_result(panel._execute("DC_SWEEP", "", None, None))
    assert panel.dispersion.isHidden() and panel.histograma.isHidden()
    panel._on_result(panel._execute("OP", "", None, None))
    assert panel.dispersion.isHidden()


def test_un_monte_carlo_con_un_solo_visor_no_ensena_dispersion(panel):
    # p. ej. un Monte Carlo del proyecto con un único observable: histograma sí,
    # dispersión no (no hay con qué cruzarlo)
    from academic_core.domain.circuits.lab.model import SweepData
    res = panel._execute("MONTE_CARLO", "", None, None)
    panel._on_result(res)
    assert not panel.dispersion.isHidden()
    solo = next(r for r in res[0].run.readings if r.key == "mc")
    panel._pintar_barrido(NS(run=NS(readings=(solo,))))
    assert isinstance(solo.data, SweepData)
    assert not panel.histograma.isHidden() and panel.dispersion.isHidden()
