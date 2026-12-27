# SPDX-License-Identifier: MIT
"""Pruebas reales con OpenCV + Tesseract sobre figuras matemáticas, grafos, matrices, tablas y sistemas dibujados en PNG."""

from __future__ import annotations

import io
import math
import os

import pytest
from PIL import Image, ImageDraw, ImageFont

from academic_core.application import math_photo, math_solver
from academic_core.infrastructure import math_foto_figura as MF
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


def test_math_photo_triangle_3_4_5():
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    img = Image.new("RGB", (760, 540), "white")
    d = ImageDraw.Draw(img)
    f = _font(32)
    pts = [(160, 420), (560, 420), (160, 120)]
    d.polygon(pts, outline="black", width=4)
    d.text((100, 260), "3", fill="black", font=f)
    d.text((345, 438), "4", fill="black", font=f)
    d.text((385, 225), "5", fill="black", font=f)

    fig = math_photo.leer_figura_matematica(_to_png(img))
    assert fig.tipo == "triangulo" and fig.op == "triangulo"
    res = math_solver.solve(fig.op, fig.entry)
    assert res.seal["id"] == "ok"
    joined = " ".join(r["text"] for r in res.rows)
    assert "90°" in joined and "6" in joined


def test_math_photo_triangle_sas_angle():
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    img = Image.new("RGB", (760, 540), "white")
    d = ImageDraw.Draw(img)
    f = _font(32)
    pts = [(150, 420), (590, 420), (310, 130)]
    d.polygon(pts, outline="black", width=4)
    d.text((85, 240), "a = 5", fill="black", font=f)
    d.text((340, 438), "b = 7", fill="black", font=f)
    d.text((285, 250), "C = 60°", fill="black", font=f)

    fig = math_photo.leer_figura_matematica(_to_png(img))
    assert fig.tipo == "triangulo" and fig.op == "triangulo"
    res = math_solver.solve(fig.op, fig.entry)
    assert res.seal["id"] == "ok"


def test_math_photo_rectangle_dimensions():
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    img = Image.new("RGB", (760, 480), "white")
    d = ImageDraw.Draw(img)
    f = _font(32)
    d.rectangle([(160, 120), (580, 340)], outline="black", width=4)
    d.text((355, 72), "8", fill="black", font=f)
    d.text((605, 215), "5", fill="black", font=f)

    fig = math_photo.leer_figura_matematica(_to_png(img))
    assert fig.tipo == "rectangulo"
    res = math_solver.solve(fig.op, fig.entry)
    assert res.seal["id"] == "ok"
    assert any("40" in r["text"] for r in res.rows)


def test_math_photo_trapezoid():
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    img = Image.new("RGB", (760, 500), "white")
    d = ImageDraw.Draw(img)
    f = _font(32)
    pts = [(220, 140), (540, 140), (640, 360), (120, 360)]
    d.polygon(pts, outline="black", width=4)
    d.text((350, 88), "b = 6", fill="black", font=f)
    d.text((340, 382), "B = 10", fill="black", font=f)
    d.text((355, 235), "h = 4", fill="black", font=f)

    fig = math_photo.leer_figura_matematica(_to_png(img))
    assert fig.tipo == "trapecio"
    res = math_solver.solve(fig.op, fig.entry)
    assert res.seal["id"] == "ok"
    assert any("32" in r["text"] for r in res.rows)


def test_math_photo_regular_hexagon():
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    img = Image.new("RGB", (680, 560), "white")
    d = ImageDraw.Draw(img)
    f = _font(32)
    cx, cy, R = 340, 270, 150
    pts = [(cx + R * math.cos(math.radians(60 * k)), cy + R * math.sin(math.radians(60 * k))) for k in range(6)]
    d.polygon(pts, outline="black", width=4)
    d.text((320, 440), "4", fill="black", font=f)

    fig = math_photo.leer_figura_matematica(_to_png(img))
    assert fig.tipo == "poligono"
    res = math_solver.solve(fig.op, fig.entry)
    assert res.seal["id"] == "ok"
    assert any("24" in r["text"] for r in res.rows)


