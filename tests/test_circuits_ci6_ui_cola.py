# SPDX-License-Identifier: MIT
"""CI-6 §8.1/§8.2/§8.14 en pantalla: `ui.simulacion_cola.PanelCola` y su
sitio en el panel de simulación.

Se maneja el widget como un usuario (botones, tabla, combo de arreglos) en
Qt sin pantalla (`QT_QPA_PLATFORM=offscreen`). Oráculo de los resultados:
`corre` directo (la corrida entera). Límites: no se mira el aspecto (eso lo
hacen las pruebas de render de CI-12) y el refresco es por sondeo con
`QTimer`; se espera con `qtbot.waitUntil`.
"""

from __future__ import annotations

import os
from decimal import Decimal as D

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from academic_core.domain.circuits.circuit import Circuit, Component  # noqa: E402
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre  # noqa: E402
from academic_core.domain.circuits.units import parse_quantity as q  # noqa: E402
from academic_core.ui.simulacion_cola import PanelCola, plantilla  # noqa: E402


def divisor() -> Circuit:
    c = Circuit("div")
    c.add(Component("V1", "V", q("10 V"), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "n"}))
    c.add(Component("R2", "R", q("1 kohm"), {"1": "n", "2": "0"}))
    return c


def flotante() -> Circuit:
    c = Circuit("flot")
    c.add(Component("V1", "V", q("5 V"), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "b"}))
    c.add(Component("C1", "C", q("1 uF"), {"1": "b", "2": "x"}))
    c.add(Component("R2", "R", q("1 kohm"), {"1": "x", "2": "y"}))
    return c


@pytest.fixture()
def panel(qtbot):
    actual = {"c": divisor()}
    p = PanelCola(lambda tipo: actual["c"], intervalo_ms=20)
    p.actual = actual
    qtbot.addWidget(p)
    yield p
    assert p.cierra()


def _estado(p, fila):
    return p.tabla.item(fila, 2).text() if p.tabla.item(fila, 2) else ""


def test_encolar_un_op_y_ver_el_resultado(panel, qtbot):
    panel.tipo.setCurrentText("OP")
    tid = panel.encola()
    assert tid is not None and panel.tabla.rowCount() == 1
    qtbot.waitUntil(lambda: _estado(panel, 0) == "hecho", timeout=30000)
    assert panel.tabla.item(0, 1).text() == "OP"
    assert "n = 5 V" in panel.mensaje.text() and "OP hecho" in panel.mensaje.text()
    assert not panel.btn_cancelar.isEnabled() and not panel.btn_reanudar.isEnabled()
    assert not panel.btn_arreglar.isEnabled()


def test_parametros_invalidos_se_dicen_sin_encolar(panel):
    panel.tipo.setCurrentText("MC")
    panel.params.setText("{no es json")
    assert panel.encola() is None and panel.tabla.rowCount() == 0
    assert panel.mensaje.text().startswith("no se encola")
    panel.params.setText("[1, 2]")
    assert panel.encola() is None
    panel.params.setText('{"vars": {}}')
    panel.tipo.setCurrentText("OP")
    panel.actual["c"] = None
    panel.params.setText("{}")
    assert panel.encola() is None and "no hay circuito" in panel.mensaje.text()


def test_cancelar_ver_parcial_y_reanudar(panel, qtbot):
    panel.tipo.setCurrentText("MC")
    params = {"vars": {"R1": {"tipo": "triangular", "min": 900, "moda": 1000, "max": 1100}},
              "n": 2400, "semilla": 2, "mira": ["n"], "motor": "exacto"}
    import json
    panel.params.setText(json.dumps(params))
    panel.encola()
    qtbot.waitUntil(lambda: "muestras" in panel.parcial.text(), timeout=30000)
    assert panel.btn_cancelar.isEnabled()
    panel.btn_cancelar.click()
    qtbot.waitUntil(lambda: _estado(panel, 0) == "cancelado", timeout=30000)
    assert "AC-SIM-004" in panel.mensaje.text()
    assert panel.parcial.text().startswith("parcial:") and "/2400 muestras" in panel.parcial.text()
    assert panel.btn_reanudar.isEnabled()
    panel.btn_reanudar.click()
    assert panel.tabla.rowCount() == 2 and panel.elegido() == panel._ids[1]
    qtbot.waitUntil(lambda: _estado(panel, 1) == "hecho", timeout=120000)
    assert "reanudado" in panel.mensaje.text()
    entero = corre(divisor(), Analisis("MC", params))
    t = panel.cola.estado(panel._ids[1])
    assert t.resultado.medidas == entero.medidas


def test_arreglar_desde_el_boton(panel, qtbot):
    panel.actual["c"] = flotante()
    panel.tipo.setCurrentText("OP")
    panel.encola()
    qtbot.waitUntil(lambda: _estado(panel, 0) == "fallido", timeout=30000)
    assert panel.tabla.item(0, 4).text() == "AC-SIM-001"
    qtbot.waitUntil(lambda: panel.btn_arreglar.isEnabled(), timeout=5000)
    textos = [panel.arreglos.itemText(i) for i in range(panel.arreglos.count())]
    assert textos and all("cambia el circuito" in t for t in textos)
    assert not panel.btn_reanudar.isEnabled()
    panel.arreglos.setCurrentIndex(0)
    panel.btn_arreglar.click()
    qtbot.waitUntil(lambda: _estado(panel, 1) == "hecho", timeout=30000)
    assert "OP hecho" in panel.mensaje.text()


def test_reanudar_sin_nada_que_reanudar_lo_dice(panel, qtbot):
    panel.tipo.setCurrentText("OP")
    panel.params.setText("{}")
    panel.encola()
    qtbot.waitUntil(lambda: _estado(panel, 0) == "hecho", timeout=30000)
    assert panel.reanuda() is None and "nada que reanudar" in panel.mensaje.text()


def test_plantillas_usan_el_circuito():
    c = divisor()
    assert plantilla("DC", c) == {"barre": "V1", "desde": 0, "hasta": 5, "paso": 1,
                                  "mira": ["n"]}
    assert plantilla("TRAN", c)["mira"] == "n"
    assert "R1" in plantilla("MC", c)["vars"]
    assert plantilla("OP", c) == {}
    assert plantilla("DC", None)["barre"] == "V1"


def test_las_plantillas_corren_tal_cual():
    c = divisor()
    for tipo in ("OP", "DC", "MC"):
        p = plantilla(tipo, c)
        if tipo == "MC":
            p["n"] = 20
        assert corre(c, Analisis(tipo, p)).tipo == tipo


def test_el_panel_de_simulacion_lleva_la_cola(qtbot, tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.simulation import SimulationPanel
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    sp = SimulationPanel(app)
    qtbot.addWidget(sp)
    try:
        assert isinstance(sp.cola, PanelCola)
        sp.cola.tipo.setCurrentText("OP")
        sp.cola.params.setText("{}")
        sp.cola.encola()
        qtbot.waitUntil(lambda: _estado(sp.cola, 0) == "hecho", timeout=30000)
        r = sp.cola.cola.estado(sp.cola._ids[0]).resultado
        assert dict(r.puntos)["n2"] == D("2.5")         # el divisor de ejemplo
        assert sp._circuito_cola("TRAN").name == "rc"
    finally:
        assert sp.cola.cierra()
