"""Los dos observadores del paso a paso recogen lo mismo; el de 3.12+ no pierde pasos en bucles largos."""

import copy
import sys

import pytest

from academic_core.domain.circuits.physics import sustituciones
from academic_core.domain.circuits.physics.calculadoras import OPERACIONES, calcular
from academic_core.domain.circuits.physics.contrato import Trace, normalizar_entradas
from academic_core.domain.circuits.physics.muestras import MUESTRAS


def _pasos(op, umbral):
    entrada = normalizar_entradas(copy.deepcopy(MUESTRAS[op]))
    recogidos = sustituciones._observar(OPERACIONES[op], entrada, Trace(), umbral)
    return [(p["nombre"], p["expresion"], p["resultado"], p["latex"]) for p in recogidos]


@pytest.mark.skipif(not hasattr(sys, "monitoring"), reason="sys.monitoring es de Python 3.12")
def test_con_monitoring_salen_los_mismos_pasos_que_con_settrace():
    for op in MUESTRAS:
        viejo, nuevo = _pasos(op, 0), _pasos(op, None)
        siguientes = iter(nuevo)
        # settrace se rinde a las 20 000 líneas: ahí monitoring puede dar pasos de más, nunca de menos
        assert all(p in siguientes for p in viejo), op


def test_las_comprobaciones_van_aparte_y_los_indices_se_sustituyen():
    def desarrollo(op):
        return calcular({"operacion": op, "entrada": copy.deepcopy(MUESTRAS[op])}).desarrollo().steps

    pasos = {s.label: s for s in desarrollo("integrar_aceleracion_1d")}
    # a es resultado; h y el error de v solo sirven al sello
    assert "Cálculo de a" in pasos and "Cálculo de v" not in pasos  # v ya sale en la fórmula del motor
    assert "Cálculo de h" not in pasos
    assert {"Comprobación: cálculo de h", "Comprobación: cálculo de errorᵥ"} <= set(pasos)
    etiquetas = [s.label for s in desarrollo("integrar_aceleracion_1d")]
    assert etiquetas.index("Cálculo de a") < etiquetas.index("Comprobación: cálculo de h")
    # ts[-1] - ts[0] se escribe con sus números
    delta = next(s for s in desarrollo("analisis_datos_discretos_1d") if s.label == "Cálculo de Δtₜₒₜ")
    assert "10 - 0" in delta.latex


@pytest.mark.parametrize("op", sorted(MUESTRAS))
def test_las_sustituciones_no_ensenan_codigo_ni_nombres_internos(op):
    res = calcular({"operacion": op, "entrada": copy.deepcopy(MUESTRAS[op])})
    for paso in res.desarrollo().steps:
        if paso.rule != "fisica.guia.sustitucion":
            continue
        assert paso.before == "" and paso.latex, paso.label
        assert "_" not in paso.label and "_" not in paso.after, paso.label
