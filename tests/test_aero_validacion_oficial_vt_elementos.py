# SPDX-License-Identifier: MIT
"""AE elementos desde (r, v), caso especial ecuatorial: ejemplo resuelto de Virginia Tech AOE 4134 (regla 11).

**Fuente.** Virginia Tech AOE 4134 *Astromechanics* (Lutze), apuntes «9. Orbit in Space», pp. 17-19
(«Example»). Descargados el 2026-12-08 de <https://archive.aoe.vt.edu/lutze/AOE4134/9OrbitInSpace.pdf>.

**Enunciado** (unidades canónicas, μ = 1 DU³/TU²): r = −√(1/2) î + √(1/2) ĵ DU; V = 1/2 ĵ DU/TU.
Se piden los elementos. La fuente obtiene una órbita **ecuatorial retrógrada** (i = 180°, n = 0): Ω y ω
quedan sin definir y da la longitud del periapsis ϖ (ec. 46, ángulo de e desde X, cuadrante por e_y).

**Motor.** ``problems.elementos_orbitales``. Las componentes se transcriben tal como las escribe la fuente,
``sqrt(1/2)`` y ``1/2``. Tolerancia: una unidad del último dígito impreso.

**Excluidos** (no son resultados pedidos, sino pasos intermedios): 1/a = 1.75 y cos ϖ = 0.6000.
cos ν = −0.9899 también es intermedio, pero sirve para diagnosticar la discrepancia de ν.

**Discrepancia** (``xfail`` estricto):
- **ν:** la fuente imprime ν = 171.85°. El motor da 171.8699°. Con los vectores del enunciado,
  cos ν = (r·e)/(r e) = −0.875/0.883883 = −0.989949, y arccos da 171.870°. La fuente redondea antes a
  cos ν = −0.9899, y arccos(−0.9899) = 171.854°: ese es su 171.85. Su denominador impreso, «(1)(0.8939)», es
  otra errata, porque usa 0.8839.

**Nota:** la fuente imprime h_z = −0.3535 (trunca −0.353553). Cae dentro de la tolerancia de una unidad.
"""

from __future__ import annotations

import decimal
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.orbital import problems as P


@pytest.fixture(autouse=True)
def _fifty():
    with decimal.localcontext() as c:
        c.prec = 50
        yield


def ej():
    return P.elementos_orbitales(mu="1 DU^3/TU^2", r=["-sqrt(1/2) DU", "sqrt(1/2) DU", "0 DU"],
                                 v=["0 DU/TU", "1/2 DU/TU", "0 DU/TU"])


REDONDEO = pytest.mark.xfail(strict=True, reason="la fuente redondea cos ν = −0.9899 antes del arccos")

CASES = [
    ("r", lambda x: x.r, "1"),
    ("V", lambda x: x.v, "0.5"),
    ("En", lambda x: x.energy, "-0.875"),
    ("a", lambda x: x.a, "0.5714"),
    ("hz", lambda x: x.h_vec[2], "-0.3535"),
    ("h", lambda x: x.h, "0.3535"),
    ("ex", lambda x: x.e_vec[0], "0.5303"),
    ("ey", lambda x: x.e_vec[1], "-0.7071"),
    ("e", lambda x: x.e, "0.8839"),
    ("i", lambda x: x.inclination_deg, "180"),
    ("n", lambda x: x.n, "0"),
    ("varpi", lambda x: x.longitude_of_periapsis_deg, "306.87"),
    pytest.param("nu", lambda x: x.true_anomaly_deg, "171.85", marks=REDONDEO, id="nu"),
]


def _is_param(c):
    return hasattr(c, "marks")


def _tol(o):
    return D(1).scaleb(D(o).as_tuple().exponent)


@pytest.mark.parametrize("cid,get,official", CASES, ids=[c.id if _is_param(c) else c[0] for c in CASES])
def test_vt_elementos(cid, get, official):
    x = ej()
    assert x.verified
    assert (D(get(x)) - D(official)).copy_abs() <= _tol(official), (cid, get(x), official)


def test_vt_indefinidos():
    """La fuente declara Ω y ω «undefined» (n = 0). El motor los devuelve como None y no da otro valor."""
    x = ej()
    assert x.equatorial and not x.circular and x.retrograde
    assert x.raan_deg is None and x.arg_periapsis_deg is None and x.arg_latitude_deg is None
    assert x.true_longitude_deg is None


def test_diagnostico_redondeo_nu():
    from academic_core.domain.circuits.math import decimal_pi
    from academic_core.domain.circuits.orbital.transfers import acos
    deg = acos(D("-0.9899")) * 180 / decimal_pi()
    assert abs(deg - D("171.85")) <= D("0.01")


def test_recuento():
    assert (len(CASES), sum(_is_param(c) for c in CASES)) == (13, 1)
