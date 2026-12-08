# SPDX-License-Identifier: MIT
"""AE ángulos de observación desde el ángulo sidéreo local: ejemplo de Virginia Tech AOE 4134, cap. 12 (regla 11).

**Fuente.** Virginia Tech AOE 4134 *Astromechanics* (Lutze), apuntes «12. Satellite Look Angle», pp. 5-6
(«Example»). Descargados el 2026-12-08 de <https://archive.aoe.vt.edu/lutze/AOE4134/12SatelliteLookAngle.pdf>.

**Enunciado:** satélite geosíncrono en el plano ecuatorial y estación en Blacksburg (VA).
- En el instante de interés, la ascensión recta de Blacksburg es 90°.
- La latitud es 37° 12.8'.
- La posición inercial del satélite es r = (4.6669, 4.6669, 0) DU.
- La Tierra es esférica y la estación está en R = 1 DU (la fuente resta R = −k̂ en NED).

Se piden AZ y EL; la fuente da también ρ en ejes NED.

**Motor.** ``problems.angulos_observacion`` con ``local_sidereal`` y longitudes en DU (modo canónico). Tolerancia:
una unidad del último dígito impreso.

**Excluidos** (pasos intermedios, no pedidos):
- la latitud convertida, 37.2133°;
- la matriz NED y r en NED;
- tan AZ = 1.6535;
- sen EL = 0.4459.

**Discrepancia** (``xfail`` estricto):
- **ρ_x = −0.8225:** la fuente resta −2.8225 − 0 e imprime −0.8225. Es una errata: dos líneas más abajo usa
  ρ_x = −2.8225 en tan AZ, y también es lo que da |ρ| = 6.0932. El motor da −2.822469.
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
    return P.angulos_observacion(r=["4.6669 DU", "4.6669 DU", "0 DU"], latitude="37 deg 12.8 arcmin",
                                 height="0 DU", equatorial_radius="1 DU", local_sidereal="90 deg")


ERRATA = pytest.mark.xfail(strict=True, reason="errata de la fuente: −0.8225 por −2.8225")

CASES = [
    pytest.param("rho_N", lambda x: x.ned[0], "-0.8225", marks=ERRATA, id="rho_N"),
    ("rho_E", lambda x: x.ned[1], "-4.6669"),
    ("rho_D", lambda x: x.ned[2], "-2.7167"),
    ("rho", lambda x: x.range, "6.0932"),
    ("AZ", lambda x: x.azimuth_deg, "238.83"),
    ("EL", lambda x: x.elevation_deg, "26.48"),
]


def _is_param(c):
    return hasattr(c, "marks")


def _tol(o):
    return D(1).scaleb(D(o).as_tuple().exponent)


@pytest.mark.parametrize("cid,get,official", CASES, ids=[c.id if _is_param(c) else c[0] for c in CASES])
def test_vt_angulos(cid, get, official):
    x = ej()
    assert x.verified and x.units == "canónicas (DU)"
    assert (D(get(x)) - D(official)).copy_abs() <= _tol(official), (cid, get(x), official)


def test_diagnostico_errata():
    """Con el ρ_x que la fuente usa (−2.8225) sale su |ρ| = 6.0932; con −0.8225 no."""
    ok = (D("2.8225") ** 2 + D("4.6669") ** 2 + D("2.7167") ** 2).sqrt()
    bad = (D("0.8225") ** 2 + D("4.6669") ** 2 + D("2.7167") ** 2).sqrt()
    assert abs(ok - D("6.0932")) <= D("0.0001") and abs(bad - D("6.0932")) > D("0.1")


def test_recuento():
    assert (len(CASES), sum(_is_param(c) for c in CASES)) == (6, 1)
