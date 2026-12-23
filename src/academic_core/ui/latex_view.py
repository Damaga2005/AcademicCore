# SPDX-License-Identifier: MIT
"""Fase 2 (pasos LaTeX), tanda 1: la vista común de pasos con fórmulas tipografiadas.

Qué hace
--------

- :func:`pasos_html` convierte una lista de pasos (cualquier modelo: pasan por
  ``domain.circuits.pasos_comunes.a_comunes``) en un documento HTML. El texto se
  escapa siempre. La fórmula de un paso con ``latex`` va escapada en el atributo
  ``data-tex``, nunca como HTML, y la tipografía KaTeX la aplica
  ``resources/latex/render.js``.
- :class:`LatexStepsView` muestra ese documento:
  - **modo LaTeX** con ``QWebEngineView`` y KaTeX 0.16.11 vendido en
    ``resources/katex`` (sin CDN). Un interceptor rechaza cualquier petición que no
    sea a un fichero local o ``data:``, y la CSP del documento solo permite scripts,
    estilos y fuentes ``file:``;
  - **modo texto** con ``QTextBrowser``, sin JavaScript. Es el respaldo y también un
    modo que el usuario puede elegir.

Cuándo cae al modo texto (y lo dice con un aviso visible, no en silencio):

1. ``QtWebEngineWidgets`` no se puede importar (falta el módulo o una librería del
   sistema, como ``libEGL``);
2. la variable de entorno ``ACORE_NO_WEBENGINE=1`` (para CI o máquinas sin GPU);
3. faltan los ficheros de KaTeX;
4. el documento supera ``MAX_HTML_WEBENGINE`` (``setHtml`` de Qt tiene un límite
   de unos 2 MB);
5. el proceso de render de Chromium termina de forma anormal.

Un paso sin ``latex`` (no migrado) se muestra con su «antes/después» en texto en
los dos modos y se cuenta en :attr:`LatexStepsView.sin_latex`.

QWebEngine se importa **al crear la primera vista LaTeX**, no al arrancar la
aplicación: el coste de Chromium no se paga si no se abre un panel de pasos.
"""

from __future__ import annotations

import html
import json
import atexit
import os
from pathlib import Path

from PySide6.QtCore import QCoreApplication, Qt, QUrl, Signal
from PySide6.QtWidgets import QLabel, QStackedLayout, QTextBrowser, QVBoxLayout, QWidget

from academic_core import runtime
from academic_core.domain.circuits.pasos_comunes import a_comunes

MODO_LATEX = "latex"
MODO_TEXTO = "texto"

#: por debajo del límite de ~2 MB de ``QWebEngineView.setHtml``
MAX_HTML_WEBENGINE = 1_500_000

#: CSP del documento: nada remoto; scripts, estilos y fuentes solo de disco
CSP = ("default-src 'none'; script-src file:; style-src file: 'unsafe-inline'; "
       "font-src file:; img-src data:")


def prepara_aplicacion() -> None:
    """Llamar antes de crear la ``QApplication``: QtWebEngine pide contextos GL compartidos.

    No importa QtWebEngine, así que no añade coste al arranque. Si ya existe la
    aplicación no hace nada; QtWebEngine funciona igualmente, con un aviso de Qt.
    """
    if QCoreApplication.instance() is None:
        QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)


def dir_recursos() -> Path:
    return Path(str(runtime.resource_path("resources", "")))


def katex_disponible() -> bool:
    k = dir_recursos() / "katex"
    return all((k / f).is_file() for f in ("katex.min.js", "katex.min.css")) and \
        (dir_recursos() / "latex" / "render.js").is_file()


def _esc(texto: str) -> str:
    return html.escape(texto, quote=True)


def _marca(texto: str, pieza: str) -> str:
    """El texto escapado con la primera aparición del trozo afectado en <mark>."""
    t = _esc(texto)
    if pieza and pieza in texto:
        p = _esc(pieza)
        t = t.replace(p, f"<mark>{p}</mark>", 1)
    return t


