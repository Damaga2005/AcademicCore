# SPDX-License-Identifier: MIT
"""CI-16 E10: importar y exportar en la página «Circuitos» sin congelar la ventana.

Antes, importar SPICE, KiCad, LTspice, Falstad o un `.lib` de fabricante, y exportar un
circuito, un proyecto o un Touchstone (que calcula los parámetros S), o leer un Touchstone o un
`.raw`, corrían enteros en el hilo de la interfaz. Ahora la parte que **no escribe** (traducir el
fichero, generar lo que se exporta, leer los datos) corre con `calculo_en_hilo.calcula` (plazo de
60 s y «Cancelar»), y la escritura (el circuito nuevo en la base, el fichero en disco) se queda en
el hilo de la interfaz: cortar la traducción no deja el proyecto a medias.

Se comprueba, con los ficheros de ejemplo de las pruebas de cada importador:
* que la traducción corre fuera del hilo principal y el guardado en él, y que el circuito queda;
* que cancelar la traducción no guarda nada y lo dice;
* que las exportaciones y las lecturas de datos corren fuera del hilo principal y el fichero
  se escribe;
* que `importar_*` del servicio sigue haciendo lo mismo (traducir y guardar, desambiguando el
  nombre).

* que «Importar circuito (circuits/1)», «Importar proyecto» e «Importar componentes» leen y
  validan en otro hilo (`analiza_circuits1`, `lee_proyecto`, `analiza_componentes`) y escriben
  en el de la interfaz, y que cancelar la lectura de un proyecto no crea nada.

Qué **no** cubre: la clasificación automática al elegir un circuito (`analyze_circuit`) sigue en
el hilo de la interfaz; su parte lenta se aceleró (`test_circuits_ci16_reducible_rapido.py`).
"""

from __future__ import annotations

import os
import threading

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QTimer
from test_circuits_ci4_lib_asistente import _LIB
from test_circuits_ci7_ola46_kicad import _divisor as _kicad
from test_circuits_ci7_ola48_ltspice import _divisor as _ltspice
from test_circuits_ci7_ola49_falstad import DIVISOR as _FALSTAD

from academic_core.domain.circuits.circuits.sim_control import SimulacionCancelada

SPICE = "divisor\nV1 in 0 10\nR1 in out 1k\nR2 out 0 1k\n.end\n"


@pytest.fixture()
def pagina(qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "db"))
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui import circuits, circuits_archivos, errors
    from academic_core.ui.circuits import EngineeringPanel
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    core.engineering.create_project("P")
    p = EngineeringPanel(core)
    qtbot.addWidget(p)
    p.refresh_projects()
    p.projects.setCurrentRow(0)
    p.errores, p.mensajes = [], []
    for mod in (circuits, circuits_archivos, errors):
        monkeypatch.setattr(mod, "show_ui_error", lambda parent, e, titulo: p.errores.append(e))
    monkeypatch.setattr(circuits, "information", lambda parent, titulo, texto: p.mensajes.append(titulo))
    return p


def _espia(monkeypatch, objeto, nombre, hilos):
    original = getattr(objeto, nombre)

    def envuelto(*a, **k):
        hilos.append((nombre, threading.current_thread() is threading.main_thread()))
        return original(*a, **k)

    monkeypatch.setattr(objeto, nombre, envuelto)


def _importa(pagina, tmp_path, monkeypatch, formato):
    if formato == "spice":
        from academic_core.ui import circuits

        class _Dlg:
            def __init__(self, *_a, **_k):
                pass

            def exec(self):
                return 1

            def datos(self):
                return "divisor", SPICE

        monkeypatch.setattr(circuits, "SpiceImportDialog", _Dlg)
        pagina._importar_spice()
        return
    ruta = tmp_path / {"kicad": "divisor.kicad_sch", "ltspice": "divisor.asc",
                       "falstad": "divisor.txt"}[formato]
    if formato == "ltspice":
        ruta.write_bytes(_ltspice().encode("utf-16-le"))
    else:
        ruta.write_text(_kicad() if formato == "kicad" else _FALSTAD)
    getattr(pagina, f"_importar_{formato}")(str(ruta))


