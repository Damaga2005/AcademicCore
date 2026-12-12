"""DL-11: nombres de columna de varias letras y subíndices en tablas de verdad leídas.

Pruebas de unidad de las reglas añadidas con las tablas del Quiz 2 de UW CSE 369
(``DIGITAL_DL11_MATRIX.md`` §3.9): el dominio cambia un nombre que no vale como variable por
una letra libre, con aviso; la visión lee aparte un subíndice que baja de la línea base.
"""

from __future__ import annotations

import pytest
from test_dl11_vision import FUENTES, _hace_falta

from academic_core.domain.digital import lectura as L


def _rejilla(filas):
    return [[L.Celda(x) for x in f] for f in filas]


def _tabla(cab):
    return _rejilla([cab, ["0", "0", "1"], ["0", "1", "0"], ["1", "0", "X"], ["1", "1", "1"]])


def test_nombres_de_varias_letras_se_cambian_por_letras_con_aviso():
    lec = L.leer_tabla(_tabla(["PS", "In1", "Out"]))
    assert lec.error is None and lec.tabla is not None
    # solo las entradas: una salida admite cualquier nombre (``Out`` se queda)
    assert lec.renombres == (("PS", "A"), ("In1", "B"))
    assert lec.entradas == ("A", "B") and lec.salidas == ("Out",)
    assert lec.revisar and len(lec.dudosos) == 2
    assert {(0, 0), (0, 1)} <= set(lec.marcadas) and (0, 2) not in lec.marcadas
    assert lec.tabla.minterms("Out") == (0, 3) and lec.tabla.dont_cares("Out") == (2,)


def test_la_letra_nueva_no_choca_con_un_nombre_que_ya_vale():
    lec = L.leer_tabla(_tabla(["A", "PS", "F"]))
    assert lec.renombres == (("PS", "B"),)
    assert lec.entradas == ("A", "B") and lec.salidas == ("F",)


def test_nombres_validos_no_se_tocan_ni_avisan():
    lec = L.leer_tabla(_tabla(["A", "x1", "F"]))
    assert lec.renombres == () and not lec.dudosos and not lec.revisar


def test_sin_letras_libres_falla_cerrado():
    # 23 letras ocupadas por las salidas: a la entrada «PS» no le queda ninguna
    cab = ["PS", *"ABCDEFGHJKLMNPQRSTUVWYZ"]
    filas = [cab, ["0"] + ["0"] * 23, ["1"] + ["1"] * 23]
    lec = L.leer_tabla(_rejilla(filas))
    assert lec.tabla is None and lec.error is not None


def _celda(texto, sub=None, *, baja=6, fuente="serif"):
    """Celda en gris con ``texto`` (letra de 30 px) y, si se da, un subíndice de 20 px que
    baja ``baja`` px de la línea base (``baja=0``: apoyado en ella)."""
    np = pytest.importorskip("numpy")
    from PIL import Image, ImageDraw, ImageFont
    _hace_falta(FUENTES[fuente])
    im = Image.new("L", (170, 80), 255)
    d = ImageDraw.Draw(im)
    f, g = ImageFont.truetype(FUENTES[fuente], 30), ImageFont.truetype(FUENTES[fuente], 20)
    d.text((12, 50), texto, font=f, fill=0, anchor="ls")          # «ls»: línea base en y=50
    if sub is not None:
        x = 12 + d.textlength(texto, font=f) + 2
        d.text((x, 50 + baja), sub, font=g, fill=0, anchor="ls")
    return np.array(im)


def _subindice(img):
    from academic_core.infrastructure import vision as V
    if V.disponibilidad()["falta"]:
        pytest.skip("sin Tesseract/OpenCV")
    return V.subindice(img, V.Caja(0, 0, img.shape[1], img.shape[0]))


@pytest.mark.parametrize("fuente", ["serif", "sans"])
@pytest.mark.parametrize("texto, sub", [("In", "1"), ("PS", "0"), ("In", "0")])
def test_subindice_que_baja_de_la_linea_base_se_lee_aparte(texto, sub, fuente):
    r = _subindice(_celda(texto, sub, fuente=fuente))
    assert r is not None and r[0] == texto + sub, r


@pytest.mark.parametrize("fuente", ["serif", "sans"])
@pytest.mark.parametrize("img", ["In", "Out", "NS", "In1"])
def test_sin_subindice_no_se_inventa(img, fuente):
    assert _subindice(_celda(img, fuente=fuente)) is None


@pytest.mark.parametrize("fuente", ["serif", "sans"])
def test_cifra_apoyada_en_la_linea_base_no_es_subindice(fuente):
    assert _subindice(_celda("In", "1", baja=0, fuente=fuente)) is None
