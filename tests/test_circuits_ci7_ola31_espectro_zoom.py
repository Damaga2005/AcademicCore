# SPDX-License-Identifier: MIT
"""CI-7 ola 31: espectro en dB/lineal/densidad con THD y armónicos (§8.9.1), y
zoom vertical y por rectángulo del núcleo de gráficas (§8.9.3).

Oráculos (no son el código probado):

* Un tono de amplitud ``A`` en un bin exacto: lineal = ``A``; densidad =
  ``A/√2/√(ENBW·Δf)`` con el ENBW en **forma cerrada** de cada ventana (1 y
  1,5). La continua ``c``: lineal ``c`` y densidad ``c/√RBW``.
* Ruido blanco gaussiano de varianza ``σ²`` (sembrado): la media de la
  densidad² en los bins de alterna tiende a ``σ²/(fs/2)`` (espectro de una
  cara). Tolerancia del 10 % con ~2000 bins promediados (≈ 4,5 errores típicos).
* THD de ``sen + 0,1·sen 3 + 0,05·sen 5``: ``√(0,1² + 0,05²)`` en forma cerrada.
* Zoom: :func:`zoom_para` contra :func:`rango_visible` (la inversa), y el
  rectángulo en píxeles contra los valores que encuadra la gráfica.
"""

from __future__ import annotations

import math
import os
import random
from decimal import Decimal

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.espectro_escalas import (
    marcas_armonicos, puntos_en_escala, unidad_de,
)
from academic_core.domain.circuits.circuits.simulacion import espectro_de_onda, thd
from academic_core.ui.plot import Curva, Ejes, rango_visible, zoom_para

D = Decimal


def _onda(n, fs, funcion):
    ts = tuple(D(k) / D(fs) for k in range(n))
    vs = tuple(D(repr(funcion(k / fs))) for k in range(n))
    return ts, vs


@pytest.mark.parametrize("ventana,enbw", [("rectangular", 1.0), ("hann", 1.5)])
def test_tono_y_continua_en_lineal_y_densidad(ventana, enbw):
    n, fs, k, a, c = 64, 6400, 8, 2.0, 0.75
    f = k * fs / n
    ts, vs = _onda(n, fs, lambda t: c + a * math.cos(2 * math.pi * f * t))
    esp = espectro_de_onda(ts, vs, ventana=ventana)
    lin = dict(puntos_en_escala(esp, "lineal"))
    den = dict(puntos_en_escala(esp, "densidad"))
    df = fs / n
    assert abs(float(lin[D(f)]) - a) < 1e-9
    assert abs(float(lin[D(0)]) - c) < 1e-9
    assert abs(float(den[D(f)]) - a / math.sqrt(2) / math.sqrt(enbw * df)) < 1e-9
    assert abs(float(den[D(0)]) - c / math.sqrt(enbw * df)) < 1e-9
    db = dict(puntos_en_escala(esp, "dB"))
    assert abs(float(db[D(f)]) - 20 * math.log10(a)) < 1e-9


def test_ruido_blanco_densidad_media():
    n, fs, sigma = 1024, 1000, 0.5
    acumulado, cuantos = 0.0, 0
    for semilla in range(4):
        r = random.Random(semilla)
        ts, vs = _onda(n, fs, lambda _t: r.gauss(0, sigma))
        esp = espectro_de_onda(ts, vs, max_puntos=n)
        for f, d in puntos_en_escala(esp, "densidad"):
            if 0 < f < D(fs) / 2:
                acumulado += float(d) ** 2
                cuantos += 1
    media = acumulado / cuantos
    teorico = sigma ** 2 / (fs / 2)
    assert abs(media / teorico - 1) < 0.10


def test_unidades_y_escala_invalida():
    assert unidad_de("dB") == "dB re 1 V"
    assert unidad_de("lineal", "A") == "A (pico)"
    assert unidad_de("densidad") == "V/√Hz"
    with pytest.raises(EntradaInvalida):
        unidad_de("dBm")
    with pytest.raises(EntradaInvalida):
        puntos_en_escala(None, "log")


