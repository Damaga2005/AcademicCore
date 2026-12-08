"""DL-13 (§16.2): cadenas centralizadas y números con el formato de la región.

- ``ui/regional.numero``: separadores de la región, **exacto** (sin ``float`` ni redondeo),
  solo en la presentación. Aplicado a los ejes de tiempo del analizador y de la onda de
  cinco valores, a la columna de tiempo de la tabla de transiciones y al resumen
  accesible de la onda. Los datos (``inspect``, ficheros) siguen con punto.
- ``ui/textos_digital``: catálogo por clave, con idiomas intercambiables. Migración
  **parcial**: los títulos de las pestañas y los textos de DL-13 (cálculo en segundo
  plano, descripción y leyenda del editor).

Inventario con trinquete: los literales que quedan en las vistas digitales se cuentan con
un criterio fijo (``_literales``) y la cifra solo puede bajar. Ese criterio no ve todos
los textos (p. ej. los que se arman en el dominio o en tablas de datos): es un indicador,
no un recuento exacto.
"""
from __future__ import annotations

import ast
import os
import pathlib
import re
from decimal import Decimal
from fractions import Fraction

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PySide6")
from PySide6.QtCore import QLocale

from academic_core.ui import textos_digital as TX
from academic_core.ui.regional import leyenda_separadores, numero

ES = QLocale(QLocale.Language.Spanish, QLocale.Country.Spain)
EN = QLocale(QLocale.Language.English, QLocale.Country.UnitedStates)
UI = pathlib.Path(__file__).resolve().parents[1] / "src" / "academic_core" / "ui"


@pytest.fixture
def en_espanol():
    antes = QLocale()
    QLocale.setDefault(ES)
    yield
    QLocale.setDefault(antes)


# -- números ------------------------------------------------------------------------------

@pytest.mark.parametrize(("valor", "es", "en"), [
    (0, "0", "0"),
    (1234, "1234", "1,234"),
    (12345, "12.345", "12,345"),
    (-1234567, "-1.234.567", "-1,234,567"),
    (Decimal("0.5"), "0,5", "0.5"),
    (Decimal("-12345.250"), "-12.345,250", "-12,345.250"),   # ceros que se dieron: se quedan
    ("2.5", "2,5", "2.5"),
    ("-0.000001", "-0,000001", "-0.000001"),
    (0.1, "0,1", "0.1"),                                     # no 0,1000000000000000055…
    (Decimal("1E+3"), "1000", "1,000"),
    (Fraction(4, 2), "2", "2"),
    (Fraction(1, 3), "1/3", "1/3"),
    (True, "1", "1"),
    ("X", "X", "X"),                                         # lo que no es número, igual
    ("1e3", "1e3", "1e3"),
    ("1.2.3", "1.2.3", "1.2.3"),
])
def test_numero_exacto_con_los_separadores_de_la_region(valor, es, en):
    assert numero(valor, ES) == es
    assert numero(valor, EN) == en


def test_numero_de_muchas_cifras_no_pierde_ninguna():
    n = Decimal("123456789012345678901234.000000000000000000001")
    assert numero(n, ES).replace(".", "").replace(",", ".") == format(n, "f").replace(".", ".")
    assert numero(n, ES).endswith(",000000000000000000001")


def test_leyenda():
    assert leyenda_separadores(ES) == "coma decimal"
    assert leyenda_separadores(EN) == "punto decimal"


def _vista_de_captura():
    from academic_core.application.digital_service import capture_view
    from academic_core.domain.circuits.digital import (
        CaptureConfig,
        DigitalCircuit,
        DigitalComponent,
        DigitalProbe,
        DigitalSimulator,
        GateKind,
        LogicAnalyzer,
        LogicState,
        ToggleStimulus,
    )
    c = DigitalCircuit()
    for x in ("A", "B"):
        c.add_net(x, LogicState.LOW)
    c.add_component(DigitalComponent("g1", GateKind.NOT, ("A",), "B"))
    c.add_stimulus(ToggleStimulus("tA", "A", LogicState.HIGH, Decimal(0), Decimal("0.5"), 5))
    c.add_probe(DigitalProbe("ch_A", "A"))
    c.add_probe(DigitalProbe("ch_B", "B"))
    sim = DigitalSimulator(c)
    sim.run()
    res = LogicAnalyzer().analyze(sim.trace(), CaptureConfig(("ch_A", "ch_B"), Decimal(0),
                                                             Decimal("2.5")))
    return capture_view(res, "prueba")


def test_ejes_de_tiempo_con_la_region(en_espanol):
    from academic_core.ui.waveform import layout_waveform
    textos = [t for _x, t in layout_waveform(_vista_de_captura(), 900).ticks]
    assert any("," in t for t in textos) and not any("." in t for t in textos), textos


def test_ejes_sin_region_siguen_con_punto():
    antes = QLocale()
    QLocale.setDefault(QLocale.c())
    try:
        from academic_core.ui.waveform import layout_waveform
        textos = [t for _x, t in layout_waveform(_vista_de_captura(), 900).ticks]
    finally:
        QLocale.setDefault(antes)
    assert any("." in t for t in textos) and not any("," in t for t in textos), textos


def test_onda5_resumen_con_la_region(en_espanol, qtbot):
    from types import SimpleNamespace

    from academic_core.ui.digital_onda5 import OndaWidget
    w = OndaWidget()
    qtbot.addWidget(w)
    traza = SimpleNamespace(iniciales={"y": "0"}, fin=Decimal("2.5"),
                            cambios={"y": [("0.5", "1"), ("1.25", "Z")]})
    w.set_traza(traza, [("Y", "y")])
    assert w.resumen() == "Y: 0 de 0 a 0,5, 1 de 0,5 a 1,25, Z de 1,25 a 2,5"
    assert w.accessibleDescription() == w.resumen()


