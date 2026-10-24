# SPDX-License-Identifier: MIT
"""CI-9 (ola 23): la escalera LC doblemente terminada (§10.11, contraste).

Oráculos independientes de la síntesis de Darlington del dominio:

- **Butterworth**: `g_k = 2·sin((2k−1)π/(2n))` con terminaciones iguales
  (normalización de −3 dB), escalados por `ε^(1/n)` a la convención del
  dominio (`Ap` exacto en `Ωp = 1`).
- **Chebyshev I**: las fórmulas cerradas de los prototipos de escalera
  (`β = ln coth(Ap/17,37)`, `γ = sinh(β/(2n))`, `a_k`, `b_k`,
  `g1 = 2a1/γ`, `g_k = 4a_{k−1}a_k/(b_{k−1}g_{k−1})`, carga 1 en orden impar
  y `coth²(β/4)` en par), evaluadas aquí en coma flotante.
- **MNA de alterna** del netlist `R`, `L`, `C` frente a `H(s)` con el
  factor `2·√(Rs/RL)` de las terminaciones, en las cuatro respuestas.
- Propiedades: simetría de las escaleras de orden impar con terminaciones
  iguales y resonancia de cada tanque en un cero del prototipo.
"""

from __future__ import annotations

import math
from decimal import Decimal

import pytest

from academic_core.domain.engineering.circuits.contrato import con_precision
from academic_core.domain.engineering.circuits.filtros import disena_filtro
from academic_core.domain.engineering.circuits.filtros_aprox import prototipo
from academic_core.domain.engineering.circuits.filtros_lc import (
    sintetiza_escalera,
)


def _fallos(filtro) -> dict:
    return {n: d for n, ok, d in filtro.verificacion if not ok}


def _g(escalera) -> list:
    return [float(v[0]) for _p, _t, v in escalera.ramas]


@pytest.mark.parametrize("n", [2, 3, 4, 5, 6, 7])
@pytest.mark.parametrize("ap", ["3.0102999566398119521373889472449302676818988146211", "0.5"])
def test_butterworth_g_de_libro(n, ap):
    with con_precision():
        escalera = sintetiza_escalera(prototipo("butterworth", n, Decimal(ap),
                                                Decimal(40), Decimal(2)))
    eps = math.sqrt(10 ** (float(ap) / 10) - 1)
    esperado = [2 * math.sin((2 * k - 1) * math.pi / (2 * n)) * eps ** (1 / n)
                for k in range(1, n + 1)]
    assert _g(escalera) == pytest.approx(esperado, rel=1e-12)
    assert float(escalera.carga) == pytest.approx(1.0, rel=1e-12)


def _chebyshev_g(n: int, ap: float) -> tuple:
    beta = math.log(1 / math.tanh(ap / 17.37))
    gamma = math.sinh(beta / (2 * n))
    a = [math.sin((2 * k - 1) * math.pi / (2 * n)) for k in range(1, n + 1)]
    b = [gamma ** 2 + math.sin(k * math.pi / n) ** 2 for k in range(1, n + 1)]
    g = [2 * a[0] / gamma]
    for k in range(2, n + 1):
        g.append(4 * a[k - 2] * a[k - 1] / (b[k - 2] * g[-1]))
    carga = 1.0 if n % 2 else 1 / math.tanh(beta / 4) ** 2
    return g, carga


@pytest.mark.parametrize("n", [3, 4, 5, 6, 7])
@pytest.mark.parametrize("ap", ["0.1", "0.5", "1"])
def test_chebyshev_g_de_las_formulas_cerradas(n, ap):
    with con_precision():
        escalera = sintetiza_escalera(prototipo("chebyshev1", n, Decimal(ap),
                                                Decimal(40), Decimal(2)))
    g, carga = _chebyshev_g(n, float(ap))
    # 17,37 ≈ 40/ln 10 está redondeado en la fórmula del libro: tolerancia 1e-4.
    assert _g(escalera) == pytest.approx(g, rel=1e-4)
    # En orden par el último elemento es una bobina en serie: el resto es una
    # impedancia, y la carga del libro (`coth²(β/4)`) es una conductancia.
    obtenida = float(escalera.carga)
    assert obtenida == pytest.approx(carga if n % 2 else 1 / carga, rel=1e-4)


