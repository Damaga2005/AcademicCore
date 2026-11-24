# SPDX-License-Identifier: MIT
"""CI-16 (2026-11-24): el botón «Carta de Smith…» de la página «Circuitos».

Defecto hallado al medir F11: `EngineeringPanel._carta_smith` pasa siempre
``admisible=...`` a `SmithDialog`, que no tenía ese argumento. Pulsar el botón acababa en
``TypeError`` fuera del slot, con la carta en Z y con la carta en Y. Ninguna prueba abría el
diálogo desde la página (las de CI-7 prueban `SmithPlot` suelto).

Segundo defecto, hallado con esta prueba: la carta «Admitancia (Y)» era idéntica a la «Z».
`gamma_admisible` da el mismo Γ (como debe: Γ no depende de cómo se escriba la carga) y
`layout_smith` no recibía el modo, así que el punto caía en la circunferencia r = 0,5 y no
en la de conductancia g = 2.

Oráculo independiente (a mano, no con el motor): para Z_L = 25 Ω y Z_0 = 50 Ω,
z = 0,5, y = 2 y Γ = (Z_L − Z_0)/(Z_L + Z_0) = −1/3. En la carta Z el punto está en −1/3 y
sobre la circunferencia «R=0.5»; en la de admitancia (la rejilla girada 180°, que aquí es el
punto en −Γ) está en +1/3 y sobre la circunferencia «G=2».
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from fractions import Fraction

import pytest
from test_ux_engineering import _eng, _with_circuit


@pytest.mark.parametrize("carta, x_punto, admisible, circunferencia", [
    ("z", Fraction(-1, 3), False, "R=0.5"),
    ("y", Fraction(1, 3), True, "G=2"),
])
def test_el_boton_abre_la_carta(qtbot, tmp_path, monkeypatch, carta, x_punto, admisible,
                                circunferencia):
    from academic_core.ui import dialogs as ui_dialogs
    from academic_core.ui import smith
    core, panel = _eng(qtbot, tmp_path)
    _with_circuit(core, panel)
    monkeypatch.setattr(ui_dialogs, "prompt_form", lambda *a, **k: {
        "zl": "25 ohm", "z0": "50 ohm", "beta_l": "0", "carta": carta})
    errores = []
    monkeypatch.setattr(ui_dialogs, "show_message",
                        lambda parent, level, title, body: errores.append(body))
    abiertos = []
    monkeypatch.setattr(smith.SmithDialog, "exec", lambda self: abiertos.append(self) or 0)
    panel.btn_smith.click()                     # antes: TypeError (argumento «admisible»)
    assert errores == []
    assert len(abiertos) == 1
    grafica = abiertos[0].grafica
    assert grafica.admisible is admisible
    # Γ es el mismo en las dos cartas: −1/3 (tolerancia 1e-12: el motor da 50 dígitos
    # decimales y aquí se compara en coma flotante)
    assert abs(float(grafica.gamma.re) + 1 / 3) < 1e-12
    assert abs(float(grafica.gamma.im)) < 1e-12
    trazo = grafica.trazo()
    assert not trazo.vacio
    cx, cy, radio = trazo.unidad
    px, py, _ = trazo.carga
    assert abs((px - cx) / radio - float(x_punto)) < 1e-9
    assert abs(py - cy) < 1e-9
    (c,) = [c for c in trazo.circulos if c.etiqueta == circunferencia]
    assert abs(((px - c.cx) ** 2 + (py - c.cy) ** 2) ** 0.5 - c.radio) < 1e-6


def test_la_trayectoria_en_y_es_la_de_z_girada():
    """Con la línea, cada punto de la trayectoria en Y es el de la Z reflejado en el centro."""
    from decimal import Decimal

    from academic_core.domain.circuits.math.decimal_complex import DecimalComplex
    from academic_core.ui.smith import layout_smith
    g = DecimalComplex(Decimal("0.2"), Decimal("0.3"))
    camino = (DecimalComplex(Decimal("0.2"), Decimal("0.3")),
              DecimalComplex(Decimal("-0.3"), Decimal("0.2")))
    z = layout_smith(g, 400, 400, trayectoria=camino)
    y = layout_smith(g, 400, 400, trayectoria=camino, admisible=True)
    cx, cy, _ = z.unidad
    for (zx, zy), (yx, yy) in zip(z.trayectoria, y.trayectoria, strict=True):
        assert abs((zx + yx) / 2 - cx) < 1e-9 and abs((zy + yy) / 2 - cy) < 1e-9
    assert z.roe == y.roe                     # |Γ| no cambia: el círculo de ROE es el mismo
    assert {c.etiqueta[0] for c in y.circulos} == {"G", "B"}
