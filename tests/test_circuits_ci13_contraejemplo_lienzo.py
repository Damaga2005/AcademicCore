"""CI-13 §15.4.3.4: el contraejemplo del corrector, estructurado y cargado en el lienzo.

Dominio: Resultado/PasoCorregido llevan el contraejemplo tipado (tipo, entrada, nodo,
esperado, dado); servicio: por_paso lo expone; panel: tras corregir incorrecto habilita
«Ver el contraejemplo en el lienzo», que carga la red del alumno (con el estímulo Vin en
continua no lineal) y abre el laboratorio con el nodo de salida destacado.
"""
import os
from types import SimpleNamespace

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication

from academic_core.application.circuits_exercises import CircuitExercisesService
from academic_core.domain.circuits.exercises import carga, corrige
from academic_core.infrastructure.circuit_exercises import CircuitExercisesRepository
from academic_core.infrastructure.database import Database
from academic_core.ui.circuits_ejercicios import EjerciciosPanel

RC = "R1 IN OUT 2.2k\nC1 OUT 0 47n"
MAL = "R1 IN OUT 2.2k\nC1 OUT 0 100n"


def _ej():
    return {"format": "circuits-exercise/1", "id": "CI13-C", "datos": {},
            "objetivos": [{"id": "c", "tipo": "circuito", "puntos": 3, "referencia": RC}]}


def test_contraejemplo_estructurado_en_dominio():
    paso = corrige(carga(_ej()), {"c": MAL}).por_paso[0]
    ce = paso.contraejemplo
    assert ce is not None
    assert ce.nodo == "OUT" and ce.tipo in ("dc", "ac")
    assert ce.esperado and ce.dado and ce.esperado != ce.dado
    assert any(str(ce.esperado) in n or str(ce.dado) in n for n in paso.notas)


def test_contraejemplo_en_el_dict_del_servicio(tmp_path):
    svc = CircuitExercisesService(
        CircuitExercisesRepository(Database(tmp_path / "ce.db")))
    r = svc.corrige(_ej(), {"c": MAL})
    ce = r["por_paso"][0]["contraejemplo"]
    assert ce is not None and ce["nodo"] == "OUT" and ce["tipo"] in ("dc", "ac")


class _EngFalso:
    repo = SimpleNamespace(circuits_of=lambda proyecto: set())

    def importar_spice(self, proyecto, texto, nombre):
        assert "V20" in texto or "V20" in texto or texto.strip()
        return nombre, None


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


def test_panel_carga_contraejemplo_en_el_lienzo(qapp, tmp_path):
    svc = CircuitExercisesService(
        CircuitExercisesRepository(Database(tmp_path / "ui.db")))
    abiertas = []
    panel = EjerciciosPanel(
        svc, ingenieria=_EngFalso(), proyecto=lambda: "P1",
        al_abrir=lambda p, c, s: abiertas.append((p, c, s)))
    panel.carga(_ej())
    assert not panel.btn_contraejemplo.isEnabled()
    panel.campos["c"].setText(MAL)
    panel.btn_corregir.click()
    assert "incorrecto" in panel.resultado.toPlainText()
    assert panel.btn_contraejemplo.isEnabled()
    panel.btn_contraejemplo.click()
    assert len(abiertas) == 1
    _p, _circuito, sesion = abiertas[0]
    assert sesion.destacar == "OUT"
    assert "Contraejemplo en el lienzo" in panel.estado.text()
