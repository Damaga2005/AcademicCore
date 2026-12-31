# SPDX-License-Identifier: MIT
"""CI-3 ola 2 (UI del dibujo dinámico): la transformación de un modo, paso a
paso, sobre `ui/schematic.py`.

El dominio (`dibujo.pasos`) entrega la secuencia como estados COMPLETOS: paso 0
es el original y cada paso siguiente aplica UNA sustitución, con título, regla,
motivo y refs resaltadas. La secuencia se comprueba: su último estado debe ser
el resultado certificado por el motor. La UI solo dibuja esos estados y deja
recorrerlos (Anterior/Siguiente, deslizador, Reproducir), con capas y con la
descripción textual de cada paso (nunca el color como único canal).
"""

from __future__ import annotations

import os
from decimal import Decimal as D

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(autouse=True)
def _movimiento_sin_reducir(monkeypatch):
    """Estas pruebas miran la animación: sin movimiento reducido aunque otra prueba de la
    sesión haya dejado `ACORE_REDUCE_MOTION=1` (CI-16 A13: la página atiende a esa variable)
    o el runner de Windows Server tenga `SPI_GETCLIENTAREAANIMATION=0`."""
    from academic_core.ui import motion as _motion
    monkeypatch.delenv("ACORE_REDUCE_MOTION", raising=False)
    monkeypatch.delenv("ACORE_REDUCED_MOTION", raising=False)
    monkeypatch.setattr(
        _motion, "reduced_motion",
        lambda: os.environ.get("ACORE_REDUCE_MOTION") == "1",
    )


# ---------------------------------------------------------------------------
# Circuits for the examples
# ---------------------------------------------------------------------------

def c_(ref, tipo, valor, pines, md=None, params=None):
    from academic_core.domain.circuits.circuit import Component
    from academic_core.domain.circuits.units import parse_quantity as q
    return Component(ref, tipo, q(valor) if valor else None, pines,
                     params or {}, md or {})


def acoplada():
    """V(AC) → C → R a tierra: en media banda el C es un hilo; salida viva."""
    from academic_core.domain.circuits.circuit import Circuit
    from academic_core.domain.circuits.units import parse_quantity as q
    c = Circuit("ac")
    c.add(c_("V1", "V", "0 V", {"+": "i", "-": "0"},
             params={"ac_mag": q("1 V"), "ac_phase": D(0)}))
    c.add(c_("C1", "C", "1 uF", {"1": "i", "2": "o"}))
    c.add(c_("R1", "R", "1 kohm", {"1": "o", "2": "0"}))
    return c


def rc():
    """V(DC) → R → C a tierra: en continua el C abre; sigue habiendo salida."""
    from academic_core.domain.circuits.circuit import Circuit
    c = Circuit("rc")
    c.add(c_("V1", "V", "12 V", {"+": "a", "-": "0"}))
    c.add(c_("R1", "R", "1 kohm", {"1": "a", "2": "o"}))
    c.add(c_("C1", "C", "1 uF", {"1": "o", "2": "0"}))
    return c


def diodo_ac():
    """Fuente AC + polarización DC + diodo: pequeña señal y tramos."""
    from academic_core.domain.circuits.circuit import Circuit
    from academic_core.domain.circuits.units import parse_quantity as q
    c = Circuit("d")
    c.add(c_("V1", "V", "0 V", {"+": "i", "-": "0"},
             params={"ac_mag": q("1 V"), "ac_phase": D(0)}))
    c.add(c_("C1", "C", "10 uF", {"1": "i", "2": "b"}))
    c.add(c_("V2", "V", "5 V", {"+": "a", "-": "0"}))
    c.add(c_("R1", "R", "1 kohm", {"1": "a", "2": "b"}))
    c.add(c_("D1", "D", None, {"A": "b", "K": "0"},
             params={"Is": q("1e-14 A"), "n": q("1"), "Vt": q("25.85 mV")}))
    return c


def _B():
    from academic_core.domain.circuits.circuits import dibujo as B
    return B


# ---------------------------------------------------------------------------
# Dominio: pasos() es un camino verificado hacia el resultado certificado
# ---------------------------------------------------------------------------

