"""Fallos encontrados al releer cinemática y dinámica línea a línea."""

import pytest

from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.physics.muestras import MUESTRAS


def _calc(op, **cambios):
    return calcular({"operacion": op, "entrada": {**MUESTRAS[op], **cambios}})


@pytest.mark.parametrize("op, cambios", [
    ("analisis_datos_discretos_1d", {"t": [0, 1, 1], "x": [0, 1, 5]}),
    ("movimiento_relativo_rotatorio", {"v_rel": [1, 0]}),
    ("gravedad_efectiva", {"h": -3000000}),
    ("impulso_y_momento_lineal", {"delta_t": 0}),
    ("curva_peraltada_rozamiento", {"cilindro_vertical": False, "theta_grados": 120}),
    ("escalera_apoyada_estatica", {"M_persona": 70, "L_persona": 50}),
])
def test_los_datos_sin_sentido_se_rechazan(op, cambios):
    with pytest.raises(Exception) as fallo:
        _calc(op, **cambios)
    assert type(fallo.value).__name__ == "ValidationError"


def test_el_arrastre_incluye_la_rotacion():
    r = _calc("movimiento_relativo_rotatorio", omega=[0, 0, 2], r_prime=[1, 0, 0], v_a=[0, 0, 0],
              a_a=[0, 0, 0], alpha=[0, 0, 0])
    assert r.valores["v_arrastre"] == pytest.approx([0, 2, 0])
    assert r.valores["a_arrastre"] == pytest.approx([-4, 0, 0])


def test_magnitudes_grandes_no_dan_discrepancia_por_redondeo():
    assert _calc("integrar_aceleracion_1d", tipo="constante", alpha=9.8, v0=0, x0=0, t=20000).ok
    r = _calc("componentes_intrinsecas", v=[1, 1, 1], a=[3e8, 3e8, 3e8])
    assert r.ok and r.valores["a_n"] == 0.0


def test_masa_variable_con_caudal_distinto_por_tramo_es_tsiolkovsky():
    import math

    r = _calc("masa_variable_general", tiempos_s=[0, 1, 2], masas_kg=[100, 99, 50],
              fuerzas_externas_N=[0, 0, 0], velocidad_escape_relativa_m_s=2000, velocidad_inicial_m_s=0)
    assert r.ok
    assert r.valores["velocidad_final_m_s"] == pytest.approx(2000 * math.log(2), rel=1e-6)
