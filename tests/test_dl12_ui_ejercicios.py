# SPDX-License-Identifier: MIT
"""DL-12: pestaña «Ejercicios y proyectos» (offscreen).

Lo que se comprueba: generar es reproducible y muestra el enunciado; una expresión se
corrige con veredicto, contraejemplo y pistas una a una; la solución de circuito llega al
editor y, corregida desde el editor, es «correcto»; un ejercicio del banco inválido no se
abre; guardar crea versiones con nota y el autoguardado escribe; abrir, restaurar, comparar,
borrar, recuperar, duplicar, renombrar y mover desde la vista; el ejercicio asociado se
reabre con el diseño; la pestaña está en el panel y una corrección cambia la maestría del
alumno local. No se prueban los diálogos de fichero.
"""

from __future__ import annotations

import json
from decimal import Decimal

import pytest
from test_dl12_validacion_oficial import dibujar

from academic_core.application.digital_design import DigitalDesign
from academic_core.domain.digital import conceptos as CO
from academic_core.infrastructure.database import Database
from academic_core.infrastructure.digital_store import DigitalProjectsRepository
from academic_core.ui.digital_ejercicios_view import ALUMNO, DigitalEjerciciosView


@pytest.fixture
def vista(qtbot, tmp_path):
    estado = {"d": dibujar("A*B + C", list("ABC"))}
    ev = []
    v = DigitalEjerciciosView(diseno=lambda: estado["d"],
                              repo=DigitalProjectsRepository(Database(tmp_path / "d.db")),
                              maestria=ev.append)
    qtbot.addWidget(v)
    v.estado_editor, v.evidencias, v.recibidos = estado, ev, []
    v.abrir_en_editor.connect(v.recibidos.append)
    return v


def test_generar_y_corregir_expresion_con_pistas(vista):
    c = vista.generar("reducir_sop", 1, 7)
    assert c == vista.generar("reducir_sop", 1, 7)
    assert vista.enunciado.text() == c["enunciado"] and vista.respuesta.isEnabled()
    r = vista.corregir("A")
    assert r["veredicto"] == "incorrecto" and "Contraejemplo" in vista.resultado.toPlainText()
    assert vista.evidencias[-1].items[0].is_correct is False
    p1 = vista.pista()
    p2 = vista.pista()
    assert p1 == r["pistas"][0] and p2 == r["pistas"][1] and vista.nivel_pista == 2
    r = vista.corregir(c["solucion"]["expresion"])
    assert r["veredicto"] == "correcto"
    # con la pista 2 ya vista, el acierto no cuenta (política de pistas)
    assert vista.evidencias[-1].items[0].is_correct is None


def test_ilegible_no_registra_y_semilla_de_texto(vista):
    vista.semilla.setText("examen")
    vista.plantilla.setCurrentIndex(vista.plantilla.findData("reducir_pos"))
    c = vista.generar()
    assert c["id"] == "gen:reducir_pos:1:examen"
    n = len(vista.evidencias)
    assert vista.corregir("A +")["veredicto"] == "ilegible"
    assert len(vista.evidencias) == n


def test_solucion_de_circuito_al_editor_y_corregida(vista):
    vista.generar("solo_nand", 1, 3)
    assert not vista.respuesta.isEnabled()
    d = vista.ver_solucion()
    assert vista.recibidos == [d] and vista.nivel_pista == 3
    vista.estado_editor["d"] = d
    assert vista.corregir()["veredicto"] == "correcto"
    assert vista.evidencias[-1].items[0].is_correct is None     # solución vista


