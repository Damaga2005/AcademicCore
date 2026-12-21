"""DL-13 (§16.1): descripción textual del circuito y valores no solo por color.

- ``domain/digital/descripcion.py``: una línea por elemento con sus entradas (de dónde)
  y sus salidas (adónde), en el formato de §16.1; en vivo, lo que vale cada señal.
- Editor: pestaña lateral «Descripción» (texto navegable, nombre accesible), atajo
  Ctrl+Mayús+D, y el resumen como descripción accesible del lienzo.
- Cables: 1 grueso, 0 fino, X raya y punto, Z discontinuo; en el dibujo detallado, el
  valor escrito junto al cable.

Comprobación cruzada (no con el mismo código que describe): para cada cable de los 9
ejemplos de la galería, la línea del destino nombra el origen y la del origen nombra el
destino; los pines sin cable se dicen «sin conectar».

No prueba: el uso con un lector de pantalla real (NVDA, Orca), que el texto se lea bien
en voz alta, ni la legibilidad de los trazos en un monitor concreto.
"""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from academic_core.application.digital_design import DigitalDesign
from academic_core.application.digital_galeria import EJEMPLOS, ejemplo
from academic_core.domain.digital import descripcion as D
from academic_core.domain.digital import esquema as E


def _diseno(eid: str) -> DigitalDesign:
    d = ejemplo(eid)
    return getattr(d, "diseno", d)


# -- dominio -----------------------------------------------------------------------------

def test_formato_de_la_especificacion():
    d = _diseno("semisumador")
    lineas = D.describir(d.elements, d.wires)
    assert "Puerta AND «and1»: entrada 0 desde «A», entrada 1 desde «B»; salida a «Co»." in lineas
    assert "Entrada «A»: salida a «xor1» entrada 0, «and1» entrada 0." in lineas
    assert "Salida «S»: entrada desde «xor1»." in lineas
    assert len(lineas) == len(d.elements)
    assert D.resumen(d.elements, d.wires) == ("Circuito con 6 elementos (2 entradas, 2 "
                                             "salidas, 2 puertas) y 6 conexiones.")


@pytest.mark.parametrize("ej", [e.id for e in EJEMPLOS])
def test_cada_cable_aparece_en_los_dos_extremos(ej):
    d = _diseno(ej)
    lineas = dict(zip(d.elements, D.describir(d.elements, d.wires), strict=True))
    for s, dst, p in d.wires:
        base = s.partition(".")[0]
        assert f"desde {D.nombre_salida(d.elements, s)}" in lineas[dst], (s, dst, p)
        assert f"«{dst}»" in lineas[base], (s, dst, p)
    conectados = {(dst, p) for _s, dst, p in d.wires}
    for eid, e in d.elements.items():
        sueltos = [p for p in range(E.num_pines(e)) if (eid, p) not in conectados]
        if e["type"] != E.LABEL:
            assert lineas[eid].count("sin conectar") >= len(sueltos), eid


def test_todos_los_tipos_tienen_nombre_propio():
    d = DigitalDesign()
    for k in ("INPUT", "OUTPUT", "LED", "SEG7D", "CONST0", "CONST1", "AND", "OR", "NOT", "XOR", "NOR", "XNOR",
              "BUFIF1", "BUFIF0", "DFF", "TFF", "JKFF", "SRFF", "DLATCH", "PULLUP", "LABEL",
              "NOTE", "SPLIT", "JOIN", "NAND_OD"):
        d.add(k)
    d.add_msi("RCA", {"n": 4})
    sub = DigitalDesign("dentro")
    sub.connect(sub.add_input(), sub.add_output(), 0)
    d.add_sub(sub)
    tipos = {e["type"] for e in d.elements.values()}
    for eid, e in d.elements.items():
        n = D.nombre(eid, e)
        assert not n.startswith("Elemento"), (eid, e["type"])
        assert f"«{eid}»" in n
    faltan = set(E.TIPOS) - tipos
    assert not faltan, faltan
    lineas = dict(zip(d.elements, D.describir(d.elements, d.wires), strict=True))
    ff = next(i for i, e in d.elements.items() if e["type"] == "DFF")
    assert "D sin conectar, CLK sin conectar" in lineas[ff]
    la = next(i for i, e in d.elements.items() if e["type"] == "DLATCH")
    assert "EN sin conectar" in lineas[la]
    tb = next(i for i, e in d.elements.items() if e["type"] == "BUFIF0")
    assert "habilitado a nivel bajo" in lineas[tb] and "habilitación sin conectar" in lineas[tb]


