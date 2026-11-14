# SPDX-License-Identifier: MIT
"""CI-9 (olas 32–36): el flujo de los cálculos nuevos en la interfaz (§21.3 c).

- El servicio (`CircuitsService.calculo_ci9`) resuelve **cada** cálculo de
  `CALCULOS` con sus valores por defecto y todas sus comprobaciones salen
  verdaderas: los valores por defecto son casos válidos y no un adorno.
- Una entrada mala vuelve como `INVALID_INPUT` con su motivo (no revienta).
- El panel enseña magnitudes, comprobaciones, pasos, avisos y el SVG de bandas.
- Los botones del panel de circuitos abren el flujo de punta a punta (con
  los diálogos sustituidos para que nada quede modal fuera de pantalla).
- El ruido de un circuito guardado sale con su tabla de contribuciones.
"""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from academic_core.application.ci9_lab import CALCULOS, calcula  # noqa: E402


@pytest.fixture()
def core(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    return app


@pytest.mark.parametrize("clave", sorted(CALCULOS))
def test_cada_calculo_con_sus_valores_por_defecto(core, clave):
    _titulo, _sub, campos = CALCULOS[clave]
    vista = core.engineering.calculo_ci9(clave, **{k: v for k, _e, v in campos})
    assert vista.estado == "SOLVED", vista.motivo
    assert vista.filas and vista.verificacion
    fallos = [(t, d) for t, ok, d in vista.verificacion if not ok]
    assert not fallos, fallos


def test_entradas_malas_vuelven_con_su_motivo():
    for clave, campos in (("portadores", {"material": "Sn"}), ("adc", {"arquitectura": "rampa",
                                                                       "vin": "1", "vref": "5", "n": "8"}),
                          ("opamp_ideal", {"montaje": "inversor", "resistencias": "R1 10k",
                                           "entradas": "Vin=1"}),
                          ("cascada", {"etapas": "10, 1k", "rs": "1k", "rl": "1k"}),
                          ("desconocido", {})):
        vista = calcula(clave, campos)
        assert vista.estado == "INVALID_INPUT" and vista.motivo, clave


def test_el_panel_muestra_todo_y_el_svg_de_bandas(qtbot):
    from academic_core.ui.ci9_lab import CalculoPanel
    panel = CalculoPanel()
    qtbot.addWidget(panel)
    _t, _s, campos = CALCULOS["bandas"]
    vista = calcula("bandas", {k: v for k, _e, v in campos})
    panel.fijar(vista)
    assert panel.tabla.rowCount() == len(vista.filas)
    assert panel.chequeos.rowCount() == len(vista.verificacion)
    assert all(panel.chequeos.item(i, 1).text() == "sí" for i in range(panel.chequeos.rowCount()))
    assert panel.svg is not None and panel.svg.renderer().isValid()
    # Otro cálculo sin SVG lo oculta; uno con avisos los enseña.
    panel.fijar(calcula("portadores", {"material": "GaAs", "nd": "1e17 cm-3", "na": "0 cm-3"}))
    assert panel.svg.isHidden()
    assert "degenerado" in panel.etiqueta.text()
    panel.fijar(calcula("portadores", {"material": "Sn"}))
    assert panel.tabla.rowCount() == 0 and "Sn" in panel.etiqueta.text()


def _panel(qtbot, core, circuito=None):
    from academic_core.ui.circuits import EngineeringPanel
    if circuito is not None:
        if core.engineering.repo.get_project("P") is None:
            core.engineering.create_project("P")
        core.engineering.repo.save_circuit("P", circuito)
    panel = EngineeringPanel(core)
    qtbot.addWidget(panel)
    panel.resize(1300, 800)
    panel.show()
    if circuito is not None:
        panel.refresh_projects()
        panel.projects.setCurrentRow(0)
        panel.circuits.setCurrentRow(0)
    return panel


def _sustituye_dialogos(monkeypatch, respuestas):
    """`prompt_form` devuelve las respuestas en orden; `exec` no bloquea."""
    abiertos = []
    cola = list(respuestas)
    monkeypatch.setattr("academic_core.ui.dialogs.prompt_form",
                        lambda *a, **k: cola.pop(0))
    monkeypatch.setattr("academic_core.ui.dialogs.DialogFrame.exec",
                        lambda self: abiertos.append(self) or 0)
    return abiertos


def test_el_boton_ci9_lleva_de_la_eleccion_al_resultado(qtbot, core, monkeypatch):
    panel = _panel(qtbot, core)
    assert panel.btn_ci9.text().startswith("Dispositivos")
    _t, _s, campos = CALCULOS["opamp_ideal"]
    abiertos = _sustituye_dialogos(monkeypatch, [{"clave": "opamp_ideal"},
                                                 {k: v for k, _e, v in campos}])
    panel._ci9()
    assert len(abiertos) == 1
    resultado = abiertos[0].panel
    filas = {resultado.tabla.item(i, 0).text(): resultado.tabla.item(i, 1).text()
             for i in range(resultado.tabla.rowCount())}
    assert filas["Ganancia"] == "-10" and filas["Salida ideal"] == "-5"


def test_el_boton_de_ruido_analiza_el_circuito_guardado(qtbot, core, monkeypatch):
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.units import parse_quantity as q
    c = Circuit("ruido")
    c.add(Component("V1", "V", q("0 V"), {"+": "a", "-": "0"}, {}, {"x": 0, "y": 0}))
    c.add(Component("R1", "R", q("10 kohm"), {"1": "a", "2": "out"}, {}, {"x": 10, "y": 0}))
    c.add(Component("C1", "C", q("1 pF"), {"1": "out", "2": "0"}, {}, {"x": 20, "y": 0}))
    panel = _panel(qtbot, core, c)
    abiertos = _sustituye_dialogos(monkeypatch, [{
        "salida": "out", "f_lo": "1", "f_hi": "10001", "temperatura": "300",
        "opamps": "", "entrada": "", "f_ref": ""}])
    panel._ruido_circuito()
    assert len(abiertos) == 1
    resultado = abiertos[0].panel
    # ola 53 (§5.2.4): la celda enseña 3 cifras («≈1.29E-6»); el valor completo
    # queda en el tooltip de la celda
    filas = {resultado.tabla.item(i, 0).text(): resultado.tabla.item(i, 1).toolTip()
             for i in range(resultado.tabla.rowCount())}
    assert resultado.tabla.item(0, 1).text() != ""
    total = float(filas["Ruido total a la salida (V rms)"])
    # 10 kΩ en 10 kHz con el polo del RC en 15,9 MHz: ≈ √(4kTRΔf) = 1,287 µV.
    assert total == pytest.approx(1.2872e-6, rel=1e-3)
    assert any(k.startswith("· R1") for k in filas)


def test_el_servicio_de_ruido_declara_los_errores(core):
    vista = core.engineering.ruido_de_circuito("no-existe", "nada", "out", "1", "10")
    assert vista.estado == "INVALID_INPUT" and vista.motivo