def _distorsionada(f0=50, n=400, ciclos=4):
    fs = f0 * n / ciclos
    return _onda(n, fs, lambda t: math.sin(2 * math.pi * f0 * t)
                 + 0.1 * math.sin(2 * math.pi * 3 * f0 * t)
                 + 0.05 * math.sin(2 * math.pi * 5 * f0 * t))


def test_marcas_de_armonicos_en_cada_escala():
    ts, vs = _distorsionada()
    res = thd(ts, vs, 50)
    assert abs(res["thd"] - math.sqrt(0.1 ** 2 + 0.05 ** 2)) < 1e-9
    lin = {e: float(y) for _x, y, e in marcas_armonicos(res, 50, "lineal")}
    assert abs(lin["1·f0"] - 1) < 1e-9 and abs(lin["3·f0"] - 0.1) < 1e-9
    assert abs(lin["5·f0"] - 0.05) < 1e-9 and lin["2·f0"] < 1e-9
    db = {e: (x, float(y)) for x, y, e in marcas_armonicos(res, 50, "dB")}
    assert db["3·f0"][0] == 150 and abs(db["3·f0"][1] + 20) < 1e-7
    with pytest.raises(EntradaInvalida):
        marcas_armonicos(res, 50, "densidad")                 # sin RBW


@pytest.fixture
def analizador(qtbot):
    from academic_core.ui.spectrum import SpectrumPlot
    v = SpectrumPlot()
    qtbot.addWidget(v)
    v.fijar_onda(*_distorsionada())
    return v


def test_vista_thd_y_marcas(analizador):
    assert "pon f0" in analizador.etiqueta_thd.text()
    assert analizador.grafica.marcadores == ()
    analizador.fundamental.setText("50")
    analizador._repinta()
    assert "THD = 11.18 %" in analizador.etiqueta_thd.text()
    etiquetas = [m.etiqueta for m in analizador.grafica.marcadores]
    assert etiquetas[0] == "1·f0" and "5·f0" in etiquetas
    assert analizador.grafica.ejes.etiqueta_izq == "dB re 1 V"


def test_vista_escalas(analizador):
    analizador.fundamental.setText("50")
    analizador.escala.setCurrentIndex(1)                     # lineal
    assert analizador.grafica.ejes.y_log and analizador.grafica.ejes.etiqueta_izq == "V (pico)"
    alturas = {m.etiqueta: float(m.y) for m in analizador.grafica.marcadores}
    assert abs(alturas["3·f0"] - 0.1) < 1e-9
    analizador.escala.setCurrentIndex(2)                     # densidad
    assert analizador.grafica.ejes.etiqueta_izq == "V/√Hz"
    assert "depende del RBW" in analizador.etiqueta_thd.text()
    assert all(y > 0 for c in analizador.grafica.curvas for _x, y in c.puntos)


def test_vista_thd_no_disponible(analizador):
    analizador.fundamental.setText("37")                      # ciclos no enteros
    analizador._repinta()
    assert "no disponible" in analizador.etiqueta_thd.text()
    assert analizador.thd is None and analizador.grafica.marcadores == ()
    analizador.fundamental.setText("-5")
    analizador._repinta()
    assert "positiva" in analizador.etiqueta_thd.text()


# -- zoom ---------------------------------------------------------------------

@pytest.mark.parametrize("log", [False, True])
def test_zoom_para_es_la_inversa_de_rango_visible(log):
    r = random.Random(7)
    for _ in range(200):
        base = sorted((r.uniform(1, 1e3), r.uniform(1, 1e3)))
        if base[1] - base[0] < 1:
            continue
        objetivo = sorted((r.uniform(1, 2e3), r.uniform(1, 2e3)))
        if objetivo[1] - objetivo[0] < 1e-3:
            continue
        zoom, desp = zoom_para(*base, *objetivo, log)
        lo, hi = rango_visible(*base, zoom, desp, log)
        assert math.isclose(lo, objetivo[0], rel_tol=1e-9)
        assert math.isclose(hi, objetivo[1], rel_tol=1e-9)
    with pytest.raises(ValueError):
        zoom_para(1, 10, -1, 5, True)
    with pytest.raises(ValueError):
        zoom_para(1, 10, 3, 3)


