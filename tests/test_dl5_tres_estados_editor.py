# SPDX-License-Identifier: MIT
"""DL-5, cuarta vuelta: buffer de tres estados en el editor (modelo, aplanado, DRC, motor
ampliado, valores X/Z en vivo en el lienzo) y retardos guardados en el diseño.

Evidencia: el bus dibujado en el editor da, para **todas** las combinaciones de datos y
habilitaciones, lo mismo que la función ``resolved`` de IEEE 1164 aplicada a mano a los
buffers (oráculo escrito aquí, independiente del aplanado y del puente)."""

from __future__ import annotations

import itertools as it
import json

import pytest

from academic_core.application import digital_lab
from academic_core.application.digital_design import DigitalDesign
from academic_core.errors import ValidationError


def _bus(tipos=("BUFIF1", "BUFIF0", "BUFIF1")):
    """n buffers con su dato y su habilitación, todos a la red «bus», leída por una salida."""
    d = DigitalDesign()
    ins = []
    for t in tipos:
        dd, ee = d.add_input(), d.add_input()
        b = d.add_gate(t)
        d.connect(dd, b, 0)
        d.connect(ee, b, 1)
        lab = d.add_label("bus")
        d.connect(b, lab, 0)
        ins.append((dd, ee, b, t))
    r = d.add_label("bus")
    o = d.add_output()
    d.connect(r, o, 0)
    return d, ins, o


def _oraculo(conductores):
    """``resolved`` de IEEE 1164 con 0/1/Z (sin valores débiles): Z si nadie conduce; el
    valor si todos los que conducen coinciden; X si discrepan."""
    activos = {v for v in conductores if v != "Z"}
    if not activos:
        return "Z"
    return activos.pop() if len(activos) == 1 else "X"


def test_bus_de_tres_buffers_igual_que_resolved_en_todas_las_combinaciones():
    d, ins, o = _bus()
    n = 0
    for vals in it.product((0, 1), repeat=2 * len(ins)):
        entrada = {}
        cond = []
        for (dd, ee, _b, t), (vd, ve) in zip(ins, zip(vals[::2], vals[1::2])):
            entrada[dd], entrada[ee] = vd, ve
            activo = ve == 1 if t == "BUFIF1" else ve == 0
            cond.append(str(vd) if activo else "Z")
        assert d.evaluar5(entrada)[o] == _oraculo(cond), entrada
        n += 1
    assert n == 64


def test_un_solo_buffer_sin_etiqueta_y_lectura_directa():
    d = DigitalDesign()
    a, en = d.add_input(), d.add_input()
    b = d.add_gate("BUFIF1")
    d.connect(a, b, 0)
    d.connect(en, b, 1)
    g = d.add_gate("NOT")
    d.connect(b, g, 0)
    o = d.add_output()
    d.connect(g, o, 0)
    assert d.evaluar5({a: 1, en: 1})[o] == "0"
    assert d.evaluar5({a: 1, en: 0})[o] == "X"           # NOT de Z = X (IEEE 1164)
    assert d.evaluar5({a: 1, en: 0})[b] == "Z"


def test_drc_aplanado_y_cortocircuitos():
    d, ins, _ = _bus()
    a = d.plano()
    assert not a.errores
    buses = [k for k, e in a.elements.items() if e["type"] == "BUS"]
    assert len(buses) == 1 and a.elements[buses[0]]["n"] == 3
    reglas = {(h.regla, h.gravedad) for h in d.drc()}
    assert ("DRC-13", "info") in reglas and not [h for h in d.drc() if h.gravedad == "error"]
    # Una puerta normal en la misma red que un buffer: cortocircuito.
    g = d.add_gate("NOT")
    d.connect(ins[0][0], g, 0)
    lab = d.add_label("bus")
    d.connect(g, lab, 0)
    assert any(h.regla == "DRC-03" and h.gravedad == "error" for h in d.drc())


def test_lo_que_no_admite_tres_estados_lo_dice():
    d, _, _ = _bus()
    for f in (d.funcion, d.tabla_de_verdad, d.build, lambda: d.evaluar({})):
        with pytest.raises(ValidationError):
            f()
    assert any("tres estados" in p for p in d.problems())
    with pytest.raises(ValidationError):
        digital_lab.analizar_transicion(d, "in1=0", "in1=1")
    with pytest.raises(ValidationError):
        d.set_arity(next(k for k, e in d.elements.items() if e["type"] == "BUFIF1"), 3)


