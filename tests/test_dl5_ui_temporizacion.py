# SPDX-License-Identifier: MIT
"""DL-5: fachada (``digital_lab.riesgos``, ``simular_con_retardos``) y subpestaña
«Temporización» de la vista de comprobación (offscreen). La lógica está en el dominio."""

from __future__ import annotations

import pytest

from academic_core.application import digital_lab
from academic_core.application.digital_design import DigitalDesign
from academic_core.errors import ValidationError
from academic_core.ui.digital_check_view import DigitalCheckView


def _riesgo():
    """F = A'B + AC construida con un inversor: riesgo estático de 1 al cambiar A con B = C = 1."""
    d = DigitalDesign()
    a, b, c = d.add_input(), d.add_input(), d.add_input()
    d.set_stimulus(a, mode="pattern", start="0", step="20", states="HLH")
    d.set_stimulus(b, mode="const", initial="HIGH")
    d.set_stimulus(c, mode="const", initial="HIGH")
    n = d.add_gate("NOT")
    d.connect(a, n, 0)
    g1, g2 = d.add_gate("AND"), d.add_gate("AND")
    d.connect(n, g1, 0)
    d.connect(b, g1, 1)
    d.connect(a, g2, 0)
    d.connect(c, g2, 1)
    o = d.add_gate("OR")
    d.connect(g1, o, 0)
    d.connect(g2, o, 1)
    s = d.add_output()
    d.connect(o, s, 0)
    return d, s


def test_fachada_riesgos():
    t = digital_lab.riesgos("A'B + AC")
    assert "riesgo estático de 1 al cambiar A" in t and "BC" in t and "✔" in t
    assert "Sin riesgos estáticos de 0" in digital_lab.riesgos("(A + B)(A + C)", "pos")
    with pytest.raises(ValidationError):
        digital_lab.riesgos("  ")


def test_fachada_simulacion_ve_el_glitch_y_los_modelos():
    d, s = _riesgo()
    r = digital_lab.simular_con_retardos(d, "1", "transporte")
    assert len(r.glitches) == 1 and r.glitches[0].tipo == "estático"
    assert "⚠ glitch estático" in r.texto and "digital-trace/2" in r.texto
    # Inercial con todas las puertas a 2: el hueco dura lo que el inversor (2) y el OR
    # inercial de retardo 2 lo deja pasar (ancho igual al retardo). Con retardo 0, no hay hueco.
    assert len(digital_lab.simular_con_retardos(d, "2", "inercial").glitches) == 1
    assert digital_lab.simular_con_retardos(d, "0", "inercial").glitches == ()
    v = digital_lab.simular_con_retardos(d, "10", "ventana", "1", False)
    assert "Modelo ventana" in v.texto and "tcd 1" in v.texto
    with pytest.raises(ValidationError):
        digital_lab.simular_con_retardos(d, "10", "ventana", "")
    assert r.alias == {s: r.alias[s]}


def test_vista_temporizacion(qtbot):
    d, _ = _riesgo()
    v = DigitalCheckView(diseno=lambda: d)
    qtbot.addWidget(v)
    assert [v.tabs.tabText(i) for i in range(v.tabs.count())][-1] == "Temporización"
    v.riesgo_expr.setText("A'B + AC")
    v.btn_riesgos.click()
    assert "BC" in v.tiempo_txt.toPlainText()
    v.riesgo_expr.setText("A(B + C)")
    v.btn_riesgos.click()
    assert v.tiempo_txt.toPlainText().startswith("✘")
    assert not v.tcd.isEnabled() and not v.laxa.isEnabled()
    v.modelo.setCurrentIndex(v.modelo.findData("transporte"))
    v.btn_sim.click()
    assert "glitch estático" in v.tiempo_txt.toPlainText()
    v.modelo.setCurrentIndex(v.modelo.findData("ventana"))
    assert v.tcd.isEnabled() and v.laxa.isEnabled()
    v.btn_sim.click()
    assert v.tiempo_txt.toPlainText().startswith("✘")          # falta el tcd
    v.tcd.setText("1")
    v.retardo.setText("5")
    v.btn_sim.click()
    assert "Modelo ventana" in v.tiempo_txt.toPlainText()
    sin = DigitalCheckView()
    qtbot.addWidget(sin)
    sin.btn_sim.click()
    assert sin.tiempo_txt.toPlainText().startswith("✘")


