# SPDX-License-Identifier: MIT
"""CI-9 (ola 4): la etapa con transistor y su respuesta en frecuencia (9.7).

El motor certificado (`ac.small_signal` ✓) resuelve la etapa alrededor del
punto de trabajo ✓; aqui se lee la **ganancia** (V_salida / V_entrada ✓) con su
modulo en dB ✓ y su fase ✓.

El oraculo es la **electronica** ✓: un emisor comun **invierte** la senal ✓
(la fase ronda los 180 grados ✓) y su ganancia, medida **desde la base** ✓, es
``-g_m * R_C`` ✓ (la transconductancia manda la entrada ✓ y la resistencia de
colector la salida ✓).
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from decimal import Decimal

import pytest

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.units import parse_quantity as q

R_C = Decimal(1000)          # la resistencia de colector ✓
BETA = Decimal(200)          # el Bf del transistor ✓


def _etapa():
    """Emisor comun con el emisor en puente ✓ (12 V, I_C ~ 0,7 mA ✓)."""
    c = Circuit("etapa")
    c.add(Component("V1", "V", q("12 V"), {"+": "in", "-": "0"},
                    {"ac_mag": q("1 V")}))
    c.add(Component("R1", "R", q("47 kohm"), {"1": "in", "2": "b"}))
    c.add(Component("R2", "R", q("4.7 kohm"), {"1": "b", "2": "0"}))
    c.add(Component("R3", "R", q("1 kohm"), {"1": "vcc", "2": "c"}))
    c.add(Component("R4", "R", q("470 ohm"), {"1": "e", "2": "0"}))
    c.add(Component("C1", "C", q("10 uF"), {"1": "e", "2": "0"}))
    c.add(Component("V2", "V", q("12 V"), {"+": "vcc", "-": "0"}))
    c.add(Component("Q1", "Q", None, {"C": "c", "B": "b", "E": "e"},
                    {"Is": q("1e-16 A"), "Bf": q("200"), "Br": q("2"),
                     "Nf": q("1.0"), "Nr": q("1.0"), "Vt": q("0.025852 V"),
                     "polarity": "NPN"}))
    return c


def _app(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    app.engineering.create_project("P")
    app.engineering.save_circuit("P", _etapa())
    return app


def test_la_etapa_da_la_ganancia_en_db_y_su_fase(tmp_path):
    app = _app(tmp_path)
    # La ganancia se mide **desde la base** ✓: la entrada del transistor ✓.
    vista = app.engineering.etapa("P", "etapa", "b", "c", "1 kHz")
    assert vista.estado == "SOLVED", vista.motivo
    # Los dB son del modulo ✓; la inversion se ve en la fase ✓.
    assert vista.ganancia_db > 0
    # El emisor comun invierte: la fase ronda los 180 grados ✓.
    assert abs(abs(vista.fase_grados) - Decimal(180)) < Decimal(30)


def test_la_ganancia_cumple_el_oraculo_de_la_electronica(tmp_path):
    app = _app(tmp_path)
    vista = app.engineering.etapa("P", "etapa", "b", "c", "1 kHz")
    gm = vista.dispositivos[0][3]
    # El oraculo: |Av| ~ g_m * R_C ✓ (el emisor en puente no lo apantalla ✓).
    esperado = gm * R_C
    # El desplazamiento de fase y el puente imperfecto lo acercan ✓.
    magnitud = Decimal(10) ** (vista.ganancia_db / Decimal(20))
    assert Decimal("0.4") * esperado < magnitud < Decimal("2.5") * esperado


def test_la_etapa_muestra_los_parametros_incrementales(tmp_path):
    app = _app(tmp_path)
    vista = app.engineering.etapa("P", "etapa", "b", "c", "1 kHz")
    assert len(vista.dispositivos) == 1
    ref, tipo, r_entrada, gm, r_salida = vista.dispositivos[0]
    assert ref == "Q1"
    assert tipo == "BJT NPN"
    # La r_pi del punto de trabajo: del orden de kΩ ✓.
    assert Decimal(500) < r_entrada < Decimal(20000)
    assert gm > 0
    # La r_pi es la relacion de la transconductancia y la ganancia de tension ✓.
    assert abs(BETA / gm - r_entrada) < r_entrada / Decimal(10)


def test_una_frecuencia_sin_excitacion_se_declara(tmp_path):
    app = _app(tmp_path)
    # Sin excitación de alterna la ganancia no se puede medir ✓.
    circuito = Circuit("etapa")
    for comp in _etapa().components:
        if comp.ref == "V1":
            continue
        circuito.add(comp)
    app.engineering.save_circuit("P", circuito)
    vista = app.engineering.etapa("P", "etapa", "b", "c", "1 kHz")
    assert vista.estado == "UNSUPPORTED"
    assert vista.motivo


def test_un_nudo_que_no_existe_se_declara(tmp_path):
    app = _app(tmp_path)
    vista = app.engineering.etapa("P", "etapa", "nodo_inexistente", "c", "1 kHz")
    assert vista.estado == "UNSUPPORTED"
    assert vista.motivo


def test_la_vista_muestra_la_tabla_de_la_etapa(qtbot):
    from academic_core.ui.punto_q import PuntoQPanel

    class _Etapa:
        estado = "SOLVED"
        ganancia_db = Decimal("-28.1")
        fase_grados = Decimal("179")
        frecuencia = "1 kHz"
        dispositivos = (("Q1", "BJT NPN", Decimal(7790), Decimal("0.0257"),
                         Decimal(25000)),)
        motivo = ""

    class _Vista:
        dispositivos = ()
        nodos = ()
        motivo = ""

    panel = PuntoQPanel()
    qtbot.addWidget(panel)
    panel.fijar(_Vista(), _Etapa())
    assert panel.tabla_etapa.rowCount() == 1
    assert panel.tabla_etapa.item(0, 0).text() == "Q1"
    assert panel.tabla_etapa.item(0, 3).text() == "0.0257"
    assert "dB" in panel.etiqueta.text()


def test_el_panel_ofrece_el_boton(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.engineering import EngineeringPanel
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    panel = EngineeringPanel(app)
    assert panel.btn_etapa.text().startswith("Etapa")
    assert panel.btn_etapa.toolTip()
