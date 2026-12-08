# SPDX-License-Identifier: MIT
"""DL-11, opción E: el diseño incrustado en el PNG y el SVG que exporta la app.

Lo que se comprueba:

- ida y vuelta: el diseño recuperado da **el mismo JSON canónico** que el exportado y la
  misma tabla de verdad (simulada), en PNG y SVG, también desde la pestaña Importar/Exportar;
- la imagen sigue siendo la misma imagen (mismos píxeles, el SVG sigue siendo XML);
- falla cerrado: CRC de un trozo roto, huella que no cuadra, JSON que no es un diseño
  válido (revalidado por ``from_json``), PNG cortado, marca repetida, formato raro;
- lo que no es nuestro (PNG sin marca, SVG sin marca, bytes cualquiera) devuelve ``None``.
"""
from __future__ import annotations

import io
import json
import struct
import xml.etree.ElementTree as ET
import zlib

import pytest

from academic_core.application import digital_marca_imagen as M
from academic_core.application.digital_design import DigitalDesign
from academic_core.errors import ValidationError


def _diseno(nombre="prueba"):
    d = DigitalDesign(nombre)
    a, b, c = d.add_input(), d.add_input(), d.add_input()
    g = d.add_gate("XOR")
    d.connect(a, g, 0)
    d.connect(b, g, 1)
    o = d.add_gate("NOR")
    d.connect(g, o, 0)
    d.connect(c, o, 1)
    d.connect(o, d.add_output(), 0)
    d.add_note("nota con <, > y ]]> dentro")
    return d


def _png_blanco() -> bytes:
    # PNG mínimo de 1×1 gris, escrito a mano (sin depender de Qt ni de PIL)
    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 0, 0, 0, 0)
    idat = zlib.compress(b"\x00\xff")
    return (b"\x89PNG\r\n\x1a\n" + M._trozo(b"IHDR", ihdr) + M._trozo(b"IDAT", idat)
            + M._trozo(b"IEND", b""))


SVG = '<?xml version="1.0"?>\n<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10">' \
      '<rect width="10" height="10"/></svg>\n'


def _igual(a: DigitalDesign, b: DigitalDesign):
    assert a.to_json() == b.to_json()
    assert a.tabla_de_verdad() == b.tabla_de_verdad()


def test_ida_y_vuelta_png_y_svg():
    d = _diseno()
    png = M.incrustar_png(_png_blanco(), d)
    r = M.leer(png)
    assert r.formato == "png"
    _igual(r.diseno, d)
    svg = M.incrustar_svg(SVG, d)
    ET.fromstring(svg.split("\n", 1)[1])                 # sigue siendo XML
    r = M.leer(svg)
    assert r.formato == "svg" and r.sha256 == M.leer(png).sha256
    _igual(r.diseno, d)
    assert M.leer(svg.encode("utf-8")).diseno.to_json() == d.to_json()


def test_los_pixeles_no_cambian():
    pil = pytest.importorskip("PIL.Image")
    png = _png_blanco()
    marcado = M.incrustar_png(png, _diseno())
    assert pil.open(io.BytesIO(png)).tobytes() == pil.open(io.BytesIO(marcado)).tobytes()


def test_desde_la_pestana_de_exportar(qtbot):
    from academic_core.ui.digital_intercambio_view import DigitalIntercambioView
    d = _diseno()
    v = DigitalIntercambioView(diseno=lambda: d)
    qtbot.addWidget(v)
    for formato in ("png", "svg"):
        r = M.leer(v.exportar(formato))
        assert r is not None and r.formato == formato
        _igual(r.diseno, d)
    ET.fromstring(v.exportar("svg"))


def test_lo_que_no_es_nuestro_no_tiene_diseno():
    assert M.leer(_png_blanco()) is None
    assert M.leer(SVG) is None
    assert M.leer(b"\xff\xd8\xff\xe0 un jpeg cualquiera") is None
    assert M.leer("texto que no es un svg") is None


