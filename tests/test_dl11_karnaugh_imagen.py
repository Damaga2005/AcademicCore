"""DL-11 §13.6: mapa de Karnaugh **desde imagen**, de extremo a extremo con OCR real.

La prueba dibuja con PIL mapas recuadrados de funciones al azar (lo que ella eligió es el
oráculo) en los tres estilos que lee el motor: códigos fuera con los nombres, cabecera
dentro y corchetes. Imprime cuántos salen exactos sin marca, marcados para revisar y
**errores silenciosos** (tabla distinta sin marca); lo único que se exige es **cero
silenciosos**. No hay umbral de acierto: lo acuerda la persona responsable (§13).

No es una foto ni manuscrito, y las agrupaciones (lazos dibujados) no se leen.
"""
from __future__ import annotations

import io
import random
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from test_dl11_karnaugh import _funcion, _valor
from test_dl11_vision import FUENTES, _hace_falta

N = 12                       # mapas por estilo y fuente
GRAY = {1: ["0", "1"], 2: ["00", "01", "11", "10"]}


def _png(im) -> bytes:
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


def _mapa(letras, valores, estilo: str, fuente: str, rnd: random.Random) -> bytes:
    from PIL import Image, ImageDraw, ImageFont
    n = len(letras)
    kc = {2: 1, 3: rnd.choice((1, 2)), 4: 2}[n]
    vc, vf = letras[:kc], letras[kc:]
    cc, cf = GRAY[len(vc)], GRAY[len(vf)]
    f = ImageFont.truetype(fuente, 30)
    lado = 70
    dentro = estilo == "dentro"
    nc, nf = len(cc) + dentro, len(cf) + dentro
    x0, y0 = 170, 150
    im = Image.new("L", (x0 + lado * nc + 140, y0 + lado * nf + 120), 255)
    d = ImageDraw.Draw(im)

    def centrado(t, cx, cy):
        b = f.getbbox(t)
        d.text((cx - (b[0] + b[2]) / 2, cy - (b[1] + b[3]) / 2), t, font=f, fill=0)

    for r in range(nf + 1):
        d.line([(x0, y0 + lado * r), (x0 + lado * nc, y0 + lado * r)], fill=0, width=3)
    for c in range(nc + 1):
        d.line([(x0 + lado * c, y0), (x0 + lado * c, y0 + lado * nf)], fill=0, width=3)
    for r, codf in enumerate(cf):
        for c, codc in enumerate(cc):
            v = _valor(letras, valores, dict(zip(vc, codc)) | dict(zip(vf, codf)))
            centrado(v, x0 + lado * (c + dentro + 0.5), y0 + lado * (r + dentro + 0.5))
    if dentro:
        g = ImageFont.truetype(fuente, 22)
        d.line([(x0, y0), (x0 + lado, y0 + lado)], fill=0, width=2)
        d.text((x0 + lado - 8 - g.getlength("".join(vc)), y0 + 6), "".join(vc), font=g, fill=0)
        d.text((x0 + 6, y0 + lado - 30), "".join(vf), font=g, fill=0)
        for c, t in enumerate(cc):
            centrado(t, x0 + lado * (c + 1.5), y0 + lado / 2)
        for r, t in enumerate(cf):
            centrado(t, x0 + lado / 2, y0 + lado * (r + 1.5))
    elif estilo == "fuera":
        for c, t in enumerate(cc):
            centrado(t, x0 + lado * (c + 0.5), y0 - 30)
        for r, t in enumerate(cf):
            centrado(t, x0 - 40, y0 + lado * (r + 0.5))
        centrado("".join(vc), x0 + lado * nc / 2, y0 - 95)
        centrado("".join(vf), x0 - 120, y0 + lado * nf / 2)
    else:                                          # corchetes: letra y raya donde vale 1
        for v, k in zip(vc, range(len(vc))):
            cub = [i for i, t in enumerate(cc) if t[k] == "1"]
            a, b = x0 + lado * min(cub) + 6, x0 + lado * (max(cub) + 1) - 6
            y = y0 - 20 - 45 * k
            d.line([(a, y), (b, y)], fill=0, width=2)
            centrado(v, (a + b) / 2, y - 18)
        for v, k in zip(vf, range(len(vf))):
            cub = [i for i, t in enumerate(cf) if t[k] == "1"]
            a, b = y0 + lado * min(cub) + 6, y0 + lado * (max(cub) + 1) - 6
            x = x0 - 20 - 50 * k
            d.line([(x, a), (x, b)], fill=0, width=2)
            centrado(v, x - 20, (a + b) / 2)
    return _png(im)


