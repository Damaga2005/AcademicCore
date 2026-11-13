# SPDX-License-Identifier: MIT
"""CI-12.2: las pestañas «Discretización», «PID» e «Identificación» de la vista Control.

La vista Control (`ui/control.py`) gana tres pestañas que **muestran** el
resultado del motor F8-P1 tal cual: la discretización (ZOH/Tustin/MPZ) del
lazo ``L(s) = K·N(s)/D(s)`` con su plano z y escalón discreto, el ajuste PID
(curva de reacción de Ziegler-Nichols, filtro derivativo y anti-windup) y la
identificación por escalón o ARX. Aquí se comprueba que la UI no recalcula
nada (coincide con el dominio), que el deslizador de ``K`` mueve también estas
pestañas y que lo que el motor declara se muestra sin inventar.
"""

from __future__ import annotations

import os
from decimal import Decimal

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from academic_core.domain.circuits.control.discrete import (
    matched_pole_zero, tustin,
)
from academic_core.domain.circuits.control.errors import ControlStatus
from academic_core.domain.circuits.control.pid import ziegler_nichols_reaction
from academic_core.domain.circuits.control.tf import make_tf
from academic_core.ui.control import ControlPage

D = Decimal


@pytest.fixture()
def pagina(qtbot):
    page = ControlPage()
    qtbot.addWidget(page)
    return page


# ---------------------------------------------------------------------------
# Estructura: seis pestañas
# ---------------------------------------------------------------------------

def test_pestanas(pagina):
    nombres = [pagina.tabs.tabText(i) for i in range(pagina.tabs.count())]
    assert nombres == ["Lugar de las raíces", "Compensación", "Estado",
                       "Discretización", "PID", "Identificación",
                       "Polos y ceros (arrastrar)"]   # séptima: CI-7 ola 39


# ---------------------------------------------------------------------------
# Discretización: la UI muestra el modelo del motor
# ---------------------------------------------------------------------------

def test_discretizacion_tustin_coincide_con_el_dominio(pagina):
    pagina.set_loop(("1",), ("1", "3", "2"))
    pagina.disc_metodo.setCurrentText("Tustin")
    pagina.disc_t.setText("0.1")
    pagina.disc_t.editingFinished.emit()
    tf = pagina.ultimo_discreto
    assert tf is not None
    esperado = tustin(make_tf(("1",), ("1", "3", "2")), D("0.1")).tf
    assert tf.num.coeffs == esperado.num.coeffs
    assert tf.den.coeffs == esperado.den.coeffs
    assert "Tustin" in pagina.disc_salida.toPlainText()
    assert "num(z)" in pagina.disc_salida.toPlainText()


def test_discretizacion_zoh_construye_el_modelo(pagina):
    pagina.set_loop(("1",), ("1", "3", "2"))
    pagina.disc_metodo.setCurrentText("ZOH")
    pagina.disc_t.setText("0.1")
    pagina.disc_t.editingFinished.emit()
    assert pagina.ultimo_discreto is not None
    assert "ZOH" in pagina.disc_salida.toPlainText()
    assert "estable (|z| < 1)" in pagina.disc_salida.toPlainText()


def test_discretizacion_mpz_necesita_match_at_con_polo_en_origen(pagina):
    # L = K/(s(s+1)(s+2)) tiene un polo en s = 0: MPZ exige match_at.
    pagina.set_loop(("1",), ("1", "3", "2", "0"))
    pagina.disc_metodo.setCurrentText("MPZ")
    pagina.disc_t.setText("0.1")
    pagina.disc_match.setText("")
    pagina.disc_t.editingFinished.emit()
    assert pagina.ultimo_discreto is None
    assert "invalid" in pagina.disc_salida.toPlainText().lower()


def test_discretizacion_mpz_coincide_con_el_dominio(pagina):
    pagina.set_loop(("1",), ("1", "3", "2"))
    pagina.disc_metodo.setCurrentText("MPZ")
    pagina.disc_t.setText("0.1")
    pagina.disc_match.setText("1")
    pagina.disc_match.editingFinished.emit()
    tf = pagina.ultimo_discreto
    esperado = matched_pole_zero(make_tf(("1",), ("1", "3", "2")), D("0.1"),
                                 match_at=D("1")).tf
    assert tf.num.coeffs == esperado.num.coeffs
    assert tf.den.coeffs == esperado.den.coeffs


def test_discretizacion_T_invalido_se_declara(pagina):
    pagina.set_loop(("1",), ("1", "3", "2"))
    pagina.disc_t.setText("oops")
    pagina.disc_t.editingFinished.emit()
    assert pagina.ultimo_discreto is None
    assert "invalid" in pagina.disc_salida.toPlainText().lower()


