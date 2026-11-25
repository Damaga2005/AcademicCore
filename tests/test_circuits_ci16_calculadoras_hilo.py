# SPDX-License-Identifier: MIT
"""CI-16 E10: los diálogos de calculadoras de la página «Circuitos» calculan fuera del hilo.

Antes, cada diálogo de calculadora (Conmutación, Heterounión, LED, Láser, Realimentación,
Estabilidad, Compensación, Filtros, Osciladores, CI-9, Ruido del circuito, Fotodetector, Célula
solar, Conmutación del BJT, Trazador, Etapa, Punto Q, Panel de hipótesis y Carta de Smith) llamaba
al motor **dentro de su constructor**, en el hilo de la interfaz: una operación larga congelaba la
ventana, sin plazo ni «Cancelar», y un error del motor escapaba del slot sin mensaje. Ahora la
página calcula primero con `calculo_en_hilo.calcula` (`EngineeringPanel._calcula_panel`) y el
diálogo solo pinta la vista hecha. También la GUM (calcular, Monte Carlo, tolerancias) y «Probar
la contraria» del panel de hipótesis.

Se comprueba, para cada acción, con el motor real envuelto (no sustituido):
* que **cada** llamada al motor corre fuera del hilo principal;
* que, con los valores por defecto del formulario, el diálogo se abre (no hay error);
* que un error del motor se **muestra** y no escapa del slot (antes: excepción cruda);
* que «Cancelar» y el plazo cortan un motor sin fin en un diálogo real (Filtros);
* que los desplegables de los formularios reciben pares (texto, dato): «Etapa…», «Regla de
  Mason…» y «Curva I-V…» pasaban nombres sueltos, y `prompt_form` rompía con el nodo «0» o leía
  «in» como «n» (defecto corregido).

Qué **no** cubre: la clasificación automática al elegir un circuito (`analyze_circuit`) ni las
importaciones y exportaciones, que siguen en el hilo de la interfaz; el resultado de cada
calculadora (lo prueban sus propias pruebas); el formulario real (se sustituye por los valores
por defecto de cada campo).
"""

from __future__ import annotations

import os
import threading
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QTimer

from academic_core.application import plazo as P
from academic_core.domain.circuits.circuits.sim_control import (
    SimulacionCancelada,
    SimulacionTiempoAgotado,
)

#: acción de la página → métodos del servicio a los que llama
CASOS = {
    "_conmutacion": ("conmutacion",),
    "_heterounion": ("heterounion",),
    "_led": ("led",),
    "_laser": ("laser",),
    "_realimentacion": ("realimentacion",),
    "_estabilidad": ("estabilidad",),
    "_compensacion": ("compensacion",),
    "_filtros": ("filtro",),
    "_osciladores": ("oscilador", "verifica_oscilador"),
    "_ci9": ("calculo_ci9",),
    "_ruido_circuito": ("ruido_de_circuito",),
    "_fotodetector": ("fotodetector",),
    "_celula_solar": ("celula_solar",),
    "_conmutacion_bjt": ("conmutacion_bjt",),
    "_trazador": ("trazador",),
    "_etapa": ("punto_de_trabajo", "etapa"),
    "_punto_de_trabajo": ("punto_de_trabajo",),
    "_panel_hipotesis": ("panel_hipotesis",),
}

def _formulario_por_defecto(parent, title, fields, **_k):
    """Lo que devolvería `prompt_form` aceptado sin tocar nada; falla si un desplegable no
    recibe pares (texto, dato), que es lo que `prompt_form` desempaqueta."""
    out = {}
    for clave, _rotulo, defecto, tipo in fields:
        if tipo == "combo":
            assert defecto, (title, clave)
            for opcion in defecto:
                assert isinstance(opcion, tuple) and len(opcion) == 2, (title, clave, opcion)
            out[clave] = defecto[0][1]
        elif tipo == "int":
            out[clave] = int(defecto or 0)
        else:
            out[clave] = defecto
    return out


@pytest.fixture()
def pagina(qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "db"))
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui import circuits, dialogs, errors
    from academic_core.ui.circuits import EngineeringPanel
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    p = EngineeringPanel(core)
    qtbot.addWidget(p)
    eng = core.engineering
    eng.create_project("Demo")
    eng.save_circuit("Demo", eng.new_circuit("Diodo"))
    for t, ref, val, nets in (("V", "V1", "5 V", ["in", "0"]), ("R", "R1", "1 kohm", ["in", "out"]),
                              ("D", "D1", "", ["out", "0"]), ("R", "R2", "2 kohm", ["out", "0"])):
        eng.add_component("Demo", "Diodo", t, ref, val, dict(zip(eng.component_pins(t), nets)))
    p.refresh_projects()
    p.projects.setCurrentRow(0)
    p.circuits.setCurrentRow(0)
    p.abiertos, p.errores = [], []
    monkeypatch.setattr(dialogs.DialogFrame, "exec", lambda self: p.abiertos.append(self) or 0)
    monkeypatch.setattr(dialogs, "prompt_form", _formulario_por_defecto)
    monkeypatch.setattr(circuits, "prompt_form", _formulario_por_defecto)
    for mod in (circuits, errors):
        monkeypatch.setattr(mod, "show_ui_error", lambda parent, e, titulo: p.errores.append(e))
    return p


