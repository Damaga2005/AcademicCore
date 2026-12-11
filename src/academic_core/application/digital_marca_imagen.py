# SPDX-License-Identifier: MIT
"""DL-11, opción E (§13.3): el diseño va **dentro** de las imágenes que exporta la app.

Al exportar el esquema en PNG o SVG se incrusta el ``digital-design/1`` (o ``/2``) del
editor, con su huella SHA-256:

- PNG: un trozo ``iTXt`` con la clave ``academiccore-digital-design`` (antes de ``IEND``);
- SVG: un ``<metadata id="academiccore-digital-design">`` con el JSON en ``CDATA``.

``leer`` lo recupera: comprueba el PNG trozo a trozo (CRC de cada uno), la huella del JSON
y pasa el diseño por ``DigitalDesign.from_json``, que lo **revalida entero** (las mismas
reglas que abrir un fichero). Así, una imagen exportada por la app vuelve al editor sin
reconocimiento: es exacta por construcción, no por visión.

Límites: la huella detecta que el diseño se ha **dañado o cambiado sin rehacerla**, no
quién lo hizo (cualquiera puede recalcularla: no es una firma). Una imagen que solo
*parece* exportada por la app (una captura de pantalla, una foto, un PNG reescrito por un
editor que descarta los trozos de texto) no lleva la marca: ``leer`` devuelve ``None`` y
queda el reconocimiento (opción D) o el editor.
"""
from __future__ import annotations

import hashlib
import json
import re
import struct
import zlib
from dataclasses import dataclass

from academic_core.application.digital_design import DigitalDesign
from academic_core.domain.digital import json_seguro
from academic_core.domain.digital.mensajes import campo as _campo
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import registrar
from academic_core.errors import ValidationError

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "app.marca_imagen.trozo_png_esta_danado": "el trozo {v} del PNG está dañado",
    "app.marca_imagen.diseno_demasiado_grande_incrustarlo": "el diseño es demasiado grande para incrustarlo en la "
                                                            "imagen",
    "app.marca_imagen.imagen_ya_lleva_diseno": "la imagen ya lleva un diseño incrustado",
    "app.marca_imagen.marca_png_esta_mal": "la marca del PNG está mal formada",
    "app.marca_imagen.png_lleva_mas_diseno": "el PNG lleva más de un diseño incrustado",
    "app.marca_imagen.svg_ya_lleva_diseno": "el SVG ya lleva un diseño incrustado",
    "app.marca_imagen.no_svg": "no es un SVG",
    "app.marca_imagen.diseno_demasiado_grande_incrustarlo_2": "el diseño es demasiado grande para incrustarlo en la "
                                                              "imagen",
    "app.marca_imagen.svg_lleva_mas_diseno": "el SVG lleva más de un diseño incrustado",
    "app.marca_imagen.no_hay_datos_pasan": "no hay datos o pasan del límite",
    "app.marca_imagen.marca_pasa_limite": "la marca pasa del límite",
    "app.marca_imagen.huella_no_coincide_diseno": "la huella no coincide: el diseño incrustado se ha cambiado o está "
                                                  "dañado",
    # añadidas con el convertidor (DL-13 corte 21)
    "app.marca_imagen.b2.no_png": "no es un PNG",
    "app.marca_imagen.b2.png_cortado": "PNG cortado",
    "app.marca_imagen.b2.png_cortado_2": "PNG cortado",
    "app.marca_imagen.b2.png_sin_final_iend": "PNG sin final (IEND)",
    "app.marca_imagen.b2.marca_png_esta_comprimida": "la marca del PNG está comprimida o mal formada",
    "app.marca_imagen.b2.marca_png_no_texto": "la marca del PNG no es texto UTF-8",
    "app.marca_imagen.b2.marca_no_tiene_formato": "la marca no tiene el formato esperado",
}
registrar(TEXTOS)