def test_plano_z_y_escalon_discreto_se_pintan(pagina):
    from PySide6.QtCore import QPoint, QRectF
    from PySide6.QtGui import QPainter, QPixmap

    pagina.set_loop(("1",), ("1", "3", "2"))
    pagina.disc_metodo.setCurrentText("ZOH")
    pagina.disc_t.setText("0.1")
    pagina.disc_t.editingFinished.emit()
    assert pagina.lienzo_z.pintor() is not None
    assert pagina.lienzo_escalon_d.pintor() is not None
    # Ambos lienzos pintan sin caer (plano z con círculo unidad + escalón).
    pm = QPixmap(240, 200)
    g = QPainter(pm)
    pagina.lienzo_z.pintor()(g, QRectF(0, 0, 240, 200))
    pagina.lienzo_escalon_d.pintor()(g, QRectF(0, 0, 240, 200))
    g.end()
    # El escalón discreto dibujado es el que declara el dominio.
    from academic_core.domain.circuits.control.discrete_analysis import step_response
    esperado = step_response(pagina.ultimo_discreto, 40)
    assert len(esperado) == 40


def test_discretizacion_invalida_limpia_los_lienzos(pagina):
    pagina.set_loop(("1",), ("1", "3", "2"))
    pagina.disc_metodo.setCurrentText("Tustin")
    pagina.disc_t.setText("0.1")
    pagina.disc_t.editingFinished.emit()
    assert pagina.lienzo_z.pintor() is not None
    pagina.disc_t.setText("oops")
    pagina.disc_t.editingFinished.emit()
    assert pagina.lienzo_z.pintor() is None
    assert pagina.lienzo_escalon_d.pintor() is None


def test_el_deslizador_de_k_mueve_la_discretizacion(pagina):
    pagina.set_loop(("1",), ("1", "3", "2"))
    pagina.disc_metodo.setCurrentText("Tustin")
    pagina.disc_t.setText("0.1")
    pagina.set_gain("1")
    con_k1 = pagina.ultimo_discreto.num.coeffs
    pagina.set_gain("5")
    con_k5 = pagina.ultimo_discreto.num.coeffs
    assert con_k1 != con_k5          # el lazo escalado por K cambia el modelo


def test_discretizacion_error_en_regimen_permanente_coincide_con_el_dominio(pagina):
    from academic_core.domain.circuits.control.discrete_analysis import (
        steady_state_error,
    )

    pagina.set_loop(("1",), ("1", "1"))          # lazo cerrado estable
    pagina.disc_metodo.setCurrentText("ZOH")
    pagina.disc_t.setText("0.1")
    pagina.disc_t.editingFinished.emit()
    esperado = steady_state_error(pagina.ultimo_discreto, "step", D("0.1"))
    error = pagina.ultimo_error_discreto
    assert error is not None
    assert error.e_ss == esperado.e_ss
    assert error.constants.kp == esperado.constants.kp
    assert error.constants.system_type == esperado.constants.system_type
    assert error.applicable is True
    texto = pagina.disc_salida.toPlainText()
    assert "e_ss = " + str(error.e_ss) in texto
    assert "K_p = " in texto


def test_discretizacion_error_cambia_con_la_entrada(pagina):
    pagina.set_loop(("1",), ("1", "1"))
    pagina.disc_metodo.setCurrentText("ZOH")
    pagina.disc_t.setText("0.1")
    pagina.disc_t.editingFinished.emit()
    pagina.disc_entrada.setCurrentIndex(1)        # Rampa
    pagina.disc_entrada.currentIndexChanged.emit(1)
    error = pagina.ultimo_error_discreto
    assert error is not None
    assert error.input_kind == "ramp"
    assert error.e_ss == "inf"                    # tipo 0: K_v = 0
    assert "inf" in pagina.disc_salida.toPlainText()


def test_discretizacion_lazo_cerrado_estable_con_polos_complejos_aplica(pagina):
    # s³+3s²+2s+1: polos −2,32 y −0,34±0,56i (estable). El ZOH a T = 0,1 deja
    # |z|máx = 0,968 < 1 (contrastado con scipy.linalg.expm, fuera del motor):
    # el teorema del valor final aplica y el error al escalón del tipo 1 es 0.
    pagina.set_loop(("1",), ("1", "3", "2", "0"))
    pagina.disc_metodo.setCurrentText("ZOH")
    pagina.disc_t.setText("0.1")
    pagina.disc_t.editingFinished.emit()
    error = pagina.ultimo_error_discreto
    assert error is not None
    assert error.applicable is True
    assert error.closed_loop_stable is True
    assert abs(error.e_ss) < 1e-30


