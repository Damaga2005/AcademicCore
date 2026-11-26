# SPDX-License-Identifier: MIT
"""CI-16 G1: la guía de usuario (`docs/labs/CIRCUITS_GUIA_USUARIO.md`) dice lo que hay.

Qué comprueba:
- cada texto entre comillas angulares («…») de la guía es el texto o el nombre accesible de un
  control de la aplicación (las tres páginas de Circuitos, sus menús y submenús, el menú «…», el
  tutorial, la página «Ajustes» y la barra lateral), salvo una lista cerrada de citas que no son
  controles (un ejemplo de valor, una frase del lector de pantalla), cada una con su motivo;
- cada fila de la tabla de límites tiene el **valor de la constante** del código que nombra;
- los atajos de teclado que cita la guía son los que registra la página.

Qué **no** demuestra: que las explicaciones sean claras ni completas (la guía no cubre cada
calculadora); que los controles hagan lo que la guía dice que hacen, más allá de existir.
"""

from __future__ import annotations

import importlib
import os
import re
from pathlib import Path

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

GUIA = Path(__file__).resolve().parents[1] / "docs" / "labs" / "CIRCUITS_GUIA_USUARIO.md"

#: citas de la guía que no son controles, con el motivo
NO_CONTROLES = {
    "…": "el propio signo del menú «Más acciones»",
    "4k7": "ejemplo de valor que se escribe en la búsqueda",
    "R · Resistencia": "opción del desplegable de tipos del diálogo «Añadir componente»",
    "Resistencia R2, 4,7 kΩ, entre n2 y GND": "lo que lee el lector de pantalla de una pieza",
    "verificado": "texto del sello de un resultado",
}


def citas(texto: str) -> list[str]:
    return re.findall(r"«([^»]+)»", texto)


def _menus(widget):
    from PySide6.QtWidgets import QMenu
    out = set()
    for m in widget.findChildren(QMenu):
        for a in m.actions():
            if a.text():
                out.add(a.text().replace("&", ""))
    return out


@pytest.fixture(scope="module")
def textos(qapp, tmp_path_factory):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path_factory.mktemp("db"))
    from test_circuits_ci16_literales import textos_de

    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.main_window import AcademicMainWindow
    from academic_core.ui.routes import AREAS, ROUTES
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    w = AcademicMainWindow(core)
    w.resize(1440, 900)
    w.show()
    vistos = set()
    for ruta in ("engineering/circuits", "engineering/analysis", "engineering/lab", "settings"):
        w.navigate_to(ruta)
        qapp.processEvents()
    vistos |= set(textos_de(w)) | _menus(w)
    vistos |= {a.replace("&", "") for a in vistos}
    vistos |= {r.label for r in ROUTES} | set(dict(AREAS).values())
    vistos |= {t.removeprefix("Menú ") for t in vistos}
    p = w.engineering_panel
    atajos = {s.key().toString() for s in p._edit_shortcuts}
    yield vistos, atajos
    w.close()


def test_cada_control_citado_existe(textos):
    vistos, _ = textos
    guia = GUIA.read_text(encoding="utf-8")
    citadas = citas(guia)
    assert len(citadas) > 60, "la guía no cita controles: la prueba no miraría nada"
    faltan = sorted({c for c in citadas if c not in vistos and c not in NO_CONTROLES})
    assert faltan == []


def test_las_excepciones_se_usan_y_no_son_controles(textos):
    vistos, _ = textos
    citadas = set(citas(GUIA.read_text(encoding="utf-8")))
    assert set(NO_CONTROLES) <= citadas, "una excepción que la guía ya no cita sobra"
    assert not (set(NO_CONTROLES) - {"…"}) & vistos, "una excepción que sí es un control sobra"


def test_la_comprobacion_no_es_ciega(textos):
    vistos, _ = textos
    assert "Botón que no existe" not in vistos
    assert citas("pulsa «Nuevo circuito» y «Inventado»") == ["Nuevo circuito", "Inventado"]


_FILA = re.compile(r"^\| (?P<que>[^|]+) \| (?P<valor>[0-9]+) \| `(?P<ruta>[^`]+)` `(?P<const>[A-Z_]+)` \|$")


def test_la_tabla_de_limites_es_la_del_codigo():
    filas = [m for linea in GUIA.read_text(encoding="utf-8").splitlines() if (m := _FILA.match(linea))]
    assert len(filas) >= 10
    for m in filas:
        modulo = "academic_core." + m["ruta"].removesuffix(".py").replace("/", ".")
        valor = getattr(importlib.import_module(modulo), m["const"])
        assert int(valor) == int(m["valor"]), (m["que"], valor, m["valor"])


def test_los_atajos_citados_son_los_de_la_pagina(textos):
    _, atajos = textos
    guia = GUIA.read_text(encoding="utf-8")
    citados = set(re.findall(r"\*\*((?:Ctrl|Mayús|F\d)[^*]*)\*\*", guia))
    citados = {a.replace("Mayús", "Shift") for a in citados if "+" in a or a.startswith("F")}
    citados = {a for a in citados if not a.endswith("+Tab")}   # navegación estándar de Qt
    assert citados and citados <= atajos, sorted(citados - atajos)
