# SPDX-License-Identifier: MIT
"""Pruebas reales con OpenCV + Tesseract sobre diagramas físicos dibujados en PNG."""

from __future__ import annotations

import io
import math
import os

import pytest
from PIL import Image, ImageDraw, ImageFont

from academic_core.application import physics_desk, physics_photo
from academic_core.infrastructure import physics_foto_figura as PF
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


def test_physics_photo_inclined_plane():
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    img = Image.new("RGB", (760, 500), "white")
    d = ImageDraw.Draw(img)
    f = _font(30)
    # Cuña triangular del plano inclinado
    d.polygon([(120, 410), (620, 410), (620, 150)], outline="black", width=4)
    # Bloque encima de la hipotenusa
    d.rectangle([(340, 220), (410, 270)], outline="black", width=4)
    d.text((295, 165), "m = 5 kg", fill="black", font=f)
    d.text((205, 368), "30°", fill="black", font=f)
    d.text((430, 355), "mu = 0.2", fill="black", font=f)

    fig = physics_photo.leer_figura_fisica(_to_png(img))
    assert fig.tipo == "plano_inclinado"
    assert fig.entry["masa_kg"] == pytest.approx(5.0)
    assert fig.entry["angulo_plano_deg"] == pytest.approx(30.0)
    assert fig.entry["coeficiente_rozamiento_cinetico"] == pytest.approx(0.2)
    res = physics_desk.solve(fig.op, fig.entry)
    assert res.seal["id"] == "ok"


def test_physics_photo_atwood_pulley():
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    img = Image.new("RGB", (660, 520), "white")
    d = ImageDraw.Draw(img)
    f = _font(30)
    # Polea arriba
    d.ellipse([(280, 60), (380, 160)], outline="black", width=4)
    # Cuerdas y dos bloques colgando
    d.line([(280, 110), (280, 270)], fill="black", width=3)
    d.line([(380, 110), (380, 330)], fill="black", width=3)
    d.rectangle([(245, 270), (315, 340)], outline="black", width=4)
    d.rectangle([(345, 330), (415, 400)], outline="black", width=4)
    d.text((100, 290), "m1 = 4 kg", fill="black", font=f)
    d.text((440, 350), "m2 = 6 kg", fill="black", font=f)

    fig = physics_photo.leer_figura_fisica(_to_png(img))
    assert fig.tipo == "polea_atwood"
    assert fig.entry["masa_mayor_kg"] == pytest.approx(6.0)
    assert fig.entry["masa_menor_kg"] == pytest.approx(4.0)
    res = physics_desk.solve(fig.op, fig.entry)
    assert res.seal["id"] == "ok"
    assert any(abs(r.value - 1.96) < 0.05 for r in res.rows if r.key == "aceleracion_m_s2")


def test_physics_photo_horizontal_block_with_force():
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    img = Image.new("RGB", (760, 420), "white")
    d = ImageDraw.Draw(img)
    f = _font(30)
    # Suelo horizontal + bloque + flecha de fuerza
    d.line([(60, 320), (700, 320)], fill="black", width=4)
    d.rectangle([(210, 210), (350, 320)], outline="black", width=4)
    d.line([(350, 265), (510, 265)], fill="black", width=4)
    d.polygon([(510, 265), (492, 255), (492, 275)], fill="black")
    d.text((230, 155), "10 kg", fill="black", font=f)
    d.text((525, 248), "F = 50 N", fill="black", font=f)
    d.text((310, 340), "mu = 0.2", fill="black", font=f)

    fig = physics_photo.leer_figura_fisica(_to_png(img))
    assert fig.tipo == "bloque_fuerzas"
    assert fig.entry["masa_kg"] == pytest.approx(10.0)
    assert fig.entry["fuerza_externa_paralela_N"] == pytest.approx(50.0)
    res = physics_desk.solve(fig.op, fig.entry)
    assert res.seal["id"] == "ok"


def test_physics_photo_projectile_parabolic():
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    img = Image.new("RGB", (760, 440), "white")
    d = ImageDraw.Draw(img)
    f = _font(30)
    # Suelo + arco parabólico + vector v0
    d.line([(60, 360), (700, 360)], fill="black", width=3)
    pts = [(100 + dx, 360 - int(220 * math.sin(math.pi * dx / 520))) for dx in range(0, 521, 10)]
    d.line(pts, fill="black", width=3)
    d.line([(100, 360), (220, 240)], fill="black", width=4)
    d.text((195, 195), "v0 = 20 m/s", fill="black", font=f)
    d.text((170, 315), "45°", fill="black", font=f)

    fig = physics_photo.leer_figura_fisica(_to_png(img))
    assert fig.tipo == "parabolico"
    assert fig.entry["velocidad_inicial_en_parabolico_m_s"] == pytest.approx(20.0)
    assert fig.entry["angulo_en_parabolico_deg"] == pytest.approx(45.0)
    res = physics_desk.solve(fig.op, fig.entry)
    assert res.seal["id"] == "ok"


def test_physics_photo_mass_spring():
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    img = Image.new("RGB", (760, 380), "white")
    d = ImageDraw.Draw(img)
    f = _font(30)
    # Pared + muelle zigzag + bloque
    d.line([(90, 100), (90, 300)], fill="black", width=5)
    d.line([(90, 200), (140, 200), (165, 165), (195, 235), (225, 165), (255, 235), (285, 165), (315, 200), (360, 200)], fill="black", width=3)
    d.rectangle([(360, 150), (470, 250)], outline="black", width=4)
    d.text((145, 95), "k = 200 N/m", fill="black", font=f)
    d.text((500, 185), "m = 2 kg", fill="black", font=f)

    fig = physics_photo.leer_figura_fisica(_to_png(img))
    assert fig.tipo == "muelle"
    assert fig.entry["constante_N_m"] == pytest.approx(200.0)
    assert fig.entry["masa_kg"] == pytest.approx(2.0)
    res = physics_desk.solve(fig.op, fig.entry)
    assert res.seal["id"] == "ok"
    assert any(abs(r.value - 10.0) < 0.05 for r in res.rows if r.key == "pulsacion_rad_s")


def test_physics_photo_point_charges():
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    img = Image.new("RGB", (760, 380), "white")
    d = ImageDraw.Draw(img)
    f = _font(30)
    # Dos cargas puntuales separadas 10 cm
    d.ellipse([(150, 140), (210, 200)], outline="black", width=4)
    d.ellipse([(530, 140), (590, 200)], outline="black", width=4)
    d.line([(210, 170), (530, 170)], fill="black", width=3)
    d.text((120, 80), "q1 = 2 uC", fill="black", font=f)
    d.text((490, 80), "q2 = -3 uC", fill="black", font=f)
    d.text((315, 210), "d = 10 cm", fill="black", font=f)

    fig = physics_photo.leer_figura_fisica(_to_png(img))
    assert fig.tipo == "cargas_puntuales"
    assert fig.entry["cargas"][0]["q"] == pytest.approx(2e-6)
    assert fig.entry["cargas"][1]["q"] == pytest.approx(-3e-6)
    assert fig.entry["cargas"][1]["pos"][0] == pytest.approx(0.1)
    res = physics_desk.solve(fig.op, fig.entry)
    assert res.seal["id"] == "ok"


def test_physics_photo_fails_closed_on_blank():
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    img = Image.new("RGB", (400, 300), "white")
    with pytest.raises(PF.FiguraFisicaError):
        physics_photo.leer_figura_fisica(_to_png(img))
