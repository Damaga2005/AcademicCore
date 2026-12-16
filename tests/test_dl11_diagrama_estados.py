# SPDX-License-Identifier: MIT
"""DL-11 §13.6: pruebas de lectura de **diagramas de estados** (dominio, visión+OCR y UI)."""
from __future__ import annotations

import io
import math
from pathlib import Path

import pytest

from academic_core.domain.digital import lectura_diagrama_estados as LDE
from academic_core.domain.digital.seq import fsm as F
from academic_core.domain.digital.seq import texto as FT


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


# -- 1. Dominio puro (sin OpenCV ni Qt) -------------------------------------------------------

def test_moore_completo_construye_fsm_equivalente():
    estados = [
        LDE.EstadoImg(100, 150, 40, "S0/0", 95, doble=True),
        LDE.EstadoImg(300, 150, 40, "S1/1", 92),
    ]
    arcos = [
        LDE.ArcoImg(0, 0, "0", 90, (80, 60, 120, 90)),
        LDE.ArcoImg(0, 1, "1", 91, (180, 100, 220, 130)),
        LDE.ArcoImg(1, 0, "0", 88, (180, 180, 220, 210)),
        LDE.ArcoImg(1, 1, "1", 94, (280, 60, 320, 90)),
    ]
    lec = LDE.leer_diagrama_estados(estados, arcos)
    assert lec.error is None
    assert lec.fsm is not None
    assert not lec.revisar
    assert lec.tipo == "moore"
    assert lec.inicial == "S0"
    esperada = F.desde_arcos(
        "moore", ("X",), ("Z",), ("S0", "S1"), "S0",
        [F.Arco("S0", "0", "S0"), F.Arco("S0", "1", "S1"),
         F.Arco("S1", "0", "S0"), F.Arco("S1", "1", "S1")],
        salidas_moore={"S0": "0", "S1": "1"},
    )
    assert F.distinguir(lec.fsm, esperada) is None
    # Round-trip de texto canónico
    assert F.distinguir(FT.desde_texto(lec.texto()), esperada) is None


def test_mealy_con_condiciones_multiples_y_flecha_inicial():
    estados = [
        LDE.EstadoImg(100, 150, 40, "A", 96),
        LDE.EstadoImg(300, 150, 40, "B", 95),
    ]
    arcos = [
        LDE.ArcoImg(0, 0, "0/0", 92),
        LDE.ArcoImg(0, 1, "1/0", 93),
        LDE.ArcoImg(1, 0, "0/0", 91),
        LDE.ArcoImg(1, 1, "1/1", 90),
    ]
    lec = LDE.leer_diagrama_estados(estados, arcos, inicial=0)
    assert lec.error is None and lec.fsm is not None
    assert lec.tipo == "mealy" and lec.inicial == "A"
    assert lec.fsm.salida[("B", 1)] == "1"
    assert lec.fsm.salida[("A", 1)] == "0"


def test_bits_ambiguos_ocr_se_corrigen_pero_marcan_revisar():
    estados = [LDE.EstadoImg(100, 150, 40, "S0/O", 90, doble=True)]
    arcos = [LDE.ArcoImg(0, 0, "O, l", 90)]
    lec = LDE.leer_diagrama_estados(estados, arcos)
    assert lec.error is None and lec.fsm is not None
    assert lec.revisar is True
    assert any("O/I/l" in a for a in lec.avisos)
    assert lec.fsm.salida["S0"] == "0"


def test_diagrama_incompleto_falla_cerrado_pero_da_borrador_editable():
    estados = [
        LDE.EstadoImg(100, 150, 40, "S0/0", 95, doble=True),
        LDE.EstadoImg(300, 150, 40, "S1/1", 95),
    ]
    # Falta transición para X=1 desde S1
    arcos = [
        LDE.ArcoImg(0, 0, "0", 95),
        LDE.ArcoImg(0, 1, "1", 95),
        LDE.ArcoImg(1, 0, "0", 95),
    ]
    lec = LDE.leer_diagrama_estados(estados, arcos)
    assert lec.error is None
    assert lec.fsm is None
    assert lec.revisar is True
    assert "?" in lec.texto()


@pytest.mark.parametrize("estados,arcos,clave", [
    ([], [], "dd.fsm_img.sin_estados"),
    ([LDE.EstadoImg(10, 10, 20, "S0")], [], "dd.fsm_img.sin_arcos"),
    ([LDE.EstadoImg(10, 10, 20, "???")], [LDE.ArcoImg(0, 0, "0")], "dd.fsm_img.estado_sin_nombre"),
    ([LDE.EstadoImg(10, 10, 20, "S0"), LDE.EstadoImg(50, 10, 20, "S0")],
     [LDE.ArcoImg(0, 1, "0")], "dd.fsm_img.estado_repetido"),
    ([LDE.EstadoImg(10, 10, 20, "S0/0")], [LDE.ArcoImg(0, 0, "0/1")], "dd.fsm_img.mezcla_moore_mealy"),
    ([LDE.EstadoImg(10, 10, 20, "S0/0")], [LDE.ArcoImg(0, 0, "0"), LDE.ArcoImg(0, 0, "01")],
     "dd.fsm_img.ancho_entrada"),
])
def test_errores_cerrados(estados, arcos, clave):
    lec = LDE.leer_diagrama_estados(estados, arcos)
    assert lec.error is not None and lec.error.clave == clave


# -- 2. Extremo a extremo con imagen sintética y OCR real -------------------------------------

