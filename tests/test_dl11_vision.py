"""DL-11: visión local de extremo a extremo (imagen → OCR → lectura) y sus fallos.

Las imágenes las dibuja **esta prueba** con PIL a partir de una expresión o una tabla
elegidas al azar (semillas fijas); lo que se espera es la expresión o la tabla de partida,
no algo calculado con el código que se prueba. Lo que se exige:

- **ninguna lectura errónea sin marcar** («silenciosa»): o coincide con lo dibujado, o sale
  con ``revisar`` (o sin expresión). La tasa de aciertos se **mide y se imprime**; no hay
  umbral de aceptación en esta prueba (el del §13.5, 80 %, se aplica a los ejercicios
  oficiales en ``test_dl11_umbral_aceptacion.py``);
- las tablas dibujadas (rejilla de líneas, marcos sueltos tipo HTML con cabecera gris y
  tabla escrita como texto) se leen enteras;
- cancelar mata Tesseract enseguida, el tiempo máximo se cumple, la falta de OpenCV o de
  Tesseract se dice con lo que hay que instalar, y ``cargar`` falla cerrado.

Sin OpenCV o sin Tesseract las pruebas que los necesitan se saltan, salvo que
``ACADEMICCORE_EXIGIR_EXTERNOS`` incluya ``tesseract`` (entonces fallan).
"""
from __future__ import annotations

import io
import os
import random
import stat
import sys
import threading
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from test_dl11_lectura import _al_azar, _maqueta

from academic_core.domain.digital.boolean import parse_expr
from academic_core.domain.digital.boolean.truth import (
    truth_table_from_indices,
)
from academic_core.errors import InfrastructureError

EXIGIDO = "tesseract" in os.environ.get("ACADEMICCORE_EXIGIR_EXTERNOS", "").split(",")

def _mpl_fuente(nombre: str) -> str:
    try:
        import matplotlib
        return str(Path(matplotlib.__file__).parent / "mpl-data" / "fonts" / "ttf" / nombre)
    except Exception:
        return ""


def _primera_fuente(*candidatas: str) -> str:
    for c in candidatas:
        if c and os.path.isfile(c):
            return c
    return candidatas[0]


FUENTES = {
    "mono": _primera_fuente(
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        _mpl_fuente("DejaVuSansMono.ttf"),
        "C:/Windows/Fonts/consola.ttf",
    ),
    "sans": _primera_fuente(
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        _mpl_fuente("DejaVuSans.ttf"),
        "C:/Windows/Fonts/arial.ttf",
    ),
    "serif": _primera_fuente(
        "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
        _mpl_fuente("DejaVuSerif.ttf"),
        "C:/Windows/Fonts/times.ttf",
    ),
}
N_EXPRESIONES = 20        # por fuente


def _hace_falta(*fuentes: str):
    from academic_core.infrastructure import vision as V
    falta = list(V.disponibilidad()["falta"])
    try:
        import PIL  # noqa: F401
    except ImportError:
        falta.append("falta Pillow (para dibujar las imágenes de la prueba)")
    falta += [f"falta la fuente {f}" for f in fuentes if not os.path.isfile(f)]
    if falta:
        if EXIGIDO:
            pytest.fail("; ".join(falta))
        pytest.skip("; ".join(falta))


@pytest.fixture
def vision():
    _hace_falta()
    from academic_core.infrastructure import vision as V
    return V


# -- dibujo ------------------------------------------------------------------------------------

def _png(im) -> bytes:
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


def _expresion(chars, barras, fuente, tam=40) -> bytes:
    from PIL import Image, ImageDraw, ImageFont
    f = ImageFont.truetype(fuente, tam)
    texto, pos = "", []
    for c in chars:
        if c == "+":
            texto += " "
        x0 = f.getlength(texto)
        texto += c
        pos.append((x0, f.getlength(texto)))
        if c == "+":
            texto += " "
    asc, desc = f.getmetrics()
    alto = asc + desc + 30 + 8 * max([n for *_r, n in barras] or [0])
    im = Image.new("L", (int(f.getlength(texto)) + 40, alto), 255)
    d = ImageDraw.Draw(im)
    base = alto - asc - desc - 10
    d.text((20, base), texto, font=f, fill=0)
    techo = base + f.getbbox("A")[1]
    for i0, i1, n in barras:
        y = techo - 5 - 7 * (n - 1)
        d.line([(20 + pos[i0][0] + 2, y), (20 + pos[i1][1] - 2, y)], fill=0, width=2)
    return _png(im)


