# SPDX-License-Identifier: MIT
"""CI-7: los parámetros S del circuito (§17.5).

Oráculos independientes:

- La fórmula cerrada de una red en L (R serie + C paralelo) evaluada con
  ``complex`` de Python a partir de su ABCD escrita a mano.
- Identidades: una red sin pérdidas es unitaria (`SᴴS = I`), una red pasiva
  recíproca tiene `S12 = S21`, una adaptada a `Z0` tiene `S11 = 0`.
- El segundo camino del propio módulo (Z o Y) se comprueba aparte.
"""

from __future__ import annotations

import cmath
import math
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from decimal import Decimal as D

import pytest

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.circuits.parametros_s import parametros_s
from academic_core.domain.engineering.rf.sparams import SParameters
from academic_core.domain.engineering.units import parse_quantity as q


def _c(x) -> complex:
    return complex(float(x.re), float(x.im))


def _red_l():
    c = Circuit("rl")
    c.add(Component("R1", "R", q("50 ohm"), {"1": "a", "2": "b"}))
    c.add(Component("C1", "C", q("1 nF"), {"1": "b", "2": "0"}))
    return c


@pytest.mark.parametrize("f", [D("1e5"), D("1e6"), D("1e7"), D("1e8")])
def test_la_red_en_l_coincide_con_la_formula_cerrada(f):
    r = parametros_s(_red_l(), ("a", "0"), ("b", "0"), [f])
    assert r.status == "SOLVED"
    p = r.puntos[0]
    w, z0 = 2 * math.pi * float(f), 50.0
    a, b, c, d = 1 + 50 * 1j * w * 1e-9, 50.0, 1j * w * 1e-9, 1.0
    den = a + b / z0 + c * z0 + d
    esperado = ((a + b / z0 - c * z0 - d) / den, 2 * (a * d - b * c) / den,
                2 / den, (-a + b / z0 - c * z0 + d) / den)
    for got, exp in zip((p.s11, p.s12, p.s21, p.s22), esperado):
        assert abs(_c(got) - exp) < 1e-12, (f, got, exp)
    assert p.segundo == "Z" and p.desviacion < D("1e-30")


def test_una_red_sin_perdidas_es_unitaria_y_reciproca():
    c = Circuit("lc")
    c.add(Component("L1", "L", q("1 uH"), {"1": "a", "2": "b"}))
    c.add(Component("C1", "C", q("1 nF"), {"1": "b", "2": "0"}))
    c.add(Component("L2", "L", q("1 uH"), {"1": "b", "2": "o"}))
    r = parametros_s(c, ("a", "0"), ("o", "0"), [D("1e5"), D("3e6"), D("2e7")])
    assert r.status == "SOLVED" and r.reciproca
    for p in r.puntos:
        s = SParameters(p.s11, p.s12, p.s21, p.s22)
        assert s.unitarity_residual() < D("1e-30")


def test_una_resistencia_adaptada_no_refleja():
    # atenuador en T adaptado a Z0 = 50 Ω con k = 2 (6,02 dB):
    # R1 = R2 = Z0·(k−1)/(k+1) = 50/3 Ω y R3 = 2·Z0·k/(k²−1) = 200/3 Ω
    c = Circuit("t")
    c.add(Component("R1", "R", q("16.666666666666666666666666666667 ohm"), {"1": "a", "2": "m"}))
    c.add(Component("R2", "R", q("16.666666666666666666666666666667 ohm"), {"1": "m", "2": "b"}))
    c.add(Component("R3", "R", q("66.666666666666666666666666666667 ohm"), {"1": "m", "2": "0"}))
    r = parametros_s(c, ("a", "0"), ("b", "0"), [D("1e6")])
    p = r.puntos[0]
    assert abs(_c(p.s11)) < 1e-25 and abs(_c(p.s22)) < 1e-25
    assert abs(abs(_c(p.s21)) - 0.5) < 1e-25            # 1/k
    assert r.reciproca


def test_una_impedancia_serie_pura_sale_de_y_y_queda_sin_verificar():
    # una sola R entre las dos puertas y nada a masa: con la puerta 2 en
    # abierto la corriente de prueba no tiene retorno, así que ni la ABCD ni Z
    # se pueden medir; S sale de Y y el punto se declara sin segundo camino
    # (R2 solo hace que la masa «0» exista)
    c = Circuit("serie")
    c.add(Component("R1", "R", q("50 ohm"), {"1": "a", "2": "b"}))
    c.add(Component("R2", "R", q("1 ohm"), {"1": "x", "2": "0"}))
    r = parametros_s(c, ("a", "0"), ("b", "0"), [D("1e3")])
    p = r.puntos[0]
    assert r.status == "UNVERIFIED"
    assert p.segundo == "" and p.desviacion is None
    assert any("matriz Y" in a for a in r.avisos)
    # S de una impedancia serie Z: S11 = Z/(Z + 2Z0), S21 = 2Z0/(Z + 2Z0)
    assert abs(_c(p.s11) - 50 / 150) < 1e-25 and abs(_c(p.s21) - 100 / 150) < 1e-25


