# SPDX-License-Identifier: MIT
"""CI-7 ola 37 (§8.9.1): carriles digitales y marcadores de evento dominio.

Oráculos (no son el código probado):

* Disparador de Schmitt: simulación por **fuerza bruta** de la recta a trozos
  evaluada con ``Fraction`` en una rejilla fina; el instante del flanco del
  dominio tiene que caer a menos de un paso de rejilla del de la fuerza bruta.
* Invariantes: los flancos alternan, en cada flanco la curva vale exactamente
  el umbral (evaluada con ``Fraction``), la escalera solo toma 0/1 y sus
  abscisas no decrecen.
* Senoide muestreada: sus cruces son k·T/2 y su máximo está en T/4 (forma
  cerrada; tolerancia de la interpolación lineal).
* Diferencial: sin histéresis, los flancos son los cruces de ``cursores``.
"""

from __future__ import annotations

import math
import random
from decimal import Decimal as D
from fractions import Fraction as F

import pytest

from academic_core.domain.circuits.circuits.carriles import digitaliza, eventos
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.cursores import cruces


def _y(pts, x):
    """Valor de la recta a trozos en x, con Fraction (oráculo propio)."""
    pts = [(F(a), F(b)) for a, b in pts]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x0 <= x <= x1 and x1 > x0:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return pts[-1][1] if x == pts[-1][0] else None


def _fuerza_bruta(pts, alto, bajo, paso):
    """Flancos (x, tipo) de un Schmitt sobre una rejilla de ``paso``."""
    x = F(pts[0][0])
    fin = F(pts[-1][0])
    estado = 1 if _y(pts, x) >= alto else 0
    flancos = []
    while x <= fin:
        v = _y(pts, x)
        if estado == 0 and v >= alto:
            estado = 1
            flancos.append((x, "sube"))
        elif estado == 1 and v <= bajo:
            estado = 0
            flancos.append((x, "baja"))
        x += paso
    return flancos


def _aleatoria(semilla, n=30):
    r = random.Random(semilla)
    xs = sorted(r.sample(range(1, 4000), n))
    return [(D(0), D(r.randint(-50, 50)) / 10)] + [
        (D(x) / 100, D(r.randint(-50, 50)) / 10) for x in xs]


@pytest.mark.parametrize("semilla", range(40))
def test_contra_fuerza_bruta_en_trazas_aleatorias(semilla):
    pts = _aleatoria(semilla)
    alto, bajo = F(1), F(-1, 2)
    paso = F(1, 2000)
    esperado = _fuerza_bruta(pts, alto, bajo, paso)
    d = digitaliza(pts, D(1), D("-0.5"))
    assert [t for _, t in d.flancos] == [t for _, t in esperado]
    for (x, _), (xe, _) in zip(d.flancos, esperado):
        # la fuerza bruta detecta el flanco en la primera muestra de la rejilla
        # posterior al cruce: 0 ≤ xe − x < paso
        assert 0 <= F(xe) - F(x) < paso + F(1, 10**30)


@pytest.mark.parametrize("semilla", range(40))
def test_invariantes(semilla):
    pts = _aleatoria(semilla + 100)
    alto, bajo = D("1.5"), D("-0.5")
    d = digitaliza(pts, alto, bajo)
    tipos = [t for _, t in d.flancos]
    esperado = ["sube", "baja"] * len(tipos)
    if d.estado_inicial == 0:
        assert tipos == esperado[:len(tipos)]
    else:
        assert tipos == esperado[1:len(tipos) + 1]
    for x, tipo in d.flancos:
        y = _y(pts, F(x))
        assert y is not None
        assert abs(y - F(alto if tipo == "sube" else bajo)) < F(1, 10**30)
    xs = [x for x, _ in d.puntos]
    assert xs == sorted(xs) and {v for _, v in d.puntos} <= {0, 1}
    assert d.puntos[0][0] == pts[0][0] and d.puntos[-1][0] == pts[-1][0]


def test_sin_histeresis_son_los_cruces_de_cursores():
    for semilla in range(20):
        pts = _aleatoria(semilla + 300)
        d = digitaliza(pts, D("0.73"))
        # cursores.cruces(sube) incluye los cruces que llevan a ≥; es el mismo
        # criterio (alcanzar el nivel); se comparan flanco a flanco
        sube = [x for x, t in d.flancos if t == "sube"]
        baja = [x for x, t in d.flancos if t == "baja"]
        ref_s = cruces(pts, D("0.73"), sentido="sube")
        ref_b = cruces(pts, D("0.73"), sentido="baja")
        # el estado inicial 1 hace que el primer "baja" no tenga "sube" previo
        assert len(sube) == len(ref_s) and len(baja) == len(ref_b)
        for a, b in zip(sube, ref_s):
            assert abs(a - b) < D("1e-30")
        for a, b in zip(baja, ref_b):
            assert abs(a - b) < D("1e-30")