@pytest.mark.parametrize("tipo,n", [("butterworth", 5), ("chebyshev1", 5),
                                    ("chebyshev1", 7), ("chebyshev2", 3),
                                    ("eliptico", 3)])
def test_escaleras_impares_simetricas(tipo, n):
    # Con ceros finitos, la extracción por orden fijo no tiene por qué dar la
    # realización simétrica (otra igual de válida): solo se exige con uno.
    with con_precision():
        escalera = sintetiza_escalera(prototipo(tipo, n, Decimal("0.5"),
                                                Decimal(40), Decimal(2)))
    valores = [tuple(float(x) for x in v) for _p, _t, v in escalera.ramas]
    for a, b in zip(valores, reversed(valores)):
        assert a == pytest.approx(b, rel=1e-20 ** 0.5)


def test_tanques_resuenan_en_los_ceros_del_prototipo():
    with con_precision():
        proto = prototipo("eliptico", 5, Decimal("0.5"), Decimal(40), Decimal(2))
        escalera = sintetiza_escalera(proto)
        ceros = sorted(z.im for z in proto.ceros if z.im > 0)
        tanques = sorted(1 / (v[0] * v[1]).sqrt() for _p, t, v in escalera.ramas
                         if t == "tanque")
    assert len(tanques) == len(ceros) == 2
    for a, b in zip(tanques, ceros):
        assert abs(a - b) <= Decimal("1e-30") * b


CASOS = [
    ("chebyshev1", dict(fp="1000", fs="2000")),
    ("chebyshev1", dict(fp="1000", fs="2000", n=4)),
    ("eliptico", dict(fp="1000", fs="2000", n=5)),
    ("bessel", dict(fp="1000", fs="2000", n=4)),
    ("eliptico", dict(fp="2000", fs="1000", respuesta="paso_alto", n=3)),
    ("butterworth", dict(fp="900", fp2="1100", fs="600", fs2="1650",
                         respuesta="paso_banda")),
    ("eliptico", dict(fp="900", fp2="1100", fs="600", fs2="1650",
                      respuesta="paso_banda", n=3)),
    ("chebyshev2", dict(fp="600", fs="900", fs2="1100", fp2="1650",
                        respuesta="rechazo_banda", n=3)),
]


@pytest.mark.parametrize("tipo,kw", CASOS)
def test_escalera_por_mna_reproduce_h(tipo, kw):
    filtro = disena_filtro(tipo, ap_db="1", as_db="40", lc=True, r0="50", **kw)
    detalle = {n: (ok, d) for n, ok, d in filtro.verificacion}
    clave = ("la escalera LC resuelta por MNA reproduce H(s) (con el factor "
             "2·√(Rs/RL) de las terminaciones)")
    assert detalle[clave][0], detalle[clave][1]
    assert detalle["la escalera LC tiene todos sus elementos positivos"][0]
    assert filtro.magnitudes["Escalera LC · Rs"] == Decimal(50)


def test_chebyshev_par_tiene_carga_distinta():
    filtro = disena_filtro("chebyshev1", "1000", "0.5", "2000", "40", n=4,
                           lc=True, r0="1000")
    _g4, carga = _chebyshev_g(4, 0.5)
    assert float(filtro.magnitudes["Escalera LC · RL"]) == pytest.approx(
        1000 / carga, rel=1e-4)


@pytest.mark.parametrize("tipo,kw", [
    ("eliptico", dict(n=4)),
    ("chebyshev2", dict(n=4)),
])
def test_orden_par_con_ceros_no_se_ofrece(tipo, kw):
    filtro = disena_filtro(tipo, "1000", "1", "2000", "40", lc=True, **kw)
    assert filtro.magnitudes["Escalera LC"] == "no se ofrece"
    assert not any("escalera" in n for n, _ok, _d in filtro.verificacion)


def test_paso_todo_no_tiene_escalera():
    filtro = disena_filtro("bessel", "1000", None, None, None, n=3,
                           respuesta="paso_todo", lc=True)
    assert filtro.magnitudes["Escalera LC"] == "no se ofrece"