def test_math_photo_circle_radius_and_diameter():
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    # Radio r = 6 -> 36 pi
    img = Image.new("RGB", (640, 520), "white")
    d = ImageDraw.Draw(img)
    f = _font(32)
    d.ellipse([(140, 90), (460, 410)], outline="black", width=4)
    d.line([(300, 250), (460, 250)], fill="black", width=3)
    d.text((335, 200), "r = 6", fill="black", font=f)

    fig = math_photo.leer_figura_matematica(_to_png(img))
    assert fig.tipo == "circulo"
    res = math_solver.solve(fig.op, fig.entry)
    assert res.seal["id"] == "ok"
    assert any("36" in r["text"] and "π" in r["text"] for r in res.rows)

    # Diámetro d = 10 -> r = 5 -> 25 pi
    img2 = Image.new("RGB", (640, 520), "white")
    d2 = ImageDraw.Draw(img2)
    d2.ellipse([(140, 90), (460, 410)], outline="black", width=4)
    d2.line([(140, 250), (460, 250)], fill="black", width=3)
    d2.text((260, 200), "d = 10", fill="black", font=f)

    fig2 = math_photo.leer_figura_matematica(_to_png(img2))
    assert fig2.tipo == "circulo"
    res2 = math_solver.solve(fig2.op, fig2.entry)
    assert res2.seal["id"] == "ok"
    assert any("25" in r["text"] and "π" in r["text"] for r in res2.rows)


def test_math_photo_weighted_graph_dijkstra():
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    img = Image.new("RGB", (760, 520), "white")
    d = ImageDraw.Draw(img)
    f_node = _font(30)
    f_w = _font(28)
    nodes = {"A": (140, 260), "B": (380, 120), "C": (380, 400), "D": (620, 260)}
    edges = [("A", "B", "4", (235, 145)), ("A", "C", "2", (235, 345)), ("C", "B", "1", (398, 245)), ("B", "D", "5", (510, 145))]
    r = 34
    for u, v, w_txt, (wx, wy) in edges:
        d.line([nodes[u], nodes[v]], fill="black", width=4)
        d.text((wx, wy), w_txt, fill="black", font=f_w)
    for name, (cx, cy) in nodes.items():
        d.ellipse([(cx - r, cy - r), (cx + r, cy + r)], fill="white", outline="black", width=4)
        d.text((cx - 11, cy - 17), name, fill="black", font=f_node)

    fig = math_photo.leer_figura_matematica(_to_png(img))
    assert fig.tipo == "grafo" and fig.op == "grafo"
    res = math_solver.solve(fig.op, fig.entry)
    assert res.seal["id"] == "ok"


def test_math_photo_matrix_determinant_and_brackets():
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    img = Image.new("RGB", (600, 340), "white")
    d = ImageDraw.Draw(img)
    f = _font(36)
    d.text((40, 30), "Determinante:", fill="black", font=f)
    # Corchetes verticales dibujados alrededor de la matriz
    d.line([(145, 115), (145, 265)], fill="black", width=4)
    d.line([(145, 115), (162, 115)], fill="black", width=4)
    d.line([(145, 265), (162, 265)], fill="black", width=4)
    d.line([(365, 115), (365, 265)], fill="black", width=4)
    d.line([(348, 115), (365, 115)], fill="black", width=4)
    d.line([(348, 265), (365, 265)], fill="black", width=4)
    d.text((185, 130), "1", fill="black", font=f)
    d.text((305, 130), "2", fill="black", font=f)
    d.text((185, 205), "3", fill="black", font=f)
    d.text((305, 205), "4", fill="black", font=f)

    fig = math_photo.leer_figura_matematica(_to_png(img))
    assert fig.tipo == "matriz" and fig.op == "matriz"
    res = math_solver.solve(fig.op, fig.entry)
    assert res.seal["id"] == "ok"
    assert any("-2" in r["text"] or "−2" in r["text"] for r in res.rows)


