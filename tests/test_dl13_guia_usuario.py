# SPDX-License-Identifier: MIT
"""DL-13: la guía de usuario (`docs/labs/DIGITAL_GUIA_USUARIO.md`) dice lo que hay.

Qué comprueba:
- cada texto entre comillas angulares («…») de la guía es el texto, el título o el nombre
  accesible de un control de la página «Lógica digital» (o el nombre de la página en la barra
  lateral), salvo una lista cerrada de citas que no son controles, cada una con su motivo;
- cada fila de la tabla de límites tiene el **valor de la constante** del código que nombra;
- las teclas de herramienta de la tabla de §3 son las del editor (``KEYS``), y los atajos
  **Ctrl+Mayús+D**, **F2** y **/** están registrados en el editor.

Qué **no** demuestra: que las explicaciones sean claras ni completas, ni que cada control haga
lo que la guía dice, más allá de existir (eso lo prueban las pruebas de cada pestaña).
"""

from __future__ import annotations

import importlib
import os
import re
from pathlib import Path

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

GUIA = Path(__file__).resolve().parents[1] / "docs" / "labs" / "DIGITAL_GUIA_USUARIO.md"

#: citas de la guía que no son controles, con el motivo
NO_CONTROLES = {
    "…": "el signo de las comillas de la nota inicial",
    "no entiendo esta expresión": "ejemplo del tipo de mensaje de la línea de estado",
    "0,5": "ejemplo de número con la región española",
    "12.345": "ejemplo de número con la región española",
    "Reconocido automáticamente — revisa": "rótulo del borrador, que solo aparece tras leer una imagen",
    "Verificada · ⚠ no certificada como mínima": "parte del sello de un resultado sin certificado",
    "Calculando…": "comienzo del aviso de cálculo en segundo plano, que solo se ve mientras calcula",
}


def citas(texto: str) -> list[str]:
    return re.findall(r"«([^»]+)»", texto)


@pytest.fixture(scope="module")
def pagina(qapp, tmp_path_factory):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path_factory.mktemp("db"))
    from test_circuits_ci16_literales import textos_de

    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.main_window import AcademicMainWindow
    from academic_core.ui.routes import ROUTES
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    w = AcademicMainWindow(core)
    w.resize(1440, 900)
    w.show()
    w.navigate_to("engineering/digital-logic")
    qapp.processEvents()
    p = w.logic_analyzer_panel
    vistos = set(textos_de(p))
    vistos |= {a.replace("&", "") for a in vistos}
    vistos |= {r.label for r in ROUTES}
    yield p, vistos
    w.close()


def test_cada_control_citado_existe(pagina):
    _, vistos = pagina
    citadas = citas(GUIA.read_text(encoding="utf-8"))
    assert len(citadas) > 60, "la guía no cita controles: la prueba no miraría nada"
    faltan = sorted({c for c in citadas if c not in vistos and c not in NO_CONTROLES})
    assert faltan == []


def test_las_excepciones_se_usan_y_no_son_controles(pagina):
    _, vistos = pagina
    citadas = set(citas(GUIA.read_text(encoding="utf-8")))
    assert set(NO_CONTROLES) <= citadas, "una excepción que la guía ya no cita sobra"
    assert not (set(NO_CONTROLES) - {"…"}) & vistos, "una excepción que sí es un control sobra"


def test_las_excepciones_de_textos_que_aparecen_despues_existen():
    from academic_core.ui import textos_digital as TX
    assert TX.t("calculo.calculando").startswith("Calculando…")
    fuente = (GUIA.parents[2] / "src" / "academic_core" / "ui" / "digital_desde_imagen_view.py")
    assert "Reconocido automáticamente — revisa" in fuente.read_text(encoding="utf-8")
    fuente_qm = (GUIA.parents[2] / "src" / "academic_core" / "domain" / "digital" / "boolean" / "qm.py")
    assert "Verificada · ⚠ no certificada como mínima" in fuente_qm.read_text(encoding="utf-8")


def test_la_comprobacion_no_es_ciega(pagina):
    _, vistos = pagina
    assert "Botón que no existe" not in vistos
    assert "Capturar" in vistos and "Descripción" in vistos


_FILA = re.compile(r"^\| (?P<que>[^|]+) \| (?P<valor>[0-9]+) \| "
                   r"`(?P<ruta>[^`]+)` `(?P<const>[A-Za-z_.]+)` \|$")


def test_la_tabla_de_limites_es_la_del_codigo():
    filas = [m for linea in GUIA.read_text(encoding="utf-8").splitlines() if (m := _FILA.match(linea))]
    assert len(filas) >= 15
    for m in filas:
        obj = importlib.import_module("academic_core." + m["ruta"].removesuffix(".py").replace("/", "."))
        for parte in m["const"].split("."):
            obj = getattr(obj, parte)
        assert int(obj) == int(m["valor"]), (m["que"], obj, m["valor"])


def test_las_teclas_de_herramienta_son_las_del_editor():
    from academic_core.ui.digital_editor import KEYS
    guia = GUIA.read_text(encoding="utf-8")
    tabla = dict(re.findall(r"^\| \*\*([A-Z])\*\* \| ([^|]+?) \|$", guia, re.MULTILINE))
    assert len(tabla) == len(KEYS)
    nombres = {"select": "mover", "wire": "cable", "INPUT": "entrada", "OUTPUT": "salida",
               "LABEL": "etiqueta", "NOTE": "nota"}
    for tecla, herramienta in KEYS.items():
        letra = tecla.name.removeprefix("Key_")
        esperado = nombres.get(herramienta, nombres.get(str(herramienta).upper()))
        texto = tabla[letra]
        assert (esperado or herramienta) in texto, (letra, herramienta, texto)


def test_los_atajos_de_ventana_estan_registrados(pagina):
    from PySide6.QtGui import QShortcut
    p, _ = pagina
    atajos = {s.key().toString() for s in p.editor.findChildren(QShortcut)}
    guia = GUIA.read_text(encoding="utf-8")
    for citado, qt in (("Ctrl+Mayús+D", "Ctrl+Shift+D"), ("F2", "F2"), ("/", "/")):
        assert f"**{citado}**" in guia
        assert qt in atajos, (qt, sorted(atajos))
