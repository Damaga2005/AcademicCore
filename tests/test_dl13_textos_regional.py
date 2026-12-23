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
from academic_core.ui.digital_karnaugh_view import CELDA
from academic_core.ui.regional import entrada, leyenda_separadores, numero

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

def _constantes(ficheros) -> set[str]:
    return {n.value for f in ficheros for n in ast.walk(ast.parse(f.read_text()))
            if isinstance(n, ast.Constant) and isinstance(n.value, str)}


#: los nombres que las vistas digitales muestran desde los registros del dominio y de la
#: aplicación (DL-13 corte 13): opciones, leyes, calculadoras, demos y plantillas. Los
#: nombres de los conceptos (`domain/digital/conceptos.py`) no están: se guardan en la base
#: académica como datos y no los muestra ninguna vista digital.
def _registros() -> dict[str, list[str]]:
    from academic_core.application import digital_calc as C
    from academic_core.application import digital_lab as L
    from academic_core.application import digital_lectura_imagen as LI
    from academic_core.application import digital_service as S
    from academic_core.domain.digital import generador as G
    from academic_core.domain.digital.boolean import laws
    from academic_core.domain.digital.seq import plantillas as SP
    out: dict[str, list[str]] = {}
    def add(grupo, textos):
        out.setdefault(grupo, [])
        for t in textos:
            if t and t not in out[grupo]:
                out[grupo].append(t)
    for nombre in ("OBJETIVOS", "FORMAS", "CRITERIOS_VISTA", "SINTESIS", "REALIZACIONES", "METODOS_EQUIV",
                   "MODELOS_RETARDO", "MODELOS_CARRERA", "NIVELES_PASO"):
        add("opcion", [lab for _k, lab in getattr(L, nombre)])
    add("opcion", [lab for _k, lab in LI.TIPOS])
    add("ley", [l.nombre for l in laws.LEYES])
    add("calc", list(C.GRUPOS))
    for c in C.CALCULADORAS:
        add("calc", [c.titulo, c.ayuda])
        for campo in c.campos:
            add("calc", [campo[1]])
            if len(campo) > 4 and campo[2] == "opcion":
                add("calc", [lab for _k, lab in campo[4]])
    for info, _f in S._DEMOS.values():
        add("demo", [info.title, info.description])
    add("fsm", list(SP.PLANTILLAS))
    from academic_core.application.digital_galeria import EJEMPLOS
    add("galeria", [e.titulo for e in EJEMPLOS])
    from academic_core.application import digital_ejercicios_seq as SQ
    add("ejercicio", list(G.PLANTILLAS.values()) + list(SQ.PLANTILLAS.values()))
    return out


def test_todo_nombre_de_los_registros_esta_en_el_catalogo():
    """Cada nombre que una vista toma de un registro y traduce con ``TX.tr`` en el
    momento de mostrarlo está en el catálogo (o es un símbolo, que no se traduce)."""
    faltan = [t for v in _registros().values() for t in v
              if not TX._SIMBOLO.fullmatch(t) and t not in set(TX.ES.values())]
    assert not faltan, faltan
    assert sum(len(v) for v in _registros().values()) > 250


def test_los_registros_se_traducen_al_mostrarse():
    TX.TEXTOS["prueba"] = {k: f"[{v}]" for k, v in TX.ES.items()}
    TX.usar("prueba")
    try:
        assert TX.tr("Mínimo de literales") == "[Mínimo de literales]"
        assert TX.tr("CRC-32") == "CRC-32"
    finally:
        TX.usar("es")
        del TX.TEXTOS["prueba"]


