# SPDX-License-Identifier: MIT
"""CI-9 (ola 6): la conmutacion de un BJT por control de carga (§9.4.1).

El motor del dominio resuelve la ecuacion de la carga de base
``dQ_B/dt = i_B − Q_B/τ_B`` ✓ (``i_C = Q_B/τ_F`` ✓) y de ahi salen los cuatro
tiempos que pide el spec ✓:

- el **retardo** ``t_d = R_B·C_be·ln[V_I/(V_I − V_BE(on))]`` ✓;
- la **subida** ``t_r = τ_B·ln[(β·I_B1 − 0,1·I_CS)/(β·I_B1 − 0,9·I_CS)]`` ✓;
- el **almacenamiento** ``t_s = τ_B·ln[(I_B1 + I_B2)/(I_CS/β + I_B2)]`` ✓;
- la **caida** ``t_f = τ_B·ln[(I_CS/β + I_B2)/(0,1·I_CS/β + I_B2)]`` ✓.

El oraculo es la electronica de conmutacion del libro ✓ y el **segundo camino**
es el motor de transitorios certificado ✓, que resuelve los circuitos
equivalentes sin saber nada de transistores ✓.
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from decimal import Decimal

import pytest

from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.circuits.control_carga import (
    CONVENCION_CAIDA_BJT,
    CONVENCION_SUBIDA,
    solve_conmutacion_bjt,
    tiempo_de_almacenamiento_bjt,
    tiempo_de_caida_bjt,
    tiempo_de_retardo,
    tiempo_de_subida,
)
from academic_core.domain.engineering.math.logarithm import make_context

CTX = make_context()

# Un transistor de conmutacion tipico ✓: 5 V de entrada, 0,7 V de conduccion,
# 1 kΩ de base y 100 pF de entrada; 1 mA de base en los dos sentidos, 10 mA de
# colector saturado, β = 100 y 100 ps de transito ✓.
V_I = Decimal(5)
V_BE_ON = Decimal("0.7")
R_B = Decimal(1000)
C_BE = Decimal("100e-12")
I_B1 = Decimal("1e-3")
I_B2 = Decimal("1e-3")
I_CS = Decimal("10e-3")
BETA = Decimal(100)
TAU_F = Decimal("100e-12")


def _conmutacion(**cambios):
    valores = {"v_i": V_I, "v_be_on": V_BE_ON, "r_b": R_B, "c_be": C_BE,
               "i_b1": I_B1, "i_b2": I_B2, "i_cs": I_CS, "beta": BETA,
               "tau_f": TAU_F}
    valores.update(cambios)
    return solve_conmutacion_bjt(
        valores["v_i"], valores["v_be_on"], valores["r_b"], valores["c_be"],
        valores["i_b1"], valores["i_b2"], valores["i_cs"], valores["beta"],
        valores["tau_f"], ctx=CTX)


def _cerca(valor, esperado, tolerancia):
    return abs(valor - esperado) < tolerancia


def test_los_cuatro_tiempos_salen_del_libro():
    # Los cuatro oraculos, a mano ✓ (ns: 15,08228897 ✓ 0,84260344 ✓
    # 5,97837001 ✓ 0,85359849 ✓).
    conm = _conmutacion()
    assert _cerca(conm.td, Decimal("15.08228897e-9"), Decimal("1e-16"))
    assert _cerca(conm.tr, Decimal("0.84260344e-9"), Decimal("1e-16"))
    assert _cerca(conm.ts, Decimal("5.97837001e-9"), Decimal("1e-16"))
    assert _cerca(conm.tf, Decimal("0.85359849e-9"), Decimal("1e-16"))


def test_las_funciones_sueltas_dan_lo_mismo_que_el_solver():
    conm = _conmutacion()
    assert conm.td == tiempo_de_retardo(V_I, V_BE_ON, R_B, C_BE, CTX)
    assert conm.tr == tiempo_de_subida(I_B1, I_CS, BETA, TAU_F, CTX)
    assert conm.ts == tiempo_de_almacenamiento_bjt(I_B1, I_B2, I_CS, BETA,
                                                   TAU_F, CTX)
    assert conm.tf == tiempo_de_caida_bjt(I_B2, I_CS, BETA, TAU_F, CTX)


def test_la_carga_de_base_va_del_corte_al_borde_y_al_10_por_ciento():
    conm = _conmutacion()
    # La constante de la base es β·τ_F ✓ y la carga de saturacion τ_F·I_CS ✓.
    assert conm.tau_b == CTX.multiply(BETA, TAU_F)
    assert conm.q_sat == CTX.multiply(TAU_F, I_CS)
    assert conm.q_on == CTX.multiply(conm.tau_b, I_B1)
    assert conm.q_x == CTX.subtract(conm.q_on, conm.q_sat)
    # Los pasos empiezan en el corte ✓ y acaban en el 10 % de la saturacion ✓.
    assert conm.pasos[0].fase == "SUBIDA"
    assert conm.pasos[0].t == 0
    assert conm.pasos[0].q == 0
    assert conm.pasos[-1].fase == "CAIDA"
    assert _cerca(conm.pasos[-1].q, CTX.multiply(Decimal("0.1"), conm.q_sat),
                  conm.q_sat / Decimal(100000))
    # Y el ultimo instante de la caida es su tiempo ✓ (cada fase lleva su
    # propio instante desde su comienzo ✓).
    assert _cerca(conm.pasos[-1].t, conm.tf, conm.tf / Decimal(100000))


def test_las_fases_de_la_carga_estan_en_orden():
    conm = _conmutacion()
    fases = [p.fase for p in conm.pasos]
    assert fases[0] == "SUBIDA"
    assert "ALMACENAMIENTO" in fases
    assert fases[-1] == "CAIDA"
    # Cada fase lleva su propio instante desde su comienzo ✓: dentro de una
    # fase el tiempo no retrocede ✓.
    for antes, despues in zip(conm.pasos, conm.pasos[1:]):
        if antes.fase == despues.fase:
            assert despues.t >= antes.t


def test_mas_carga_sobrante_da_mas_tiempo_de_almacenamiento():
    # Con mas corriente de base de encendido (y la misma de apagado ✓) la
    # carga sobrante es mayor ✓ y el transistor tarda mas en salir de la
    # saturacion ✓.
    poco = _conmutacion(i_b1=Decimal("5e-4"))
    mucho = _conmutacion(i_b1=Decimal("2e-3"))
    assert mucho.q_x > poco.q_x
    assert mucho.ts > poco.ts


def test_el_segundo_camino_confirma_los_cuatro_tiempos():
    # El motor de transitorios resuelve los tres circuitos equivalentes ✓ y
    # sus tiempos coinciden con los exactos ✓.
    conm = _conmutacion()
    ver = conm.verificacion
    assert ver is not None
    assert ver.estado == "verificado"
    assert ver.td is not None and ver.tr is not None
    assert ver.ts is not None and ver.tf is not None
    assert ver.desviacion_maxima < Decimal("1e-4")
    assert ver.muestras > 900


def test_una_entrada_mala_se_declara():
    # V_I no supera la conduccion ✓: el transistor no enciende nunca ✓.
    with pytest.raises(EntradaInvalida):
        _conmutacion(v_i=Decimal("0.5"))
    # La base no satura ✓: no hay carga sobrante que vaciar ✓.
    with pytest.raises(EntradaInvalida):
        _conmutacion(i_b1=Decimal("1e-5"))
    # Ni llega al 90 % de la corriente de saturacion ✓: no hay subida ✓.
    with pytest.raises(EntradaInvalida):
        tiempo_de_subida(Decimal("1e-5"), I_CS, BETA, TAU_F, CTX)
    with pytest.raises(EntradaInvalida):
        tiempo_de_caida_bjt(Decimal("0"), I_CS, BETA, TAU_F, CTX)


def test_el_servicio_aplana_la_conmutacion_para_la_vista():
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    vista = app.engineering.conmutacion_bjt(
        "5 V", "0.7 V", "1 kohm", "100 pF", "1 mA", "1 mA", "10 mA", "100",
        "100 ps")
    assert vista.estado == "SOLVED", vista.motivo
    assert vista.td > 0 and vista.tr > 0 and vista.ts > 0 and vista.tf > 0
    assert vista.tau_b > 0
    assert vista.q_sat > 0 and vista.q_x > 0
    assert len(vista.pasos) == 14
    assert vista.verificacion == "verificado"
    assert vista.convencion_subida == CONVENCION_SUBIDA
    assert vista.convencion_caida == CONVENCION_CAIDA_BJT


def test_el_servicio_declara_una_entrada_mala():
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    vista = app.engineering.conmutacion_bjt(
        "5 V", "0.7 V", "1 kohm", "100 pF", "1 mA", "1 mA", "10 mA", "100",
        "no es un tiempo")
    assert vista.estado == "INVALID_INPUT"
    assert vista.motivo


def test_el_panel_muestra_los_tiempos_y_la_carga(qtbot):
    from academic_core.ui.conmutacion_bjt import ConmutacionBJTPanel

    class _Vista:
        estado = "SOLVED"
        td = Decimal("15.08e-9")
        tr = Decimal("0.843e-9")
        ts = Decimal("5.978e-9")
        tf = Decimal("0.854e-9")
        tau_b = Decimal("10e-9")
        q_sat = Decimal("1e-12")
        q_x = Decimal("9e-12")
        pasos = (("SUBIDA", Decimal(0), Decimal(0), Decimal(0)),
                 ("CAIDA", Decimal("5.98e-9"), Decimal("1e-13"),
                  Decimal("1e-3")))
        verificacion = "verificado"
        desviacion = Decimal("8e-6")
        convencion_subida = CONVENCION_SUBIDA
        convencion_caida = CONVENCION_CAIDA_BJT
        motivo = ""

    panel = ConmutacionBJTPanel()
    qtbot.addWidget(panel)
    panel.fijar(_Vista())
    assert panel.tabla_tiempos.rowCount() == 7
    assert "retardo" in panel.tabla_tiempos.item(0, 0).text()
    assert panel.tabla_carga.rowCount() == 2
    assert panel.tabla_carga.item(0, 0).text() == "SUBIDA"
    assert "verificado" in panel.etiqueta.text()


def test_el_panel_muestra_el_motivo_cuando_no_se_puede(qtbot):
    from academic_core.ui.conmutacion_bjt import ConmutacionBJTPanel

    class _Vista:
        estado = "INVALID_INPUT"
        motivo = "con esa corriente de base el transistor no esta saturado"
        pasos = ()

    panel = ConmutacionBJTPanel()
    qtbot.addWidget(panel)
    panel.fijar(_Vista())
    assert panel.tabla_tiempos.rowCount() == 0
    assert "saturado" in panel.etiqueta.text()


def test_el_panel_de_ingenieria_ofrece_el_boton():
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.engineering import EngineeringPanel
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    panel = EngineeringPanel(app)
    assert panel.btn_conmutacion_bjt.text().startswith("Conmutación BJT")
    assert panel.btn_conmutacion_bjt.toolTip()
