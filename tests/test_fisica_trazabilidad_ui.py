"""Unidades completadas por nombre y recorrido de las 333 operaciones por el panel real."""

import importlib.util
import pathlib

import pytest

from academic_core.domain.circuits.physics.unidades_declaradas import completar, unidad_por_nombre


@pytest.mark.parametrize("clave, unidad", [
    ("velocidad_m_s", "m/s"), ("campo_electrico_V_m", "V/m"), ("energia_cinetica_J", "J"), ("x_eval_m", "m"),
    ("factor_lorentz_gamma", "1"), ("fraccion_L", "1"), ("rendimiento_porcentaje", "%"),
    ("numero_moleculas_N", "1"), ("modulo_A", ""), ("u_E", ""), ("e_t", ""), ("masa_nucleo_u", "u"),
])
def test_unidad_por_nombre(clave, unidad):
    assert unidad_por_nombre(clave) == unidad


def test_no_pisa_lo_declarado_ni_pone_unidad_a_textos():
    unidades = completar({"dist_m": 1.0, "modo_m": "tracción", "v_m_s": 2.0}, {"v_m_s": "km/h"})
    assert unidades == {"v_m_s": "km/h", "dist_m": "m"}


PARTES = 8


@pytest.mark.parametrize("parte", range(PARTES))
def test_las_333_operaciones_abren_calculan_y_muestran_en_el_panel(qtbot, parte):
    ruta = pathlib.Path(__file__).resolve().parents[1] / "tools/physics_trazabilidad_ui.py"
    spec = importlib.util.spec_from_file_location("trazabilidad_ui", ruta)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    filas = modulo.recorrer(parte, PARTES)
    assert len(filas) == len(range(parte, 333, PARTES))  # las partes suman las 333
    for criterio in ("menú", "calcula", "magnitudes visibles", "paso a paso", "fórmulas"):
        assert not [f["operacion"] for f in filas if not f[criterio]], criterio


def test_ninguna_magnitud_numerica_de_los_ejemplos_queda_sin_unidad():
    from academic_core.domain.circuits.physics.calculadoras import calcular
    from academic_core.domain.circuits.physics.muestras import MUESTRAS

    sin = [(op, k) for op, m in MUESTRAS.items()
           for r in [calcular({"operacion": op, "entrada": m})]
           for k, v in r.valores.items()
           if not (k in r.unidades and r.unidades[k]) and v is not None and not isinstance(v, (bool, str))]
    assert sin == []
