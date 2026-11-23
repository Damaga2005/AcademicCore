# SPDX-License-Identifier: MIT
"""CI-7 ola 26 (§8.9.1): el Monte Carlo de la página se configura (iteraciones,
tolerancia, distribución y semilla).

Oráculos que no son el código probado:

* límites de las distribuciones: aritmética exacta con `Fraction`;
* ``σ`` de ``U[a, b]`` = ``(b − a)/√12`` (fórmula de libro, con `mpmath`) frente a
  ``sigma_relativa``;
* las muestras del motor: todas dentro de ``[R(1 − t), R(1 + t)]`` (uniforme) y,
  con normal, media y desviación típica de las R muestreadas frente a
  ``R`` y ``R·t/3`` con la tolerancia estadística declarada (3 errores típicos);
* el observable: ``σ_V ≈ √2·(5/4000)·σ_R`` de primer orden, también ±3 errores
  típicos de σ (``σ/√(2n)``).
"""

from __future__ import annotations

import os
import statistics
from decimal import Decimal
from fractions import Fraction

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import mpmath
import pytest

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.mc_config import (
    ConfigMC,
    distribuciones,
    sigma_relativa,
)
from academic_core.domain.circuits.mna.analysis import NormalDist, UniformDist

D = Decimal


def _f(x):
    return Fraction(str(x))


@pytest.mark.parametrize("kwargs, mensaje", [
    (dict(iteraciones=0), "iteraciones"),
    (dict(iteraciones=100_001), "iteraciones"),      # CI-16 E6: tope 100 000 (antes 10 000)
    (dict(iteraciones=True), "iteraciones"),
    (dict(iteraciones="5"), "iteraciones"),
    (dict(tolerancia_pct=0), "mayor que 0"),
    (dict(tolerancia_pct=100), "menor que 100"),
    (dict(tolerancia_pct=-1), "mayor que 0"),
    (dict(tolerancia_pct="NaN"), "mayor que 0"),
    (dict(tolerancia_pct="abc"), "un número"),
    (dict(tolerancia_pct=None), "un número"),
    (dict(distribucion="normal", tolerancia_pct=50), "menor que 50"),
    (dict(distribucion="triangular"), "uniforme o normal"),
    (dict(semilla=-1), "semilla"),
    (dict(semilla=True), "semilla"),
])
def test_rechazos(kwargs, mensaje):
    with pytest.raises(EntradaInvalida, match=mensaje):
        ConfigMC(**kwargs)


def test_limites_validos():
    assert ConfigMC(1).iteraciones == 1 and ConfigMC(10000).iteraciones == 10000
    assert ConfigMC(100_000).iteraciones == 100_000          # CI-16 E6: el tope nuevo, justo
    assert ConfigMC(tolerancia_pct="99.9").tolerancia_pct == D("99.9")
    assert ConfigMC(distribucion="normal", tolerancia_pct="49.99").distribucion == "normal"
    assert ConfigMC(semilla=0).semilla == 0
    assert ConfigMC() == ConfigMC(200, D(5), "uniforme", 2026)


@pytest.mark.parametrize("t", ["1", "5", "12.5"])
def test_distribuciones_exactas(t):
    nom = (("R1", D(1000)), ("R2", D("4700")))
    u = distribuciones(nom, ConfigMC(tolerancia_pct=t))
    n = distribuciones(nom, ConfigMC(tolerancia_pct=t, distribucion="normal"))
    ft = _f(t) / 100
    for (dir_u, du), (dir_n, dn), (ref, r) in zip(u, n, nom):
        assert dir_u.ref == dir_n.ref == ref and dir_u.field == "value"
        assert isinstance(du, UniformDist) and isinstance(dn, NormalDist)
        fr = _f(r)
        assert _f(du.low) == fr * (1 - ft) and _f(du.high) == fr * (1 + ft)
        assert _f(dn.mean) == fr and _f(dn.min) == fr * (1 - 2 * ft) \
            and _f(dn.max) == fr * (1 + 2 * ft)
        assert abs(_f(dn.std) - fr * ft / 3) < Fraction(1, 10**20)


def test_nominal_no_positivo():
    with pytest.raises(EntradaInvalida, match="positivo"):
        distribuciones((("R1", D(0)),), ConfigMC())