def _claves_usadas() -> set[str]:
    """Claves pedidas con ``TX.t("…")`` o escritas como texto (``avance.*``), y las de
    ``_MODULO``, que se piden por su texto español con ``TX.tr`` desde constantes de módulo."""
    usadas = set()
    for f in UI.glob("*.py"):
        usadas |= set(re.findall(r'TX\.t\("([a-z0-9_.]+)"', f.read_text()))
        usadas |= set(re.findall(r'"(avance\.[a-z_]+)"', f.read_text()))
    vistas = [f for f in UI.glob("*.py") if f.name != "textos_digital.py"]
    textos = _constantes(vistas)
    usadas |= {k for k, v in TX._MODULO.items() if v in textos}
    nombres = {t for v in _registros().values() for t in v}
    usadas |= {k for k, v in TX._DOMINIO.items() if v in nombres}
    usadas |= {k for k in TX.ES if k.startswith(("descripcion.", "diagnostico_fsm."))}
    usadas |= {k for k in TX.ES if k.startswith("mensaje.")}   # test_dl13_mensajes.py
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
    assert len(tabs) == 14 and all(t.startswith('TX.t("pestana.') for t in tabs), tabs


# -- inventario con trinquete ---------------------------------------------------------------

METODOS = {"setText", "setPlaceholderText", "setToolTip", "setAccessibleName", "addTab",
           "setWindowTitle", "addItem", "setPlainText", "setTitle", "setStatusTip", "emit"}
CLASES = {"QPushButton", "QLabel", "QCheckBox", "QGroupBox", "QRadioButton", "QAction"}
LETRA = re.compile(r"[A-Za-zÁÉÍÓÚáéíóúñÑ]{2,}")
#: Literales que quedan en las vistas digitales con el criterio de arriba (DL-13 corte 10):
#: no son texto para el usuario sino datos o símbolos (el dato de un elemento de una lista,
#: nombres de parámetros de temporización). Cualquier otro literal hace fallar la prueba.
NO_SON_TEXTO = {"sop", "pos", "iec", "ansi", "moore", "mealy", "indiferente", "inicial", "asc",
                "desc", "tpd", "tcd"}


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


VISTAS = sorted(UI.glob("digital_*.py")) + [UI / "logic_analyzer.py", UI / "waveform.py"]


def test_no_quedan_literales_de_texto_en_las_vistas():
    quedan = [x for f in VISTAS for x in _literales(ast.parse(f.read_text()))]
    print(f"\nliterales en las vistas digitales: {len(quedan)} (catálogo: {len(TX.ES)} claves)")
    assert set(quedan) <= NO_SON_TEXTO, f"texto fuera del catálogo (usa TX.t): {set(quedan) - NO_SON_TEXTO}"
    assert set(quedan) == NO_SON_TEXTO, f"sobran excepciones: {NO_SON_TEXTO - set(quedan)}"


def test_el_inventario_detecta_un_literal():
    arbol = ast.parse('b = QPushButton("Hola")\nb.setToolTip(f"{n} nodos")\nb.setText(TX.t("x"))')
    assert list(_literales(arbol)) == ["Hola", "f-string"]


# -- la página entera en otro «idioma» --------------------------------------------------------

#: sin minúsculas (cifras, signos, siglas: AND, CLK, 7 segmentos no), identificadores y
#: nombres propios de formatos: no se traducen
SIMBOLO = re.compile(r"[^a-záéíóúñ]*|[a-z0-9_./+-]+|Ctrl\+.*|LaTeX|one-hot|Markdown")
#: textos de componentes compartidos con otras páginas (fuera del alcance de DL-13) que
#: coinciden con alguna constante de las vistas digitales
#: hasta el corte 23, «Estado» y «Más acciones» (`ui/workspace.py`); desde el corte 24 la página
#: los pone en su idioma: ninguno
COMPARTIDOS: dict[str, str] = {}
#: mensajes que el dominio o la aplicación componen al vuelo y la vista muestra tal cual
#: (DL-13 corte 13): siguen fijos; traducirlos pide catalogar los mensajes del dominio
MENSAJES: dict[str, str] = {}
#: valor de un selector numérico con su sufijo traducido («600[ ms/evento]»)
CON_SUFIJO = re.compile(r"[0-9.,]+\[.*\]")
#: notación que no se traduce: tamaños de memoria y magnitudes con su unidad
NOTACION = {"1k × 4", "4k × 8", "τ (s)", "T_w (s)"}
#: contenido inicial de campos de entrada que el motor lee como datos (retardos de las
#: puertas, órdenes de la FIFO): traducirlo los estropearía
DATOS = {"inv=3 g1=2", "push 1, push 2, pop push 3, pop, pop"}
#: textos visibles que no cambian con el idioma y no son símbolos. Eran 106 en el corte 10
#: (nombres de los registros del dominio y de la aplicación); desde el corte 13 son solo
#: los de ``COMPARTIDOS`` y ``MENSAJES``; desde el corte 16, la descripción textual sale del
#: catálogo y también las cabeceras del diagnóstico de un diagrama; desde el corte 24, también
#: «Estado» y «Más acciones» de la cabecera común (la página los pone en su idioma): 0.
FIJOS_RESTANTES = 0