def _espia(monkeypatch, objeto, nombre, hilos, sustituto=None):
    original = sustituto or getattr(objeto, nombre)

    def envuelto(*a, **k):
        hilos.append((nombre, threading.current_thread() is threading.main_thread()))
        return original(*a, **k)

    monkeypatch.setattr(objeto, nombre, envuelto)


@pytest.mark.parametrize("accion", sorted(CASOS))
def test_el_motor_corre_fuera_del_hilo_de_la_interfaz(pagina, monkeypatch, accion):
    hilos = []
    for nombre in CASOS[accion]:
        _espia(monkeypatch, pagina.eng, nombre, hilos)
    getattr(pagina, accion)()
    assert {n for n, _ in hilos} == set(CASOS[accion]), hilos
    assert not any(en_principal for _, en_principal in hilos), f"{accion}: en el hilo principal"
    # con los valores por defecto (y un circuito con diodo) las 18 abren su diálogo
    assert pagina.errores == [] and len(pagina.abiertos) == 1, pagina.errores


@pytest.mark.parametrize("accion", sorted(CASOS))
def test_un_error_del_motor_se_muestra_y_no_escapa(pagina, monkeypatch, accion):
    def roto(*_a, **_k):
        raise RuntimeError("fallo del motor")

    for nombre in CASOS[accion]:
        monkeypatch.setattr(pagina.eng, nombre, roto)
    getattr(pagina, accion)()                      # antes: RuntimeError fuera del slot
    assert [str(e) for e in pagina.errores] == ["fallo del motor"]
    assert pagina.abiertos == []


def test_la_carta_de_smith_calcula_fuera_del_hilo(pagina, monkeypatch):
    from academic_core.domain.circuits.circuits import smith as smith_circuito
    from academic_core.domain.circuits.rf import smith as smith_rf
    hilos = []
    _espia(monkeypatch, smith_rf, "z_to_gamma_full", hilos)
    _espia(monkeypatch, smith_circuito, "trayectoria_smith", hilos)
    formulario = {"zl": "100 + j50 ohm", "z0": "50 ohm", "beta_l": "45", "carta": "z"}
    from academic_core.ui import dialogs
    monkeypatch.setattr(dialogs, "prompt_form", lambda *a, **k: formulario)
    pagina._carta_smith()
    assert [n for n, _ in hilos] == ["z_to_gamma_full", "trayectoria_smith"]
    assert not any(en_principal for _, en_principal in hilos)
    assert len(pagina.abiertos) == 1 and pagina.errores == []
    d = pagina.abiertos[0]
    assert d.grafica.trayectoria, "la trayectoria de la línea no llega a la carta"


def test_la_carta_de_smith_muestra_el_error_del_motor(pagina, monkeypatch):
    from academic_core.domain.circuits.rf import smith as smith_rf
    from academic_core.ui import dialogs

    def roto(*_a, **_k):
        raise ValueError("carga imposible")

    monkeypatch.setattr(smith_rf, "z_to_gamma_full", roto)
    monkeypatch.setattr(dialogs, "prompt_form", lambda *a, **k: {
        "zl": "1 ohm", "z0": "50 ohm", "beta_l": "0", "carta": "z"})
    pagina._carta_smith()
    assert [str(e) for e in pagina.errores] == ["carga imposible"] and pagina.abiertos == []


@pytest.mark.parametrize("accion, motor", [("_etapa", "etapa"), ("_mason", "mason"),
                                           ("_curva_i_v", "caracteristica_i_v")])
def test_los_desplegables_de_nodos_dan_el_nodo_elegido(pagina, monkeypatch, accion, motor):
    """`_formulario_por_defecto` exige pares; el primer nodo (orden alfabético) es «0»."""
    llamadas = []
    monkeypatch.setattr(pagina.eng, motor, lambda *a, **k: llamadas.append(a) or (_ for _ in ()).throw(
        RuntimeError("basta")))
    getattr(pagina, accion)()
    assert llamadas, f"{accion}: no llegó al motor"
    assert "0" in llamadas[0] or "V1" in llamadas[0], llamadas[0]


