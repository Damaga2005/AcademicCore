# SPDX-License-Identifier: MIT
"""Pruebas reales con OpenCV + Tesseract sobre gráficas de señales, espectros y tallos discretos en PNG."""

from __future__ import annotations

import io
import math
import os

import pytest
from PIL import Image, ImageDraw, ImageFont

from academic_core.application import fourier_study, signals_photo
from academic_core.infrastructure import signals_foto_figura as SF
from academic_core.infrastructure import vision

_FONT_WIN = r"C:\Windows\Fonts\arial.ttf"


def _font(px: int):
    if os.path.isfile(_FONT_WIN):
        return ImageFont.truetype(_FONT_WIN, px)
    return ImageFont.load_default()


def _to_png(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_signals_photo_rect_pulse_centered():
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    img = Image.new("RGB", (760, 440), "white")
    d = ImageDraw.Draw(img)
    f = _font(28)
    # Ejes: y_t = 340, x_0 = 380
    d.line([(60, 340), (700, 340)], fill="black", width=3)
    d.line([(380, 40), (380, 400)], fill="black", width=3)
    # Pulso rectangular de t=-2 a t=2 (x=220..540), altura A=3 (y=160)
    d.line([(220, 340), (220, 160), (540, 160), (540, 340)], fill="black", width=4)
    d.text((345, 122), "3", fill="black", font=f)
    d.text((200, 355), "-2", fill="black", font=f)
    d.text((530, 355), "2", fill="black", font=f)
    d.text((675, 355), "t", fill="black", font=f)

    fig = signals_photo.leer_senal_imagen(_to_png(img))
    assert fig.tipo == "rect"
    assert fig.signal == "3*rect(t/4)"
    st = fourier_study.study(fig.signal, fig.period, fig.unit, 10, "none", "", "")
    assert not st.error


def test_signals_photo_rect_pulse_shifted():
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    img = Image.new("RGB", (760, 440), "white")
    d = ImageDraw.Draw(img)
    f = _font(28)
    # Ejes: y_t = 340, x_0 = 180
    d.line([(60, 340), (700, 340)], fill="black", width=3)
    d.line([(180, 40), (180, 400)], fill="black", width=3)
    # Pulso de t=0 a t=2 (x=180..460), altura A=2 (y=180)
    d.line([(180, 180), (460, 180), (460, 340)], fill="black", width=4)
    d.text((135, 165), "2", fill="black", font=f)
    d.text((450, 355), "2", fill="black", font=f)
    d.text((675, 355), "t", fill="black", font=f)

    fig = signals_photo.leer_senal_imagen(_to_png(img))
    assert fig.tipo == "rect"
    assert "2*rect((t - 1)/2)" == fig.signal
    st = fourier_study.study(fig.signal, fig.period, fig.unit, 10, "none", "", "")
    assert not st.error


def test_signals_photo_triangular_pulse():
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    img = Image.new("RGB", (760, 440), "white")
    d = ImageDraw.Draw(img)
    f = _font(28)
    d.line([(60, 340), (700, 340)], fill="black", width=3)
    d.line([(380, 40), (380, 400)], fill="black", width=3)
    # Triángulo de t=-2 a t=2 (x=220..540), pico en x=380, A=4 (y=140)
    d.line([(220, 340), (380, 140), (540, 340)], fill="black", width=4)
    d.text((335, 125), "4", fill="black", font=f)
    d.text((200, 355), "-2", fill="black", font=f)
    d.text((530, 355), "2", fill="black", font=f)

    fig = signals_photo.leer_senal_imagen(_to_png(img))
    assert fig.tipo == "tri"
    assert fig.signal == "4*tri(t/2)"
    st = fourier_study.study(fig.signal, fig.period, fig.unit, 10, "none", "", "")
    assert not st.error


def test_signals_photo_cosine_waveform():
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    img = Image.new("RGB", (800, 440), "white")
    d = ImageDraw.Draw(img)
    f = _font(28)
    y_t, x_0 = 220, 120
    d.line([(50, y_t), (760, y_t)], fill="black", width=3)
    d.line([(x_0, 40), (x_0, 400)], fill="black", width=3)
    # 5*cos(2*pi*2*t): T = 0.5 s -> 1 s = 240 px -> T = 120 px, A = 5 -> 100 px
    pts = []
    for dx in range(0, 600):
        t = dx / 240.0
        y = y_t - 100.0 * math.cos(2.0 * math.pi * 2.0 * t)
        pts.append((x_0 + dx, y))
    d.line(pts, fill="black", width=4)
    d.text((75, 105), "5", fill="black", font=f)
    d.text((x_0 + 230, y_t + 16), "1", fill="black", font=f)
    d.text((x_0 + 470, y_t + 16), "2", fill="black", font=f)

    fig = signals_photo.leer_senal_imagen(_to_png(img))
    assert fig.tipo == "senoidal"
    assert "5*cos(2*pi*2*t)" == fig.signal
    st = fourier_study.study(fig.signal, fig.period, fig.unit, 10, "none", "", "")
    assert not st.error


def test_signals_photo_discrete_stem_plot():
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    img = Image.new("RGB", (720, 420), "white")
    d = ImageDraw.Draw(img)
    f = _font(28)
    y_t, x_0 = 330, 120
    d.line([(60, y_t), (660, y_t)], fill="black", width=3)
    d.line([(x_0, 50), (x_0, 380)], fill="black", width=3)
    d.text((630, y_t + 14), "n", fill="black", font=f)
    d.text((75, y_t - 215), "3", fill="black", font=f)
    # Tallos x[n] = [1, 3, 2, 1] con escala 70 px/unidad
    for k, amp in enumerate([1, 3, 2, 1]):
        x = x_0 + 90 * (k + 1)
        y = y_t - amp * 70
        d.line([(x, y_t), (x, y)], fill="black", width=4)
        d.ellipse([(x - 9, y - 9), (x + 9, y + 9)], fill="black", outline="black")

    fig = signals_photo.leer_senal_imagen(_to_png(img))
    assert fig.tipo == "discreta"
    assert len(fig.muestras) == 4
    assert [round(v) for v in fig.muestras] == [1, 3, 2, 1]


def test_signals_photo_frequency_spectrum_impulses():
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    img = Image.new("RGB", (760, 440), "white")
    d = ImageDraw.Draw(img)
    f = _font(28)
    y_t, x_0 = 340, 380
    d.line([(60, y_t), (700, y_t)], fill="black", width=3)
    d.line([(x_0, 40), (x_0, 400)], fill="black", width=3)
    d.text((660, 355), "f (Hz)", fill="black", font=f)
    d.text((335, 165), "2", fill="black", font=f)
    # Dos rayas en f = -100 Hz y f = +100 Hz con altura 2 (y=180)
    d.line([(220, y_t), (220, 180)], fill="black", width=5)
    d.line([(540, y_t), (540, 180)], fill="black", width=5)
    d.text((185, 355), "-100", fill="black", font=f)
    d.text((510, 355), "100", fill="black", font=f)

    fig = signals_photo.leer_senal_imagen(_to_png(img))
    assert fig.tipo == "espectro"
    assert fig.signal == "4*cos(2*pi*100*t)"
    st = fourier_study.study(fig.signal, fig.period, fig.unit, 10, "none", "", "")
    assert not st.error


def test_signals_photo_fails_closed_on_blank():
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    img = Image.new("RGB", (400, 300), "white")
    with pytest.raises(SF.SenalImagenError):
        signals_photo.leer_senal_imagen(_to_png(img))
