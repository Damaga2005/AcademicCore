# SPDX-License-Identifier: MIT
"""Ola 53 (§6.9): etiquetas «referencia + valor» colocadas sin solapar, con halo.

Oráculos:

- **Áreas** con ``QRectF.intersected`` de Qt, no con la función ``solape``.
- **Diferencial**: una versión ingenua del mismo voraz (sin índice por celdas,
  todo contra todo) escrita aquí; debe elegir lo mismo.
- **Fuerza bruta** en casos pequeños: el resultado es un óptimo local (mover
  una sola etiqueta no baja el solape total) y nunca peor que no mover nada.
- **Píxeles** para el halo: alrededor del texto hay papel encima de la tinta.

Lo que no se prueba: que el voraz encuentre el óptimo global (no lo promete),
ni el aspecto en una pantalla real.
"""

from __future__ import annotations

import itertools
import os
import random

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from academic_core.ui.canvas import etiquetas as ET  # noqa: E402


def _qt_area(a, b):
    from PySide6.QtCore import QRectF
    ra = QRectF(a[0], a[1], a[2] - a[0], a[3] - a[1])
    rb = QRectF(b[0], b[1], b[2] - b[0], b[3] - b[1])
    i = ra.intersected(rb)
    return 0.0 if i.isEmpty() else i.width() * i.height()


def _caja(rnd, ancho=200):
    x, y = rnd.uniform(0, ancho), rnd.uniform(0, ancho)
    return (x, y, x + rnd.uniform(4, 30), y + rnd.uniform(4, 14))


def _instancia(rnd, n, k, obst=3, ancho=200):
    pets = [ET.Peticion(f"E{i}", tuple(tuple(_caja(rnd, ancho) for _ in range(rnd.randint(1, 2)))
                                       for _ in range(k)))
            for i in range(n)]
    return pets, [_caja(rnd, ancho) for _ in range(obst)]


# ---------------------------------------------------------------------------
# La función pura
# ---------------------------------------------------------------------------

def test_solape_contra_qt(qapp):
    rnd = random.Random(1)
    for _ in range(3000):
        a, b = _caja(rnd, 60), _caja(rnd, 60)
        assert ET.solape(a, b) == pytest.approx(_qt_area(a, b), abs=1e-9)
    assert ET.solape((0, 0, 1, 1), (1, 0, 2, 1)) == 0.0          # solo se tocan


def test_sin_choques_se_queda_la_de_siempre():
    rnd = random.Random(2)
    for _ in range(300):
        n = rnd.randint(1, 8)
        pets = []
        for i in range(n):
            base = ((i * 100.0, 0.0, i * 100.0 + 40, 10.0),)
            pets.append(ET.Peticion(f"E{i}", (base, *(((rnd.uniform(0, 900), 0, 950, 10),),) * 2)))
        assert ET.coloca(pets) == {f"E{i}": 0 for i in range(n)}


def _voraz_ingenuo(pets, obst, marco=None):
    """La misma regla, todo contra todo, sin índice: el oráculo diferencial."""
    def fuera(c):
        return 0.0 if marco is None else (c[2] - c[0]) * (c[3] - c[1]) - _qt_area(c, marco)

    def coste(g, otras):
        return sum(fuera(c) + sum(_qt_area(c, o) for o in otras) for c in g)

    el = {}
    puestas = []
    for p in pets:
        cs = [coste(g, list(obst) + puestas) for g in p.candidatas]
        k = min(range(len(cs)), key=lambda i: (cs[i], i))
        el[p.clave] = k
        puestas += list(p.candidatas[k])
    for _ in range(ET.REPASOS):
        movida = False
        for p in pets:
            otras = list(obst) + [c for o in pets if o.clave != p.clave
                                  for c in o.candidatas[el[o.clave]]]
            cs = [coste(g, otras) for g in p.candidatas]
            k = min(range(len(cs)), key=lambda i: (cs[i], i))
            if cs[k] < cs[el[p.clave]] - 1e-9:
                el[p.clave] = k
                movida = True
        if not movida:
            break
    return el


@pytest.mark.parametrize("semilla", range(6))
def test_igual_que_el_voraz_ingenuo(qapp, semilla):
    rnd = random.Random(100 + semilla)
    for _ in range(40):
        pets, obst = _instancia(rnd, rnd.randint(1, 12), rnd.randint(1, 5), rnd.randint(0, 6))
        marco = (0.0, 0.0, 200.0, 200.0) if rnd.random() < 0.5 else None
        assert ET.voraz(pets, obst, marco) == _voraz_ingenuo(pets, obst, marco)