def test_json_ida_y_vuelta_y_v2():
    d, ins, _ = _bus()
    b = ins[0][2]
    d.set_delay(b, "2", "3")
    texto = d.to_json()
    assert json.loads(texto)["schema"] == "digital-design/2"
    d2 = DigitalDesign.from_json(texto)
    assert d2.to_json() == texto and d2.elements[b]["retardo"] == ["2", "3"]
    doc = json.loads(texto)
    doc["elements"][b]["retardo"] = ["-1", "2"]
    with pytest.raises(ValidationError):
        DigitalDesign.from_json(json.dumps(doc))
    doc["elements"][b]["retardo"] = [2, 3]
    with pytest.raises(ValidationError):
        DigitalDesign.from_json(json.dumps(doc))
    doc["elements"][b]["retardo"] = ["2", "3"]
    doc["elements"][b]["n"] = 3
    with pytest.raises(ValidationError):
        DigitalDesign.from_json(json.dumps(doc))
    doc["schema"] = "digital-design/1"
    doc["elements"][b]["n"] = 2
    with pytest.raises(ValidationError):                  # /1 no conoce los tres estados
        DigitalDesign.from_json(json.dumps(doc))


def test_retardos_guardados_en_el_diseno_se_usan_al_simular():
    """F = A'B + AC: con el inversor lento (guardado en el diseño) aparece el glitch; el
    retardo escrito en «por puerta» manda sobre el guardado; quitarlo lo deshace."""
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
    assert digital_lab.simular_con_retardos(d, "0", "inercial").glitches == ()
    d.set_delay(n, "2")
    assert d.elements[n]["retardo"] == ["2", "2"]
    assert len(digital_lab.simular_con_retardos(d, "0", "inercial").glitches) == 1
    assert digital_lab.simular_con_retardos(d, "0", "inercial", por_puerta=f"{n}=0").glitches == ()
    d.set_delay(n)
    assert "retardo" not in d.elements[n]
    assert digital_lab.simular_con_retardos(d, "0", "inercial").glitches == ()
    for malo in (("x",), ("-1",), ("1", "-2")):
        with pytest.raises(ValidationError):
            d.set_delay(n, *malo)
    with pytest.raises(ValidationError):
        d.set_delay(a, "1")
    # Guardar los de «por puerta» desde la fachada.
    assert digital_lab.guardar_retardos(d, f"{n}=3/1") == 1
    assert d.elements[n]["retardo"] == ["3", "1"]


def test_simulacion_del_bus_con_retardos():
    d, ins, o = _bus(("BUFIF1", "BUFIF1"))
    (d0, e0, _, _), (d1, e1, _, _) = ins
    d.set_stimulus(d0, mode="const", initial="HIGH")
    d.set_stimulus(d1, mode="const", initial="LOW")
    d.set_stimulus(e0, mode="pattern", start="0", step="10", states="HLLH")
    d.set_stimulus(e1, mode="pattern", start="0", step="10", states="LLHH")
    r = digital_lab.simular_con_retardos(d, "1", "transporte")
    red = r.alias[o]
    assert [r.traza.valor_en(red, t) for t in (5, 15, 25, 35)] == ["1", "Z", "0", "X"]


# ------------------------------------------------------------------------------- lienzo

pytest.importorskip("PySide6")


@pytest.fixture
def page(qtbot):
    from academic_core.application.digital_service import DigitalAnalysisService
    from academic_core.ui.digital_editor import DigitalEditorPage
    p = DigitalEditorPage(DigitalAnalysisService())
    qtbot.addWidget(p)
    p.resize(1200, 700)
    p.show()
    qtbot.waitExposed(p)
    return p


