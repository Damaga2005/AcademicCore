# SPDX-License-Identifier: MIT
"""CI-9 (ola 5): la conmutacion de un diodo por control de carga (§9.2.2).

El motor del dominio resuelve la ecuacion de control de carga
``dQ/dt = −Q/τ_F − I_R`` ✓ y da los dos tiempos que pide el spec ✓:

- el **tiempo de almacenamiento** ``t_s = τ_F·ln(1 + I_F/I_R)`` ✓;
- el **tiempo de caida** ``t_f = ln(2)·R·C_j` ✓ (convencion del 50 % ✓).

El oraculo es la **electronica de conmutacion** ✓ (el libro de referencia ✓) y
el **segundo camino** es el motor de transitorios certificado ✓, que resuelve
el circuito equivalente sin saber nada de diodos ✓.
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from decimal import Decimal

import pytest

from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.circuits.control_carga import (
    CONVENCION_CAIDA,
    carga_en,
    carga_almacenada,
    solve_conmutacion,
    tiempo_de_almacenamiento,
    tiempo_de_caida,
)
from academic_core.domain.engineering.math.logarithm import make_context

CTX = make_context()

# Un diodo de silicio tipico ✓: 1 mA de conduccion, 20 ns de vida de los
# minoritarios, 50 ohmios de fuente y 10 pF de capacidad de union ✓.
I_F = Decimal("1e-3")
I_R = Decimal("1e-3")
TAU_F = Decimal("20e-9")
R = Decimal("50")
C_J = Decimal("10e-12")


def _conmutacion(**cambios):
    valores = {"i_f": I_F, "i_r": I_R, "tau_f": TAU_F, "r": R, "c_j": C_J}
    valores.update(cambios)
    return solve_conmutacion(valores["i_f"], valores["i_r"], valores["tau_f"],
                             valores["r"], valores["c_j"], ctx=CTX)


def test_el_tiempo_de_almacenamiento_cumple_la_formula_del_libro():
    # t_s = τ_F·ln(1 + I_F/I_R) ✓: con I_F = I_R sale τ_F·ln(2) ✓.
    t_s = tiempo_de_almacenamiento(I_F, I_R, TAU_F, CTX)
    esperado = TAU_F * Decimal("0.693147180559945309417232121458176568")
    assert abs(t_s - esperado) < TAU_F / Decimal(1000)


def test_el_tiempo_de_caida_cumple_la_formula_del_libro():
    # t_f = ln(2)·R·C_j ✓.
    t_f = tiempo_de_caida(R, C_J, CTX)
    esperado = Decimal("0.693147180559945309417232121458176568") * R * C_J
    assert abs(t_f - esperado) < C_J / Decimal(1000)


def test_la_conmutacion_da_los_dos_tiempos():
    conm = _conmutacion()
    assert conm.t_s == tiempo_de_almacenamiento(I_F, I_R, TAU_F, CTX)
    assert conm.t_f == tiempo_de_caida(R, C_J, CTX)
    assert conm.t_sw == CTX.add(conm.t_s, conm.t_f)
    # La carga almacenada es I_F·τ_F ✓.
    assert conm.q0 == carga_almacenada(I_F, TAU_F, CTX)
    # 13,86 ns de almacenamiento y 346,6 ps de caida ✓.
    assert abs(conm.t_s - Decimal("13.86e-9")) < Decimal("0.01e-9")
    assert abs(conm.t_f - Decimal("346.6e-12")) < Decimal("0.1e-12")


def test_la_solucion_paso_a_paso_empieza_y_acaba_bien():
    conm = _conmutacion()
    assert len(conm.pasos) == 9
    primero, ultimo = conm.pasos[0], conm.pasos[-1]
    # Al principio toda la carga esta almacenada ✓ y la corriente es la
    # de conduccion menos la inversa ✓.
    assert primero.t == 0
    assert primero.q == conm.q0
    assert primero.i == I_F - I_R
    # Al final la carga se ha agotado ✓ y la corriente es la inversa ✓.
    assert abs(ultimo.q) < conm.q0 / Decimal(1000000)
    assert abs(ultimo.i + I_R) < I_R / Decimal(1000000)


def test_la_carga_sigue_la_ecuacion_de_control_de_carga():
    # La solucion analitica cumple dQ/dt = −Q/τ_F − I_R ✓ (por diferencias
    # finitas cerca de un punto) ✓.
    conm = _conmutacion()
    t = conm.t_s / 2
    h = conm.t_s / Decimal(100000)
    q1 = carga_en(t - h, conm.q0, I_R, TAU_F, CTX)
    q2 = carga_en(t + h, conm.q0, I_R, TAU_F, CTX)
    derivada = (q2 - q1) / (2 * h)
    esperada = -(q2 + q1) / (2 * TAU_F) - I_R
    assert abs(derivada - esperada) < abs(esperada) / Decimal(1000)


def test_el_segundo_camino_confirma_el_tiempo_de_almacenamiento():
    # El motor de transitorios resuelve el circuito equivalente ✓ y su
    # tiempo de almacenamiento coincide con el exacto ✓.
    conm = _conmutacion()
    ver = conm.verificacion
    assert ver is not None
    assert ver.estado == "verificado"
    assert ver.desviacion_t_s < conm.t_s / Decimal(1000)
    assert ver.desviacion_maxima < Decimal("1e-3")
    assert ver.muestras > 100


def test_un_margen_de_conmutacion_mayor_da_mas_tiempo_de_almacenamiento():
    # Con la misma corriente inversa pero mas conduccion, el diodo tarda
    # mas en vaciarse ✓ (la carga almacenada es mayor ✓).
    poco = _conmutacion(i_f=Decimal("1e-4"))
    mucho = _conmutacion(i_f=Decimal("1e-2"))
    assert mucho.t_s > poco.t_s
    assert mucho.q0 > poco.q0


def test_una_entrada_mala_se_declara():
    with pytest.raises(EntradaInvalida):
        _conmutacion(i_f=Decimal("0"))
    with pytest.raises(EntradaInvalida):
        _conmutacion(tau_f=Decimal("-1"))
    with pytest.raises(EntradaInvalida):
        tiempo_de_caida(Decimal("0"), C_J, CTX)


def test_el_servicio_aplana_la_conmutacion_para_la_vista():
    os.environ["ACORE_DATA_DIR"] = os.path.join(
        os.environ.get("ACORE_DATA_DIR", "."), "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    vista = app.engineering.conmutacion("1 mA", "1 mA", "20 ns", "50 ohm",
                                         "10 pF")
    assert vista.estado == "SOLVED", vista.motivo
    assert vista.t_s > 0
    assert vista.t_f > 0
    assert len(vista.pasos) == 9
    assert vista.verificacion == "verificado"
    assert vista.convencion == CONVENCION_CAIDA


def test_el_servicio_declara_una_entrada_mala():
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    vista = app.engineering.conmutacion("1 mA", "1 mA", "20 ns", "50 ohm",
                                         "no es una capacidad")
    assert vista.estado == "INVALID_INPUT"
    assert vista.motivo


def test_el_panel_muestra_los_tiempos_y_los_pasos(qtbot):
    from academic_core.ui.conmutacion import ConmutacionPanel

    class _Vista:
        estado = "SOLVED"
        t_s = Decimal("13.86e-9")
        t_f = Decimal("346.6e-12")
        t_sw = Decimal("14.21e-9")
        q0 = Decimal("2e-11")
        pasos = ((Decimal(0), Decimal("2e-11"), Decimal(0)),
                 (Decimal("13.86e-9"), Decimal(0), Decimal("-1e-3")))
        verificacion = "verificado"
        desviacion = Decimal("2.5e-7")
        convencion = CONVENCION_CAIDA
        motivo = ""

    panel = ConmutacionPanel()
    qtbot.addWidget(panel)
    panel.fijar(_Vista())
    assert panel.tabla_tiempos.rowCount() == 4
    assert "almacenamiento" in panel.tabla_tiempos.item(0, 0).text()
    assert panel.tabla_pasos.rowCount() == 2
    assert panel.tabla_pasos.item(0, 0).text() == "0"
    assert "verificado" in panel.etiqueta.text()


def test_el_panel_muestra_el_motivo_cuando_no_se_puede(qtbot):
    from academic_core.ui.conmutacion import ConmutacionPanel

    class _Vista:
        estado = "INVALID_INPUT"
        motivo = "la corriente inversa debe ser mayor que cero"
        pasos = ()

    panel = ConmutacionPanel()
    qtbot.addWidget(panel)
    panel.fijar(_Vista())
    assert panel.tabla_tiempos.rowCount() == 0
    assert "mayor que cero" in panel.etiqueta.text()


def test_el_panel_de_ingenieria_ofrece_el_boton():
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.engineering import EngineeringPanel
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    panel = EngineeringPanel(app)
    assert panel.btn_conmutacion.text().startswith("Conmutación")
    assert panel.btn_conmutacion.toolTip()
