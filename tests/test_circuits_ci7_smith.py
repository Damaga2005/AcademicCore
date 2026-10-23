# SPDX-License-Identifier: MIT
"""CI-7 (ola 5): la carta de Smith.

La geometría es **pura** (sin Qt ✓) para poder comprobarse exactamente ✓: los
círculos de resistencia constante, los arcos de reactancia constante, el eje
real, el círculo unidad y el punto de carga con su círculo de ROE ✓.

El oráculo del punto de carga es la **propiedad del módulo**: el Γ de una carga
puramente resistiva `Z = Z0·r` es real y vale `(r−1)/(r+1)` ✓ — el mismo mapa
que usa el motor de RF ✓.
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from decimal import Decimal

import pytest

from academic_core.ui.smith import (
    REACTANCIAS,
    RESISTENCIAS,
    SmithDialog,
    SmithPlot,
    layout_smith,
)


def _gamma(re, im=0):
    from academic_core.domain.engineering.math.decimal_complex import (
        DecimalComplex,
    )
    return DecimalComplex(Decimal(str(re)), Decimal(str(im)))


def test_la_carta_abierta_y_tiene_el_circulo_unidad():
    trazo = layout_smith(_gamma(0), 480, 480)
    assert not trazo.vacio
    cx, cy, radio = trazo.unidad
    assert cx == pytest.approx(240, abs=1)
    assert cy == pytest.approx(240, abs=1)
    assert radio == pytest.approx(210, abs=1)   # (480-60)/2 ✓


def test_las_resistencias_dan_los_circulos_correctos():
    # Para R = 0 el circulo es el punto del centro (radio 0) ✓ y para R = 1 su
    # centro esta en 1/2 con radio 1/2 ✓ (el mapa |Gamma - r/(r+1)| = 1/(r+1) ✓).
    trazo = layout_smith(_gamma(0), 480, 480)
    cx, cy, radio = trazo.unidad
    por_r = {c.etiqueta: c for c in trazo.circulos if c.etiqueta.startswith("R=")}
    assert len(por_r) == len(RESISTENCIAS)
    r1 = por_r["R=1"]
    assert r1.cx == pytest.approx(cx + radio * 0.5, abs=0.01)
    assert r1.radio == pytest.approx(radio * 0.5, abs=0.01)
    r0 = por_r["R=0"]
    # El circulo de r = 0 es la circunferencia unidad (tangente en el origen) ✓
    assert r0.cx == pytest.approx(cx, abs=0.01)
    assert r0.radio == pytest.approx(radio, abs=0.01)


def test_los_arcos_de_reactancia_no_son_circulos_completos():
    trazo = layout_smith(_gamma(0), 480, 480)
    arcos = [c for c in trazo.circulos if c.etiqueta.startswith("X=")]
    assert len(arcos) == 2 * len(REACTANCIAS)
    assert all(not c.completo for c in arcos)


def test_el_punto_de_carga_y_el_circulo_de_roe():
    # Una carga puramente resistiva Z = Z0*1/3 -> Gamma = (1/3-1)/(1/3+1) = -1/2 ✓.
    trazo = layout_smith(_gamma("-0.5"), 480, 480)
    assert trazo.carga is not None
    cx, cy, radio = trazo.unidad
    px, py, etiqueta = trazo.carga
    assert px == pytest.approx(cx - radio * 0.5, abs=0.01)
    assert py == pytest.approx(cy, abs=0.01)
    assert etiqueta == "carga"
    # el circulo de ROE tiene el radio |Gamma| ✓
    ox, oy, oradio = trazo.roe
    assert oradio == pytest.approx(radio * 0.5, abs=0.01)


def test_sin_carga_no_hay_punto():
    trazo = layout_smith(None, 480, 480)
    assert trazo.carga is None
    assert trazo.roe is None


def test_el_motor_de_rf_da_el_mismo_gamma():
    # El oraculo independiente: el mapa de Smith del motor de RF ✓.
    from academic_core.domain.engineering.math.decimal_complex import (
        DecimalComplex,
    )
    from academic_core.domain.engineering.rf.smith import z_to_gamma_full
    z0 = DecimalComplex(Decimal(50), Decimal(0))
    zl = DecimalComplex(Decimal("50") / Decimal(3), Decimal(0))
    gamma = z_to_gamma_full(zl, z0)
    assert abs(gamma.re + Decimal("0.5")) < Decimal("1e-12")
    assert abs(gamma.im) < Decimal("1e-12")


def test_el_widget_se_pinta(qtbot):
    widget = SmithPlot()
    qtbot.addWidget(widget)
    widget.fijar(_gamma("-0.5"), "Z = 16,7 Ω")
    widget.resize(400, 400)
    widget.repaint()
    assert not widget.trazo().vacio
    assert "16,7" in widget.etiqueta.text()


def test_el_dialogo_muestra_la_carta(qtbot):
    dialogo = SmithDialog(None, _gamma("-0.5"), "Z = 16,7 Ω")
    qtbot.addWidget(dialogo)
    assert not dialogo.grafica.trazo().vacio


# --------------------------------------------------------------------------- #
# El panel lo ofrece
# --------------------------------------------------------------------------- #

def test_el_panel_ofrece_el_boton_de_la_carta(tmp_path):
    import os
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.engineering import EngineeringPanel
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    panel = EngineeringPanel(app)
    assert panel.btn_smith.text().startswith("Carta de Smith")
    assert panel.btn_smith.toolTip()


def test_el_conversor_de_impedancias_entiende_las_dos_formas():
    from academic_core.ui.engineering import _complejo_ohm
    z = _complejo_ohm("50 ohm")
    assert z.re == Decimal(50) and z.im == Decimal(0)
    z2 = _complejo_ohm("30 + j40 ohm")
    assert z2.re == Decimal(30) and z2.im == Decimal(40)