def test_lienzo_coloca_dibuja_y_muestra_x_y_z_en_vivo(page):
    from PySide6.QtGui import QImage

    from academic_core.ui import digital_geometria as G
    c = page.canvas
    d, ins, o = _bus(("BUFIF1", "BUFIF0"))
    for k, eid in enumerate(d.elements):
        d.elements[eid]["x"], d.elements[eid]["y"] = 2 + 6 * (k % 4), 2 + 4 * (k // 4)
    c.set_design(d)
    assert c.place("BUFIF1", 30, 2) and c.place("BUFIF0", 30, 8)
    c.undo()
    c.undo()
    (d0, e0, b0, _), (d1, e1, _b1, _) = ins
    page.btn_live.setChecked(True)
    assert c.live_value(b0) == 0                                   # e0 = 0, e1 = 0: b1 conduce 0
    c.live_inputs.update({e0: 0, e1: 1})
    c._update_live()
    assert c.live_value(b0) == "Z" and c._label(o, d.elements[o]).endswith("= Z")
    c.live_inputs.update({e0: 1, d0: 1, e1: 0, d1: 0})
    c._update_live()
    assert c.live_value(b0) == "X" and c._label(o, d.elements[o]).endswith("= X")
    c.live_inputs.update({e0: 1, d0: 1, e1: 1})
    c._update_live()
    assert c.live_value(b0) == 1 and c._label(o, d.elements[o]).endswith("= 1")
    # Se pinta: el cable en conflicto (X) sale en el color de error.
    c.live_inputs.update({e0: 1, d0: 1, e1: 0, d1: 0})
    c._update_live()
    img = c.grab().toImage().convertToFormat(QImage.Format.Format_ARGB32)
    pts = c._rutas[next(k for k in c._rutas if k[0] == b0)]
    (x0, y0), (x1, y1) = pts[0], pts[1]
    cerca = 0
    for k in range(1, 9):
        q = c._px(x0 + (x1 - x0) * k / 10, y0 + (y1 - y0) * k / 10).toPoint()
        px = img.pixelColor(q)
        cerca += px.red() > px.green() + 60 and px.red() > px.blue() + 60   # rojo de error
    assert cerca >= 5
    c.live_inputs.update({e0: 1, d0: 1, e1: 1})              # 1 limpio: sin rojo
    c._update_live()
    img = c.grab().toImage().convertToFormat(QImage.Format.Format_ARGB32)
    rojos = sum(img.pixelColor(c._px(x0 + (x1 - x0) * k / 10, y0 + (y1 - y0) * k / 10).toPoint()).red()
                > img.pixelColor(c._px(x0 + (x1 - x0) * k / 10, y0 + (y1 - y0) * k / 10).toPoint()).green() + 60
                for k in range(1, 9))
    assert rojos == 0
    assert G.pines_locales(d.elements[b0]) == [(0.0, 1.0), (0.0, 2.0)]
    assert "EN" in c._label(b0, d.elements[b0])
    for estilo in ("iec", "ansi"):
        c.set_style(estilo)
        c.grab()


def test_otras_herramientas_rechazan_o_tratan_bien_los_tres_estados():
    from academic_core.application import digital_calc as C
    from academic_core.errors import AcademicCoreError
    d, _, _ = _bus()
    for f in (lambda: digital_lab.comprobar_circuito(d, "A"),
              lambda: digital_lab.comprobar_circuitos(d.to_json(), d.to_json()),
              lambda: digital_lab.banco_de_pruebas(d), lambda: digital_lab.testabilidad(d),
              lambda: C.calcular("costes", {}, diseno=d)):
        with pytest.raises(AcademicCoreError):
            f()
    # Camino crítico: el nodo BUS no suma retardo (dato → buffer → red → salida = 1).
    r = C.calcular("retardo", {"tiempos": "", "cd": "", "tr": "", "estable": ""}, diseno=d)
    assert r.valor.startswith("1 ")


def test_cada_capa_detecta_por_si_sola_el_cortocircuito():
    """El aplanado (etiquetas) y el DRC de datos planos (nodo BUS) lo comprueban cada uno."""
    from academic_core.domain.digital.drc import check_design
    from academic_core.domain.digital.esquema import aplanar
    els = {"a": {"type": "INPUT", "mode": "const", "initial": "LOW"},
           "n": {"type": "NOT", "n": 1},
           "t": {"type": "BUFIF1", "n": 2},
           "l1": {"type": "LABEL", "net": "bus"}, "l2": {"type": "LABEL", "net": "bus"}}
    wires = [("a", "n", 0), ("a", "t", 0), ("a", "t", 1), ("n", "l1", 0), ("t", "l2", 0)]
    hs = aplanar(els, wires).hallazgos
    assert any(h.regla == "DRC-03" and "tres estados" in h.arreglo for h in hs)
    plano = {"a": els["a"], "n": els["n"], "t": els["t"], "b": {"type": "BUS", "n": 2}}
    hs2 = check_design(plano, [("a", "n", 0), ("a", "t", 0), ("a", "t", 1), ("n", "b", 0),
                               ("t", "b", 1)])
    assert any(h.regla == "DRC-03" and h.elemento == "b" for h in hs2)
    ok = check_design({**plano, "n": {"type": "BUFIF0", "n": 2}},
                      [("a", "n", 0), ("a", "n", 1), ("a", "t", 0), ("a", "t", 1), ("n", "b", 0),
                       ("t", "b", 1)])
    assert not [h for h in ok if h.gravedad == "error"]


# ------------------------------------------------------- drenador abierto y pull-up

def test_drenador_abierto_y_pullup_en_el_motor():
    from academic_core.domain.digital.digital2 import valores as V
    from academic_core.domain.digital.digital2.motor import (
        Circuito,
        Estimulo,
        Puerta,
        Simulador,
    )
    assert [V.drenador_abierto(v) for v in "01XU"] == ["0", "Z", "X", "U"]   # salidas lógicas
    for vals in it.product("01", repeat=4):
        for con_pu in (True, False):
            c = Circuito()
            for k, v in enumerate(vals):
                c.red(f"i{k}", v)
                c.estimulo(Estimulo(f"s{k}", f"i{k}", ((0, v),)))
            c.red("F", "Z")
            c.puerta(Puerta("g0", "NAND", ("i0", "i1"), "F", 1, 1, od=True))
            c.puerta(Puerta("g1", "NAND", ("i2", "i3"), "F", 1, 1, od=True))
            if con_pu:
                c.pullup("F")
            f = Simulador(c).ejecutar().valor_en("F", 100)
            a, b, cc, dd = (int(x) for x in vals)
            nand0, nand1 = 1 - (a & b), 1 - (cc & dd)
            esperado = str(nand0 & nand1)                       # AND cableado
            if not con_pu and esperado == "1":
                esperado = "Z"                                   # nadie tira y no hay pull-up
            assert f == esperado, (vals, con_pu)
    with pytest.raises(ValidationError):
        Puerta("t", "BUFIF1", ("a", "b"), "c", od=True)
    c = Circuito()
    c.red("a", "X")
    c.red("F", "U")
    c.puerta(Puerta("g", "BUF", ("a",), "F", 1, 1, od=True))
    c.pullup("F")
    assert Simulador(c).ejecutar().valor_en("F", 10) == "X"     # X no se arregla con pull-up
    with pytest.raises(ValidationError):
        c.pullup("nada")


def _and_cableado(pullup=True, mezcla=False):
    d = DigitalDesign()
    a, b, x, y = (d.add_input() for _ in range(4))
    g1, g2 = d.add("NAND_OD"), d.add("NAND" if mezcla else "NAND_OD")
    for g, (p, q) in ((g1, (a, b)), (g2, (x, y))):
        d.connect(p, g, 0)
        d.connect(q, g, 1)
        lab = d.add_label("F")
        d.connect(g, lab, 0)
    if pullup:
        pu = d.add("PULLUP")
        lab = d.add_label("F")
        d.connect(lab, pu, 0)
    o = d.add_output()
    lf = d.add_label("F")
    d.connect(lf, o, 0)
    return d, (a, b, x, y), o


def test_and_cableado_en_el_editor_y_drc():
    d, ins, o = _and_cableado()
    assert not [h for h in d.drc() if h.gravedad == "error"]
    assert any(h.regla == "DRC-13" for h in d.drc())
    for vals in it.product((0, 1), repeat=4):
        a, b, x, y = vals
        esperado = str((1 - (a & b)) & (1 - (x & y)))
        assert d.evaluar5(dict(zip(ins, vals)))[o] == esperado
    sin, ins2, o2 = _and_cableado(pullup=False)
    assert sin.evaluar5(dict(zip(ins2, (0, 0, 0, 0))))[o2] == "Z"
    mal, _, _ = _and_cableado(mezcla=True)                       # una NAND normal en la red
    assert any(h.regla == "DRC-03" and h.gravedad == "error" for h in mal.drc())
    for f in (d.funcion, d.build, lambda: d.evaluar({})):
        with pytest.raises(ValidationError):
            f()
    pu = d.add("PULLUP")                                         # sin conectar
    assert any(h.regla == "DRC-01" and h.elemento == pu for h in d.drc())
    d.delete(pu)
    t = d.to_json()
    assert DigitalDesign.from_json(t).to_json() == t and '"od": true' in t
    doc = json.loads(t)
    g = next(k for k, e in doc["elements"].items() if e.get("od"))
    doc["elements"][g]["od"] = "si"
    with pytest.raises(ValidationError):
        DigitalDesign.from_json(json.dumps(doc))
    b = d.add_gate("BUFIF1")
    with pytest.raises(ValidationError):
        d.set_od(b)
    d.set_od(g, False)
    assert "od" not in d.elements[g]


def test_lienzo_coloca_pullup_y_drenador_abierto(page):
    c = page.canvas
    d, ins, o = _and_cableado()
    for k, eid in enumerate(d.elements):
        d.elements[eid]["x"], d.elements[eid]["y"] = 2 + 6 * (k % 4), 2 + 4 * (k // 4)
    c.set_design(d)
    od = next(k for k, e in d.elements.items() if e.get("od"))
    pu = next(k for k, e in d.elements.items() if e["type"] == "PULLUP")
    assert "OD" in c._label(od, d.elements[od]) and "VCC" in c._label(pu, d.elements[pu])
    page.btn_live.setChecked(True)
    assert c._label(o, d.elements[o]).endswith("= 1")             # todo a 0: ninguna tira
    c.live_inputs.update(dict.fromkeys(ins[:2], 1))
    c._update_live()
    assert c._label(o, d.elements[o]).endswith("= 0")
    nuevo = c.place("NAND_OD", 30, 2)
    assert nuevo and c.design.elements[nuevo].get("od") is True
    assert c.place("PULLUP", 30, 8)
    assert c.set_od(nuevo, False) and "od" not in c.design.elements[nuevo]
    for estilo in ("iec", "ansi"):
        c.set_style(estilo)
        c.grab()
