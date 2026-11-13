# SPDX-License-Identifier: MIT
"""CI-7 ola 39 (§8.9.3): enlace traza → esquema, y flechas de sentido de ω.

Oráculos (no son el código probado):

* ``curva_en``: distancia de un píxel a cada polilínea calculada **aquí** con la
  fórmula de punto-segmento sobre las coordenadas de píxel de la geometría
  pura, para cientos de píxeles aleatorios.
* Enlace: la sonda ``vout`` mide la red ``out`` del RC de la página (y ``vin``,
  la red ``in``); el esquema tiene que marcar **esa** red (``red_resaltada``) y
  la imagen del esquema tiene que cambiar.
* Flechas: apuntan en el sentido en que se recorre la lista de ω creciente
  (círculo antihorario → tangente antihoraria, como en el dominio).
"""

from __future__ import annotations

import math
import os
import random
from decimal import Decimal as D

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest

from academic_core.ui.plot import Curva, Ejes, Flecha, PlotWidget


def _dist_segmento(p, a, b):
    (px, py), (ax, ay), (bx, by) = p, a, b
    dx, dy = bx - ax, by - ay
    if dx == dy == 0:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


@pytest.fixture
def pw(qtbot):
    w = PlotWidget()
    qtbot.addWidget(w)
    w.resize(640, 360)
    w.fijar(Ejes(etiqueta_x="x", etiqueta_izq="y"), (
        Curva("a", tuple((D(k), D(k)) for k in range(11)), "izq", "continua"),
        Curva("b", tuple((D(k), D(10 - k)) for k in range(11)), "izq", "discontinua"),
        Curva("c", ((D(2), D(8)), (D(4), D(8)), (D(6), D(8))), "izq", "puntos"),
    ))
    return w


def test_curva_en_contra_distancia_de_punto_a_segmento(pw):
    trazo = pw.trazo()
    r = random.Random(1)
    x0, y0, x1, y1 = trazo.rect
    for _ in range(400):
        p = (r.uniform(x0, x1), r.uniform(y0, y1))
        mejores = []
        for i, trozos in enumerate(trazo.tramos):
            d = min((_dist_segmento(p, a, b) if len(t) > 1 else math.hypot(p[0] - t[0][0], p[1] - t[0][1])
                     for t in trozos for a, b in (list(zip(t, t[1:])) or [(t[0], t[0])])), default=1e9)
            mejores.append((d, i))
        d, i = min(mejores)
        esperado = i if d <= 8.0 else None
        assert pw.curva_en(p[0], p[1], 8.0) == esperado


def test_clic_sobre_una_curva_la_elige(pw, qtbot):
    trazo = pw.trazo()
    (xa, ya), (xb, yb) = trazo.tramos[0][0][2], trazo.tramos[0][0][3]
    punto = QPoint(round((xa + xb) / 2), round((ya + yb) / 2))
    with qtbot.waitSignal(pw.curva_elegida, timeout=500) as señal:
        QTest.mouseClick(pw, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, punto)
    assert señal.args[1] in ("a", "b", "c")        # en el cruce (5, 5) podría ser a o b
    # lejos de todo: no emite
    emitidas = []
    pw.curva_elegida.connect(lambda i, n: emitidas.append(n))
    QTest.mouseClick(pw, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(60, 330))
    assert emitidas == []


def test_arrastrar_no_es_clic_y_mayus_o_boton_derecho_tampoco(pw):
    trazo = pw.trazo()
    t = trazo.tramos[0][0]
    punto = QPoint(round(t[3][0]), round(t[3][1]))
    emitidas = []
    pw.curva_elegida.connect(lambda i, n: emitidas.append(n))
    QTest.mousePress(pw, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, punto)
    QTest.mouseMove(pw, punto + QPoint(40, 0))
    QTest.mouseRelease(pw, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, punto + QPoint(40, 0))
    assert emitidas == []                      # era un desplazamiento
    QTest.mouseClick(pw, Qt.MouseButton.RightButton, Qt.KeyboardModifier.NoModifier, punto)
    QTest.mouseClick(pw, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ShiftModifier, punto)
    assert emitidas == []


def test_resalta_curva_cambia_la_imagen_y_se_quita(pw):
    antes = pw.grab().toImage()
    pw.resalta_curva(0)
    assert pw.curva_resaltada == 0
    assert pw.grab().toImage() != antes
    pw.resalta_curva(None)
    assert pw.grab().toImage() == antes
    pw.resalta_curva(99)                       # fuera de rango: se ignora
    assert pw.curva_resaltada is None


