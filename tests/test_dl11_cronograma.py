# SPDX-License-Identifier: MIT
"""DL-11 §13.6: pruebas de lectura de **cronogramas / formas de onda** (dominio, visión+OCR y UI)."""
from __future__ import annotations

import io
from pathlib import Path

import pytest

from academic_core.domain.digital import lectura_cronograma as LC
from academic_core.errors import ValidationError


def _buscar_dejavu() -> str:
    cands = ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
    try:
        import matplotlib
        cands.append(str(Path(matplotlib.__file__).parent / "mpl-data" / "fonts" / "ttf" / "DejaVuSans.ttf"))
    except Exception:
        pass
    cands.append("C:/Windows/Fonts/arial.ttf")
    return next((c for c in cands if Path(c).exists()), cands[0])


_FUENTE = _buscar_dejavu()


# -- 1. Dominio puro --------------------------------------------------------------------------

def test_cronograma_csv_y_vectores_banco_pruebas():
    pistas = [
        LC.PistaImg("A", ("0", "0", "1", "1"), 96, (10, 10, 40, 30), (60, 10, 300, 30)),
        LC.PistaImg("B", ("0", "1", "0", "1"), 95, (10, 50, 40, 70), (60, 50, 300, 70)),
        LC.PistaImg("Y", ("0", "1", "1", "X"), 94, (10, 90, 40, 110), (60, 90, 300, 110)),
    ]
    lec = LC.leer_cronograma(pistas)
    assert lec.error is None
    assert lec.senales == ("A", "B", "Y")
    assert lec.n_pasos == 4
    assert lec.revisar is True  # por la X en Y
    # Round-trip CSV
    lec2 = LC.confirmar_cronograma_csv(lec.a_csv())
    assert lec2.senales == lec.senales and lec2.valores == lec.valores
    # Conversión a vectores de banco de pruebas
    vecs = lec.a_vectores(entradas=("A", "B"), salidas=("Y",))
    assert len(vecs) == 4
    assert vecs[0].entradas == (("A", 0), ("B", 0)) and vecs[0].esperadas == (("Y", 0),)
    assert vecs[3].esperadas == (("Y", None),)   # X -> indiferente (None)


def test_cronograma_entrada_no_binaria_en_vectores_falla():
    lec = LC.leer_cronograma([LC.PistaImg("A", ("0", "X"), 95)])
    with pytest.raises(ValidationError):
        lec.a_vectores(entradas=("A",))


@pytest.mark.parametrize("pistas,clave", [
    ([], "dd.crono_img.sin_pistas"),
    ([LC.PistaImg("???", ("0", "1"))], "dd.crono_img.nombre_invalido"),
    ([LC.PistaImg("A", ("0", "1")), LC.PistaImg("A", ("1", "0"))], "dd.crono_img.nombre_repetido"),
    ([LC.PistaImg("A", ())], "dd.crono_img.sin_pasos"),
    ([LC.PistaImg("A", ("0", "1")), LC.PistaImg("B", ("0",))], "dd.crono_img.longitudes_distintas"),
    ([LC.PistaImg("A", ("0", "2"))], "dd.crono_img.valor_invalido"),
])
def test_cronograma_errores_cerrados(pistas, clave):
    lec = LC.leer_cronograma(pistas)
    assert lec.error is not None and lec.error.clave == clave


# -- 2. Extremo a extremo con imagen sintética y OCR real -------------------------------------

def _dibujar_cronograma(senales: list[tuple[str, str]], paso_px: int = 56) -> bytes:
    from PIL import Image, ImageDraw, ImageFont
    font = ImageFont.truetype(_FUENTE, 22)
    n_pasos = len(senales[0][1])
    x_ini = 120
    alto_banda = 44
    sep = 32
    w = x_ini + n_pasos * paso_px + 30
    h = 25 + len(senales) * (alto_banda + sep)
    im = Image.new("L", (w, h), 255)
    d = ImageDraw.Draw(im)
    for idx, (nom, niveles) in enumerate(senales):
        y_top = 25 + idx * (alto_banda + sep)
        y_bot = y_top + alto_banda
        y_mid = (y_top + y_bot) // 2
        d.text((18, y_mid - 12), nom, font=font, fill=0)
        prev_y = None
        for k, niv in enumerate(niveles):
            sx0 = x_ini + k * paso_px
            sx1 = sx0 + paso_px
            if niv == "1":
                y = y_top
                if prev_y is not None and prev_y != y:
                    d.line((sx0, prev_y, sx0, y), fill=0, width=3)
                d.line((sx0, y, sx1, y), fill=0, width=3)
                prev_y = y
            elif niv == "0":
                y = y_bot
                if prev_y is not None and prev_y != y:
                    d.line((sx0, prev_y, sx0, y), fill=0, width=3)
                d.line((sx0, y, sx1, y), fill=0, width=3)
                prev_y = y
            elif niv == "Z":
                if prev_y is not None:
                    d.line((sx0, prev_y, sx0, y_mid), fill=0, width=3)
                d.line((sx0, y_mid, sx1, y_mid), fill=0, width=3)
                prev_y = y_mid
            else:  # X: doble rail
                d.line((sx0, y_top, sx1, y_top), fill=0, width=3)
                d.line((sx0, y_bot, sx1, y_bot), fill=0, width=3)
                d.line((sx0, y_top, sx0, y_bot), fill=0, width=3)
                prev_y = None
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return buf.getvalue()


def test_cronograma_desde_imagen_ocr_real():
    from test_dl11_vision import _hace_falta
    _hace_falta(_FUENTE)
    from academic_core.application import digital_lectura_imagen as LI
    esperadas = [
        ("CLK", "01010101"),
        ("A",   "00110011"),
        ("B",   "01100110"),
        ("Y",   "010110ZX"),
    ]
    borr = LI.leer_imagen(_dibujar_cronograma(esperadas), "cronograma")
    assert isinstance(borr, LI.BorradorCronograma)
    lec = borr.lectura
    assert lec.error is None, (lec.error, borr.texto)
    assert lec.senales == tuple(n for n, _ in esperadas)
    assert lec.valores == tuple(tuple(v) for _, v in esperadas)


# -- 3. Integración UI en «Desde imagen» ------------------------------------------------------

def test_ui_cronograma_envia_csv_a_comprobacion(qtbot):
    from academic_core.application import digital_lectura_imagen as LI
    from academic_core.ui.digital_desde_imagen_view import DigitalDesdeImagenView
    v = DigitalDesdeImagenView()
    qtbot.addWidget(v)
    enviados = []
    v.enviar_cronograma.connect(enviados.append)
    lec = LC.leer_cronograma([
        LC.PistaImg("A", ("0", "1"), 95),
        LC.PistaImg("Y", ("1", "0"), 95),
    ])
    borr = LI.BorradorCronograma(lec, lec.texto(), "sha", elementos=lec.elementos)
    v._datos = b"x"
    v._leido(borr)
    assert v.btn_cronograma.isEnabled() and not v.btn_algebra.isEnabled()
    assert v.confirmar_cronograma() is not None
    assert len(enviados) == 1
    assert "A,Y" in enviados[0] and "0,1" in enviados[0]
