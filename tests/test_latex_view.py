# SPDX-License-Identifier: MIT
"""Fase 2, tanda 1: vista común de pasos con KaTeX offline y respaldo a texto.

Dos bloques:

- **Sin QWebEngine** (siempre se ejecutan): HTML escapado, CSP, ficheros de KaTeX
  íntegros (SHA256SUMS) y todos los caminos de respaldo a texto.
- **Con QWebEngine real**: KaTeX tipografía de verdad dentro de Chromium, las
  fórmulas inválidas se ven como error, ``trust:false`` impide enlaces y el
  interceptor bloquea la red. Si QtWebEngine no se puede importar en la máquina,
  estos tests se **omiten con el motivo** (cuentan como no verificados, no como
  pasados).

Al ejecutar como root (contenedores de CI), Chromium exige desactivar su sandbox.
Este fichero lo hace solo en ese caso y solo para el proceso de test. La
aplicación no lo hace nunca.
"""

from __future__ import annotations

import hashlib
import json
import os

if hasattr(os, "geteuid") and os.geteuid() == 0:
    os.environ.setdefault("QTWEBENGINE_DISABLE_SANDBOX", "1")

import pytest

from academic_core.domain.circuits.mathlab.trace import REGLA, Step
from academic_core.ui import latex_view as LV

TIMEOUT_MS = 30_000


def _paso(i, label, latex="", before="", after="", **kw):
    return Step(i, REGLA, "r", label, before=before, after=after, latex=latex, **kw)


@pytest.fixture
def sin_cache_webengine(monkeypatch):
    """Cada test decide de nuevo si hay QtWebEngine (el módulo lo guarda en caché)."""
    monkeypatch.setattr(LV, "_WEB", None)


# --------------------------------------------------------------------------
# sin QWebEngine
# --------------------------------------------------------------------------


def test_los_ficheros_de_katex_coinciden_con_sha256sums():
    k = LV.dir_recursos() / "katex"
    lineas = (k / "SHA256SUMS").read_text(encoding="utf-8").split("\n")
    lineas = [x for x in lineas if x.strip()]
    assert len(lineas) >= 3 + 20  # js, css, LICENSE y 20 fuentes woff2
    for linea in lineas:
        suma, nombre = linea.split(maxsplit=1)
        assert hashlib.sha256((k / nombre).read_bytes()).hexdigest() == suma, nombre
    assert "MIT" in (k / "LICENSE").read_text(encoding="utf-8")
    assert LV.katex_disponible()


def test_el_css_de_katex_solo_apunta_a_fuentes_locales_que_existen():
    k = LV.dir_recursos() / "katex"
    css = (k / "katex.min.css").read_text(encoding="utf-8")
    assert "http://" not in css and "https://" not in css
    import re
    for fuente in set(re.findall(r"url\((fonts/[^)]+\.woff2)\)", css)):
        assert (k / fuente).is_file(), fuente


def test_el_html_escapa_texto_y_latex():
    malicioso = "<script>alert(1)</script>"
    doc = LV.pasos_html([_paso(0, malicioso, latex=f'x" onmouseover="{malicioso}',
                               before=malicioso)])
    assert "<script>alert" not in doc
    assert 'onmouseover="' not in doc
    assert "&lt;script&gt;" in doc
    assert "data-tex=\"x&quot; onmouseover=&quot;" in doc


def test_el_documento_latex_no_nombra_nada_remoto_y_lleva_csp():
    doc = LV.pasos_html([_paso(0, "a", latex=r"\frac12")])
    assert "http://" not in doc and "https://" not in doc
    assert "Content-Security-Policy" in doc and "default-src 'none'" in doc
    assert "katex/katex.min.js" in doc and "latex/render.js" in doc


def test_un_paso_sin_latex_se_ve_en_texto_en_los_dos_modos():
    p = _paso(0, "regla", before="x^2", after="2x")
    for con_tex in (True, False):
        doc = LV.pasos_html([p], con_tex=con_tex)
        assert "antes: x^2" in doc and "después: 2x" in doc
        assert "data-tex" not in doc


def test_en_modo_texto_el_latex_se_ensena_como_fuente():
    doc = LV.pasos_html([_paso(0, "r", latex=r"\frac{1}{2}", before="1/2")], con_tex=False)
    assert "<code>\\frac{1}{2}</code>" in doc
    assert "antes: 1/2" in doc
    assert "<script" not in doc


def test_la_vista_acepta_cualquier_modelo_de_paso():
    from academic_core.domain.circuits.circuits.pasos import Traza

    tz = Traza()
    tz.anade("SOLVE", "nodal", "kcl", antes="G v = i", despues="v = 3 V")
    doc = LV.pasos_html(tz.pasos + ["línea suelta"], con_tex=False)
    assert "nodal · kcl" in doc and "línea suelta" in doc


