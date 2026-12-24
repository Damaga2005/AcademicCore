# SPDX-License-Identifier: MIT
"""D4: manejo explícito de limitaciones ambientales conocidas (§14).

Este hook NO oculta fallos de código: solo aplica marcas a los dos casos
documentados abajo, cada uno con causa raíz probada y alcance mínimo
(plataforma concreta). Cualquier otro fallo sigue haciendo fallar CI.

Tabla de excepciones (fijada por tests/test_d4_pipeline.py):
1. libxml2-divergencia (linux): el golden `html_cp1252` pinea el digest de
   la recuperación HTML de lxml; el wheel manylinux de lxml produce otro
   árbol que el wheel Windows con el MISMO lock (evidencia: win py3.12 y
   py3.14 dan el golden; ubuntu-24.04 da 3cd3bc49...). Preexistente y ya
   documentado en CHANGELOG (F4.1 "fallo F3 golden preexistente por
   libxml2"). xfail estricto: si algún día coincide, XPASS vuelve rojo.
2. symlink-privilegio (solo si el SO lo niega): crear symlinks en Windows
   exige privilegio/modo desarrollador (WinError 1314). Se prueba la
   capacidad real; si existe, el test corre normal.
"""

from __future__ import annotations

import os
import sys
import tempfile

import pytest

# Fase 2 (pasos LaTeX): QtWebEngine pide AA_ShareOpenGLContexts antes de crear la
# QApplication de pytest-qt. No importa QtWebEngine ni cambia nada más.
try:
    from academic_core.ui.latex_view import prepara_aplicacion as _prepara_latex
    _prepara_latex()
except ImportError:  # sin PySide6 instalado: los tests de UI ya fallan por su cuenta
    pass

# Chromium (QtWebEngine) no arranca como root sin desactivar su sandbox. Solo en
# tests y solo como root (el contenedor de CI o de desarrollo); la app no lo hace.
# Desde la tanda MathLab-A los tests de la interfaz de MathLab también abren la
# vista de pasos con KaTeX.
if hasattr(os, "geteuid") and os.geteuid() == 0:
    os.environ.setdefault("QTWEBENGINE_DISABLE_SANDBOX", "1")

# El backend offscreen de Qt no trae fuentes (Qt ya no las empaqueta) y sin
# fuentes se pierde el texto del PDF exportado y el mismo lienzo pinta distinto
# según el formato de imagen de destino. Se apunta a las fuentes del sistema si
# no se ha fijado otra carpeta; solo lo usan las plataformas que lo consultan.
if not os.environ.get("QT_QPA_FONTDIR"):
    _fuentes = {
        "win32": os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"),
        "darwin": "/System/Library/Fonts",
    }.get(sys.platform, "/usr/share/fonts")
    if os.path.isdir(_fuentes):
        os.environ["QT_QPA_FONTDIR"] = _fuentes

CP1252_NODE = "tests/test_f3_golden.py::TestGolden::test_html_corpus"
SYMLINK_NODE = "tests/test_f4_security.py::test_document_symlink_escape_refused"

LINUX_LIBXML_REASON = (
    "golden html_cp1252 diverge con el wheel manylinux de lxml "
    "(preexistente, documentado; solo linux)"
)
SYMLINK_REASON = (
    "el SO niega crear symlinks (p.ej. WinError 1314 sin modo desarrollador)"
)


def _symlink_works() -> bool:
    if not hasattr(os, "symlink"):
        return False
    try:
        with tempfile.TemporaryDirectory() as td:
            src = os.path.join(td, "s")
            dst = os.path.join(td, "l")
            with open(src, "w", encoding="utf-8") as fh:
                fh.write("x")
            os.symlink(src, dst)
            return True
    except (OSError, NotImplementedError):
        return False


_LENTOS_MEDIDOS = os.path.join(os.path.dirname(__file__), "lentos_medidos.txt")


def _lentos_medidos() -> frozenset[str]:
    """Nodeids y ficheros de ``lentos_medidos.txt`` (2.ª columna; '#' comenta)."""
    try:
        with open(_LENTOS_MEDIDOS, encoding="utf-8") as fh:
            return frozenset(
                partes[1] for linea in fh
                if not linea.startswith("#") and len(partes := linea.rstrip("\n").split("\t")) >= 2
            )
    except FileNotFoundError:
        return frozenset()