def test_math_photo_regression_table_xy():
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    img = Image.new("RGB", (520, 420), "white")
    d = ImageDraw.Draw(img)
    f = _font(32)
    d.text((130, 50), "x", fill="black", font=f)
    d.text((310, 50), "y", fill="black", font=f)
    d.line([(80, 96), (400, 96)], fill="black", width=3)
    for idx, (xv, yv) in enumerate([(1, 2), (2, 4), (3, 5), (4, 8)]):
        y = 120 + idx * 60
        d.text((130, y), str(xv), fill="black", font=f)
        d.text((310, y), str(yv), fill="black", font=f)

    fig = math_photo.leer_figura_matematica(_to_png(img))
    assert fig.tipo == "regresion" and fig.op == "regresion"
    res = math_solver.solve(fig.op, fig.entry)
    assert res.seal["id"] == "ok"


def test_math_photo_equation_system_lines():
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    img = Image.new("RGB", (620, 260), "white")
    d = ImageDraw.Draw(img)
    f = _font(36)
    d.text((90, 65), "2x + y = 5", fill="black", font=f)
    d.text((90, 145), "x - y = 1", fill="black", font=f)

    fig = math_photo.leer_figura_matematica(_to_png(img))
    assert fig.tipo == "sistema" and fig.op == "resolver"
    res = math_solver.solve(fig.op, fig.entry)
    assert res.seal["id"] == "ok"
    joined = " ".join(r["text"] for r in res.rows)
    assert "x = 2" in joined and "y = 1" in joined


def test_math_photo_venn_visual_without_keywords():
    """Diagrama de Venn dibujado (2 círculos solapados con 8, 4 y 11, sin la palabra 'Venn')."""
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    img = Image.new("RGB", (720, 420), "white")
    d = ImageDraw.Draw(img)
    f = _font(42)
    # Dos círculos solapados centrados en (270, 210) y (450, 210), radio 140
    d.ellipse((130, 70, 410, 350), outline="black", width=5)
    d.ellipse((310, 70, 590, 350), outline="black", width=5)
    d.text((205, 185), "8", fill="black", font=f)
    d.text((345, 185), "4", fill="black", font=f)
    d.text((480, 185), "11", fill="black", font=f)

    fig = math_photo.leer_figura_matematica(_to_png(img))
    assert fig.tipo == "venn"
    res = math_solver.solve(fig.op, fig.entry)
    assert res.seal["id"] == "ok"
    assert "23" in " ".join(r["text"] for r in res.rows)


def test_math_photo_isometric_cube_visual_without_keywords():
    """Cubo isométrico 3D dibujado (silueta hexagonal + aristas interiores + cota '5', sin la palabra 'Cubo')."""
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    img = Image.new("RGB", (600, 460), "white")
    d = ImageDraw.Draw(img)
    f = _font(40)
    # Vértices de cubo isométrico centrado en (280, 220)
    top = (280, 90)
    tr = (400, 155)
    br = (400, 285)
    bot = (280, 350)
    bl = (160, 285)
    tl = (160, 155)
    mid = (280, 220)
    d.polygon([top, tr, br, bot, bl, tl], outline="black", width=5)
    d.line([tl, mid, tr], fill="black", width=4)
    d.line([mid, bot], fill="black", width=4)
    d.text((425, 200), "5", fill="black", font=f)

    fig = math_photo.leer_figura_matematica(_to_png(img))
    assert fig.tipo == "solido_3d"
    res = math_solver.solve(fig.op, fig.entry)
    assert res.seal["id"] == "ok"
    assert "125" in " ".join(r["text"] for r in res.rows)


def test_math_photo_venn_3_sets_visual():
    """Diagrama de Venn visual de 3 conjuntos (sin palabra clave) con 4 regiones numéricas."""
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    img = Image.new("RGB", (760, 640), "white")
    d = ImageDraw.Draw(img)
    f = _font(36)
    r = 145
    centers = [(300, 240), (460, 240), (380, 380)]
    for cx, cy in centers:
        d.ellipse((cx - r, cy - r, cx + r, cy + r), outline="black", width=5)
    # Números en 4 regiones disjuntas: solo A (10), solo B (12), solo C (14), centro A∩B∩C (5)
    d.text((220, 195), "10", fill="black", font=f)
    d.text((495, 195), "12", fill="black", font=f)
    d.text((360, 445), "14", fill="black", font=f)
    d.text((368, 285), "5", fill="black", font=f)

    fig = math_photo.leer_figura_matematica(_to_png(img))
    assert fig.tipo == "venn"
    assert "3 conjuntos" in fig.why
    res = math_solver.solve(fig.op, fig.entry)
    assert res.seal["id"] == "ok"
    assert "41" in " ".join(r["text"] for r in res.rows)