@pytest.fixture
def grafica(qtbot):
    from academic_core.ui.plot import PlotWidget
    g = PlotWidget()
    qtbot.addWidget(g)
    g.resize(640, 400)
    recta = tuple((D(k), D(k)) for k in range(101))
    fase = tuple((D(k), D(-k) * 2) for k in range(101))
    g.fijar(Ejes(etiqueta_x="x", etiqueta_izq="y", etiqueta_der="z"),
            (Curva("y", recta), Curva("z", fase, eje="der")))
    return g


def _pix(trazo, x, y):
    x0, y0, x1, y1 = trazo.rect
    (xl, xh), (yl, yh) = trazo.eje_x, trazo.eje_izq
    return (x0 + float((x - xl) / (xh - xl)) * (x1 - x0),
            y1 - float((y - yl) / (yh - yl)) * (y1 - y0))


def test_zoom_rectangulo_encuadra(grafica):
    t = grafica.trazo()
    a, b = _pix(t, D(20), D(30)), _pix(t, D(40), D(10))
    assert grafica.zoom_rectangulo(*a, *b)
    t2 = grafica.trazo()
    assert [round(float(v), 6) for v in t2.eje_x] == [20, 40]
    assert [round(float(v), 6) for v in t2.eje_izq] == [10, 30]
    # el eje derecho se encuadra en la misma fracción de su propio rango
    assert [round(float(v), 6) for v in t2.eje_der] == [-200 + 200 * 0.1, -200 + 200 * 0.3]


def test_rectangulo_pequeno_no_cambia(grafica):
    antes = grafica.trazo()
    assert not grafica.zoom_rectangulo(100, 100, 102, 300)
    assert grafica.trazo() == antes


def test_rueda_y_y_reinicio(grafica):
    grafica.rueda_y(1)
    t = grafica.trazo()
    lo, hi = (float(v) for v in t.eje_izq)
    assert math.isclose(hi - lo, 100 / 1.2) and math.isclose((lo + hi) / 2, 50)
    assert [round(float(v), 9) for v in t.eje_x] == [0, 100]   # x intacto
    grafica.desplazar_y(40)
    assert float(grafica.trazo().eje_izq[0]) > lo
    grafica.reiniciar_vista()
    assert [float(v) for v in grafica.trazo().eje_izq] == [0, 100]


def test_eventos_ctrl_rueda_y_mayus_arrastre(grafica, qtbot):
    from PySide6.QtCore import QPoint, QPointF, Qt
    from PySide6.QtGui import QWheelEvent
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    evento = QWheelEvent(QPointF(300, 200), QPointF(300, 200), QPoint(0, 0), QPoint(0, 120),
                         Qt.MouseButton.NoButton, Qt.KeyboardModifier.ControlModifier,
                         Qt.ScrollPhase.NoScrollPhase, False)
    QApplication.sendEvent(grafica, evento)
    assert grafica.zoom_y == pytest.approx(1.2) and grafica.zoom == 1.0
    grafica.reiniciar_vista()
    t = grafica.trazo()
    a = QPoint(*(int(v) for v in _pix(t, D(20), D(80))))
    b = QPoint(*(int(v) for v in _pix(t, D(60), D(40))))
    QTest.mousePress(grafica, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ShiftModifier, a)
    QTest.mouseMove(grafica, b)
    assert grafica._rectangulo is not None
    QTest.mouseRelease(grafica, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ShiftModifier, b)
    t2 = grafica.trazo()
    assert abs(float(t2.eje_x[0]) - 20) < 0.5 and abs(float(t2.eje_x[1]) - 60) < 0.5
    assert abs(float(t2.eje_izq[0]) - 40) < 0.5 and abs(float(t2.eje_izq[1]) - 80) < 0.5
    assert grafica._rectangulo is None


