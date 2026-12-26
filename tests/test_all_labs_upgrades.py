# SPDX-License-Identifier: MIT
"""Pruebas integradas de mejoras en los 6 laboratorios + validación oficial Regla 11 (OpenStax University Physics)."""

from __future__ import annotations

import json
import math

import pytest

from academic_core.application import aero_link, fourier_study, math_detect, physics_phrases
from academic_core.application.statement_logic import digital
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.physics.despeje_de_formulas import despejar_formulas


def test_math_weekday_names_the_target_day():
    guesses = math_detect.detect("Si hoy es lunes, ¿qué día de la semana será dentro de 100 días?")
    assert guesses
    assert "miércoles" in guesses[0].why
    assert "resto 2" in guesses[0].why


def test_physics_square_center_reading():
    text = "Cuatro cargas iguales de 2 µC en los vértices de un cuadrado de 10 cm de lado. ¿Qué fuerza sufre una carga de 1 µC en el centro?"
    reading = physics_phrases.bodies(text)
    assert reading is not None
    assert reading.op == "cuerpos_en_el_plano"
    assert reading.entry["modo"] == "cargas"
    assert len(reading.entry["cargas"]) == 4
    assert reading.entry["punto"] == pytest.approx([0.05, 0.05, 0.0])
    assert reading.entry["carga_prueba_C"] == pytest.approx(1e-6)


def test_aero_link_composite_cn_ci_and_site_diversity():
    form = aero_link.with_defaults({
        **aero_link.EXAMPLES["Satélite de 12/14 GHz"],
        "ci_db": "20",
        "div_km": "10",
    })
    res = aero_link.solve(form)
    labels = [r[0] for r in res["rows"]]
    assert "C/(N+I) compuesto" in labels
    assert "Diversidad de emplazamiento" in labels


def test_digital_statement_logic_adder_divider_demorgan():
    adder = list(digital("Diseña un sumador completo"))
    assert len(adder) == 1
    assert adder[0].go.startswith("tell:logic|")
    assert json.loads(adder[0].go.partition("|")[2]) == ["A XOR B XOR C"]

    div = list(digital("Un reloj de 50 MHz se divide entre 5000"))
    assert len(div) == 1
    assert div[0].go.startswith("tell:digital|")
    tool, payload = json.loads(div[0].go.partition("|")[2])
    assert tool == "reloj"
    assert json.loads(payload)["valor"] == "10000 Hz"

    dm = list(digital("De Morgan de (A + B)'"))
    assert len(dm) == 1
    assert dm[0].go.startswith("tell:logic|")


def test_fourier_load_from_above_in_bridge():
    from academic_core.ui import qml_nav
    from academic_core.ui.qml_fourier import FourierBridge

    bridge = FourierBridge(qml_nav.Nav(core=None))
    bridge.example("square")
    t = bridge._texts
    bridge._found = fourier_study.study(t["signal"], t["period"], t["unit"], int(t["terms"]), t["filter"], t["low"], t["high"])
    bridge.loadFromAbove()
    assert bridge.synth["ready"] is True
    assert "0:" in bridge.synth["text"]


# ---------------------------------------------------------------------------
# Regla 11: Validación oficial OpenStax University Physics (Vol. 1)
# Fuente oficial: OpenStax University Physics (CC BY 4.0), respuestas publicadas.
# Tolerancia relativa 1e-2 por redondeo a 2-3 cifras significativas del libro.
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("source, topic, known, asked, official, rel_tol", [
    # OpenStax Univ. Physics Vol. 1, Ch. 3 Example 3.10 (Cheetah acceleration: v0=0, a=4 m/s^2, t=5 s -> v=20 m/s, s=50 m)
    ("OpenStax UP Vol.1 Ch.3 Ex.3.10", "mrua", {"velocidad_inicial_m_s": 0.0, "aceleracion_m_s2": 4.0, "tiempo_s": 5.0}, "velocidad_final_m_s", 20.0, 1e-3),
    ("OpenStax UP Vol.1 Ch.3 Ex.3.10", "mrua", {"velocidad_inicial_m_s": 0.0, "aceleracion_m_s2": 4.0, "tiempo_s": 5.0}, "espacio_m", 50.0, 1e-3),
    # OpenStax Univ. Physics Vol. 1, Ch. 6 Example 6.13 (Centripetal acceleration: v=25 m/s, r=500 m -> ac=1.25 m/s^2)
    ("OpenStax UP Vol.1 Ch.6 Ex.6.13", "circular", {"velocidad_m_s": 25.0, "radio_m": 500.0}, "aceleracion_normal_m_s2", 1.25, 1e-3),
    # OpenStax Univ. Physics Vol. 1, Ch. 15 Example 15.3 (Simple pendulum on Earth: L=0.75 m, g=9.8 m/s^2 -> T=1.74 s)
    ("OpenStax UP Vol.1 Ch.15 Ex.15.3", "pendulo", {"longitud_m": 0.75, "gravedad_m_s2": 9.8}, "periodo_s", 1.74, 1e-2),
])
def test_physics_rule11_openstax_official(source, topic, known, asked, official, rel_tol):
    res = despejar_formulas({"tema": topic, **known, "pide": asked}, Trace())
    val = float(res["valores"][asked])
    assert math.isclose(val, official, rel_tol=rel_tol), f"{source}: motor={val}, oficial={official}"