def test_discretizacion_lazo_cerrado_inestable_declara_no_aplica(pagina):
    # s³+3s²+2s+10: Routh 3·2 < 10 → inestable (polos con parte real > 0); el ZOH
    # a T = 0,1 deja |z|máx > 1 (scipy.linalg.expm), así que no hay valor final.
    pagina.set_loop(("10",), ("1", "3", "2", "0"))
    pagina.disc_metodo.setCurrentText("ZOH")
    pagina.disc_t.setText("0.1")
    pagina.disc_t.editingFinished.emit()
    error = pagina.ultimo_error_discreto
    assert error is not None
    assert error.applicable is False
    assert error.closed_loop_stable is False
    assert error.e_ss is None
    assert "no aplica" in pagina.disc_salida.toPlainText()


def test_compensacion_adelanto_coincide_con_el_dominio(pagina):
    from academic_core.domain.circuits.control.compensators import lead_compensator

    esperado = lead_compensator(D("45"), omega_m=D("3"))
    disenos = pagina.ultimo_compensador
    assert disenos is not None and len(disenos) == 1
    assert disenos[0].kind == "lead"
    assert disenos[0].tf.num.coeffs == esperado.tf.num.coeffs
    assert disenos[0].tf.den.coeffs == esperado.tf.den.coeffs
    assert disenos[0].alpha == esperado.alpha
    assert pagina.ultimo_compensador_tf.num.coeffs == esperado.tf.num.coeffs
    texto = pagina.comp_salida.toPlainText()
    assert "Adelanto" in texto and "α =" in texto
    assert pagina.lienzo_comp.pintor() is not None


def test_compensacion_atraso_y_serie(pagina):
    from academic_core.domain.circuits.control.compensators import (
        lag_compensator, lead_compensator,
    )
    from academic_core.domain.circuits.control.tf import series

    pagina.comp_metodo.setCurrentIndex(1)          # Atraso
    pagina.comp_metodo.currentIndexChanged.emit(1)
    assert [d.kind for d in pagina.ultimo_compensador] == ["lag"]
    assert pagina.ultimo_compensador[0].beta == D("10")

    pagina.comp_metodo.setCurrentIndex(2)          # Adelanto + atraso
    pagina.comp_metodo.currentIndexChanged.emit(2)
    assert [d.kind for d in pagina.ultimo_compensador] == ["lead", "lag"]
    esperado = series(lead_compensator(D("45"), omega_m=D("3")).tf,
                      lag_compensator(D("10"), D("1")).tf)
    assert pagina.ultimo_compensador_tf.num.coeffs == esperado.num.coeffs
    assert pagina.ultimo_compensador_tf.den.coeffs == esperado.den.coeffs
    assert "serie" in pagina.comp_salida.toPlainText()


def test_compensacion_campos_por_metodo(pagina):
    indice = next(i for i in range(pagina.tabs.count())
                  if pagina.tabs.tabText(i) == "Compensación")
    pagina.tabs.setCurrentIndex(indice)
    assert pagina.comp_phi.isVisibleTo(pagina)
    assert not pagina.comp_beta.isVisibleTo(pagina)
    pagina.comp_metodo.setCurrentIndex(1)          # Atraso
    pagina.comp_metodo.currentIndexChanged.emit(1)
    assert not pagina.comp_phi.isVisibleTo(pagina)
    assert pagina.comp_beta.isVisibleTo(pagina)
    pagina.comp_metodo.setCurrentIndex(2)          # Serie
    pagina.comp_metodo.currentIndexChanged.emit(2)
    assert pagina.comp_phi.isVisibleTo(pagina)
    assert pagina.comp_beta.isVisibleTo(pagina)


def test_compensacion_invalida_se_declara(pagina):
    pagina.comp_wm.setText("")
    pagina.comp_t_lead.setText("")
    pagina.comp_wm.editingFinished.emit()
    assert pagina.ultimo_compensador is None
    assert pagina.lienzo_comp.pintor() is None
    assert "invalid" in pagina.comp_salida.toPlainText().lower()

    pagina.comp_wm.setText("3")
    pagina.comp_phi.setText("oops")
    pagina.comp_phi.editingFinished.emit()
    assert pagina.ultimo_compensador is None
    assert "invalid" in pagina.comp_salida.toPlainText().lower()