@pytest.fixture
def pagina_en_prueba(qapp, tmp_path, monkeypatch):
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path))
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.logic_analyzer import LogicAnalyzerPanel
    TX.TEXTOS["prueba"] = {k: f"[{v}]" for k, v in TX.ES.items()}
    TX.usar("prueba")
    try:
        core = AcademicApp(Settings.load())
        core.settings.ensure_dirs()
        p = LogicAnalyzerPanel(core)
        yield p
        p.close()
    finally:
        TX.usar("es")
        del TX.TEXTOS["prueba"]


def test_la_pagina_entera_lee_el_catalogo(pagina_en_prueba):
    """Con el español entre corchetes, todo texto visible de la página que salga de las
    vistas digitales cambia; los que no cambian vienen de fuera de las vistas."""
    from test_circuits_ci16_literales import textos_de
    vistos = set(textos_de(pagina_en_prueba))
    fijos = sorted(t for t in vistos if not t.startswith("[") and not SIMBOLO.fullmatch(t)
                   and t not in NOTACION and t not in DATOS and not CON_SUFIJO.fullmatch(t))
    print(f"\n{len(vistos)} textos visibles; fijos (no símbolos): {len(fijos)}")
    de_las_vistas = (set(fijos) & _constantes(VISTAS)) - set(COMPARTIDOS)
    assert not de_las_vistas, f"textos de las vistas que no pasan por el catálogo: {de_las_vistas}"
    assert sum(t.startswith("[") for t in vistos) > 500, "la página no se tradujo"
    assert set(fijos) <= set(COMPARTIDOS) | set(MENSAJES), fijos
    assert len(fijos) <= FIJOS_RESTANTES, fijos
    assert len(fijos) == FIJOS_RESTANTES, f"bajó a {len(fijos)}: actualiza FIJOS_RESTANTES"


def test_karnaugh_no_lee_el_numero_de_celda_del_texto_de_ayuda(qtbot):
    """Antes, «celdas seleccionadas» leía el número del tooltip «celda N»: con otro idioma
    dejaba de funcionar. Ahora va como dato del elemento."""
    TX.TEXTOS["prueba"] = {k: f"[{v}]" for k, v in TX.ES.items()}
    TX.usar("prueba")
    try:
        from academic_core.ui.digital_karnaugh_view import DigitalKarnaughView
        k = DigitalKarnaughView()
        qtbot.addWidget(k)
        k.entrada.setText("F(A,B,C) = Σm(1,3,5,7)")
        k.resolver()
        qtbot.waitUntil(lambda: not k.calculando(), timeout=10000)
        items = [k.tabla.item(r, c) for r in range(k.tabla.rowCount())
                 for c in range(k.tabla.columnCount())]
        items = [i for i in items if i is not None and i.data(CELDA) is not None]
        assert len(items) == 8
        for i in items[:3]:
            i.setSelected(True)
        assert k.celdas_seleccionadas() == sorted(int(i.data(CELDA)) for i in items[:3])
        assert all(i.toolTip().startswith("[") for i in items)
    finally:
        TX.usar("es")
        del TX.TEXTOS["prueba"]


