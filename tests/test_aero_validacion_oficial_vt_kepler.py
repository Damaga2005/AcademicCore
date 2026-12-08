# SPDX-License-Identifier: MIT
"""AE estado tras Δν (funciones f y g): ejemplos resueltos de Virginia Tech AOE 4134, cap. 10 (regla 11).

**Fuente.** Virginia Tech AOE 4134 *Astromechanics* (Lutze), apuntes «10. Kepler's Problem», pp. 9-11 (dos
«Example»: forma de anomalía verdadera y forma de anomalía hiperbólica). Descargados el 2026-12-08 de
<https://archive.aoe.vt.edu/lutze/AOE4134/10KeplersProblem.pdf>.

**Enunciado** (μ = 1 DU³/TU²): r0 = 1 î + 1 ĵ DU; V0 = 2 k̂ DU/TU; Δν = 60°. Se piden r y V.

**Motor.** ``problems.estado_tras_delta_nu`` (``state_vector.state_after_true_anomaly_change``). Tolerancia: una
unidad del último dígito impreso.

**Excluidos** (pasos intermedios, no pedidos):
- cosh F = 1.5494;
- la energía «As before!» recalculada con valores redondeados;
- 1/(2a).

**Discrepancias** (``xfail`` estricto):
- **|r| = 2.4034 DU:** la propia fuente da r = 2.4035 en el paso 10. Con sus f = 0.8498 y g = 1.0407 redondeados,
  |r| = √(2·0.8498² + 2.0814²) = 2.40345, que la fuente trunca. El motor da 2.403538.
- **TOF = 1.0826 TU:** errata. La línea siguiente usa 1.0836, que es lo que da su propia expresión
  √(0.3867³)(4.6568 sinh 1.0054 − 1.0054). El motor da 1.083595.

**Nota:** e = 4.6568 trunca 4.656854. Cae dentro de la tolerancia de una unidad.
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
    return P.estado_tras_delta_nu(mu="1 DU^3/TU^2", r=["1 DU", "1 DU", "0 DU"],
                                  v=["0 DU/TU", "0 DU/TU", "2 DU/TU"], delta_true_anomaly="60 deg")


TRUNCA = pytest.mark.xfail(strict=True, reason="la fuente trunca |r| desde f y g redondeados")
ERRATA = pytest.mark.xfail(strict=True, reason="errata de la fuente: 1.0826 por 1.0836")

CASES = [
    # ejemplo 1: forma de anomalía verdadera
    ("hx", lambda x: x.h_vec[0], "2", None),
    ("hy", lambda x: x.h_vec[1], "-2", None),
    ("hz", lambda x: x.h_vec[2], "0", None),
    ("En", lambda x: x.energy, "1.2929", None),
    ("a", lambda x: x.a, "-0.3867", None),
    ("e", lambda x: x.e, "4.6568", None),
    ("phi0", lambda x: x.flight_path_0_rad, "0", None),
    ("nu0", lambda x: x.nu0_deg, "0", None),
    ("nu", lambda x: x.nu_deg, "60", None),
    ("r", lambda x: x.r, "2.4035", None),
    ("f", lambda x: x.f, "0.8498", None),
    ("g", lambda x: x.g, "1.0407", None),
    ("rx", lambda x: x.r_vec[0], "0.8498", None),
    ("ry", lambda x: x.r_vec[1], "0.8498", None),
    ("rz", lambda x: x.r_vec[2], "2.081", None),
    pytest.param("|r|", lambda x: x.r, "2.4034", None, marks=TRUNCA, id="|r|"),
    ("fdot", lambda x: x.fdot, "-0.2165", None),
    ("gdot", lambda x: x.gdot, "0.9116", None),
    ("vx", lambda x: x.v_vec[0], "-0.2165", None),
    ("vy", lambda x: x.v_vec[1], "-0.2165", None),
    ("vz", lambda x: x.v_vec[2], "1.8232", None),
    ("|V|", lambda x: x.v, "1.8487", None),
    # ejemplo 2: forma de anomalía hiperbólica (mismo enunciado)
    ("F", lambda x: x.anomaly_rad, "1.0054", None),
    ("F0", lambda x: x.anomaly_0_rad, "0", None),
    pytest.param("TOF", lambda x: x.dt, "1.0826", None, marks=ERRATA, id="TOF"),
]


def _is_param(c):
    return hasattr(c, "marks")


def _tol(o):
    return D(1).scaleb(D(o).as_tuple().exponent)


@pytest.mark.parametrize("cid,get,official,note", CASES, ids=[c.id if _is_param(c) else c[0] for c in CASES])
def test_vt_kepler(cid, get, official, note):
    x = ej()
    assert x.verified
    assert (D(get(x)) - D(official)).copy_abs() <= _tol(official), (cid, get(x), official)


def test_vt_h_exacto():
    """|h| = 2√2 DU²/TU (respuesta simbólica de la fuente; se evalúa la expresión oficial, sin redondeo)."""
    assert (ej().h - 2 * D(2).sqrt()).copy_abs() <= D("1E-45")


def test_diagnosticos():
    # |r| desde f, g redondeados por la fuente
    r = (2 * D("0.8498") ** 2 + (2 * D("1.0407")) ** 2).sqrt()
    assert D("2.4034") < r < D("2.4035")
    # TOF con su propia expresión
    import math
    tof = math.sqrt(0.3867 ** 3) * (4.6568 * math.sinh(1.0054) - 1.0054)
    assert abs(tof - 1.0836) < 1e-4


def test_recuento():
    assert (len(CASES), sum(_is_param(c) for c in CASES)) == (25, 2)
