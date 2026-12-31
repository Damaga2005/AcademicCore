# SPDX-License-Identifier: MIT
"""DL-13 corte 14: privacidad (sin red), entradas hostiles y fuentes escalables (§16.1, §17).

Los tres puntos que la matriz tenía como «no auditados». Cada prueba nombra lo que mira; lo
que no mira está en ``docs/labs/DIGITAL_DL13_MATRIX.md`` §3.14.
"""

from __future__ import annotations

import ast
import dataclasses
import json
import socket
import struct
import subprocess
import time
import zlib
from pathlib import Path

import pytest

from academic_core.errors import AcademicCoreError

SRC = Path(__file__).resolve().parents[1] / "src" / "academic_core"

# -- entradas hostiles --------------------------------------------------------------------------

PROFUNDO_LISTA = "[" * 200_000 + "]" * 200_000
PROFUNDO_OBJETO = '{"a":' * 50_000 + "1" + "}" * 50_000
HOSTILES = {
    "vacio": "",
    "nul": "\x00" * 1000,
    "lista_profunda": PROFUNDO_LISTA,
    "objeto_profundo": PROFUNDO_OBJETO,
    "enorme": "A" * 5_000_000,
    "latin1": "\xff\xfe\xfa" * 1000,
    "numero_enorme": '{"version": 1e999999, "elements": {}}',
    "tipos_cambiados": '{"elements": [1,2,3], "wires": "x"}',
    "lista": "[1,2,3]",
}
#: cada caso tiene que terminar en este tiempo (s): ninguno debe colgar la app
PLAZO = 5


def _entradas():
    from academic_core.application import digital_intercambio as I
    from academic_core.application import digital_marca_imagen as M
    from academic_core.application.digital_design import DigitalDesign
    from academic_core.application.digital_seq import Diagrama
    from academic_core.application.digital_service import DigitalAnalysisService
    from academic_core.domain.digital.digital2 import motor
    return {
        "diseño (abrir archivo)": DigitalDesign.from_json,
        "BLIF": I.blif_a_diseno,
        "PLA": I.pla_a_tabla,
        "CSV": I.csv_a_tabla,
        "traza del analizador": DigitalAnalysisService().load_trace,
        "marca de imagen": M.leer,
        "diagrama de estados": Diagrama.desde_json,
        "traza de 5 valores": motor.Traza.desde_json,
        "circuito de 5 valores": motor.circuito_desde_json,
    }


@pytest.mark.parametrize("entrada", [
    "diseño (abrir archivo)", "BLIF", "PLA", "CSV", "traza del analizador", "marca de imagen",
    "diagrama de estados", "traza de 5 valores", "circuito de 5 valores"])
@pytest.mark.parametrize("caso", list(HOSTILES))
def test_entrada_hostil_falla_cerrada(entrada, caso):
    """Devuelve algo o da un error de la app (``AcademicCoreError``); nunca otra excepción
    (``RecursionError``, ``JSONDecodeError``…) y nunca tarda más de ``PLAZO``."""
    fn = _entradas()[entrada]
    t = time.perf_counter()
    try:
        fn(HOSTILES[caso])
    except AcademicCoreError:
        pass
    assert time.perf_counter() - t < PLAZO


def test_el_json_profundo_ya_no_tumba_el_diseno():
    """Defecto encontrado: ``json.loads`` lanzaba ``RecursionError`` con 200 000 «[», que no
    es ``ValueError`` y se escapaba del ``except`` de ``from_json``."""
    from academic_core.application.digital_design import DigitalDesign
    with pytest.raises(AcademicCoreError):
        DigitalDesign.from_json(PROFUNDO_LISTA)


def test_json_seguro_mide_la_profundidad_sin_recursion():
    from academic_core.domain.digital import json_seguro as J
    assert J.profundidad('{"a": [1, {"b": "[[[[[["}]}') == 3          # lo de las cadenas no cuenta
    assert J.profundidad('"\\"[[[["') == 0                            # comilla escapada
    assert J.profundidad("1") == 0
    assert J.cargar('{"a": [1, 2]}') == {"a": [1, 2]}
    assert J.cargar(b'{"a": 1}') == {"a": 1}
    limite = "[" * J.MAX_PROFUNDIDAD + "]" * J.MAX_PROFUNDIDAD
    assert J.cargar(limite)                                            # el límite justo vale
    for malo in ("[" + limite + "]", PROFUNDO_OBJETO, "x" * (J.MAX_CARACTERES + 1), 3, b"\xff"):
        with pytest.raises(ValueError):
            J.cargar(malo)
    with pytest.raises(json.JSONDecodeError) as e:
        J.cargar(PROFUNDO_LISTA)
    assert "anida" in e.value.msg                                      # el editor lee ``msg``