def test_teclas_verticales(grafica, qtbot):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    QTest.keyClick(grafica, Qt.Key.Key_Plus, Qt.KeyboardModifier.ControlModifier)
    assert grafica.zoom_y == pytest.approx(1.2) and grafica.zoom == 1.0
    QTest.keyClick(grafica, Qt.Key.Key_Minus, Qt.KeyboardModifier.ControlModifier)
    assert grafica.zoom_y == pytest.approx(1.0)
    QTest.keyClick(grafica, Qt.Key.Key_Up)
    assert grafica.desplazamiento_y > 0


def test_lo_que_queda_fuera_no_se_aplasta_contra_el_borde():
    """Triángulo (0,0)–(50,100)–(100,0) visto con y ∈ [0, 50]: el pico queda
    fuera. Antes se pintaba aplastado sobre el borde superior (parecía una
    saturación); ahora hay dos trozos que salen en x = 25 y entran en x = 75
    (intersecciones analíticas), y ningún tramo corre por el borde."""
    from academic_core.ui.plot import layout_plot
    tri = Curva("t", ((D(0), D(0)), (D(50), D(100)), (D(100), D(0))))
    t = layout_plot(Ejes(y_min=D(0), y_max=D(50)), (tri,), ancho=640, alto=360)
    x0, y0, x1, y1 = t.rect
    trozos = t.tramos[0]
    assert len(trozos) == 2
    def a_x(px):
        return (px - x0) / (x1 - x0) * 100
    (a, b), (c, d) = trozos
    assert math.isclose(a_x(a[0]), 0, abs_tol=1e-9) and math.isclose(a[1], y1)
    assert math.isclose(a_x(b[0]), 25, rel_tol=1e-12) and math.isclose(b[1], y0)
    assert math.isclose(a_x(c[0]), 75, rel_tol=1e-12) and math.isclose(c[1], y0)
    assert math.isclose(a_x(d[0]), 100, rel_tol=1e-12) and math.isclose(d[1], y1)
    for trozo in trozos:
        for (xa, ya), (xb, yb) in zip(trozo, trozo[1:]):
            assert not (ya == yb == y0)                       # nada por el borde
            assert x0 <= xa <= x1 and y0 <= ya <= y1


@pytest.mark.parametrize("semilla", range(6))
def test_recorte_contra_muestreo_denso(semilla):
    """Propiedad: un punto de la polilínea original está dentro del área si y
    solo si lo cubre algún trozo recortado (muestreo denso, independiente)."""
    from academic_core.ui.plot import recorta_polilinea
    r = random.Random(semilla)
    rect = (10.0, 20.0, 110.0, 80.0)
    pts = [(r.uniform(-50, 170), r.uniform(-30, 130)) for _ in range(12)]
    trozos = recorta_polilinea(pts, rect)
    segs = [(p, q) for tr in trozos for p, q in zip(tr, tr[1:])]
    def cubierto(x, y):
        for (xa, ya), (xb, yb) in segs:
            lx, ly = xb - xa, yb - ya
            l2 = lx * lx + ly * ly
            if l2 == 0:
                continue
            u = max(0.0, min(1.0, ((x - xa) * lx + (y - ya) * ly) / l2))
            if math.hypot(xa + u * lx - x, ya + u * ly - y) < 1e-6:
                return True
        return False
    for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
        for k in range(1, 200):
            u = k / 200
            x, y = xa + u * (xb - xa), ya + u * (yb - ya)
            dentro = rect[0] < x < rect[2] and rect[1] < y < rect[3]
            margen = min(abs(x - rect[0]), abs(x - rect[2]), abs(y - rect[1]), abs(y - rect[3]))
            if margen < 1e-6:
                continue
            assert cubierto(x, y) == dentro


def test_recorte_casos_limite():
    from academic_core.ui.plot import recorta_polilinea
    rect = (0.0, 0.0, 10.0, 10.0)
    assert recorta_polilinea([(-5, -5), (-1, 20)], rect) == ()          # no entra
    assert recorta_polilinea([(5, 5)], rect) == (((5, 5),),)          # un punto
    assert recorta_polilinea([(1, 1), None, (2, 2), (3, 3)], rect) == (((2, 2), (3, 3)),)
    assert recorta_polilinea([(1, 1), (2, 2), (3, 3)], rect) == (((1, 1), (2, 2), (3, 3)),)
    # un punto log ≤ 0 llega como (x, None) y corta
    assert len(recorta_polilinea([(1, 1), (2, 2), (3, None), (4, 4), (5, 5)], rect)) == 2


