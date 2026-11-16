# SPDX-License-Identifier: MIT
"""CI-PW-19: red térmica de Cauer (escalera RC) en ``calc_red_termica(cauer=...)``.

Oráculo independiente (``mpmath``, 40 dígitos): el **espacio de estados** de la
escalera ``C·ẋ = −G·x + e₁P`` con su exponencial de matriz (``mp.expm``), sin
autovalores, sin Foster y sin las fracciones del módulo bajo prueba:

- escalón: ``x(tp) = G⁻¹(I − e^{At})·e₁P`` (convención ``A = −C⁻¹G``),
- régimen periódico: punto fijo ``x_p = (I − E_on·E_off)⁻¹·w`` resuelto como
  álgebra lineal, con ``E_on = e^{A·tp}``, ``E_off = e^{A·(T−tp)}``,
- continuo: ``x(∞) = G⁻¹e₁P`` y ``T_j = T_a + P·ΣRθ``.

Dominio probado: una célula (forma cerrada), 3 células con constantes de tiempo
muy separadas, escaleras generadas con semilla, límites ``tp → ∞`` y ``tp → 0``,
ciclo de trabajo bajo/alto y entradas inválidas. Fuera de alcance: potencia
aplicada en otro nudo, impedancia de transferencia a otros nudos y más de 12
células.
"""

from __future__ import annotations

import random

import mpmath as mp
import pytest

from academic_core.domain.circuits.circuits.calc_dispositivos import calc_red_termica
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.termica_cauer import (
    MAX_CELULAS,
    autovalores,
    cauer_a_foster,
    valida_cauer,
)

mp.mp.dps = 40
MP = mp.mpf
TOL = MP("1e-25")


def _estado(red):
    """``(A, G)`` de la escalera, escritas a mano a partir de la figura."""
    n = len(red)
    g = [1 / MP(str(r)) for r, _ in red]
    G = mp.zeros(n, n)
    for k in range(n):
        G[k, k] += g[k]                     # Rθk hacia el nudo k+1 o el ambiente
        if k > 0:
            G[k, k] += g[k - 1]
        if k < n - 1:
            G[k, k + 1] -= g[k]
            G[k + 1, k] -= g[k]
    A = mp.zeros(n, n)
    for k in range(n):
        for j in range(n):
            A[k, j] = -G[k, j] / MP(str(red[k][1]))
    return A, G


def _oraculo(red, p, ta, tp, periodo):
    n = len(red)
    A, _ = _estado(red)
    e1 = mp.zeros(n, 1)
    e1[0] = MP(str(p))
    b = mp.zeros(n, 1)
    for k in range(n):
        b[k] = e1[k] / MP(str(red[k][1]))
    ainv = mp.inverse(A)
    i = mp.eye(n)
    e_on = mp.expm(A * MP(str(tp)))
    sal = {"Zth_tp": (ainv * (e_on - i) * b)[0] / MP(str(p)),
           "Rth": sum(MP(str(r)) for r, _ in red)}
    if periodo is not None:
        e_off = mp.expm(A * (MP(str(periodo)) - MP(str(tp))))
        w = ainv * (e_on - i) * b
        xp = mp.inverse(i - e_on * e_off) * w
        # xp es el estado al final del pulso (el pico en la unión)
        sal["Tj_pico"] = MP(str(ta)) + xp[0]
    return sal


def _cerca(a, b, tol=TOL):
    return abs(MP(str(a)) - MP(str(b))) <= tol * max(abs(MP(str(a))), abs(MP(str(b))), MP(1))


RED3 = [(0.4, 0.002), (0.9, 0.05), (1.5, 1.2)]


# -- una célula: forma cerrada ------------------------------------------------------------------


def test_una_celula_es_un_rc_con_su_forma_cerrada():
    r = calc_red_termica("10 W", "25", cauer=[(2.0, 0.5)], tp="0.7 s")
    assert r.sello.veredicto == "verificado"
    (ri, ti), = r.valor["foster_equivalente"]
    assert _cerca(ri, 2) and _cerca(ti, 1)                       # τ = R·C = 1 s
    assert _cerca(r.valor["Zth_tp"], 2 * (1 - mp.exp(-MP("0.7"))))


# -- contra el espacio de estados ----------------------------------------------------------------


@pytest.mark.parametrize("tp,periodo", [("0.01 s", "0.1 s"), ("0.5 s", "2 s"), ("3 s", "4 s"),
                                        ("0.001 s", "10 s")])