def _ok(t, letras, valores) -> bool:
    if t is None or set(t.variables) != set(letras):
        return False
    for bits, v in valores.items():
        asig = dict(zip(letras, bits))
        i = int("".join(str(asig[x]) for x in t.variables), 2)
        if (v == "X") != (i in t.dont_cares()):
            return False
        if v != "X" and t.value(i) != int(v):
            return False
    return True


@pytest.mark.parametrize("estilo", ["fuera", "dentro", "corchetes"])
@pytest.mark.parametrize("fuente", ["sans", "serif"])
def test_mapas_dibujados_sin_errores_silenciosos(estilo, fuente):
    _hace_falta(FUENTES[fuente])
    from academic_core.application.digital_lectura_imagen import ESTADO, leer_karnaugh
    rnd = random.Random(f"dl11-kmap-img-{estilo}-{fuente}")
    exactos = marcados = bien_marcados = 0
    silenciosos = []
    for _ in range(N):
        letras, valores = _funcion(rnd.choice((2, 3, 4)), rnd)
        letras = sorted(letras)
        b = leer_karnaugh(_mapa(letras, valores, estilo, FUENTES[fuente], rnd))
        assert b.estado == ESTADO
        lec = b.lectura
        bien = _ok(lec.tabla, letras, valores)
        if bien and not lec.revisar:
            exactos += 1
        elif lec.revisar:
            marcados += 1
            bien_marcados += bien
        else:
            silenciosos.append((letras, lec.columnas, lec.filas, lec.error))
    print(f"\nDL-11 Karnaugh sintético {estilo}/{fuente}: {exactos}/{N} exactos sin marca, "
          f"{marcados} marcados ({bien_marcados} con la tabla bien), "
          f"{len(silenciosos)} silenciosos")
    assert not silenciosos, silenciosos


def test_mapa_sin_rejilla_falla_cerrado():
    _hace_falta(FUENTES["sans"])
    from PIL import Image, ImageDraw, ImageFont

    from academic_core.application.digital_lectura_imagen import leer_karnaugh
    im = Image.new("L", (400, 200), 255)
    ImageDraw.Draw(im).text((20, 60), "0 1 1 0", font=ImageFont.truetype(FUENTES["sans"], 40),
                            fill=0)
    b = leer_karnaugh(_png(im))
    assert b.lectura.tabla is None and "rejilla" in b.lectura.error


def _con_lazos(png: bytes, rnd: random.Random) -> bytes:
    """El mismo mapa en color con lazos punteados de colores encima (elipses que cruzan las
    rayas de la rejilla y pasan por encima de los valores), como en las guías de clase."""
    from PIL import Image, ImageDraw
    im = Image.open(io.BytesIO(png)).convert("RGB")
    d = ImageDraw.Draw(im)
    w, h = im.size
    for _ in range(rnd.choice((1, 2, 3))):
        color = rnd.choice([(230, 60, 30), (40, 200, 220), (40, 180, 40), (90, 90, 230)])
        cx, cy = rnd.randint(170, w - 140), rnd.randint(150, h - 120)
        rx, ry = rnd.randint(30, 120), rnd.randint(25, 80)
        import math
        for k in range(48):
            a = 2 * math.pi * k / 48
            x, y = cx + rx * math.cos(a), cy + ry * math.sin(a)
            d.ellipse([x - 2, y - 2, x + 2, y + 2], fill=color)
    return _png(im)


