# SPDX-License-Identifier: MIT
"""U-06 (residual): los mensajes de la UI no filtran clases de excepción de Python.

Dos defensas complementarias:

1. **Guardia AST** sobre ``src/academic_core/ui/**/*.py``: detecta tanto f-strings
   con ``{type(...).__name__}`` como literales que contengan ese texto. No ve
   comentarios (no son nodos AST) y **exime explícitamente las docstrings**, que
   no son texto visible para la persona usuaria. La detección es General: alcanza
   cualquier ``type(x).__name__``, no solo ``e`` o ``exc``.
2. **Pruebas focales**: fuerzan los cuatro caminos de error con ``monkeypatch`` y
   comprueban que el texto del widget/aviso no contiene el nombre de la clase ni
   el detalle crudo de la excepción. Usan dobles ligeros (no construyen el panel
   completo) para ser deterministas y no depender de base de datos ni de Chromium.
"""

from __future__ import annotations

import ast
import builtins
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
UI_DIR = ROOT / "src" / "academic_core" / "ui"

_LITERAL = re.compile(r"type\(\s*[A-Za-z_]\w*\s*\)\.__name__")
_NOMBRES = ("type(", "__name__", "RuntimeError", "ImportError", "ValueError", "OSError")


# ---------------------------------------------------------------------------
# (a) guardia AST
# ---------------------------------------------------------------------------


def _es_type_name(node: ast.AST) -> bool:
    """¿``node`` contiene ``type(...).__name__`` (el valor interpolado en una f-string)?"""
    for sub in ast.walk(node):
        if (isinstance(sub, ast.Attribute) and sub.attr == "__name__"
                and isinstance(sub.value, ast.Call)
                and isinstance(sub.value.func, ast.Name) and sub.value.func.id == "type"):
            return True
    return False


