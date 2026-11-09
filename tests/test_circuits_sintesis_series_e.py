# SPDX-License-Identifier: MIT
"""CI-8 para la síntesis (2026-11-09): valores de `materializa` a series E.

`sintesis.valor_e` lleva un valor al de la serie más cercano en cociente y
`sintesis.normaliza` lo aplica a cada R, C y L del circuito, recalcula la H(s)
exacta y mide el desvío frente a la ideal.

Oráculos: búsqueda exhaustiva en 31 décadas (sin el cálculo de la década del
código); H(s) del Sallen-Key con los valores normalizados escrita a mano; el desvío
contra mpmath en una rejilla diez veces más fina.

No cubre: E48, E96, E192 (sus tablas no están), tolerancias de fabricación,
op-amps reales, la UI.
"""

from __future__ import annotations

import random
from fractions import Fraction

import pytest

from academic_core.domain.circuits.circuits import bode as B
from academic_core.domain.circuits.circuits import laplace_circuito as LC
from academic_core.domain.circuits.circuits import sintesis as S
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

mp = pytest.importorskip("mpmath")
F = Fraction


def _exhaustivo(x, serie):
    cands = [F(m) * F(10) ** k for k in range(-16, 15) for m in S.SERIES_E[serie]]
    return min(cands, key=lambda c: (max(c / x, x / c), c))


@pytest.mark.parametrize("serie", ["E6", "E12", "E24"])
def test_valor_e_es_el_mas_cercano_en_cociente_contra_exhaustivo(serie):
    rng = random.Random(serie)
    xs = [F(rng.randint(1, 10 ** 9), 10 ** rng.randint(0, 20)) for _ in range(300)]
    xs += [F(m) * F(10) ** k for m in S.SERIES_E[serie] for k in (-12, -1, 0, 3)]  # ya en la serie
    xs += [F(95), F(99999, 1000), F(1), F(10), F(100)]
    for x in xs:
        assert S.valor_e(x, serie) == _exhaustivo(x, serie), x


def test_serie_y_valor_invalidos_se_rehusan():
    with pytest.raises(EntradaInvalida, match="E6, E12 o E24"):
        S.valor_e(F(5), "E96")
    with pytest.raises(EntradaInvalida, match="positivos"):
        S.valor_e(F(0))


def _en_serie(x, serie):
    while x >= 100:
        x /= 10
    while x < 10:
        x *= 10
    return x in S.SERIES_E[serie]


def test_todos_los_valores_normalizados_estan_en_la_serie():
    h = B.FormaBode(F(-7, 2), (B.Esquina(F(3), 2, False, F(7, 10)), B.Esquina(F(30), 1, True),
                               B.Esquina(F(700), 2, True, F(3))), -1)
    for serie in ("E6", "E12", "E24"):
        n = S.normaliza(S.materializa(h), serie, h)
        for c in n.circuito.components:
            if c.type in ("R", "C", "L"):
                assert _en_serie(F(c.value.to_base()), serie), (serie, c.ref, c.value)


def test_valores_ya_en_la_serie_no_cambian_nada():
    """ω = 100, Q = 5, R0 = 10 kΩ: C1 = 10 µF y C2 = 0,1 µF ya son E6."""
    h = B.FormaBode(F(1), (B.Esquina(F(100), 2, False, F(5)),))
    m = S.materializa(h)
    n = S.normaliza(m, "E6", h)
    assert n.cambios == []
    assert n.h == LC.tension_en_s(m.circuito, m.salida, escalon=False)
    assert n.desvio_db < 1e-40 and n.desvio_fase < 1e-40


def test_sallen_key_normalizado_contra_la_formula_a_mano():
    """ω = 1000, Q = 0,7, R0 = 10 kΩ: C1 = 2Q/(ωR) = 140 nF → 150 nF y
    C2 = 1/(2QωR) = 71,43 nF → 68 nF en E12; H = 1/(1 + s·C2·2R + s²·R²·C1·C2)."""
    h = B.FormaBode(F(1), (B.Esquina(F(1000), 2, False, F(7, 10)),))
    n = S.normaliza(S.materializa(h), "E12", h)
    r, c1, c2 = F(10000), F(15, 10 ** 8), F(68, 10 ** 9)
    assert {(ref, b) for ref, _a, b, _e in n.cambios} == {("C1", c1), ("C2", c2)}
    assert n.h == LC.Racional.de([F(1)], [r * r * c1 * c2, 2 * r * c2, F(1)])
    # el desvío, contra mpmath en una rejilla 10 veces más fina (241 → 2401 puntos)
    with mp.workdps(40):
        def ideal(w):
            u = mp.mpc(0, w) / 1000
            return 1 / (1 + u / mp.mpf("0.7") + u * u)

        def real(w):
            s = mp.mpc(0, w)
            return 1 / (1 + s * 2 * 10000 * mp.mpf("68e-9") + s * s * 1e8 * mp.mpf("15e-8") * mp.mpf("68e-9"))
        peor = max(abs(20 * mp.log10(abs(real(w) / ideal(w))))
                   for w in (10 * mp.mpf(10) ** (mp.mpf(k) / 400) for k in range(2401)))
        assert abs(mp.mpf(str(n.desvio_db)) - peor) < mp.mpf("0.01") * peor
        en_w0 = abs(20 * mp.log10(abs(real(1000) / ideal(1000))))
        assert mp.mpf(str(n.desvio_db)) >= en_w0 - mp.mpf("1e-20")