@pytest.mark.parametrize("formato", ["spice", "kicad", "ltspice", "falstad"])
def test_la_traduccion_va_en_otro_hilo_y_el_guardado_aqui(pagina, tmp_path, monkeypatch, formato):
    hilos = []
    _espia(monkeypatch, pagina.eng, "analiza_importacion", hilos)
    _espia(monkeypatch, pagina.eng, "guarda_importado", hilos)
    _importa(pagina, tmp_path, monkeypatch, formato)
    assert pagina.errores == []
    assert hilos == [("analiza_importacion", False), ("guarda_importado", True)], hilos
    assert pagina.eng.repo.circuits_of("P"), "no se guardó el circuito"
    assert pagina.mensajes and pagina.mensajes[-1].endswith("importado")


@pytest.mark.parametrize("formato", ["spice", "kicad", "ltspice", "falstad"])
def test_cancelar_la_traduccion_no_guarda_nada(pagina, tmp_path, monkeypatch, formato):
    from PySide6.QtWidgets import QPushButton

    from academic_core.ui import calculo_en_hilo as H
    original = pagina.eng.analiza_importacion

    def lenta(*a, **k):
        while True:
            sum(range(1000))
        return original(*a, **k)   # pragma: no cover

    monkeypatch.setattr(pagina.eng, "analiza_importacion", lenta)
    QTimer.singleShot(H.APARECE_MS + 200, lambda: H.calcula.ultimo_dialogo.findChild(QPushButton).click())
    _importa(pagina, tmp_path, monkeypatch, formato)
    assert len(pagina.errores) == 1 and isinstance(pagina.errores[0], SimulacionCancelada)
    assert pagina.eng.repo.circuits_of("P") == []


def test_el_lib_de_fabricante_se_traduce_en_otro_hilo(pagina, tmp_path, monkeypatch):
    from academic_core.domain.circuits.circuits import importa_lib as IL
    hilos = []
    _espia(monkeypatch, IL, "importa_lib", hilos)
    _espia(monkeypatch, pagina.eng, "importar_componentes", hilos)
    ruta = tmp_path / "prueba.lib"
    ruta.write_text(_LIB, encoding="utf-8")
    ids = pagina._importar_lib_fabricante(str(ruta), "origen de prueba")
    assert len(ids) == 4 and pagina.errores == []
    assert hilos == [("importa_lib", False), ("importar_componentes", True)], hilos


def test_el_servicio_sigue_traduciendo_y_guardando(pagina):
    eng = pagina.eng
    assert eng.importar_spice("P", SPICE)[0] == "divisor"
    assert eng.importar_spice("P", SPICE)[0] == "divisor (2)"
    assert eng.importar_kicad("P", _kicad(), "k")[0] == "k"
    c = eng.repo.load_circuit("P", "divisor (2)")
    assert {x.ref for x in c.components} == {"V1", "R1", "R2"}
    with pytest.raises(ValueError):
        eng.analiza_importacion("pdf", b"")


# -- menú «Archivo» ------------------------------------------------------------------------------
@pytest.fixture()
def menu(pagina):
    pagina.eng.importar_spice("P", "red\nR1 in out 50\nR2 out 0 50\n.end\n")   # sin fuentes: S
    pagina._select_project()
    pagina.circuits.setCurrentRow(0)
    assert pagina.circuit_name == "red"
    return pagina.archivos


def _espia_hilo_de_calcula(monkeypatch, hilos):
    """Cada función que el menú manda a `calcula`, con el hilo en que corre."""
    from academic_core.ui import calculo_en_hilo as H
    original = H.calcula

    def calcula(padre, titulo, fn, *a, **k):
        def envuelta(*a2, **k2):
            hilos.append((titulo, threading.current_thread() is threading.main_thread()))
            return fn(*a2, **k2)
        return original(padre, titulo, envuelta, *a, **k)

    monkeypatch.setattr(H, "calcula", calcula)


def test_las_exportaciones_se_generan_en_otro_hilo(menu, tmp_path, monkeypatch):
    hilos = []
    _espia_hilo_de_calcula(monkeypatch, hilos)
    assert menu.exportar_circuito(tmp_path / "c.circuits").exists()
    assert menu.exportar_proyecto(tmp_path / "p.circuits-project").exists()
    datos = {"p1a": "in", "p1b": "0", "p2a": "out", "p2b": "0", "f_inicio": "1 kHz",
             "ppd": 10, "n": 3, "z0": "50 ohm"}
    s2p = menu.exportar_touchstone(tmp_path / "d.s2p", datos)
    assert s2p.exists()
    assert hilos == [("Exportar circuito", False), ("Exportar proyecto", False),
                     ("Exportar Touchstone", False)], hilos
    red, vista = menu.importar_touchstone(s2p)
    assert red.puertos == 2 and vista is not None
    assert hilos[-1] == ("Importar Touchstone", False)