# tryfirst: la marca debe existir antes de que ``-m "not slow"`` deseleccione.
@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(session, config, items):
    lentos = _lentos_medidos()
    for item in items:
        if item.nodeid in lentos or item.nodeid.split("::", 1)[0] in lentos:
            item.add_marker(pytest.mark.slow)
        if item.nodeid.endswith(CP1252_NODE) and sys.platform.startswith("linux"):
            item.add_marker(pytest.mark.xfail(
                strict=True, reason=LINUX_LIBXML_REASON))
        if item.nodeid.endswith(SYMLINK_NODE) and not _symlink_works():
            item.add_marker(pytest.mark.skip(reason=SYMLINK_REASON))


# Precisión global de mpmath por módulo. Muchos ficheros fijan ``mp.mp.dps`` al
# importarse (40, 50, 60…) y sus cotas (p. ej. 1e-25) dependen de ello. Pytest importa
# todos los módulos durante la recogida, así que en una ejecución con varios ficheros
# cada test corría con la precisión del ÚLTIMO módulo importado, no la del suyo: los
# fallos «dependientes del orden» del registro de la fase 5a (KHN, Fliege, bandgap,
# Cauer). Aquí se reproduce la semántica de ejecutar el fichero solo: antes de importar
# cada módulo se vuelve a la precisión por defecto, se anota la que deja el módulo y
# cada test arranca con ella (y la precisión se restaura al acabar). No se toca ninguna
# cota.
try:
    import mpmath as _mpmath
except ImportError:  # pragma: no cover - mpmath es dependencia del proyecto
    _mpmath = None

_MP_DEFAULT_PREC = _mpmath.mp.prec if _mpmath else None
_MP_PREC_BY_MODULE: dict[str, int] = {}


@pytest.hookimpl(tryfirst=True)
def pytest_collectstart(collector):
    if _mpmath is not None and isinstance(collector, pytest.Module):
        _mpmath.mp.prec = _MP_DEFAULT_PREC


@pytest.hookimpl(wrapper=True)
def pytest_make_collect_report(collector):
    # La precisión se anota en cuanto el módulo se ha importado y recogido. Antes se anotaba
    # al anunciar su primer test (`pytest_itemcollected`), pero con identificadores de nodo
    # en la línea de órdenes pytest intercala la recogida: importa este módulo, empieza otro
    # (que vuelve a la precisión por defecto) y solo después anuncia los tests del primero,
    # que se quedaban con la precisión por defecto (CI-16, 2026-11-26).
    informe = yield
    if _mpmath is not None and isinstance(collector, pytest.Module):
        mod = getattr(collector, "_obj", None)
        if mod is not None:
            _MP_PREC_BY_MODULE.setdefault(mod.__name__, _mpmath.mp.prec)
    return informe


@pytest.fixture(autouse=True)
def _let_go_of_the_screens():
    """Las pruebas de pantalla guardan los envoltorios de lo que miran (`_alive`). Si pasan a la prueba siguiente y Qt
    reutiliza una dirección, PySide devuelve el objeto viejo: fallos sueltos que no se repiten."""
    yield
    for name in ("test_qml_subjects", "test_qml_labs"):
        kept = getattr(sys.modules.get(name) or sys.modules.get(f"tests.{name}"), "_alive", None)
        if kept:
            kept.clear()


@pytest.fixture(autouse=True)
def _mpmath_precision_of_the_module(request):
    if _mpmath is None:
        yield
        return
    mod = getattr(request, "module", None)
    prec = _MP_PREC_BY_MODULE.get(mod.__name__) if mod is not None else None
    saved = _mpmath.mp.prec
    if prec is not None:
        _mpmath.mp.prec = prec
    try:
        yield
    finally:
        _mpmath.mp.prec = saved


# Optimizacion §9.406: cache de AST por sesion para los escaneos de la familia
# sin_defaults (mismos ficheros parseados en varios tests de la misma sesion).
# Clave por (ruta, mtime_ns, tamano): dentro de una sesion los ficheros no
# cambian; el arbol devuelto es identico al de ast.parse directo.
import ast as _ast

_CACHE_ARBOLES: dict = {}


def arbol_ast(ruta):
    clave = (str(ruta), ruta.stat().st_mtime_ns, ruta.stat().st_size)
    if clave not in _CACHE_ARBOLES:
        _CACHE_ARBOLES[clave] = _ast.parse(ruta.read_text(encoding="utf-8"))
    return _CACHE_ARBOLES[clave]