CASES = [
    ("continua", lambda: rc(), {}),
    ("continua", lambda: acoplada(), {}),
    ("media_banda", lambda: acoplada(), {}),
    ("transitorio", lambda: rc(), {"condiciones": {"C1": "3 V"}}),
    ("laplace", lambda: rc(), {"s": "8", "condiciones": {"C1": "3 V"}}),
    ("laplace_simbolico", lambda: rc(), {"condiciones": {"C1": "3 V"}}),
    ("pequena_senal", lambda: diodo_ac(), {}),
    ("diodo_tramos", lambda: diodo_ac(), {"estados": {"D1": "ON"}}),
]


@pytest.mark.parametrize("modo, factory, kw", CASES)
def test_la_secuencia_termina_en_el_resultado_certificado(modo, factory, kw):
    B = _B()
    c = factory()
    pasos = B.pasos(c, modo, **kw)
    tr = B.transformacion(c, modo, **kw)
    assert pasos[-1].circuito.to_storage() == tr.circuito.to_storage()
    # los índices son consecutivos desde 0 y el paso 0 es el original
    assert [p.indice for p in pasos] == list(range(len(pasos)))
    assert pasos[0].circuito.to_storage() == c.to_storage()
    assert pasos[0].sustitucion is None


def test_un_modo_desconocido_se_rechaza():
    from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
    with pytest.raises(EntradaInvalida):
        _B().pasos(rc(), "inventado")


def test_continua_abre_el_condensador_en_su_propio_paso():
    B = _B()
    pasos = B.pasos(rc(), "continua")
    cambio = next(p for p in pasos if p.sustitucion and p.sustitucion.ref == "C1")
    assert cambio.resaltado == (("C1", "removed"),)
    assert cambio.sustitucion.despues == "abierto"
    assert "C1" in cambio.descripcion and "abierto" in cambio.descripcion
    assert not any(x.ref == "C1" for x in cambio.circuito.components)


def test_media_banda_corta_el_c_de_acoplo_y_resalta_el_cambio():
    B = _B()
    pasos = B.pasos(acoplada(), "media_banda")
    cambio = next(p for p in pasos if p.sustitucion and p.sustitucion.ref == "C1")
    assert cambio.resaltado == (("C1", "changed"),)
    assert not any(x.ref == "C1" for x in cambio.circuito.components)


def test_un_fallo_de_hipotesis_cierra_en_no_aplicable_con_su_motivo():
    B = _B()
    pasos = B.pasos(rc(), "transitorio", condiciones={})  # falta la condición inicial
    assert pasos[-1].titulo == "No aplicable"
    assert pasos[-1].motivo
    assert not B.transformacion(rc(), "transitorio", condiciones={}).aplicable


def test_los_modos_que_no_cambian_topologia_cierran_con_sus_datos():
    B = _B()
    pasos = B.pasos(acoplada(), "fasores", f="1 kHz")
    assert pasos[-1].titulo == "Resultado"
    assert pasos[-1].datos.get("f") == "1 kHz"


# ---------------------------------------------------------------------------
# UI: la página recorre los estados que el panel le entrega
# ---------------------------------------------------------------------------

@pytest.fixture()
def page(qtbot):
    from academic_core.ui.schematic import TransformPage
    w = TransformPage()
    qtbot.addWidget(w)
    return w


def test_set_pasos_puebla_la_lista_y_el_deslizador(page):
    B = _B()
    pasos = B.pasos(rc(), "continua")
    page.set_pasos(pasos)
    assert page.steps.count() == len(pasos)
    assert page.slider.maximum() == len(pasos) - 1
    assert page.index == 0
    assert page.steps.currentRow() == 0
    assert not page.btn_prev.isEnabled() and page.btn_next.isEnabled()


def test_avanzar_y_retroceder_dibuja_el_estado_de_cada_paso(page):
    B = _B()
    page.set_pasos(B.pasos(rc(), "continua"))
    page.go(1)
    refs = {c.ref for c in page.canvas.circuit.components}
    assert "C1" not in refs  # el paso 1 ya abrió el condensador
    assert page.btn_prev.isEnabled()
    page.go(0)
    assert "C1" in {c.ref for c in page.canvas.circuit.components}


def test_el_paso_resalta_lo_que_cambia_y_fantasea_lo_que_desaparece(page):
    B = _B()
    page.set_pasos(B.pasos(rc(), "continua"))
    page.go(1)
    assert page.canvas.highlights == {}                 # C1 ya no está en el estado
    assert [g[2] for g in page.canvas.ghosts] == ["C1"]  # pero se dibuja en tenue