def test_retardos_por_puerta():
    d, _ = _riesgo()
    puertas = {x: e["type"] for x, e in d.elements.items()}
    inv = next(x for x, t in puertas.items() if t == "NOT")
    assert digital_lab.simular_con_retardos(d, "0", "inercial").glitches == ()
    r = digital_lab.simular_con_retardos(d, "0", "inercial", por_puerta=f"{inv}=2")
    assert len(r.glitches) == 1                       # el inversor lento abre el hueco
    r2 = digital_lab.simular_con_retardos(d, "0", "transporte", por_puerta=f"{inv}=2/0")
    assert len(r2.glitches) == 1                      # solo importa la subida del inversor (A baja)
    r3 = digital_lab.simular_con_retardos(d, "0", "transporte", por_puerta=f"{inv}=0/2")
    assert r3.glitches == ()
    for malo in ("nada=1", f"{inv}", f"{inv}=1/2/3", f"{inv}=x"):
        with pytest.raises(ValidationError):
            digital_lab.simular_con_retardos(d, "0", "inercial", por_puerta=malo)


def test_geometria_de_la_onda_de_cinco_valores():
    from decimal import Decimal as D

    from academic_core.ui.digital_onda5 import (
        MARGEN_DER,
        MARGEN_IZQ,
        layout_onda,
        tramos_de,
    )
    assert tramos_de("U", [(D(0), "0"), (D(2), "X"), (D(2), "1"), (D(5), "Z")], D(10)) == [
        (D(0), D(2), "0"), (D(2), D(5), "1"), (D(5), D(10), "Z")]       # el X de ancho cero no
    g = layout_onda([("a", "0", [(D(5), "1")]), ("b", "U", [(D(2), "X"), (D(8), "Z")])], D(10),
                    MARGEN_IZQ + MARGEN_DER + 100)
    a, b = g.carriles
    assert [(t.x0, t.x1, t.estilo) for t in a.tramos] == [
        (MARGEN_IZQ, MARGEN_IZQ + 50, "bajo"), (MARGEN_IZQ + 50, MARGEN_IZQ + 100, "alto")]
    assert [(t.valor, t.estilo) for t in b.tramos] == [("U", "banda"), ("X", "banda"), ("Z", "medio")]
    assert b.y > a.y and g.alto > b.y


def test_widget_de_onda_pinta_bandas_y_lineas(qtbot):
    from PySide6.QtGui import QColor, QImage

    from academic_core.domain.digital.digital2.motor import (
        Circuito,
        Estimulo,
        Puerta,
        Simulador,
    )
    from academic_core.ui.digital_onda5 import ALTO_CARRIL, MARGEN_IZQ, OndaWidget
    c = Circuito()
    c.red("a", "0")
    c.red("y", "U")
    c.estimulo(Estimulo("s", "a", ((50, "1"),)))
    c.puerta(Puerta("g", "BUF", ("a",), "y", 20, 20))
    tr = Simulador(c).ejecutar(hasta=100)
    w = OndaWidget()
    qtbot.addWidget(w)
    w.resize(MARGEN_IZQ + 212, 120)
    w.set_traza(tr, [("a", "a"), ("y", "y")])
    assert "y: U de 0 a 20" in w.resumen() and "1 de 70 a 100" in w.resumen()
    img = QImage(w.size(), QImage.Format.Format_ARGB32)
    img.fill(QColor("white"))
    w.render(img)
    g = w.geometria()
    cy = g.carriles[1]
    banda = cy.tramos[0]
    rojos = sum(1 for x in range(int(banda.x0) + 2, int(banda.x1) - 2)
                for y in range(int(cy.y) + 6, int(cy.y + ALTO_CARRIL) - 6)
                if img.pixelColor(x, y).red() > 150 and img.pixelColor(x, y).green() < 100)
    assert rojos > 20                                     # la banda U se ve rayada en rojo
    alto = cy.tramos[-1]
    verdes = sum(1 for x in range(int(alto.x0) + 2, int(alto.x1) - 2)
                 if img.pixelColor(x, int(cy.y) + 4).green() > 100
                 and img.pixelColor(x, int(cy.y) + 4).red() < 100)
    assert verdes > 0.8 * (alto.x1 - alto.x0 - 4)         # el 1 es una línea arriba


