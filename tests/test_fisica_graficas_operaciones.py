# SPDX-License-Identifier: MIT
"""Oleada 3 (visualizacion §9.15): helpers de graficas, grafica en
operaciones representativas por familia y pestana Grafica de la UI.
"""

from __future__ import annotations

import pytest

from academic_core.domain.circuits.physics import PeticionFisica, calcular, muestras
from academic_core.domain.circuits.physics.graficas import grafica_xy, muestrear, serie_xy
from academic_core.ui import physics_lab as PL

OPS_CON_GRAFICA = [
    "oscilador_armonico_simple", "proceso_termodinamico",
    "calculadora_ona_mecanica_corda", "calculadora_gravitacio_kepler_orbites",
    "calculadora_schrodinger_pou_i_tunel", "distribucion_maxwell_boltzmann_velocidades",
    "fem_moviment_vareta_rails_frenat", "solenoide_camp_interior_i_extrems",
    "conduccion_cilindrica_transitorio", "fuerza_hidrostatica_plana",
    "banda_parabolica_dos",
]


def test_helpers_graficas():
    xs, ys = muestrear(lambda x: x * x, 0.0, 1.0, 5)
    assert xs == (0.0, 0.25, 0.5, 0.75, 1.0)
    g = grafica_xy([serie_xy("x^2", xs, ys)], "x", "y", "parabola de prueba")
    assert "parabola de prueba" in g.describe()
    xs2, ys2 = muestrear(lambda x: 1.0 / x if x > 0 else float("nan"), 0.0, 1.0, 11)
    assert all(y == y for y in ys2)


@pytest.mark.parametrize("op", OPS_CON_GRAFICA)
def test_operaciones_emiten_grafica_con_datos(op):
    r = calcular(PeticionFisica(operacion=op, entrada=dict(muestras.MUESTRAS[op])))
    assert r.ok, op
    assert r.grafica is not None, op
    assert r.grafica.description
    assert r.grafica.series and len(r.grafica.series[0].xs) >= 50, op


def test_panel_muestra_grafica_del_oscilador(qtbot):
    panel = PL.PhysicsLabPanel()
    qtbot.addWidget(panel)
    panel.bloque_combo.setCurrentIndex(5)
    idx = panel.op_combo.findText("oscilador_armonico_simple")
    assert idx >= 0
    panel.op_combo.setCurrentIndex(idx)
    panel.cargar_muestra_actual()
    panel.ejecutar_calculo()
    assert panel.grafica.series, "la pestana Grafica debe tener la serie del oscilador"
    assert len(panel.grafica.series[0][1]) >= 50
    assert "este resultado no tiene gráfica" not in panel.lbl_grafica_desc.text()
    panel.deleteLater()