def test_flechas_en_layout_apuntan_en_el_sentido_de_la_lista(qtbot):
    from academic_core.ui.plot import layout_plot
    pts = tuple((D(repr(math.cos(2 * math.pi * k / 400))), D(repr(math.sin(2 * math.pi * k / 400))))
                for k in range(401))
    # flecha en (1, 0) hacia +y (antihorario): en píxeles, y crece hacia abajo ⇒ ángulo −90°
    f = Flecha(D(1), D(0), D(0), D("0.05"))
    tr = layout_plot(Ejes(), (Curva("c", pts),), flechas=(f,), ancho=640, alto=360)
    assert len(tr.flechas) == 1
    px, py, ang = tr.flechas[0]
    assert ang == pytest.approx(-math.pi / 2, abs=1e-9)
    assert px == pytest.approx(tr.rect[2], abs=1e-6) or px <= tr.rect[2]
    # hacia +x: ángulo 0
    tr = layout_plot(Ejes(), (Curva("c", pts),), flechas=(Flecha(D(0), D(0), D("0.05"), D(0)),))
    assert tr.flechas[0][2] == pytest.approx(0.0, abs=1e-12)
    # dirección nula: se descarta
    tr = layout_plot(Ejes(), (Curva("c", pts),), flechas=(Flecha(D(0), D(0), D(0), D(0)),))
    assert tr.flechas == ()
    # sin flechas: lo de siempre
    assert layout_plot(Ejes(), (Curva("c", pts),)).flechas == ()


def test_nyquist_dibuja_flechas_en_el_sentido_de_omega(qtbot):
    from academic_core.ui.nyquist import NyquistPlot
    from academic_core.domain.circuits.circuits.nyquist import nyquist_desde_bode
    from academic_core.domain.circuits.lab.model import BodeData, BodePointData
    pts = []
    for k in range(0, 61):                      # 1er orden: H = 1/(1+jω/ωc), ω de 0,01 a 100 ωc
        r = 10 ** (-2 + 4 * k / 60)
        db = 20 * math.log10(1 / math.hypot(1, r))
        fase = -math.atan(r)
        pts.append(BodePointData(D(repr(r * 100)), D(repr(db)), None, D(repr(fase))))
    nyq = nyquist_desde_bode(BodeData(tuple(pts), None, None, None, "x"))
    w = NyquistPlot()
    qtbot.addWidget(w)
    w.resize(640, 400)
    w.fijar(nyq)
    # 4 flechas sobre ω > 0 y 4 sobre el espejo ω < 0
    assert len(w.grafica.flechas) == 8
    # ω > 0 recorre la semicircunferencia inferior de (1,0) a (0,0): la tangente en el
    # centro del arco (≈ (½, −½)) apunta hacia −x,+y… comprobado con la forma cerrada:
    # H(ω) = (1 − jω)/(1 + ω²); dH/dω ∝ (−2ω, −(1 − ω²))/(1+ω²)² ; en ω=1: (−½, 0)·… → apunta a −x
    centro = min((f for f in w.grafica.flechas[:4]), key=lambda f: abs(float(f.x) - 0.5) + abs(float(f.y) + 0.5))
    assert float(centro.dx) < 0
    # el espejo (ω de −∞ a 0⁻, ya en ese orden) pasa por (½, +½) con ω = −1: dRe/dω = −2ω/(1+ω²)² = +½ → hacia +x
    centro_e = min((f for f in w.grafica.flechas[4:]), key=lambda f: abs(float(f.x) - 0.5) + abs(float(f.y) - 0.5))
    assert float(centro_e.dx) > 0
    # forma cerrada: H(jω) recorre la circunferencia (x − ½)² + y² = ¼ en sentido horario
    # (ω > 0 por abajo, de (1,0) a (0,0); el espejo por arriba, de (0,0) a (1,0)); la
    # flecha es tangente y apunta como la tangente horaria (y, −(x − ½))
    for f in w.grafica.flechas:
        x, y = float(f.x), float(f.y)
        assert (x - 0.5) ** 2 + y ** 2 == pytest.approx(0.25, abs=2e-3)
        tx, ty = y, -(x - 0.5)
        cruz = float(f.dx) * ty - float(f.dy) * tx
        escala = math.hypot(float(f.dx), float(f.dy)) * math.hypot(tx, ty)
        # la flecha lleva la dirección de la cuerda entre muestras (15 por década: paso
        # angular ≈ 0,15 rad, la cuerda se aparta de la tangente < 0,08 rad); medido: ≤ 1,3°
        assert abs(cruz) / escala < 0.05                       # paralela a la tangente
        assert float(f.dx) * tx + float(f.dy) * ty > 0         # y en el sentido horario
    assert "flechas" in w.etiqueta.text() and "ω creciente" in w.etiqueta.text()


def test_nyquist_sin_puntos_no_dibuja_flechas(qtbot):
    from academic_core.ui.nyquist import NyquistPlot
    w = NyquistPlot()
    qtbot.addWidget(w)
    w.fijar(object())
    assert w.grafica.flechas == ()


# -- esquema -------------------------------------------------------------------------------
def _esquema(qtbot):
    from academic_core.application.simulation_service import SimulationService  # noqa: F401
    from academic_core.domain.circuits.model import Circuit  # noqa: F401
    from academic_core.ui.schematic import SchematicView
    return SchematicView()


