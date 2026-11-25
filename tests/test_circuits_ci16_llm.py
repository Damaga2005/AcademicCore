# SPDX-License-Identifier: MIT
"""CI-16 D8: LLM solo con la traza, sin datos personales, y por defecto **sin** LLM.

Complementa `test_circuits_ci14_servicio_cuaderno.py` (contexto = solo la traza, verificador de
cifras, pregunta de más de 500 caracteres) con la aplicación **tal como se monta**:

* `AcademicApp` crea el tutor de Circuitos con `NullProvider`: ninguna pregunta llega a un modelo;
* con un proveedor, el identificador del alumno que se pasa a `explica` (y que se guarda para
  recordar su nivel) no aparece en nada de lo que recibe el modelo, ni la ruta de los datos.

Qué **no** cubre: lo que el alumno escriba en su pregunta o en el nombre del circuito (es su
texto y viaja tal cual); otros laboratorios con LLM.
"""

from __future__ import annotations

import json
import os

import pytest

from academic_core.application import AcademicApp
from academic_core.config import Settings
from academic_core.infrastructure.llm import LLMResponse, NullProvider, ProviderMetadata

NET = "div\nV1 IN 0 10\nR1 IN OUT 1k\nR2 OUT 0 2k\n.end\n"
ALUMNO = "maria.garcia.lopez-12345678Z"


class Graba:
    def __init__(self):
        self.llamadas = []

    def metadata(self):
        return ProviderMetadata("graba", "m", True)

    def generate(self, request):
        self.llamadas.append(request)
        return LLMResponse("V(OUT) es 6.667 V.", "graba", "m", 0, True, "")


@pytest.fixture()
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / ("datos-de-" + ALUMNO)))
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    return core


def test_por_defecto_el_tutor_de_circuitos_no_tiene_llm(app):
    tutor = app.circuit_tutor
    assert isinstance(tutor.proveedor, NullProvider)
    assert not tutor.proveedor.metadata().available
    r = tutor.pregunta(tutor.resuelve_dc(NET), "¿y qué pasa con el condensador?")
    assert r["origen"] == "ninguno"


def test_con_llm_no_viaja_el_alumno_ni_la_ruta_de_datos(app):
    tutor = app.circuit_tutor
    graba = Graba()
    tutor.proveedor = graba
    informe = tutor.resuelve_dc(NET)
    tutor.explica(informe, "resumen", student_id=ALUMNO)          # se guarda su nivel
    r = tutor.pregunta(informe, "¿y qué pasa con el condensador?")
    assert graba.llamadas and r["origen"] in ("llm", "llm-descartado")
    pedido = graba.llamadas[0]
    todo = f"{pedido.system_policy} {pedido.context} {pedido.task}"
    for secreto in (ALUMNO, "maria", "12345678", os.environ["ACORE_DATA_DIR"]):
        assert secreto.lower() not in todo.lower(), secreto
    assert set(json.loads(pedido.context)) == {"titulo", "metodo", "pasos", "resultados",
                                               "hipotesis"}