def test_todo_json_de_fuera_pasa_por_el_cargador_con_limites():
    """Inventario: en el código digital, ``json.loads`` solo queda donde el texto lo escribió la
    propia app (historial, deshacer, la base de datos); lo que llega de fuera usa
    ``json_seguro.cargar``."""
    internos = {
        ("application/digital_calc.py", "historial de la calculadora"),
        ("application/digital_design.py", "instantánea para deshacer"),
        ("application/digital_proyectos.py", "ejercicio guardado en la base de la app"),
        ("application/digital_ejercicios_seq.py", "copia del diseño que acaba de serializar"),
        ("ui/digital_editor.py", "copia de los parámetros de una plantilla"),
    }
    ficheros = [*sorted((SRC / "domain" / "digital").rglob("*.py")),
                *sorted((SRC / "application").glob("digital*.py")),
                *sorted((SRC / "ui").glob("digital*.py")), SRC / "ui" / "logic_analyzer.py"]
    vistos = set()
    for f in ficheros:
        for n in ast.walk(ast.parse(f.read_text())):
            if (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                    and n.func.attr in ("loads", "load") and isinstance(n.func.value, ast.Name)
                    and n.func.value.id == "json" and f.name != "json_seguro.py"):
                vistos.add(f.relative_to(SRC).as_posix())
    assert vistos == {f for f, _ in internos}, vistos


def test_el_editor_y_los_ejercicios_no_caen_con_json_profundo(qtbot):
    from academic_core.application.digital_design import DigitalDesign
    from academic_core.ui.digital_editor import DigitalEditorView
    from academic_core.ui.digital_ejercicios_view import DigitalEjerciciosView
    v = DigitalEditorView(DigitalDesign())
    qtbot.addWidget(v)
    assert v.paste(PROFUNDO_LISTA) is None                  # portapapeles hostil
    g = v.design.add_msi("RCA", {"n": 4})
    assert v.set_msi_params(g, PROFUNDO_OBJETO) is False
    e = DigitalEjerciciosView()
    qtbot.addWidget(e)
    assert e.abrir_ejercicio(PROFUNDO_LISTA) is None
    assert e.enunciado.text().startswith("✘")


def _trozo(tipo: bytes, datos: bytes) -> bytes:
    return (struct.pack(">I", len(datos)) + tipo + datos
            + struct.pack(">I", zlib.crc32(tipo + datos) & 0xFFFFFFFF))


def _png(ancho: int, alto: int, idat: bytes) -> bytes:
    return (b"\x89PNG\r\n\x1a\n" + _trozo(b"IHDR", struct.pack(">IIBBBBB", ancho, alto, 8, 0, 0, 0, 0))
            + _trozo(b"IDAT", idat) + _trozo(b"IEND", b""))


def _jpeg_gigante() -> bytes:
    cv2 = pytest.importorskip("cv2")
    np = pytest.importorskip("numpy")
    _ok, buf = cv2.imencode(".jpg", np.zeros((8, 8), dtype=np.uint8))
    datos = bytearray(buf.tobytes())
    i = datos.index(b"\xff\xc0")                           # SOF0: alto y ancho
    datos[i + 5:i + 9] = struct.pack(">HH", 60000, 60000)
    return bytes(datos)


@pytest.mark.parametrize("caso", ["png_cabecera_gigante", "png_bomba", "jpeg_gigante", "basura",
                                  "png_truncado", "svg_entidades"])
