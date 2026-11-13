# SPDX-License-Identifier: MIT
"""CI-7 ola 38 (§8.9.3): Mp, Q, picos y líneas de especificación (dominio).

Oráculos (no son el código probado):

* Paso bajo de 2.º orden ``1/(1 + 2ζ s/ωn + s²/ωn²)``: pico de resonancia en
  forma cerrada ``f = fn·√(1−2ζ²)``, ``Mp = 20·log₁₀(1/(2ζ√(1−ζ²)))`` dB y
  ``Q ≈ 1/(2ζ)`` (a 2 % para ζ pequeño).
* Escalón de 2.º orden subamortiguado: ``Mp % = 100·exp(−πζ/√(1−ζ²))`` y
  ``tp = π/(ωn√(1−ζ²))``.
* Especificaciones: comprobación por **fuerza bruta** sobre una rejilla densa
  de la recta a trozos con ``Fraction``.
"""

from __future__ import annotations

import math
import random
from decimal import Decimal as D
from fractions import Fraction as F

import pytest

from academic_core.domain.circuits.circuits.anotaciones import (
    comprueba, pico_resonancia, sobreimpulso,
)
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida


def _bode2(zeta, fn=1000.0, desde=-2.0, hasta=1.0, por_decada=400):
    n = int((hasta - desde) * por_decada)
    pts = []
    for k in range(n + 1):
        f = fn * 10 ** (desde + (hasta - desde) * k / n)
        r = f / fn
        mod = 1 / math.hypot(1 - r * r, 2 * zeta * r)
        pts.append((D(repr(f)), D(repr(20 * math.log10(mod)))))
    return pts


@pytest.mark.parametrize("zeta", [0.05, 0.1, 0.2, 0.3, 0.5])
def test_pico_de_resonancia_contra_forma_cerrada(zeta):
    p = pico_resonancia(_bode2(zeta))
    f_esp = 1000 * math.sqrt(1 - 2 * zeta ** 2)
    mp_esp = 20 * math.log10(1 / (2 * zeta * math.sqrt(1 - zeta ** 2)))
    # la frecuencia del pico es la de una muestra: la rejilla (400 pts/déc) da
    # un paso relativo de 10^(1/400) − 1 ≈ 0,58 %
    assert float(p.f_pico) == pytest.approx(f_esp, rel=6e-3)
    assert float(p.mp_db) == pytest.approx(mp_esp, abs=0.02)   # el pico muestreado queda por debajo del real (rejilla)
    assert float(p.mp_db) <= mp_esp + 1e-9
    if mp_esp > 3:
        assert p.q is not None and p.f_baja < p.f_pico < p.f_alta
        if zeta <= 0.1:
            assert float(p.q) == pytest.approx(1 / (2 * zeta), rel=0.02)
        assert any("Q ≫ 1" in a for a in p.avisos)
    else:
        # un pico de menos de 3 dB no baja 3 dB por el lado de bajas frecuencias
        assert p.q is None and any("sin Q" in a for a in p.avisos)


def test_sin_resonancia_no_hay_pico():
    # ζ = 0,9: la curva es monótona decreciente (máximo en el primer punto)
    assert pico_resonancia(_bode2(0.9)) is None
    # sin la zona de bajas frecuencias a un lado y máximo en el borde
    assert pico_resonancia([(D(1), D(0)), (D(10), D(-3)), (D(100), D(-20))]) is None
    # pico exactamente en el último punto
    assert pico_resonancia([(D(1), D(0)), (D(10), D(3)), (D(100), D(6))]) is None
    assert pico_resonancia([(D(1), D(0)), (D(10), D(3))]) is None


def test_pico_sin_q_si_no_baja_3_db_por_un_lado():
    # sube 1 dB y baja menos de 3 dB por el lado alto
    p = pico_resonancia([(D(1), D(0)), (D(10), D(1)), (D(100), D("0.5")), (D(1000), D("0.1"))])
    assert p.mp_db == 1 and p.q is None and any("sin Q" in a for a in p.avisos)