def test_tres_celulas_contra_expm(tp, periodo):
    r = calc_red_termica("10 W", "25", cauer=RED3, tp=tp, periodo=periodo)
    assert r.sello.veredicto == "verificado"
    o = _oraculo(RED3, 10, 25, tp.split()[0], periodo.split()[0])
    assert _cerca(r.valor["Zth_tp"], o["Zth_tp"])
    assert _cerca(r.valor["Tj_pico"], o["Tj_pico"])
    assert _cerca(r.valor["Rth_total_cauer"], o["Rth"])
    assert _cerca(r.valor["Tj_regimen"], 25 + 10 * o["Rth"])


def _escalera(semilla):
    rnd = random.Random(semilla)
    n = rnd.randint(2, 6)
    # constantes de tiempo repartidas en varias décadas, como en un encapsulado real
    return [(round(rnd.uniform(0.05, 3.0), 3), round(10 ** rnd.uniform(-4, 1), 6)) for _ in range(n)]


@pytest.mark.parametrize("semilla", range(25))
def test_escaleras_generadas_contra_expm(semilla):
    red = _escalera(semilla)
    rnd = random.Random(1000 + semilla)
    tp = round(rnd.uniform(0.001, 2.0), 4)
    periodo = round(tp * rnd.uniform(1.5, 12), 4)
    r = calc_red_termica("7 W", "40", cauer=red, tp=f"{tp} s", periodo=f"{periodo} s")
    assert r.sello.veredicto == "verificado", red
    o = _oraculo(red, 7, 40, tp, periodo)
    assert _cerca(r.valor["Zth_tp"], o["Zth_tp"]), red
    assert _cerca(r.valor["Tj_pico"], o["Tj_pico"]), red


# -- límites ------------------------------------------------------------------------------------


def test_pulso_muy_largo_llega_al_regimen():
    r = calc_red_termica("10 W", "25", cauer=RED3, tp="1000 s")
    assert _cerca(r.valor["Zth_tp"], MP("2.8"), MP("1e-20"))


def test_pulso_muy_corto_solo_carga_la_primera_capacidad():
    # para tp → 0, Zθ(tp) ≈ tp/Cθ1 (los demás nudos aún no ven calor)
    tp = MP("1e-9")
    r = calc_red_termica("1 W", "0", cauer=RED3, tp="1e-9 s")
    assert abs(MP(str(r.valor["Zth_tp"])) / (tp / MP("0.002")) - 1) < MP("1e-3")


def test_suma_de_foster_es_la_resistencia_total_y_tau_positivas():
    f, c = cauer_a_foster(RED3)
    assert abs(sum(MP(str(r)) for r, _ in f) - MP("2.8")) < MP("1e-40")
    assert all(t > 0 and r > 0 for r, t in f)
    assert [t for _, t in f] == sorted((t for _, t in f), reverse=True)
    assert MP(str(c["desviacion_z"])) < MP("1e-40") and MP(str(c["residuo_autovector"])) < MP("1e-30")


def test_autovalores_son_reales_positivos_y_estan_separados():
    lams = autovalores(valida_cauer([(0.4, 0.002), (0.9, 0.05), (1.5, 1.2)]))
    assert all(a > 0 for a in lams) and all(b > a for a, b in zip(lams, lams[1:]))
    # contra mpmath: eigenvalores de C⁻¹G
    A, _ = _estado(RED3)
    esp = sorted(-x for x in mp.eig(A, left=False, right=False))
    for a, b in zip(lams, esp):
        assert _cerca(a, b, MP("1e-30"))


# -- entradas inválidas y compatibilidad --------------------------------------------------------


@pytest.mark.parametrize("red", [[], [(0, 1)], [(1, 0)], [(-1, 1)], [(1, -2)], [(1,)], [(1, 2, 3)]])
def test_cauer_invalido(red):
    with pytest.raises(EntradaInvalida):
        calc_red_termica("1 W", "25", cauer=red, tp="1 s")


def test_mas_de_doce_celulas_se_rechaza():
    with pytest.raises(EntradaInvalida):
        calc_red_termica("1 W", "25", cauer=[(1, 1)] * (MAX_CELULAS + 1), tp="1 s")
    calc_red_termica("1 W", "25", cauer=[(1, 1)] * MAX_CELULAS, tp="1 s")      # el máximo sí


def test_cauer_sin_tp_o_con_foster_a_la_vez_se_rechaza():
    with pytest.raises(EntradaInvalida):
        calc_red_termica("1 W", "25", cauer=RED3)
    with pytest.raises(EntradaInvalida):
        calc_red_termica("1 W", "25", cauer=RED3, foster=[(1, 1)], tp="1 s")


def test_foster_y_etapas_siguen_igual():
    r = calc_red_termica("10 W", "25", etapas=[("jc", 1.0), ("ca", 2.0)], foster=[(1.0, 0.1), (2.0, 1.0)],
                         tp="0.3 s", periodo="1 s")
    assert r.sello.veredicto == "verificado" and "foster_equivalente" not in r.valor
    assert _cerca(r.valor["Tj"], 55)