CLAVE = "academiccore-digital-design"
FORMATO = "academiccore-marca/1"
MAX_MARCA = 8 * 1024 * 1024          # bytes del JSON incrustado
MAX_IMAGEN = 64 * 1024 * 1024
_FIRMA_PNG = b"\x89PNG\r\n\x1a\n"


class MarcaNoValida(ValidationError):
    """La imagen lleva marca, pero está dañada o no es un diseño válido."""


@dataclass(frozen=True)
class DisenoIncrustado:
    diseno: DigitalDesign
    sha256: str                     # huella del JSON del diseño (comprobada)
    formato: str                    # "png" o "svg"


def _sha(texto: str) -> str:
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def marca(diseno: DigitalDesign) -> str:
    """El texto que se incrusta: el diseño y su huella."""
    j = diseno.to_json()
    return json.dumps({"formato": FORMATO, "sha256": _sha(j), "diseno": j}, sort_keys=True)


# -- PNG -----------------------------------------------------------------------------------------

def _trozo(tipo: bytes, datos: bytes) -> bytes:
    return (struct.pack(">I", len(datos)) + tipo + datos
            + struct.pack(">I", zlib.crc32(tipo + datos) & 0xFFFFFFFF))


def _trozos(png: bytes):
    """(tipo, datos, inicio) de cada trozo; falla si el PNG está cortado o un CRC no cuadra."""
    if not png.startswith(_FIRMA_PNG):
        raise MarcaNoValida(_m("app.marca_imagen.b2.no_png"))
    i = len(_FIRMA_PNG)
    while i < len(png):
        if i + 12 > len(png):
            raise MarcaNoValida(_m("app.marca_imagen.b2.png_cortado"))
        (n,) = struct.unpack(">I", png[i:i + 4])
        tipo = png[i + 4:i + 8]
        fin = i + 12 + n
        if fin > len(png):
            raise MarcaNoValida(_m("app.marca_imagen.b2.png_cortado_2"))
        datos = png[i + 8:i + 8 + n]
        (crc,) = struct.unpack(">I", png[i + 8 + n:fin])
        if crc != zlib.crc32(tipo + datos) & 0xFFFFFFFF:
            raise MarcaNoValida(_m("app.marca_imagen.trozo_png_esta_danado", v=_campo(tipo.decode('latin-1'), repr)))
        yield tipo, datos, i
        if tipo == b"IEND":
            return
        i = fin
    raise MarcaNoValida(_m("app.marca_imagen.b2.png_sin_final_iend"))


def incrustar_png(png: bytes, diseno: DigitalDesign) -> bytes:
    texto = marca(diseno).encode("utf-8")
    if len(texto) > MAX_MARCA:
        raise ValueError(_m("app.marca_imagen.diseno_demasiado_grande_incrustarlo"))
    fin = None
    for tipo, datos, inicio in _trozos(bytes(png)):
        if tipo == b"iTXt" and datos.split(b"\0", 1)[0] == CLAVE.encode("latin-1"):
            raise ValueError(_m("app.marca_imagen.imagen_ya_lleva_diseno"))
        if tipo == b"IEND":
            fin = inicio
    # iTXt: clave \0 sin comprimir(0) método(0) \0 idioma \0 clave traducida \0 texto UTF-8
    itxt = CLAVE.encode("latin-1") + b"\0\0\0\0\0" + texto
    return png[:fin] + _trozo(b"iTXt", itxt) + png[fin:]


def _marca_png(png: bytes) -> str | None:
    """La marca; se recorre **todo** el PNG (CRC de cada trozo, IEND) antes de darla."""
    marcas = []
    for tipo, datos, _i in _trozos(png):
        if tipo != b"iTXt":
            continue
        clave, _sep, resto = datos.partition(b"\0")
        if clave != CLAVE.encode("latin-1"):
            continue
        if len(resto) < 2 or resto[0] != 0:
            raise MarcaNoValida(_m("app.marca_imagen.b2.marca_png_esta_comprimida"))
        partes = resto[2:].split(b"\0", 2)            # idioma, clave traducida, texto
        if len(partes) != 3:
            raise MarcaNoValida(_m("app.marca_imagen.marca_png_esta_mal"))
        try:
            marcas.append(partes[2].decode("utf-8"))
        except UnicodeDecodeError:
            raise MarcaNoValida(_m("app.marca_imagen.b2.marca_png_no_texto")) from None
    if len(marcas) > 1:
        raise MarcaNoValida(_m("app.marca_imagen.png_lleva_mas_diseno"))
    return marcas[0] if marcas else None


