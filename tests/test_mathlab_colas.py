# SPDX-License-Identifier: MIT
"""Colas exactas: contra fórmulas de libro escritas aquí, contra las ecuaciones de equilibrio resueltas con floats y contra la simulación que ya había."""

import math

import pytest

from academic_core.application.math_detect import detect
from academic_core.application.math_solver import solve
from academic_core.domain.circuits.mathlab import eventos
from academic_core.errors import AcademicCoreError


def _rows(**e):
    out = {}
    for r in solve("cola_mm1", e).rows:
        out[r["label"]] = float(r["text"].split("≈")[-1].replace(",", ".")) if "/" not in r["text"].split("≈")[-1] else None
    return out


@pytest.mark.parametrize("lam, mu, c", [(1, 2, 1), (3, 5, 1), (3, 2, 2), (10, 4, 3), (7, 1, 9)])
def test_contra_erlang_c(lam, mu, c):
    a = lam / mu
    top = a**c / math.factorial(c) * c / (c - a)
    wait = top / (sum(a**k / math.factorial(k) for k in range(c)) + top)
    r = _rows(**{"lambda": lam, "mu": mu, "puestos": c})
    assert r["Probabilidad de esperar"] == pytest.approx(wait, rel=1e-5)
    assert r["Tiempo esperando (Wq)"] == pytest.approx(wait / (c * mu - lam), rel=1e-5)
    assert r["Clientes en el sistema (L)"] == pytest.approx(lam * (wait / (c * mu - lam) + 1 / mu), rel=1e-5)


@pytest.mark.parametrize("lam, mu, c, k", [(3, 2, 1, 4), (2, 2, 1, 3), (5, 2, 2, 6), (1, 3, 2, 2)])
def test_con_sitio_limitado_contra_los_pesos_de_cada_estado(lam, mu, c, k):
    p = [1.0]
    for n in range(1, k + 1):
        p.append(p[-1] * lam / (min(n, c) * mu))
    p = [v / sum(p) for v in p]
    r = _rows(**{"lambda": lam, "mu": mu, "puestos": c, "sitio": k, "suceso": "P(N>=2)"})
    L = sum(n * v for n, v in enumerate(p))
    assert r["Clientes en el sistema (L)"] == pytest.approx(L, rel=1e-5)
    assert r["Tiempo en el sistema (W)"] == pytest.approx(L / (lam * (1 - p[-1])), rel=1e-5)
    assert r["Se va sin entrar"] == pytest.approx(p[-1], rel=1e-5) and r["P(N≥2)" if "P(N≥2)" in r else "P(N>=2)"] == pytest.approx(sum(p[2:]), rel=1e-5)


def test_un_puesto_contra_la_simulacion():
    sim = eventos.cola_mm1(0.5, 1.0, 50000, 3)
    r = _rows(**{"lambda": "0.5", "mu": 1})
    assert abs(sim.simulado_L - r["Clientes en el sistema (L)"]) < 0.1 and abs(sim.simulado_W - r["Tiempo en el sistema (W)"]) < 0.2


@pytest.mark.parametrize("e, motivo", [({"lambda": 5, "mu": 5}, "UNSTABLE"), ({"lambda": 5, "mu": 2, "puestos": 2}, "UNSTABLE"), ({"lambda": -1, "mu": 5}, "BAD_INPUT"), ({"lambda": 1, "mu": 5, "puestos": 3, "sitio": 2}, "BAD_INPUT"), ({"lambda": 1, "mu": 5, "puestos": "1/2"}, "BAD_INPUT"), ({"lambda": 1, "mu": 2, "puestos": 2, "clientes": 100}, "UNSUPPORTED")])
def test_se_niega(e, motivo):
    with pytest.raises(AcademicCoreError, match=motivo):
        solve("cola_mm1", e)


@pytest.mark.parametrize("text, entry", {
    "cola M/M/1 con lambda=3 y mu=5, tiempo medio de espera": {"lambda": "3", "mu": "5"},
    "A una ventanilla llegan 10 clientes por hora y se tarda 4 minutos en atender a cada uno. ¿Cuánto se espera de media?": {"lambda": "10", "mu": "15"},
    "llegan 12 personas por hora a una tienda con 2 cajas y cada caja atiende 8 personas por hora, ¿cuántas hay en la cola?": {"lambda": "12", "mu": "8", "puestos": 2},
    "cola M/M/2 con lambda=3 y mu=2, probabilidad de que haya más de 3 clientes": {"lambda": "3", "mu": "2", "puestos": 2, "suceso": "P(N>3)"},
}.items())
def test_contada_con_palabras(text, entry):
    guess = detect(text)[0]
    assert (guess.op, guess.entry) == ("cola_mm1", entry)


def test_markov_con_reparto_inicial():
    P = [["0.9", "0.1"], ["0.5", "0.5"]]
    assert [str(v) for v in eventos.distribucion_tras(P, ["1/2", "1/2"], 1)] == ["7/10", "3/10"]
    assert eventos.distribucion_tras(P, [1, 0], 3) == eventos.distribucion_tras(P, 0, 3)
    for bad in (["1/2", "1/3"], [1], [2, -1]):
        with pytest.raises(AcademicCoreError, match="BAD_INPUT"):
            eventos.distribucion_tras(P, bad, 1)