def test_valores_en_palabras():
    assert [D.texto_valor(v) for v in (0, 1, True, 10, "X", "Z", "U", "?", None)] == [
        "0", "1", "1", "Ah (10)", "X, desconocido", "Z, en alta impedancia",
        "U, sin inicializar", "desconocido", None]
    d = _diseno("semisumador")
    vals = {"A": 1, "B": "X", "xor1": "X", "and1": "X"}
    lineas = D.describir(d.elements, d.wires, vals.get)
    assert "Entrada «A»: salida a «xor1» entrada 0, «and1» entrada 0; vale 1." in lineas
    assert ("Puerta XOR «xor1»: entrada 0 desde «A» (vale 1), entrada 1 desde «B» "
            "(vale X, desconocido); salida a «S»; vale X, desconocido.") in lineas


def test_vacio():
    assert D.resumen({}, []) == "Circuito vacío."
    assert D.describir({}, []) == ()


# -- interfaz ----------------------------------------------------------------------------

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


def test_pestana_atajo_y_descripcion_accesible(page, qtbot):
    from PySide6.QtCore import Qt
    page.load_example("semisumador")
    c = page.canvas
    assert c.accessibleDescription() == D.resumen(c.design.elements, c.design.wires)
    assert page.descripcion.accessibleName() == "Descripción textual del circuito"
    assert page.descripcion.isReadOnly()
    qtbot.keyClick(page, Qt.Key.Key_D, Qt.KeyboardModifier.ControlModifier |
                   Qt.KeyboardModifier.ShiftModifier)
    assert page.side.currentWidget() is page.descripcion
    assert page.descripcion.hasFocus()
    texto = page.descripcion.toPlainText()
    assert texto == page.texto_descripcion()
    assert "Puerta AND «and1»: entrada 0 desde «A», entrada 1 desde «B»; salida a «Co»." in texto
    page.load_example("mux2")                         # visible: se rehace al cambiar
    assert "«not1»" in page.descripcion.toPlainText()
    assert c.accessibleDescription().startswith("Circuito con ")


def test_en_vivo_dice_los_valores(page):
    page.load_example("semisumador")
    page.side.setCurrentWidget(page.descripcion)
    page.btn_live.setChecked(True)
    c = page.canvas
    c.live_inputs.update({"A": 1, "B": 1})
    c._update_live()
    texto = page.descripcion.toPlainText()
    assert "Modo en vivo" in texto
    assert "Puerta AND «and1»: entrada 0 desde «A» (vale 1), entrada 1 desde «B» (vale 1); " \
           "salida a «Co»; vale 1." in texto
    assert "Puerta XOR «xor1»" in texto and "vale 0." in texto
    assert c.LEYENDA_VALORES in page.hint.text()


def test_cero_uno_x_z_se_distinguen_sin_color(page, monkeypatch):
    """Quitando el color, el trazo (grosor y patrón) y el texto bastan para distinguirlos."""
    from PySide6.QtGui import QColor
    page.load_example("semisumador")
    c = page.canvas
    ink, accent, muted = QColor("black"), QColor("blue"), QColor("gray")
    from academic_core.ui.theme import current_tokens
    tk = current_tokens()
    formas, textos = {}, {}
    for v in (0, 1, "X", "Z"):
        monkeypatch.setattr(c, "live_value", lambda _r, v=v: v)
        _col, ancho, estilo, _raro, val = c._estilo_cable("A", "xor1", ink, accent, muted, tk)
        formas[v] = (round(ancho, 2), estilo)
        textos[v] = c.etiqueta_valor("A", val)
    assert len(set(formas.values())) == 4, formas
    assert textos == {0: "0", 1: "1", "X": "X", "Z": "Z"}
    assert formas[1][0] > formas[0][0]                 # 1 más grueso que 0


def test_un_bus_escribe_su_valor(page, monkeypatch):
    page.load_example("sumador4")
    c = page.canvas
    monkeypatch.setattr(c, "live_value", lambda _r: 10)
    assert c.etiqueta_valor("A", 10) == "Ah"
    assert c.etiqueta_valor("A", None) is None