@pytest.mark.parametrize("estilo", ["fuera", "dentro"])
def test_mapas_con_lazos_de_color_sin_errores_silenciosos(estilo):
    _hace_falta(FUENTES["serif"])
    from academic_core.application.digital_lectura_imagen import leer_karnaugh
    rnd = random.Random(f"dl11-kmap-lazos-{estilo}")
    exactos = marcados = bien_marcados = 0
    silenciosos = []
    for _ in range(N):
        letras, valores = _funcion(rnd.choice((2, 3, 4)), rnd)
        letras = sorted(letras)
        lec = leer_karnaugh(_con_lazos(_mapa(letras, valores, estilo, FUENTES["serif"], rnd),
                                       rnd)).lectura
        bien = _ok(lec.tabla, letras, valores)
        if bien and not lec.revisar:
            exactos += 1
        elif lec.revisar:
            marcados += 1
            bien_marcados += bien
        else:
            silenciosos.append((letras, lec.error))
    print(f"\nDL-11 Karnaugh con lazos {estilo}: {exactos}/{N} exactos sin marca, "
          f"{marcados} marcados ({bien_marcados} con la tabla bien), "
          f"{len(silenciosos)} silenciosos")
    assert not silenciosos, silenciosos


def test_solo_negro_y_oscuro():
    _hace_falta(FUENTES["sans"])
    import numpy as np
    from PIL import Image, ImageDraw

    from academic_core.infrastructure import vision as V
    gris = Image.new("L", (120, 80), 255)
    ImageDraw.Draw(gris).line([(0, 40), (120, 40)], fill=0, width=3)
    assert V.solo_negro(_png(gris)) is None                    # sin color: nada que quitar
    im = gris.convert("RGB")
    d = ImageDraw.Draw(im)
    d.line([(60, 0), (60, 80)], fill=(230, 60, 30), width=6)   # trazo de color que corta la raya
    d.text((10, 5), "1", fill=(230, 60, 30))
    n = V.solo_negro(_png(im))
    assert n is not None
    assert (n[:, 55:66] < 128).sum() >= 3 * 6                  # la raya negra, recosida
    assert (n[0:30, 55:66] < 128).sum() == 0                   # el trazo de color, fuera
    o = V.oscuro(_png(im))
    assert int(o[0:20, 8:20].min()) < 100                      # el «1» naranja, oscuro
    assert int(np.asarray(im.convert("L"))[0:20, 8:20].min()) > 100


def test_esquina_libre():
    _hace_falta(FUENTES["serif"])
    from PIL import Image, ImageDraw, ImageFont

    from academic_core.infrastructure import vision as V
    f = ImageFont.truetype(FUENTES["serif"], 26)
    im = Image.new("L", (240, 220), 255)
    d = ImageDraw.Draw(im)
    x, y, c = 150, 140, 60                     # esquina de la primera celda de valores
    d.line([(x - c, y - c), (x, y)], fill=0, width=3)
    d.line([(x, y - c), (x + 80, y - c)], fill=0, width=3)
    d.line([(x - c, y), (x + 80, y)], fill=0, width=3)
    d.text((x - c + 22, y - c - 34), "AB", font=f, fill=0)
    d.text((x - c - 28, y - c + 22), "CD", font=f, fill=0)
    import cv2
    import numpy as np
    gris = cv2.imdecode(np.frombuffer(_png(im), np.uint8), 0)
    t = V.esquina_libre(gris, x, y, c)
    assert t is not None and t[0] == "AB CD", t
    # sin diagonal que llegue a la esquina: None
    blanco = np.full_like(gris, 255)
    assert V.esquina_libre(blanco, x, y, c) is None