def test_ejercicio_del_banco(vista):
    assert vista.abrir_ejercicio("{roto") is None and vista.enunciado.text().startswith("✘")
    assert vista.abrir_ejercicio("[1, 2]") is None
    assert vista.abrir_ejercicio(json.dumps({"esquema": "otro"})) is None
    ej = {"esquema": "digital-exercise/1", "id": "banco-1", "enunciado": "Haz A·B + C",
          "variables": ["A", "B", "C"], "salidas": [{"nombre": "F", "expresion": "A*B + C"}],
          "restricciones": {"max_puertas": 2}}
    assert vista.abrir_ejercicio(json.dumps(ej)) == ej
    assert not vista.btn_solucion.isEnabled()
    assert vista.corregir()["veredicto"] == "correcto"
    vista.estado_editor["d"] = dibujar("A*B + C*1", list("ABC"))
    r = vista.corregir()
    assert r["veredicto"] in ("incumple", "ilegible")


def test_proyecto_versiones_y_comparacion(vista):
    assert vista.nuevo_proyecto("P") and vista.proyecto.currentText() == "P"
    assert not vista.nuevo_proyecto("P") and vista.estado.text().startswith("✘")
    assert vista.guardar("d", "primera") == 1
    assert vista.guardar("d", "") is None              # sin cambios
    vista.estado_editor["d"] = dibujar("A + B*C", list("ABC"))
    assert vista.autoguardar() == 2
    assert vista.versiones.count() == 2
    c = vista.comparar(1)
    assert c.funcional == "distintos" and "distintas" in vista.comparacion.toPlainText()
    vista.estado_editor["d"] = dibujar("C + A*B", list("ABC"))
    vista.guardar()
    c = vista.comparar(1)
    assert c.funcional == "equivalentes"
    assert vista.restaurar(2) == 4 and vista.recibidos
    d = vista.abrir_version(1)
    assert isinstance(d, DigitalDesign) and vista.recibidos[-1] is d
    assert vista.abrir("d") is not None


def test_borrar_recuperar_duplicar_renombrar_mover(vista):
    vista.nuevo_proyecto("P")
    vista.nuevo_proyecto("Q")
    vista.refrescar("P")
    vista.guardar("d", "")
    assert vista.duplicar("d2")
    assert vista.renombrar("e") and vista.nombre.text() == "e"
    assert vista.borrar()
    textos = [vista.disenos.item(i).text() for i in range(vista.disenos.count())]
    assert "e (borrado)" in textos
    assert vista.recuperar("e")
    vista.nombre.setText("d2")
    assert vista.mover("Q")
    assert vista.proy.disenos("Q") == ["d2"]
    assert not vista.mover("NO") and vista.estado.text().startswith("✘")


def test_ejercicio_asociado_se_reabre(vista):
    vista.nuevo_proyecto("P")
    c = vista.generar("implementar", 1, 2)
    vista.guardar("sol", "")
    assert vista.asociar()
    vista.generar("reducir_sop", 1, 1)
    vista.abrir("sol")
    assert vista.ejercicio == c


def test_sin_almacen_la_parte_de_proyectos_esta_desactivada(qtbot):
    v = DigitalEjerciciosView(diseno=lambda: None)
    qtbot.addWidget(v)
    assert v.proy is None and v.autoguardar() is None
    assert v.generar("reducir_sop", 1, 1) is not None


def test_la_pestana_esta_en_el_panel_y_mueve_la_maestria(qtbot, tmp_path):
    from test_ux_engineering import _core

    from academic_core.ui.logic_analyzer import LogicAnalyzerPanel
    core = _core(tmp_path)
    p = LogicAnalyzerPanel(core)
    qtbot.addWidget(p)
    titulos = [p.tabs.tabText(i) for i in range(p.tabs.count())]
    assert "Ejercicios y proyectos" in titulos
    v = p.ejercicios
    c = v.generar("reducir_sop", 1, 11)
    v.corregir(c["solucion"]["expresion"])
    m = core.mastery.get_mastery(ALUMNO, CO.concepto_de("reducir_sop"))
    assert m is not None and m.alpha > Decimal(1)
    v.generar("solo_nand", 1, 3)
    v.ver_solucion()
    assert p.tabs.currentWidget() is p.editor
    assert v.corregir()["veredicto"] == "correcto"         # corrige lo que hay en el lienzo
    assert v.nuevo_proyecto("P") and v.guardar("d", "") == 1