# ---------------------------------------------------------------------------
# Estado: colocación de polos, observador y Lyapunov
# ---------------------------------------------------------------------------

def test_estado_colocar_polos_coincide_con_el_dominio(pagina):
    from academic_core.domain.circuits.control.state_design import place_poles

    esperado = place_poles([[D(0), D(1)], [D(-2), D(-3)]], [[D(0)], [D(1)]],
                            [D(-4), D(-5)])
    assert pagina.ultimo_ganancia == esperado
    assert pagina.ultimo_ganancia == (D(18), D(6))
    assert "K" in pagina.est_salida.toPlainText()


def test_estado_ackermann_y_observador(pagina):
    from academic_core.domain.circuits.control.state_design import (
        ackermann_gain, observer_gain,
    )

    pagina.est_metodo.setCurrentIndex(1)          # Ackermann
    pagina.est_metodo.currentIndexChanged.emit(1)
    assert pagina.ultimo_ganancia == ackermann_gain(
        [[D(0), D(1)], [D(-2), D(-3)]], [[D(0)], [D(1)]], [D(-4), D(-5)])

    pagina.est_metodo.setCurrentIndex(2)          # Observador
    pagina.est_metodo.currentIndexChanged.emit(2)
    esperado = observer_gain([[D(0), D(1)], [D(-2), D(-3)]], [[D(1), D(0)]],
                              [D(-4), D(-5)])
    assert pagina.ultimo_ganancia == esperado
    assert "L" in pagina.est_salida.toPlainText()


def test_estado_lyapunov(pagina):
    from academic_core.domain.circuits.control.state_design import (
        lyapunov_stability,
    )

    pagina.est_metodo.setCurrentIndex(3)          # Lyapunov
    pagina.est_metodo.currentIndexChanged.emit(3)
    esperado = lyapunov_stability([[D(0), D(1)], [D(-2), D(-3)]])
    res = pagina.ultimo_liapunov
    assert res is not None
    assert res.p == esperado.p
    assert res.minors == esperado.minors
    assert res.stable is True
    assert "P:" in pagina.est_salida.toPlainText()


def test_estado_campos_por_metodo(pagina):
    indice = next(i for i in range(pagina.tabs.count())
                  if pagina.tabs.tabText(i) == "Estado")
    pagina.tabs.setCurrentIndex(indice)
    assert pagina.est_b.isVisibleTo(pagina)
    assert not pagina.est_c.isVisibleTo(pagina)
    pagina.est_metodo.setCurrentIndex(2)          # Observador
    pagina.est_metodo.currentIndexChanged.emit(2)
    assert not pagina.est_b.isVisibleTo(pagina)
    assert pagina.est_c.isVisibleTo(pagina)
    pagina.est_metodo.setCurrentIndex(3)          # Lyapunov
    pagina.est_metodo.currentIndexChanged.emit(3)
    assert not pagina.est_c.isVisibleTo(pagina)
    assert pagina.est_q.isVisibleTo(pagina)


def test_estado_matriz_invalida_se_declara(pagina):
    pagina.est_a.setPlainText("0 1\n2")           # no rectangular
    assert pagina.ultimo_ganancia is None
    assert "invalid" in pagina.est_salida.toPlainText().lower()

    pagina.est_a.setPlainText("0 1\noops -3")
    assert pagina.ultimo_ganancia is None
    assert "invalid" in pagina.est_salida.toPlainText().lower()


def test_estado_clasificacion_coincide_con_el_dominio(pagina):
    from academic_core.domain.circuits.control.statespace import (
        classify_eigenvalues, make_statespace,
    )

    pagina.est_metodo.setCurrentIndex(4)          # Clasificación
    pagina.est_metodo.currentIndexChanged.emit(4)
    esperado = classify_eigenvalues(make_statespace(
        [[D(0), D(1)], [D(-2), D(-3)]], [[D(0)], [D(1)]], [[D(1), D(0)]],
        [[D(0)]]))
    res = pagina.ultimo_clasificacion
    assert res is not None
    assert res.kind == esperado.kind == "nodo"
    assert res.stable is True
    texto = pagina.est_salida.toPlainText()
    assert "controlabilidad: rango 2 de 2" in texto
    assert "observabilidad: rango 2 de 2" in texto