# -- SVG -----------------------------------------------------------------------------------------

_SVG_ABRE = re.compile(r"<svg\b[^>]*>")
_SVG_MARCA = re.compile(r'<metadata id="' + CLAVE + r'"><!\[CDATA\[(.*?)\]\]></metadata>',
                        re.DOTALL)


def incrustar_svg(svg: str, diseno: DigitalDesign) -> str:
    if _SVG_MARCA.search(svg) or f'id="{CLAVE}"' in svg:
        raise ValueError(_m("app.marca_imagen.svg_ya_lleva_diseno"))
    m = _SVG_ABRE.search(svg)
    if m is None:
        raise ValueError(_m("app.marca_imagen.no_svg"))
    # «>» solo puede aparecer dentro de cadenas JSON: escapado, el CDATA no se puede cerrar
    texto = marca(diseno).replace(">", "\\u003e")
    if len(texto.encode("utf-8")) > MAX_MARCA:
        raise ValueError(_m("app.marca_imagen.diseno_demasiado_grande_incrustarlo_2"))
    return (svg[:m.end()] + f'<metadata id="{CLAVE}"><![CDATA[{texto}]]></metadata>'
            + svg[m.end():])


def _marca_svg(svg: str) -> str | None:
    ms = _SVG_MARCA.findall(svg)
    if len(ms) > 1:
        raise MarcaNoValida(_m("app.marca_imagen.svg_lleva_mas_diseno"))
    return ms[0] if ms else None


# -- leer ----------------------------------------------------------------------------------------

def leer(datos: bytes | str) -> DisenoIncrustado | None:
    """El diseño incrustado en un PNG o SVG exportado por la app; ``None`` si no lleva."""
    if isinstance(datos, str):
        datos = datos.encode("utf-8")
    if not isinstance(datos, (bytes, bytearray)) or len(datos) > MAX_IMAGEN:
        raise MarcaNoValida(_m("app.marca_imagen.no_hay_datos_pasan"))
    datos = bytes(datos)
    if datos.startswith(_FIRMA_PNG):
        formato, texto = "png", _marca_png(datos)
    else:
        try:
            s = datos.decode("utf-8")
        except UnicodeDecodeError:
            return None                               # ni PNG ni texto: no es nuestro
        if not _SVG_ABRE.search(s):
            return None
        formato, texto = "svg", _marca_svg(s)
    if texto is None:
        return None
    if len(texto.encode("utf-8")) > MAX_MARCA:
        raise MarcaNoValida(_m("app.marca_imagen.marca_pasa_limite"))
    try:
        doc = json_seguro.cargar(texto)
        ok = (isinstance(doc, dict) and doc.get("formato") == FORMATO
              and isinstance(doc.get("diseno"), str) and isinstance(doc.get("sha256"), str))
    except ValueError:
        ok = False
    if not ok:
        raise MarcaNoValida(_m("app.marca_imagen.b2.marca_no_tiene_formato"))
    if _sha(doc["diseno"]) != doc["sha256"]:
        raise MarcaNoValida(_m("app.marca_imagen.huella_no_coincide_diseno"))
    return DisenoIncrustado(DigitalDesign.from_json(doc["diseno"]), doc["sha256"], formato)


__all__ = ["CLAVE", "FORMATO", "DisenoIncrustado", "MarcaNoValida", "incrustar_png",
           "incrustar_svg", "leer", "marca"]