def test_desactivada_por_entorno_cae_a_texto_y_avisa(qtbot, monkeypatch, sin_cache_webengine):
    monkeypatch.setenv("ACORE_NO_WEBENGINE", "1")
    v = LV.LatexStepsView()
    qtbot.addWidget(v)
    assert v.modo == LV.MODO_TEXTO and not v.latex_disponible
    assert "ACORE_NO_WEBENGINE" in v.motivo_texto
    assert not v.aviso.isHidden() and "texto" in v.aviso.text()
    with qtbot.waitSignal(v.renderizado, timeout=TIMEOUT_MS) as sig:
        v.set_pasos([_paso(0, "regla", latex=r"\alpha", before="a")])
    assert sig.args == [0, 0]
    assert "\\alpha" in v.texto.toPlainText()
    assert v.sin_latex == 0


def test_sin_ficheros_de_katex_cae_a_texto(qtbot, monkeypatch, sin_cache_webengine):
    monkeypatch.setattr(LV, "katex_disponible", lambda: False)
    v = LV.LatexStepsView()
    qtbot.addWidget(v)
    assert v.modo == LV.MODO_TEXTO and "KaTeX" in v.motivo_texto


def test_sin_modulo_webengine_cae_a_texto(qtbot, monkeypatch, sin_cache_webengine):
    import builtins

    real = builtins.__import__

    def falla(name, *a, **kw):
        if name.startswith("PySide6") and a and a[2] and any("WebEngine" in x for x in a[2]):
            raise ImportError("libEGL.so.1: cannot open shared object file")
        return real(name, *a, **kw)

    monkeypatch.setattr(builtins, "__import__", falla)
    v = LV.LatexStepsView()
    qtbot.addWidget(v)
    assert v.modo == LV.MODO_TEXTO
    assert "libEGL" in v.motivo_texto


def test_modo_desconocido_se_rechaza(qtbot, monkeypatch, sin_cache_webengine):
    monkeypatch.setenv("ACORE_NO_WEBENGINE", "1")
    v = LV.LatexStepsView()
    qtbot.addWidget(v)
    with pytest.raises(ValueError):
        v.set_modo("pdf")


def test_cuenta_los_pasos_sin_latex(qtbot, monkeypatch, sin_cache_webengine):
    monkeypatch.setenv("ACORE_NO_WEBENGINE", "1")
    v = LV.LatexStepsView()
    qtbot.addWidget(v)
    v.set_pasos([_paso(0, "a", latex="x"), _paso(1, "b"), _paso(2, "c")])
    assert v.sin_latex == 2


# --------------------------------------------------------------------------
# con QWebEngine real
# --------------------------------------------------------------------------


def _webengine_o_omitir():
    LV._WEB = None
    mods, motivo = LV._carga_webengine()
    if mods is None:
        pytest.skip(f"no verificado en esta máquina: {motivo}")


@pytest.fixture
def vista(qtbot, monkeypatch):
    monkeypatch.delenv("ACORE_NO_WEBENGINE", raising=False)
    _webengine_o_omitir()
    v = LV.LatexStepsView()
    qtbot.addWidget(v)
    v.resize(640, 480)
    v.show()
    assert v.modo == LV.MODO_LATEX, v.motivo_texto
    yield v
    # la página se borra antes que el perfil compartido (si no, Qt avisa al salir)
    pagina = v._pagina
    if pagina is not None:
        pagina.deleteLater()
    v.deleteLater()
    from PySide6.QtCore import QCoreApplication, QEvent
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def _js(qtbot, v, codigo):
    caja = {}
    v.ejecuta_js(f"JSON.stringify({codigo})", lambda r: caja.setdefault("r", r))
    qtbot.waitUntil(lambda: "r" in caja, timeout=TIMEOUT_MS)
    return json.loads(caja["r"])


def _render(qtbot, v, pasos):
    with qtbot.waitSignal(v.renderizado, timeout=TIMEOUT_MS) as sig:
        v.set_pasos(pasos)
    return tuple(sig.args)


def test_katex_tipografia_formulas_validas(qtbot, vista):
    pasos = [_paso(0, "potencia", latex=r"\frac{d}{dx}x^2 = 2x"),
             _paso(1, "integral", latex=r"\int_0^1 x\,dx = \tfrac{1}{2}"),
             _paso(2, "matriz", latex=r"\begin{pmatrix}1&0\\0&1\end{pmatrix}")]
    assert _render(qtbot, vista, pasos) == (3, 0)
    assert _js(qtbot, vista, "document.querySelectorAll('.tex .katex').length") == 3
    # MathML para lectores de pantalla
    assert _js(qtbot, vista, "document.querySelectorAll('.katex-mathml math').length") == 3
    assert LV.peticiones_bloqueadas() == []