def _tabla_al_azar(rng: random.Random, k: int, salidas=("F",)):
    filas = []
    for i in range(2 ** k):
        bits = format(i, f"0{k}b")
        filas.append((bits, "".join(rng.choice("01X" if rng.random() < 0.2 else "01")
                                    for _ in salidas)))
    rng.shuffle(filas)
    return "ABCD"[:k], salidas, filas


def _tabla(entradas, salidas, filas, estilo: str, fuente=FUENTES["sans"]) -> bytes:
    from PIL import Image, ImageDraw, ImageFont
    f = ImageFont.truetype(fuente, 28)
    cab = [*entradas, *salidas]
    cuerpo = [[*bits, *sal] for bits, sal in filas]
    if estilo == "texto":
        lineas = [" ".join(entradas) + " | " + " ".join(salidas)]
        lineas += [" ".join(bits) + " | " + " ".join(sal) for bits, sal in filas]
        im = Image.new("L", (40 + int(max(f.getlength(t) for t in lineas)), 40 + 44 * len(lineas)),
                       255)
        d = ImageDraw.Draw(im)
        for i, t in enumerate(lineas):
            d.text((20, 20 + 44 * i), t, font=f, fill=0)
        return _png(im)
    an, al = 60, 46
    w, h = 40 + an * len(cab), 40 + al * (len(cuerpo) + 1)
    im = Image.new("L", (w, h), 255)
    d = ImageDraw.Draw(im)
    for r, fila in enumerate([cab, *cuerpo]):
        for c, t in enumerate(fila):
            x, y = 20 + an * c, 20 + al * r
            if estilo == "html":       # marcos sueltos y cabecera gris
                d.rectangle([x + 2, y + 2, x + an - 2, y + al - 2],
                            fill=215 if r == 0 else 255, outline=170)
            tw = f.getlength(t)
            d.text((x + (an - tw) / 2, y + 8), t, font=f, fill=0)
    if estilo == "rejilla":
        for r in range(len(cuerpo) + 2):
            d.line([(20, 20 + al * r), (20 + an * len(cab), 20 + al * r)], fill=0, width=2)
        for c in range(len(cab) + 1):
            d.line([(20 + an * c, 20), (20 + an * c, h - 20)], fill=0, width=2)
    return _png(im)


# -- expresiones de extremo a extremo -----------------------------------------------------------

@pytest.mark.parametrize("fuente", sorted(FUENTES))
def test_expresiones_dibujadas_sin_errores_silenciosos(fuente):
    _hace_falta(FUENTES[fuente])
    from academic_core.application.digital_lectura_imagen import ESTADO, leer_expresion
    exactas = propuestas = marcadas = 0
    silenciosas = []
    for s in range(N_EXPRESIONES):
        rng = random.Random(1000 + s)
        e = _al_azar(rng, rng.choice((1, 2)))
        chars, barras, texto = _maqueta(e)
        b = leer_expresion(_expresion(chars, barras, FUENTES[fuente]))
        assert b.estado == ESTADO
        lec, esperada = b.lectura, parse_expr(texto)
        if lec.expr == esperada and not lec.revisar:
            exactas += 1
        elif lec.revisar:
            marcadas += 1
            propuestas += lec.expr == esperada
        else:
            silenciosas.append((texto, lec.texto))
    print(f"\nDL-11 sintético {fuente}: {exactas}/{N_EXPRESIONES} exactas sin marca, "
          f"{marcadas} marcadas ({propuestas} con la propuesta correcta), "
          f"{len(silenciosas)} silenciosas")
    assert not silenciosas


def test_expresion_sin_tinta_y_cadena(vision):
    from PIL import Image, ImageDraw, ImageFont

    from academic_core.application.digital_lectura_imagen import leer_expresion
    blanco = _png(Image.new("L", (200, 60), 255))
    lec = leer_expresion(blanco).lectura
    assert lec.expr is None and lec.revisar and lec.error
    f = ImageFont.truetype(FUENTES["mono"], 40)
    im = Image.new("L", (520, 80), 255)
    ImageDraw.Draw(im).text((20, 15), "F = A + B = B + A", font=f, fill=0)
    lec = leer_expresion(_png(im)).lectura
    exacta = (lec.nombre == "F" and lec.igualdades == (parse_expr("A+B"), parse_expr("B+A"))
              and not lec.avisos)
    # medido (Tesseract 5.3.4, DejaVu Sans Mono): «B+H+A», que sale con aviso
    assert exacta or lec.revisar, lec


# -- tablas ------------------------------------------------------------------------------------