def test_y_min_sigue_valiendo_para_el_eje_derecho_sin_y_der():
    from academic_core.ui.plot import layout_plot
    curvas = (Curva("a", ((D(0), D(0)), (D(1), D(1)))),
              Curva("b", ((D(0), D(5)), (D(1), D(9))), eje="der"))
    t = layout_plot(Ejes(y_min=D(-1), y_max=D(20)), curvas)
    assert t.eje_der == (D(-1), D(20))
    t = layout_plot(Ejes(y_min=D(-1), y_max=D(20), y_der_min=D(4), y_der_max=D(10)), curvas)
    assert t.eje_izq == (D(-1), D(20)) and t.eje_der == (D(4), D(10))


def test_zoom_vertical_con_datos_nuevos_usa_su_rango(grafica):
    grafica.rueda_y(1)
    grafica.trazo()                                          # llena el caché
    grafica.fijar(Ejes(), (Curva("n", ((D(0), D(1000)), (D(1), D(2000)))),))
    lo, hi = (float(v) for v in grafica.trazo().eje_izq)
    assert math.isclose((lo + hi) / 2, 1500) and math.isclose(hi - lo, 1000 / 1.2)


def test_punto_unico_fuera_y_cero_en_escala_log():
    from academic_core.ui.plot import layout_plot, recorta_polilinea
    assert recorta_polilinea([(50.0, 50.0)], (0.0, 0.0, 10.0, 10.0)) == ()
    curva = Curva("l", ((D(1), D(1)), (D(2), D(10)), (D(3), D(0)), (D(4), D(10)),
                        (D(5), D(100))))
    t = layout_plot(Ejes(y_log=True), (curva,))
    assert len(t.tramos[0]) == 2                       # el 0 no existe en log: corta


@pytest.mark.parametrize("semilla", range(5))
def test_envolvente_por_columnas_contra_muestreo(semilla):
    """Cada columna cubre exactamente [mín, máx] de la polilínea en ella:
    oráculo por muestreo denso de cada segmento (independiente del código)."""
    from academic_core.ui.plot import columnas_de_polilinea
    r = random.Random(semilla)
    x = 0.0
    trozo = []
    for _ in range(60):
        x += r.choice((0.0, r.uniform(0, 0.4), r.uniform(0.5, 6)))
        trozo.append((x, r.uniform(0, 300)))
    cols = columnas_de_polilinea(trozo)
    vistos = {}
    for (xa, ya), (xb, yb) in zip(trozo, trozo[1:]):
        for k in range(2001):
            u = k / 2000
            px, py = xa + u * (xb - xa), ya + u * (yb - ya)
            c = math.floor(px)
            if px == c and xb > xa and u > 0:          # borde exacto: columna ambigua
                continue
            lo, hi = vistos.get(c, (py, py))
            vistos[c] = (min(lo, py), max(hi, py))
    for c, (lo, hi) in vistos.items():
        assert cols[c][0] <= lo + 1e-9 and cols[c][1] >= hi - 1e-9
        # y no se pasa: lo cubierto es lo que la polilínea toca (con la
        # resolución del muestreo, 1/2000 del segmento)
        assert cols[c][0] >= lo - 0.2 and cols[c][1] <= hi + 0.2


