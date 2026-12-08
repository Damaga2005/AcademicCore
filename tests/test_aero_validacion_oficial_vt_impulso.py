# SPDX-License-Identifier: MIT
"""AE impulso tangencial: ejemplos resueltos del curso Virginia Tech AOE 4134, cap. 6 (regla 11).

**Fuente.** Virginia Tech AOE 4134 *Astromechanics*, apuntes «6. Changing Orbits», pp. 3-5. Descargados el
2026-12-08 de <https://archive.aoe.vt.edu/lutze/AOE4134/6ChangingOrbits.pdf>.

**Enunciados** (unidades canónicas, μ = 1 DU³/TU²):
- **ej1:** órbita circular de r = 1 DU; se añade tangencialmente el 20 % de la velocidad circular. Se piden a, e,
  ra y rp.
- **ej2+ y ej2−:** elipse con a = 1 DU y e = 0.1; se añade (o se quita) ΔV = 0.1 DU/TU en el periapsis.

**Motor.** ``problems.impulso_tangencial``. Tolerancia: una unidad del último dígito impreso.

**Discrepancias** (``xfail`` estricto). Son defectos demostrables de la fuente:
- **ej1 a:** la fuente imprime «a = 1.7557 DU», pero su propio Δa = 0.7857 DU sobre r = 1 implica a = 1.7857
  (el motor da 1.785714). Es una errata.
- **ej2+ a y ra:** la fuente arrastra su En redondeada, −0.3845. 1/(2·0.3845) = 1.30039, que es su 1.3004, y
  1.3004·1.3079 = 1.70079, que es su 1.7008. Con En sin redondear, −0.384446, sale a = 1.30057 y ra = 1.70115.
- **ej2+ h:** la fuente imprime h = 0.9·1.2055 = «1.08450», pero 0.9·1.2055 = 1.08495. Es una errata.
- **ej2− h:** la fuente imprime «0.8256 DU²/TU», que es el valor de a; h = 0.9·1.0055 = 0.905. Es una errata.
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


def ej1():
    return P.impulso_tangencial(mu="1 DU^3/TU^2", r="1 DU", percent_of_speed="20 %")


def ej2p():
    return P.impulso_tangencial(mu="1 DU^3/TU^2", a="1 DU", e="0.1", at="periapsis", delta_v="0.1 DU/TU")


def ej2m():
    return P.impulso_tangencial(mu="1 DU^3/TU^2", a="1 DU", e="0.1", at="periapsis", delta_v="-0.1 DU/TU")


ERRATA = pytest.mark.xfail(strict=True, reason="errata de la fuente (ver docstring)")
REDONDEO = pytest.mark.xfail(strict=True, reason="la fuente arrastra En redondeada −0.3845 (ver docstring)")

CASES = [
    ("ej1-Vc", ej1, lambda r: r.v_before, "1"),
    ("ej1-En", ej1, lambda r: r.energy, "-0.2800"),
    ("ej1-h", ej1, lambda r: r.h, "1.2"),
    pytest.param("ej1-a", ej1, lambda r: r.a, "1.7557", marks=ERRATA, id="ej1-a"),
    ("ej1-e", ej1, lambda r: r.e, "0.4400"),
    ("ej1-ra", ej1, lambda r: r.r_apoapsis, "2.5714"),
    ("ej1-rp", ej1, lambda r: r.r_periapsis, "1.0000"),
    ("ej2-Vp", ej2p, lambda r: r.v_before, "1.1055"),
    ("ej2+-V", ej2p, lambda r: r.v_after, "1.2055"),
    ("ej2+-En", ej2p, lambda r: r.energy, "-0.3845"),
    pytest.param("ej2+-a", ej2p, lambda r: r.a, "1.3004", marks=REDONDEO, id="ej2+-a"),
    pytest.param("ej2+-h", ej2p, lambda r: r.h, "1.08450", marks=ERRATA, id="ej2+-h"),
    ("ej2+-e", ej2p, lambda r: r.e, "0.3079"),
    pytest.param("ej2+-ra", ej2p, lambda r: r.r_apoapsis, "1.7008", marks=REDONDEO, id="ej2+-ra"),
    ("ej2+-rp", ej2p, lambda r: r.r_periapsis, "0.9000"),
    ("ej2--V", ej2m, lambda r: r.v_after, "1.0055"),
    ("ej2--En", ej2m, lambda r: r.energy, "-0.6056"),
    ("ej2--a", ej2m, lambda r: r.a, "0.8256"),
    pytest.param("ej2--h", ej2m, lambda r: r.h, "0.8256", marks=ERRATA, id="ej2--h"),
    ("ej2--e", ej2m, lambda r: r.e, "0.0900"),
    ("ej2--ra", ej2m, lambda r: r.r_apoapsis, "0.9000"),
    ("ej2--rp", ej2m, lambda r: r.r_periapsis, "0.7513"),
]


def _is_param(c):
    return hasattr(c, "marks")


def _tol(o):
    return D(1).scaleb(D(o).as_tuple().exponent)


@pytest.mark.parametrize("cid,solve,get,official", CASES, ids=[c.id if _is_param(c) else c[0] for c in CASES])
def test_vt_impulso(cid, solve, get, official):
    r = solve()
    assert r.verified and r.units.startswith("canónicas")
    assert (D(get(r)) - D(official)).copy_abs() <= _tol(official), (cid, get(r), official)


def test_diagnostico_redondeo():
    a = 1 / (2 * D("0.3845"))
    assert abs(a - D("1.3004")) <= D("0.0001")
    assert abs(D("1.3004") * D("1.3079") - D("1.7008")) <= D("0.0001")


def test_recuento():
    assert (len(CASES), sum(_is_param(c) for c in CASES)) == (22, 5)
