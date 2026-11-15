# SPDX-License-Identifier: MIT
"""CI-13 ola 12: ventana de ejercicios de circuitos (Qt sin pantalla)."""

from __future__ import annotations

import json
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication  # noqa: E402

from academic_core.application.circuits_exercises import CircuitExercisesService  # noqa: E402
from academic_core.infrastructure.circuit_exercises import CircuitExercisesRepository  # noqa: E402
from academic_core.infrastructure.database import Database  # noqa: E402
from academic_core.ui.circuits_ejercicios import EjerciciosPanel  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture()
def panel(qapp, tmp_path):
    svc = CircuitExercisesService(CircuitExercisesRepository(Database(tmp_path / "ui.db")))
    return EjerciciosPanel(svc)


def _acierta(panel):
    """Rellena la clave con el servicio (esperado de cada objetivo) y corrige."""
    from academic_core.domain.circuits.exercises import carga
    from academic_core.domain.circuits.exercises.ejercicio import Objetivo
    ej = carga(panel.crudo)
    for o in ej.objetivos:
        panel.campos[o.id].setText(o.muestra(o.referencia) if isinstance(o, Objetivo)
                                   else o.corrige("", {}).esperado)


def test_arranque_sin_ejercicio(panel):
    assert not panel.btn_corregir.isEnabled()
    assert panel.plantilla.count() == 16 and panel.nivel.count() == 5
    assert not any(b.isEnabled() for b in panel.btn_pista)


def test_generar_corregir_bien_y_mal(panel):
    panel.plantilla.setCurrentText("divisor-cargado")
    panel.nivel.setCurrentIndex(1)
    panel.btn_siguiente.click()
    assert panel.crudo is not None and "divisor" in panel.enunciado.toPlainText().lower()
    assert set(panel.campos) == {"vo0", "rp", "vo", "eps"}
    panel.btn_corregir.click()                                    # sin respuestas
    assert "Veredicto: incorrecto" in panel.resultado.toPlainText()
    _acierta(panel)
    panel.btn_corregir.click()
    txt = panel.resultado.toPlainText()
    assert "Veredicto: correcto" in txt and "Intento guardado" in txt


def test_no_repite_ejercicios(panel):
    vistos = set()
    for _ in range(5):
        panel.btn_siguiente.click()
        d = panel.svc.descripcion(panel.crudo)["digest"]
        assert d not in vistos
        vistos.add(d)


def test_trampas_segun_la_plantilla(panel):
    panel.plantilla.setCurrentText("divisor-cargado")
    assert list(panel.trampas) == ["unidad-mA"]
    panel.trampas["unidad-mA"].setChecked(True)
    panel.btn_siguiente.click()
    assert "is" in panel.campos
    panel.plantilla.setCurrentText("routh-estabilidad")
    assert panel.trampas == {}


def test_pistas_en_estudio_y_no_en_examen(panel):
    panel.plantilla.setCurrentText("rc-conmutacion")
    panel.btn_siguiente.click()
    assert all(b.isEnabled() for b in panel.btn_pista)
    panel.objetivo_pista.setCurrentIndex(1)
    panel.btn_pista[1].click()
    assert panel.resultado.toPlainText().startswith("Pista 2:")
    panel.btn_pista[2].click()
    assert panel.resultado.toPlainText().count("\n") >= 2
    panel.modo.setCurrentIndex(1)                                 # examen
    assert not any(b.isEnabled() for b in panel.btn_pista)
    panel.pista(1)                                                # aunque se fuerce, el servicio rehúsa
    assert "examen" in panel.estado.text()
    panel.btn_corregir.click()
    assert "Pistas:" not in panel.resultado.toPlainText()


def test_siguiente_segun_fallos(panel):
    panel.plantilla.setCurrentText("linea-zin")
    panel.btn_siguiente.click()
    panel.btn_corregir.click()                                    # un fallo registrado
    panel.btn_adaptado.click()
    assert "Elegido según tus fallos" in panel.estado.text()
    assert "linea-zin" in panel.estado.text()


