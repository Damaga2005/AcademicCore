# SPDX-License-Identifier: MIT
"""CI-14: panel del tutor (Qt sin pantalla) y su enganche con el laboratorio (§16.2, §16.3, §16.7)."""

from __future__ import annotations

import os
import zipfile

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication  # noqa: E402

from academic_core.domain.circuits.circuits.spice import parse_spice  # noqa: E402
from academic_core.ui.circuits_tutor import ALUMNO, TutorPanel  # noqa: E402

NET = "br\nV1 A 0 12\nR1 A B 1k\nR2 B 0 2k\nR3 B C 3k\nR4 C 0 1k\nR5 A C 4k\n.end\n"


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture()
def core(tmp_path, monkeypatch):
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "d"))
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    return app


@pytest.fixture()
def panel(qapp, core):
    c = parse_spice(NET)[0]
    pintado = []
    p = TutorPanel(core.circuit_tutor, lambda: NET, pinta=lambda r, n: pintado.append((tuple(r), tuple(n))),
                   referencias=lambda: [x.ref for x in c.components], nudos=lambda: sorted(c.nets))
    p.pintado = pintado
    return p


def test_arranque_sin_resolucion(panel):
    assert not panel.btn_pregunta.isEnabled() and not panel.btn_guarda.isEnabled()
    assert panel.nivel.count() == 5 and panel.nivel.currentData() == "pasos"
    assert panel.tabs.count() == 8          # 2026-11-28: «Aplica tú el paso»


def test_explicar_muestra_texto_sello_y_recorre_pasos_pintando_el_esquema(panel):
    panel.btn_explica.click()
    assert "Resolución DC" in panel.texto.toPlainText() and "Verificado por segundo camino" in panel.estado.text()
    assert panel.paso == 1 and panel.etiqueta_paso.text() == "Paso 1 de 10" and not panel.btn_ant.isEnabled()
    for _ in range(5):
        panel.btn_sig.click()
    assert panel.paso == 6 and panel.etiqueta_paso.text() == "Paso 6 de 10"
    assert panel.pintado[-1] == (("R3", "R4", "R5"), ("A", "B", "C"))
    panel.btn_ant.click()
    assert panel.paso == 5
    panel.ve_paso(99)
    panel.ve_paso(0)
    assert panel.paso == 5                                   # fuera de rango: no se mueve
    for _ in range(10):
        panel.btn_sig.click()
    assert panel.paso == 10 and not panel.btn_sig.isEnabled()   # 10: con la matriz (CI-14, 2026-11-27)


def test_el_nivel_se_recuerda_por_usuario_y_reexplica(panel, core):
    panel.btn_explica.click()
    panel.nivel.setCurrentIndex(0)                          # frase
    assert core.circuit_tutor.nivel_de(ALUMNO) == "frase"
    assert panel.texto.toPlainText().count("\n") <= 4
    panel.nivel.setCurrentIndex(4)                          # demostración
    assert "Demostración" in panel.texto.toPlainText()


def test_sin_circuito_o_circuito_irresoluble_se_dice(qapp, core):
    p = TutorPanel(core.circuit_tutor, lambda: None)
    p.btn_explica.click()
    assert "abre antes un circuito" in p.estado.text() and p.informe is None
    p2 = TutorPanel(core.circuit_tutor, lambda: "x\nR1 A B 1k\n.end\n")
    p2.btn_explica.click()
    assert p2.estado.text().startswith("Error") and not p2.btn_guarda.isEnabled()


def test_preguntas_frecuentes_y_lo_que_no_encaja(panel):
    panel.btn_explica.click()
    panel.pregunta.setText("¿por qué usas nodos?")
    panel.btn_pregunta.click()
    assert "NODAL" in panel.respuesta.toPlainText() and panel.paso == 2
    panel.pregunta.setText("¿cuál es la capital de Francia?")
    panel.btn_pregunta.click()
    assert "No puedo responder" in panel.respuesta.toPlainText()