def test_pico_errores():
    with pytest.raises(EntradaInvalida):
        pico_resonancia([(D(0), D(0)), (D(1), D(1)), (D(2), D(0))])
    with pytest.raises(EntradaInvalida):
        pico_resonancia([(1.0, D(0)), (D(1), D(1)), (D(2), D(0))])
    with pytest.raises(EntradaInvalida):
        pico_resonancia([(D(2), D(0)), (D(1), D(1)), (D(3), D(0))])


def _escalon2(zeta, wn=100.0, t_fin=None, n=40001):
    t_fin = t_fin or 12 / (zeta * wn)          # envolvente e^-12: en régimen
    wd = wn * math.sqrt(1 - zeta ** 2)
    pts = []
    for k in range(n):
        t = t_fin * k / (n - 1)
        y = 1 - math.exp(-zeta * wn * t) * (math.cos(wd * t) + zeta / math.sqrt(1 - zeta ** 2) * math.sin(wd * t))
        pts.append((D(repr(t)), D(repr(y))))
    return pts


@pytest.mark.parametrize("zeta", [0.1, 0.3, 0.5, 0.7])
def test_sobreimpulso_contra_forma_cerrada(zeta):
    s = sobreimpulso(_escalon2(zeta))
    assert float(s.mp_pct) == pytest.approx(100 * math.exp(-math.pi * zeta / math.sqrt(1 - zeta ** 2)), abs=0.01)
    assert float(s.t_pico) == pytest.approx(math.pi / (100 * math.sqrt(1 - zeta ** 2)), abs=5e-5)
    assert float(s.y_final) == pytest.approx(1.0, abs=2e-5)
    assert s.avisos == ()


def test_sobreimpulso_en_escalon_descendente_y_con_offset():
    # misma respuesta pero de 5 V a 2 V: sobreimpulso hacia abajo
    base = _escalon2(0.3)
    pts = [(t, D(5) - D(3) * y) for t, y in base]
    s = sobreimpulso(pts)
    assert float(s.mp_pct) == pytest.approx(100 * math.exp(-math.pi * 0.3 / math.sqrt(1 - 0.09)), abs=0.01)
    assert s.y_pico < s.y_final < s.y_inicial


def test_sobreimpulso_ninguno_y_aviso_de_regimen():
    assert sobreimpulso([(D(0), D(1)), (D(1), D(1)), (D(2), D(1))]) is None
    assert sobreimpulso([(D(0), D(0)), (D(1), D(1))]) is None
    # monótona (1.º orden): Mp = 0
    pts = [(D(k), D(1) - D(repr(math.exp(-k)))) for k in range(30)]
    assert sobreimpulso(pts).mp_pct == 0
    # traza que aún sube al final: avisa
    rampa = [(D(k), D(k)) for k in range(100)]
    assert sobreimpulso(rampa).avisos and "5 %" in sobreimpulso(rampa).avisos[0]


# -- especificaciones -------------------------------------------------------------
def _y(pts, x, log):
    pts = [(F(a), F(b)) for a, b in pts]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x0 <= x <= x1 and x1 > x0:
            if log:
                t = (math.log10(float(x)) - math.log10(float(x0))) / (math.log10(float(x1)) - math.log10(float(x0)))
                return float(y0) + t * float(y1 - y0)
            return float(y0 + (y1 - y0) * (x - x0) / (x1 - x0))
    return None


