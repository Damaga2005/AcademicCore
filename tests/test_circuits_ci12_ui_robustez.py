"""CI-12.2: robustez de la vista Control (lo que el dominio no cubre).

El motor declara los casos no soportados, pero la **interfaz** tiene su propio
comportamiento: no debe caerse nunca, debe declarar en vez de inventar, y sus
reglas de visibilidad (qué campos se ven según el método) son suyas.

Este fichero cubre esa capa: un barrido de entradas inválidas en todas las
pestañas (nada debe lanzar), la estructura de las pestañas y las reglas de
visibilidad.
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from academic_core.ui.control import ControlPage

RUIDO = ("oops", "", "-", "1/0", "NaN", "1 2 3", "0", "1e", "--")


@pytest.fixture()
def pagina(qtbot):
    page = ControlPage()
    qtbot.addWidget(page)
    return page


# --------------------------------------------------------------------------
# Estructura
# --------------------------------------------------------------------------

def test_las_pestanas_estan(pagina):
    nombres = [pagina.tabs.tabText(i) for i in range(pagina.tabs.count())]
    assert nombres == ["Lugar de las raíces", "Compensación", "Estado",
                       "Discretización", "PID", "Identificación",
                       "Polos y ceros (arrastrar)"]   # séptima: CI-7 ola 39


def test_los_canales_principales_tienen_nombre_accesible(pagina):
    for objeto in (pagina.lienzo_s, pagina.lienzo_escalon, pagina.lienzo_bode,
                   pagina.lienzo_nyquist, pagina.lienzo_z, pagina.lienzo_escalon_d,
                   pagina.lienzo_fases, pagina.lienzo_comp, pagina.disc_salida,
                   pagina.pid_salida, pagina.id_salida, pagina.est_salida,
                   pagina.comp_salida, pagina.panel_pasos):
        assert objeto.accessibleName()


# --------------------------------------------------------------------------
# Barrido de entradas inválidas: la UI declara, nunca se cae
# --------------------------------------------------------------------------

def _discretizacion(pagina, valor):
    pagina.disc_t.setText(valor)
    pagina.disc_t.editingFinished.emit()


def test_la_discretizacion_no_se_cae_con_entradas_invalidas(pagina):
    pagina.set_loop(("1",), ("1", "3", "2"))
    for valor in RUIDO:
        _discretizacion(pagina, valor)
        assert pagina.ultimo_discreto is None
        assert pagina.disc_salida.toPlainText() != ""


def test_la_compensacion_no_se_cae_con_entradas_invalidas(pagina):
    for valor in RUIDO:
        pagina.comp_phi.setText(valor)
        pagina.comp_phi.editingFinished.emit()
        pagina.comp_beta.setText(valor)
        pagina.comp_beta.editingFinished.emit()
        pagina.comp_wm.setText(valor)
        pagina.comp_wm.editingFinished.emit()
        assert pagina.ultimo_compensador is None
        assert pagina.comp_salida.toPlainText() != ""


def test_el_pid_no_se_cae_con_entradas_invalidas(pagina):
    for valor in RUIDO:
        pagina.pid_k.setText(valor)
        pagina.pid_k.editingFinished.emit()
        pagina.pid_tau.setText(valor)
        pagina.pid_tau.editingFinished.emit()
        pagina.pid_umax.setText(valor)
        pagina.pid_umax.editingFinished.emit()
        assert pagina.pid_salida.toPlainText() != ""


def test_la_identificacion_no_se_cae_con_entradas_invalidas(pagina):
    for valor in RUIDO:
        pagina.id_datos.setPlainText(valor)
        pagina.id_datos.textChanged.emit()
        assert pagina.id_salida.toPlainText() != ""


def test_el_estado_no_se_cae_con_entradas_invalidas(pagina):
    for indice in range(pagina.est_metodo.count()):
        pagina.est_metodo.setCurrentIndex(indice)
        pagina.est_metodo.currentIndexChanged.emit(indice)
        for valor in RUIDO:
            pagina.est_a.setPlainText(valor)
            pagina.est_b.setPlainText(valor)
            pagina.est_c.setPlainText(valor)
            pagina.est_polos.setText(valor)
            pagina.est_polos.editingFinished.emit()
            assert pagina.est_salida.toPlainText() != ""


def test_la_linealizacion_no_se_cae_con_expresiones_invalidas(pagina):
    pagina.est_metodo.setCurrentIndex(7)               # Linealización
    pagina.est_metodo.currentIndexChanged.emit(7)
    pagina.nl_tipo.setCurrentIndex(1)                  # Expresión exacta
    pagina.nl_tipo.currentIndexChanged.emit(1)
    for valor in ("", "sen(", "1 +", "((", "x^^2", "sen(x)"):
        pagina._campos_nl["E"][1].setText(valor)
        pagina._actualizar_estado()
        assert pagina.est_salida.toPlainText() != ""


# --------------------------------------------------------------------------
# Reglas de visibilidad (propias de la UI)
# --------------------------------------------------------------------------

def _pestana(pagina, nombre: str) -> int:
    """Activa la pestaña indicada y devuelve su índice."""
    indice = next(i for i in range(pagina.tabs.count())
                  if pagina.tabs.tabText(i) == nombre)
    pagina.tabs.setCurrentIndex(indice)
    return indice


def test_los_campos_de_la_linealizacion_cambian_con_el_tipo(pagina):
    _pestana(pagina, "Estado")
    pagina.est_metodo.setCurrentIndex(7)
    pagina.est_metodo.currentIndexChanged.emit(7)
    # «Racional»: N y D visibles; «Expresión exacta»: E visible.
    assert pagina._campos_nl["N"][1].isVisibleTo(pagina)
    assert not pagina._campos_nl["E"][1].isVisibleTo(pagina)
    pagina.nl_tipo.setCurrentIndex(1)
    pagina.nl_tipo.currentIndexChanged.emit(1)
    assert not pagina._campos_nl["N"][1].isVisibleTo(pagina)
    assert pagina._campos_nl["E"][1].isVisibleTo(pagina)


def test_los_campos_del_estado_cambian_con_el_metodo(pagina):
    _pestana(pagina, "Estado")
    pagina.est_metodo.setCurrentIndex(0)               # Colocar polos: A y B
    pagina.est_metodo.currentIndexChanged.emit(0)
    assert pagina.est_a.isVisibleTo(pagina)
    assert pagina.est_b.isVisibleTo(pagina)
    assert not pagina.est_c.isVisibleTo(pagina)
    pagina.est_metodo.setCurrentIndex(3)               # Lyapunov: A y Q
    pagina.est_metodo.currentIndexChanged.emit(3)
    assert pagina.est_a.isVisibleTo(pagina)
    assert pagina.est_q.isVisibleTo(pagina)
    assert not pagina.est_b.isVisibleTo(pagina)


def test_el_plano_de_fases_solo_aparece_en_la_clasificacion(pagina):
    _pestana(pagina, "Estado")
    pagina.est_metodo.setCurrentIndex(4)               # Clasificación
    pagina.est_metodo.currentIndexChanged.emit(4)
    assert pagina.lienzo_fases.isVisibleTo(pagina)
    pagina.est_metodo.setCurrentIndex(0)
    pagina.est_metodo.currentIndexChanged.emit(0)
    assert not pagina.lienzo_fases.isVisibleTo(pagina)


# --------------------------------------------------------------------------
# La UI no recalcula: si el dominio declara, la UI lo dice
# --------------------------------------------------------------------------

def test_la_ui_no_inventa_un_resultado_que_el_dominio_declara(pagina):
    # Un lazo no controlable: el motor declara SINGULAR y la UI lo muestra.
    pagina.est_metodo.setCurrentIndex(0)
    pagina.est_metodo.currentIndexChanged.emit(0)
    pagina.est_a.setPlainText("0 0\n0 0")
    pagina.est_b.setPlainText("1\n0")
    pagina.est_c.setPlainText("1 0")
    pagina.est_polos.setText("-1 -2")
    pagina.est_polos.editingFinished.emit()
    assert pagina.ultimo_ganancia is None
    assert "singular" in pagina.est_salida.toPlainText().lower()
