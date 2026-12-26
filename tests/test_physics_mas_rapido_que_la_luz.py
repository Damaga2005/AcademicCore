# SPDX-License-Identifier: MIT
"""Una velocidad clásica por encima de c no es un resultado, y un ciclo Diésel no puede quemar más volumen del que tiene."""

import copy

import pytest

from academic_core.domain.circuits.physics.calculadoras import OPERACIONES, calcular
from academic_core.domain.circuits.physics.variantes import casos, datos
from academic_core.errors import AcademicCoreError


def _run(op, caso="", **cambios):
    return calcular({"operacion": op, "entrada": copy.deepcopy(datos(op, caso)) | cambios})


@pytest.mark.parametrize("op, caso, cambios", [
    ("experiment_thomson_relacio_qm", "", {"E": 2e8}),
    ("selector_velocitats_wien", "", {"E": 1e9}),
    ("moviment_carrega_camp_magnetic", "", {"v": 4e8}),
    ("calculadora_cinematica_mru_mrua_parabolico", "mru", {"v": 4e8}),
    ("banda_parabolica_dos", "", {"masa_efectiva_rel": 1e-4}),
])
def test_mas_rapido_que_la_luz_se_rechaza(op, caso, cambios):
    with pytest.raises(AcademicCoreError, match="mayor que la de la luz"):
        _run(op, caso, **cambios)


def test_la_cuenta_clasica_pedida_a_proposito_se_hace_y_se_avisa():
    entrada = {"m": 9.109e-31, "q": 1.602e-19, "B": 1e-5, "v": 5.93e8, "theta_deg": 90.0}
    peticion = {"operacion": "moviment_carrega_camp_magnetic", "entrada": entrada}
    r = calcular({**peticion, "convenciones": {"velocidades": "clasicas"}})
    assert r.valores["radi_orbita_m"] == pytest.approx(9.109e-31 * 5.93e8 / (1.602e-19 * 1e-5))
    assert any("mayor que la de la luz" in a for a in r.avisos)
    despacio = calcular({"operacion": peticion["operacion"], "entrada": {**entrada, "v": 1e6}, "convenciones": {"velocidades": "clasicas"}})
    assert not any("de la luz" in a for a in despacio.avisos)
    with pytest.raises(AcademicCoreError, match="mayor que la de la luz"):
        calcular(peticion)


def test_una_velocidad_de_fase_si_puede_pasar_de_c():
    r = _run("calculadora_guia_ones_rectangular_i_slab", "TE11")
    assert r.valores["velocidad_fase_m_s"] > 299792458


def test_ningun_ejemplo_se_rechaza_por_esto():
    for op in OPERACIONES:
        for caso in casos(op) or [""]:
            caso = caso if isinstance(caso, str) else caso[0]
            from academic_core.domain.circuits.physics.entradas_fisicas import rechazar_mas_rapido_que_la_luz
            try:
                entrada = datos(op, caso)
            except (KeyError, AcademicCoreError):
                continue
            rechazar_mas_rapido_que_la_luz(entrada, op)


def test_diesel_con_corte_mayor_que_la_compresion():
    with pytest.raises(AcademicCoreError, match="relación de corte"):
        _run("ciclos_termicos_avanzados", "diesel", relacion_corte=30)
    assert 0 < _run("ciclos_termicos_avanzados", "diesel", relacion_corte=17.9).valores["rendimiento"] < 1
