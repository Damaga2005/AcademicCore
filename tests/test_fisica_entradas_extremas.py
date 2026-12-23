"""Entradas extremas: un «discrepa» tiene que ser verdad (datos contradictorios o no convergencia).

Los valores esperados salen de fórmulas cerradas escritas aquí, no del motor.
"""

import copy
import math

import pytest

from academic_core.errors import AcademicCoreError
from academic_core.domain.circuits.mathlab.verify import DISCREPANT, NUMERIC_ONLY, VERIFIED
from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.physics.contrato import veredicto_con_redondeo
from academic_core.domain.circuits.physics.muestras import MUESTRAS

#: operaciones que pueden discrepar al deformar su ejemplo, y por qué es correcto que lo hagan
DISCREPANCIA_JUSTIFICADA = {
    # comprueban datos del usuario, que dejan de ser compatibles entre sí
    "verificacion_contorno_interfaz", "balance_volumen_control_abierto", "destruccion_exergia_proceso",
    "condiciones_contorno_em_general", "potenciales_gauge", "ona_electromagnetica_propagacio_arbitraria",
    "dinamica_inversa_fuerza_variable",
    # el régimen declarado no corresponde al Reynolds
    "perdida_carga_darcy",
    # la simulación numérica no converge con esos datos
    "navier_stokes_canal_2d", "rotacion_libre_euler_general", "integrador_edo_convergencia",
    "simulacion_calor_1d_explicita", "presupuesto_tolerancias_optica", "presupuesto_tolerancias_correlacionado",
}


def _rutas(x, p=()):
    if isinstance(x, bool):
        return
    if isinstance(x, (int, float)):
        yield p
    elif isinstance(x, dict):
        for k, v in x.items():
            yield from _rutas(v, p + (k,))
    elif isinstance(x, list):
        for i, v in enumerate(x[:4]):
            yield from _rutas(v, p + (i,))


def _deformar(entrada, ruta, factor):
    copia = copy.deepcopy(entrada)
    nodo = copia
    for k in ruta[:-1]:
        nodo = nodo[k]
    nodo[ruta[-1]] = nodo[ruta[-1]] * factor
    return copia


def _calcular(op, **cambios):
    return calcular({"operacion": op, "entrada": {**MUESTRAS[op], **cambios}})


def test_ningun_discrepa_fuera_de_la_lista_justificada():
    sorpresas = {}
    for op, muestra in MUESTRAS.items():
        if op in DISCREPANCIA_JUSTIFICADA:
            continue
        for ruta in _rutas(muestra):
            for factor in (1e6, 1e-6, 0, -1):
                try:
                    res = calcular({"operacion": op, "entrada": _deformar(muestra, ruta, factor)})
                except Exception:  # noqa: BLE001 - aquí solo se miran los sellos
                    continue
                if res.sello.verdict == DISCREPANT:
                    sorpresas.setdefault(op, (ruta, factor, res.sello.detail))
    assert not sorpresas, sorpresas


def test_dentro_del_redondeo_no_se_decide_nada():
    assert veredicto_con_redondeo(1.0, 1.0, 1.0) == VERIFIED
    assert veredicto_con_redondeo(3e-5, 3.0002e-5, 1e7) == NUMERIC_ONLY
    assert veredicto_con_redondeo(3e-5, 30.0, 1e7) == DISCREPANT


@pytest.mark.parametrize("k1,k2,k3", [(1e8, 50.0, 100.0), (100.0, 5e-5, 100.0001), (100.0, 50.0, 1e8)])
def test_modos_acoplados_son_ortogonales_con_rigideces_dispares(k1, k2, k3):
    res = _calcular("osciladores_acoplados_modos_normales", m1_kg=1.0, m2_kg=2.0, k1_N_m=k1, k2_N_m=k2, k3_N_m=k3)
    r1, r2 = res.valores["relacion_modo1_x2_x1"], res.valores["relacion_modo2_x2_x1"]
    assert r1 * r2 == pytest.approx(-1.0 / 2.0, rel=1e-9)  # m1 + m2·r1·r2 = 0


def test_masa_variable_con_gran_relacion_de_masas_da_tsiolkovsky():
    res = _calcular("masa_variable_general", tiempos_s=[0.0, 10.0], masas_kg=[1e8, 80.0],
                    fuerzas_externas_N=[0.0, 0.0], velocidad_escape_relativa_m_s=200.0, velocidad_inicial_m_s=0.0)
    assert res.valores["velocidad_final_m_s"] == pytest.approx(200.0 * math.log(1e8 / 80.0), rel=1e-6)
    assert res.sello.verdict != DISCREPANT


@pytest.mark.parametrize("op,cambios", [
    ("generador_corrent_altern_i_bobina_giratoria", {"N": -250.0}),
    ("antena_dipol_radiacio_i_espectre", {"E_rms": -0.15}),
    ("calculadora_guia_ones_rectangular_i_slab", {"c": -3e8}),
    ("calculadora_medis_amb_perdues_general", {"epsilon_r": -4.0}),
    ("calculadora_medis_amb_perdues_general", {"tan_delta": -0.05}),
    ("trazado_optico_skew_3d", {"indices_antes": [-1.0]}),
    ("seidel_desde_geometria", {"indices_antes": [1.0, 1.7]}),
])
def test_datos_sin_sentido_se_rechazan(op, cambios):
    with pytest.raises(AcademicCoreError):
        _calcular(op, **cambios)