def test_un_raw_se_lee_en_otro_hilo(menu, tmp_path, monkeypatch):
    hilos = []
    _espia_hilo_de_calcula(monkeypatch, hilos)
    raw = tmp_path / "r.raw"
    raw.write_text("Title: t\nDate: hoy\nPlotname: Operating Point\nFlags: real\n"
                   "No. Variables: 2\nNo. Points: 1\nVariables:\n\t0\tv(in)\tvoltage\n"
                   "\t1\tv(out)\tvoltage\nValues:\n 0\t10\n\t5\n")
    graficos = menu.importar_raw(raw)
    assert graficos and hilos == [("Importar .raw", False)]


def test_importar_circuito_lee_en_otro_hilo_y_guarda_aqui(menu, tmp_path, monkeypatch):
    ruta = menu.exportar_circuito(tmp_path / "c.circuits")
    hilos = []
    _espia(monkeypatch, menu.eng, "analiza_circuits1", hilos)
    _espia(monkeypatch, menu.eng, "guarda_circuits1", hilos)
    assert menu.importar_circuito(ruta) == "red (2)"
    assert hilos == [("analiza_circuits1", False), ("guarda_circuits1", True)], hilos


def test_importar_proyecto_lee_en_otro_hilo_y_escribe_aqui(menu, tmp_path, monkeypatch):
    ruta = menu.exportar_proyecto(tmp_path / "p.circuits-project")
    hilos = []
    _espia(monkeypatch, menu.eng, "lee_proyecto", hilos)
    _espia(monkeypatch, menu.eng, "guarda_proyecto", hilos)
    r = menu.importar_proyecto(ruta, "Copia")
    assert r["proyecto"] == "Copia" and r["circuitos"] == 1
    assert hilos == [("lee_proyecto", False), ("guarda_proyecto", True)], hilos


def test_cancelar_la_lectura_del_proyecto_no_crea_nada(menu, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QPushButton

    from academic_core.ui import calculo_en_hilo as H
    ruta = menu.exportar_proyecto(tmp_path / "p.circuits-project")

    def lenta(*_a, **_k):
        while True:
            sum(range(1000))

    monkeypatch.setattr(menu.eng, "lee_proyecto", lenta)
    QTimer.singleShot(H.APARECE_MS + 200, lambda: H.calcula.ultimo_dialogo.findChild(QPushButton).click())
    assert menu._protegido("Importar proyecto", lambda: menu.importar_proyecto(ruta, "Copia")) is None
    assert len(menu.panel.errores) == 1 and isinstance(menu.panel.errores[0], SimulacionCancelada)
    assert menu.eng.repo.get_project("Copia") is None


def test_importar_componentes_lee_en_otro_hilo_y_guarda_aqui(pagina, monkeypatch):
    from academic_core.ui import circuits
    texto = pagina.eng.exportar_componentes("P")
    hilos = []
    _espia(monkeypatch, pagina.eng, "analiza_componentes", hilos)
    _espia(monkeypatch, pagina.eng, "guarda_componentes", hilos)
    monkeypatch.setattr(circuits, "prompt_form", lambda *a, **k: {"json": texto})
    pagina._importar_componentes()
    assert pagina.errores == []
    assert hilos == [("analiza_componentes", False), ("guarda_componentes", True)], hilos


def test_el_servicio_importa_circuits1_proyecto_y_componentes_como_antes(menu, tmp_path):
    eng = menu.eng
    texto = eng.exportar_circuits1("P", "red")
    assert eng.importar_circuits1("P", texto)[0] == "red (2)"
    with pytest.raises(ValueError):
        eng.importar_circuits1("no existe", texto)
    proyecto = eng.exportar_proyecto("P")
    assert eng.importar_proyecto(proyecto, "Otro")["circuitos"] == 2
    with pytest.raises(ValueError):
        eng.importar_proyecto(proyecto, "Otro")          # nunca pisa uno que existe
    assert eng.importar_componentes("P", eng.exportar_componentes("P")) == []