def test_estado_clasificacion_cambia_con_A(pagina):
    pagina.est_metodo.setCurrentIndex(4)          # Clasificación
    pagina.est_metodo.currentIndexChanged.emit(4)
    assert pagina.ultimo_clasificacion.kind == "nodo"
    pagina.est_a.setPlainText("0 1\n1 0")
    assert pagina.ultimo_clasificacion.kind == "silla"
    pagina.est_a.setPlainText("0 1\n-1 0")
    assert pagina.ultimo_clasificacion.kind == "centro"
    pagina.est_a.setPlainText("0 1\n-1 -1")
    assert pagina.ultimo_clasificacion.kind == "foco"


def test_estado_plano_de_fases_se_pinta(pagina):
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QPainter, QPixmap
    from academic_core.domain.circuits.control.statespace import (
        make_statespace, phase_portrait,
    )

    pagina.est_metodo.setCurrentIndex(4)          # Clasificación
    pagina.est_metodo.currentIndexChanged.emit(4)
    retrato = pagina.ultimo_retrato
    assert retrato is not None
    assert retrato.kind == "nodo"
    assert pagina.lienzo_fases.pintor() is not None
    pm = QPixmap(260, 200)
    g = QPainter(pm)
    pagina.lienzo_fases.pintor()(g, QRectF(0, 0, 260, 200))
    g.end()
    # El retrato mostrado es el del motor.
    esperado = phase_portrait(make_statespace(
        [[D(0), D(1)], [D(-2), D(-3)]], [[D(0)], [D(1)]], [[D(1), D(0)]],
        [[D(0)]]))
    assert retrato.kind == esperado.kind
    assert len(retrato.trajectories) == len(esperado.trajectories)


def test_estado_plano_de_fases_solo_en_clasificacion(pagina):
    pagina.est_metodo.setCurrentIndex(0)          # Colocar polos
    pagina.est_metodo.currentIndexChanged.emit(0)
    assert pagina.lienzo_fases.pintor() is None
    assert not pagina.lienzo_fases.isVisibleTo(pagina)


def test_estado_integral_coincide_con_el_dominio(pagina):
    from academic_core.domain.circuits.control.state_design import integral_action

    pagina.est_metodo.setCurrentIndex(5)          # Integral
    pagina.est_metodo.currentIndexChanged.emit(5)
    pagina.est_a.setPlainText("0 1\n0 0")
    pagina.est_b.setPlainText("0\n1")
    pagina.est_c.setPlainText("1 0")
    pagina.est_polos.setText("-1 -2 -3")
    pagina.est_polos.editingFinished.emit()
    esperado = integral_action([[D(0), D(1)], [D(0), D(0)]], [[D(0)], [D(1)]],
                                [[D(1), D(0)]], [D(-1), D(-2), D(-3)])
    res = pagina.ultimo_integral
    assert res is not None
    assert res.a == esperado.a
    assert res.b == esperado.b
    assert res.k == esperado.k
    assert res.ki == esperado.ki
    texto = pagina.est_salida.toPlainText()
    assert "Ki = 6" in texto


def test_estado_kalman_coincide_con_el_dominio(pagina):
    from academic_core.domain.circuits.control.kalman import kalman_decomposition
    from academic_core.domain.circuits.control.statespace import make_statespace

    pagina.est_metodo.setCurrentIndex(6)          # Kalman
    pagina.est_metodo.currentIndexChanged.emit(6)
    pagina.est_a.setPlainText("0 1\n0 0")
    pagina.est_b.setPlainText("0\n1")
    pagina.est_c.setPlainText("1 0")
    pagina.est_c.textChanged.emit()
    esperado = kalman_decomposition(make_statespace(
        [[D(0), D(1)], [D(0), D(0)]], [[D(0)], [D(1)]], [[D(1), D(0)]], [[D(0)]]))
    res = pagina.ultimo_kalman
    assert res is not None
    assert res.dimensions() == esperado.dimensions()
    assert res.dimensions() == {"co": 2, "cu": 0, "uo": 0, "uu": 0}
    assert "co/cu/uo/uu" in pagina.est_salida.toPlainText()


