"""Estilo de los informes HTML de SignalsLab (SIG-GAP-03).

Los informes usan clases (``ok``, ``err``, ``acc``, ``b``, ``lg``, ``xl``,
``tbl``, ``th``, ``th-acc``, ``code``, ``note``) en lugar de estilos en línea.
La hoja de estilo se genera aquí desde los tokens del tema activo y se instala
como hoja por defecto del documento de cada ``QTextBrowser``; al cambiar de
tema ``SignalsLabPanel`` la reinstala y regenera los informes (Qt resuelve el
CSS al analizar el HTML).
"""
from __future__ import annotations

from academic_core.ui.theme import live as _C

#: Pares (texto, fondo) que producen estas clases; la prueba de contraste los
#: recorre en las 8 variantes del tema (texto: 4,5:1).
TEXT_FG = ("success_ink", "error_ink", "accent_text", "ink")
#: fondos posibles: field/card (el QTextBrowser según el QSS), selection (div.note),
#: ground (pre.code); tr.th-acc usa field y tr.th card
TEXT_BG = ("field", "card", "selection", "ground")
TEXT_PAIRS = tuple((fg, bg) for fg in TEXT_FG for bg in TEXT_BG)

#: Clases que los informes pueden usar; la prueba de catálogo exige que todo
#: ``class=`` de los mixins esté aquí y que no quede ningún ``style=``.
REPORT_CLASSES = ("ok", "err", "acc", "b", "lg", "xl", "tbl", "grid", "th", "th-acc", "code", "note")


def report_stylesheet() -> str:
    """CSS de los informes con los colores del tema activo."""
    return (
        f".ok {{ color: {_C.success_ink}; }}\n"
        f".err {{ color: {_C.error_ink}; }}\n"
        f".acc {{ color: {_C.accent_text}; }}\n"  # accent_text: tono de texto (accent sobre selection no llega a 4,5:1 en claro)
        ".b { font-weight: bold; }\n"
        ".lg { font-size: 14px; }\n"
        ".xl { font-size: 15px; }\n"
        f"table.tbl {{ border-color: {_C.hairline}; border-collapse: collapse; width: 100%; font-size: 11px; }}\n"
        "table.grid { border-collapse: collapse; width: 100%; }\n"
        f"tr.th {{ background: {_C.card}; color: {_C.ink}; }}\n"
        f"tr.th-acc {{ background-color: {_C.field}; color: {_C.accent_text}; font-weight: bold; }}\n"
        f"pre.code {{ background: {_C.ground}; color: {_C.accent_text}; padding: 10px; font-family: monospace; }}\n"
        f"div.note {{ background: {_C.selection}; border-left: 4px solid {_C.accent}; padding: 8px; margin-top: 10px; }}\n"
    )


def status_class(ok: bool) -> str:
    """'ok' o 'err' según un veredicto del motor."""
    return "ok" if ok else "err"


def install_report_style(browsers) -> None:
    """Instala (o reinstala tras un cambio de tema) la hoja en cada navegador."""
    css = report_stylesheet()
    for b in browsers:
        b.document().setDefaultStyleSheet(css)