def test_sigma_relativa_contra_la_formula_de_la_uniforme():
    with mpmath.workdps(40):
        for t in ("1", "5", "20"):
            a, b = 1 - mpmath.mpf(t) / 100, 1 + mpmath.mpf(t) / 100
            esperado = (b - a) / mpmath.sqrt(12)
            got = mpmath.mpf(str(sigma_relativa(ConfigMC(tolerancia_pct=t))))
            assert abs(got - esperado) < mpmath.mpf("1e-25")
    assert sigma_relativa(ConfigMC(tolerancia_pct=6, distribucion="normal")) == D("0.02")


# ---------------------------------------------------------------------------
# panel y página
# ---------------------------------------------------------------------------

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


def _lecturas(res):
    return {r.key: r.data for r in res[0].run.readings}


def test_el_panel_solo_se_ve_con_monte_carlo(panel):
    assert panel.mc.isHidden()
    panel.analysis.setCurrentText("MONTE_CARLO")
    assert not panel.mc.isHidden()
    panel.analysis.setCurrentText("OP")
    assert panel.mc.isHidden()


def test_el_panel_lee_la_configuracion_y_avisa(panel):
    m = panel.mc
    m.iteraciones.setValue(50)
    m.tolerancia.setText("2,5 %")
    m.distribucion.setCurrentText("normal")
    m.semilla.setValue(9)
    assert m.config() == ConfigMC(50, D("2.5"), "normal", 9)
    m.tolerancia.setText("60")
    m.tolerancia.editingFinished.emit()
    assert "menor que 50" in m.aviso.text()
    m.distribucion.setCurrentText("uniforme")             # 60 % uniforme sí vale
    assert m.aviso.text() == ""


def test_una_configuracion_no_valida_no_corre(panel, monkeypatch):
    lanzados = []
    monkeypatch.setattr(panel.pool, "start", lambda w: lanzados.append(w))
    panel.analysis.setCurrentText("MONTE_CARLO")
    panel.mc.tolerancia.setText("abc")
    panel._run()
    assert lanzados == [] and "no válido" in panel.output.toPlainText()
    assert panel.status.text() == "CONFIGURACIÓN NO VÁLIDA"
    panel.mc.tolerancia.setText("3")
    panel._run()
    assert len(lanzados) == 1 and lanzados[0].args[-1] == ConfigMC(tolerancia_pct=3)


def test_uniforme_las_muestras_en_su_intervalo(panel):
    cfg = ConfigMC(60, D("2"), "uniforme", 11)
    lect = _lecturas(panel._execute("MONTE_CARLO", "", None, None, cfg))
    for k in ("mc", "mc_R1", "mc_R2"):
        assert len(lect[k].values) == 60
    for k in ("mc_R1", "mc_R2"):
        assert all(D(980) <= v <= D(1020) for v in lect[k].values)
        assert min(lect[k].values) < 990 and max(lect[k].values) > 1010   # las ocupa


def test_normal_media_sigma_y_observable(panel):
    n = 400
    cfg = ConfigMC(n, D("3"), "normal", 5)
    lect = _lecturas(panel._execute("MONTE_CARLO", "", None, None, cfg))
    sigma_r = 1000 * 0.03 / 3                               # 10 Ω
    for k in ("mc_R1", "mc_R2"):
        xs = [float(v) for v in lect[k].values]
        assert all(940 <= x <= 1060 for x in xs)           # dentro de R(1 ± 2t)
        assert abs(statistics.mean(xs) - 1000) < 3 * sigma_r / n ** 0.5
        assert abs(statistics.stdev(xs) - sigma_r) < 3 * sigma_r / (2 * n) ** 0.5
    sv = 2 ** 0.5 * (5 / 4000) * sigma_r
    vs = [float(v) for v in lect["mc"].values]
    assert abs(statistics.stdev(vs) - sv) < 3 * sv / (2 * n) ** 0.5 + 1e-4


def test_la_semilla_decide_el_resultado(panel):
    a = panel._execute("MONTE_CARLO", "", None, None, ConfigMC(30, D(5), "uniforme", 1))
    b = panel._execute("MONTE_CARLO", "", None, None, ConfigMC(30, D(5), "uniforme", 1))
    c = panel._execute("MONTE_CARLO", "", None, None, ConfigMC(30, D(5), "uniforme", 2))
    assert a[0].digest == b[0].digest != c[0].digest
    # sin configuración, el ejemplo de la ola 22 (200, ±5 %, uniforme, 2026)
    d = panel._execute("MONTE_CARLO", "", None, None)
    e = panel._execute("MONTE_CARLO", "", None, None, ConfigMC())
    assert d[0].digest == e[0].digest
    panel._on_result(d)
    assert panel.histograma.histograma.n == 200