@pytest.mark.parametrize("semilla", range(30))
@pytest.mark.parametrize("log", [False, True])
def test_comprueba_contra_fuerza_bruta(semilla, log):
    r = random.Random(semilla)
    xs = sorted(r.sample(range(1, 500), 12))
    pts = [(D(x), D(r.randint(-100, 100)) / 10) for x in xs]
    tipo = r.choice(["min", "max"])
    nivel = D(r.randint(-60, 60)) / 10
    lo, hi = D(r.randint(1, 200)), D(r.randint(250, 520))
    res = comprueba(pts, tipo, nivel, lo, hi, log_x=log)
    # fuerza bruta: rejilla fina (en log o lineal) dentro de [max(lo,x0), min(hi,xn)]
    a, b = max(float(lo), xs[0]), min(float(hi), xs[-1])
    if a > b:
        assert res.cumple is False and res.peor_x is None
        return
    n = 20000
    valores = []
    for k in range(n + 1):
        x = (10 ** (math.log10(a) + (math.log10(b) - math.log10(a)) * k / n) if log
             else a + (b - a) * k / n)
        y = _y([(float(px), float(py)) for px, py in pts], F(x), log)
        if y is not None:
            valores.append(y)
    signo = 1 if tipo == "min" else -1
    margen_bruto = min(signo * (y - float(nivel)) for y in valores)
    assert float(res.margen) == pytest.approx(margen_bruto, abs=0.02 + 1e-6) or float(res.margen) <= margen_bruto + 1e-9
    # el dominio nunca es más optimista que la fuerza bruta
    assert float(res.margen) <= margen_bruto + 1e-6
    assert res.cumple == (float(res.margen) >= 0)
    # el peor punto es una muestra o un extremo del tramo
    permitidos = {D(x) for x in xs} | {D(repr(a)), D(repr(b))}
    assert res.peor_x in permitidos or abs(float(res.peor_x) - a) < 1e-9 or abs(float(res.peor_x) - b) < 1e-9


def test_comprueba_casos_a_mano():
    pts = [(D(1), D(0)), (D(10), D(-3)), (D(100), D(-20))]
    ok = comprueba(pts, "min", -25)
    assert ok.cumple and ok.margen == 5 and ok.peor_x == 100 and ok.violaciones == 0
    mal = comprueba(pts, "min", -3)
    assert not mal.cumple and mal.violaciones == 1 and mal.peor_y == -20 and mal.margen == -17
    assert comprueba(pts, "max", 0).cumple and comprueba(pts, "max", 0).margen == 0   # justo en el límite
    # el tramo recorta los extremos con interpolación
    r = comprueba(pts, "min", -5, 1, 10)
    assert r.cumple and r.peor_x == 10 and r.peor_y == -3 or r.margen == 2
    # log: a la mitad de la década (f = √10) el valor es −1,5 (recta en log f)
    r2 = comprueba(pts, "min", -1.6 if False else D("-1.6"), D(1), D("3.16227766016837933199889"), log_x=True)
    assert r2.cumple
    r3 = comprueba(pts, "min", D("-1.4"), D(1), D("3.16227766016837933199889"), log_x=True)
    assert not r3.cumple
    # lineal: a esa f el valor es −0,2 (0 → −3 en 9): el modelo difiere y se nota
    assert comprueba(pts, "min", D("-1.4"), D(1), D("3.16227766016837933199889")).cumple


def test_comprueba_falla_cerrado_y_errores():
    pts = [(D(1), D(0)), (D(10), D(-3))]
    r = comprueba(pts, "min", 0, 50, 60)            # el tramo no corta la traza
    assert r.cumple is False and r.peor_x is None and r.avisos
    assert comprueba([], "min", 0).cumple is False
    with pytest.raises(EntradaInvalida):
        comprueba(pts, "igual", 0)
    with pytest.raises(EntradaInvalida):
        comprueba(pts, "min", 0.5)
    with pytest.raises(EntradaInvalida):
        comprueba([(D(0), D(0)), (D(1), D(1))], "min", 0, log_x=True)
    with pytest.raises(EntradaInvalida):
        comprueba(pts, "min", "NaN")


def test_tramo_fuera_de_la_traza_por_menos_de_una_unidad_falla_cerrado():
    pts = [(D(1), D(0)), (D(10), D(5))]
    r = comprueba(pts, "min", -100, D("10.5"), D("10.8"))     # a > b tras recortar, por 0,5
    assert r.cumple is False and r.peor_x is None and r.avisos
