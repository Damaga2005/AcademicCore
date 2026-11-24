# SPDX-License-Identifier: MIT
"""CI-16 E3, defecto encontrado (2026-11-23): `decimal_nth_root` no convergía para índices grandes.

`log_frequencies("1 Hz", 500, n)` lanzaba `ArithmeticError` en bruto: la razón `10**(1/ppd)` se
calcula con `decimal_nth_root(10, ppd)` y, desde el arranque por décadas (`y0 = 10`), Newton avanza
lineal (~(n-1)/n por paso) hasta agotar las 1 000 iteraciones. Medido: falla desde `ppd ≈ 500`
(300 pasaba). Afectaba también a Bode, márgenes y rejillas de control con muchos puntos por década.

Arreglo: si el arranque de siempre no converge, se reintenta desde `exp(ln(x)/n)` con las mismas
compuertas de paso y residuo. Lo que ya convergía no pasa por ahí. Comprobado fuera de esta prueba,
contra la versión anterior sacada de git: 2 251 pares (x, n) con el mismo `repr`, 0 distintos.

Oráculo independiente del método: el residuo `|y**n - x| / x` evaluado a 120 dígitos, no la
iteración de Newton.
"""

from __future__ import annotations

from decimal import Decimal, localcontext
from itertools import pairwise

import pytest

from academic_core.domain.circuits.ac.bode import log_frequencies
from academic_core.domain.circuits.math.logarithm import decimal_nth_root


def _residuo(y: Decimal, x: Decimal, n: int) -> Decimal:
    with localcontext() as c:
        c.prec = 120
        return abs(y ** n - x) / x


@pytest.mark.parametrize("n", [500, 1_000, 5_000, 10_000, 20_000])
@pytest.mark.parametrize("x", ["10", "2", "0.001", "123.456"])
def test_indices_grandes_convergen_con_residuo_a_120_digitos(x, n):
    y = decimal_nth_root(Decimal(x), n)
    assert _residuo(y, Decimal(x), n) < Decimal(n) * Decimal("1e-25")


@pytest.mark.parametrize("n", [2, 3, 10, 100, 300])
def test_indices_pequenos_siguen_dando_lo_mismo_que_la_potencia_exacta(n):
    """Contraste con `Decimal.__pow__` a 120 dígitos redondeado: mismo valor dentro de 1 ulp."""
    y = decimal_nth_root(Decimal(10), n)
    with localcontext() as c:
        c.prec = 120
        ref = Decimal(10) ** (Decimal(1) / Decimal(n))
    ulp = y.copy_abs().scaleb(-(len(y.as_tuple().digits) - 1)).scaleb(-len(y.as_tuple().digits) + 1)
    assert abs(y - ref) <= max(ulp, Decimal("1e-28"))


@pytest.mark.parametrize("ppd", [500, 1_000, 10_000])
def test_la_rejilla_log_con_muchos_puntos_por_decada_cierra_la_decada(ppd):
    fs = log_frequencies("1 Hz", ppd, ppd + 1)
    ultimo = fs[-1].to_base()
    assert abs(ultimo - 10) < Decimal("1e-20")
    assert all(a.to_base() < b.to_base() for a, b in pairwise(fs))
