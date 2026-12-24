# SPDX-License-Identifier: MIT
"""Oleada 2 del spec §9: cobertura fundamental (viga, elasticidad, exergia,
fibra optica, semiconductor canonico y banda/DOS) + enunciado asociado.

Valores esperados recomputados en el test desde las formulas declaradas
en cada operacion; son regresiones de comportamiento, no validacion
oficial contra soluciones publicadas (regla 11).
"""

from __future__ import annotations

import math

import pytest

from academic_core.domain.circuits.physics import muestras
from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.physics.constantes import valor as _cte
from academic_core.domain.circuits.physics.enunciado import proponer_borrador
from academic_core.domain.circuits.physics.materiales import eg_ev


def _calc(op, entrada=None):
    datos = dict(muestras.MUESTRAS[op]) if entrada is None else entrada
    return calcular({"operacion": op, "entrada": datos})


def test_viga_biapoyada_reacciones_cortante_momento():
    r = _calc("viga_biapoyada_cargas")
    assert r.ok
    assert r.valores["reaccion_izquierda_N"] == pytest.approx(125.0)
    assert r.valores["reaccion_derecha_N"] == pytest.approx(175.0)
    assert r.valores["cortante_en_x_N"] == pytest.approx(25.0)
    assert r.valores["momento_en_x_N_m"] == pytest.approx(150.0)
    with pytest.raises(Exception):
        _calc("viga_biapoyada_cargas", {"L_m": 4.0, "cargas": [[5.0, 100.0]], "x_seccion_m": 1.0})


def test_elasticidad_traccion_torsion_voladizo():
    r = _calc("elasticidad_deformacion")
    assert r.ok
    assert r.valores["tension_Pa"] == pytest.approx(1.0e7)
    assert r.valores["alargamiento_m"] == pytest.approx(1.0e-4)
    assert r.valores["energia_deformacion_J"] == pytest.approx(0.5)

    rt = _calc("elasticidad_deformacion", {
        "modo": "torsion", "torque_N_m": 10.0, "L_m": 1.0, "G_Pa": 80e9, "radio_m": 0.01})
    j = math.pi * 0.01 ** 4 / 2.0
    assert rt.ok
    assert rt.valores["tension_cortante_max_Pa"] == pytest.approx(10.0 * 0.01 / j)
    assert rt.valores["angulo_giro_rad"] == pytest.approx(10.0 / (80e9 * j))

    rv = _calc("elasticidad_deformacion", {
        "modo": "voladizo", "F_N": 100.0, "L_m": 1.0, "E_Pa": 200e9, "I_m4": 1e-6, "c_m": 0.01})
    assert rv.ok
    assert rv.valores["flecha_extremo_m"] == pytest.approx(100.0 / (3 * 200e9 * 1e-6))
    assert rv.valores["tension_maxima_Pa"] == pytest.approx(100.0 * 0.01 / 1e-6)

    with pytest.raises(Exception):
        _calc("elasticidad_deformacion", {"modo": "magia"})


def test_exergia_gas_ideal():
    r = _calc("exergia_flujo_gas_ideal")
    esperado = 1005.0 * 200.0 - 300.0 * (1005.0 * math.log(500.0 / 300.0) - 287.0 * math.log(2.0))
    assert r.ok
    assert r.valores["exergia_especifica_J_kg"] == pytest.approx(esperado)
    assert r.valores["exergia_total_J"] == pytest.approx(2.0 * esperado)


def test_fibra_optica_parametros_y_monomodo():
    r = _calc("fibra_optica_parametros")
    na = math.sqrt(1.46 ** 2 - 1.45 ** 2)
    assert r.ok
    assert r.valores["apertura_numerica"] == pytest.approx(na)
    assert r.valores["parametro_V"] == pytest.approx(2 * math.pi * 4e-6 * na / 1.55e-6)
    assert r.valores["modos_enteros_max"] == 3
    assert r.valores["perdida_total_dB"] == pytest.approx(0.4)
    rm = _calc("fibra_optica_parametros", {
        "n1": 1.46, "n2": 1.459, "radio_nucleo_m": 4e-6, "lambda_vacio_m": 1.55e-6,
        "longitud_m": 1000.0, "atenuacion_db_km": 0.2})
    assert rm.valores["modos_enteros_max"] == 1