def _rc(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    return app, app.circuits.simulation if hasattr(app, "circuits") else None


def test_resalta_red_del_esquema(qtbot, tmp_path):
    from academic_core.application.simulation_service import SimulationService
    from academic_core.ui.schematic import SchematicView
    circuito = SimulationService.__new__(SimulationService).demo_rc_step()
    v = SchematicView()
    qtbot.addWidget(v)
    v.resize(500, 300)
    v.set_circuit(circuito)
    antes = v.grab().toImage()
    assert v._net_hover() is None
    assert v.resalta_red("out") is True and v.red_resaltada == "out" and v._net_hover() == "out"
    assert v.grab().toImage() != antes
    assert v.resalta_red("no_existe") is False and v.red_resaltada == "out"     # no cambia nada
    assert v.resalta_red(None) is True and v.red_resaltada is None
    assert v.grab().toImage() == antes
    # un pin bajo el cursor manda sobre la red marcada
    v.resalta_red("in")
    v._hover_pin = ("R1", "2")                 # R1.2 está en «out»
    assert v._net_hover() == "out"
    v._hover_pin = None
    assert v._net_hover() == "in"
    # sin circuito no hay red
    vacio = SchematicView()
    qtbot.addWidget(vacio)
    assert vacio.resalta_red("out") is False and vacio._net_hover() is None


def _panel(qtbot, tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.simulation import SimulationPanel
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    panel = SimulationPanel(app)
    qtbot.addWidget(panel)
    panel.resize(1200, 900)
    return panel


def test_clic_en_una_traza_del_osciloscopio_marca_su_red_en_el_esquema(qtbot, tmp_path):
    panel = _panel(qtbot, tmp_path)
    panel._on_result(panel._execute("TRANSIENT", "t_stop=0.005 s", None, (None, False)))
    esq = panel.esquema_red
    assert esq.circuit is not None and esq.red_resaltada is None
    # nombres de las curvas = claves de sonda
    nombres = [c.nombre for c in panel.scope.grafica.curvas]
    assert "vout" in nombres and "vin" in nombres
    panel.scope.curva_elegida.emit("vout")
    assert esq.red_resaltada == "out" and "vout" in panel.etiqueta_enlace.text() and "out" in panel.etiqueta_enlace.text()
    panel.scope.curva_elegida.emit("vin")
    assert esq.red_resaltada == "in"
    # una curva que no es de una sonda (p. ej. «digital») no cambia la red y lo dice
    panel.scope.curva_elegida.emit("digital")
    assert esq.red_resaltada == "in" and "no es de un nodo" in panel.etiqueta_enlace.text()


def test_clic_real_en_la_traza_del_osciloscopio(qtbot, tmp_path):
    panel = _panel(qtbot, tmp_path)
    panel.show()
    panel._on_result(panel._execute("TRANSIENT", "t_stop=0.005 s", None, (None, False)))
    g = panel.scope.grafica
    g.resize(700, 360)
    trazo = g.trazo()
    i = [c.nombre for c in g.curvas].index("vin")
    seg = trazo.tramos[i][0]
    k = len(seg) // 3
    punto = QPoint(round(seg[k][0]), round(seg[k][1]))
    QTest.mouseClick(g, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, punto)
    assert panel.esquema_red.red_resaltada in ("in", "out")
    assert g.curva_resaltada is not None


def test_clic_en_el_bode_marca_la_red_de_su_sonda(qtbot, tmp_path):
    panel = _panel(qtbot, tmp_path)
    panel._on_result(panel._execute("AC_SWEEP", "", None, (None, False)))
    assert panel.bode.isVisibleTo(panel)
    panel.bode.grafica.curva_elegida.emit(0, "magnitud")
    assert panel.esquema_red.red_resaltada == "out"
    # una simulación nueva limpia la marca
    panel._on_result(panel._execute("TRANSIENT", "t_stop=0.005 s", None, (None, False)))
    assert panel.esquema_red.red_resaltada is None


def test_arrastrar_sobre_una_curva_horizontal_no_es_clic(qtbot):
    w = PlotWidget()
    qtbot.addWidget(w)
    w.resize(640, 360)
    w.fijar(Ejes(), (Curva("h", tuple((D(k), D(1)) for k in range(11))),
                     Curva("v", ((D(0), D(0)), (D(10), D(2))))))
    tr = w.trazo()
    t = tr.tramos[0][0]
    p = QPoint(round((t[2][0] + t[3][0]) / 2), round(t[2][1]))
    emitidas = []
    w.curva_elegida.connect(lambda i, n: emitidas.append(n))
    QTest.mousePress(w, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, p)
    QTest.mouseMove(w, p + QPoint(40, 0))
    QTest.mouseMove(w, p)                          # vuelve al punto de partida
    QTest.mouseRelease(w, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, p)
    assert emitidas == []                          # se movió 80 px: no es un clic