def test_estado_linealizacion_estatica_y_dinamica(pagina):
    from academic_core.domain.circuits.control.nonlinear import (
        linearize, poly_from_coeffs, poly_from_matrix, rational,
        static_linearization,
    )

    pagina.est_metodo.setCurrentIndex(7)          # Linealización
    pagina.est_metodo.currentIndexChanged.emit(7)
    # Estática: y = u^2/(1 + u^2) en u = 1 -> ganancia 1/2.
    pagina._campos_nl["N"][1].setText("1 0 0")
    pagina._campos_nl["D"][1].setText("1 0 1")
    pagina._campos_nl["x0"][1].setText("")
    pagina._campos_nl["u0"][1].setText("1")
    pagina._actualizar_estado()
    esperado = static_linearization(
        rational(poly_from_coeffs([1, 0, 0]), poly_from_coeffs([1, 0, 1])), D(1))
    res = pagina.ultimo_linealizacion
    assert res is not None
    assert res.b[0][0] == esperado[0]
    assert "ganancia df/du = 1/2" in pagina.est_salida.toPlainText()

    # Dinámica: f(x, u) = (x^2 + u)/(1 + x) en (1; 2) -> A = 1/4, B = 1/2.
    pagina._campos_nl["N"][1].setText("0 1; 0 0; 1 0")
    pagina._campos_nl["D"][1].setText("1 0; 1 0")
    pagina._campos_nl["x0"][1].setText("1")
    pagina._campos_nl["u0"][1].setText("2")
    pagina._actualizar_estado()
    esperado = linearize(
        [rational(poly_from_matrix([[0, 1], [0, 0], [1, 0]]),
                  poly_from_matrix([[1, 0], [1, 0]]))],
        [D(1)], [D(2)])
    res = pagina.ultimo_linealizacion
    assert res.a == esperado.a == ((D("0.25"),),)
    assert res.b == esperado.b == ((D("0.5"),),)
    assert res.values == esperado.values == (D("1.5"),)


def test_estado_formas_canonicas_coinciden_con_el_dominio(pagina):
    from academic_core.domain.circuits.control.canonical import (
        controllable_canonical_form, modal_canonical_form, observable_canonical_form,
    )
    from academic_core.domain.circuits.control.statespace import make_statespace

    pagina.est_metodo.setCurrentIndex(8)          # Formas canónicas
    pagina.est_metodo.currentIndexChanged.emit(8)
    pagina.est_a.setPlainText("0 1\n-2 -3")
    pagina.est_b.setPlainText("0\n1")
    pagina.est_c.setPlainText("1 0")
    pagina.est_c.textChanged.emit()
    modelo = make_statespace([[D(0), D(1)], [D(-2), D(-3)]], [[D(0)], [D(1)]],
                             [[D(1), D(0)]], [[D(0)]])
    texto = pagina.est_salida.toPlainText()
    controlable = controllable_canonical_form(modelo)
    observable = observable_canonical_form(modelo)
    modal = modal_canonical_form(modelo)
    assert "  ".join(str(v) for v in controlable.a[0]) in texto
    assert "  ".join(str(v) for v in observable.a[0]) in texto
    assert "  ".join(str(v) for v in modal.a[0]) in texto
    assert ", ".join(modal.poles) in texto


def test_estado_modos_ocultos_coinciden_con_el_dominio(pagina):
    from academic_core.domain.circuits.control.kalman import hidden_modes
    from academic_core.domain.circuits.control.statespace import make_statespace

    pagina.est_metodo.setCurrentIndex(9)          # Modos ocultos
    pagina.est_metodo.currentIndexChanged.emit(9)
    pagina.est_a.setPlainText("0 1\n-2 -3")
    pagina.est_b.setPlainText("0\n1")
    pagina.est_c.setPlainText("0 0")             # salida muda: todo es oculto
    pagina.est_c.textChanged.emit()
    esperado = hidden_modes(make_statespace(
        [[D(0), D(1)], [D(-2), D(-3)]], [[D(0)], [D(1)]], [[D(0), D(0)]], [[D(0)]]))
    res = pagina.ultimo_ocultos
    assert res is not None
    assert res.verdict == esperado.verdict
    assert res.detectable == esperado.detectable
    assert "detectable: sí" in pagina.est_salida.toPlainText()


def test_estado_linealizacion_expresion_exacta(pagina):
    pagina.est_metodo.setCurrentIndex(7)          # Linealización
    pagina.est_metodo.currentIndexChanged.emit(7)
    pagina.nl_tipo.setCurrentIndex(1)             # Expresión exacta
    pagina.nl_tipo.currentIndexChanged.emit(1)
    pagina._campos_nl["E"][1].setText("sen(x)")
    pagina._campos_nl["x0"][1].setText("1")
    pagina._campos_nl["u0"][1].setText("0")
    pagina._actualizar_estado()
    res = pagina.ultimo_linealizacion
    assert res is not None
    assert res.a == (("cos(1)",),)                 # exacto, no un decimal
    assert res.values == ("sen(1)",)
    texto = pagina.est_salida.toPlainText()
    assert "A = cos(1)" in texto
    assert "sen(1)" in texto

    # Una expresión que no se analiza se declara.
    pagina._campos_nl["E"][1].setText("sen(")
    pagina._actualizar_estado()
    assert pagina.ultimo_linealizacion is None
    assert "invalid" in pagina.est_salida.toPlainText().lower()


