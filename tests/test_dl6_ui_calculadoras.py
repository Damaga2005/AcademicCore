"""DL-6: fachada de las calculadoras y pestaña «Calculadoras» (PySide6 offscreen)."""

from __future__ import annotations

import pytest

from academic_core.application import digital_calc as D
from academic_core.application.digital_galeria import ejemplo
from academic_core.errors import ValidationError

pytest.importorskip("PySide6")
import itertools

from PySide6.QtWidgets import QApplication

from academic_core.ui.digital_calc_view import DigitalCalcView


def test_todas_las_calculadoras_funcionan_con_sus_valores_por_defecto():
    dis = ejemplo("sumador4")
    for c in D.CALCULADORAS:
        r = D.calcular(c.id, {}, dis if c.circuito else None)
        assert r.verificado is True, (c.id, r.sello)
        assert r.valor and isinstance(r.pasos, list)
    with pytest.raises(ValidationError):
        D.calcular("costes", {})
    with pytest.raises(ValidationError):
        D.calcular("nada", {})
    assert set(D.GRUPOS) >= {"Números", "Enteros con signo", "Códigos", "Coma fija y flotante"}


def test_historial_y_envios():
    h = D.Historial(limite=2)
    for v in ("1", "2", "3"):
        h.anota("bases", {"numero": v}, D.calcular("bases", {"numero": v}))
    assert len(h.entradas) == 2 and "Conversor de bases" in h.texto()
    r = D.calcular("codificar", {"valor": "-21", "bits": 6})
    assert D.bits_para_circuito(r) == "101011"
    r = D.calcular("convertir", {"expr": "A + B", "destino": "nand"})
    assert D.expresion_para_algebra("convertir", r)
    assert D.expresion_para_algebra("convertir", D.calcular("convertir", {"destino": "suma"})) is None


def test_pestana(qtbot):
    v = DigitalCalcView(diseno=lambda: ejemplo("sumador4"))
    qtbot.addWidget(v)
    v.elegir("suma_c2")
    assert v.cid == "suma_c2" and "a" in v.widgets
    v.poner({"a": "0xB3", "b": "0xB1", "bits": 8})
    v.calcular()
    assert "desbordamiento" in v.sello.text() and v.ultimo.datos["V"] == 1
    assert v.hist.count() == 1 and v.btn_circuito.isEnabled()
    seen = []
    v.enviar_bits.connect(seen.append)
    v._al_circuito()
    assert seen == ["01100100"]
    v.copiar()
    assert "0x64" in QApplication.clipboard().text()
    v.elegir("costes")
    v.calcular()
    assert "20 puertas" in v.valor.text()
    v.elegir("bases")
    v.poner({"numero": "12", "origen": 2})
    v.calcular()
    assert v.sello.text().startswith("✘")
    v._recupera(v.hist.item(0))
    assert v.cid == "suma_c2" and v.widgets["a"].text() == "0xB3"
    e = []
    v.elegir("convertir")
    v.enviar_expr.connect(e.append)
    v.calcular()
    assert v.btn_algebra.isEnabled()
    v._al_algebra()
    assert e == [v.valor.text()]


def test_integracion_en_logica_digital(qtbot, tmp_path, monkeypatch):
    from academic_core.app import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.main_window import AcademicMainWindow
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "data"))
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    win = AcademicMainWindow(core)
    qtbot.addWidget(win)
    panel = win.logic_analyzer_panel
    panel.calc.elegir("codificar")
    panel.calc.poner({"valor": "-21", "bits": 6})
    panel.calc.calcular()
    antes = len(panel.editor.canvas.design.elements)
    panel.calc._al_circuito()                      # bits → entrada con patrón en el editor
    nuevos = [e for e in panel.editor.canvas.design.elements.values() if e["type"] == "INPUT"]
    assert len(panel.editor.canvas.design.elements) == antes + 1
    assert nuevos[-1]["mode"] == "pattern" and nuevos[-1]["states"] == "HLHLHH"
    assert panel.tabs.currentWidget() is panel.editor
    panel.calc.elegir("convertir")
    panel.calc.poner({"expr": "A + B", "destino": "sop"})
    panel.calc.calcular()
    panel.calc._al_algebra()
    assert panel.tabs.currentWidget() is panel.algebra and panel.algebra.entrada.text()


def test_forma_de_onda_dibujada_y_formato_libre(qtbot):
    from PySide6.QtGui import QColor
    v = DigitalCalcView()
    qtbot.addWidget(v)
    v.resize(900, 600)
    v.show()
    v.elegir("linea")
    v.poner({"bits": "1011", "codigo": "manchester"})
    v.calcular()
    assert v.onda.isVisible() and v.onda.bits == [1, 0, 1, 1]
    assert v.onda.niveles == v.ultimo.datos["niveles"] == [-1, 1, 1, -1, -1, 1, -1, 1]
    pts = v.onda.puntos()
    ys = sorted({round(p.y()) for p in pts})
    assert len(ys) == 2                                   # dos niveles, Manchester
    # cada transición es un segmento vertical; Manchester tiene una a mitad de cada bit
    xs_v = [a.x() for a, b in itertools.pairwise(pts) if a.x() == b.x() and a.y() != b.y()]
    w = (v.onda.width() - 2 * v.onda.MARGEN) / 8
    mitades = [v.onda.MARGEN + (2 * k + 1) * w for k in range(4)]
    assert all(any(abs(x - m) < 1e-6 for x in xs_v) for m in mitades)
    assert len(xs_v) == 5          # 4 a mitad de bit + la frontera entre el 3.º y el 4.º (1→1)
    img = v.onda.grab().toImage()
    trazo = v.onda.palette().highlight().color()
    hay = sum(1 for x in range(0, img.width(), 2) for y in range(img.height())
              if QColor(img.pixel(x, y)) == trazo)
    assert hay > 50                                       # la línea se pinta de verdad
    v.poner({"codigo": "ami", "bits": "1101"})
    v.calcular()
    assert len({round(p.y()) for p in v.onda.puntos()}) == 3   # +, 0, −
    v.elegir("bases")
    assert not v.onda.isVisible()
    v.elegir("ieee_dec")
    v.poner({"bits": "0xA8", "formato": "e3m4"})
    assert v.valores()["formato"] == "e3m4"
    v.calcular()
    assert v.valor.text() == "-0.75" and v.sello.text().startswith("✔")