#: frases (minúsculas y espacio) que quedan en las vistas fuera del catálogo, sin contar
#: docstrings, marcado SVG/HTML, claves de diccionario (alias que escribe el usuario) ni los
#: textos que ya están en el catálogo (constantes de módulo traducidas con ``tr``). Son
#: sobre todo trozos de textos armados con ``+`` o f-strings fuera de las llamadas de
#: interfaz. Solo puede bajar.
FRASES_RESTANTES = 0
#: con forma de frase, pero no son texto de la interfaz: contenido inicial de campos que el
#: motor lee como datos y un trozo de marcado SVG del fichero exportado.
FRASES_QUE_SON_DATOS = {"inv=3 g1=2", "push 1, push 2, pop push 3, pop, pop", " data-tipo="}
FRASE = re.compile(r"[a-záéíóúñ]{3,}.*\s|\s.*[a-záéíóúñ]{3,}")


def _frases_fuera_del_catalogo() -> list[str]:
    fuera = []
    catalogo = set(TX.ES.values())
    for f in VISTAS:
        arbol = ast.parse(f.read_text())
        excluidas = set()
        for n in ast.walk(arbol):
            if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.body \
                    and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant):
                excluidas.add(id(n.body[0].value))
            elif isinstance(n, ast.Dict):
                excluidas |= {id(k) for k in n.keys if k is not None}
        for n in ast.walk(arbol):
            if (isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in excluidas
                    and FRASE.search(n.value) and n.value not in catalogo
                    and n.value not in FRASES_QUE_SON_DATOS
                    and not n.value.lstrip().startswith("<") and '="' not in n.value):
                fuera.append(f"{f.name}:{n.lineno}: {n.value[:60]!r}")
    return fuera


def test_frases_fuera_del_catalogo_solo_bajan():
    fuera = _frases_fuera_del_catalogo()
    print(f"\nfrases fuera del catálogo en las vistas: {len(fuera)}")
    assert len(fuera) <= FRASES_RESTANTES, "\n".join(fuera)
    assert len(fuera) == FRASES_RESTANTES, f"bajó a {len(fuera)}: actualiza FRASES_RESTANTES"


# -- entradas con la coma decimal -----------------------------------------------------------

@pytest.mark.parametrize(("texto", "es", "en"), [
    ("0,5", "0.5", "0,5"),
    ("-12,25", "-12.25", "-12,25"),
    ("1.234,5", "1234.5", "1.234,5"),        # miles de la región y coma decimal
    ("12345,6", "12345.6", "12345,6"),
    ("2,5n", "2.5n", "2,5n"),                 # sufijo de unidad pegado: se queda
    ("0.5", "0.5", "0.5"),                    # el punto decimal vale siempre
    ("1.234", "1.234", "1.234"),              # sin coma: el punto es decimal, no miles
    ("1,2,3", "1,2,3", "1,2,3"),              # no es un número: tal cual
    ("1.23,4", "1.23,4", "1.23,4"),           # miles mal agrupados: tal cual
    ("Σm(1,2)", "Σm(1,2)", "Σm(1,2)"),
    ("", "", ""),
])
def test_entrada_con_la_coma_decimal_de_la_region(texto, es, en):
    assert entrada(texto, ES) == es
    assert entrada(texto, EN) == en


def test_el_editor_acepta_retardos_con_coma(en_espanol):
    from academic_core.application.digital_design import DigitalDesign
    from academic_core.ui.digital_editor import DigitalEditorView
    d = DigitalDesign()
    g = d.add_gate("NOT", 6, 2)
    v = DigitalEditorView(d)
    assert v.set_delay(g, "1,5/2,25")
    assert d.elements[g]["retardo"] == ["1.5", "2.25"]
    assert v.set_delay(g, "0.5")                  # y el punto, como siempre
    assert d.elements[g]["retardo"] == ["0.5", "0.5"]     # uno solo: tplh = tphl