# -- catálogo -----------------------------------------------------------------------------

def _claves_usadas() -> set[str]:
    usadas = set()
    for f in UI.glob("*.py"):
        usadas |= set(re.findall(r'TX\.t\("([a-z_.]+)"', f.read_text()))
        usadas |= set(re.findall(r'"(avance\.[a-z_]+)"', f.read_text()))
    return usadas


def test_toda_clave_usada_existe_y_ninguna_sobra():
    usadas = _claves_usadas()
    assert usadas, "no se encontró ninguna llamada al catálogo"
    assert not usadas - set(TX.ES), usadas - set(TX.ES)
    assert not set(TX.ES) - usadas, f"claves sin usar: {set(TX.ES) - usadas}"


def test_campos_de_formato():
    assert TX.t("calculo.avance", que="x") == "Calculando… x (se puede cancelar)"
    assert TX.t("avance.qm", k=7) == "7 nodos en la búsqueda del mínimo"
    with pytest.raises(KeyError):
        TX.t("no.existe")


def test_un_idioma_incompleto_no_se_puede_usar():
    TX.TEXTOS["xx"] = {"pestana.captura": "Capture"}
    try:
        with pytest.raises(KeyError, match="le faltan"):
            TX.usar("xx")
        assert TX.idioma() == "es"
        with pytest.raises(KeyError):
            TX.usar("zz")
    finally:
        del TX.TEXTOS["xx"]


def test_la_interfaz_lee_el_catalogo(qtbot):
    """Con otro «idioma» (el español entre corchetes), lo migrado cambia: no está fijo en
    el código."""
    TX.TEXTOS["prueba"] = {k: f"[{v}]" for k, v in TX.ES.items()}
    try:
        TX.usar("prueba")
        from academic_core.ui.digital_boolean_view import DigitalBooleanView
        from academic_core.ui.digital_karnaugh_view import DigitalKarnaughView
        b, k = DigitalBooleanView(), DigitalKarnaughView()
        qtbot.addWidget(b)
        qtbot.addWidget(k)
        assert b.btn_cancelar.text() == "[Cancelar]"
        assert b.btn_cancelar.accessibleName() == "[Cancelar la simplificación]"
        assert k.btn_multi_cancelar.accessibleName() == "[Cancelar la multisalida]"
        from academic_core.application.digital_service import DigitalAnalysisService
        from academic_core.ui.digital_editor import DigitalEditorPage
        p = DigitalEditorPage(DigitalAnalysisService())
        qtbot.addWidget(p)
        i = p.side.indexOf(p.descripcion)
        assert p.side.tabText(i) == "[Descripción]"
        assert p.canvas.LEYENDA_VALORES.startswith("[En vivo")
    finally:
        TX.usar("es")
        del TX.TEXTOS["prueba"]


def test_titulos_de_las_pestanas_del_catalogo():
    src = (UI / "logic_analyzer.py").read_text()
    tabs = re.findall(r"self\.tabs\.addTab\([^,]+, ([^)]+)\)", src)
    assert len(tabs) == 12 and all(t.startswith('TX.t("pestana.') for t in tabs), tabs


# -- inventario con trinquete ---------------------------------------------------------------

METODOS = {"setText", "setPlaceholderText", "setToolTip", "setAccessibleName", "addTab",
           "setWindowTitle", "addItem", "setPlainText", "setTitle", "setStatusTip", "emit"}
CLASES = {"QPushButton", "QLabel", "QCheckBox", "QGroupBox", "QRadioButton", "QAction"}
LETRA = re.compile(r"[A-Za-zÁÉÍÓÚáéíóúñÑ]{2,}")
#: Literales de texto que quedan en las vistas digitales (DL-13 corte 7). Solo puede bajar:
#: si baja, pon aquí la cifra nueva; si sube, el texto nuevo va al catálogo.
LITERALES_RESTANTES = 551


def _literales(arbol):
    for n in ast.walk(arbol):
        if not isinstance(n, ast.Call):
            continue
        f = n.func
        nombre = f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else ""
        if nombre not in METODOS and nombre not in CLASES:
            continue
        for a in n.args:
            if isinstance(a, ast.Constant) and isinstance(a.value, str) and LETRA.search(a.value):
                yield a.value
            elif isinstance(a, ast.JoinedStr) and any(
                    isinstance(v, ast.Constant) and LETRA.search(str(v.value)) for v in a.values):
                yield "f-string"


def test_literales_restantes_solo_bajan():
    ficheros = sorted(UI.glob("digital_*.py")) + [UI / "logic_analyzer.py", UI / "waveform.py"]
    n = sum(1 for f in ficheros for _ in _literales(ast.parse(f.read_text())))
    print(f"\nliterales de texto en las vistas digitales: {n} (catálogo: {len(TX.ES)} claves)")
    assert n <= LITERALES_RESTANTES, "texto nuevo fuera del catálogo: usa TX.t(…)"
    assert n == LITERALES_RESTANTES, f"bajó a {n}: actualiza LITERALES_RESTANTES"


def test_el_inventario_detecta_un_literal():
    arbol = ast.parse('b = QPushButton("Hola")\nb.setToolTip(f"{n} nodos")\nb.setText(TX.t("x"))')
    assert list(_literales(arbol)) == ["Hola", "f-string"]
