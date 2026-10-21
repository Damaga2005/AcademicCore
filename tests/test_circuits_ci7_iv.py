# SPDX-License-Identifier: MIT
"""CI-7 (ola 4): la curva I-V con la recta de carga y el punto de operacion.

El oráculo es **a mano**: con la red exterior ``V2 = 5 V`` en serie con
``R2 = 1 kΩ`` y un diodo con ``Vγ = 0,7 V``, el diodo conduce con 0,7 V ✓ y la
corriente es ``(5 − 0,7)/1k = 4,3 mA`` ✓ — el punto de operacion que da el
motor ✓.
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from decimal import Decimal
from fractions import Fraction

import pytest

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits.tramos import (
    ModeloDiodo,
    caracteristica_i_v,
)
from academic_core.domain.engineering.units import parse_quantity as q


def _c(*comps):
    c = Circuit("car")
    for comp in comps:
        c.add(comp)
    return c


def _r(ref, valor, a, b):
    return Component(ref, "R", q(valor), {"1": a, "2": b})


def _i(ref, valor, p, n):
    return Component(ref, "I", q(valor), {"+": p, "-": n})


def _v(ref, valor, p, n):
    return Component(ref, "V", q(valor), {"+": p, "-": n})


def _d(ref, a, k):
    return Component(ref, "D", None, {"A": a, "K": k},
                     {"Is": q("1e-14 A"), "n": q("1.0"), "Vt": q("0.025852 V")})


def _modelos():
    return {"D1": ModeloDiodo(ref="D1", kind="VGAMMA", vgamma=Fraction(7, 10))}


def _circuito():
    # La corriente que se inyecta (el barrido) en paralelo con la red exterior
    # V2 + R2 y el diodo ✓.
    return _c(
        _i("I1", "1 mA", "a", "0"),
        _v("V2", "5 V", "in", "0"),
        _r("R2", "1 kohm", "in", "a"),
        _d("D1", "a", "0"),
    )


def _caracteristica():
    return caracteristica_i_v(
        _circuito(), _modelos(), "I1", "a",
        [Decimal(0), Decimal("0.001"), Decimal("0.002"), Decimal("0.003"),
         Decimal("0.004"), Decimal("0.005")],
        puerto=("a", "0"))


# --------------------------------------------------------------------------- #
# El dominio
# --------------------------------------------------------------------------- #

def test_el_tevenin_es_el_de_la_red_exterior():
    sol = _caracteristica()
    assert sol.status == "SOLVED"
    assert sol.vth == Decimal(5)
    assert sol.rth == Decimal(1000)


def test_la_recta_de_carga_va_de_vth_a_cero():
    sol = _caracteristica()
    (i0, v0), (i1, v1) = sol.recta
    assert v0 == Decimal(5)          # con i = 0, v = Vth ✓
    assert v1 == Decimal(0)          # con i = 5 mA, v = 5 - 5 = 0 ✓


def test_el_punto_de_operacion_es_el_de_la_mano():
    # El diodo conduce con 0,7 V -> i = (5 - 0,7)/1k = 4,3 mA ✓.
    sol = _caracteristica()
    assert sol.interseccion is not None
    i_op, v_op = sol.interseccion
    assert abs(i_op - Decimal("0.0043")) < Decimal("1e-9")
    assert abs(v_op - Decimal("0.7")) < Decimal("1e-9")


def test_la_caracteristica_tiene_los_puntos_del_barrido():
    sol = _caracteristica()
    assert len(sol.puntos) == 6
    # con el modelo VGAMMA el diodo conduce siempre con Vgamma ✓
    assert all(p.salida == Decimal("0.7") for p in sol.puntos)


# --------------------------------------------------------------------------- #
# La vista
# --------------------------------------------------------------------------- #

@pytest.fixture()
def vista(qtbot):
    from academic_core.ui.iv import IvPlot
    w = IvPlot()
    qtbot.addWidget(w)
    return w


def test_la_vista_pinta_la_curva_y_la_recta(vista):
    vista.fijar(_caracteristica())
    trazo = vista.grafica.trazo()
    assert not trazo.vacio
    assert len(vista.grafica.curvas) == 2
    assert vista.grafica.curvas[0].nombre == "característica"
    assert vista.grafica.curvas[1].nombre == "recta de carga"
    # la recta de carga va con otro estilo (el color no es la unica senal ✓)
    assert vista.grafica.curvas[1].estilo == "discontinua"


def test_la_vista_marca_el_punto_de_operacion(vista):
    vista.fijar(_caracteristica())
    assert len(vista.grafica.marcadores) == 1
    assert "4.3" in vista.etiqueta_operacion.text()
    assert "0.7" in vista.etiqueta_operacion.text()


def test_sin_corte_se_dice(vista):
    from academic_core.domain.engineering.circuits.tramos import (
        SolucionCaracteristica,
    )
    vista.fijar(SolucionCaracteristica("I1", "a", status="SOLVED"))
    assert vista.grafica.marcadores == ()
    assert "no hay corte" in vista.etiqueta_operacion.text()


# --------------------------------------------------------------------------- #
# El servicio y el diálogo
# --------------------------------------------------------------------------- #

def test_el_servicio_calcula_la_caracteristica(tmp_path):
    import os
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    app.engineering.create_project("P")
    app.engineering.save_circuit("P", _circuito())
    vista = app.engineering.caracteristica_i_v(
        "P", "car", "I1", "a",
        (Decimal(0), Decimal("0.001"), Decimal("0.002"), Decimal("0.003"),
         Decimal("0.004"), Decimal("0.005")),
        puerto=("a", "0"))
    assert vista.estado == "SOLVED"
    assert "4.3" in vista.operacion or "0.0043" in vista.operacion


def test_el_servicio_declara_un_circuito_sin_diodos(tmp_path):
    import os
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    app.engineering.create_project("P")
    app.engineering.save_circuit("P", _c(
        _v("V1", "5 V", "in", "0"), _r("R1", "1 kohm", "in", "0")))
    vista = app.engineering.caracteristica_i_v("P", "car", "V1", "in", (Decimal(1),))
    assert vista.estado == "UNSUPPORTED"
    assert "diodos" in vista.detalle


def test_el_dialogo_muestra_la_curva(qtbot):
    from academic_core.application.engineering import IvView
    from academic_core.ui.iv import IvDialog
    solucion = _caracteristica()
    vista = IvView("SOLVED", solucion.detalle, solucion, "i = 0,0043 A")
    dialogo = IvDialog(None, vista)
    qtbot.addWidget(dialogo)
    assert not dialogo.grafica.grafica.trazo().vacio
    assert "4.3" in dialogo.grafica.etiqueta_operacion.text()
