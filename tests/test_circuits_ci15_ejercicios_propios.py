# SPDX-License-Identifier: MIT
"""CI-15 fila 5.5 (§18.3): «los ejercicios creados por el alumno se guardan como datos de
usuario». Antes de la migración 032 un ejercicio importado se perdía al cerrar la ventana.

El oráculo de lo guardado es el propio JSON de entrada (vuelve igual, sin pasar por el
servicio) y una base abierta de nuevo desde el fichero, no la misma conexión.
"""

from __future__ import annotations

import json
import os
import sqlite3

import pytest

from academic_core.application.circuits_exercises import CircuitExercisesService
from academic_core.errors import ValidationError
from academic_core.infrastructure.circuit_exercises import CircuitExercisesRepository
from academic_core.infrastructure.database import Database


def _ej(ident="I", r="1 kohm"):
    return {"format": "circuits-exercise/1", "id": ident, "enunciado": "Ley de Ohm",
            "datos": {"R": r, "I": "2 mA"},
            "objetivos": [{"id": "v", "magnitud": "V", "unidad": "V", "puntos": 1,
                           "formula": "V = R*I"}]}


def _svc(ruta):
    return CircuitExercisesService(CircuitExercisesRepository(Database(ruta)))


def test_se_guarda_y_sobrevive_a_reabrir_la_base(tmp_path):
    ruta = tmp_path / "a.db"
    r = _svc(ruta).guarda_propio("alumno", _ej())
    assert r["nuevo"] and r["digest"].startswith("sha256:")
    otra = _svc(ruta)                                   # base abierta de nuevo
    [m] = otra.propios("alumno")
    assert m["ejercicio"] == _ej() and m["id"] == "I" and m["origen"] == "importado"
    assert m["digest"] == r["digest"]
    otra.carga(m["ejercicio"])                          # lo guardado se puede reabrir
    cx = sqlite3.connect(ruta)                          # y está en la tabla, no en memoria
    assert cx.execute("SELECT COUNT(*) FROM circuit_exercises_own").fetchone()[0] == 1
    cx.close()


def test_no_duplica_y_separa_alumnos_y_borra(tmp_path):
    s = _svc(tmp_path / "b.db")
    assert s.guarda_propio("alumno", _ej())["nuevo"]
    assert not s.guarda_propio("alumno", _ej())["nuevo"]         # mismo digest
    assert s.guarda_propio("alumno", _ej("J", "2 kohm"))["nuevo"]
    assert s.propios("otra") == []
    assert [m["id"] for m in s.propios("alumno")] == ["I", "J"]  # orden de guardado
    d = s.propios("alumno")[0]["digest"]
    assert not s.borra_propio("otra", d)                         # no borra lo ajeno
    assert s.borra_propio("alumno", d) and not s.borra_propio("alumno", d)
    assert [m["id"] for m in s.propios("alumno")] == ["J"]


def test_rechaza_lo_invalido_sin_guardar(tmp_path):
    s = _svc(tmp_path / "c.db")
    malo = _ej()
    del malo["objetivos"]
    for crudo, origen in ((malo, "importado"), (_ej(), "otro")):
        with pytest.raises(ValidationError):
            s.guarda_propio("alumno", crudo, origen)
    grande = _ej()
    grande["enunciado"] = "x" * (s.MAX_PROPIO + 1)
    with pytest.raises(ValidationError):
        s.guarda_propio("alumno", grande)
    assert s.propios("alumno") == []
    with pytest.raises(ValidationError):                         # sin repositorio
        CircuitExercisesService().guarda_propio("alumno", _ej())


# -- interfaz -----------------------------------------------------------------------------
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(scope="module")
def qapp():
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def test_importar_lo_guarda_y_un_panel_nuevo_lo_reabre(qapp, tmp_path):
    from academic_core.ui.circuits_ejercicios import EjerciciosPanel
    ruta = tmp_path / "ui.db"
    p = EjerciciosPanel(_svc(ruta))
    assert p.mios.count() == 0 and not p.btn_abrir_mio.isEnabled()
    p.importar_texto(json.dumps(_ej()))
    assert "Guardado en «Mis ejercicios» (1 nuevo)" in p.estado.text()
    p.importar_texto(json.dumps(_ej()))
    assert "Ya estaba" in p.estado.text() and p.mios.count() == 1
    p.importar_texto("{ no json")                                # error: no guarda nada
    assert p.mios.count() == 1

    q = EjerciciosPanel(_svc(ruta))                               # «cerrar y volver a abrir»
    assert q.mios.count() == 1 and q.crudo is None
    q.btn_abrir_mio.click()
    assert q.crudo == _ej() and set(q.campos) == {"v"}
    q.btn_quitar_mio.click()
    assert q.mios.count() == 0 and not q.btn_quitar_mio.isEnabled()
    assert EjerciciosPanel(_svc(ruta)).mios.count() == 0


def test_sin_repositorio_importa_sin_guardar(qapp):
    from academic_core.ui.circuits_ejercicios import EjerciciosPanel
    p = EjerciciosPanel(CircuitExercisesService())
    p.importar_texto(json.dumps(_ej()))
    assert p.crudo == _ej() and "Mis ejercicios" not in p.estado.text()
    assert p.mios.count() == 0
