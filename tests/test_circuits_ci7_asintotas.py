# SPDX-License-Identifier: MIT
"""CI-7 (ola 12): las asintotas del Bode, superpuestas al grafico.

El dominio encadena motores que ya existian ✓ — el **puente** circuito -> H(s)
✓, los **polos y ceros** ✓, la **forma de Bode** ✓ y su **magnitud asintotica**
✓ — y no escribe ningun motor nuevo ✓.

El oraculo es la **electronica** ✓: un filtro RC tiene su esquina en
``w = 1/(RC)`` ✓ y su asintota pasa de 0 dB/dec a **-20 dB/dec** ✓; la
ganancia de alta frecuencia es ``1/(RC)`` ✓ — en el ejemplo, 1000 ✓ → 60 dB ✓.
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from decimal import Decimal

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.asintotas import (
    asintotas_de_circuito,
    forma_bode_de_circuito,
)
from academic_core.domain.circuits.units import parse_quantity as q


def _c(*comps):
    c = Circuit("red")
    for comp in comps:
        c.add(comp)
    return c


def _r(ref, valor, a, b):
    return Component(ref, "R", q(valor), {"1": a, "2": b})


def _c_ref(ref, valor, a, b):
    return Component(ref, "C", q(valor), {"1": a, "2": b})


def _v(ref, valor, p, n):
    return Component(ref, "V", q(valor), {"+": p, "-": n})


def _rc():
    """Un filtro RC de primer orden ✓ (R = 1 kΩ, C = 1 µF ✓)."""
    return _c(_v("V1", "1 V", "in", "0"), _r("R1", "1 kohm", "in", "out"),
              _c_ref("C1", "1 uF", "out", "0"))


def test_la_esquina_del_filtro_rc_esta_en_1_sobre_rc():
    forma, esquinas = forma_bode_de_circuito(_rc(), "in", "out", "0")
    assert len(esquinas) == 1
    assert float(esquinas[0].w) == pytest.approx(1000.0, rel=1e-6)
    assert not esquinas[0].cero
    # La ganancia de alta frecuencia es 1/(RC) = 1000 ✓.
    assert float(forma.k) == pytest.approx(1000.0, rel=1e-9)


def test_las_asintotas_pasan_de_0_a_menos_20_db_por_decada():
    resultado = asintotas_de_circuito(_rc(), "in", "out", "0")
    assert resultado.status == "SOLVED"
    pendientes = {a.pendiente for a in resultado.asintotas}
    assert 0 in pendientes
    assert -20 in pendientes
    # Y la esquinas son las del filtro ✓.
    assert resultado.esquinas == (Decimal(1000),)


def test_un_paso_banda_tiene_el_polo():
    # Un paso banda (R-C-R): el polo en 1/(R2*C) ✓ -> la asintota baja a -20 ✓.
    # El **cero en el origen** (el propio del paso banda ✓) no es una esquina ✓
    # y la `FormaBode` no lo expresa ✗: la pendiente de baja frecuencia no se
    # dibuja ✓ -> queda declarado ✓.
    circuito = _c(_v("V1", "1 V", "in", "0"),
                  _r("R1", "10 kohm", "in", "mid"),
                  _c_ref("C1", "1 uF", "mid", "out"),
                  _r("R2", "1 kohm", "out", "0"))
    resultado = asintotas_de_circuito(circuito, "in", "out", "0")
    pendientes = {a.pendiente for a in resultado.asintotas}
    assert -20 in pendientes
    # El polo en 1/((R1+R2)*C) = 90,909 rad/s ✓ (el polo del divisor de
    # tension con la rama de la C ✓) y el cero en el origen no cuenta ✓.
    assert resultado.esquinas == (Decimal(1000) / Decimal(11),)


# --------------------------------------------------------------------------- #
# El servicio y la vista
# --------------------------------------------------------------------------- #

def test_el_servicio_devuelve_las_asintotas(tmp_path):
    import os
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    vista = app.engineering.asintotas_bode(_rc(), "in", "out", "0")
    assert vista.estado == "SOLVED"
    assert vista.solucion.esquinas == (Decimal(1000),)
    assert "-20" in vista.operacion


def test_el_bode_acepta_las_asintotas(qtbot):
    from academic_core.domain.circuits.lab.model import BodeData, BodePointData
    from academic_core.ui.bode import BodePlot
    bode = BodeData((BodePointData(Decimal(10), Decimal(0), None, Decimal(0)),
                     BodePointData(Decimal(1000), Decimal(-20), None, Decimal("1.57"))),
                    None, None, None, "prueba")
    widget = BodePlot()
    qtbot.addWidget(widget)
    widget.fijar(bode, ((Decimal("0.01"), Decimal(60)), (Decimal(10), Decimal(0))))
    # magnitud, fase, asintota y (CI-7 ola 15) la referencia de −20 dB/déc
    assert len(widget.grafica.curvas) == 4
    asintota = widget.grafica.curvas[2]
    assert asintota.nombre == "asíntota"
    assert asintota.estilo == "punteada"      # el color no es la unica senal ✓