def test_la_descripcion_textual_nombra_la_sustitucion(page):
    B = _B()
    page.set_pasos(B.pasos(rc(), "continua"))
    page.go(1)
    texto = page.descripcion.text()
    assert "C1" in texto and "abierto" in texto


def test_las_capas_llegan_al_lienzo_y_se_ignora_lo_desconocido(page):
    page.layers["valores"].setChecked(False)
    assert page.canvas.layers["valores"] is False
    page.canvas.set_layers(inventada=True)  # no hay tal capa: se ignora
    assert "inventada" not in page.canvas.layers
    page.layers["fantasmas"].setChecked(True)
    assert page.canvas.layers["fantasmas"] is True


def test_las_flechas_del_teclado_recorren_los_pasos(page):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    B = _B()
    page.set_pasos(B.pasos(rc(), "continua"))
    QTest.keyClick(page.canvas, Qt.Key.Key_Right)
    assert page.index == 1
    QTest.keyClick(page.canvas, Qt.Key.Key_Left)
    assert page.index == 0


def test_reproducir_avanza_solo_y_para_al_llegar_al_final(page, qtbot):
    from PySide6.QtCore import Qt
    B = _B()
    page.set_pasos(B.pasos(rc(), "continua"))
    page.speed.setCurrentIndex(2)  # 2× = 400 ms
    with qtbot.waitSignal(page.step_changed, timeout=8000) as got:
        page.btn_play.click()
    assert got.args == [1]
    page.btn_play.click()  # pausa
    assert not page._timer.isActive()


def test_movimiento_reducido_desactiva_la_reproduccion(qtbot, monkeypatch):
    from academic_core.ui.schematic import TransformPage
    monkeypatch.setenv("ACORE_REDUCED_MOTION", "1")
    w = TransformPage()
    qtbot.addWidget(w)
    assert w.reduced_motion
    w.set_pasos(_B().pasos(rc(), "continua"))
    assert not w.btn_play.isEnabled()
    assert w.btn_next.isEnabled()  # los pasos siguen siendo navegables a mano


def test_canvas_read_only_no_deja_editar(qtbot):
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtTest import QTest
    from academic_core.ui.schematic import TransformPage
    w = TransformPage()
    qtbot.addWidget(w)
    w.canvas.set_circuit(rc(), fit=False)
    w.canvas._auto_fit, w.canvas._zoom = False, 1.0
    w.canvas._pan = QPointF(w.canvas.width() / 2, w.canvas.height() / 2)
    QTest.mouseClick(w.canvas, Qt.MouseButton.LeftButton)
    assert not w.canvas.selection          # the shared canvas core's Selection is empty
    assert w.canvas.read_only is True


# ---------------------------------------------------------------------------
# Panel: el dominio decide, la UI solo pide y dibuja
# ---------------------------------------------------------------------------