def test_una_r_serie_con_carga_a_masa_se_verifica_por_z():
    c = Circuit("serie_carga")
    c.add(Component("R1", "R", q("50 ohm"), {"1": "a", "2": "b"}))
    c.add(Component("R2", "R", q("50 ohm"), {"1": "b", "2": "0"}))
    p = parametros_s(c, ("a", "0"), ("b", "0"), [D("1e3")]).puntos[0]
    assert p.segundo == "Z" and p.desviacion < D("1e-30")


def test_una_fuente_dependiente_rompe_la_reciprocidad():
    c = Circuit("g")
    c.add(Component("R1", "R", q("50 ohm"), {"1": "a", "2": "0"}))
    c.add(Component("R2", "R", q("50 ohm"), {"1": "b", "2": "0"}))
    c.add(Component("G1", "G", q("0.01 S"), {"+": "b", "-": "0"}, {"cp": "a", "cn": "0"}))
    r = parametros_s(c, ("a", "0"), ("b", "0"), [D("1e3")])
    assert r.status == "SOLVED" and not r.reciproca
    assert abs(_c(r.puntos[0].s12)) < 1e-25 and abs(_c(r.puntos[0].s21)) > 0.1


@pytest.mark.parametrize("llamada", [
    lambda: parametros_s(_red_l(), ("a", "0"), ("b", "0"), [D("1e6")], z0=D(0)),
    lambda: parametros_s(_red_l(), ("a", "0"), ("b", "0"), []),
    lambda: parametros_s(_red_l(), ("a", "0"), ("b", "0"), [D(-1)]),
    lambda: parametros_s(_red_l(), ("a", "0"), ("zz", "0"), [D("1e6")]),
])
def test_las_entradas_malas_se_rechazan(llamada):
    with pytest.raises(EntradaInvalida):
        llamada()


# --------------------------------------------------------------------------- #
# Servicio y vista
# --------------------------------------------------------------------------- #

@pytest.fixture
def app(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    a = AcademicApp(Settings.load())
    a.settings.ensure_dirs()
    a.engineering.create_project("P")
    a.engineering.save_circuit("P", _red_l())
    return a


def test_el_servicio_barre_s_del_circuito_guardado(app):
    v = app.engineering.parametros_s("P", "rl", ("a", "0"), ("b", "0"), "100 kHz", 5, 11)
    assert v.estado == "SOLVED", v.motivo
    assert len(v.puntos) == 11 and v.reciproca
    # a 100 kHz el C (1,6 kΩ) casi no carga: S11 ≈ R/(R + 2·Z0) = 1/3
    assert abs(_c(v.puntos[0][1]) - 1 / 3) < 1e-2


def test_el_servicio_declara_una_entrada_mala(app):
    v = app.engineering.parametros_s("P", "rl", ("a", "0"), ("zz", "0"), "1 kHz", 5, 3)
    assert v.estado == "INVALID_INPUT" and v.motivo
    v = app.engineering.parametros_s("P", "no_existe", ("a", "0"), ("b", "0"), "1 kHz", 5, 3)
    assert v.estado == "INVALID_INPUT"


def test_la_vista_pinta_modulo_fase_y_polar(qtbot, app):
    from academic_core.ui.sparams import SParamsPanel
    panel = SParamsPanel()
    qtbot.addWidget(panel)
    panel.fijar(app.engineering.parametros_s("P", "rl", ("a", "0"), ("b", "0"), "100 kHz", 5, 11))
    assert [c.nombre for c in panel.modulo.curvas] == ["S11", "S12", "S21", "S22"]
    assert [c.nombre for c in panel.polar.curvas] == ["S11", "S21", "S22", "|S| = 1"]
    assert panel.modulo.ejes.x_log
    assert "segundo camino (Z)" in panel.etiqueta.text()
    assert "recíproca" in panel.etiqueta.text()
    # la fase de S21 de una red en L paso bajo va de 0 a −90°
    fases = [y for _, y in panel.fase.curvas[2].puntos]
    assert fases[0] > D(-5) and fases[-1] < D(-60)


def test_la_vista_dice_por_que_no_hay_s(qtbot):
    from academic_core.application.engineering import ParametrosSView
    from academic_core.ui.sparams import SParamsPanel
    panel = SParamsPanel()
    qtbot.addWidget(panel)
    panel.fijar(ParametrosSView("INVALID_INPUT", motivo="puertas mal definidas"))
    assert "Sin parámetros S: puertas mal definidas" in panel.etiqueta.text()


def test_el_panel_de_ingenieria_ofrece_los_parametros_s(qtbot, app):
    from academic_core.ui.engineering import EngineeringPanel
    panel = EngineeringPanel(app)
    qtbot.addWidget(panel)
    assert panel.btn_sparams.text().startswith("Parámetros S")
    assert "§17.5" in panel.btn_sparams.toolTip()