def test_optimo_local_y_nunca_peor_que_no_mover():
    rnd = random.Random(3)
    for _ in range(400):
        pets, obst = _instancia(rnd, rnd.randint(1, 7), rnd.randint(1, 4), rnd.randint(0, 4), 80)
        el = ET.coloca(pets, obst)
        total = ET.solape_total(pets, el, obst)
        assert total <= ET.solape_total(pets, {p.clave: 0 for p in pets}, obst) + 1e-9
        for p in pets:
            for k in range(len(p.candidatas)):
                otro = {**el, p.clave: k}
                assert ET.solape_total(pets, otro, obst) >= total - 1e-9, (p.clave, k)


def _bruta(pets, obst):
    claves = [p.clave for p in pets]
    return min(ET.solape_total(pets, dict(zip(claves, combo)), obst)
               for combo in itertools.product(*(range(len(p.candidatas)) for p in pets)))


def test_en_casos_pequenos_da_el_optimo_de_la_fuerza_bruta():
    """Con pocas combinaciones el paso 3 lo prueba todo: el total es el mínimo."""
    rnd = random.Random(4)
    for _ in range(400):
        pets, obst = _instancia(rnd, rnd.randint(1, 5), rnd.randint(1, 4), rnd.randint(0, 3), 70)
        got = ET.solape_total(pets, ET.coloca(pets, obst), obst)
        assert got == pytest.approx(_bruta(pets, obst), abs=1e-6)


def test_el_voraz_solo_no_siempre_llega_y_por_eso_hay_paso_3():
    """Medido: sin el paso 3, el voraz no da con el cero en algunos casos que lo tienen."""
    rnd = random.Random(4)
    fallos = casos = 0
    while casos < 300:
        pets, obst = _instancia(rnd, 4, 3, 2, 70)
        if _bruta(pets, obst) > 0:
            continue
        casos += 1
        fallos += ET.solape_total(pets, ET.voraz(pets, obst), obst) > 0
        assert ET.solape_total(pets, ET.coloca(pets, obst), obst) == 0
    assert fallos > 0                       # 44 de 300 al escribirlo


def test_grupo_demasiado_grande_se_queda_con_el_voraz(monkeypatch):
    rnd = random.Random(8)
    for _ in range(50):
        pets, obst = _instancia(rnd, 5, 3, 2, 50)
        monkeypatch.setattr(ET, "LIMITE_EXHAUSTIVO", 1)
        assert ET.coloca(pets, obst) == ET.voraz(pets, obst)
        monkeypatch.undo()


def test_determinista():
    rnd = random.Random(5)
    pets, obst = _instancia(rnd, 30, 5, 10)
    assert ET.coloca(pets, obst) == ET.coloca(list(pets), list(obst))


@pytest.mark.parametrize(("pets", "msg"), [
    ([ET.Peticion("A", ())], "ninguna posición"),
    ([ET.Peticion("A", (((0, 0, 1, 1),),)), ET.Peticion("A", (((0, 0, 1, 1),),))], "repetida"),
    ([ET.Peticion("A", (((2, 0, 1, 1),),))], "mal formada"),
    ([ET.Peticion("A", (((0, 2, 1, 1),),))], "mal formada"),
])
def test_entradas_malas(pets, msg):
    with pytest.raises(ValueError, match=msg):
        ET.coloca(pets)


def test_obstaculos_iguales_cuentan_por_separado():
    """Dos obstáculos iguales (el mismo objeto) solapan dos veces."""
    doble = (0.0, 0.0, 10.0, 5.0)                 # 50 de solape con la candidata 0
    otro = (100.0, 0.0, 108.0, 10.0)              # 80 con la candidata 1
    pets = [ET.Peticion("A", (((0.0, 0.0, 10.0, 10.0),), ((100.0, 0.0, 110.0, 10.0),)))]
    assert ET.coloca(pets, [doble, otro]) == {"A": 0}      # 50 < 80
    assert ET.coloca(pets, [doble, doble, otro]) == {"A": 1}   # 100 > 80


def test_el_marco_cuenta():
    pets = [ET.Peticion("A", (((-20.0, 0.0, -5.0, 10.0),), ((5.0, 0.0, 20.0, 10.0),)))]
    assert ET.coloca(pets) == {"A": 0}
    assert ET.coloca(pets, marco=(0.0, 0.0, 100.0, 100.0)) == {"A": 1}


# ---------------------------------------------------------------------------
# En el lienzo
# ---------------------------------------------------------------------------

def _vista(qtbot, piezas, layout, w=800, h=500):
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.units import parse_quantity as q
    from academic_core.ui.schematic import SchematicView
    c = Circuit("x")
    for ref, tipo, val, pines in piezas:
        c.add(Component(ref, tipo, q(val), pines))
    v = SchematicView()
    qtbot.addWidget(v)
    v.resize(w, h)
    v.set_circuit(c)
    v.layout = dict(layout)
    v._layout_rev += 1
    v._rebuild_index()
    v.fit()
    return v