def test_ejercicio_secuencial_en_la_pestana(vista):
    c = vista.generar("detector", 1, 2)
    assert c["esquema"] == "digital-seq-exercise/1" and not vista.respuesta.isEnabled()
    d = vista.ver_solucion()
    assert vista.recibidos[-1] is d and "Ecuaciones" in vista.resultado.toPlainText()
    vista.estado_editor["d"] = d
    assert vista.corregir()["veredicto"] == "correcto"
    assert "Biestables" in vista.resultado.toPlainText()
    malo = DigitalDesign.from_json(d.to_json())
    ff = next(k for k, e in malo.elements.items() if e["type"] == "DFF")
    malo.elements[ff]["inicial"] = 1
    vista.estado_editor["d"] = malo
    vista.nivel_pista = 0
    r = vista.corregir()
    assert r["veredicto"] == "incorrecto" and "Salidas de tu circuito" in \
        vista.resultado.toPlainText()
    assert vista.evidencias[-1].items[0].is_correct is False
    assert vista.pista() == r["pistas"][0]
    vista.nuevo_proyecto("P")
    vista.estado_editor["d"] = d
    vista.guardar("fsm", "")
    vista.estado_editor["d"] = malo
    vista.guardar("fsm", "")
    c = vista.comparar(1)
    assert c.funcional == "distintos" and "secuencia=" in vista.comparacion.toPlainText()
    assert vista.asociar()
    assert vista.proy.corrige("P", "fsm")["veredicto"] == "incorrecto"


def test_siguiente_nuevo_y_adaptado_guardan_intentos(qtbot, tmp_path):
    from academic_core.application import digital_ejercicios as DEJ
    ex = DEJ.servicio(Database(tmp_path / "x.db"))
    v = DigitalEjerciciosView(diseno=lambda: None, ejercicios=ex)
    qtbot.addWidget(v)
    assert v.btn_nuevo_ej.isEnabled() and v.btn_adaptado.isEnabled()
    a = v.siguiente("reducir_sop", 1)["ejercicio"]
    b = v.siguiente("reducir_sop", 1)["ejercicio"]
    assert DEJ.contenido_de(a) != DEJ.contenido_de(b)
    v.corregir("A")
    assert [i["veredicto"] for i in ex.repo.intentos("alumno")] == ["incorrecto"]
    r = v.siguiente_adaptado()
    assert r["plantilla"] == "reducir_sop" and "fallaste" in v.enunciado.text()
    # un ejercicio generado a mano (no entregado) se corrige sin guardar intento
    v.generar("reducir_pos", 1, 1)
    v.corregir("A")
    assert len(ex.repo.intentos("alumno")) == 1
    sin = DigitalEjerciciosView(diseno=lambda: None)
    qtbot.addWidget(sin)
    assert not sin.btn_nuevo_ej.isEnabled()
    assert sin.siguiente("reducir_sop", 1) is None and sin.enunciado.text().startswith("✘")