def _flecha(draw, x0: int, y0: int, x1: int, y1: int, w: int = 3):
    draw.line((x0, y0, x1, y1), fill=0, width=w)
    ang = math.atan2(y1 - y0, x1 - x0)
    tam = 14
    p1 = (x1 - tam * math.cos(ang - 0.45), y1 - tam * math.sin(ang - 0.45))
    p2 = (x1 - tam * math.cos(ang + 0.45), y1 - tam * math.sin(ang + 0.45))
    draw.polygon([(x1, y1), p1, p2], fill=0)


def _dibujar_fsm_moore() -> bytes:
    from PIL import Image, ImageDraw, ImageFont
    font = ImageFont.truetype(_FUENTE, 24)
    im = Image.new("L", (640, 320), 255)
    d = ImageDraw.Draw(im)
    r = 48
    c0, c1 = (170, 175), (470, 175)
    # Estado S0 (doble círculo = inicial), Moore salida 0 bajo barra horizontal
    d.ellipse((c0[0] - r, c0[1] - r, c0[0] + r, c0[1] + r), outline=0, width=3)
    d.ellipse((c0[0] - r + 8, c0[1] - r + 8, c0[0] + r - 8, c0[1] + r - 8), outline=0, width=2)
    d.line((c0[0] - 28, c0[1], c0[0] + 28, c0[1]), fill=0, width=2)
    d.text((c0[0] - 16, c0[1] - 32), "S0", font=font, fill=0)
    d.text((c0[0] - 7, c0[1] + 5), "0", font=font, fill=0)
    # Estado S1, Moore salida 1 bajo barra horizontal
    d.ellipse((c1[0] - r, c1[1] - r, c1[0] + r, c1[1] + r), outline=0, width=3)
    d.line((c1[0] - 34, c1[1], c1[0] + 34, c1[1]), fill=0, width=2)
    d.text((c1[0] - 16, c1[1] - 32), "S1", font=font, fill=0)
    d.text((c1[0] - 7, c1[1] + 5), "1", font=font, fill=0)
    # Flecha S0 -> S1 (arriba): etiqueta 1
    _flecha(d, c0[0] + r + 2, c0[1] - 18, c1[0] - r - 2, c1[1] - 18)
    d.text((312, 120), "1", font=font, fill=0)
    # Flecha S1 -> S0 (abajo): etiqueta 0
    _flecha(d, c1[0] - r - 2, c1[1] + 18, c0[0] + r + 2, c0[1] + 18)
    d.text((312, 204), "0", font=font, fill=0)
    # Autobucle en S0 (arriba): etiqueta 0
    d.arc((c0[0] - 24, c0[1] - r - 56, c0[0] + 24, c0[1] - r + 14), 170, 10, fill=0, width=3)
    d.text((c0[0] - 8, c0[1] - r - 86), "0", font=font, fill=0)
    # Autobucle en S1 (arriba): etiqueta 1
    d.arc((c1[0] - 24, c1[1] - r - 56, c1[0] + 24, c1[1] - r + 14), 170, 10, fill=0, width=3)
    d.text((c1[0] - 8, c1[1] - r - 86), "1", font=font, fill=0)
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return buf.getvalue()


def test_diagrama_estados_moore_desde_imagen_ocr_real():
    from test_dl11_vision import _hace_falta
    _hace_falta(_FUENTE)
    from academic_core.application import digital_lectura_imagen as LI
    borr = LI.leer_imagen(_dibujar_fsm_moore(), "diagrama_estados")
    assert isinstance(borr, LI.BorradorDiagramaEstados)
    lec = borr.lectura
    assert lec.error is None, (lec.error, lec.avisos, borr.texto)
    assert lec.fsm is not None, (lec.avisos, borr.texto)
    esperada = F.desde_arcos(
        "moore", ("X",), ("Z",), ("S0", "S1"), "S0",
        [F.Arco("S0", "0", "S0"), F.Arco("S0", "1", "S1"),
         F.Arco("S1", "0", "S0"), F.Arco("S1", "1", "S1")],
        salidas_moore={"S0": "0", "S1": "1"},
    )
    assert F.distinguir(lec.fsm, esperada) is None


# -- 3. Integración UI en «Desde imagen» y edición directa en superposición (§13.4) -----------

def test_ui_diagrama_estados_y_edicion_superposicion(qtbot):
    from academic_core.application import digital_lectura_imagen as LI
    from academic_core.ui.digital_desde_imagen_view import DigitalDesdeImagenView
    v = DigitalDesdeImagenView()
    qtbot.addWidget(v)
    enviadas = []
    v.enviar_fsm.connect(enviadas.append)
    lec = LDE.leer_diagrama_estados(
        [LDE.EstadoImg(100, 150, 40, "S0/0", 50, doble=True),
         LDE.EstadoImg(300, 150, 40, "S1/1", 95)],
        [LDE.ArcoImg(0, 0, "0", 95), LDE.ArcoImg(0, 1, "1", 95),
         LDE.ArcoImg(1, 0, "0", 95), LDE.ArcoImg(1, 1, "1", 95)],
    )
    borr = LI.BorradorDiagramaEstados(lec, lec.texto(), "sha", elementos=lec.elementos)
    v._datos = b"x"
    v._leido(borr)
    assert v.btn_secuencial.isEnabled() and not v.btn_algebra.isEnabled()
    # Edición directa sobre la caja superpuesta (quita marca dudosa)
    v.seleccionar_elemento(0)
    assert v.imagen.elementos[0].dudoso is True
    assert v.corregir_elemento(0, "S0/0") is True
    assert v.imagen.elementos[0].dudoso is False
    # Confirmar hacia Secuencial
    assert v.confirmar_secuencial() is not None
    assert len(enviadas) == 1
    assert FT.desde_texto(enviadas[0]).inicial == "S0"
