# SPDX-License-Identifier: MIT
"""CI-16 G2 (§17.9): el tutorial interactivo de la página «Circuitos».

Qué comprueba:
- se abre desde «Tutorial» (menú «…» de la cabecera), no es modal y empieza en el paso 1;
- cada paso se da por hecho **solo** cuando la página está en ese estado: crear el proyecto y el
  circuito, una resistencia, una fuente con un terminal a tierra y otro en un nodo de la
  resistencia, el punto de trabajo **resuelto de verdad** (`_contrastar_ngspice`, el motor
  corre) y otra vista; un paso no hecho no avanza (contraejemplos: una fuente sin tierra, un
  cálculo anterior al tutorial, la vista «Esquema»);
- «Saltar paso» avanza y se cuenta aparte en el resumen; «Cerrar tutorial» lo oculta;
- «Mostrar dónde» lleva el foco del teclado a un control **visible** del paso;
- el nombre y la descripción accesibles del panel dicen el paso.

Qué **no** demuestra: que el tutorial enseñe bien (eso lo dice quien lo use); otras rutas para
hacer cada paso (importar un netlist, la paleta «/»): solo se miran los estados que comprueba.
"""

from __future__ import annotations

import os

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture()
def pagina(qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "db"))
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.circuits import EngineeringPanel
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    p = EngineeringPanel(core)
    qtbot.addWidget(p)
    p.resize(1300, 850)
    p.show()
    qtbot.waitExposed(p)
    return p


def _abre(pagina):
    acciones = [a for a in pagina.page_header.overflow_menu.actions() if a.text() == "Tutorial"]
    assert len(acciones) == 1, "«Tutorial» no está en el menú «…» de la cabecera"
    acciones[0].trigger()
    return pagina.tutorial


def _componente(pagina, tipo, ref, valor, redes):
    eng = pagina.eng
    eng.add_component(pagina.project, pagina.circuit_name, tipo, ref, valor,
                      dict(zip(eng.component_pins(tipo), redes)))
    pagina._refresh_detail()


def _proyecto_y_circuito(pagina):
    pagina.eng.create_project("Tuto")
    pagina.refresh_projects()
    pagina.projects.setCurrentRow(0)
    pagina.eng.save_circuit("Tuto", pagina.eng.new_circuit("divisor"))
    pagina._select_project()
    pagina.circuits.setCurrentRow(0)


def test_el_recorrido_entero(pagina, qtbot, monkeypatch):
    from academic_core.ui import oracle
    t = _abre(pagina)
    assert t.isVisible() and t.indice == 0 and t.titulo.text().startswith("Paso 1 de 6")
    assert not pagina.isHidden() and pagina.btn_new_ckt.isVisible()   # no es modal

    pagina.eng.create_project("Tuto")
    pagina.refresh_projects()
    t.comprueba()
    assert t.paso.id == "proyecto"                     # existe, pero no está elegido
    pagina.projects.setCurrentRow(0)
    t.comprueba()
    assert t.paso.id == "circuito"
    pagina.eng.save_circuit("Tuto", pagina.eng.new_circuit("divisor"))
    pagina._select_project()
    pagina.circuits.setCurrentRow(0)
    t.comprueba()
    assert t.paso.id == "resistencia"

    _componente(pagina, "R", "R1", "1 kohm", ["in", "out"])
    t.comprueba()
    assert t.paso.id == "fuente"
    _componente(pagina, "V", "V1", "10 V", ["in", "x"])     # sin tierra: no vale
    t.comprueba()
    assert t.paso.id == "fuente"
    _componente(pagina, "R", "R2", "1 kohm", ["out", "0"])
    _componente(pagina, "V", "V2", "10 V", ["in", "0"])     # ahora sí
    t.comprueba()
    assert t.paso.id == "simular"

    vistos = []
    monkeypatch.setattr(oracle.OracleDialog, "exec", lambda self: vistos.append(self.text.toPlainText()))
    pagina._contrastar_ngspice()                            # el motor resuelve de verdad
    assert vistos and "V(out)" in vistos[0]
    t.comprueba()
    assert t.paso.id == "vista"

    pagina.btn_view_schematic.click()
    t.comprueba()
    assert t.paso.id == "vista"                             # «Esquema» no es cambiar de vista
    pagina.btn_view_netlist.click()
    t.comprueba()
    assert t.terminado and t.titulo.text() == "Tutorial completado"
    assert "6 de 6" in t.texto.text() and "saltado" not in t.texto.text()
    assert not t.btn_saltar.isEnabled()


