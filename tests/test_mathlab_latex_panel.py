# SPDX-License-Identifier: MIT
"""Fase 2, tanda MathLab-A: ``PasosPanel`` muestra el paso actual con ``LatexStepsView``.

- Sin QtWebEngine (``ACORE_NO_WEBENGINE=1``): texto, con el trozo resaltado y aviso.
- Perezosa: abrir el panel no crea la vista web; se crea con el primer paso.
- Con Chromium real: un paso de derivada con ``latex`` se tipografía (1 fórmula, 0
  errores); la casilla «Fórmulas» pasa a texto y vuelve.

Se usa un cálculo real (``contract.calcular``), no pasos inventados, salvo en el
caso del resaltado, que necesita un trozo conocido.
"""

from __future__ import annotations

import pytest

from academic_core.domain.circuits.mathlab import contract as C
from academic_core.domain.circuits.mathlab.trace import Step
from academic_core.ui import latex_view as LV
from academic_core.ui import math_lab as M

TIMEOUT_MS = 30000


@pytest.fixture
def sin_cache_webengine():
    LV._WEB = None
    yield
    LV._WEB = None


def _traza(expr="x^2*sin(3*x)"):
    return C.calcular(C.peticion("derivar", {"expr": expr, "var": "x"})).traza


def test_sin_webengine_texto_con_trozo_resaltado(qtbot, monkeypatch, sin_cache_webengine):
    monkeypatch.setenv("ACORE_NO_WEBENGINE", "1")
    p = M.PasosPanel()
    qtbot.addWidget(p)

    class T:
        steps = [Step(index=0, kind="regla", rule="r", label="derivar el producto",
                      before="x^2*sin(x) + 1", piece="x^2*sin(x)",
                      after="2*x*sin(x) + x^2*cos(x) + 1")]

    p.poner(T, "paso")
    assert p.detalle.modo == LV.MODO_TEXTO
    assert "ACORE_NO_WEBENGINE" in p.detalle.motivo_texto
    assert "<mark>x^2*sin(x)</mark> + 1" in p.detalle.ultimo_html
    assert not p.detalle.aviso.isHidden()


def test_abrir_el_panel_no_crea_la_vista_web(qtbot, monkeypatch, sin_cache_webengine):
    llamadas = []
    monkeypatch.setattr(LV, "_carga_webengine", lambda: llamadas.append(1) or (None, "x"))
    p = M.PasosPanel()
    qtbot.addWidget(p)
    p.poner(None, "paso")           # sin pasos: tampoco
    assert llamadas == [] and p.detalle._web is None
    p.poner(_traza(), "paso")
    assert llamadas == [1]          # el primer paso sí la pide


def test_los_pasos_de_derivada_llevan_latex_en_el_panel(qtbot, monkeypatch, sin_cache_webengine):
    monkeypatch.setenv("ACORE_NO_WEBENGINE", "1")
    p = M.PasosPanel()
    qtbot.addWidget(p)
    p.poner(_traza(), "detallado")
    con = [s for s in p.pasos if s.latex]
    assert len(con) >= 5
    # en modo texto se enseña la fuente LaTeX y también el antes/después
    p.ir(p.pasos.index(con[0]))
    assert "tex-fuente" in p.detalle.ultimo_html


def _webengine_o_omitir():
    LV._WEB = None
    mods, motivo = LV._carga_webengine()
    if mods is None:
        pytest.skip(f"no verificado en esta máquina: {motivo}")


def test_con_chromium_tipografia_y_casilla_formulas(qtbot, monkeypatch):
    monkeypatch.delenv("ACORE_NO_WEBENGINE", raising=False)
    _webengine_o_omitir()
    p = M.PasosPanel()
    qtbot.addWidget(p)
    p.resize(800, 500)
    p.show()
    traza = _traza()
    # un paso con LaTeX que no sea el primero: ir() al que ya se ve no repinta
    i = next(k for k, s in enumerate(s for s in traza.steps if s.at_level("detallado"))
             if s.latex and k > 0)
    with qtbot.waitSignal(p.detalle.renderizado, timeout=TIMEOUT_MS):
        p.poner(traza, "detallado")
    with qtbot.waitSignal(p.detalle.renderizado, timeout=TIMEOUT_MS) as sig:
        p.ir(i)
    assert p.detalle.modo == LV.MODO_LATEX, p.detalle.motivo_texto
    assert sig.args == [1, 0]
    with qtbot.waitSignal(p.detalle.renderizado, timeout=TIMEOUT_MS) as sig:
        p.formulas.setChecked(False)
    assert p.detalle.modo == LV.MODO_TEXTO and sig.args == [0, 0]
    assert p.detalle.aviso.isHidden()       # elegido por el usuario, no un fallo
    with qtbot.waitSignal(p.detalle.renderizado, timeout=TIMEOUT_MS) as sig:
        p.formulas.setChecked(True)
    assert p.detalle.modo == LV.MODO_LATEX and sig.args == [1, 0]
    pagina = p.detalle._pagina
    if pagina is not None:
        pagina.deleteLater()
    p.deleteLater()
    from PySide6.QtCore import QCoreApplication, QEvent
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