def test_la_histeresis_quita_el_rebote():
    # señal que baja de 2 a 0 con un rebote de ±0,2 alrededor de 1
    pts = [(0, 2), (1, 1.05), (2, 0.95), (3, 1.05), (4, 0.95), (5, 0), (6, 2)]
    pts = [(D(a), D(str(b))) for a, b in pts]
    sin = digitaliza(pts, D(1))
    con = digitaliza(pts, D("1.1"), D("0.9"))
    assert len(sin.flancos) > len(con.flancos)
    assert [t for _, t in con.flancos] == ["baja", "sube"]
    # el ↓ llega al umbral 0.9 en el tramo (4, 0.95)→(5, 0); el ↑ al 1.1 en (5, 0)→(6, 2)
    assert abs(F(con.flancos[0][0]) - (4 + F(5, 100) / F(95, 100))) < F(1, 10**30)
    assert abs(F(con.flancos[1][0]) - (5 + F(11, 10) / 2)) < F(1, 10**30)
    assert con.estado_inicial == 1


def test_estado_inicial_y_banda():
    assert digitaliza([(0, 5), (1, 5)], 1).estado_inicial == 1
    assert digitaliza([(0, 0), (1, 0)], 1).estado_inicial == 0
    # igual al umbral alto cuenta como alto (≥), declarado
    assert digitaliza([(0, 1), (1, 1)], 1).estado_inicial == 1
    assert digitaliza([(0, 1), (1, 0)], 1, 0).flancos[0][1] == "baja"
    # dentro de la banda: 0 (declarado)
    assert digitaliza([(0, "0.5"), (1, "0.5")], 1, 0).estado_inicial == 0


def test_salto_en_abscisa_repetida():
    d = digitaliza([(0, 0), (1, 0), (1, 5), (2, 5), (2, -5), (3, -5)], 1, 0)
    assert d.flancos == ((D(1), "sube"), (D(2), "baja"))
    assert d.puntos == ((0, 0), (1, 0), (1, 1), (2, 1), (2, 0), (3, 0))


def test_vacio_una_muestra_y_errores():
    assert digitaliza([], 1).puntos == () and digitaliza([], 1).flancos == ()
    assert digitaliza([(0, 3)], 1).puntos == ((D(0), 1),)
    with pytest.raises(EntradaInvalida):
        digitaliza([(0, 0), (1, 1)], 0, 1)         # bajo > alto
    with pytest.raises(EntradaInvalida):
        digitaliza([(0, 0), (1, 1)], 0.5)          # float
    with pytest.raises(EntradaInvalida):
        digitaliza([(1, 0), (0, 1)], 0)            # abscisas decrecientes
    with pytest.raises(EntradaInvalida):
        digitaliza([(0, 0), (1, 1)], "NaN")


def test_tocar_el_umbral_sin_alcanzarlo_no_cuenta_y_alcanzarlo_si():
    assert digitaliza([(0, 0), (1, "0.99"), (2, 0)], 1).flancos == ()
    d = digitaliza([(0, 0), (1, 1), (2, 0)], 1, 1)
    assert [t for _, t in d.flancos] == ["sube", "baja"]


def test_eventos_de_una_senoide_contra_forma_cerrada():
    n = 4000
    f, T = 5, D("0.2")
    pts = [(D(k) * T / n * 3, D(repr(math.sin(2 * math.pi * f * k * 0.2 / n * 3))))
           for k in range(n + 1)]       # 3 periodos
    ev = eventos(pts, D(0))
    sube = [float(e.x) for e in ev if e.tipo == "sube"]
    baja = [float(e.x) for e in ev if e.tipo == "baja"]
    # sin(2π·5·t), t ∈ [0, 0.6]: ↓ en T/2 + kT; ↑ en kT (el 0 inicial no es un
    # cruce: la traza empieza en el nivel, no lo atraviesa)
    assert baja == pytest.approx([0.1, 0.3, 0.5], abs=1e-6)
    assert [round(x, 6) for x in sube if x > 1e-9] == pytest.approx([0.2, 0.4, 0.6], abs=1e-6)
    # máximos y mínimos globales: están (a la precisión del muestreo) en
    # T/4 + kT (máx) y 3T/4 + kT (mín)
    maximo = [e for e in ev if e.tipo == "max"][0]
    minimo = [e for e in ev if e.tipo == "min"][0]
    assert float(maximo.y) == pytest.approx(1.0, abs=1e-5)
    assert float(minimo.y) == pytest.approx(-1.0, abs=1e-5)
    assert min(abs((float(maximo.x) - 0.05) % 0.2), 0.2 - abs((float(maximo.x) - 0.05) % 0.2)) < 2e-4
    assert min(abs((float(minimo.x) - 0.15) % 0.2), 0.2 - abs((float(minimo.x) - 0.15) % 0.2)) < 2e-4


def test_eventos_ordenados_y_etiquetados():
    ev = eventos([(0, 0), (1, 2), (2, 0), (3, 2)], 1)
    assert [e.x for e in ev] == sorted(e.x for e in ev)
    assert {e.tipo for e in ev} == {"sube", "baja", "max", "min"}
    assert any(e.etiqueta.startswith("↑") for e in ev)
    assert eventos([], 1) == ()
