# SPDX-License-Identifier: MIT
"""CI-4 §7.12: rendimiento del lienzo y corrección de sus cachés.

Las cachés (posiciones de pin, redes, geometría de redes, minimapa, sprites)
no pueden dejar el dibujo desfasado: se prueba que un movimiento, un circuito
nuevo y un cambio de escala las renuevan. El nivel de detalle (§7.12, `LOD_U`)
quita etiquetas y puntos de pin solo por debajo de la escala en que se leen.

La medida de tiempo va marcada `perf` (no corre en la suite normal): pintado
completo con `grab()` sin pantalla, 1400×900, mediana de 9. Es la de esta
máquina en software (sin GPU): **no** es un perfil de una pantalla real.
"""

from __future__ import annotations

import os
import statistics
import time

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.units import parse_quantity as q


def _rejilla(n, paso=6):
    c = Circuit("big")
    val = q("1 kohm")
    cols = int(n ** 0.5) + 1
    for i in range(n):
        c.add(Component(f"R{i + 1}", "R", val,
                        {"1": f"a{i}", "2": f"a{i + 1}" if i % 3 else "0"}, {},
                        {"x": (i % cols) * paso, "y": (i // cols) * paso, "rot": 0}))
    return c


@pytest.fixture()
def vista(qtbot):
    from academic_core.ui.schematic import SchematicView
    v = SchematicView()
    qtbot.addWidget(v)
    v.resize(1400, 900)
    v.show()
    return v


def test_cache_de_pines_se_renueva_al_mover(vista):
    c = _rejilla(4)
    vista.set_circuit(c, fit=False)
    antes = dict(vista._pins())
    vista.recolocar("R1", 40, 40)
    despues = vista._pins()
    assert despues[("R1", "1")] != antes[("R1", "1")]
    assert despues[("R2", "1")] == antes[("R2", "1")]
    geo = {net: pts for net, pts, _caja, _b in vista._geometria_redes()}
    assert despues[("R1", "1")] in geo["a0"]


def test_cache_de_redes_se_renueva_con_otro_circuito(vista):
    vista.set_circuit(_rejilla(4), fit=False)
    assert "a3" in vista._nets()
    otro = Circuit("x")
    otro.add(Component("R1", "R", q("1 kohm"), {"1": "p", "2": "0"}, {}, {"x": 0, "y": 0, "rot": 0}))
    vista.set_circuit(otro, fit=False)
    assert set(vista._nets()) == {"p", "0"}
    assert set(vista._por_ref()) == {"R1"}


def test_arrastre_renueva_los_pines(vista, qtbot):
    from PySide6.QtCore import QPointF
    vista.set_circuit(_rejilla(4), fit=False)
    antes = vista._pins()[("R1", "1")]
    vista._drag = (QPointF(0, 0), {"R1": vista.layout["R1"]})
    vista.layout["R1"] = (vista.layout["R1"][0] + 3, vista.layout["R1"][1], 0)
    vista._layout_rev += 1                    # lo que hace mouseMoveEvent al arrastrar
    assert vista._pins()[("R1", "1")] == (antes[0] + 3, antes[1])
    vista._drag = None


def test_minimapa_se_renueva_al_mover(vista):
    vista.set_circuit(_rejilla(400), fit=False)
    vista.viewport.zoom = 2.0
    mm = vista._minimap()
    assert mm is not None
    from PySide6.QtGui import QColor
    a = vista._minimap_piezas(mm, QColor("black"))
    assert vista._minimap_piezas(mm, QColor("black")) is a          # cacheado
    # una pieza interior que se mueve sin cambiar el contorno del dibujo
    x, y, _r = vista.layout["R25"]
    vista.recolocar("R25", x + 1, y + 1)
    mm2 = vista._minimap()
    assert mm2.content == mm.content
    assert vista._minimap_piezas(mm2, QColor("black")) is not a


def test_nivel_de_detalle_quita_etiquetas_solo_lejos(vista):
    from academic_core.ui.schematic import LOD_U
    vista.set_circuit(_rejilla(9), fit=False)
    vista.viewport.zoom = 1.0
    assert vista.u >= LOD_U                    # a escala normal se ve todo
    imagen_cerca = vista.grab().toImage()
    vista.viewport.zoom = 0.3
    assert vista.u < LOD_U
    imagen_lejos = vista.grab().toImage()
    assert not imagen_cerca.isNull() and not imagen_lejos.isNull()
    assert vista._sprites                      # a esta escala los símbolos son sprites


def test_seleccion_sigue_viendose_lejos(vista):
    from academic_core.ui.canvas import Selection
    vista.set_circuit(_rejilla(9), fit=False)
    vista.viewport.zoom = 0.3
    base = vista.grab().toImage()
    vista.selection = Selection(frozenset({"R5"}))
    sel = vista.grab().toImage()
    assert base != sel                         # la pieza elegida cambia de color y lleva su ref


def _mediana_ms(v, reps=9):
    v.grab()
    ts = []
    for _ in range(reps):
        t = time.perf_counter()
        v.grab()
        ts.append(time.perf_counter() - t)
    return statistics.median(ts) * 1000


def _pantalla_ms(v, qtbot, reps=30):
    """Mediana de `repaint()` en una ventana **visible**: pintado síncrono y volcado
    del backing store a la pantalla real (DWM compone con la GPU), con una
    panorámica de 3 px entre cuadros para que nada salga de caché."""
    qtbot.waitExposed(v)
    v.repaint()
    ts = []
    for k in range(reps):
        v.viewport.pan_by(3 if k % 2 else -3, 0)
        t = time.perf_counter()
        v.repaint()
        ts.append(time.perf_counter() - t)
    return statistics.median(ts) * 1000, max(ts) * 1000


@pytest.mark.perf
@pytest.mark.external
@pytest.mark.parametrize("n, tope_ms", [(2000, 1000 / 60), (5000, 1000 / 30)])
def test_pintado_en_pantalla_real(vista, qtbot, n, tope_ms):
    """Con `QT_QPA_PLATFORM=windows` (u otra plataforma con pantalla). El lienzo
    pinta con QPainter en ráster (CPU): la GPU solo compone la ventana, así que
    esto mide la pantalla real de esta máquina, no un camino acelerado por GPU."""
    from PySide6.QtGui import QGuiApplication
    if QGuiApplication.platformName() in ("offscreen", "minimal"):
        pytest.skip("sin pantalla: QT_QPA_PLATFORM=offscreen")
    vista.set_circuit(_rejilla(n), fit=True)
    med, peor = _pantalla_ms(vista, qtbot)
    pantalla = QGuiApplication.primaryScreen()
    print(f"\n§7.12 pantalla {QGuiApplication.platformName()} "
          f"{pantalla.size().width()}x{pantalla.size().height()} @{pantalla.refreshRate():.0f} Hz, "
          f"escala {vista.devicePixelRatioF():g}, "
          f"{n} piezas: mediana {med:.1f} ms, peor {peor:.1f} ms (tope {tope_ms:.1f} ms)")
    assert med <= tope_ms


@pytest.mark.perf
@pytest.mark.parametrize("n, tope_ms", [(2000, 1000 / 30), (5000, 1000 / 30)])
def test_pintado_completo_dentro_de_presupuesto(vista, n, tope_ms):
    vista.set_circuit(_rejilla(n), fit=True)
    ms = _mediana_ms(vista)
    print(f"\n§7.12 {n} piezas, vista general, escala {vista.devicePixelRatioF():g}: "
          f"{ms:.1f} ms (tope {tope_ms:.1f} ms)")
    assert ms <= tope_ms


# -- CI-4 §7.12, optimización del pintado (2026-11-05) --------------------------------------
# Las cachés nuevas (líneas por escala, piezas, contorno del dibujo, extensión del
# índice) y los atajos (todo cable normal de una vez, piezas normales sin cálculo,
# celdas interiores sin comprobar) no pueden cambiar el dibujo. El oráculo es un
# lienzo nuevo, con las cachés vacías, en el mismo estado: tiene que dar la misma
# imagen píxel a píxel que el que viene de otro estado.

def _bus(n=300):
    c = Circuit("bus")
    for i in range(n):
        net = f"D[{i % 4}]" if i % 5 == 0 else (f"N{i}" if i % 7 == 0 else f"a{i}")
        c.add(Component(f"R{i + 1}", "R", q("1 kohm"),
                        {"1": net, "2": f"a{i + 1}" if i % 3 else "0"}, {},
                        {"x": (i % 18) * 6, "y": (i // 18) * 6, "rot": (i % 4) * 90,
                         **({"mirror": "h"} if i % 11 == 0 else {})}))
    return c


def _nueva(qtbot, circuito, zoom, pan, **estado):
    from academic_core.ui.schematic import SchematicView
    v = SchematicView()
    qtbot.addWidget(v)
    v.resize(1400, 900)
    v.show()
    v.set_circuit(circuito, fit=False)
    v.viewport.zoom = zoom
    v.viewport.pan_x, v.viewport.pan_y = pan
    for k, val in estado.items():
        setattr(v, k, val)
    return v


def _igual_que_nueva(qtbot, v, **estado):
    otra = _nueva(qtbot, v.circuit, v.viewport.zoom, (v.viewport.pan_x, v.viewport.pan_y),
                  **estado)
    if otra.layout != v.layout:                    # tras `recolocar`: la misma colocación
        otra.layout = dict(v.layout)
        otra._layout_rev += 1
        otra._rebuild_index()
    assert v.grab().toImage() == otra.grab().toImage()


@pytest.mark.parametrize("zoom", [0.3, 0.45, 1.0])
def test_cachés_de_pintado_no_cambian_el_dibujo(vista, qtbot, zoom):
    from academic_core.ui.canvas import Selection
    c = _bus()
    vista.set_circuit(c, fit=False)
    vista.viewport.zoom = 0.35                     # vista general, otra escala que las de abajo
    vista.grab()                                   # cachés llenas a otra escala
    vista.viewport.zoom = zoom
    vista.viewport.pan_x, vista.viewport.pan_y = 40.0, 30.0
    vista.grab()
    vista.viewport.pan_by(3, -2)                   # desplazar con las cachés llenas
    _igual_que_nueva(qtbot, vista)
    vista._hover_pin = ("R6", "1")                 # red de bus caliente
    _igual_que_nueva(qtbot, vista, _hover_pin=("R6", "1"))
    vista._hover_pin = ("R2", "2")                 # red normal caliente
    _igual_que_nueva(qtbot, vista, _hover_pin=("R2", "2"))
    vista._hover_pin = None
    sel = Selection(frozenset({"R12", "R40"}))
    vista.selection = sel
    _igual_que_nueva(qtbot, vista, selection=sel)
    vista.selection = Selection()
    x, y, _r = vista.layout["R30"]
    vista.recolocar("R30", x + 2, y + 1)           # mover renueva líneas y piezas
    _igual_que_nueva(qtbot, vista)


def test_cachés_de_pintado_con_otro_circuito(vista, qtbot):
    vista.set_circuit(_bus(), fit=False)
    vista.viewport.zoom = 0.3
    vista.grab()
    otro = Circuit("otro")                         # otros tipos y otra orientación: un
    for i in range(200):                           # sprite viejo se vería distinto
        otro.add(Component(f"{'CL'[i % 2]}{i + 1}", "CL"[i % 2], q("1 uF") if i % 2 == 0 else q("1 mH"),
                           {"1": f"b{i}", "2": f"b{i + 1}" if i % 3 else "0"}, {},
                           {"x": (i % 15) * 6, "y": (i // 15) * 6, "rot": 90}))
    vista.set_circuit(otro, fit=False)
    vista.viewport.zoom = 0.3
    _igual_que_nueva(qtbot, vista)


def test_query_set_es_query_sin_orden():
    """Contra la fuerza bruta (todas las cajas, una a una), con cajas en el borde
    exacto de las celdas, negativas y que cubren una celda entera."""
    import random

    from academic_core.ui.canvas.geometry import Bounds
    from academic_core.ui.canvas.spatial import SpatialIndex
    rnd = random.Random(7)
    ix = SpatialIndex(cell=8.0)
    cajas = {}
    for k in range(400):
        x, y = rnd.choice([rnd.uniform(-60, 60), float(rnd.randint(-8, 8) * 8)]), rnd.uniform(-60, 60)
        w, h = rnd.choice([0.0, 0.8, 8.0, rnd.uniform(0, 30)]), rnd.uniform(0, 12)
        cajas[k] = Bounds(x, y, x + w, y + h)
        ix.insert(k, cajas[k])
    for _ in range(300):
        x0 = rnd.choice([rnd.uniform(-70, 70), float(rnd.randint(-9, 9) * 8)])
        y0 = rnd.choice([rnd.uniform(-70, 70), float(rnd.randint(-9, 9) * 8)])
        caja = Bounds(x0, y0, x0 + rnd.choice([0.0, 8.0, 16.0, rnd.uniform(0, 90)]),
                      y0 + rnd.choice([0.0, 8.0, 24.0, rnd.uniform(0, 90)]))
        fuerza = {k for k, b in cajas.items() if b.intersects(caja)}
        assert ix.query_set(caja) == fuerza == set(ix.query(caja))


def test_extent_se_renueva():
    from academic_core.ui.canvas.geometry import Bounds
    from academic_core.ui.canvas.spatial import SpatialIndex
    ix = SpatialIndex()
    assert ix.extent() is None
    ix.insert("a", Bounds(0, 0, 1, 1))
    assert ix.extent() == Bounds(0, 0, 1, 1)
    ix.insert("b", Bounds(5, -2, 6, 0))            # clave nueva: no pasa por `remove`
    assert ix.extent() == Bounds(0, -2, 6, 1)
    ix.move("b", Bounds(-3, 0, -1, 4))
    assert ix.extent() == Bounds(-3, 0, 1, 4)
    ix.remove("b")
    assert ix.extent() == Bounds(0, 0, 1, 1)
    ix.clear()
    assert ix.extent() is None


def test_recolocar_mueve_la_pieza_en_el_indice(qtbot):
    """Defecto previo hallado el 2026-11-05: `recolocar` no tocaba el índice
    espacial, así que una pieza traída desde fuera de la vista no se pintaba en su
    sitio nuevo (el culling la buscaba en el viejo) y el clic no la encontraba."""
    def circ():
        c = Circuit("x")
        c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "0"}, {}, {"x": 0, "y": 0, "rot": 0}))
        c.add(Component("R2", "R", q("1 kohm"), {"1": "a", "2": "b"}, {}, {"x": 200, "y": 0, "rot": 0}))
        return c
    v = _nueva(qtbot, circ(), 1.0, (100.0, 100.0))
    v.grab()
    v.recolocar("R2", 10, 5)
    assert v._component_at(v.to_px(10, 5)) == "R2"
    otra = _nueva(qtbot, circ(), 1.0, (100.0, 100.0))
    otra.layout["R2"] = (10, 5, 0)
    otra._layout_rev += 1
    otra._rebuild_index()
    assert v.grab().toImage() == otra.grab().toImage()


# -- oráculo diferencial: atajos de §7.12 frente al camino general ---------------------------

def _matriz(img):
    import numpy as np
    img = img.convertToFormat(img.Format.Format_RGB32)
    a = np.frombuffer(img.constBits(), dtype=np.uint32)
    return a.reshape(img.height(), img.bytesPerLine() // 4)[:, :img.width()].copy()


def _sin_pareja(a, b, k=3):
    """Px de ``a`` distintos de ``b`` sin su color en ``b`` a ``k`` px como mucho."""
    import numpy as np
    d = a != b
    ok = np.zeros_like(d)
    for dy in range(-k, k + 1):
        for dx in range(-k, k + 1):
            ok |= np.roll(np.roll(b, dy, 0), dx, 1) == a
    return int((d & ~ok).sum())


def _compara(img_a, img_b, dpr):
    """Igualdad exacta con escala entera; con escala fraccionaria, la cota de abajo
    (ver el bloque «escala de pantalla > 100 %»): poco distinto y casi todo a 3 px."""
    if float(dpr).is_integer():
        return img_a == img_b, "exacta"
    pytest.importorskip("numpy")
    a, b = _matriz(img_a), _matriz(img_b)
    fraccion = float((a != b).mean())
    sin = _sin_pareja(a, b) + _sin_pareja(b, a)
    return fraccion <= 0.01 and sin <= 1e-4 * a.size, {"fraccion": fraccion, "sin_pareja": sin}


def _dos_caminos(qtbot, circuito, zoom, pan, preparar=None):
    """La imagen con los atajos y la del camino general, en el mismo estado."""
    imgs = []
    for atajos in (True, False):
        v = _nueva(qtbot, circuito, zoom, pan)
        v._ATAJOS_712 = atajos
        if preparar is not None:
            preparar(v)
        imgs.append(v.grab().toImage())
    return imgs, v.devicePixelRatioF()


def _sel(v):
    from academic_core.ui.canvas import Selection
    v.selection = Selection(frozenset({"R12", "R40", "R41"}))


def _resaltes(v):
    v.highlights = {"R7": "new", "R8": "changed", "R9": "removed", "R10": "focus", "R11": ""}


def _anim(v):
    v.start_morph(None, ["R5", "R6"], None, "", 1000)
    v._anim_timer.stop()
    v._anim["p"] = 0.4


def _cable_a_medias(v):
    v._hover_pin = ("R2", "2")
    v._wire_from = ("R20", "1")


def _dos_pines_de_una_red(v):
    """Cursor y cable a medias en dos pines de la misma red con nombre, al revés del
    orden del mapa de pines: la etiqueta de la red va en el primero que se pinta."""
    from academic_core.application import schematic as S
    for net, miembros in v._nets().items():
        if net == S.GROUND or S.is_auto_net(net) or S.base_de_bus(net) or len(miembros) < 2:
            continue
        orden = [k for k in v._pins() if k in set(miembros)]
        v._hover_pin, v._wire_from = orden[1], orden[0]
        return
    raise AssertionError("el circuito no tiene una red con nombre de dos pines")


ESCENARIOS = {
    "dos_pines_de_una_red": _dos_pines_de_una_red,
    "reposo": None,
    "seleccion": _sel,
    "resaltes": _resaltes,
    "animacion": _anim,
    "red_caliente": lambda v: setattr(v, "_hover_pin", ("R2", "2")),
    "bus_caliente": lambda v: setattr(v, "_hover_pin", ("R6", "1")),
    "tierra_bajo_el_cursor": lambda v: setattr(v, "_hover_pin", ("R1", "2")),
    "cable_a_medias": _cable_a_medias,
    "solo_cable": lambda v: setattr(v, "_wire_from", ("R20", "1")),
}


@pytest.mark.parametrize("escenario", sorted(ESCENARIOS))
@pytest.mark.parametrize("zoom, pan", [(0.3, (40.0, 30.0)), (0.45, (-120.0, -60.5)),
                                       (1.0, (40.0, 30.0))])
def test_atajos_dan_la_misma_imagen_que_el_camino_general(qtbot, escenario, zoom, pan):
    (con, sin), dpr = _dos_caminos(qtbot, _bus(), zoom, pan, ESCENARIOS[escenario])
    ok, detalle = _compara(con, sin, dpr)
    assert ok, detalle


def test_atajos_con_la_rejilla_de_la_medida(qtbot):
    """El circuito de la medida de §7.12, en vista general y desplazado."""
    from academic_core.ui.schematic import SchematicView
    imgs = []
    for atajos in (True, False):
        v = SchematicView()
        qtbot.addWidget(v)
        v.resize(1400, 900)
        v.show()
        v._ATAJOS_712 = atajos
        v.set_circuit(_rejilla(2000), fit=True)
        v.viewport.pan_by(3, -2)
        imgs.append(v.grab().toImage())
    ok, detalle = _compara(imgs[0], imgs[1], v.devicePixelRatioF())
    assert ok, detalle


def test_culling_solo_se_salta_cuando_todo_cabe(qtbot):
    """`_visible_refs` da `None` (pintar todo) solo si la consulta daría todas."""
    from academic_core.ui.canvas.geometry import Bounds
    v = _nueva(qtbot, _bus(60), 1.0, (0.0, 0.0))
    e = v._index.extent()
    todas = set(v._index.query(e))
    casos = [e.padded(1.0), Bounds(e.x0 - 1, e.y0 + 5, e.x1 + 1, e.y1 + 1),
             Bounds(e.x0 + 5, e.y0 - 1, e.x1 + 1, e.y1 + 1), Bounds(e.x0, e.y0, e.x1, e.y1 - 3),
             Bounds(e.x0 + 1, e.y0, e.x1, e.y1)]
    for caja in casos:
        r = v._visible_refs(caja)
        esperado = set(v._index.query(caja))
        if r is None:
            assert esperado == todas, caja
        else:
            assert r == esperado, caja
    assert v._visible_refs(e.padded(1.0)) is None


# -- escala de pantalla > 100 % (Windows al 125/150 %), 2026-11-05 ---------------------------
# Con escala, el pintor del widget lleva la escala en su matriz y cada `drawPixmap`
# tomaba el camino transformado de Qt: era lo más caro del cuadro en la máquina del
# usuario. Los atajos pintan los sprites en px físicos con la escala deshecha. El
# camino general, con escala fraccionaria, reescala cada sprite (Qt redondea los dos
# bordes del destino por separado: la pieza sale un px físico más alta) y lo coloca con
# otro redondeo, así que ahí el oráculo no puede ser la igualdad exacta. Se exige que
# lo distinto no pase del 1 % de la imagen (medido: 0,01–0,11 % en el circuito de buses y
# 0,39 % en la rejilla densa de 2 000 piezas al 125 %) y que casi todo px
# distinto tenga, a 3 px físicos como mucho (2 px lógicos al 150 %), uno del mismo
# color en la otra imagen: los que no, como mucho el 0,01 % de la imagen (medido: 147
# de 1 750 000 al 125 % y 6 al 150 %; son tramos de una línea de bus caliente que la
# pata del sprite desplazado tapa en un camino y no en el otro). La que discrimina es
# esta segunda: una pieza que falte deja tinta sin pareja. Es una cota gruesa:
# el código de px físicos es el mismo con escala entera, y ahí (2) se exige la
# igualdad exacta, que es la que ve un error de posición pequeño.
# Corre en un subproceso porque la escala es de la pantalla, no del widget.

_GUION_ESCALA = r"""
import json, os, sys
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, sys.argv[1])
# `pythonpath = ["src"]` de pytest no llega al subproceso: sin esto solo funciona con el paquete instalado.
sys.path.insert(0, os.path.join(os.path.dirname(sys.argv[1]), "src"))
import numpy as np
from PySide6.QtWidgets import QApplication
app = QApplication([])
import test_circuits_ci4_rendimiento as T
from academic_core.ui.schematic import SchematicView

matriz, sin_pareja = T._matriz, T._sin_pareja

salida = {}
for nombre, prep in sorted(T.ESCENARIOS.items()):
    for zoom, pan in [(0.3, (40.0, 30.0)), (0.45, (-120.0, -60.5))]:
        imgs, dpr = [], None
        for atajos in (True, False):
            v = SchematicView(); v.resize(1400, 900); v.show(); v._ATAJOS_712 = atajos
            v.set_circuit(T._bus(), fit=False)
            v.viewport.zoom = zoom
            v.viewport.pan_x, v.viewport.pan_y = pan
            if prep is not None:
                prep(v)
            imgs.append(matriz(v.grab().toImage()))
            dpr = v.devicePixelRatioF()
        a, b = imgs
        salida[f"{nombre}@{zoom}"] = {"dpr": dpr, "iguales": bool((a == b).all()),
                                      "fraccion": float((a != b).mean()),
                                      "sin_pareja": sin_pareja(a, b) + sin_pareja(b, a),
                                      "px": int(a.size)}
print(json.dumps(salida))
"""


def _a_escala(escala):
    import json
    import subprocess
    import sys
    pytest.importorskip("numpy")
    dir_tests = os.path.dirname(os.path.abspath(__file__))
    env = {**os.environ, "QT_SCALE_FACTOR": str(escala), "QT_QPA_PLATFORM": "offscreen"}
    r = subprocess.run([sys.executable, "-c", _GUION_ESCALA, dir_tests], capture_output=True,
                       text=True, env=env, timeout=600, check=False)
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(r.stdout.strip().splitlines()[-1])


def test_atajos_con_escala_entera_dan_la_misma_imagen():
    res = _a_escala(2)
    assert {v["dpr"] for v in res.values()} == {2.0}
    assert all(v["iguales"] for v in res.values()), {k: v for k, v in res.items() if not v["iguales"]}


@pytest.mark.parametrize("escala", [1.25, 1.5])
def test_atajos_con_escala_fraccionaria_solo_difieren_en_pocos_px(escala):
    res = _a_escala(escala)
    assert {v["dpr"] for v in res.values()} == {escala}
    malos = {k: v for k, v in res.items() if v["sin_pareja"] > 1e-4 * v["px"] or v["fraccion"] > 0.01}
    assert not malos, malos