def test_semiconductor_canonico_si_y_gaas_intrinseco():
    r = _calc("semiconductor_canonico")
    assert r.ok
    assert r.valores["Eg_eV"] == pytest.approx(eg_ev("Si", 300.0))
    assert r.valores["n_m3"] == pytest.approx(1e22, rel=1e-9)
    ri = _calc("semiconductor_canonico", {
        "material_id": "GaAs", "T_K": 300.0, "Nd_m3": 0.0, "Na_m3": 0.0})
    assert ri.ok
    assert ri.valores["n_m3"] == pytest.approx(ri.valores["p_m3"])
    assert ri.valores["n_m3"] == pytest.approx(ri.valores["ni_m3"])


def test_banda_parabolica_dos_y_derivada():
    r = _calc("banda_parabolica_dos")
    assert r.ok
    hbar = _cte("hbar")
    m_star = 0.26 * _cte("m_e")
    assert r.valores["energia_en_k_eV"] == pytest.approx(
        hbar * hbar * 1e18 / (2.0 * m_star) / _cte("e"))
    assert r.valores["velocidad_grupo_m_s"] == pytest.approx(hbar * 1e9 / m_star)
    assert r.valores["dos_en_E_por_eV_cm3"] > 0


@pytest.mark.parametrize("texto,esperado", [
    ("Una viga biapoyada de 4 m soporta dos cargas puntuales verticales. "
     "Calcula las reacciones en los apoyos.", "viga_biapoyada_cargas"),
    ("Calcula la exergia de flujo de un gas ideal respecto al estado muerto "
     "de referencia.", "exergia_flujo_gas_ideal"),
    ("Una fibra optica escalonada de nucleo 4 micras a 1550 nm: parametro V, "
     "modos y perdida.", "fibra_optica_parametros"),
    ("Barra sometida a torsion: angulo de giro y tension cortante maxima "
     "con el modulo de rigidez G.", "elasticidad_deformacion"),
])
def test_enunciado_recomienda_operaciones_oleada2(texto, esperado):
    assert proponer_borrador(texto).operacion == esperado

def test_semiconductor_canonico_con_gan():
    # El enunciado transcrito es solo el id de catalogo y el dopaje; el
    # motor resuelve Eg/ni/portadores desde el catalogo canonico (GaN).
    import math as _math
    from academic_core.domain.circuits.mathlab.verify import VERIFIED
    from academic_core.domain.circuits.physics.calculadoras import calcular
    from academic_core.domain.circuits.physics.constantes import valor as _valor
    from academic_core.domain.circuits.physics.materiales import obtener_material
    r = calcular({"operacion": "semiconductor_canonico",
                  "entrada": {"material_id": "GaN", "T_K": 300.0,
                              "Nd_m3": 1e22, "Na_m3": 0.0}})
    assert r.ok
    assert r.sello.verdict == "verificado"
    assert r.valores["Eg_eV"] == pytest.approx(3.393, abs=1e-9)
    gan = obtener_material("GaN")
    kt_ev = _valor("k_B") / _valor("e") * 300.0
    ni_esperado = _math.sqrt(gan.nc_cm3_300 * 1e6 * gan.nv_cm3_300 * 1e6) * _math.exp(
        -3.393 / (2.0 * kt_ev))
    assert r.valores["ni_m3"] == pytest.approx(ni_esperado, rel=1e-9)
    assert r.valores["n_m3"] == pytest.approx(1e22, rel=1e-9)


@pytest.mark.parametrize("nd, na", [(1e22, 0.0), (0.0, 1e20), (0.0, 1e22), (0.0, 9e23), (3e21, 5e21), (0.0, 0.0), (1e14, 5e15)])
def test_portadores_y_nivel_de_fermi_contra_aritmetica_exacta(nd, na):
    """Con mucho dopaje p la resta de la cuadrática perdía cifras (p salía casi la mitad) y el nivel de Fermi tenía el signo cambiado."""
    from decimal import Decimal, localcontext
    v = _calc("semiconductor_canonico", {"material_id": "Si", "T_K": 300.0, "Nd_m3": nd, "Na_m3": na}).valores
    with localcontext() as c:
        c.prec = 60
        ni, dif = Decimal(v["ni_m3"]), Decimal(nd) - Decimal(na)
        n = (dif + (dif * dif + 4 * ni * ni).sqrt()) / 2
        p = n - dif
    assert v["n_m3"] == pytest.approx(float(n), rel=1e-9) and v["p_m3"] == pytest.approx(float(p), rel=1e-9)
    ef = _cte("k_B") / _cte("e") * 300.0 * float((n / ni).ln())
    assert v["EF_menos_Ei_eV"] == pytest.approx(ef, abs=1e-9)
    assert (v["EF_menos_Ei_eV"] > 1e-12) == (nd > na) and (v["EF_menos_Ei_eV"] < -1e-12) == (nd < na)      # tipo n, por encima de E_i