def _paso_html(paso, con_tex: bool, con_datos: bool = False) -> str:
    filas = [f"<div class='paso' data-index='{paso.index}'>",
             f"<p class='label'><b>{_esc(paso.label)}</b></p>"]
    # el desarrollo de Física trae en la fórmula lo mismo que en el texto: se enseña una vez
    propio = bool(paso.latex) and paso.rule.startswith("fisica.guia.") and bool(paso.after)
    if paso.latex and con_tex:
        ajusta = " data-ajusta" if con_datos else ""
        filas.append(f"<div class='tex' data-tex=\"{_esc(paso.latex)}\"{ajusta}></div>")
        if paso.piece:
            filas.append(f"<p class='pieza'>trozo: {_esc(paso.piece)}</p>")
    else:
        if paso.latex and not propio:  # modo texto: se enseña la fuente, no se interpreta
            filas.append(f"<p class='tex-fuente'><code>{_esc(paso.latex)}</code></p>")
        elif paso.piece and not paso.before:
            filas.append(f"<p>trozo: {_esc(paso.piece)}</p>")
    if not paso.latex or not con_tex or (con_datos and not propio):
        if paso.before:
            filas.append(f"<p>antes: {_marca(paso.before, paso.piece)}</p>")
        if paso.after:
            filas.append(f"<p>después: {_esc(paso.after)}</p>")
    for c in paso.conditions:
        filas.append(f"<p class='cond'>{_esc(c)}</p>")
    if paso.why:
        filas.append(f"<p><i>por qué:</i> {_esc(paso.why)}</p>")
    for metodo, motivo in paso.alternatives:
        filas.append(f"<p>descartado: {_esc(metodo)} — {_esc(motivo)}</p>")
    filas.append("</div>")
    return "".join(filas)


def _estilo(tokens) -> str:
    if tokens is None:
        return ""
    return (f"body{{background:{tokens.card};color:{tokens.ink};font-family:sans-serif;"
            f"font-size:13px;margin:8px}}"
            f".paso{{border-bottom:1px solid {tokens.hairline};padding:4px 0}}"
            f".cond{{color:{tokens.secondary}}}"
            f".tex-error{{background:{tokens.error_bg};color:{tokens.error_ink};padding:4px}}"
            f".tex-error-msg{{font-size:11px}}")


def pasos_html(pasos, *, con_tex: bool = True, tokens=None, con_datos: bool = False) -> str:
    """Documento HTML completo de los pasos.

    ``con_tex=True``: documento para QWebEngine (KaTeX, CSP, rutas relativas a
    ``dir_recursos()``). ``con_tex=False``: HTML simple para ``QTextBrowser``.
    ``con_datos=True``: el «antes/después» se muestra también junto a la fórmula
    (Física: el paso resume datos y resultados que no todos caben en la fórmula).
    """
    comunes = a_comunes(pasos)
    cuerpo = "".join(_paso_html(p, con_tex, con_datos) for p in comunes)
    if not con_tex:
        return f"<html><head><style>{_estilo(tokens)}</style></head><body>{cuerpo}</body></html>"
    return (
        "<!doctype html><html><head><meta charset='utf-8'>"
        f"<meta http-equiv='Content-Security-Policy' content=\"{CSP}\">"
        "<link rel='stylesheet' href='katex/katex.min.css'>"
        f"<style>{_estilo(tokens)}</style></head><body>{cuerpo}"
        "<script src='katex/katex.min.js'></script>"
        "<script src='latex/render.js'></script>"
        "</body></html>"
    )


# --------------------------------------------------------------------------
# QWebEngine, importado tarde
# --------------------------------------------------------------------------

_WEB = None          # módulos de QtWebEngine, o la razón por la que no están
_PERFIL = None
_INTERCEPTOR = None
#: páginas vivas: hay que destruirlas antes que el perfil, o Qt cae al salir
_PAGINAS: list = []


def _soltar_paginas() -> None:
    """Destruye las páginas web y después el perfil, mientras la aplicación aún existe."""
    global _PERFIL
    if _PERFIL is None:
        return
    import shiboken6

    for objeto in [*_PAGINAS, _PERFIL]:
        if shiboken6.isValid(objeto):
            shiboken6.delete(objeto)
    _PAGINAS.clear()
    _PERFIL = None


def _carga_webengine():
    """Importa QtWebEngine una vez; devuelve ``(módulos, None)`` o ``(None, motivo)``."""
    global _WEB
    if _WEB is not None:
        return _WEB
    if os.environ.get("ACORE_NO_WEBENGINE") == "1":
        _WEB = (None, "desactivada con ACORE_NO_WEBENGINE=1")
        return _WEB
    try:
        from PySide6 import QtWebEngineCore, QtWebEngineWidgets
    except Exception:  # ImportError, o una librería del sistema que falta
        _WEB = (None, "QtWebEngine no disponible: falta el módulo o una librería del sistema "
                      "(p. ej. libEGL)")
        return _WEB
    _WEB = ((QtWebEngineCore, QtWebEngineWidgets), None)
    return _WEB