def _pinta(v):
    from PySide6.QtGui import QImage
    img = QImage(v.width(), v.height(), QImage.Format.Format_RGB32)
    v.render(img)
    return img


def _rq(c):
    from PySide6.QtCore import QRectF
    return QRectF(c)


def test_tres_resistencias_apiladas_sin_solape(qtbot):
    piezas = [(f"R{i}", "R", v, {"1": f"a{i}", "2": f"b{i}"})
              for i, v in ((1, "1 kohm"), (2, "2.2 kohm"), (3, "4.7 kohm"))]
    v = _vista(qtbot, piezas, {"R1": (0, 0, 0), "R2": (0, 2, 0), "R3": (0, 4, 0)})
    _pinta(v)
    et = v.ultimas_etiquetas
    assert set(et) == {"R1", "R2", "R3"}
    assert any(k != 0 for k, _c, _t in et.values())          # alguna se movió
    cajas = [(r, c) for r, (_k, cs, _t) in et.items() for c in cs]
    for (r1, a), (r2, b) in itertools.combinations(cajas, 2):
        if r1 != r2:
            assert not a.intersects(b), (r1, r2)
    # y ninguna encima del cuerpo de una pieza
    for r, a in cajas:
        for ref in v.layout:
            b = v._body_bounds(ref)
            q0, q1 = v.to_px(b.x0, b.y0), v.to_px(b.x1, b.y1)
            from PySide6.QtCore import QRectF
            assert not a.intersects(QRectF(q0, q1).normalized()), (r, ref)
    assert {t[0] for _k, _c, t in et.values()} == {"R1", "R2", "R3"}
    assert ["2,2 kΩ" in t for _k, _c, t in et.values()].count(True) == 1


def test_sin_choques_las_etiquetas_no_se_mueven(qtbot):
    piezas = [("R1", "R", "1 kohm", {"1": "a", "2": "b"}),
              ("R2", "R", "1 kohm", {"1": "c", "2": "d"})]
    v = _vista(qtbot, piezas, {"R1": (0, 0, 0), "R2": (12, 0, 0)})
    _pinta(v)
    assert {r: k for r, (k, _c, _t) in v.ultimas_etiquetas.items()} == {"R1": 0, "R2": 0}


def test_vertical_tambien(qtbot):
    piezas = [("R1", "R", "1 kohm", {"1": "a", "2": "b"}),
              ("R2", "R", "1 kohm", {"1": "c", "2": "d"})]
    v = _vista(qtbot, piezas, {"R1": (0, 0, 90), "R2": (2, 0, 90)})
    _pinta(v)
    et = v.ultimas_etiquetas
    a = [c for c in et["R1"][1]]
    b = [c for c in et["R2"][1]]
    assert not any(x.intersects(y) for x in a for y in b)


def test_capa_de_valores_apagada_solo_la_referencia(qtbot):
    piezas = [("R1", "R", "1 kohm", {"1": "a", "2": "b"})]
    v = _vista(qtbot, piezas, {"R1": (0, 0, 0)})
    v.layers["valores"] = False
    _pinta(v)
    assert v.ultimas_etiquetas["R1"][2] == ["R1"]


def test_el_halo_pone_papel_sobre_la_tinta(qtbot):
    """Sobre un fondo de tinta, dentro de la caja del texto aparece papel."""
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QColor, QFont, QImage, QPainter
    piezas = [("R1", "R", "1 kohm", {"1": "a", "2": "b"})]
    v = _vista(qtbot, piezas, {"R1": (0, 0, 0)})
    img = QImage(v.width(), v.height(), QImage.Format.Format_RGB32)
    img.fill(QColor(0, 0, 0))
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    fuente = QFont()
    fuente.setPointSizeF(12)
    centro = QPointF(400, 250)
    v._pinta_etiquetas(p, [("R1", centro, False, "1 kΩ", QColor(255, 0, 0), 1.0)],
                       fuente, QColor(0, 0, 255), QColor(255, 255, 255), [])
    p.end()
    papel = 0
    for caja in v.ultimas_etiquetas["R1"][1]:
        for y in range(int(caja.top()), int(caja.bottom())):
            for x in range(int(caja.left()), int(caja.right())):
                c = img.pixelColor(x, y)
                papel += (c.red(), c.green(), c.blue()) == (255, 255, 255)
    assert papel > 20, papel