def test_las_calculadoras_aceptan_la_coma_en_campos_de_un_numero(qapp, en_espanol):
    """Corte 10: con la región española, «0,1» da lo mismo que «0.1» en los campos de un
    número; en los de listas (palabras, bits, retardos por tipo) la coma no se toca."""
    from academic_core.application import digital_calc as D
    from academic_core.ui.digital_calc_view import DigitalCalcView
    v = DigitalCalcView()
    ids = {c.id: {campo[0] for campo in c.campos} for c in D.CALCULADORAS}
    for cid, campo in v.UN_NUMERO:                      # la lista nombra campos que existen
        assert campo in ids[cid], (cid, campo)
    casos = [("ieee_cod", "valor", "0,1", "0.1"), ("coma_fija", "valor", "0,1", "0.1"),
             ("fmax", "logica", "3,5ns", "3.5ns"), ("bus", "f", "1.234,5MHz", "1234.5MHz"),
             ("formato_fx", "minimo", "-128,87", "-128.87")]
    for cid, campo, con_coma, con_punto in casos:
        v.elegir(cid)
        v.widgets[campo].setText(con_coma)
        a = v.valores()
        assert a[campo] == con_punto
        v.widgets[campo].setText(con_punto)
        b = v.valores()
        assert D.calcular(cid, a).valor == D.calcular(cid, b).valor
    v.elegir("retardo")
    v.widgets["tiempos"].setText("AND=2,5 OR=2")
    assert v.valores()["tiempos"] == "AND=2.5 OR=2"     # corte 13: lista de pares
    v.widgets["tiempos"].setText("AND=2, OR=3")
    assert v.valores()["tiempos"] == "AND=2, OR=3"      # la coma que separa pares, igual


# -- coma decimal en listas y en los campos que faltaban (DL-13 corte 13) ----------------------

@pytest.mark.parametrize(("texto", "es"), [
    ("AND=2,5 OR=3", "AND=2.5 OR=3"),
    ("not1=1,5/2,25", "not1=1.5/2.25"),            # tplh/tphl
    ("and1=2, not1=3/5", "and1=2, not1=3/5"),       # la coma que separa pares no cambia
    ("and1=2,not1=3", "and1=2,not1=3"),
    ("AND=2,5,OR=3", "AND=2.5,OR=3"),
    ("CLK=0/2,5@5", "CLK=0/2.5@5"),                 # fases: subida/bajada@periodo
    ("A: CLK min=-1,5 max=3 [bajada]", "A: CLK min=-1.5 max=3 [bajada]"),
    ("tau=0,2 t0=1,5 intervalo=10", "tau=0.2 t0=1.5 intervalo=10"),
    ("AND=2.5 OR=3", "AND=2.5 OR=3"),               # el punto vale siempre
    ("", ""),
])
def test_pares_con_la_coma_decimal_de_la_region(texto, es):
    from academic_core.ui.regional import entrada_pares
    assert entrada_pares(texto, ES) == es
    assert entrada_pares(texto, EN) == texto        # con punto decimal no se toca


@pytest.mark.parametrize(("texto", "es"), [
    ("9,9; 30,5", "9.9 30.5"),
    ("1;2,5", "1 2.5"),
    ("9.9, 30.5", "9.9, 30.5"),                     # sin «;» la coma separa, como siempre
    ("1,2", "1,2"),                                 # ambiguo: no se reinterpreta
    ("1; x", "1 x"),                                # lo que no es número, al motor
])
def test_lista_con_la_coma_decimal_si_se_separa_con_punto_y_coma(texto, es):
    from academic_core.ui.regional import entrada_lista
    assert entrada_lista(texto, ES) == es
    assert entrada_lista(texto, EN) == texto


def test_lista_con_coma_da_lo_mismo_que_con_punto(en_espanol):
    from academic_core.application import digital_seq as Q
    from academic_core.ui.regional import entrada_lista
    args = ("0", None, "10", "5", "2", "1", "1")
    con_coma = Q.sincronizador(*args[:1], entrada_lista("9,9; 30,5"), *args[2:])
    con_punto = Q.sincronizador(*args[:1], "9.9, 30.5", *args[2:])
    assert con_coma == con_punto


