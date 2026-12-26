# SPDX-License-Identifier: MIT
"""CI-16 A8: contraste WCAG 2.x de lo que **pintan a mano** los lienzos de Circuitos.

`test_theme_contrast.py` cubre los pares de la hoja de estilo (anexo A). Aquí se
inventarían los tokens que cada pintor de Circuitos lee del tema y se exige su
papel: texto o marca con significado ≥ 4,5:1 sobre ``card`` y ``ground`` (las
series también hacen de texto en las leyendas), un trazo gráfico ≥ 3:1, y
``hairline`` solo en usos decorativos contados (rejillas, bordes de cajas que ya
tienen texto, relleno de bloques), que WCAG 1.4.11 exime. ``tertiary`` es texto
deshabilitado y no puede pintar nada. Un token sin clasificar falla.

Límite: el escáner lee el código fuente; no ve un color que llegue por una
variable que no nombra el token, y no mide la imagen pintada.
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")   # también si se ejecuta sola

import dataclasses
import re
from pathlib import Path

import pytest

from academic_core.ui.theme import VARIANTES, Tokens
from test_theme_contrast import ratio

UI = Path(__file__).resolve().parents[1] / "src" / "academic_core" / "ui"

#: Los pintores de Circuitos: el lienzo, los diagramas de bloques, la gráfica
#: común, Smith, el laboratorio, Control y el analizador lógico.
PINTORES = ("schematic", "bloques", "plot", "smith", "lab_view", "control", "waveform",
            "digital_pintura")

TEXTO = {"ink", "secondary", "accent", "accent_text", "success_ink", "warning_ink",
         "error_ink", "idle_ink", "info_ink", "series"}
GRAFICO = {"border_control"}
SUPERFICIE = {"card", "ground", "field", "selection", "control", "sidebar", "badge_bg",
              "info_bg", "inset", "popover", "card_header"}
NO_COLOR = {"mode"}

#: Cuántas veces aparece ``hairline`` en cada pintor y por qué es decorativo.
DECORATIVO = {
    "schematic": (3, "rejilla de puntos, relleno del bloque bajo el símbolo, borde del minimapa"),
    "plot": (1, "rejilla; los ejes van en secondary"),
    "lab_view": (5, "dos rejillas y tres bordes de cajas con texto dentro"),
    "control": (1, "rejilla; los ejes y el círculo unidad van en secondary"),
}

_CAMPOS = {f.name for f in dataclasses.fields(Tokens)}


def tokens_usados(fuente: str) -> set[str]:
    """Los campos de ``Tokens`` que nombra el código: ``x.ink``, ``"series3"``, ``'card'``."""
    usados = set()
    for nombre in _CAMPOS:
        if re.search(r"\." + nombre + r"\b|[\"']" + nombre + r"(\d|\{\w+\})?[\"']", fuente):
            usados.add(nombre)
    return usados


def clasifica(usados: set[str]) -> dict[str, set[str]]:
    malos = {"sin clasificar": usados - TEXTO - GRAFICO - SUPERFICIE - NO_COLOR - {"hairline", "tertiary"}}
    malos["tertiary"] = usados & {"tertiary"}
    return {k: v for k, v in malos.items() if v}


def _fuente(modulo: str) -> str:
    return (UI / f"{modulo}.py").read_text(encoding="utf-8")


@pytest.mark.parametrize("modulo", PINTORES)
def test_cada_token_pintado_tiene_papel(modulo):
    assert clasifica(tokens_usados(_fuente(modulo))) == {}


def test_contraejemplo_tertiary_y_token_nuevo_salen():
    fuente = 'p.setPen(QPen(_tono("tertiary"), 1))\nQColor(tk.accent_hover)'
    assert clasifica(tokens_usados(fuente)) == {"tertiary": {"tertiary"},
                                                "sin clasificar": {"accent_hover"}}


@pytest.mark.parametrize("modulo", PINTORES)
def test_hairline_solo_en_los_usos_decorativos_contados(modulo):
    veces = len(re.findall(r"\bhairline\b", _fuente(modulo)))
    assert veces == DECORATIVO.get(modulo, (0, ""))[0], (
        f"{modulo}: hairline {veces} veces; revisa si el uso nuevo es decorativo y actualiza DECORATIVO")


_FONDOS = ("card", "ground")
#: CI-16 A10: las ocho variantes (claro/oscuro × contraste normal/alto × visión normal/daltonismo)
_CASOS = ([(t, f, b, 4.5) for t in VARIANTES for f in sorted(TEXTO - {"series"}) for b in _FONDOS]
          + [(t, f"series{i}", b, 4.5) for t in VARIANTES for i in range(6) for b in _FONDOS]
          + [(t, f, b, 3.0) for t in VARIANTES for f in GRAFICO for b in _FONDOS])


def _color(t: Tokens, nombre: str) -> str:
    if nombre.startswith("series"):
        return t.series[int(nombre[6:])]
    return getattr(t, nombre)


@pytest.mark.parametrize("t, fg, bg, umbral", _CASOS,
                         ids=[f"{t.mode}-{t.contrast}-{t.vision}-{f}-sobre-{b}" for t, f, b, _ in _CASOS])
def test_contraste_del_papel(t, fg, bg, umbral):
    r = ratio(_color(t, fg), getattr(t, bg))
    assert r >= umbral, f"{t.mode}: {fg} sobre {bg} = {r:.2f} < {umbral}"


def test_los_roles_de_la_paleta_que_leen_los_pintores_son_tokens_de_texto():
    """waveform y digital_editor pintan con ``palette().text/mid/highlight``."""
    pytest.importorskip("PySide6")
    from PySide6.QtGui import QPalette
    from academic_core.ui.theme import build_palette
    R = QPalette.ColorRole
    for t in VARIANTES:
        pal = build_palette(t)
        for rol, token in ((R.Text, "ink"), (R.Mid, "secondary"), (R.Highlight, "accent"),
                           (R.Base, "card")):
            assert pal.color(rol).name().lower() == getattr(t, token).lower(), (t.mode, rol)