@pytest.mark.parametrize("estilo", ["rejilla", "html", "texto"])
@pytest.mark.parametrize("semilla", range(3))
def test_tablas_dibujadas(estilo, semilla, vision):
    from academic_core.application.digital_lectura_imagen import leer_tabla
    rng = random.Random(semilla)
    k = 2 + semilla % 2
    entradas, salidas, filas = _tabla_al_azar(rng, k)
    b = leer_tabla(_tabla(entradas, salidas, filas, estilo))
    t = b.lectura.tabla
    assert t is not None, (b.lectura.error, b.celdas)
    if tuple(c for c in b.celdas[0] if c not in ("|", "")) != (*entradas, *salidas):
        assert b.lectura.revisar, b.celdas          # una cabecera mal leída sale marcada
    assert tuple(t.variables) == tuple(entradas) and tuple(t.outputs) == salidas
    for bits, sal in filas:
        i = int(bits, 2)
        for s, v in zip(salidas, sal):
            if v == "X":
                assert i in t.dont_cares(s), (bits, s)
            else:
                assert t.value(i, s) == int(v), (bits, s, b.celdas)


# -- cancelación, tiempo máximo, dependencias ----------------------------------------------------

def _falso_tesseract(tmp_path, cuerpo: str, idiomas="eng") -> str:
    if os.name == "nt":
        ruta = tmp_path / "tesseract.cmd"
        if cuerpo.strip().startswith("sleep "):
            segs = cuerpo.strip().split()[1]
            cmd_cuerpo = f'"{sys.executable}" -c "import time; time.sleep({segs})"'
        elif "exit 3" in cuerpo:
            cmd_cuerpo = 'echo roto 1>&2\r\nexit /b 3'
        else:
            cmd_cuerpo = "exit /b 0"
        ruta.write_text(
            "@echo off\r\n"
            f'if "%~1"=="--list-langs" (echo List& echo {idiomas}& exit /b 0)\r\n'
            + cmd_cuerpo + "\r\n",
            encoding="utf-8",
        )
        return str(ruta)
    ruta = tmp_path / "tesseract"
    ruta.write_text("#!/bin/sh\n"
                    f'if [ "$1" = "--list-langs" ]; then printf "List\\n{idiomas}\\n"; exit 0; fi\n'
                    + cuerpo + "\n")
    ruta.chmod(ruta.stat().st_mode | stat.S_IEXEC)
    return str(ruta)


def test_cancelar_mata_tesseract(tmp_path, monkeypatch, vision):
    monkeypatch.setenv("ACADEMICCORE_TESSERACT", _falso_tesseract(tmp_path, "sleep 30"))
    import numpy as np
    c = vision.Cancelacion()
    threading.Timer(0.3, c.cancelar).start()
    t0 = time.monotonic()
    with pytest.raises(vision.Cancelado):
        vision.glifos(np.full((40, 40), 255, np.uint8), cancelacion=c)
    assert time.monotonic() - t0 < 5
    # ya cancelada: no se llega a lanzar
    with pytest.raises(vision.Cancelado):
        vision.palabras(np.full((40, 40), 255, np.uint8), cancelacion=c)


def test_tiempo_maximo_y_fallo_de_tesseract(tmp_path, monkeypatch, vision):
    import numpy as np
    img = np.full((40, 40), 255, np.uint8)
    monkeypatch.setenv("ACADEMICCORE_TESSERACT", _falso_tesseract(tmp_path, "sleep 30"))
    t0 = time.monotonic()
    with pytest.raises(InfrastructureError, match="tardó"):
        vision._tesseract(img, [], None, tiempo=0.3)
    assert time.monotonic() - t0 < 5
    monkeypatch.setenv("ACADEMICCORE_TESSERACT",
                       _falso_tesseract(tmp_path, "echo roto >&2; exit 3"))
    with pytest.raises(InfrastructureError, match="falló"):
        vision.glifos(img)


def test_dependencias_que_faltan(tmp_path, monkeypatch):
    from academic_core.application import digital_lectura_imagen as LI
    from academic_core.infrastructure import vision as V
    monkeypatch.setenv("ACADEMICCORE_TESSERACT", str(tmp_path / "no-existe"))
    d = V.disponibilidad()
    assert d["tesseract"] is None and any("Tesseract" in f for f in d["falta"])
    with pytest.raises(V.VisionNoDisponible, match="tesseract"):
        V.exigir()
    with pytest.raises(V.VisionNoDisponible):
        LI.leer_expresion(b"\x89PNG")
    with pytest.raises(V.VisionNoDisponible):
        LI.leer_tabla(b"\x89PNG")
    monkeypatch.setenv("ACADEMICCORE_TESSERACT", _falso_tesseract(tmp_path, "exit 0", "spa"))
    assert any("eng" in f for f in V.disponibilidad()["falta"])
    # sin OpenCV
    monkeypatch.setitem(sys.modules, "cv2", None)
    with pytest.raises(V.VisionNoDisponible, match="opencv-python-headless"):
        V.cargar(b"x")
    assert V.disponibilidad()["opencv"] is None


