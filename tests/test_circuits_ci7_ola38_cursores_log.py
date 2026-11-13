# SPDX-License-Identifier: MIT
"""CI-7 ola 38 (§8.9.3): cursores con pendiente en dB/década.

Oráculos (no son el código probado):

* Traza **exactamente** lineal en log f (``y = m·log₁₀f + c``): la pendiente de
  cualquier par de cursores es ``m`` (y ``m·log₁₀2`` por octava).
* Polo simple ``|H| = −10·log₁₀(1 + (f/fc)²)``: lejos de la esquina la pendiente
  tiende a −20 dB/déc (forma cerrada); en la esquina vale ≈ −3,01 dB de nivel.
* Pendiente de la cuerda contra la fórmula directa con ``math.log10``.
"""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.cursores_log import lectura_log


def _recta(m, c, n=50, f0=D(1), f1=D(10000)):
    pts = []
    for k in range(n):
        f = f0 * (f1 / f0) ** (D(k) / D(n - 1))
        pts.append((f, m * f.log10() + c))
    return pts


@pytest.mark.parametrize("m", [D(-40), D(-20), D(0), D(20), D("-6.02")])
def test_traza_lineal_en_log_da_su_pendiente(m):
    pts = _recta(m, D(7))
    for fa, fb in ((D(2), D(200)), (D("1.5"), D("9000")), (D(100), D(10))):
        r = lectura_log(pts, fa, fb)
        esperado = m if fa != fb else None
        assert abs(r.pendiente_db_decada - esperado) < D("1e-20") or (
            fa > fb and abs(r.pendiente_db_decada - m) < D("1e-20"))
        assert abs(r.pendiente_db_octava - m * D(2).log10()) < D("1e-20")
        assert abs(r.dy - m * (fb / fa).log10()) < D("1e-20")


def test_polo_simple_tiende_a_menos_20_db_por_decada():
    fc = 1000.0
    pts = [(D(repr(10 ** (k / 100))), D(repr(-10 * math.log10(1 + (10 ** (k / 100) / fc) ** 2))))
           for k in range(0, 701)]           # 1 Hz … 10 MHz
    r = lectura_log(pts, D("1e5"), D("1e6"))     # dos décadas por encima de fc
    assert float(r.pendiente_db_decada) == pytest.approx(-20.0, abs=0.01)
    assert float(r.decadas) == pytest.approx(1.0, abs=1e-12)
    assert float(r.octavas) == pytest.approx(math.log2(10), abs=1e-12)
    assert float(r.pendiente_db_octava) == pytest.approx(-20 * math.log10(2), abs=0.01)
    # en la banda de paso la pendiente es ~0
    assert abs(float(lectura_log(pts, D(1), D(10)).pendiente_db_decada)) < 0.01


def test_contra_formula_directa_en_trazas_distintas():
    import random
    r = random.Random(5)
    pts = [(D(repr(1.0 + k * 0.7)), D(r.randint(-300, 300)) / 10) for k in range(40)]
    for fa, fb in ((3.0, 20.0), (1.0, 27.3), (10.0, 10.5)):
        lec = lectura_log(pts, D(repr(fa)), D(repr(fb)))
        xs = [float(x) for x, _ in pts]
        ys = [float(y) for _, y in pts]

        def y_en(x):
            for i in range(1, len(xs)):
                if xs[i - 1] <= x <= xs[i]:
                    t = (math.log10(x) - math.log10(xs[i - 1])) / (math.log10(xs[i]) - math.log10(xs[i - 1]))
                    return ys[i - 1] + t * (ys[i] - ys[i - 1])
        esperado = (y_en(fb) - y_en(fa)) / math.log10(fb / fa)
        assert float(lec.pendiente_db_decada) == pytest.approx(esperado, rel=1e-9, abs=1e-9)


def test_cursor_fuera_de_la_traza_y_coincidentes():
    pts = _recta(D(-20), D(0))
    r = lectura_log(pts, D("0.5"), D(100))
    assert r.ya is None and r.pendiente_db_decada is None and any("fuera" in a for a in r.avisos)
    r2 = lectura_log(pts, D(100), D(100))
    assert r2.pendiente_db_decada is None and r2.decadas == 0 and any("coinciden" in a for a in r2.avisos)


def test_invalidos():
    pts = _recta(D(-20), D(0))
    for malo in (D(0), D(-1)):
        with pytest.raises(EntradaInvalida):
            lectura_log(pts, malo, D(10))
    with pytest.raises(EntradaInvalida):
        lectura_log(pts, 1.5, D(10))                 # float
    with pytest.raises(EntradaInvalida):
        lectura_log([(D(0), D(1)), (D(1), D(2))], D("0.5"), D(1))    # abscisa 0 en la traza
    with pytest.raises(EntradaInvalida):
        lectura_log([(D(2), D(1)), (D(1), D(2))], D("1.5"), D(2))    # decreciente