def test_math_photo_venn_6_sets_visual():
    """Diagrama de Venn visual de 6 conjuntos en anillo solapado (sin palabra clave)."""
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    import math

    img = Image.new("RGB", (900, 900), "white")
    d = ImageDraw.Draw(img)
    f = _font(34)
    R_ring = 195
    r = 140
    vals = [10, 11, 12, 13, 14, 15]
    for i, val in enumerate(vals):
        ang = 2 * math.pi * i / 6
        cx = int(450 + R_ring * math.cos(ang))
        cy = int(450 + R_ring * math.sin(ang))
        d.ellipse((cx - r, cy - r, cx + r, cy + r), outline="black", width=5)
        tx = int(450 + (R_ring + 55) * math.cos(ang)) - 20
        ty = int(450 + (R_ring + 55) * math.sin(ang)) - 18
        d.text((tx, ty), str(val), fill="black", font=f)

    fig = math_photo.leer_figura_matematica(_to_png(img))
    assert fig.tipo == "venn"
    assert "6 conjuntos" in fig.why
    res = math_solver.solve(fig.op, fig.entry)
    assert res.seal["id"] == "ok"
    assert "75" in " ".join(r["text"] for r in res.rows)


def test_math_photo_sphere_3d_visual():
    """Esfera 3D dibujada (círculo + ecuador elíptico + cota '3', sin la palabra 'Esfera')."""
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    img = Image.new("RGB", (560, 440), "white")
    d = ImageDraw.Draw(img)
    f = _font(38)
    d.ellipse((110, 70, 390, 350), outline="black", width=5)
    d.ellipse((110, 170, 390, 250), outline="black", width=3)
    d.text((420, 190), "3", fill="black", font=f)

    fig = math_photo.leer_figura_matematica(_to_png(img))
    assert fig.tipo == "solido_3d"
    res = math_solver.solve(fig.op, fig.entry)
    assert res.seal["id"] == "ok"
    assert "36" in " ".join(r["text"] for r in res.rows)


def test_math_photo_cylinder_3d_visual():
    """Cilindro 3D dibujado (tapa elíptica + lados verticales + base elíptica + r=2, h=5, sin 'Cilindro')."""
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    img = Image.new("RGB", (600, 480), "white")
    d = ImageDraw.Draw(img)
    f = _font(36)
    d.ellipse((150, 80, 370, 145), outline="black", width=5)
    d.line((150, 112, 150, 352), fill="black", width=5)
    d.line((370, 112, 370, 352), fill="black", width=5)
    d.arc((150, 320, 370, 385), start=0, end=180, fill="black", width=5)
    d.text((230, 25), "r=2", fill="black", font=f)
    d.text((405, 215), "h=5", fill="black", font=f)

    fig = math_photo.leer_figura_matematica(_to_png(img))
    assert fig.tipo == "solido_3d"
    res = math_solver.solve(fig.op, fig.entry)
    assert res.seal["id"] == "ok"
    assert "20" in " ".join(r["text"] for r in res.rows)


def test_math_photo_venn_ellipses_non_circular():
    """Diagrama de Venn visual con 2 elipses no circulares (relación 2:1, sin palabra clave)."""
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    img = Image.new("RGB", (760, 420), "white")
    d = ImageDraw.Draw(img)
    f = _font(38)
    # Dos elipses horizontales solapadas (rx=200, ry=105)
    d.ellipse((60, 105, 460, 315), outline="black", width=5)
    d.ellipse((300, 105, 700, 315), outline="black", width=5)
    d.text((155, 190), "14", fill="black", font=f)
    d.text((360, 190), "6", fill="black", font=f)
    d.text((545, 190), "19", fill="black", font=f)

    fig = math_photo.leer_figura_matematica(_to_png(img))
    assert fig.tipo == "venn"
    res = math_solver.solve(fig.op, fig.entry)
    assert res.seal["id"] == "ok"
    assert "39" in " ".join(r["text"] for r in res.rows)


