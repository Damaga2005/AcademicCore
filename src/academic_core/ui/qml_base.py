# SPDX-License-Identifier: MIT
"""UI-20: base QML. Publica los tokens de ``theme.py`` como ``Theme`` en cada motor QML.

Ningún color vive en QML: cambiar de tema es llamar otra vez a :func:`apply_theme`.
"""

from __future__ import annotations

from dataclasses import asdict
from functools import cache
from pathlib import Path

from PySide6.QtGui import QFontDatabase, QGuiApplication
from PySide6.QtQml import QQmlEngine, QQmlPropertyMap

from . import theme

QML_DIR = Path(__file__).parent / "qml"
FONT_FILE = Path(__file__).parents[1] / "resources" / "fonts" / "InterVariable.ttf"
_map: QQmlPropertyMap | None = None
_tokens: theme.Tokens | None = None  # las que se ven ahora, para lo que se pinta desde Python


@cache
def _font_family() -> str:
    """Inter incluida (OFL, resources/fonts); si no carga, la del sistema."""
    loaded = QFontDatabase.applicationFontFamilies(QFontDatabase.addApplicationFont(str(FONT_FILE)))
    return "Inter Variable" if "Inter Variable" in loaded else "Segoe UI"


def apply_theme(mode: str = "light", contrast: str = "normal",
                vision: str = "normal", density: str = "normal", animated: bool = True) -> QQmlPropertyMap:
    """Rellena el mapa compartido; necesita QGuiApplication. Sirve para cambiar de tema."""
    global _map, _tokens
    if _map is None:
        _map = QQmlPropertyMap(QGuiApplication.instance())
    _tokens = theme.tokens_qml(mode, contrast, vision, density, animated)
    for key, value in asdict(_tokens).items():
        if isinstance(value, (str, int)):
            _map.insert(key, value)
        elif key in ("series", "scope_series"):
            _map.insert(key, list(value))
    _map.insert("font", _font_family())
    return _map


def apply_saved() -> QQmlPropertyMap:
    """Lo elegido en Ajustes."""
    from .motion import reduced_motion
    mode, contrast, vision = theme.ajustes_guardados()
    return apply_theme(theme.resolve_mode(mode), contrast, vision, theme.saved_density(), not reduced_motion())


def tokens() -> theme.Tokens:
    return _tokens or theme.tokens_qml("light")


def install(engine: QQmlEngine, mode: str = "light", contrast: str = "normal",
            vision: str = "normal") -> None:
    """Antes de cargar QML. Un singleton registrado solo valdría para un motor, y durante la
    migración hay un motor (QQuickWidget) por pantalla."""
    # registran los modelos de AcPlot, AcScene3D, AcTiming y AcSpectrogram, y lo que se pinta desde Python
    from . import qml_asm_item, qml_cmos_item, qml_digital_canvas, qml_formula, qml_gates, qml_path_items, qml_plot, qml_scene3d, qml_sketch, qml_spectrogram, qml_state_item, qml_timing, qml_wave_item  # noqa: F401

    engine.rootContext().setContextProperty("Theme", apply_saved() if mode == "saved" else apply_theme(mode, contrast, vision))
