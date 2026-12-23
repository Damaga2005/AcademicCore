# SPDX-License-Identifier: MIT
"""Fase 2, tanda Física-A: ``VisorTrazaFisica`` muestra el paso con ``LatexStepsView``.

- Sin QtWebEngine (``ACORE_NO_WEBENGINE=1``): texto con la fuente LaTeX, los datos
  y el aviso.
- Perezosa: crear el visor no crea la vista web; se crea con el primer paso.
- ``con_datos``: junto a la fórmula siguen los datos y resultados en texto.
- Con Chromium real: el paso de un cálculo real se tipografía (1 fórmula, 0
  errores) y la casilla «Fórmulas» pasa a texto y vuelve.

Pasos de cálculos reales (``physics.calculadoras.calcular`` con una muestra canónica).
"""

from __future__ import annotations

import pytest

from academic_core.domain.circuits.physics import calculadoras, muestras
from academic_core.ui import latex_view as LV
from academic_core.ui import physics_lab as PL

TIMEOUT_MS = 30000


@pytest.fixture
def sin_cache_webengine():
    LV._WEB = None
    yield
    LV._WEB = None


def _traza(op="oscilador_amortiguado"):
    return calculadoras.calcular({"operacion": op, "entrada": muestras.MUESTRAS[op]}).traza


def test_sin_webengine_texto_con_fuente_y_datos(qtbot, monkeypatch, sin_cache_webengine):
    monkeypatch.setenv("ACORE_NO_WEBENGINE", "1")
    v = PL.VisorTrazaFisica()
    qtbot.addWidget(v)
    v.actualizar_traza(_traza())
    html = v.detalle.ultimo_html
    assert v.detalle.modo == LV.MODO_TEXTO
    assert "tex-fuente" in html and r"\omega_{0}" in html
    assert "antes: m=0.2 kg" in html and "después: omega0=5 rad/s" in html
    assert not v.detalle.aviso.isHidden()


def test_crear_el_visor_no_crea_la_vista_web(qtbot, monkeypatch, sin_cache_webengine):
    llamadas = []
    monkeypatch.setattr(LV, "_carga_webengine", lambda: llamadas.append(1) or (None, "x"))
    v = PL.VisorTrazaFisica()
    qtbot.addWidget(v)
    v.actualizar_traza(None)
    assert llamadas == [] and v.detalle._web is None
    assert "Selecciona una operación" in v.detalle.texto.toHtml()
    v.actualizar_traza(_traza())
    assert llamadas == [1]


def test_con_datos_mantiene_antes_y_despues_junto_a_la_formula():
    paso = _traza().steps[0]
    assert paso.latex
    con = LV.pasos_html([paso], con_tex=True, con_datos=True)
    sin = LV.pasos_html([paso], con_tex=True)
    assert "class='tex'" in con and "antes:" in con and "después:" in con
    assert "class='tex'" in sin and "antes:" not in sin   # MathLab no cambia


def _webengine_o_omitir():
    LV._WEB = None
    mods, motivo = LV._carga_webengine()
    if mods is None:
        pytest.skip(f"no verificado en esta máquina: {motivo}")


def test_con_chromium_tipografia_y_casilla_formulas(qtbot, monkeypatch):
    monkeypatch.delenv("ACORE_NO_WEBENGINE", raising=False)
    _webengine_o_omitir()
    v = PL.VisorTrazaFisica()
    qtbot.addWidget(v)
    v.resize(800, 500)
    v.show()
    with qtbot.waitSignal(v.detalle.renderizado, timeout=TIMEOUT_MS) as sig:
        v.actualizar_traza(_traza())
    assert v.detalle.modo == LV.MODO_LATEX, v.detalle.motivo_texto
    assert sig.args == [1, 0]
    assert "antes:" in v.detalle.ultimo_html
    with qtbot.waitSignal(v.detalle.renderizado, timeout=TIMEOUT_MS) as sig:
        v.formulas.setChecked(False)
    assert v.detalle.modo == LV.MODO_TEXTO and sig.args == [0, 0]
    with qtbot.waitSignal(v.detalle.renderizado, timeout=TIMEOUT_MS) as sig:
        v.formulas.setChecked(True)
    assert v.detalle.modo == LV.MODO_LATEX and sig.args == [1, 0]
    pagina = v.detalle._pagina
    if pagina is not None:
        pagina.deleteLater()
    v.deleteLater()
    from PySide6.QtCore import QCoreApplication, QEvent
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def test_con_chromium_las_formulas_anchas_caben_y_se_reajustan(qtbot, monkeypatch):
    # tabla «gathered» del motor y sustituciones largas: nada se sale, tampoco al estrechar
    monkeypatch.delenv("ACORE_NO_WEBENGINE", raising=False)
    _webengine_o_omitir()
    from PySide6.QtCore import QCoreApplication, QEvent

    vista = LV.LatexStepsView(con_datos=True)
    qtbot.addWidget(vista)
    vista.resize(900, 500)
    vista.show()
    traza = calculadoras.calcular(
        {"operacion": "potencial_sistema_carregues_puntuals",
         "entrada": muestras.MUESTRAS["potencial_sistema_carregues_puntuals"]}).desarrollo()
    with qtbot.waitSignal(vista.renderizado, timeout=TIMEOUT_MS) as sig:
        vista.set_pasos(traza.steps)
    assert sig.args[1] == 0

    def sobra():
        hecho = []
        vista._pagina.runJavaScript(
            "Math.max(0, ...[...document.querySelectorAll('.tex, .tex > div')]"
            ".map(c => c.scrollWidth - c.clientWidth))", 0, hecho.append)
        qtbot.waitUntil(lambda: bool(hecho), timeout=TIMEOUT_MS)
        return hecho[0]

    qtbot.waitUntil(lambda: sobra() <= 1, timeout=TIMEOUT_MS)
    vista.resize(600, 500)
    qtbot.wait(600)
    qtbot.waitUntil(lambda: sobra() <= 1, timeout=TIMEOUT_MS)
    vista._pagina.deleteLater()
    vista.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def test_bloques_fisica_cubren_exactamente_el_registro():
    # Puerta: BLOQUES_FISICA es una partición de OPERACIONES (sin nombres
    # inventados, sin duplicados y sin operaciones fuera de los bloques).
    vistas = [op for _, ops in PL.BLOQUES_FISICA for op in ops]
    assert len(vistas) == len(set(vistas)), "operación repetida entre bloques"
    assert set(vistas) == set(calculadoras.OPERACIONES)
    assert all(ops for _, ops in PL.BLOQUES_FISICA), "bloque vacío"


def test_panel_bloques_solo_ofrecen_operaciones_registradas(qtbot):
    panel = PL.PhysicsLabPanel()
    qtbot.addWidget(panel)
    for i, (_, ops) in enumerate(PL.BLOQUES_FISICA):
        panel.bloque_combo.setCurrentIndex(i)
        ofrecidas = [panel.op_combo.itemText(j) for j in range(panel.op_combo.count())]
        assert ofrecidas == list(ops)
        assert all(op in calculadoras.OPERACIONES for op in ofrecidas)
        assert all(op in muestras.MUESTRAS for op in ofrecidas)
    panel.deleteLater()