def _fugas(tree: ast.AST) -> list[tuple[int, str]]:
    docstrings: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            cuerpo = getattr(node, "body", None)
            if cuerpo and isinstance(cuerpo[0], ast.Expr):
                expr = cuerpo[0].value
                if isinstance(expr, ast.Constant) and isinstance(expr.value, str):
                    docstrings.add(id(expr))

    hallazgos: list[tuple[int, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            if id(node) not in docstrings and _LITERAL.search(node.value):
                hallazgos.append((node.lineno, "literal con type(...).__name__"))
        elif isinstance(node, ast.JoinedStr) and id(node) not in docstrings:
            for valor in node.values:
                if isinstance(valor, ast.FormattedValue) and _es_type_name(valor.value):
                    hallazgos.append((valor.lineno, "f-string con type(...).__name__"))
    return hallazgos


def test_la_guardia_reconoce_el_patron_y_exime_docstrings():
    """La guardia no es vacía: detecta fugas reales y solo exime docstrings."""
    fugas = _fugas(ast.parse(
        'x = f"fallo ({type(e).__name__})"\n'
        'y = "type(exc).__name__"\n'
    ))
    assert [linea for linea, _ in fugas] == [1, 2]
    assert _fugas(ast.parse(
        '"""type(e).__name__ en la docstring del módulo"""\n'
        'def f():\n    """type(exc).__name__ en la docstring de la función"""\n'
    )) == []


def test_ui_sin_nombres_de_clase_de_excepcion_en_cadenas():
    assert UI_DIR.is_dir(), UI_DIR
    ficheros = sorted(UI_DIR.rglob("*.py"))
    assert ficheros, f"sin ficheros que inspeccionar en {UI_DIR}"

    problemas: list[str] = []
    for ruta in ficheros:
        arbol = ast.parse(ruta.read_text(encoding="utf-8"), filename=str(ruta))
        for linea, motivo in _fugas(arbol):
            problemas.append(f"{ruta.relative_to(ROOT)}:{linea}: {motivo}")
    assert not problemas, "fugas de excepción en la UI:\n" + "\n".join(problemas)


# ---------------------------------------------------------------------------
# (b) pruebas focales de los cuatro caminos
# ---------------------------------------------------------------------------


class _WidgetFalso:
    """Suficiente para los métodos que solo hacen setText/setToolTip."""

    def __init__(self) -> None:
        self.texto = ""
        self.tooltip = ""

    def setText(self, texto: str) -> None:
        self.texto = texto

    def setToolTip(self, texto: str) -> None:
        self.tooltip = texto

    def text(self) -> str:
        return self.texto


def _sin_fugas(texto: str) -> None:
    assert texto, "el mensaje de error no debe estar vacío"
    for nombre in _NOMBRES:
        assert nombre not in texto, f"el mensaje filtra {nombre!r}: {texto!r}"


def test_verificacion_apertura_no_muestra_la_clase(monkeypatch):
    from academic_core.ui import circuits as UC

    def rompe(proyecto):
        raise RuntimeError("detalle_interno_no_usuario")

    eng = SimpleNamespace(abre_proyecto=rompe)
    verif = _WidgetFalso()
    panel = SimpleNamespace(project="P", _abierto=None, eng=eng, verif=verif,
                            verificacion_apertura="")
    UC.EngineeringPanel._verifica_al_abrir(panel)

    _sin_fugas(verif.texto)
    assert "verificar" in verif.texto
    assert verif.texto == panel.verificacion_apertura
    assert verif.tooltip == verif.texto


@pytest.mark.parametrize("clase,esperado", [
    (OSError, "no existe o no se puede abrir"),
    (ValueError, "demasiado grande o no es texto UTF-8"),
])
def test_importar_fichero_no_muestra_la_clase(monkeypatch, clase, esperado):
    from academic_core.application import circuits_archivos as CA
    from academic_core.ui import circuits_ejercicios as CE

    def rompe(ruta):
        raise clase("detalle_interno_no_usuario")

    monkeypatch.setattr(CE.QFileDialog, "getOpenFileName",
                        staticmethod(lambda *a, **kw: ("falso.json", "")))
    monkeypatch.setattr(CA, "lee_fichero_acotado", rompe)
    estado = _WidgetFalso()
    panel = SimpleNamespace(estado=estado, importar_texto=lambda texto: None)
    CE.EjerciciosPanel.importar_fichero(panel)

    _sin_fugas(estado.text())
    assert "No se pudo leer el fichero" in estado.text()
    assert esperado in estado.text()
    assert clase.__name__ not in estado.text()


def test_carga_webengine_no_muestra_la_clase(monkeypatch):
    real = builtins.__import__

    def falla(name, *a, **kw):
        if name.startswith("PySide6") and a and a[2] and any("WebEngine" in x for x in a[2]):
            raise ImportError("detalle_interno_no_usuario")
        return real(name, *a, **kw)

    from academic_core.ui import latex_view as LV
    monkeypatch.setattr(LV, "_WEB", None)
    monkeypatch.delenv("ACORE_NO_WEBENGINE", raising=False)
    monkeypatch.setattr(builtins, "__import__", falla)

    mods, motivo = LV._carga_webengine()
    assert mods is None
    _sin_fugas(motivo)
    # se mantiene el ejemplo canónico del módulo (docstring), no el texto de la excepción
    assert "libEGL" in motivo


def test_crear_vista_web_no_muestra_la_clase(monkeypatch):
    from academic_core.ui import latex_view as LV

    def rompe(core):
        raise RuntimeError("detalle_interno_no_usuario")

    monkeypatch.setattr(LV, "katex_disponible", lambda: True)
    monkeypatch.setattr(LV, "_carga_webengine", lambda: ((object(), object()), None))
    monkeypatch.setattr(LV, "_perfil", rompe)
    vista = SimpleNamespace(motivo_texto="", _web=None)
    LV.LatexStepsView._crea_web(vista)

    _sin_fugas(vista.motivo_texto)
    assert "vista web" in vista.motivo_texto