def test_importar_texto_correcto_y_erroneo(panel):
    e = {"format": "circuits-exercise/1", "id": "I", "enunciado": "Ley de Ohm",
         "datos": {"R": "1 kohm", "I": "2 mA"},
         "objetivos": [{"id": "v", "magnitud": "V", "unidad": "V", "puntos": 1, "formula": "V = R*I"}]}
    panel.importar_texto(json.dumps(e))
    assert "Ley de Ohm" in panel.enunciado.toPlainText() and set(panel.campos) == {"v"}
    panel.campos["v"].setText("2 V")
    panel.btn_corregir.click()
    txt = panel.resultado.toPlainText()
    assert "Veredicto: correcto" in txt and "Intento no guardado" in txt
    panel.importar_texto("{ no json")
    assert panel.estado.text().startswith("Error:")
    assert set(panel.campos) == {"v"}                              # lo anterior sigue ahí


def test_todos_los_tipos_tienen_ayuda_y_nombre_accesible(panel):
    from academic_core.domain.circuits.exercises import tipos as T
    from academic_core.ui.circuits_ejercicios import AYUDA_TIPO
    assert set(T.TIPOS) | {"numerico"} <= set(AYUDA_TIPO)
    panel.btn_siguiente.click()
    assert all(e.accessibleName().startswith("Respuesta ") for e in panel.campos.values())


def test_lanzador_en_el_panel_de_circuitos(qapp, tmp_path, monkeypatch):
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "db"))
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    assert app.circuit_exercises.plantillas()
    from academic_core.ui.circuits import EngineeringPanel as CircuitsPanel
    p = CircuitsPanel(app)
    abierto = []
    import academic_core.ui.circuits_ejercicios as M
    monkeypatch.setattr(M, "abre_dialogo", lambda parent, a, *x: abierto.append(a))
    p.btn_ejercicios.click()
    assert abierto == [app]


# ---------------------------------------------------------------------------
# abrir en el laboratorio y cargar la respuesta (§15.5, §15.4.3.4)
# ---------------------------------------------------------------------------

RC = "R1 IN OUT 1k\nC1 OUT 0 1u"


def _crudo_con_esquema():
    return {"format": "circuits-exercise/1", "id": "EX-RC", "enunciado": "Un RC.",
            "esquema": "Filtro RC\nV1 IN 0 5\nR1 IN OUT 1k\nC1 OUT 0 1u\n",
            "datos": {}, "objetivos": [{"id": "c", "tipo": "circuito", "puntos": 2, "referencia": RC,
                                        "frecuencias": ["1 kHz"]}]}


@pytest.fixture()
def lab(qapp, tmp_path, monkeypatch):
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "db2"))
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    app.engineering.create_project("P1")
    refrescos = []
    p = EjerciciosPanel(app.circuit_exercises, ingenieria=app.engineering,
                        proyecto=lambda: "P1", refresca=lambda: refrescos.append(1))
    p.refrescos = refrescos
    p.app = app
    return p


def test_abrir_el_circuito_adjunto_y_cargar_la_respuesta(lab):
    lab.importar_texto(json.dumps(_crudo_con_esquema()))
    assert lab.btn_lab.isEnabled() and lab.btn_resp.isEnabled()
    lab.btn_lab.click()
    assert "Circuito «Filtro RC»" in lab.estado.text() and lab.refrescos
    assert "Filtro RC" in lab.app.engineering.repo.circuits_of("P1")
    lab.campos["c"].setText("R1 IN OUT 2k\nC1 OUT 0 0.5u")
    lab.btn_resp.click()
    assert "nudo OUT" in lab.estado.text() and "No se destaca" in lab.estado.text()
    nombres = lab.app.engineering.repo.circuits_of("P1")
    assert any("(respuesta)" in n for n in nombres)
    c = lab.app.engineering.repo.load_circuit("P1", next(n for n in nombres if "(respuesta)" in n))
    assert {x.ref for x in c.components} >= {"R1", "C1", "V99999"}


def test_sin_proyecto_o_sin_esquema_no_hace_nada(lab):
    lab.proyecto = lambda: None
    lab.importar_texto(json.dumps(_crudo_con_esquema()))
    lab.btn_lab.click()
    assert "Elige antes un proyecto" in lab.estado.text()
    sin = _crudo_con_esquema()
    del sin["esquema"]
    lab.importar_texto(json.dumps(sin))
    assert not lab.btn_lab.isEnabled()


def test_respuesta_ilegible_no_se_carga(lab):
    lab.importar_texto(json.dumps(_crudo_con_esquema()))
    lab.campos["c"].setText("esto no es una red")
    lab.btn_resp.click()
    assert lab.estado.text().startswith("Error:")
    assert not any("(respuesta)" in n for n in lab.app.engineering.repo.circuits_of("P1"))
