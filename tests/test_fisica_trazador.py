"""Los dos observadores del paso a paso recogen lo mismo; el de 3.12+ no pierde pasos en bucles largos."""

import copy
import sys

import pytest

from academic_core.domain.circuits.physics import sustituciones
from academic_core.domain.circuits.physics.calculadoras import OPERACIONES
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