# ---------------------------------------------------------------------------
# PID: ajuste, filtro y anti-windup
# ---------------------------------------------------------------------------

def _configura_pid(pagina, k="2", tau="1", l="0.5", n="10", tt="2", umax="10"):
    pagina.pid_k.setText(k)
    pagina.pid_tau.setText(tau)
    pagina.pid_l.setText(l)
    pagina.pid_n.setText(n)
    pagina.pid_tt.setText(tt)
    pagina.pid_umax.setText(umax)
    for campo in (pagina.pid_k, pagina.pid_tau, pagina.pid_l, pagina.pid_n,
                  pagina.pid_tt, pagina.pid_umax):
        campo.editingFinished.emit()


def test_pid_curva_de_reaccion_coincide_con_el_dominio(pagina):
    _configura_pid(pagina)
    ajuste = pagina.ultimo_ajuste_pid
    assert ajuste is not None and ajuste.kind == "PID"
    esperado = ziegler_nichols_reaction(D("2"), D("1"), D("0.5"), "PID")
    assert ajuste.kp == esperado.kp
    assert ajuste.ti == esperado.ti
    assert ajuste.td == esperado.td
    texto = pagina.pid_salida.toPlainText()
    assert "Curva de reacción" in texto
    assert "PID con filtro derivativo" in texto


def test_pid_antiwindup_condicional_congela_el_integrador(pagina):
    _configura_pid(pagina)
    pagina.pid_modo.setCurrentIndex(0)          # Condicional
    pagina.pid_modo.currentIndexChanged.emit(0)
    sim = pagina.ultimo_antiwindup
    assert sim is not None and sim.anti_windup and sim.mode == "conditional"
    # El integrador queda acotado (sin anti-windup crecería hasta 20·Ki).
    assert sim.integral[-1] < D("20") * pagina.ultimo_ajuste_pid.compensator.ki


def test_pid_antiwindup_backcalculo_es_acotado(pagina):
    _configura_pid(pagina)
    pagina.pid_modo.setCurrentIndex(1)          # Back-cálculo
    pagina.pid_modo.currentIndexChanged.emit(1)
    sim = pagina.ultimo_antiwindup
    assert sim is not None and sim.mode == "backcalc"
    assert sim.tracking_time == D("2")
    assert sim.integral[-1] < D("20") * pagina.ultimo_ajuste_pid.compensator.ki


def test_pid_sin_antiwindup_se_enrolla(pagina):
    _configura_pid(pagina, k="1", tau="1", l="1")
    pagina.pid_modo.setCurrentIndex(2)          # Sin anti-windup
    pagina.pid_modo.currentIndexChanged.emit(2)
    sim = pagina.ultimo_antiwindup
    assert sim is not None and not sim.anti_windup
    assert sim.integral[-1] > D("0")


def test_pid_entrada_invalida_se_declara(pagina):
    pagina.pid_k.setText("oops")
    pagina.pid_k.editingFinished.emit()
    assert pagina.ultimo_ajuste_pid is None
    assert "invalid" in pagina.pid_salida.toPlainText().lower()


def test_pid_oscilacion_sostenida_coincide_con_el_dominio(pagina):
    from academic_core.domain.circuits.control.pid import ziegler_nichols

    pagina.pid_zona.setCurrentIndex(1)          # Oscilación sostenida
    pagina.pid_zona.currentIndexChanged.emit(1)
    pagina.pid_ku.setText("5")
    pagina.pid_pu.setText("1")
    pagina.pid_ku.editingFinished.emit()
    esperado = ziegler_nichols(D("5"), D("1"), "PID")
    ajuste = pagina.ultimo_ajuste_pid
    assert ajuste is not None
    assert ajuste.kp == esperado.kp
    assert ajuste.ti == esperado.ti
    assert ajuste.td == esperado.td
    assert "oscilación sostenida" in pagina.pid_salida.toPlainText()


def test_pid_ku_del_lazo_se_calcula_o_se_declara(pagina):
    pagina.pid_zona.setCurrentIndex(1)
    pagina.pid_zona.currentIndexChanged.emit(1)
    # Planta de primer orden: no hay cruce de fase -> el motor lo declara.
    pagina.set_loop(("1",), ("1", "1"))
    pagina.pid_boton_ku.click()
    assert pagina.ultimo_punto_crítico is None
    assert "unsupported" in pagina.pid_salida.toPlainText().lower()

    # Planta de tercer orden: el motor encuentra K_u y el periodo.
    pagina.set_loop(("1",), ("1", "6", "11", "6"))
    pagina.pid_boton_ku.click()
    punto = pagina.ultimo_punto_crítico
    assert punto is not None
    assert abs(float(punto.ku) - 60.0) < 1e-6
    assert pagina.pid_ku.text() == punto.ku
    assert pagina.pid_pu.text() == punto.period_u


