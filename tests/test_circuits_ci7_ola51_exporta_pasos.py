# SPDX-License-Identifier: MIT
"""Ola 51 (§6.12): la serie de pasos a SVG, PDF y GIF animado.

Oráculos independientes:

- **GIF**: Pillow (dependencia de pruebas, no del programa) decodifica lo que
  escribe el codificador propio (``ui/gif_anim.py``); los índices de color
  deben volver **exactos**.
- **SVG**: se leen con ``xml.etree`` y se buscan los textos de cada paso.
- **PDF**: ``pypdf`` (extra ``pdf`` del proyecto) cuenta las páginas y extrae
  su texto.

Lo que no se comprueba: el aspecto en otros visores, ni el MP4, que no se hace.
"""

from __future__ import annotations

import io
import os
import random
import xml.etree.ElementTree as ET
from decimal import Decimal as D

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from academic_core.domain.circuits.circuit import Circuit, Component  # noqa: E402
from academic_core.domain.circuits.circuits import dibujo as B  # noqa: E402
from academic_core.domain.circuits.units import parse_quantity as q  # noqa: E402
from academic_core.ui import gif_anim as GA  # noqa: E402

Image = pytest.importorskip("PIL.Image")


def c_(ref, tipo, valor, pines, params=None):
    return Component(ref, tipo, q(valor) if valor else None, pines, params or {})


def rc():
    c = Circuit("rc")
    c.add(c_("V1", "V", "12 V", {"+": "a", "-": "0"}))
    c.add(c_("R1", "R", "1 kohm", {"1": "a", "2": "o"}))
    c.add(c_("C1", "C", "1 uF", {"1": "o", "2": "0"}))
    return c


def bjt_ac():
    c = Circuit("q")
    c.add(c_("V1", "V", "0 V", {"+": "i", "-": "0"},
             {"ac_mag": q("1 mV"), "ac_phase": D(0)}))
    c.add(c_("V2", "V", "12 V", {"+": "vcc", "-": "0"}))
    c.add(c_("C1", "C", "10 uF", {"1": "i", "2": "b"}))
    c.add(c_("R1", "R", "220 kohm", {"1": "vcc", "2": "b"}))
    c.add(c_("R2", "R", "1 kohm", {"1": "vcc", "2": "c"}))
    c.add(Component("Q1", "Q", None, {"C": "c", "B": "b", "E": "0"},
                    {"polarity": "NPN", "Is": q("1e-14 A"), "Bf": q("100"),
                     "Br": q("1"), "Nf": q("1"), "Nr": q("1"),
                     "Vt": q("25.85 mV")}))
    return c


# ---------------------------------------------------------------------------
# El codificador GIF, contra Pillow
# ---------------------------------------------------------------------------

def _decodifica(datos):
    im = Image.open(io.BytesIO(datos))
    out = []
    for k in range(getattr(im, "n_frames", 1)):
        im.seek(k)
        out.append((im.convert("RGB").tobytes(), im.info.get("duration")))
    return im, out


def _ida_y_vuelta(w, h, paleta, fotos, ms=None):
    ms = ms or [100] * len(fotos)
    im, frames = _decodifica(GA.codifica(w, h, paleta, fotos, ms))
    esperado = [bytes(c for i in f for c in paleta[i]) for f in fotos]
    return im, [f for f, _d in frames], esperado, [d for _f, d in frames]


@pytest.mark.parametrize(("w", "h", "ncol"), [
    (1, 1, 1), (7, 5, 2), (9, 4, 3), (16, 16, 5), (33, 17, 16),
    (300, 200, 256), (64, 64, 129),
])
def test_ida_y_vuelta_exacta(w, h, ncol):
    rnd = random.Random(w * 1000 + h + ncol)
    paleta = [(rnd.randrange(256), rnd.randrange(256), rnd.randrange(256))
              for _ in range(ncol)]
    fotos = [bytes(rnd.randrange(ncol) for _ in range(w * h)) for _ in range(2)]
    _im, got, exp, _d = _ida_y_vuelta(w, h, paleta, fotos)
    assert got == exp


def test_la_tabla_lzw_se_llena_y_se_reinicia():
    # 200 000 índices de ruido llenan la tabla de 4096 códigos muchas veces
    rnd = random.Random(7)
    paleta = [(i, 255 - i, (7 * i) % 256) for i in range(256)]
    w, h = 500, 400
    fotos = [bytes(rnd.randrange(256) for _ in range(w * h))]
    _im, got, exp, _d = _ida_y_vuelta(w, h, paleta, fotos)
    assert got == exp


