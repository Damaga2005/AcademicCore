# SPDX-License-Identifier: MIT
"""CI-8 para la síntesis (2026-11-09): valores de `materializa` a series E.

`sintesis.valor_e` lleva un valor al de la serie más cercano en cociente y
`sintesis.normaliza` lo aplica a cada R, C y L del circuito, recalcula la H(s)
exacta y mide el desvío frente a la ideal.

Oráculos: búsqueda exhaustiva en 31 décadas (sin el cálculo de la década del
código); H(s) del Sallen-Key con los valores normalizados escrita a mano; el desvío
contra mpmath en una rejilla diez veces más fina.

Desde el 2026-11-09 (novena tanda), E48, E96 y E192: contra las listas de una
fuente **secundaria** (el artículo «E series of preferred numbers» de la Wikipedia
inglesa, texto bruto descargado el 2026-11-09; sus dos copias, la lista y la tabla,
coinciden entre sí), no contra la norma IEC 60063 misma, que no está a mano; la
diferencial con `filtros.valores_serie` (otra implementación, en Decimal).

No cubre: la norma IEC 60063 en sí, tolerancias de fabricación, la UI.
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


@pytest.mark.parametrize("serie", ["E6", "E12", "E24", "E48", "E96", "E192"])
def test_valor_e_es_el_mas_cercano_en_cociente_contra_exhaustivo(serie):
    rng = random.Random(serie)
    xs = [F(rng.randint(1, 10 ** 9), 10 ** rng.randint(0, 20)) for _ in range(300)]
    xs += [F(m) * F(10) ** k for m in S.SERIES_E[serie] for k in (-12, -1, 0, 3)]  # ya en la serie
    xs += [F(95), F(99999, 1000), F(1), F(10), F(100)]
    for x in xs:
        assert S.valor_e(x, serie) == _exhaustivo(x, serie), x


def test_serie_y_valor_invalidos_se_rehusan():
    with pytest.raises(EntradaInvalida, match="E6, E12, E24, E48, E96 o E192"):
        S.valor_e(F(5), "E384")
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
    for serie in ("E6", "E12", "E24", "E48", "E96", "E192"):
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


# --- novena tanda: E48, E96 y E192 ------------------------------------------
# Lista de E192 de la fuente secundaria (ver la cabecera), copiada del texto bruto
# por un script, no a mano. E96 y E48 son, en esa fuente, uno de cada dos y uno de
# cada cuatro de E192.
E192_FUENTE = (
    "1.00", "1.01", "1.02", "1.04", "1.05", "1.06", "1.07", "1.09", "1.10", "1.11",
    "1.13", "1.14", "1.15", "1.17", "1.18", "1.20", "1.21", "1.23", "1.24", "1.26",
    "1.27", "1.29", "1.30", "1.32", "1.33", "1.35", "1.37", "1.38", "1.40", "1.42",
    "1.43", "1.45", "1.47", "1.49", "1.50", "1.52", "1.54", "1.56", "1.58", "1.60",
    "1.62", "1.64", "1.65", "1.67", "1.69", "1.72", "1.74", "1.76", "1.78", "1.80",
    "1.82", "1.84", "1.87", "1.89", "1.91", "1.93", "1.96", "1.98", "2.00", "2.03",
    "2.05", "2.08", "2.10", "2.13", "2.15", "2.18", "2.21", "2.23", "2.26", "2.29",
    "2.32", "2.34", "2.37", "2.40", "2.43", "2.46", "2.49", "2.52", "2.55", "2.58",
    "2.61", "2.64", "2.67", "2.71", "2.74", "2.77", "2.80", "2.84", "2.87", "2.91",
    "2.94", "2.98", "3.01", "3.05", "3.09", "3.12", "3.16", "3.20", "3.24", "3.28",
    "3.32", "3.36", "3.40", "3.44", "3.48", "3.52", "3.57", "3.61", "3.65", "3.70",
    "3.74", "3.79", "3.83", "3.88", "3.92", "3.97", "4.02", "4.07", "4.12", "4.17",
    "4.22", "4.27", "4.32", "4.37", "4.42", "4.48", "4.53", "4.59", "4.64", "4.70",
    "4.75", "4.81", "4.87", "4.93", "4.99", "5.05", "5.11", "5.17", "5.23", "5.30",
    "5.36", "5.42", "5.49", "5.56", "5.62", "5.69", "5.76", "5.83", "5.90", "5.97",
    "6.04", "6.12", "6.19", "6.26", "6.34", "6.42", "6.49", "6.57", "6.65", "6.73",
    "6.81", "6.90", "6.98", "7.06", "7.15", "7.23", "7.32", "7.41", "7.50", "7.59",
    "7.68", "7.77", "7.87", "7.96", "8.06", "8.16", "8.25", "8.35", "8.45", "8.56",
    "8.66", "8.76", "8.87", "8.98", "9.09", "9.20", "9.31", "9.42", "9.53", "9.65",
    "9.76", "9.88",
)


def test_e192_e96_e48_contra_la_fuente():
    fuente = tuple(F(v) * 10 for v in E192_FUENTE)
    assert len(fuente) == 192 and len(set(fuente)) == 192
    assert S.SERIES_E["E192"] == fuente
    assert S.SERIES_E["E96"] == fuente[::2]
    assert S.SERIES_E["E48"] == fuente[::4]
    # la única excepción a la fórmula está en E192 y no en E96/E48 (i = 185, impar)
    assert S.SERIES_E["E192"][185] == F(92) and F(919, 10) not in S.SERIES_E["E192"]


def test_formula_de_tres_cifras_contra_mpmath():
    """Redondeo independiente: 10^(i/n) a 60 cifras por mpmath; solo E192[185] difiere."""
    distintos = []
    with mp.workdps(60):
        for n in (48, 96, 192):
            for i in range(n):
                r = int(mp.nint(100 * mp.power(10, mp.mpf(i) / n)))
                if F(r, 10) != S.SERIES_E[f"E{n}"][i]:
                    distintos.append((n, i, r))
    assert distintos == [(192, 185, 919)]


@pytest.mark.parametrize("serie", ["E48", "E96", "E192"])
def test_diferencial_con_filtros(serie):
    from academic_core.domain.circuits.circuits.filtros import valores_serie
    assert tuple(F(v) * 10 for v in valores_serie(serie)) == S.SERIES_E[serie]


def test_e192_alrededor_de_la_excepcion():
    # 9,19 no existe: entre 9,09 y 9,20 la frontera en cociente es √(9,09·9,20)
    assert S.valor_e(F(9195, 1000), "E192") == F(92, 10)
    assert S.valor_e(F(919, 100), "E192") == F(92, 10)
    assert S.valor_e(F(9144, 1000), "E192") == F(909, 100)    # 9,144² = 83,613 < 9,09·9,20 = 83,628
    assert S.valor_e(F(9145, 1000), "E192") == F(92, 10)      # 9,145² = 83,631 > 83,628