def _cambia_marca(png: bytes, cambio, arregla_crc=True) -> bytes:
    out, i = bytearray(png[:8]), 8
    while i < len(png):
        (n,) = struct.unpack(">I", png[i:i + 4])
        tipo, datos = png[i + 4:i + 8], png[i + 8:i + 8 + n]
        crc = png[i + 8 + n:i + 12 + n]
        if tipo == b"iTXt":
            datos = cambio(datos)
            if arregla_crc:
                crc = struct.pack(">I", zlib.crc32(tipo + datos) & 0xFFFFFFFF)
            out += struct.pack(">I", len(datos)) + tipo + datos + crc
        else:
            out += png[i:i + 12 + n]
        i += 12 + n
    return bytes(out)


def _rehacer(datos: bytes, f) -> bytes:
    cab, texto = datos.rsplit(b"\0", 1)
    doc = json.loads(texto)
    f(doc)
    return cab + b"\0" + json.dumps(doc).encode()


def test_falla_cerrado():
    png = M.incrustar_png(_png_blanco(), _diseno())
    # un byte cambiado sin arreglar el CRC
    with pytest.raises(M.MarcaNoValida, match="dañado"):
        M.leer(_cambia_marca(png, lambda b: b.replace(b"XOR", b"AND"), arregla_crc=False))
    # cambiado con el CRC rehecho: lo detecta la huella
    with pytest.raises(M.MarcaNoValida, match="huella"):
        M.leer(_cambia_marca(png, lambda b: b.replace(b"XOR", b"AND")))

    # con la huella también rehecha: pasa la huella y lo para la validación del diseño
    def roto(doc):
        j = json.loads(doc["diseno"])
        j["wires"].append(["no-existe", "tampoco", 0])
        doc["diseno"] = json.dumps(j)
        doc["sha256"] = M._sha(doc["diseno"])
    with pytest.raises(ValidationError):
        M.leer(_cambia_marca(png, lambda b: _rehacer(b, roto)))

    def otro_formato(doc):
        doc["formato"] = "otra-cosa/9"
    with pytest.raises(M.MarcaNoValida, match="formato"):
        M.leer(_cambia_marca(png, lambda b: _rehacer(b, otro_formato)))
    with pytest.raises(M.MarcaNoValida, match="formato"):
        M.leer(_cambia_marca(png, lambda b: b.rsplit(b"\0", 1)[0] + b"\0{no es json"))
    # comprimida (bandera a 1): no se admite
    clave = M.CLAVE.encode()
    with pytest.raises(M.MarcaNoValida, match="comprimida"):
        M.leer(_cambia_marca(png, lambda b: b.replace(clave + b"\0\0", clave + b"\0\1", 1)))
    # PNG cortado
    with pytest.raises(M.MarcaNoValida, match="cortado"):
        M.leer(png[:-20])
    with pytest.raises(M.MarcaNoValida, match="IEND"):
        M.leer(png[:-12])                             # sin IEND
    itxt = png[png.index(b"iTXt") - 4:png.index(b"IEND") - 4]
    with pytest.raises(M.MarcaNoValida, match="más de un"):
        M.leer(png.replace(itxt, itxt + itxt))
    # dos veces: no
    with pytest.raises(ValueError, match="ya lleva"):
        M.incrustar_png(png, _diseno())
    svg = M.incrustar_svg(SVG, _diseno())
    with pytest.raises(ValueError, match="ya lleva"):
        M.incrustar_svg(svg, _diseno())
    dos = svg.replace("</svg>", svg[svg.index("<metadata"):svg.index("</metadata>") + 11]
                      + "</svg>")
    with pytest.raises(M.MarcaNoValida, match="más de un"):
        M.leer(dos)
    with pytest.raises(ValueError, match="no es un SVG"):
        M.incrustar_svg("hola", _diseno())
    with pytest.raises(M.MarcaNoValida):
        M.leer(b"x" * (M.MAX_IMAGEN + 1))