def test_sin_etiquetas_pendientes_queda_vacio(qtbot):
    from PySide6.QtGui import QFont, QImage, QPainter, QColor
    piezas = [("R1", "R", "1 kohm", {"1": "a", "2": "b"})]
    v = _vista(qtbot, piezas, {"R1": (0, 0, 0)})
    _pinta(v)
    assert v.ultimas_etiquetas
    img = QImage(10, 10, QImage.Format.Format_RGB32)
    p = QPainter(img)
    v._pinta_etiquetas(p, [], QFont(), QColor(0, 0, 0), QColor(255, 255, 255), [])
    p.end()
    assert v.ultimas_etiquetas == {}


def test_repintar_lo_mismo_no_vuelve_a_colocar(qtbot, monkeypatch):
    piezas = [(f"R{i}", "R", "1 kohm", {"1": f"a{i}", "2": f"b{i}"}) for i in range(3)]
    v = _vista(qtbot, piezas, {"R0": (0, 0, 0), "R1": (0, 2, 0), "R2": (0, 4, 0)})
    llamadas = []
    original = ET.coloca
    monkeypatch.setattr(ET, "coloca", lambda *a, **k: llamadas.append(1) or original(*a, **k))
    _pinta(v)
    primero = dict(v.ultimas_etiquetas)
    _pinta(v)
    assert len(llamadas) == 1
    assert {r: k for r, (k, _c, _t) in v.ultimas_etiquetas.items()} == \
        {r: k for r, (k, _c, _t) in primero.items()}
    v.viewport.zoom *= 1.3                       # otra geometría: se recoloca
    _pinta(v)
    assert len(llamadas) == 2


def test_los_nombres_de_red_son_obstaculos(qtbot):
    """La etiqueta de la pieza no se pone encima del nombre de una red."""
    from PySide6.QtCore import QRectF
    piezas = [("R1", "R", "1 kohm", {"1": "a", "2": "b"})]
    v = _vista(qtbot, piezas, {"R1": (0, 0, 0)})
    _pinta(v)
    (k0, cajas0, _t) = v.ultimas_etiquetas["R1"]
    assert k0 == 0
    # un nombre de red justo donde va la referencia
    from PySide6.QtGui import QColor, QFont, QImage, QPainter
    img = QImage(v.width(), v.height(), QImage.Format.Format_RGB32)
    p = QPainter(img)
    fuente = QFont()
    fuente.setPointSizeF(max(8.0, 9.0 * v.viewport.zoom))
    x, y, _r = v.layout["R1"]
    vertical = False
    pendientes = [("R1", v.to_px(x, y), vertical, "1 kΩ", QColor(0, 0, 0), 1.0)]
    v._pinta_etiquetas(p, pendientes, fuente, QColor(0, 0, 0), QColor(255, 255, 255), [])
    caja_ref = v.ultimas_etiquetas["R1"][1][0]
    assert v.ultimas_etiquetas["R1"][0] == 0
    v._cache_etiquetas = None
    v._pinta_etiquetas(p, pendientes, fuente, QColor(0, 0, 0), QColor(255, 255, 255),
                       [QRectF(caja_ref)])
    p.end()
    k, cajas, _t = v.ultimas_etiquetas["R1"]
    assert k != 0 and not any(c.intersects(caja_ref) for c in cajas)


def test_una_etiqueta_que_se_sale_de_la_vista_entra(qtbot):
    """Con la pieza pegada al borde de arriba, la referencia de siempre quedaría fuera."""
    piezas = [("R1", "R", "1 kohm", {"1": "a", "2": "b"}),
              ("R2", "R", "1 kohm", {"1": "c", "2": "d"})]
    v = _vista(qtbot, piezas, {"R1": (0, 0, 0), "R2": (0, 6, 0)})
    x, y, _r = v.layout["R1"]
    v._auto_fit = False                                  # que el pintado no reencuadre
    v.viewport.pan_y -= v.to_px(x, y).y() - v.u * 0.9    # R1 a 0,9 u del borde
    _pinta(v)
    k, cajas, _t = v.ultimas_etiquetas["R1"]
    assert k != 0
    assert all(c.top() >= 0 for c in cajas)


def test_dos_pintados_seguidos_salen_iguales(qtbot):
    """Defecto propio cazado por la batería: el halo con ``strokePath`` de un
    ``QPainterPath.addText`` dejaba el primer pintado distinto de los siguientes."""
    from academic_core.application.simulation_service import SimulationService
    from academic_core.ui.schematic import SchematicView
    v = SchematicView()
    qtbot.addWidget(v)
    v.resize(500, 300)
    v.set_circuit(SimulationService.__new__(SimulationService).demo_rc_step())
    assert v.grab().toImage() == v.grab().toImage()