def test_predice_y_corrige(panel):
    panel.btn_explica.click()
    panel.btn_estudio.click()
    assert "método" in panel.estudio_q.text()
    panel.estudio_a.setText("NODAL")
    panel.btn_responde.click()
    assert "✔" in panel.estudio_out.toPlainText()
    n = 0
    while panel.sesion.actual is not None:
        panel.estudio_a.setText("???")
        panel.btn_responde.click()
        n += 1
    assert "Terminado" in panel.estudio_q.text() and n >= 5
    panel.btn_responde.click()                                # no revienta sin preguntas


def test_encuentra_el_error(panel):
    panel.btn_explica.click()
    panel.btn_error.click()
    assert panel.desafio is not None and "0: " in panel.error_lineas.toPlainText()
    panel.error_indice.setText(str(panel.desafio.indice))
    panel.btn_error_ok.click()
    assert panel.error_out.text().startswith("✔")
    panel.error_indice.setText("x")
    panel.btn_error_ok.click()
    assert panel.error_out.text().startswith("✘")


def test_que_pasaria_si_y_propagar_y_metodos(panel):
    panel.btn_explica.click()
    panel.si_ref.setText("R2")
    panel.si_valor.setText("4k")
    panel.btn_propaga.click()
    assert "R2 = 4k" in panel.si_out.toPlainText() and "→" in panel.si_out.toPlainText()
    panel.btn_si.click()
    assert "sensibilidad normalizada" in panel.si_out.toPlainText()
    panel.si_ref.setText("R9")
    panel.btn_propaga.click()
    assert panel.estado.text().startswith("Error")
    panel.btn_metodos.click()
    assert "NODAL: aplica" in panel.metodos_out.toPlainText()


def test_cuaderno_guardar_y_exportar(panel, core, tmp_path):
    panel.btn_explica.click()
    panel.notas.setPlainText("mis notas de clase")
    panel.btn_guarda.click()
    assert "Cuaderno guardado" in panel.cuaderno_out.text()
    panel.btn_guarda.click()
    assert "ya estaba guardado" in panel.cuaderno_out.text()
    assert len(core.circuit_tutor.cuadernos(ALUMNO)) == 1
    md = tmp_path / "c.md"
    panel.exporta_a(str(md), "md")
    t = md.read_text(encoding="utf-8")
    assert "mis notas de clase" in t and "## Convenciones declaradas" in t
    dx = tmp_path / "c.docx"
    panel.exporta_a(str(dx), "docx")
    assert zipfile.is_zipfile(dx)
    panel.exporta_a("/no/existe/c.md", "md")
    assert panel.estado.text().startswith("Error")


# -- el laboratorio: botón, bloqueo en examen, pintado -------------------------------------------

@pytest.fixture()
def lab(qtbot, core):
    from academic_core.ui.circuits import EngineeringPanel
    core.engineering.create_project("P")
    c = parse_spice(NET)[0]
    c.name = "puente"
    core.engineering.save_circuit("P", c)
    page = EngineeringPanel(core)
    qtbot.addWidget(page)
    page.resize(1300, 800)
    page.show()
    page.refresh_projects()
    page.projects.setCurrentRow(0)
    page.circuits.setCurrentRow(0)
    return core, page


def test_boton_explicar_abre_ventana_no_modal_y_pinta_en_el_lienzo(lab, qtbot):
    core, page = lab
    page.btn_tutor.click()
    d = page._dialogo_tutor
    assert d.isVisible() and not d.isModal()
    d.panel.btn_explica.click()
    assert d.panel.informe is not None
    for _ in range(5):
        d.panel.btn_sig.click()
    assert d.panel.paso == 6
    assert page.schematic.canvas.selected_refs == ("R3", "R4", "R5")
    assert page.schematic.canvas.red_resaltada == "A"
    d.close()


def test_en_examen_el_laboratorio_bloquea_la_explicacion(lab, monkeypatch):
    core, page = lab
    from academic_core.domain.circuits.exercises import restricciones as RS
    page._sesion = RS.Sesion({}, "examen")
    avisos = []
    import academic_core.ui.circuits as M
    monkeypatch.setattr(M, "show_ui_error", lambda parent, e, t: avisos.append(str(e)))
    page._dialogo_tutor = None
    page.btn_tutor.setEnabled(True)
    page._tutor()
    assert avisos and "bloquea la explicación" in avisos[0] and page._dialogo_tutor is None
    page._sesion = None
