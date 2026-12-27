# SPDX-License-Identifier: MIT
"""Ola 4: validación oficial Regla 11 ampliada en los 6 laboratorios + autovalores cúbicos Viète + 2 incógnitas Física."""

from __future__ import annotations

import math

import pytest

from academic_core.application import math_solver, physics_phrases
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.physics.despeje_de_formulas import despejar_formulas


def test_math_cubic_casus_irreducibilis_eigenvalues_viete():
    """Matriz compañera de λ³ - 3λ - 1 = 0 (Δ < 0, tres raíces reales: 2cos(π/9), 2cos(-5π/9), 2cos(-11π/9))."""
    res = math_solver.solve("matriz", {"calculo": "autovalores", "matriz": [[0, 1, 0], [0, 0, 1], [1, 3, 0]]})
    assert res.seal["id"] == "ok"
    joined = " ".join(r["text"] for r in res.rows)
    assert "cos(" in joined
    assert "1,879" in joined


def test_physics_two_unknowns_atwood_and_meeting():
    """Problemas clásicos de Física con dos incógnitas simultáneas (aceleración + tensión; tiempo + posición)."""
    # OpenStax Univ. Physics Vol. 1, Ch. 6 Example 6.4 (Atwood machine: m1=4 kg, m2=2 kg, g=9.8 m/s^2 -> a=3.27 m/s^2, T=26.1 N)
    out = despejar_formulas(
        {"tema": "dos_pesos_en_una_polea", "masa_mayor_kg": 4.0, "masa_menor_kg": 2.0, "gravedad_m_s2": 9.8},
        Trace(),
    )
    assert math.isclose(float(out["valores"]["aceleracion_m_s2"]), 3.2666667, rel_tol=1e-2)
    assert math.isclose(float(out["valores"]["tension_N"]), 26.133333, rel_tol=1e-2)

    # Encuentro de dos móviles: 300 m separados, 10 m/s y 20 m/s -> t = 10 s, x = 100 m
    rd = physics_phrases.by_topic("Dos coches separados 300 m salen uno hacia el otro a 10 m/s y 20 m/s. ¿Cuándo y dónde se encuentran?")
    assert rd is not None and rd.entry["tema"] == "encuentro"
    out_m = despejar_formulas(rd.entry, Trace())
    assert math.isclose(float(out_m["valores"]["tiempo_en_encuentro_s"]), 10.0, rel_tol=1e-6)
    assert math.isclose(float(out_m["valores"]["recorrido_1_m"]), 100.0, rel_tol=1e-6)


# ---------------------------------------------------------------------------
# Regla 11: Validación oficial OpenStax University Physics Vol. 1 y Vol. 2
# Tolerancia relativa 1e-2 por redondeo a 2-3 cifras significativas del libro.
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("source, topic, known, asked, official, rel_tol", [
    # OpenStax UP Vol. 1, Ch. 6 Ex. 6.4 (Atwood: m1=4 kg, m2=2 kg, g=9.8 -> a=3.27 m/s^2, T=26.1 N)
    ("OpenStax UP Vol.1 Ch.6 Ex.6.4", "dos_pesos_en_una_polea", {"masa_mayor_kg": 4.0, "masa_menor_kg": 2.0, "gravedad_m_s2": 9.8}, "aceleracion_m_s2", 3.27, 1e-2),
    ("OpenStax UP Vol.1 Ch.6 Ex.6.4", "dos_pesos_en_una_polea", {"masa_mayor_kg": 4.0, "masa_menor_kg": 2.0, "gravedad_m_s2": 9.8}, "tension_N", 26.1, 1e-2),
    # OpenStax UP Vol. 1, Ch. 7 Ex. 7.4 (Kinetic energy: m=80 kg, v=10 m/s -> Ec=4000 J)
    ("OpenStax UP Vol.1 Ch.7 Ex.7.4", "energia", {"masa_kg": 80.0, "velocidad_m_s": 10.0}, "energia_cinetica_J", 4000.0, 1e-3),
    # OpenStax UP Vol. 2, Ch. 9 Ex. 9.4 (Ohm's law: V=12 V, R=2.5 ohm -> I=4.8 A)
    ("OpenStax UP Vol.2 Ch.9 Ex.9.4", "ohm", {"tension_en_ohm_V": 12.0, "resistencia_Ohm": 2.5}, "corriente_A", 4.8, 1e-3),
])
def test_physics_rule11_openstax_wave4(source, topic, known, asked, official, rel_tol):
    res = despejar_formulas({"tema": topic, **known, "pide": asked}, Trace())
    val = float(res["valores"][asked])
    assert math.isclose(val, official, rel_tol=rel_tol), f"{source}: motor={val}, oficial={official}"