def _perfil(core):
    """Perfil sin disco (off-the-record) con un interceptor que solo deja pasar file: y data:."""
    global _PERFIL, _INTERCEPTOR
    if _PERFIL is not None:
        return _PERFIL, _INTERCEPTOR

    class _SoloLocal(core.QWebEngineUrlRequestInterceptor):
        def __init__(self):
            super().__init__()
            self.bloqueadas: list[str] = []

        def interceptRequest(self, info):  # noqa: N802 (API de Qt)
            url = info.requestUrl()
            if url.scheme() not in ("file", "data"):
                self.bloqueadas.append(url.toString())
                info.block(True)

    # sin nombre = off-the-record: sin caché ni cookies en disco. Hijo de la aplicación
    # para que Qt lo destruya después de las páginas (si no, avisa al salir).
    perfil = core.QWebEngineProfile(QCoreApplication.instance())
    _INTERCEPTOR = _SoloLocal()
    perfil.setUrlRequestInterceptor(_INTERCEPTOR)
    # atexit corre antes de que PySide destruya la aplicación; aboutToQuit no llega en las pruebas
    atexit.register(_soltar_paginas)
    _PERFIL = perfil
    return _PERFIL, _INTERCEPTOR


def peticiones_bloqueadas() -> list[str]:
    """Las URL no locales que el interceptor ha rechazado (para tests y diagnóstico)."""
    return list(_INTERCEPTOR.bloqueadas) if _INTERCEPTOR is not None else []


