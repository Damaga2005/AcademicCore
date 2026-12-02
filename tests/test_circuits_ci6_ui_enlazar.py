# SPDX-License-Identifier: MIT
"""CI-6 §8.11 (2026-12-02): crear desde la pantalla el enlace de un informe de
simulación con un ejercicio (antes la pantalla solo listaba los guardados).

Oráculos:
- el enlace guardado es el que daría `simulacion_maestria.enlaza` para ese
  mismo resultado (misma huella) y la tabla lo enseña al momento;
- la predicción del estudiante se compara con la simulación sellada (5 V del
  divisor, a mano) y la maestría se mueve como con el corrector: un acierto sube
  α; enlazar otra vez el mismo informe no suma (la sesión es la huella);
- un formulario mal rellenado no guarda nada y el mensaje dice por qué;
- un trabajo que no ha terminado bien no se puede enlazar.

Límites: Qt sin pantalla; la cola corre de verdad (otro hilo).
"""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from academic_core.application import simulacion_maestria as SM  # noqa: E402
from academic_core.domain.circuits.circuit import Circuit, Component  # noqa: E402
from academic_core.domain.circuits.units import parse_quantity as q  # noqa: E402

SUBJ = "subject:cce"
C1 = "concept:cce:c:00001"


def divisor() -> Circuit:
    c = Circuit("div")
    c.add(Component("V1", "V", q("10 V"), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "n"}))
    c.add(Component("R2", "R", q("1 kohm"), {"1": "n", "2": "0"}))
    return c


@pytest.fixture()
def app(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.domain import entities as E
    from academic_core.domain.planning import StudyConcept
    a = AcademicApp(Settings.load())
    a.settings.ensure_dirs()
    a.academic.add_subject(E.Subject(SUBJ, "CCE", "Componentes", "CCE"))
    a.personal.add_concept(StudyConcept(C1, SUBJ, "divisor"))
    return a


@pytest.fixture()
def paneles(app):
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from academic_core.ui.simulacion_cola import PanelCola, PanelEnlaces
    cola = PanelCola(lambda _tipo: divisor())
    enl = PanelEnlaces(app.engineering.repo, cola=cola, practica=app.practice,
                       reloj=lambda: "2026-12-02T10:00:00+00:00")
    yield cola, enl
    cola.cierra()


def _op_hecho(cola):
    cola.tipo.setCurrentText("OP")
    cola.params.setText("{}")
    tid = cola.encola()
    t = cola.cola.espera(tid, timeout=60)
    assert t.estado == "hecho"
    return tid, t


def _rellena(enl, medida="n", pred="5"):
    enl.ejercicio.setText("CI-CCE-03")
    enl.tema.setText("topic:cce:t02")
    enl.conceptos.setText(C1)
    enl.medida.setText(medida)
    enl.prediccion.setText(pred)


def test_crea_el_enlace_lo_guarda_y_lo_enseña(app, paneles):
    cola, enl = paneles
    tid, t = _op_hecho(cola)
    assert enl.actualiza_trabajos() == 1 and enl.trabajo.currentData() == tid
    enl.muestra("lab", "div")
    _rellena(enl)
    huella = enl.enlaza()
    esperado = SM.enlaza(t.resultado, SM.EnlaceEjercicio("CI-CCE-03", "topic:cce:t02", (C1,)))
    assert huella == esperado.digest
    ((leido, fila),) = SM.enlaces(app.engineering.repo, "lab", "div")
    assert leido == esperado and fila["creado"] == "2026-12-02T10:00:00+00:00"
    assert enl.tabla.rowCount() == 1 and enl.tabla.item(0, 4).text() == "5 (✓)"
    assert "maestría: 1 evidencias aplicadas" in enl.mensaje.text()
    st = app.practice.mastery.get_mastery(app.practice.student_id, C1)
    assert st is not None and st.alpha > st.beta
    # enlazar otra vez el mismo informe: misma huella, la maestría no suma
    assert enl.enlaza() == huella
    assert app.practice.mastery.get_mastery(app.practice.student_id, C1) == st
    assert len(SM.enlaces(app.engineering.repo, "lab", "div")) == 1


def test_un_fallo_sube_beta(app, paneles):
    cola, enl = paneles
    _op_hecho(cola)
    enl.actualiza_trabajos()
    _rellena(enl, pred="2.5")
    enl.enlaza()
    st = app.practice.mastery.get_mastery(app.practice.student_id, C1)
    assert st.beta > st.alpha


def test_sin_prediccion_solo_guarda_el_enlace(app, paneles):
    cola, enl = paneles
    _op_hecho(cola)
    enl.actualiza_trabajos()
    _rellena(enl, medida="", pred="")
    assert enl.enlaza() is not None
    assert app.practice.mastery.get_mastery(app.practice.student_id, C1) is None
    assert "maestría" not in enl.mensaje.text()


@pytest.mark.parametrize("campo,valor", [("ejercicio", "CCE-03"), ("tema", "tema"),
                                          ("conceptos", ""), ("medida", "no-existe")])
def test_formulario_mal_rellenado_no_guarda_nada(app, paneles, campo, valor):
    cola, enl = paneles
    _op_hecho(cola)
    enl.actualiza_trabajos()
    _rellena(enl)
    getattr(enl, campo).setText(valor)
    assert enl.enlaza() is None
    assert enl.mensaje.text().startswith("No se enlaza")
    assert SM.enlaces(app.engineering.repo) == []


def test_sin_trabajo_terminado_no_se_puede_enlazar(app, paneles):
    _cola, enl = paneles
    assert enl.actualiza_trabajos() == 0 and not enl.btn_enlazar.isEnabled()
    assert enl.enlaza() is None and "no hay un trabajo" in enl.mensaje.text()