def test_imagen_hostil_falla_cerrada(caso):
    """La cabecera de un PNG se mira **antes** de decodificar; OpenCV tiene su propio límite
    de píxeles y su error se convierte en uno de la app. Defecto encontrado: un PNG que decía
    100 000 × 100 000 lanzaba ``cv2.error``."""
    pytest.importorskip("cv2")
    from academic_core.application import digital_lectura_imagen as LI
    from academic_core.application import digital_marca_imagen as M
    datos = {
        "png_cabecera_gigante": lambda: _png(100_000, 100_000, zlib.compress(b"\x00" * 100)),
        "png_bomba": lambda: _png(14_000, 14_000, zlib.compress(b"\x00" * 200_000_000, 9)),
        "jpeg_gigante": _jpeg_gigante,
        "basura": lambda: bytes(range(256)) * 400,
        "png_truncado": lambda: b"\x89PNG\r\n\x1a\n" + b"\x00" * 50,
        "svg_entidades": lambda: (b'<?xml version="1.0"?><!DOCTYPE s [<!ENTITY x SYSTEM '
                                  b'"file:///etc/passwd">]><svg><desc>&x;</desc></svg>'),
    }[caso]()
    t = time.perf_counter()
    with pytest.raises(AcademicCoreError):
        LI.leer_imagen(datos, "expresion")
    try:
        assert M.leer(datos) is None                       # sin diseño incrustado
    except AcademicCoreError:
        pass
    assert time.perf_counter() - t < PLAZO


def test_la_marca_svg_no_expande_entidades():
    """La marca de un SVG se busca con una expresión regular, sin analizador XML: una
    entidad externa no se resuelve."""
    fuente = (SRC / "application" / "digital_marca_imagen.py").read_text()
    assert "xml.etree" not in fuente and "minidom" not in fuente and "lxml" not in fuente


# -- privacidad: sin red y sin procesos sin una acción --------------------------------------------

#: módulos de red: el código digital no importa ninguno
RED = {"socket", "ssl", "urllib", "http", "requests", "httpx", "ftplib", "smtplib", "xmlrpc",
       "websocket", "websockets", "aiohttp", "PySide6.QtNetwork"}


def test_el_codigo_digital_no_importa_nada_de_red():
    ficheros = [*sorted((SRC / "domain" / "digital").rglob("*.py")),
                *sorted((SRC / "application").glob("digital*.py")),
                *sorted((SRC / "ui").glob("digital*.py")),
                SRC / "ui" / "logic_analyzer.py", SRC / "ui" / "textos_digital.py",
                SRC / "ui" / "regional.py", SRC / "infrastructure" / "vision.py"]
    assert len(ficheros) > 100
    malos = []
    for f in ficheros:
        for n in ast.walk(ast.parse(f.read_text())):
            nombres = ([a.name for a in n.names] if isinstance(n, ast.Import)
                       else [n.module or ""] if isinstance(n, ast.ImportFrom) else [])
            malos += [(f.name, m) for m in nombres
                      if m in RED or m.split(".")[0] in RED or m.startswith("PySide6.QtNetwork")]
    assert not malos, malos


def test_la_pagina_no_abre_conexiones(qapp, tmp_path, monkeypatch):
    """Se construye la página digital, se recorren sus pestañas y se ejecutan cálculos de
    varias (álgebra, calculadora, captura de una demo): ninguna conexión de red. El único
    proceso que se lanza es la consulta local de idiomas de Tesseract de «Desde imagen»
    (``tesseract --list-langs``, si está instalado), que no usa la red."""
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path))
    red, procesos = [], []

    def espia_red(nombre):
        def f(*a, **k):
            red.append((nombre, a[1:] if nombre == "connect" else a))
            raise OSError("red prohibida en esta prueba")
        return f
    monkeypatch.setattr(socket.socket, "connect", espia_red("connect"))
    monkeypatch.setattr(socket, "create_connection", espia_red("create_connection"))
    monkeypatch.setattr(socket, "getaddrinfo", espia_red("getaddrinfo"))
    popen = subprocess.Popen.__init__

    def espia_proceso(self, args, *a, **k):
        procesos.append(list(args) if isinstance(args, (list, tuple)) else [args])
        return popen(self, args, *a, **k)
    monkeypatch.setattr(subprocess.Popen, "__init__", espia_proceso)

    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.logic_analyzer import LogicAnalyzerPanel
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    p = LogicAnalyzerPanel(core)
    try:
        for i in range(p.tabs.count()):
            p.tabs.setCurrentIndex(i)
            qapp.processEvents()
        p.calc.elegir("bases")
        p.calc.calcular()
        p.btn_run.click()
        qapp.processEvents()
    finally:
        p.close()
    assert red == []
    otros = [c for c in procesos if not (len(c) == 2 and Path(c[0]).name.startswith("tesseract")
                                         and c[1] == "--list-langs")]
    assert otros == [], otros