def test_comprobar_y_paso_a_paso_aceptan_la_coma(qtbot, en_espanol, monkeypatch):
    """Los campos de retardo, tcd y «hasta» de «Comprobar» y «Paso a paso», y los retardos
    por puerta, llegan al motor con punto."""
    from academic_core.application import digital_lab
    from academic_core.application.digital_design import DigitalDesign
    from academic_core.ui.digital_check_view import DigitalCheckView
    from academic_core.ui.digital_step_view import DigitalStepView
    d = DigitalDesign()
    vistos = []
    monkeypatch.setattr(digital_lab, "simular_con_retardos",
                        lambda *a: vistos.append(("sim", a[1], a[3], a[5], a[6])) or 1 / 0)
    monkeypatch.setattr(digital_lab, "guardar_retardos",
                        lambda _d, t: vistos.append(("guardar", t)) or 0)
    monkeypatch.setattr(digital_lab, "preparar_paso_a_paso",
                        lambda *a: vistos.append(("paso", a[1], a[3], a[5])) or 1 / 0)
    c = DigitalCheckView(diseno=lambda: d)
    qtbot.addWidget(c)
    c.retardo.setText("1,5")
    c.tcd.setText("0,5")
    c.hasta.setText("20,25")
    c.por_puerta.setText("and1=2,5, not1=1,5/2")
    try:
        c.simular()
    except ZeroDivisionError:
        pass
    c.guardar_retardos()
    s = DigitalStepView(diseno=lambda: d)
    qtbot.addWidget(s)
    s.retardo.setText("2,5")
    s.tcd.setText("1,25")
    s.hasta.setText("7,5")
    try:
        s.preparar()
    except ZeroDivisionError:
        pass
    assert ("sim", "1.5", "0.5", "20.25", "and1=2.5, not1=1.5/2") in vistos
    assert ("guardar", "and1=2.5, not1=1.5/2") in vistos
    assert ("paso", "2.5", "1.25", "7.5") in vistos


def test_calculadora_de_retardos_con_coma_da_lo_mismo(qapp, en_espanol):
    from academic_core.application import digital_calc as D
    from academic_core.application.digital_galeria import ejemplo
    from academic_core.ui.digital_calc_view import DigitalCalcView
    d = ejemplo("sumador_completo")
    v = DigitalCalcView(diseno=lambda: d)
    v.elegir("retardo")
    v.widgets["tiempos"].setText("AND=2,5 OR=1,5 XOR=3")
    con_coma = v.valores()
    v.widgets["tiempos"].setText("AND=2.5 OR=1.5 XOR=3")
    con_punto = v.valores()
    assert con_coma == con_punto
    assert D.calcular("retardo", con_coma, d).valor == D.calcular("retardo", con_punto, d).valor
    v.widgets["estable"].setText("1,5")
    assert v.valores()["estable"] == "1.5"


def test_la_descripcion_del_circuito_sale_del_catalogo():
    """DL-13 corte 16: el dominio define las plantillas en español; el catálogo las lleva y
    ``textos_descripcion`` da las del idioma en uso. Con el idioma de prueba, cada trozo de la
    descripción y del resumen cambia, y en español sale lo mismo que el dominio por sí solo."""
    from academic_core.application.digital_galeria import ejemplo
    from academic_core.domain.digital import descripcion as D
    d = ejemplo("semisumador")
    assert TX.textos_descripcion() == D.TEXTOS
    assert D.describir(d.elements, d.wires, textos=TX.textos_descripcion()) == D.describir(
        d.elements, d.wires)
    TX.TEXTOS["prueba"] = {k: f"[{v}]" for k, v in TX.ES.items()}
    TX.usar("prueba")
    try:
        t = TX.textos_descripcion()
        assert D.resumen({}, [], t) == "[Circuito vacío.]"
        r = D.resumen(d.elements, d.wires, t)
        assert r.startswith("[Circuito con [6 elementos]") and "[2 puertas]" in r, r
        lineas = D.describir(d.elements, d.wires, {"A": 1, "B": "X"}.get, t)
        assert all(x.startswith("[") and x.endswith("]") for x in lineas), lineas
        assert any("[X, desconocido]" in x for x in lineas), lineas
    finally:
        TX.usar("es")
        del TX.TEXTOS["prueba"]