@pytest.fixture()
def core(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    return app


def _panel(qtbot, core):
    from academic_core.ui.circuits import EngineeringPanel
    core.engineering.create_project("P")
    core.engineering.repo.save_circuit("P", acoplada())
    panel = EngineeringPanel(core)
    qtbot.addWidget(panel)
    panel.resize(1300, 800)
    panel.show()
    panel.refresh_projects()
    panel.projects.setCurrentRow(0)
    panel.circuits.setCurrentRow(0)
    return panel


def test_la_vista_transformar_se_apila_y_se_refresca(qtbot, core):
    panel = _panel(qtbot, core)
    panel.btn_view_transform.setChecked(True)
    panel._show_view()
    assert panel.view_stack.currentWidget() is panel.transform


def test_el_panel_calcula_los_pasos_del_circuito_actual(qtbot, core):
    panel = _panel(qtbot, core)
    panel._transform_pasos("media_banda")
    pasos = panel.transform.pasos
    # the panel transforms the frozen circuit it is editing, so compare against that one
    certificado = _B().transformacion(panel._current_circuit(), "media_banda")
    assert pasos and pasos[-1].circuito.to_storage() == certificado.circuito.to_storage()


def test_los_modos_sin_entradas_no_piden_nada(qtbot, core):
    panel = _panel(qtbot, core)
    assert panel._ask_transform_params("continua") == {}
    assert panel._ask_transform_params("media_banda") == {}


def test_laplace_pide_la_s_y_las_condiciones_iniciales(qtbot, core, monkeypatch):
    panel = _panel(qtbot, core)
    visto = {}

    def falso(_parent, titulo, campos, **_kw):
        visto["titulo"] = titulo
        visto["claves"] = [c[0] for c in campos]
        return {"s": "4", **{c[0]: "2 V" for c in campos
                             if c[0].startswith("c:")}}

    monkeypatch.setattr("academic_core.ui.circuits.prompt_form", falso)
    params = panel._ask_transform_params("laplace")
    assert visto["titulo"] == "Transformar"
    assert visto["claves"][0] == "s"                 # siempre pide el s real
    assert any(k.startswith("c:") for k in visto["claves"])   # y las c.i.
    assert params["s"] == "4"
    assert set(params["condiciones"]) == {k[2:] for k in visto["claves"]
                                          if k.startswith("c:")}


def test_laplace_cancelado_no_da_parametros(qtbot, core, monkeypatch):
    panel = _panel(qtbot, core)
    monkeypatch.setattr("academic_core.ui.circuits.prompt_form",
                        lambda *_a, **_k: None)
    assert panel._ask_transform_params("laplace") is None


def test_el_panel_calcula_los_pasos_del_modo_s(qtbot, core):
    panel = _panel(qtbot, core)
    panel._transform_pasos("laplace", s="8", condiciones={"C1": "3 V"})
    pasos = panel.transform.pasos
    certificado = _B().transformacion(panel._current_circuit(), "laplace",
                                      s="8", condiciones={"C1": "3 V"})
    assert pasos and pasos[-1].circuito.to_storage() == certificado.circuito.to_storage()
    assert not any(c.type.upper() in ("L", "C")
                   for c in pasos[-1].circuito.components)


def test_la_vista_simbolica_no_pide_s_solo_condiciones(qtbot, core, monkeypatch):
    panel = _panel(qtbot, core)
    visto = {}

    def falso(_parent, titulo, campos, **_kw):
        visto["claves"] = [c[0] for c in campos]
        return {c[0]: "2 V" for c in campos if c[0].startswith("c:")}

    monkeypatch.setattr("academic_core.ui.circuits.prompt_form", falso)
    params = panel._ask_transform_params("laplace_simbolico")
    # ni un `s`: la vista simbólica no sustituye un número
    assert visto["claves"] and all(k.startswith("c:") for k in visto["claves"])
    assert set(params) == {"condiciones"}


def test_el_panel_calcula_los_pasos_del_modo_simbolico(qtbot, core):
    panel = _panel(qtbot, core)
    panel._transform_pasos("laplace_simbolico", condiciones={"C1": "3 V"})
    pasos = panel.transform.pasos
    certificado = _B().transformacion(panel._current_circuit(),
                                      "laplace_simbolico",
                                      condiciones={"C1": "3 V"})
    assert pasos and pasos[-1].circuito.to_storage() == certificado.circuito.to_storage()
    # el dibujo lleva la etiqueta del símbolo, no un valor
    vals = {c.parameters.get("simbolico") for c in pasos[-1].circuito.components}
    assert "1/(s*C1)" in vals and "V1/s" in vals
    assert all(c.value is None for c in pasos[-1].circuito.components)


def test_la_etiqueta_del_lienzo_prefiere_lo_simbolico():
    from academic_core.domain.circuits.circuit import Component
    from academic_core.domain.circuits.units import parse_quantity as q
    from academic_core.ui.schematic import etiqueta_valor
    simb = Component("R2", "R", None, {"1": "o", "2": "0"},
                     {"simbolico": "1/(s*C1)"})
    assert etiqueta_valor(simb) == "1/(s*C1)"
    num = Component("R1", "R", q("1 kohm"), {"1": "a", "2": "o"})
    assert etiqueta_valor(num) == "1 kΩ"                # sin símbolo, el valor (§6.9)
    pol = Component("D1", "D", None, {"A": "b", "K": "0"}, {"polarity": "Vγ"})
    assert etiqueta_valor(pol) == "Vγ"                  # el respaldo de siempre


def test_al_cambiar_de_circuito_se_rehace_la_transformacion(qtbot, core):
    panel = _panel(qtbot, core)
    panel._transform_pasos("continua")
    antes = panel.transform.pasos
    panel._refresh_transform()
    assert panel.transform.pasos[-1].circuito.to_storage() == antes[-1].circuito.to_storage()