def test_una_formula_invalida_se_ve_como_error(qtbot, vista):
    ok, errores = _render(qtbot, vista, [_paso(0, "bien", latex="x"),
                                         _paso(1, "mal", latex=r"\frac{1}{")])
    assert (ok, errores) == (1, 1)
    err = _js(qtbot, vista, "[document.querySelector('.tex-error code').textContent,"
                            " document.querySelector('.tex-error-msg').textContent]")
    assert err[0] == r"\frac{1}{"
    assert err[1].startswith("LaTeX no válido")


def test_caracteres_especiales(qtbot, vista):
    validos = [_paso(0, "escapados", latex=r"50\% \; \# \; \& \; a\_b \; \{x\}"),
               _paso(1, "texto", latex=r"\text{dígito } 3,\ \text{sigue } 12")]
    assert _render(qtbot, vista, validos) == (2, 0)
    # sin escapar, KaTeX los rechaza: se ve el error, no se oculta
    malos = [_paso(0, "almohadilla", latex="#"), _paso(1, "ampersand", latex="a & b")]
    assert _render(qtbot, vista, malos) == (0, 2)


def test_trust_false_no_crea_enlaces_ni_imagenes(qtbot, vista):
    pasos = [_paso(0, "href", latex=r"\href{javascript:alert(1)}{x}"),
             _paso(1, "url", latex=r"\url{https://example.invalid}"),
             _paso(2, "img", latex=r"\includegraphics{https://example.invalid/a.png}"),
             _paso(3, "html", latex=r"\htmlId{x}{y}")]
    _render(qtbot, vista, pasos)
    assert _js(qtbot, vista, "document.querySelectorAll('a, img, iframe, object').length") == 0
    assert LV.peticiones_bloqueadas() == []


def test_el_texto_del_paso_no_se_interpreta_como_html(qtbot, vista):
    _render(qtbot, vista, [_paso(0, "<img src=x onerror=alert(1)>", before="<b>a</b>")])
    assert _js(qtbot, vista, "document.querySelectorAll('img, b b').length") == 0
    assert "antes: <b>a</b>" in _js(qtbot, vista, "document.body.innerText")


def test_el_interceptor_bloquea_la_red(qtbot, vista):
    from PySide6.QtCore import QUrl

    with qtbot.waitSignal(vista._web.loadFinished, timeout=TIMEOUT_MS):
        vista._pagina.setUrl(QUrl("https://example.invalid/"))
    assert any("example.invalid" in u for u in LV.peticiones_bloqueadas())


def test_documento_demasiado_grande_cae_a_texto(qtbot, vista, monkeypatch):
    monkeypatch.setattr(LV, "MAX_HTML_WEBENGINE", 2_000)
    vista.set_pasos([_paso(i, f"paso {i}", latex="x^2" * 20) for i in range(40)])
    assert vista.modo == LV.MODO_TEXTO
    assert "kB" in vista.motivo_texto
    assert not vista.aviso.isHidden()
    assert "paso 39" in vista.texto.toPlainText()


def test_conmutar_a_texto_y_volver(qtbot, vista):
    pasos = [_paso(0, "a", latex=r"\sqrt{2}")]
    assert _render(qtbot, vista, pasos) == (1, 0)
    vista.set_modo(LV.MODO_TEXTO)
    assert vista.modo == LV.MODO_TEXTO and vista.aviso.isHidden()  # elegido, no un fallo
    assert "\\sqrt{2}" in vista.texto.toPlainText()
    with qtbot.waitSignal(vista.renderizado, timeout=TIMEOUT_MS) as sig:
        vista.set_modo(LV.MODO_LATEX)
    assert tuple(sig.args) == (1, 0)


def test_si_el_script_de_render_no_corre_cae_a_texto(qtbot, monkeypatch, tmp_path):
    """Los ficheros existen pero KaTeX no llega a ejecutarse: no se finge que hay fórmulas."""
    import shutil

    shutil.copytree(LV.dir_recursos() / "katex", tmp_path / "katex")
    (tmp_path / "latex").mkdir()
    (tmp_path / "latex" / "render.js").write_text("// roto a propósito\n", encoding="utf-8")
    monkeypatch.setattr(LV, "dir_recursos", lambda: tmp_path)
    monkeypatch.delenv("ACORE_NO_WEBENGINE", raising=False)
    _webengine_o_omitir()
    v = LV.LatexStepsView()
    qtbot.addWidget(v)
    assert v.modo == LV.MODO_LATEX
    with qtbot.waitSignal(v.renderizado, timeout=TIMEOUT_MS) as sig:
        v.set_pasos([_paso(0, "a", latex="x^2", before="x*x")])
    assert sig.args == [0, 0]
    assert v.modo == LV.MODO_TEXTO
    assert "KaTeX no se cargó" in v.motivo_texto
    assert "x^2" in v.texto.toPlainText()
