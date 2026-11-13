# SPDX-License-Identifier: MIT
"""CI-7 ola 39 (§8.9.1): flechas de sentido de ω (dominio).

Oráculos (no son el código probado):

* Circunferencia recorrida en sentido antihorario: la flecha en el ángulo θ
  apunta a (−sin θ, cos θ) (tangente, forma cerrada) y las flechas están
  equiespaciadas en ángulo.
* Recta: todas las flechas apuntan al mismo sentido de avance y quedan en
  ``(k + ½)/n`` de la longitud.
* Trayectoria inversa: la dirección se invierte (el sentido es el de la lista).
* Longitud de arco por fuerza bruta con ``math.hypot`` sobre el plano normalizado.
"""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.flechas import flechas


def _circulo(n=2000, ccw=True):
    sentido = 1 if ccw else -1
    return [(D(repr(math.cos(sentido * 2 * math.pi * k / n))),
             D(repr(math.sin(sentido * 2 * math.pi * k / n)))) for k in range(n + 1)]


@pytest.mark.parametrize("cantidad", [1, 3, 4, 8])
def test_circulo_antihorario_tangente_y_equiespaciado(cantidad):
    fl = flechas(_circulo(), cantidad)
    assert len(fl) == cantidad
    for k, f in enumerate(fl):
        theta = 2 * math.pi * (2 * k + 1) / (2 * cantidad)
        assert float(f.x) == pytest.approx(math.cos(theta), abs=2e-3)
        assert float(f.y) == pytest.approx(math.sin(theta), abs=2e-3)
        assert float(f.ux) == pytest.approx(-math.sin(theta), abs=2e-3)
        assert float(f.uy) == pytest.approx(math.cos(theta), abs=2e-3)
        assert float(f.fraccion) == pytest.approx((2 * k + 1) / (2 * cantidad), abs=1e-3)
        assert float(f.ux) ** 2 + float(f.uy) ** 2 == pytest.approx(1.0, abs=1e-12)


def test_circulo_horario_invierte_el_sentido():
    for f in flechas(_circulo(ccw=False), 4):
        theta = math.atan2(float(f.y), float(f.x))
        # horario: tangente = (sin θ, −cos θ)
        assert float(f.ux) == pytest.approx(math.sin(theta), abs=2e-3)
        assert float(f.uy) == pytest.approx(-math.cos(theta), abs=2e-3)


def test_recta_y_trayectoria_inversa():
    pts = [(D(k), D(2 * k)) for k in range(11)]               # (0,0) → (10,20)
    fl = flechas(pts, 4)
    assert [float(f.fraccion) for f in fl] == pytest.approx([0.125, 0.375, 0.625, 0.875])
    assert [float(f.x) for f in fl] == pytest.approx([1.25, 3.75, 6.25, 8.75])
    # en el plano normalizado la recta es la diagonal: u = (1/√2, 1/√2)
    assert all(float(f.ux) == pytest.approx(math.sqrt(0.5)) and float(f.uy) == pytest.approx(math.sqrt(0.5)) for f in fl)
    inv = flechas(list(reversed(pts)), 4)
    assert all(float(f.ux) == pytest.approx(-math.sqrt(0.5)) for f in inv)
    assert [float(f.x) for f in inv] == pytest.approx([8.75, 6.25, 3.75, 1.25])


def test_equiespaciado_en_longitud_de_arco_normalizada_contra_fuerza_bruta():
    # curva muy alargada: x de 0 a 1000, y de 0 a 1 (el plano normalizado la iguala)
    pts = [(D(k) * 10, D(repr(math.sin(k / 100 * math.pi)))) for k in range(101)]
    fl = flechas(pts, 5)
    rx = 1000.0
    ry = max(float(y) for _, y in pts) - min(float(y) for _, y in pts)
    cum = [0.0]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        cum.append(cum[-1] + math.hypot((float(x1) - float(x0)) / rx, (float(y1) - float(y0)) / ry))
    total = cum[-1]
    for k, f in enumerate(fl):
        # la flecha está en el punto cuya longitud acumulada es (k+½)/5 del total
        objetivo = total * (2 * k + 1) / 10
        # encuentra el tramo y comprueba que el punto de la flecha cae dentro
        i = max(j for j in range(len(cum)) if cum[j] <= objetivo + 1e-12)
        x0, x1 = float(pts[i][0]), float(pts[min(i + 1, 100)][0])
        assert min(x0, x1) - 1e-9 <= float(f.x) <= max(x0, x1) + 1e-9


def test_sin_flechas_cuando_no_hay_trayectoria():
    assert flechas([], 4) == () and flechas([(D(1), D(1))], 4) == ()
    assert flechas([(D(1), D(1)), (D(1), D(1))], 4) == ()          # puntos repetidos
    # un tramo repetido en medio no cuenta ni desvía
    pts = [(D(0), D(0)), (D(0), D(0)), (D(10), D(0)), (D(10), D(0))]
    fl = flechas(pts, 2)
    assert [float(f.x) for f in fl] == pytest.approx([2.5, 7.5])
    # eje sin extensión (horizontal): sin división por cero
    assert flechas([(D(0), D(5)), (D(4), D(5))], 1)[0].uy == 0


def test_entradas_invalidas():
    pts = [(D(0), D(0)), (D(1), D(1))]
    for malo in (0, -1, 201, True, 2.5, "3"):
        with pytest.raises(EntradaInvalida):
            flechas(pts, malo)
    with pytest.raises(EntradaInvalida):
        flechas([(0.5, D(0)), (D(1), D(1))], 2)
    with pytest.raises(EntradaInvalida):
        flechas([(D(0), D(0)), D(1)], 2)
    with pytest.raises(EntradaInvalida):
        flechas([(D("NaN"), D(0)), (D(1), D(1))], 2)


def test_la_direccion_en_datos_es_paralela_a_la_cuerda_aunque_los_ejes_difieran():
    # trayectoria muy asimétrica: x en [0, 1000], y en [0, 1]
    pts = [(D(k) * 10, D(repr(math.sin(k / 100 * math.pi)))) for k in range(101)]
    for f in flechas(pts, 6):
        # la cuerda que contiene a la flecha: busca el tramo cuyo x contiene f.x
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            if x0 <= f.x <= x1:
                cruz = float(f.dx) * float(y1 - y0) - float(f.dy) * float(x1 - x0)
                assert abs(cruz) < 1e-9 * (abs(float(f.dx)) + abs(float(f.dy)) + 1)
                assert float(f.dx) * float(x1 - x0) + float(f.dy) * float(y1 - y0) > 0
                # y la dirección normalizada (ux, uy) sale de (dx/rx, dy/ry)
                ry = max(float(y) for _, y in pts) - min(float(y) for _, y in pts)
                n = math.hypot(float(f.dx) / 1000.0, float(f.dy) / ry)
                assert float(f.ux) == pytest.approx(float(f.dx) / 1000.0 / n, abs=1e-9)
                assert float(f.uy) == pytest.approx(float(f.dy) / ry / n, abs=1e-9)
                break


def test_linea_vertical_no_divide_por_cero():
    fl = flechas([(D(5), D(0)), (D(5), D(4))], 1)[0]
    assert fl.ux == 0 and fl.uy == 1 and fl.dx == 0 and fl.dy > 0