def test_imagen_plana_grande_y_rachas_largas():
    w, h = 640, 480
    fotos = [bytes(w * h), bytes([0] * (w * h // 2) + [1] * (w * h // 2))]
    _im, got, exp, _d = _ida_y_vuelta(w, h, [(9, 9, 9), (200, 10, 10)], fotos)
    assert got == exp


def test_duraciones_en_centesimas_y_bucle_infinito():
    fotos = [b"\x00", b"\x00", b"\x00", b"\x00"]
    im, _g, _e, dur = _ida_y_vuelta(1, 1, [(0, 0, 0)], fotos, [0, 15, 1234, 700])
    # Pillow devuelve milisegundos = centésimas·10; mínimo 2 cs
    assert dur == [20, 20, 1230, 700]
    assert im.info.get("loop") == 0


def test_cabecera_gif89a():
    datos = GA.codifica(2, 1, [(0, 0, 0), (255, 255, 255)], [b"\x00\x01"], [100])
    assert datos[:6] == b"GIF89a" and datos[-1:] == b"\x3B"


@pytest.mark.parametrize(("args", "msg"), [
    ((0, 1, [(0, 0, 0)], [b""], [10]), "tamaño"),
    ((1, 1, [(0, 0, 0)], [], []), "al menos"),
    ((1, 1, [(0, 0, 0)], [b"\x00"], [10, 20]), "duración"),
    ((1, 1, [(0, 0, 0)] * 257, [b"\x00"], [10]), "paleta"),
    ((1, 1, [], [b"\x00"], [10]), "paleta"),
    ((1, 1, [(0, 0, 0)], [b"\x01"], [10]), "fuera de la paleta"),
    ((2, 1, [(0, 0, 0)], [b"\x00"], [10]), "ancho"),
])
def test_entradas_malas_se_rechazan(args, msg):
    with pytest.raises(ValueError, match=msg):
        GA.codifica(*args)


def test_cuantiza_exacta_con_256_colores_o_menos():
    fotos = [[(i, i, 255 - i) for i in range(256)]]
    paleta, idx, exacta = GA.cuantiza(fotos)
    assert exacta and len(paleta) == 256
    assert [paleta[i] for i in idx[0]] == fotos[0]


def test_cuantiza_con_mas_de_256_colores_acota_el_error():
    rnd = random.Random(3)
    fotos = [[(rnd.randrange(256), rnd.randrange(256), rnd.randrange(256))
              for _ in range(5000)]]
    paleta, idx, exacta = GA.cuantiza(fotos)
    assert not exacta and paleta == GA.paleta_fija() and len(paleta) == 256
    for px, i in zip(fotos[0], idx[0]):
        assert max(abs(a - b) for a, b in zip(px, paleta[i])) <= 25    # medio paso: 51/2
    # los grises van a un gris de la paleta (o al cubo si queda más cerca)
    grises = [[(v, v, v) for v in range(256)] + fotos[0]]
    paleta, idx, _ = GA.cuantiza(grises)
    for v, i in zip(range(256), idx[0]):
        assert paleta[i][0] == paleta[i][1] == paleta[i][2]
        assert abs(paleta[i][0] - v) <= 4                               # 256 grises en ~46 niveles


def test_el_borde_257_colores_ya_no_es_exacto():
    f256 = [[(i, 0, 0) for i in range(256)]]
    f257 = [f256[0] + [(0, 1, 0)]]
    assert GA.cuantiza(f256)[2] is True
    paleta, _idx, exacta = GA.cuantiza(f257)
    assert exacta is False and len(paleta) == 256


def test_la_paleta_fija_tiene_256_colores_distintos():
    assert len(set(GA.paleta_fija())) == 256


# ---------------------------------------------------------------------------
# El exportador
# ---------------------------------------------------------------------------

def _textos_svg(ruta):
    raiz = ET.parse(ruta).getroot()
    return " ".join("".join(e.itertext()) for e in raiz.iter()
                    if e.tag.endswith("text") or e.tag.endswith("title"))


def test_svg_un_fichero_por_paso_con_su_titulo_y_sus_piezas(qapp, tmp_path):
    from academic_core.ui.exporta_pasos import exporta_pasos
    pasos = B.pasos(bjt_ac(), "pequena_senal")
    salida = exporta_pasos(pasos, tmp_path / "s.svg")
    assert [p.name for p in salida] == [f"s_{i:02d}.svg" for i in range(len(pasos))]
    for paso, ruta in zip(pasos, salida):
        txt = _textos_svg(ruta)
        assert f"{paso.indice}. {paso.titulo}" in txt
        for c in paso.circuito.components:
            assert c.ref in txt, (paso.indice, c.ref)
    # Q1 se sustituye en el paso 2: ya no se dibuja (los fantasmas están apagados)
    assert "Q1" not in _textos_svg(salida[2]).replace("Q1:", "")
    assert "Q1" in _textos_svg(salida[0])


def test_las_capas_de_la_pagina_se_respetan(qapp, tmp_path):
    from academic_core.ui.exporta_pasos import exporta_pasos
    pasos = B.pasos(rc(), "continua")
    con = exporta_pasos(pasos, tmp_path / "con.svg")
    sin = exporta_pasos(pasos, tmp_path / "sin.svg", capas={"valores": False})
    assert "1kΩ" in _textos_svg(con[0]).replace(" ", "")
    assert "1kΩ" not in _textos_svg(sin[0]).replace(" ", "")


def test_nombres_svg_con_mas_de_cien_pasos():
    from academic_core.ui.exporta_pasos import nombres_svg
    n = nombres_svg("/x/a.svg", 101)
    assert n[0].name == "a_000.svg" and n[-1].name == "a_100.svg"
    assert len({p.name for p in n}) == 101


def test_pdf_una_pagina_por_paso_con_la_lista_de_datos(qapp, tmp_path):
    pypdf = pytest.importorskip("pypdf")
    from academic_core.ui.exporta_pasos import exporta_pasos, texto_del_paso
    pasos = B.pasos(bjt_ac(), "pequena_senal")
    (ruta,) = exporta_pasos(pasos, tmp_path / "s.pdf")
    lector = pypdf.PdfReader(str(ruta))
    assert len(lector.pages) == len(pasos)
    for paso, pagina in zip(pasos, lector.pages):
        txt = " ".join(pagina.extract_text().split())
        assert f"{paso.indice}." in txt
        if paso.regla:
            assert "Regla" in txt
        for k in paso.datos or {}:
            assert k in txt
    assert any("Regla: TR-SS-5-Q" in linea for linea in texto_del_paso(pasos[2]))


def test_gif_un_fotograma_por_paso_con_la_duracion_de_la_reproduccion(qapp, tmp_path):
    from academic_core.ui.exporta_pasos import exporta_pasos
    pasos = B.pasos(bjt_ac(), "pequena_senal")
    (ruta,) = exporta_pasos(pasos, tmp_path / "s.gif", ancho=480, alto=300)
    im, frames = _decodifica(ruta.read_bytes())
    assert im.size == (480, 300) and len(frames) == len(pasos)
    assert [d for _f, d in frames] == [round(max(60, p.duracion_ms) / 10) * 10 for p in pasos]
    (r2,) = exporta_pasos(pasos, tmp_path / "x2.gif", ancho=480, alto=300, velocidad=2.0)
    _im, f2 = _decodifica(r2.read_bytes())
    assert [d for _f, d in f2] == [max(20, round(max(60, p.duracion_ms // 2) / 10) * 10)
                                   for p in pasos]


def test_cada_fotograma_es_el_dibujo_de_su_paso(qtbot, tmp_path):
    """Oráculo: el mismo paso dibujado aparte y cuantizado con la paleta del GIF."""
    from academic_core.ui import exporta_pasos as E
    pasos = B.pasos(bjt_ac(), "pequena_senal")
    (ruta,) = E.exporta_pasos(pasos, tmp_path / "s.gif", ancho=480, alto=300)
    _im, frames = _decodifica(ruta.read_bytes())
    page = E._pagina(pasos, None, 480, 300)
    qtbot.addWidget(page)
    fotos = []
    for i in range(len(pasos)):
        page.go(i)
        fotos.append(E.fotograma_rgb(page.canvas, 480, 300))
    paleta, idx, _ = GA.cuantiza(fotos)
    for i, (f, _d) in enumerate(frames):
        assert f == bytes(c for k in idx[i] for c in paleta[k]), i
    # el paso que sustituye Q1 cambia el dibujo
    assert frames[1][0] != frames[2][0]


def test_los_colores_del_gif_son_los_de_la_pantalla(qtbot, tmp_path):
    """Oráculo de color: ``QImage.pixelColor`` de Qt, no la lectura de bytes BGRA.

    Se pinta con ``render`` (como el exportador) y no con ``grab``: ``grab`` manda un
    cambio de tamaño y el lienzo se reencuadra al paso, y el GIF mantiene a
    propósito el encuadre del paso 0 para que las piezas no salten.
    """
    from PySide6.QtCore import QPoint
    from PySide6.QtGui import QColor, QImage, QPainter

    from academic_core.ui import exporta_pasos as E
    pasos = B.pasos(bjt_ac(), "pequena_senal")
    (ruta,) = E.exporta_pasos(pasos, tmp_path / "s.gif", ancho=480, alto=300)
    im = Image.open(io.BytesIO(ruta.read_bytes()))
    page = E._pagina(pasos, None, 480, 300)
    qtbot.addWidget(page)
    for i in range(len(pasos)):
        page.go(i)
        ref = QImage(480, 300, QImage.Format.Format_ARGB32)
        ref.fill(QColor(255, 255, 255))
        pintor = QPainter(ref)
        page.canvas.render(pintor, QPoint(0, 0))
        pintor.end()
        im.seek(i)
        rgb = im.convert("RGB")
        coloreados = 0
        for y in range(0, 300, 3):
            for x in range(0, 480, 3):
                c = ref.pixelColor(x, y)
                esperado = (c.red(), c.green(), c.blue())
                got = rgb.getpixel((x, y))
                assert max(abs(a - b) for a, b in zip(esperado, got)) <= 25, (i, x, y)
                coloreados += len(set(esperado)) > 1
        assert coloreados > 0, i          # hay color (etiquetas de red): B↔R se notaría


def test_el_dibujo_llena_el_lienzo_pedido(qtbot):
    """Defecto cazado al hacerlo: el layout de la página encogía el lienzo a 608×404."""
    from academic_core.ui import exporta_pasos as E
    pasos = B.pasos(bjt_ac(), "pequena_senal")
    page = E._pagina(pasos, None, 960, 600)
    qtbot.addWidget(page)
    page.go(2)
    assert (page.canvas.width(), page.canvas.height()) == (960, 600)
    px = E.fotograma_rgb(page.canvas, 960, 600)
    xs = [k % 960 for k, c in enumerate(px) if sum(c) < 300]
    assert max(xs) - min(xs) > 600            # el esquema ocupa la mayor parte del ancho


@pytest.mark.parametrize(("pasos", "ruta", "kw", "msg"), [
    ((), "a.svg", {}, "no hay pasos"),
    (None, "a.png", {}, "no admitido"),
    (None, "a", {}, "sin extensión"),
    (None, "a.gif", {"velocidad": 0}, "positiva"),
])
def test_exportar_mal_se_rechaza(qapp, tmp_path, pasos, ruta, kw, msg):
    from academic_core.ui.exporta_pasos import exporta_pasos
    if pasos is None:
        pasos = B.pasos(rc(), "continua")
    with pytest.raises(ValueError, match=msg):
        exporta_pasos(pasos, tmp_path / ruta, **kw)


# --- en la página ----------------------------------------------------------

@pytest.fixture
def page(qtbot):
    from academic_core.ui.schematic import TransformPage
    w = TransformPage()
    qtbot.addWidget(w)
    return w


def test_el_boton_se_activa_con_pasos(page):
    assert not page.btn_exportar.isEnabled()
    page.set_pasos(B.pasos(rc(), "continua"))
    assert page.btn_exportar.isEnabled()
    page.set_pasos(())
    assert not page.btn_exportar.isEnabled()


def test_exportar_desde_la_pagina_no_mueve_la_vista(page, tmp_path):
    pasos = B.pasos(bjt_ac(), "pequena_senal")
    page.set_pasos(pasos)
    page.go(1)
    page.speed.setCurrentIndex(2)                                # 2×
    out = page.exportar_pasos(str(tmp_path / "p.gif"))
    assert out == page.ultima_exportacion and out[0].exists()
    assert page.index == 1
    _im, frames = _decodifica(out[0].read_bytes())
    assert frames[0][1] == round(max(60, pasos[0].duracion_ms // 2) / 10) * 10


def test_un_error_al_exportar_se_muestra_y_no_deja_nada(page, tmp_path, monkeypatch):
    vistos = []
    monkeypatch.setattr("academic_core.ui.errors.show_ui_error",
                        lambda _w, exc, _t="": vistos.append(str(exc)))
    page.set_pasos(B.pasos(rc(), "continua"))
    assert page.exportar_pasos(str(tmp_path / "p.bmp")) == []
    assert vistos and "no admitido" in vistos[0]
    assert page.ultima_exportacion == []
