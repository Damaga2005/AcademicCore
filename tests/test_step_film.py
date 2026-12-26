# SPDX-License-Identifier: MIT
"""NX-6: el paso a paso, a GIF, vídeo, PDF e imágenes."""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QRectF  # noqa: E402
from PySide6.QtGui import QColor, QImage, QImageReader  # noqa: E402

from academic_core.errors import ValidationError  # noqa: E402
from academic_core.ui import exporta_pasos as X  # noqa: E402
from academic_core.ui import gif_anim, step_film as F  # noqa: E402

TONES = ("#ff0000", "#00aa00", "#0000ff")


def _film(n=3, w=121, h=80, many=False):
    """Un cuadrado de otro color y en otro sitio en cada paso; con ``many``, sobre un degradado de más de 256 colores."""
    def draw(p, k):
        if many:
            for x in range(w):
                for y in range(0, h, 4):
                    p.fillRect(QRectF(x, y, 1, 4), QColor(2 * x, 3 * y, 40))
        p.fillRect(QRectF(10 + 30 * k, 10, 20, 20), QColor(TONES[k % 3]))
    return F.Film(w, h, (120, 400, 250, 100)[:n], draw, "Prueba")


def _shots(path) -> tuple[list[QImage], list[int]]:
    """Los fotogramas del GIF ya compuestos, leídos por Qt y no por quien los ha escrito."""
    reader, out, ms = QImageReader(str(path)), [], []
    while reader.canRead():
        image = reader.read()
        out.append(image.convertToFormat(QImage.Format.Format_RGB32))
        ms.append(reader.nextImageDelay())
    return out, ms


def test_the_animation_is_every_step_pixel_by_pixel(qapp, tmp_path):
    film = _film()
    [made] = F.save(film, tmp_path / "x.gif", "gif")
    shots, ms = _shots(made)
    assert len(shots) == 3 and ms == [120, 400, 250]
    for k, shot in enumerate(shots):
        assert shot == film.frame(k).convertToFormat(QImage.Format.Format_RGB32), k


def test_with_too_many_colours_it_uses_the_nearest(qapp, tmp_path):
    film = _film(many=True)
    [made] = F.save(film, tmp_path / "x.gif", "gif")
    shots, _ms = _shots(made)
    pairs = [(shots[1].pixelColor(x, y).getRgb()[:3], film.frame(1).pixelColor(x, y).getRgb()[:3]) for x in range(0, 120, 7) for y in range(0, 80, 7)]
    off = [sum((a - b) ** 2 for a, b in zip(*pair, strict=True)) for pair in pairs]
    assert len(shots) == 3 and 0 < max(off) <= 3 * 26 ** 2


def test_steps_that_do_not_change_are_still_steps(qapp, tmp_path):
    film = F.Film(40, 20, (100, 100, 100), lambda p, k: p.fillRect(QRectF(0, 0, 10, 10), QColor("red")))
    [made] = F.save(film, tmp_path / "x.gif", "gif")
    assert len(_shots(made)[0]) == 3


def test_the_pdf_has_a_page_for_each(qapp, tmp_path):
    pypdf = pytest.importorskip("pypdf")
    [made] = F.save(_film(), tmp_path / "x.pdf", "pdf")
    pages = pypdf.PdfReader(str(made)).pages
    assert len(pages) == 3 and pages[0].mediabox.width > pages[0].mediabox.height


@pytest.mark.skipif(shutil.which("ffprobe") is None, reason="sin ffprobe")
def test_the_video_lasts_what_it_should(qapp, tmp_path):
    film = _film()
    [made] = F.save(film, tmp_path / "x.mp4", "mp4")
    said = json.loads(subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-show_streams", "-of", "json", str(made)], capture_output=True, check=True).stdout)["streams"][0]
    assert said["codec_name"] == "h264" and int(said["nb_read_frames"]) == sum(X.repeticiones_mp4(list(film.ms)))
    assert int(said["width"]) % 2 == 0 and int(said["height"]) % 2 == 0


def test_a_series_never_writes_over_another(qapp, tmp_path):
    made = F.save(_film(), tmp_path / "x", "png")
    assert [p.name for p in made] == ["x_01.png", "x_02.png", "x_03.png"] and QImage(str(made[0])).width() == 242
    before = made[1].read_bytes()
    with pytest.raises(ValidationError, match="x_01.png"):
        F.save(_film(many=True), tmp_path / "x.png", "png")
    assert made[1].read_bytes() == before


def test_what_cannot_be_saved_is_said(qapp, tmp_path, monkeypatch):
    with pytest.raises(ValidationError, match="No se ha podido guardar ahí"):
        F.save(_film(), tmp_path / "no" / "x.gif", "gif")
    monkeypatch.setattr(X, "ffmpeg", lambda: None)
    with pytest.raises(ValidationError, match="ffmpeg"):
        F.save(_film(), tmp_path / "x.mp4", "mp4")
    with pytest.raises(ValidationError):
        F.save(F.Film(10, 10, (), lambda p, k: None), tmp_path / "x.gif", "gif")
    assert list(tmp_path.iterdir()) == []


def test_the_zones_of_a_gif_are_checked():
    ink = [(0, 0, 0), (255, 255, 255)]
    for zones in ([(0, 0, 2, 1), (0, 0, 2, 2)], [(0, 0, 2, 2), (1, 0, 2, 1)], [(0, 0, 2, 2)]):
        with pytest.raises(ValueError):
            gif_anim.codifica(2, 2, ink, [bytes(4), bytes(2)], [100, 100], zonas=zones)


def test_a_tick_at_zero_says_zero():
    from decimal import Decimal
    from academic_core.ui.plot import _Escala, _marcas
    said = [text for _x, text in _marcas(_Escala(minimo=Decimal("-2.4"), maximo=Decimal("7.199999999999999"), inicio=0.0, fin=100.0))]
    assert said[1] == "0" and len(said) == 5