def test_vista_muestra_la_onda(qtbot):
    d, _ = _riesgo()
    v = DigitalCheckView(diseno=lambda: d)
    qtbot.addWidget(v)
    v.modelo.setCurrentIndex(v.modelo.findData("transporte"))
    v.btn_sim.click()
    assert v.onda.geometria().carriles and "de 0 a" in v.onda.resumen()


def test_fachada_y_vista_analizan_una_transicion(qtbot):
    d, _ = _riesgo()
    o = d.plano().origen
    a, b, c = (o.get(e, e) for e in [x for x, e in d.elements.items() if e["type"] == "INPUT"])
    t = digital_lab.analizar_transicion(d, f"{a}=1, {b}=1, {c}=1", f"{a}=0")
    assert "⚠" in t and "riesgo estático (lógico)" in t and "(1 → 1, hasta 2 cambios)" in t
    assert f"{a}: 1→0" in t and "Eichelberger" in t
    t2 = digital_lab.analizar_transicion(d, f"{a}=1, {b}=0, {c}=1", f"{a}=0")
    assert "sin riesgo" in t2 and "⚠" not in t2
    t3 = digital_lab.analizar_transicion(d, f"{a}=0, {b}=0, {c}=1", f"{a}=1, {b}=1, {c}=0")
    assert "riesgo estático (de función)" in t3
    assert "retardo en puertas y cables" in digital_lab.analizar_transicion(
        d, f"{a}=1, {b}=1, {c}=1", f"{a}=0", "puertas_y_cables")
    for desde, hasta in ((f"{a}=1", f"{a}=0"), (f"{a}=1, {b}=1, {c}=1", "nada=1"),
                         (f"{a}=1, {b}=1, {c}=1", f"{a}"), (f"{a}=1, {b}=1, {c}=1", "")):
        with pytest.raises(ValidationError):
            digital_lab.analizar_transicion(d, desde, hasta)
    v = DigitalCheckView(diseno=lambda: d)
    qtbot.addWidget(v)
    v.tr_desde.setText(f"{a}=1, {b}=1, {c}=1")
    v.tr_hasta.setText(f"{a}=0")
    v.btn_transicion.click()
    assert "riesgo estático (lógico)" in v.tiempo_txt.toPlainText()
    v.tr_hasta.setText("")
    v.btn_transicion.click()
    assert v.tiempo_txt.toPlainText().startswith("✘")


def test_vista_guarda_retardos_en_el_diseno(qtbot):
    d, _ = _riesgo()
    inv = next(x for x, e in d.elements.items() if e["type"] == "NOT")
    v = DigitalCheckView(diseno=lambda: d)
    qtbot.addWidget(v)
    v.por_puerta.setText(f"{inv}=2/1")
    v.btn_guardar_ret.click()
    assert v.tiempo_txt.toPlainText().startswith("✔") and d.elements[inv]["retardo"] == ["2", "1"]
    v.por_puerta.setText("nada=1")
    v.btn_guardar_ret.click()
    assert v.tiempo_txt.toPlainText().startswith("✘") and d.elements[inv]["retardo"] == ["2", "1"]
