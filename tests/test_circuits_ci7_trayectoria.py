"""CI-7 (ola 8): la trayectoria en la carta de Smith.

La carga se mueve a lo largo de una línea **sin pérdidas** ✓: su Γ **rota** sobre
el círculo de ROE ✓.  Los oráculos son las dos propiedades del giro ✓:

* ``|Γ|`` **no cambia** ✓ (el círculo de ROE es de |Γ| constante ✓);
* el ángulo cambia ``−2·βl`` ✓ (la longitud eléctrica se dobla ✓).
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from decimal import Decimal

import pytest

from academic_core.domain.engineering.circuits.smith import trayectoria_smith
from academic_core.ui.smith import SmithDialog, SmithPlot, layout_smith


def _gamma(re, im=0):
    from academic_core.domain.engineering.math.decimal_complex import (
        DecimalComplex,
    )
    return DecimalComplex(Decimal(str(re)), Decimal(str(im)))


def test_la_trayectoria_conserva_el_modulo_de_gamma():
    # El giro es una rotacion: |Gamma| no cambia ✓.
    puntos = trayectoria_smith(_gamma("-0.5"), Decimal(90), pasos=12)
    assert len(puntos) == 12
    modulos = [(p.re ** 2 + p.im ** 2).sqrt() for p in puntos]
    for modulo in modulos:
        assert abs(modulo - Decimal("0.5")) < Decimal("1e-9")


def test_el_giro_es_el_doble_de_la_longitud_electrica():
    # Con beta*l = 45 grados, Gamma gira -90 grados ✓ (el motor: e^(-2*gamma*l) ✓).
    puntos = trayectoria_smith(_gamma("-0.5"), Decimal(45), pasos=2)
    inicial, final = puntos[0], puntos[-1]
    # El punto inicial es la carga (-0,5 real ✓) y el final ha girado -90 ✓:
    # desde el eje real negativo, un giro horario lo lleva al eje imaginario
    # POSITIVO ✓.
    assert abs(inicial.re - Decimal("-0.5")) < Decimal("1e-9")
    assert abs(final.im - Decimal("0.5")) < Decimal("1e-9")
    assert abs(final.re) < Decimal("1e-9")


def test_sin_longitud_no_hay_trayectoria_de_giro():
    puntos = trayectoria_smith(_gamma("-0.5"), Decimal(0), pasos=4)
    assert len(puntos) == 4
    # Con beta*l = 0 todos los puntos coinciden ✓.
    assert all(p.re == puntos[0].re and p.im == puntos[0].im for p in puntos)


def test_la_trayectoria_necesita_al_menos_dos_puntos():
    with pytest.raises(ValueError):
        trayectoria_smith(_gamma("-0.5"), Decimal(45), pasos=1)


# --------------------------------------------------------------------------- #
# La vista
# --------------------------------------------------------------------------- #

def test_la_carta_dibuja_la_trayectoria(qtbot):
    widget = SmithPlot()
    qtbot.addWidget(widget)
    widget.fijar(_gamma("-0.5"), "Z = 16,7 Ω",
                 trayectoria_smith(_gamma("-0.5"), Decimal(90), pasos=10))
    trazo = widget.trazo()
    assert not trazo.vacio
    assert len(trazo.trayectoria) == 10


def test_el_dialogo_acepta_la_trayectoria(qtbot):
    dialogo = SmithDialog(None, _gamma("-0.5"), "Z = 16,7 Ω",
                          trayectoria_smith(_gamma("-0.5"), Decimal(90), pasos=6))
    qtbot.addWidget(dialogo)
    assert len(dialogo.grafica.trazo().trayectoria) == 6
