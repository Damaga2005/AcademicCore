# SPDX-License-Identifier: MIT
"""Las operaciones optimizadas dan lo mismo que antes (valores tomados del código sin optimizar)."""

import copy

import pytest

from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.physics.muestras import MUESTRAS


@pytest.mark.parametrize("op,clave,referencia", [
    ("navier_stokes_canal_2d", "velocidad_maxima_m_s", 0.09749114956720116),
    ("simulacion_calor_1d_explicita", "T_centro_K", 300.0),
    ("simulacion_calor_2d_explicita", "T_centro_K", 300.0),
    ("esperanzas_hidrogenoides", "energia_cinetica_media_J", 2.1798723611035847e-18),
    ("rotacion_libre_euler_general", "omega1_en_t_rad_s", -0.8297699466112403),
    ("periodo_oscilacion_cuadratura", "periodo_s", 0.9563471703058112),
])
def test_el_resultado_no_cambia_al_optimizar(op, clave, referencia):
    r = calcular({"operacion": op, "entrada": copy.deepcopy(MUESTRAS[op])})
    assert r.valores[clave] == pytest.approx(referencia, rel=1e-12, abs=0)
