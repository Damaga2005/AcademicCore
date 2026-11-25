# SPDX-License-Identifier: MIT
"""CI-16 E11: los límites que vuelven como **estado** del resultado, no como excepción.

Un transitorio que llega al tope de pasos (`MAX_TRANSIENT_STEPS`) o de muestras en memoria
(`MAX_TRANSIENT_SAMPLES`) no lanza: devuelve `TransientStatus.MAX_STEPS` con un diagnóstico en
inglés («step budget exhausted (N)»). Antes, «Análisis» y «Laboratorio» pintaban «ÉXITO» y solo
enseñaban `estado: SOLVER_FAILURE engine=max_steps`. Ahora `lab_service.aviso_de_ejecucion` lo
dice en español con el número y qué hacer, y la píldora queda en aviso (WARNING), no en éxito.

Los topes se bajan con `monkeypatch` (3 pasos, 40 muestras) para no esperar a un millón de pasos;
el camino es el real: la página, su hilo, `LabService` y el motor de transitorio.

Qué **no** cubre: otras páginas fuera de estas dos que muestren resultados de `LabService` (la
cola de CI-6 tiene su propio camino) ni el plazo de 60 s (es E10, `AC-SIM-003`).
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from types import SimpleNamespace

import pytest

import academic_core.domain.circuits.mna.transient as T
from academic_core.application import AcademicApp
from academic_core.application.lab_service import aviso_de_ejecucion
from academic_core.config import Settings


@pytest.fixture()
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "data"))
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    from academic_core.ui import dialogs as ui_dialogs
    monkeypatch.setattr(ui_dialogs, "show_message", lambda *a, **k: None)
    return core


def _analisis(qtbot, app):
    from academic_core.ui.simulation import SimulationPanel
    panel = SimulationPanel(app)
    qtbot.addWidget(panel)
    panel.analysis.setCurrentText("TRANSIENT")
    return panel, panel.btn_run.click


def _laboratorio(qtbot, app):
    from academic_core.ui.virtual_lab import VirtualLabPanel
    panel = VirtualLabPanel(app)
    qtbot.addWidget(panel)
    panel.circuit.setCurrentIndex(panel.DEMO_CIRCUITS.index("rc-step"))   # el demo del transitorio
    panel.btn_new.click()
    panel.analysis.setCurrentText("TRANSIENT")
    assert panel.analysis.currentText() == "TRANSIENT"
    return panel, panel.btn_run.click


PAGINAS = {"analisis": _analisis, "laboratorio": _laboratorio}


def _corre(qtbot, panel, ejecuta):
    ejecuta()
    qtbot.waitUntil(lambda: panel.state.value not in ("RUNNING", "IDLE"), timeout=60000)
    return panel.state.value, panel.output.toPlainText(), panel.kit.notice.text()


@pytest.mark.parametrize("pagina", sorted(PAGINAS))
def test_tope_de_pasos_se_lee_y_no_es_exito(qtbot, app, monkeypatch, pagina):
    monkeypatch.setattr(T, "MAX_TRANSIENT_STEPS", 3)
    panel, ejecuta = PAGINAS[pagina](qtbot, app)
    estado, salida, aviso = _corre(qtbot, panel, ejecuta)
    assert estado == "WARNING", (estado, salida)
    assert "tope de 3 pasos" in aviso and "acorta t_stop" in aviso, aviso
    assert salida.startswith(aviso)
    assert "budget" not in aviso
    assert panel.status.toolTip() == "LÍMITE ALCANZADO" or panel.status.text() == "LÍMITE ALCANZADO"


@pytest.mark.parametrize("pagina", sorted(PAGINAS))
def test_tope_de_memoria_se_lee_con_sus_tres_numeros(qtbot, app, monkeypatch, pagina):
    monkeypatch.setattr(T, "MAX_TRANSIENT_SAMPLES", 40)
    panel, ejecuta = PAGINAS[pagina](qtbot, app)
    estado, _salida, aviso = _corre(qtbot, panel, ejecuta)
    assert estado == "WARNING"
    assert "tope de 40 muestras en memoria" in aviso and "incógnitas" in aviso, aviso


@pytest.mark.parametrize("pagina", sorted(PAGINAS))
def test_sin_tope_sigue_siendo_exito_y_borra_el_aviso_anterior(qtbot, app, monkeypatch, pagina):
    panel, ejecuta = PAGINAS[pagina](qtbot, app)
    monkeypatch.setattr(T, "MAX_TRANSIENT_STEPS", 3)
    assert _corre(qtbot, panel, ejecuta)[0] == "WARNING"
    monkeypatch.setattr(T, "MAX_TRANSIENT_STEPS", 1_000_000)
    panel._set_state(panel.state.__class__.IDLE, "LISTO")
    estado, salida, aviso = _corre(qtbot, panel, ejecuta)
    assert estado == "SUCCESS" and panel.status.text() == "ÉXITO", salida
    assert aviso == "" and not salida.startswith("Se alcanzó")


def test_monte_carlo_nativo_por_encima_del_tope():
    from decimal import Decimal as D

    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.mna import analysis as A
    from academic_core.domain.circuits.units import parse_quantity as q
    c = Circuit("div")
    c.add(Component("V1", "V", q("10 V"), {"+": "in", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "out"}))
    c.add(Component("R2", "R", q("2 kohm"), {"1": "out", "2": "0"}))
    dist = ((A.ParamAddress("R1", "value"), A.UniformDist(D(900), D(1100))),)
    r = A.run_monte_carlo_native(c, A.MCConfig(100_001, dist, 7,
                                                (A.ObservableSpec("node_voltage", "out"),)))
    resumen = SimpleNamespace(status="INVALID_CONFIGURATION", engine_status=str(r.status.value),
                              diagnostics=tuple(map(str, r.diagnostics)))
    aviso = aviso_de_ejecucion(resumen)
    assert aviso.startswith("Se alcanzó un límite"), aviso
    assert "100 000 iteraciones" in aviso and "100 001" in aviso, aviso


@pytest.mark.parametrize(("status", "esperado"), [
    ("COMPLETED", None),
    ("COMPLETED_WITH_FAILURES", "con puntos fallidos"),
    ("SOLVER_FAILURE", "no terminó"),
    ("INVALID_CIRCUIT", "no terminó"),
    ("", "no terminó"),
])
def test_lo_que_no_es_un_limite_no_se_disfraza_de_limite_ni_de_exito(status, esperado):
    aviso = aviso_de_ejecucion(SimpleNamespace(status=status, engine_status="singular",
                                               diagnostics=("matrix is singular",)))
    if esperado is None:
        assert aviso is None
    else:
        assert esperado in aviso and not aviso.startswith("Se alcanzó"), aviso