def test_envolvente_pinta_casi_los_mismos_pixeles_que_la_polilinea(qtbot):
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPolygonF
    from academic_core.ui.plot import columnas_de_polilinea
    trozo = [(56 + k * 568 / 3000, 194 + 140 * math.sin(k * 0.9)) for k in range(3001)]
    a = QImage(700, 400, QImage.Format.Format_ARGB32)
    b = QImage(700, 400, QImage.Format.Format_ARGB32)
    for im in (a, b):
        im.fill(QColor("white"))
    p = QPainter(a)
    p.setPen(QPen(QColor("black"), 1))
    p.drawPolyline(QPolygonF([QPointF(x, y) for x, y in trozo]))
    p.end()
    p = QPainter(b)
    for c, (lo, hi) in columnas_de_polilinea(trozo).items():
        p.fillRect(c, math.floor(lo), 1, math.floor(hi) - math.floor(lo) + 1, QColor("black"))
    p.end()
    blanco = QColor("white").rgb()
    pintados = sum(1 for x in range(700) for y in range(400) if a.pixel(x, y) != blanco)
    distintos = sum(1 for x in range(700) for y in range(400) if a.pixel(x, y) != b.pixel(x, y))
    assert pintados > 10000 and distintos / pintados < 0.03


def test_diezmada_discontinua_conserva_su_trazo(qtbot):
    """La envolvente es solo para curvas continuas: una discontinua diezmada
    se sigue pintando como polilínea discontinua (el estilo es la señal no
    cromática de §17.7)."""
    from PySide6.QtGui import QPainter
    from academic_core.ui.plot import PlotWidget, UMBRAL_DIEZMADO
    g = PlotWidget()
    qtbot.addWidget(g)
    g.resize(640, 360)
    n = UMBRAL_DIEZMADO * 3
    pts = tuple((D(k), D(repr(math.sin(k * 0.05)))) for k in range(n))
    llamadas = {"rects": 0, "poly": 0}
    originales = (QPainter.drawRects, QPainter.drawPolyline)
    def rects(self, *a):
        llamadas["rects"] += 1
        return originales[0](self, *a)
    def poly(self, *a):
        llamadas["poly"] += 1
        return originales[1](self, *a)
    QPainter.drawRects, QPainter.drawPolyline = rects, poly
    try:
        g.fijar(Ejes(), (Curva("c", pts),))
        g.grab()
        assert llamadas == {"rects": 1, "poly": 0}
        llamadas.update(rects=0, poly=0)
        g.fijar(Ejes(), (Curva("d", pts, estilo="discontinua"),))
        g.grab()
        assert llamadas["rects"] == 0 and llamadas["poly"] >= 1
    finally:
        QPainter.drawRects, QPainter.drawPolyline = originales


def test_envolvente_con_x_que_retrocede():
    from academic_core.ui.plot import columnas_de_polilinea
    cols = columnas_de_polilinea([(5.5, 0.0), (1.5, 40.0)])       # de derecha a izquierda
    assert sorted(cols) == [1, 2, 3, 4, 5]
    assert cols[1] == (pytest.approx(35.0), pytest.approx(40.0))
    assert cols[5] == (pytest.approx(0.0), pytest.approx(5.0))


@pytest.mark.perf
def test_un_millon_de_puntos_peor_fotograma_y_p90(qtbot):
    """§8.15: «gráfica con 10⁶ puntos (min-max) < 50 ms por frame». Tras el
    primer fotograma (arranque en frío, que se excluye y se declara), el peor
    de 60 fotogramas de zoom < 50 ms y el p90 < 1/60 s. Medido sin pantalla."""
    import time
    from PySide6.QtGui import QImage
    from academic_core.ui.plot import PlotWidget
    g = PlotWidget()
    qtbot.addWidget(g)
    g.resize(800, 400)
    n = 10 ** 6
    pts = tuple((D(i) / D(n), D(repr(math.sin(i * 0.001)))) for i in range(n))
    g.fijar(Ejes(), (Curva("s", pts),))
    imagen = QImage(800, 400, QImage.Format.Format_ARGB32)
    g.render(imagen)                                      # primer fotograma: fuera
    tiempos = []
    for k in range(60):
        g.rueda(1 if k < 30 else -1)
        t0 = time.perf_counter()
        g.render(imagen)
        tiempos.append(time.perf_counter() - t0)
    tiempos.sort()
    assert tiempos[-1] < 0.050
    assert tiempos[int(len(tiempos) * 0.9)] < 1 / 60
