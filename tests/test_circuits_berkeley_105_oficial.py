# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""BERKELEY_105 (UC Berkeley EE 105) contra soluciones oficiales (regla 11), 2026-12-10.

Hasta esta fecha el catálogo daba BERKELEY-105-06 como «coincide» sin ninguna prueba con su id.

- BERKELEY-105-06: `H4.pdf`, pág. 1, problema 2, fila g) (β = 50); solución
  `H4_Q2_solution.pdf`, pág. 2. Se pide `(Io2/Io − 1)·100`: es la salida `cambio_relativo` de
  `calc_espejo`. Oficial −4 % (entero). Tolerancia relativa del 5 %: el enunciado pide «5 % de
  exactitud». El motor da −3,846 %, un 3,8 % menos que el −4 % redondeado.
- BERKELEY-105-09: `FINAL.pdf`, pág. 4, problema 3; solución `FINAL_solution.pdf`, pág. 3. Con
  `gm = 31,4 mS` y `Vt = 25 mV`, hallar `IC` (`β → ∞`). Ahora la calculadora inversa
  `calc_bjt_desde_gm` hace la cuenta; antes el test daba la `IC` oficial a la directa (parcial).
  Tolerancia relativa del 1 % (3 cifras: 785 µA, 31,8 Ω). Aviso: según el catálogo `gm` es dato
  del enunciado, pero en la solución sale de un apartado anterior (`Rin = 1/gm`). Lo que se valida
  es el paso gm → IC.
"""

from __future__ import annotations

import pytest

from academic_core.domain.circuits.circuits import calc_analogico as A
from academic_core.domain.circuits.circuits import etapas as E

B06 = lambda: A.calc_espejo("1 mA", beta="50", va="1e12 V")  # noqa: E731
B09 = lambda: E.calc_bjt_desde_gm("31.4 mS", vt="25 mV")      # noqa: E731

CATALOGO = [
    ("BERKELEY-105-06", "Io2: cambio relativo", B06, "cambio_relativo", -0.04, 0.05),
    ("BERKELEY-105-09", "IC", B09, "IC", 785e-6, 0.01),
    ("BERKELEY-105-09", "Rin = re", B09, "re", 31.8, 0.01),
]


@pytest.mark.parametrize("ident, apartado, llamada, magnitud, oficial, tol", CATALOGO,
                         ids=[f"{c[0]}-{c[1]}" for c in CATALOGO])
def test_oficial(ident, apartado, llamada, magnitud, oficial, tol):
    r = llamada()
    assert r.sello.veredicto == "verificado"
    assert float(r.valor[magnitud]) == pytest.approx(oficial, rel=tol)


def test_recuento():
    assert {c[0] for c in CATALOGO} == {"BERKELEY-105-06", "BERKELEY-105-09"}