def test_los_programas_externos_solo_con_una_accion():
    """Los oráculos externos (Espresso, ABC, Yosys) y el OCR lanzan procesos; las vistas los
    llaman solo desde botones. Se mira que ninguna vista los llame en su constructor."""
    llamadas = {"digital_externos": ("ejecuta", "espresso", "abc", "yosys", "comparar"),
                "LI": ("leer_imagen", "leer_expresion", "leer_tabla", "leer_karnaugh")}
    for f in sorted((SRC / "ui").glob("digital*.py")):
        arbol = ast.parse(f.read_text())
        for clase in (n for n in arbol.body if isinstance(n, ast.ClassDef)):
            for m in clase.body:
                if isinstance(m, ast.FunctionDef) and m.name == "__init__":
                    for n in ast.walk(m):
                        if (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                                and isinstance(n.func.value, ast.Name)):
                            nombre = n.func.value.id
                            assert not (nombre in llamadas and n.func.attr in llamadas[nombre]), (
                                f.name, clase.name, n.func.attr)


# -- fuentes escalables ------------------------------------------------------------------------

#: llamadas que fijan un tamaño de letra en las vistas digitales, con su motivo
TAMANOS_PROPIOS = {
    ("digital_pintura.py", "setPointSizeF"): "rótulos del lienzo: siguen al zoom del lienzo",
    ("digital_onda5.py", "setPointSize"): "rótulos de la onda: un punto menos que la letra actual",
}


def test_las_vistas_digitales_no_fijan_tamanos_de_letra():
    vistos = set()
    for f in [*sorted((SRC / "ui").glob("digital*.py")), SRC / "ui" / "logic_analyzer.py"]:
        texto = f.read_text()
        assert "font-size" not in texto or f.name == "digital_svg.py", f.name  # el SVG exportado
        for n in ast.walk(ast.parse(texto)):
            if (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                    and n.func.attr in ("setPointSize", "setPointSizeF", "setPixelSize")):
                vistos.add((f.name, n.func.attr))
    assert vistos == set(TAMANOS_PROPIOS), vistos


def test_la_pagina_sigue_el_tamano_de_letra_del_tema(qapp, tmp_path, monkeypatch):
    """Con la letra del tema al doble (28 px), los controles de texto de la página la siguen;
    los que no, son componentes comunes con tamaño propio en el tema común (títulos, etiquetas
    de clave), enumerados aquí."""
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path))
    from PySide6.QtWidgets import (
        QCheckBox,
        QComboBox,
        QLabel,
        QLineEdit,
        QPlainTextEdit,
        QPushButton,
        QTextEdit,
    )

    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui import theme
    from academic_core.ui.logic_analyzer import LogicAnalyzerPanel
    antes = qapp.styleSheet()
    qapp.setStyleSheet(theme.stylesheet(dataclasses.replace(theme.tokens_de("claro"), font_body=28)))
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    p = LogicAnalyzerPanel(core)
    try:
        p.show()
        qapp.processEvents()
        siguen, comunes = 0, []
        tipos = (QLabel, QPushButton, QLineEdit, QComboBox, QCheckBox, QPlainTextEdit, QTextEdit)
        for w in (w for tipo in tipos for w in p.findChildren(tipo)):
            w.ensurePolished()
            if w.font().pixelSize() == 28:
                siguen += 1
            else:
                comunes.append((w.objectName() or w.property("role"), w.font().pixelSize()))
    finally:
        p.close()
        qapp.setStyleSheet(antes)
    assert siguen > 400
    fijos_comunes = {"key", "pill", "CardStatus", "StatusCaption", "PageTitle", "PageSubtitle",
                     "CardTitle", None}
    assert {c for c, _ in comunes} <= fijos_comunes, comunes
    assert len(comunes) <= 20, comunes