class LatexStepsView(QWidget):
    """Vista de pasos con KaTeX y respaldo a texto.

    Señal ``renderizado(ok, errores)``: en modo LaTeX, cuántas fórmulas tipografió
    KaTeX y cuántas rechazó; en modo texto se emite ``(0, 0)``.
    """

    renderizado = Signal(int, int)

    def __init__(self, parent=None, *, modo: str = MODO_LATEX, perezosa: bool = False,
                 con_datos: bool = False):
        """``perezosa=True``: la vista web no se crea hasta el primer ``set_pasos``.

        Para paneles que existen aunque nadie pida pasos (MathLab tiene una vista por
        calculadora): así QtWebEngine y Chromium no se cargan al abrir el panel.

        ``con_datos=True``: el «antes/después» se ve también junto a la fórmula.
        """
        super().__init__(parent)
        self._perezosa = perezosa
        self.con_datos = con_datos
        self.modo_pedido = modo
        self.setAccessibleName("Pasos")
        self._pasos: list = []
        self.motivo_texto = ""      # por qué no hay LaTeX, si no lo hay
        self.sin_latex = 0          # pasos mostrados sin fórmula (no migrados)
        self.ultimo_html = ""
        self.resultado = (0, 0)
        self._web = None
        self._pagina = None

        self.aviso = QLabel()
        self.aviso.setWordWrap(True)
        self.aviso.setAccessibleName("Aviso de la vista de pasos")
        self.aviso.hide()
        self.texto = QTextBrowser()
        self.texto.setOpenLinks(False)
        self.texto.setAccessibleName("Pasos en texto")
        self._pila = QStackedLayout()
        self._pila.addWidget(self.texto)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.aviso)
        lay.addLayout(self._pila)
        self.modo = MODO_TEXTO
        self.set_modo(modo)

    # -- modo ---------------------------------------------------------------

    @property
    def latex_disponible(self) -> bool:
        return self._web is not None

    def set_modo(self, modo: str) -> None:
        if modo not in (MODO_LATEX, MODO_TEXTO):
            raise ValueError(f"modo de vista desconocido: {modo!r}")
        self.modo_pedido = modo
        if modo == MODO_LATEX and self._web is None and not self.motivo_texto \
                and (not self._perezosa or self._pasos):
            self._crea_web()
        if modo == MODO_LATEX and self._web is None:
            modo = MODO_TEXTO  # respaldo: el motivo queda en motivo_texto y en el aviso
        self.modo = modo
        self._pila.setCurrentWidget(self._web if modo == MODO_LATEX else self.texto)
        self._actualiza_aviso()
        if self._pasos:
            self.set_pasos(self._pasos)

    def _crea_web(self) -> None:
        if not katex_disponible():
            self.motivo_texto = "faltan los ficheros de KaTeX"
            return
        mods, motivo = _carga_webengine()
        if mods is None:
            self.motivo_texto = motivo
            return
        core, widgets = mods
        try:
            perfil, _ = _perfil(core)
            web = widgets.QWebEngineView(self)
            pagina = core.QWebEnginePage(perfil, web)
            s = pagina.settings()
            A = core.QWebEngineSettings.WebAttribute
            s.setAttribute(A.JavascriptEnabled, True)
            s.setAttribute(A.LocalContentCanAccessRemoteUrls, False)
            s.setAttribute(A.LocalContentCanAccessFileUrls, True)
            s.setAttribute(A.PluginsEnabled, False)
            s.setAttribute(A.JavascriptCanOpenWindows, False)
            web.setPage(pagina)
            web.setAccessibleName("Pasos con fórmulas")
            web.loadFinished.connect(self._cargado)
            pagina.renderProcessTerminated.connect(self._proceso_terminado)
        except Exception:  # pragma: no cover - depende del sistema
            self.motivo_texto = "no se pudo crear la vista web en este equipo"
            return
        _PAGINAS.append(pagina)
        self._web, self._pagina = web, pagina
        self._pila.addWidget(web)

    def _actualiza_aviso(self) -> None:
        if self.modo == MODO_TEXTO and self.motivo_texto:
            self.aviso.setText(f"Fórmulas sin tipografiar: {self.motivo_texto}. "
                               "Se muestran los pasos en texto.")
            self.aviso.show()
        else:
            self.aviso.hide()

    def _cae_a_texto(self, motivo: str) -> None:
        self.motivo_texto = motivo
        if self._web is not None:
            self._pila.removeWidget(self._web)
            self._web.deleteLater()
            self._web = self._pagina = None
        self.set_modo(MODO_TEXTO)

    def _proceso_terminado(self, estado, codigo) -> None:  # pragma: no cover - difícil de provocar
        self._cae_a_texto(f"el proceso de la vista web terminó ({estado}, código {codigo})")

    # -- contenido -------------------------------------------------------------

    def set_pasos(self, pasos) -> None:
        pasos = list(pasos)
        if self._perezosa and pasos and self.modo_pedido == MODO_LATEX and self._web is None \
                and not self.motivo_texto:
            self._crea_web()
            self.modo = MODO_LATEX if self._web is not None else MODO_TEXTO
            self._pila.setCurrentWidget(self._web if self._web is not None else self.texto)
            self._actualiza_aviso()
        comunes = a_comunes(pasos)
        self._pasos = comunes
        self.sin_latex = sum(1 for p in comunes if not p.latex)
        try:
            from academic_core.ui import theme
            tokens = theme.current_tokens()
        except Exception:  # pragma: no cover - sin tema cargado
            tokens = None
        if self.modo == MODO_LATEX:
            doc = pasos_html(comunes, con_tex=True, tokens=tokens, con_datos=self.con_datos)
            if len(doc.encode("utf-8")) > MAX_HTML_WEBENGINE:
                self._cae_a_texto(f"los pasos ocupan más de {MAX_HTML_WEBENGINE // 1000} kB")
                return
            self.ultimo_html = doc
            self.resultado = (0, 0)
            self._web.setHtml(doc, QUrl.fromLocalFile(str(dir_recursos()) + os.sep))
        else:
            doc = pasos_html(comunes, con_tex=False, tokens=tokens, con_datos=self.con_datos)
            self.ultimo_html = doc
            self.texto.setHtml(doc)
            self.resultado = (0, 0)
            self.renderizado.emit(0, 0)

    def _sigue_viva(self) -> bool:
        """Las respuestas del navegador llegan tarde: el panel puede haberse cerrado ya."""
        import shiboken6

        return shiboken6.isValid(self) and shiboken6.isValid(self._pila) and self._web is not None

    def _cargado(self, ok: bool) -> None:
        if not self._sigue_viva():
            return
        if not ok:
            self._cae_a_texto("la vista web no pudo cargar el documento")
            return
        self._pagina.runJavaScript(
            # JSON y no un array: PySide 6.12 entrega un array JS como '' (visto el 2026-11-18)
            "JSON.stringify(window.acoreLatex ? [window.acoreLatex.ok, window.acoreLatex.errores]"
            " : [-1, -1])",
            0, self._resultado_js)

    def _resultado_js(self, valor) -> None:
        if not self._sigue_viva():
            return
        try:
            ok, errores = (int(x) for x in json.loads(valor))
        except Exception:
            ok, errores = -1, -1
        if ok < 0:
            # render.js no se ejecutó (KaTeX no cargó): no se finge que hay fórmulas
            self._cae_a_texto("KaTeX no se cargó en la vista web")
            return
        self.resultado = (ok, errores)
        self.renderizado.emit(ok, errores)

    def ejecuta_js(self, codigo: str, callback) -> None:
        """Para tests y diagnóstico: evalúa ``codigo`` en la página actual."""
        if self._pagina is None:
            raise RuntimeError("no hay vista web")
        self._pagina.runJavaScript(codigo, 0, callback)