def test_el_formulario_real_rompia_con_nombres_sueltos(qtbot):
    """El defecto que corrige `_opciones`: con `prompt_form` real, nombres sueltos no valen."""
    from PySide6.QtWidgets import QApplication

    from academic_core.ui.circuits import _opciones
    from academic_core.ui.dialogs import prompt_form

    def acepta():
        for w in QApplication.topLevelWidgets():
            if w.isVisible() and hasattr(w, "accept"):
                w.accept()

    with pytest.raises(ValueError):
        prompt_form(None, "Etapa", [("entrada", "Nodo", ["0", "in", "out"], "combo")])
    QTimer.singleShot(200, acepta)
    datos = prompt_form(None, "Etapa", [("entrada", "Nodo", _opciones(["in", "out"]), "combo")])
    assert datos == {"entrada": "in"}


def _sin_fin(*_a, **_k):
    while True:
        try:
            while True:
                sum(range(1000))
        except Exception:  # noqa: BLE001, S112 — como un motor que se traga los fallos y sigue
            continue


def test_cancelar_detiene_un_filtro_sin_fin(pagina, monkeypatch):
    from PySide6.QtWidgets import QPushButton

    from academic_core.ui import calculo_en_hilo as H
    monkeypatch.setattr(pagina.eng, "filtro", _sin_fin)
    QTimer.singleShot(H.APARECE_MS + 200, lambda: H.calcula.ultimo_dialogo.findChild(QPushButton).click())
    t0 = time.monotonic()
    pagina._filtros()
    assert time.monotonic() - t0 < 5.0
    assert len(pagina.errores) == 1 and isinstance(pagina.errores[0], SimulacionCancelada)
    assert pagina.abiertos == []


def test_el_plazo_detiene_un_oscilador_sin_fin(pagina, monkeypatch):
    monkeypatch.setattr(pagina.eng, "oscilador", _sin_fin)
    monkeypatch.setattr(P, "MAX_OPERACION_S", 0.3)
    pagina._osciladores()
    assert len(pagina.errores) == 1 and isinstance(pagina.errores[0], SimulacionTiempoAgotado)
    assert pagina.abiertos == []


# -- GUM y «Probar la contraria» ----------------------------------------------------------------
def test_la_gum_calcula_fuera_del_hilo(qtbot, monkeypatch):
    from academic_core.ui import metrology as M
    hilos = []
    for nombre in ("evaluate_gum", "simular_gum", "analizar_tolerancias"):
        _espia(monkeypatch, M, nombre, hilos)
    dlg = M.MetrologyDialog()
    qtbot.addWidget(dlg)
    dlg.edit_magnitud.setText("R")
    dlg.edit_ecuacion.setText("V/I")
    dlg.edit_unidad.setText("ohm")
    dlg.anadir_entrada("V", "10", "0.05", "B", "rectangular", "", "V")
    dlg.anadir_entrada("I", "0.020", "0.0002", "B", "rectangular", "", "A")
    dlg.calcular()
    assert dlg.ultimo_resultado is not None, dlg.estado
    dlg.caja_muestras.setValue(dlg.caja_muestras.minimum())
    dlg.simular()
    assert dlg.ultimo_montecarlo is not None, dlg.estado
    dlg.calcular_tolerancias()
    assert [n for n, _ in hilos][:2] == ["evaluate_gum", "simular_gum"]
    assert not any(en_principal for _, en_principal in hilos), hilos


def test_la_gum_muestra_el_plazo(qtbot, monkeypatch):
    from academic_core.ui import metrology as M
    monkeypatch.setattr(M, "evaluate_gum", _sin_fin)
    monkeypatch.setattr(P, "MAX_OPERACION_S", 0.3)
    dlg = M.MetrologyDialog()
    qtbot.addWidget(dlg)
    dlg.edit_ecuacion.setText("V")
    dlg.anadir_entrada("V", "10", "0.05", "B", "rectangular", "", "V")
    dlg.calcular()
    assert dlg.ultimo_resultado is None and "0.3" in dlg.estado, dlg.estado


def test_probar_la_contraria_calcula_fuera_del_hilo(pagina, monkeypatch):
    hilos = []
    _espia(monkeypatch, pagina.eng, "prueba_hipotesis", hilos)
    pagina._panel_hipotesis()
    panel = pagina.abiertos[0].panel
    assert panel.btn_probar.isEnabled(), "el circuito con diodo debería tener una hipótesis que probar"
    panel._probar_alterno()
    assert hilos and not any(en_principal for _, en_principal in hilos), hilos