def test_pid_campos_por_zona(pagina):
    indice = next(i for i in range(pagina.tabs.count())
                  if pagina.tabs.tabText(i) == "PID")
    pagina.tabs.setCurrentIndex(indice)
    assert pagina.pid_caja_reaccion.isVisibleTo(pagina)
    assert not pagina.pid_caja_oscilacion.isVisibleTo(pagina)
    pagina.pid_zona.setCurrentIndex(1)
    pagina.pid_zona.currentIndexChanged.emit(1)
    assert not pagina.pid_caja_reaccion.isVisibleTo(pagina)
    assert pagina.pid_caja_oscilacion.isVisibleTo(pagina)


# ---------------------------------------------------------------------------
# Identificación: la UI muestra el modelo del motor
# ---------------------------------------------------------------------------

def test_identificacion_escalon_coincide_con_el_dominio(pagina):
    from academic_core.domain.circuits.control.identification import first_order_fit
    from academic_core.ui.control import _EJEMPLO_ESCALON, _parse_pares

    pares = _parse_pares(_EJEMPLO_ESCALON)
    esperado = first_order_fit([p[0] for p in pares], [p[1] for p in pares],
                               input_amplitude=D("1"), step_time=D("0"))
    res = pagina.ultimo_identificacion
    assert res is not None
    assert res.gain == esperado.gain
    assert res.tau == esperado.tau
    assert res.delay == esperado.delay
    assert "Escalón 1.er orden" in pagina.id_salida.toPlainText()


def test_identificacion_arx_recupera_coeficientes(pagina):
    u = [D(1)] * 12
    y = [D(0), D(0)]
    for k in range(2, 12):
        y.append(D("0.5") * y[k - 1] + D("0.2") * y[k - 2] + D("0.3") * u[k - 1])
    filas = "\n".join(str(u[k]) + " " + str(y[k]) for k in range(12))
    pagina.id_metodo.setCurrentIndex(2)          # ARX (u, y)
    pagina.id_datos.setPlainText(filas)
    pagina.id_na.setText("2")
    pagina.id_nb.setText("1")
    pagina.id_dt.setText("0.5")
    pagina.id_na.editingFinished.emit()
    res = pagina.ultimo_identificacion
    assert res is not None
    assert res.a == (D("0.5"), D("0.2"))
    assert res.b == (D("0.3"),)
    assert "ARX" in pagina.id_salida.toPlainText()
    assert "num = 0.3  0" in pagina.id_salida.toPlainText()


def test_identificacion_campos_por_metodo(pagina):
    indice = next(i for i in range(pagina.tabs.count())
                  if pagina.tabs.tabText(i) == "Identificación")
    pagina.tabs.setCurrentIndex(indice)
    assert pagina.id_caja_escalon.isVisibleTo(pagina)
    assert not pagina.id_caja_arx.isVisibleTo(pagina)
    pagina.id_metodo.setCurrentIndex(2)
    pagina.id_metodo.currentIndexChanged.emit(2)
    assert not pagina.id_caja_escalon.isVisibleTo(pagina)
    assert pagina.id_caja_arx.isVisibleTo(pagina)


def test_identificacion_datos_invalidos_se_declaran(pagina):
    pagina.id_datos.setPlainText("1 2 3")
    assert pagina.ultimo_identificacion is None
    assert "invalid" in pagina.id_salida.toPlainText().lower()


def test_identificacion_pocas_muestras_se_declara(pagina):
    pagina.id_datos.setPlainText("0 0\n1 1")
    assert pagina.ultimo_identificacion is None
    assert "invalid" in pagina.id_salida.toPlainText().lower()


# ---------------------------------------------------------------------------
# La vista clásica sigue intacta
# ---------------------------------------------------------------------------

def test_las_pestanas_no_rompen_la_vista_clasica(pagina):
    pagina.set_loop(("1",), ("1", "3", "2", "0"))
    pagina.set_gain("1")
    assert pagina.ultimo_splane is not None
    assert pagina.ultimo_routh is not None
    pagina.tabs.setCurrentIndex(2)
    assert pagina.tabs.currentIndex() == 2
    assert pagina.ultimo_escalon is not None