def test_math_photo_shadowed_lighting_cube_3d():
    """Foto con sombra diagonal fuerte (fondo de 115 a 255) sobre cubo 3D isométrico."""
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    import numpy as np

    img = Image.new("RGB", (600, 460), "white")
    d = ImageDraw.Draw(img)
    f = _font(40)
    top, tr, br, bot, bl, tl, mid = (280, 90), (400, 155), (400, 285), (280, 350), (160, 285), (160, 155), (280, 220)
    d.polygon([top, tr, br, bot, bl, tl], outline="black", width=5)
    d.line([tl, mid, tr], fill="black", width=4)
    d.line([mid, bot], fill="black", width=4)
    d.text((425, 200), "4", fill="black", font=f)

    # Aplicar gradiente de sombra diagonal severo (iluminación desigual tipo foto de móvil)
    arr = np.array(img, dtype=np.float32)
    yy, xx = np.mgrid[0:460, 0:600]
    shade = 0.48 + 0.52 * ((xx / 600.0) * 0.6 + (yy / 460.0) * 0.4)
    shaded = np.clip(arr * shade[:, :, None], 0, 255).astype(np.uint8)
    fig = math_photo.leer_figura_matematica(_to_png(Image.fromarray(shaded)))
    assert fig.tipo == "solido_3d"
    res = math_solver.solve(fig.op, fig.entry)
    assert res.seal["id"] == "ok"
    assert "64" in " ".join(r["text"] for r in res.rows)


def test_math_photo_venn_3_ellipses_multi_intersection():
    """Diagrama de Venn visual con 3 elipses no circulares cruzadas (sin palabra clave)."""
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    img = Image.new("RGB", (820, 620), "white")
    d = ImageDraw.Draw(img)
    f = _font(36)
    # 3 elipses no circulares (2:1) cruzadas en triángulo con intersección triple amplia
    d.ellipse((60, 120, 500, 340), outline="black", width=5)
    d.ellipse((320, 120, 760, 340), outline="black", width=5)
    d.ellipse((190, 210, 630, 460), outline="black", width=5)
    # 4 regiones disjuntas con números claros: solo A (11), solo B (13), solo C (17), centro A∩B∩C (5)
    d.text((150, 200), "11", fill="black", font=f)
    d.text((610, 200), "13", fill="black", font=f)
    d.text((385, 390), "17", fill="black", font=f)
    d.text((395, 260), "5", fill="black", font=f)

    fig = math_photo.leer_figura_matematica(_to_png(img))
    assert fig.tipo == "venn"
    res = math_solver.solve(fig.op, fig.entry)
    assert res.seal["id"] == "ok"
    assert "46" in " ".join(r["text"] for r in res.rows)


def test_math_photo_blurred_cube_3d():
    """Foto con borrosidad apreciable (desenfoque gaussiano) sobre cubo 3D isométrico."""
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    from PIL import ImageFilter

    img = Image.new("RGB", (600, 460), "white")
    d = ImageDraw.Draw(img)
    f = _font(42)
    top, tr, br, bot, bl, tl, mid = (280, 90), (400, 155), (400, 285), (280, 350), (160, 285), (160, 155), (280, 220)
    d.polygon([top, tr, br, bot, bl, tl], outline="black", width=6)
    d.line([tl, mid, tr], fill="black", width=5)
    d.line([mid, bot], fill="black", width=5)
    d.text((425, 200), "6", fill="black", font=f)
    blurred = img.filter(ImageFilter.GaussianBlur(radius=1.6))

    fig = math_photo.leer_figura_matematica(_to_png(blurred))
    assert fig.tipo == "solido_3d"
    res = math_solver.solve(fig.op, fig.entry)
    assert res.seal["id"] == "ok"
    assert "216" in " ".join(r["text"] for r in res.rows)


def test_math_photo_fails_closed_on_blank():
    if vision.tesseract() is None:
        pytest.skip("tesseract no disponible")
    img = Image.new("RGB", (400, 300), "white")
    with pytest.raises(MF.FiguraMatematicaError):
        math_photo.leer_figura_matematica(_to_png(img))
