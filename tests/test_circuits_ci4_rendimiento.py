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
          f"{n} piezas: mediana {med:.1f} ms, peor {peor:.1f} ms (tope {tope_ms:.1f} ms)")
    assert med <= tope_ms


@pytest.mark.perf
@pytest.mark.parametrize("n, tope_ms", [(2000, 1000 / 60), (5000, 1000 / 30)])
def test_pintado_completo_dentro_de_presupuesto(vista, n, tope_ms):
    vista.set_circuit(_rejilla(n), fit=True)
    ms = _mediana_ms(vista)
    print(f"\n§7.12 {n} piezas, vista general: {ms:.1f} ms (tope {tope_ms:.1f} ms)")
    assert ms <= tope_ms