def test_diferencias_en_el_lienzo_del_panel(qtbot, tmp_path):
    from test_ux_engineering import _core

    from academic_core.ui.logic_analyzer import LogicAnalyzerPanel
    p = LogicAnalyzerPanel(_core(tmp_path))
    qtbot.addWidget(p)
    v = p.ejercicios
    assert v.nuevo_proyecto("P")
    antes = dibujar("A*B + C", list("ABC"))
    p.editor.canvas.set_design(antes)
    assert v.guardar("d", "") == 1
    despues = DigitalDesign.from_json(antes.to_json())
    g = despues.add_gate("NOT")
    despues.connect("C", g, 0)
    and_ = next(k for k, e in despues.elements.items() if e["type"] == "AND")
    despues.elements[and_]["x"] += 3                       # cambia un campo
    p.editor.canvas.set_design(despues)
    assert v.guardar("d", "") == 2
    # lo nuevo (puerta NOT) y lo cambiado (la AND movida) quedan marcados en el lienzo
    marcados = v.diferencias_en_lienzo(1)
    assert set(marcados) == {g, and_}
    assert p.tabs.currentWidget() is p.editor
    assert p.editor.canvas.resaltados == frozenset(marcados)
    assert set(p.editor.canvas.design.elements) == set(despues.elements)
    # del lado de la versión antigua: la NOT no existe; queda la AND cambiada
    assert v.diferencias_en_lienzo(1, lado="antes") == [and_]
    assert set(p.editor.canvas.design.elements) == set(antes.elements)
    # sin cambios: nada marcado
    assert v.diferencias_en_lienzo(2) == []
    assert p.editor.canvas.resaltados == frozenset()
    # solo cambia el cableado (A y B intercambian pines en la AND): se marca la AND, a
    # los dos lados (cable nuevo / cable quitado)
    cruzado = DigitalDesign.from_json(despues.to_json())
    cruzado.wires = [(("B" if s == "A" else "A" if s == "B" else s), d, pp)
                     if d == and_ else (s, d, pp) for s, d, pp in cruzado.wires]
    p.editor.canvas.set_design(cruzado)
    assert v.guardar("d", "") == 3
    assert v.diferencias_en_lienzo(2) == [and_]
    assert v.diferencias_en_lienzo(2, lado="antes") == [and_]


def test_otros_contenidos_desde_la_pestana(qtbot, tmp_path):
    from test_ux_engineering import _core

    from academic_core.ui.logic_analyzer import LogicAnalyzerPanel
    p = LogicAnalyzerPanel(_core(tmp_path))
    qtbot.addWidget(p)
    v = p.ejercicios
    v.nuevo_proyecto("P")
    d = dibujar("A*B + C", list("ABC"))
    p.editor.canvas.set_design(d)
    v.guardar("d", "")
    assert v.guardar_contenido("expresion", "e", "F = A*B + C")
    assert not v.guardar_contenido("expresion", "e2", "F = A +")
    assert v.estado.text().startswith("✘")
    assert not v.guardar_contenido("banco_pruebas", "b", "{roto")
    out = next(k for k, e in d.elements.items() if e["type"] == "OUTPUT")
    banco = {"entradas": list("ABC"), "salidas": [out],
             "csv": f"A,B,C,{out}\n0,0,1,1\n1,1,0,1\n1,0,0,0"}
    assert v.guardar_contenido("banco_pruebas", "b", json.dumps(banco))
    r = v.probar_banco("b", "d")
    assert r.fallan == 0 and "✔ 3/3" in v.comparacion.toPlainText()
    assert v.guardar_informe() == "d.md"
    assert v.guardar_contenido("calculadora", "c",
                               json.dumps({"calculadora": "bases",
                                           "valores": {"numero": "5", "origen": 10}}))
    assert v.recalcular("c").valor == "101"
    # la FSM de «Secuencial» se guarda y vuelve a abrirse allí
    p.secuencial.plantilla.setCurrentIndex(0)
    p.secuencial.cargar_plantilla()
    original = p.secuencial.diagrama.diagrama.a_json()
    assert v.guardar_fsm_actual("m")
    p.secuencial.nueva()
    assert p.secuencial.diagrama.diagrama.a_json() != original
    v.abrir_contenido("fsm", "m")
    assert p.tabs.currentWidget() is p.secuencial
    assert p.secuencial.diagrama.diagrama.a_json() == original
    textos = [v.contenidos.item(i).text() for i in range(v.contenidos.count())]
    assert textos == ["banco_pruebas · b", "calculadora · c", "expresion · e", "fsm · m",
                      "informe · d.md"]
    v.contenidos.setCurrentRow(2)
    assert v.nombre_contenido.text() == "e" and v.tipo_contenido.currentData() == "expresion"
    assert v.abrir_contenido() == "F = A*B + C"
    assert v.texto_contenido.toPlainText() == "F = A*B + C"
    assert v.borrar_contenido()
    assert v.contenidos.count() == 4
