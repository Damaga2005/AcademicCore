# SPDX-License-Identifier: MIT
"""CI-7 ola 22 (§8.9.1): histograma de Monte Carlo con normal, percentiles y yield.

Oráculos que no son el código probado:

* recuentos: fuerza bruta con `Fraction` y la regla ``[a, b)`` (última cerrada);
* percentiles: ``statistics.quantiles(method="inclusive")`` sobre `Fraction`
  (exacto, misma definición tipo 7);
* media y varianza: ``statistics.mean``/``variance`` sobre `Fraction` (exactas);
* Wilson y Φ: `mpmath`;
* el Monte Carlo de la página (divisor 1 kΩ/1 kΩ a 5 V, R uniformes ±5 %):
  σ de primer orden ``√2·(5/4000)·(100/√12)`` ≈ 0,0510 V, con la tolerancia
  estadística declarada (3 errores típicos de σ con n = 200, ≈ 15 %).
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
from academic_core.domain.circuits.circuits.histograma_mc import (
    _sturges,
    histograma,
    percentil,
    texto_histograma,
    wilson,
)

D = Decimal


@pytest.fixture(autouse=True)
def _precision_mpmath():
    # otros ficheros cambian mpmath.mp.dps al importarse: aquí se fija en cada prueba
    with mpmath.workdps(50):
        yield


def _datos(semilla, n=137):
    azar = random.Random(semilla)
    return [D(azar.randint(-50000, 50000)) / 1000 for _ in range(n)]


@pytest.mark.parametrize("semilla", range(5))
def test_recuentos_contra_fuerza_bruta(semilla):
    datos = _datos(semilla)
    h = histograma(datos)
    assert sum(h.cuentas) == h.n == len(datos)
    bordes = [Fraction(str(b)) for b in h.bordes]
    k = len(h.cuentas)
    for i in range(k):
        a, b = bordes[i], bordes[i + 1]
        dentro = sum(1 for v in datos
                     if a <= Fraction(str(v)) and (Fraction(str(v)) < b or
                                                   (i == k - 1 and Fraction(str(v)) <= b)))
        assert h.cuentas[i] == dentro
    assert h.bordes[0] == min(datos) and h.bordes[-1] == max(datos)


def test_un_valor_en_un_borde_interior_va_a_la_derecha():
    h = histograma([D(0), D(1), D(2), D(3), D(4)], clases=4)
    assert h.bordes == (D(0), D(1), D(2), D(3), D(4))
    assert h.cuentas == (1, 1, 1, 2)               # el 4 va a la última (cerrada)


@pytest.mark.parametrize("semilla", range(4))
def test_percentiles_media_y_varianza_contra_statistics(semilla):
    datos = _datos(semilla, 101 + semilla)
    h = histograma(datos)
    fr = [Fraction(str(v)) for v in datos]
    q = statistics.quantiles(fr, n=100, method="inclusive")
    for p in (1, 5, 25, 50, 75, 95, 99):
        assert Fraction(str(h.percentiles[p])) == q[p - 1]
    assert Fraction(str(h.media)) == statistics.mean(fr) or \
        abs(Fraction(str(h.media)) - statistics.mean(fr)) < Fraction(1, 10**35)
    assert abs(Fraction(str(h.sigma)) ** 2 - statistics.variance(fr)) < Fraction(1, 10**30)


def test_percentil_extremos_y_rechazos():
    v = [D(1), D(2), D(10)]
    assert percentil(v, 0) == 1 and percentil(v, 100) == 10 and percentil(v, 50) == 2
    assert percentil(v, 75) == 6
    with pytest.raises(EntradaInvalida):
        percentil([], 50)
    with pytest.raises(EntradaInvalida):
        percentil(v, 101)


@pytest.mark.parametrize("k, n", [(0, 10), (10, 10), (7, 20), (195, 200), (1, 1)])
def test_wilson_contra_mpmath(k, n):
    lo, hi = wilson(k, n)
    z = mpmath.mpf("1.959963984540054")
    p = mpmath.mpf(k) / n
    den = 1 + z ** 2 / n
    c = (p + z ** 2 / (2 * n)) / den
    r = z * mpmath.sqrt(p * (1 - p) / n + z ** 2 / (4 * n * n)) / den
    assert abs(mpmath.mpf(str(lo)) - max(0, c - r)) < mpmath.mpf("1e-35")
    assert abs(mpmath.mpf(str(hi)) - min(1, c + r)) < mpmath.mpf("1e-35")
    assert 0 <= lo <= Fraction(k, n) <= hi <= 1


def test_wilson_rechazos():
    for k, n in ((1, 0), (-1, 5), (6, 5)):
        with pytest.raises(EntradaInvalida):
            wilson(k, n)


def test_rendimiento_empirico_y_normal():
    datos = [D(i) / 10 for i in range(-30, 31)]           # −3 … 3, 61 valores
    h = histograma(datos, lie=D(-1), lse=D(2))
    dentro = sum(1 for v in datos if D(-1) <= v <= D(2))
    assert abs(Fraction(str(h.rendimiento)) - Fraction(dentro, 61)) < Fraction(1, 10**38)
    mu, s = mpmath.mpf(str(h.media)), mpmath.mpf(str(h.sigma))
    esperado = mpmath.ncdf((2 - mu) / s) - mpmath.ncdf((-1 - mu) / s)
    assert abs(mpmath.mpf(str(h.rendimiento_normal)) - esperado) < mpmath.mpf("1e-12")
    assert h.wilson == wilson(dentro, 61)
    solo_sup = histograma(datos, lse=D(0))
    assert abs(Fraction(str(solo_sup.rendimiento)) - Fraction(31, 61)) < Fraction(1, 10**38)
    assert any("aproximadamente normal" in a for a in h.avisos)


def test_la_normal_superpuesta_suma_los_recuentos():
    azar = random.Random(3)
    datos = [D(str(round(azar.gauss(10, 2), 6))) for _ in range(500)]
    h = histograma(datos)
    ancho = h.bordes[1] - h.bordes[0]
    xs = [p[0] for p in h.normal]
    ys = [p[1] for p in h.normal]
    area = sum((xs[i + 1] - xs[i]) * (ys[i] + ys[i + 1]) / 2 for i in range(len(xs) - 1))
    # ∫ n·ancho·φ dx = n·ancho·(Φ(4) − Φ(−4)); la trapecial con 81 puntos, a 1e-3
    esperado = 500 * float(ancho) * float(mpmath.ncdf(4) - mpmath.ncdf(-4))
    assert abs(float(area) / float(ancho) - esperado / float(ancho)) / 500 < 1e-3


def test_sturges():
    assert [_sturges(n) for n in (1, 2, 3, 4, 5, 200, 10**6)] == [1, 2, 3, 3, 4, 9, 21]
    assert _sturges(10**30) == 50


def test_casos_limite():
    h = histograma([D(5)] * 4 + [None, None])
    assert h.cuentas == (4,) and h.fallidas == 2 and h.sigma == 0
    assert any("iguales" in a for a in h.avisos) and any("fallidas" in a for a in h.avisos)
    vacio = histograma([None, None])
    assert vacio.n == 0 and "ninguna" in vacio.avisos[0]
    assert "ninguna" in texto_histograma(vacio)
    uno = histograma([D(1)])
    assert uno.sigma is None and uno.normal == ()


@pytest.mark.parametrize("kwargs, mensaje", [
    (dict(valores=[D("NaN")]), "no finitos"),
    (dict(valores=[D(1)], lie=D(2), lse=D(1)), "LIE > LSE"),
    (dict(valores=[D(1)], clases=0), "clases"),
    (dict(valores=[D(1)], clases=True), "clases"),
])
def test_rechazos(kwargs, mensaje):
    valores = kwargs.pop("valores")
    with pytest.raises(EntradaInvalida, match=mensaje):
        histograma(valores, **kwargs)


# ---------------------------------------------------------------------------
# vista y página
# ---------------------------------------------------------------------------

@pytest.fixture
def vista(qtbot):
    from academic_core.ui.histograma import HistogramaPlot
    v = HistogramaPlot()
    qtbot.addWidget(v)
    return v


def test_la_vista_pinta_escalera_normal_y_cursores(vista):
    datos = _datos(1, 200)
    vista.fijar(NS(values=tuple(datos), unit_label="V"))
    nombres = [c.nombre for c in vista.grafica.curvas]
    assert nombres == ["recuentos", "normal ajustada"]
    esc = vista.grafica.curvas[0].puntos
    assert esc[0] == (vista.histograma.bordes[0], 0) and esc[-1][1] == 0
    alturas = [esc[1 + 2 * i][1] for i in range(len(vista.histograma.cuentas))]
    assert alturas == list(vista.histograma.cuentas)
    assert [c.etiqueta for c in vista.grafica.cursores] == ["P5", "P50", "P95"]
    vista.lie.setText("-10")
    vista.lse.setText("20,5")
    vista.lse.editingFinished.emit()
    assert [c.etiqueta for c in vista.grafica.cursores][-2:] == ["LIE", "LSE"]
    assert vista.histograma.lse == D("20.5")
    assert "rendimiento" in vista.etiqueta.text()


def test_la_vista_dice_si_los_limites_no_valen(vista):
    vista.fijar(NS(values=(D(1), D(2), D(3)), unit_label=""))
    vista.lie.setText("abc")
    vista.lie.editingFinished.emit()
    assert "límites no válidos" in vista.etiqueta.text()
    vista.lie.setText("3")
    vista.lse.setText("1")
    vista.lse.editingFinished.emit()
    assert "LIE > LSE" in vista.etiqueta.text()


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


def test_la_pagina_corre_el_monte_carlo_y_pinta_el_histograma(panel):
    assert panel.histograma.isHidden()
    res, _ = panel._execute("MONTE_CARLO", "", None, None)
    assert res.run.status == "COMPLETED"
    panel._on_result((res, ()))
    assert not panel.histograma.isHidden() and panel.barrido.isHidden()
    h = panel.histograma.histograma
    assert h.n == 200 and h.fallidas == 0
    sigma_teo = 2 ** 0.5 * (5 / 4000) * (100 / 12 ** 0.5)
    assert abs(float(h.sigma) - sigma_teo) / sigma_teo < 0.15
    assert abs(float(h.media) - 2.5) < 3 * sigma_teo / 200 ** 0.5
    # repetible: misma semilla, mismo resultado
    res2, _ = panel._execute("MONTE_CARLO", "", None, None)
    assert res2.digest == res.digest
    panel._on_result(panel._execute("DC_SWEEP", "", None, None))
    assert panel.histograma.isHidden() and not panel.barrido.isHidden()


def test_el_servicio_rehusa_mc_sin_semilla(panel):
    from academic_core.domain.circuits.lab.model import (
        AnalysisSpec, InstrumentSpec, VoltageProbe,
    )
    from academic_core.domain.circuits.mna.analysis import (
        MCConfig, ObservableSpec, ParamAddress, UniformDist,
    )
    an = AnalysisSpec(kind="MONTE_CARLO", mc=MCConfig(
        5, ((ParamAddress("R1", "value"), UniformDist(D(900), D(1100))),), None,
        (ObservableSpec("node_voltage", "n2"),), "dc-op"))
    with pytest.raises(Exception, match="seed"):
        panel.svc.run_analysis("x", panel.svc.demo_divider(), an,
                               probes=(("v", VoltageProbe("n2", "0")),),
                               instruments=(("s", InstrumentSpec("sweep_viewer", probe="v")),))