def test_un_calculo_de_antes_no_cuenta(pagina):
    pagina.calculos_hechos.append("Punto de trabajo")       # hecho antes de abrir el tutorial
    _proyecto_y_circuito(pagina)
    _componente(pagina, "R", "R1", "1 kohm", ["in", "0"])
    _componente(pagina, "V", "V1", "10 V", ["in", "0"])
    t = _abre(pagina)
    assert t.paso.id == "simular"                           # los cuatro primeros, ya hechos
    assert t.hechos == {"proyecto", "circuito", "resistencia", "fuente"}
    pagina.calculos_hechos.append("Laplace")                # otro cálculo no es el paso
    t.comprueba()
    assert t.paso.id == "simular"


def test_saltar_y_cerrar(pagina, qtbot):
    t = _abre(pagina)
    for _ in range(6):
        t.btn_saltar.click()
    assert t.terminado and "has saltado 6" in t.texto.text() and "0 de 6" in t.texto.text()
    t.btn_cerrar.click()
    assert t.isHidden()
    _abre(pagina)                                           # se puede volver a empezar
    assert t.isVisible() and t.indice == 0 and t.saltados == set()


@pytest.mark.parametrize("indice", range(6))
def test_mostrar_donde_lleva_el_foco_a_un_control_visible(pagina, qtbot, indice):
    _proyecto_y_circuito(pagina)                            # así los botones están activos
    t = _abre(pagina)
    t.indice = indice
    t._pinta()
    pagina.window().activateWindow()
    t.btn_donde.click()
    qtbot.waitUntil(lambda: pagina.focusWidget() is not None and pagina.focusWidget().hasFocus(),
                    timeout=2000)
    foco = pagina.focusWidget()
    assert foco.isVisible() and foco is not t.btn_donde
    objetivo = getattr(pagina, t.paso.objetivo)
    assert foco is objetivo or foco.property("button") is objetivo


def test_lo_que_lee_un_lector_de_pantalla(pagina):
    from PySide6.QtGui import QAccessible
    t = _abre(pagina)
    i = QAccessible.queryAccessibleInterface(t)
    assert i.text(QAccessible.Text.Name) == "Tutorial: Paso 1 de 6: Elige o crea un proyecto"
    assert "Nuevo proyecto" in i.text(QAccessible.Text.Description)
    for b in (t.btn_donde, t.btn_saltar, t.btn_cerrar):
        assert b.text() and b.isVisible()


def test_los_textos_citan_controles_que_existen(pagina):
    """Cada «…» de un paso que nombra un control existe en la página (o es un tipo o un ejemplo)."""
    import re

    from test_circuits_ci16_literales import textos_de

    from academic_core.ui.circuits_tutorial import PASOS
    visibles = set(textos_de(pagina))
    for m in pagina.findChildren(type(pagina.menu_analisis.menu())):
        visibles |= {a.text() for a in m.actions()}
    no_controles = {"divisor", "R · Resistencia", "V · Fuente de tensión"}
    for p in PASOS:
        for nombre in re.findall(r"«([^»]+)»", p.texto):
            if nombre in no_controles:
                continue
            assert nombre in visibles or f"Menú {nombre}" in visibles, (p.id, nombre)
    tipos = [t for t, _n in pagina.eng.component_types()]
    assert "R" in tipos and "V" in tipos