def test_cargar_falla_cerrado(monkeypatch, vision):
    import numpy as np
    from PIL import Image
    for malo in (b"", "texto", b"esto no es una imagen"):
        with pytest.raises(InfrastructureError):
            vision.cargar(malo)
    monkeypatch.setattr(vision, "MAX_BYTES", 10)
    with pytest.raises(InfrastructureError, match="50 MiB"):
        vision.cargar(_png(Image.new("L", (30, 30), 255)))
    monkeypatch.undo()
    monkeypatch.setattr(vision, "MAX_LADO", 20)
    with pytest.raises(InfrastructureError, match="grande"):
        vision.cargar(_png(Image.new("L", (30, 10), 255)))
    monkeypatch.undo()
    # transparencia sobre blanco y 16 bits
    rgba = Image.new("RGBA", (10, 10), (0, 0, 0, 0))
    assert int(vision.cargar(_png(rgba)).min()) == 255
    g16 = Image.fromarray(np.full((10, 10), 40000, np.uint16))
    assert vision.cargar(_png(g16)).dtype == np.uint8


# -- comparar ----------------------------------------------------------------------------------

def test_comparar():
    from academic_core.application.digital_lectura_imagen import comparar
    t = truth_table_from_indices(("A", "B"), [2])          # A=1, B=0 (A es el bit alto)
    assert comparar(parse_expr("A*B'"), t).equivalentes
    assert not comparar(parse_expr("A+B"), t).equivalentes
    # una fila indiferente no cuenta
    assert comparar(parse_expr("A"), truth_table_from_indices(("A", "B"), [2], [3])).equivalentes
    assert comparar("A*B'", "(A'+B)'").equivalentes
    with pytest.raises(ValueError, match="no están en la tabla"):
        comparar(parse_expr("A*C"), t)


def test_tuneles_pentagonales():
    # medido: Berkeley CS61C (reservado 10), terminales tunel con la letra dentro;
    # un pentagon vacio (un cuerpo de puerta) no es un terminal
    import numpy as np
    from PIL import Image, ImageDraw
    from academic_core.infrastructure import vision_esquema as VE

    def dibuja(con_letra):
        im = Image.new("L", (300, 160), 255)
        d = ImageDraw.Draw(im)
        lado = [(20, 40), (70, 40), (95, 80), (70, 120), (20, 120)]
        for a, b in zip(lado, lado[1:] + lado[:1]):
            d.line([a, b], fill=0, width=3)
        if con_letra:
            from PIL import ImageFont
            try:
                fnt = ImageFont.load_default(size=40)
            except TypeError:
                fnt = ImageFont.load_default()
            d.text((35, 62), "A", fill=0, font=fnt)
        return (np.array(im) < 128).astype(np.uint8)

    b = dibuja(True)
    cajas = VE._tuneles(b, VE._grosor(b))
    assert len(cajas) == 1, cajas
    b2 = dibuja(False)
    assert VE._tuneles(b2, VE._grosor(b2)) == []


def test_anillo_grande():
    # medido: ETSETB DD_ExF_23ps (reservado 11), burbujas de radio ~4 trazos en
    # vez de ~2: Hough subestima el radio y fuera de la puerta es casi todo tinta
    import numpy as np
    from PIL import Image, ImageDraw
    from academic_core.infrastructure import vision_esquema as VE

    im = Image.new("L", (200, 200), 255)
    d = ImageDraw.Draw(im)
    d.ellipse([86, 86, 114, 114], outline=0, width=3)
    d.line([40, 100, 86, 100], fill=0, width=3)     # cable hasta la burbuja
    d.line([114, 100, 114, 60], fill=0, width=3)    # y desde la burbuja hacia arriba
    gris = np.array(im)
    b = (gris < 128).astype(np.uint8)
    g = VE._grosor(b)
    anillos = VE._anillos(gris, b, g)
    assert any(abs(x - 100) <= 4 and abs(y - 100) <= 4 and r >= 10 for x, y, r in anillos), anillos
