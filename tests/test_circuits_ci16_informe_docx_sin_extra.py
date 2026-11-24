# SPDX-License-Identifier: MIT
"""CI-16: «Guardar informe» en DOCX con el esquema, sin el extra opcional ``reports``.

Defecto (anterior a CI-16, desde CI-15): `_docx_con_esquema` importaba `python-docx`, que solo
está en el extra ``reports`` de ``pyproject.toml``; ni ``requirements-lock.txt`` (CI y el
ejecutable) ni ``requirements-dev.txt`` lo instalan. La página «Circuitos» siempre pasa el
esquema, así que guardar el informe en DOCX lanzaba `ModuleNotFoundError`. Ahora se inserta con
la biblioteca estándar.

Estas pruebas **simulan la ausencia** de `python-docx` (``sys.modules["docx"] = None``) para no
depender de lo instalado, y leen el paquete con lectores que no son el escritor: `zipfile` +
`xml.etree` y el adaptador DOCX del repositorio (`documents/docx_adapter.parse_docx`). La lectura
con `python-docx` (ancho, blob, orden de encabezados) está en
`test_circuits_ci15_informe_ui.py` y se salta si no está instalado.

Qué **no** se comprueba: que Word o LibreOffice abran el fichero (no están en este entorno).
"""

from __future__ import annotations

import io
import struct
import sys
import xml.etree.ElementTree as ET
import zipfile
import zlib

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.units import parse_quantity as q

_NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
       "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing",
       "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
       "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
       "rel": "http://schemas.openxmlformats.org/package/2006/relationships",
       "ct": "http://schemas.openxmlformats.org/package/2006/content-types"}


def _png(ancho=8, alto=6) -> bytes:
    """PNG RGB escrito a mano (el oráculo no es el escritor)."""
    def trozo(tipo, datos):
        c = struct.pack(">I", len(datos)) + tipo + datos
        return c + struct.pack(">I", zlib.crc32(tipo + datos) & 0xFFFFFFFF)
    fila = b"\x00" + bytes([10, 20, 30]) * ancho
    return (b"\x89PNG\r\n\x1a\n" + trozo(b"IHDR", struct.pack(">IIBBBBB", ancho, alto, 8, 2, 0, 0, 0))
            + trozo(b"IDAT", zlib.compress(fila * alto)) + trozo(b"IEND", b""))


@pytest.fixture()
def svc(tmp_path, monkeypatch):
    monkeypatch.setitem(sys.modules, "docx", None)        # como sin el extra «reports»
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "db"))
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    s = app.engineering
    s.create_project("P")
    c = Circuit("div")
    c.add(Component("V1", "V", q("12 V"), {"+": "in", "-": "0"}, {}, {"x": 0, "y": 0}))
    c.add(Component("R1", "R", q("10 kohm"), {"1": "in", "2": "out"}, {}, {"x": 1, "y": 0}))
    c.add(Component("R2", "R", q("4.7 kohm"), {"1": "out", "2": "0"}, {}, {"x": 2, "y": 0}))
    s.save_circuit("P", c)
    return s


def test_sin_python_docx_sale_un_docx_con_la_imagen(svc):
    with pytest.raises(ImportError):
        import docx  # noqa: F401 — la simulación funciona
    png = _png(8, 6)
    b = svc.informe_practica_docx("P", "div", esquema_png=png, con_sellos=True)
    assert b == svc.informe_practica_docx("P", "div", esquema_png=png, con_sellos=True)
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        assert z.testzip() is None
        assert z.read("word/media/esquema.png") == png
        doc = ET.fromstring(z.read("word/document.xml"))
        rels = ET.fromstring(z.read("word/_rels/document.xml.rels"))
        tipos = ET.fromstring(z.read("[Content_Types].xml"))
    png_ct = [d.get("ContentType") for d in tipos.findall("ct:Default", _NS)
              if d.get("Extension") == "png"]
    assert png_ct == ["image/png"]
    blips = doc.findall(".//a:blip", _NS)
    assert len(blips) == 1
    rid = blips[0].get(f"{{{_NS['r']}}}embed")
    destino = [r.get("Target") for r in rels.findall("rel:Relationship", _NS) if r.get("Id") == rid]
    assert destino == ["media/esquema.png"]
    ext = doc.find(".//wp:inline/wp:extent", _NS)
    assert int(ext.get("cx")) == 14 * 360_000                     # 14 cm
    assert int(ext.get("cy")) == 14 * 360_000 * 6 // 8            # proporción 8×6
    # «Esquema» es el primer Heading2 y la imagen va justo detrás, antes de «Enunciado»
    parrafos = doc.findall(".//w:body/w:p", _NS)
    h2 = [(i, "".join(t.text or "" for t in p.iter(f"{{{_NS['w']}}}t"))) for i, p in enumerate(parrafos)
          if (s := p.find("w:pPr/w:pStyle", _NS)) is not None and s.get(f"{{{_NS['w']}}}val") == "Heading2"]
    assert h2[0][1] == "Esquema" and h2[1][1] == "Enunciado"
    assert parrafos[h2[0][0] + 1].find(".//a:blip", _NS) is not None


def test_el_adaptador_del_repositorio_lo_lee(svc):
    from academic_core.documents.docx_adapter import parse_docx
    b = svc.informe_practica_docx("P", "div", esquema_png=_png())
    doc, _avisos = parse_docx(b)

    def textos(nodos):
        for n in nodos:
            if n.kind == "text":
                yield n.attrs["value"]
            yield from textos(n.children)

    cab = ["".join(textos(n.children)) for n in doc.children
           if n.kind == "heading" and n.attrs["level"] == 2]
    assert cab[:2] == ["Esquema", "Enunciado"], cab


@pytest.mark.parametrize("malo", [b"GIF89a....", b"\x89PNG", b"\x89PNG\r\n\x1a\n" + b"x" * 30,
                                  b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR"
                                  + struct.pack(">II", 0, 5) + b"\0" * 9])
def test_un_png_invalido_se_rechaza_sin_python_docx(svc, malo):
    with pytest.raises(EntradaInvalida, match="PNG"):
        svc.informe_practica_docx("P", "div", esquema_png=malo)


def test_la_pagina_guarda_el_docx_sin_python_docx(qtbot, tmp_path, monkeypatch):
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    monkeypatch.setitem(sys.modules, "docx", None)
    from test_ux_engineering import _eng, _with_circuit
    core, panel = _eng(qtbot, tmp_path)
    _with_circuit(core, panel)
    ruta = panel.guardar_informe(str(tmp_path / "w.docx"), "")
    with zipfile.ZipFile(ruta) as z:
        assert z.read("word/media/esquema.png").startswith(b"\x89PNG\r\n\x1a\n")
