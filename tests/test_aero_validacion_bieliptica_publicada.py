# SPDX-License-Identifier: MIT
"""AE maniobras: transferencia bielíptica contra un ejemplo resuelto publicado.

Fuente: Wikipedia, «Bi-elliptic transfer», sección *Example* (revisión oldid=1233203053,
7 jul 2024, consultada el 2026-12-06): de una órbita circular de 6 700 km a otra de
93 800 km, con Hohmann y con bielípticas de apocentro 268 000 km, 507 688 km y
11 770 000 km.

Clasificación: **PARCIAL y no oficial**.

* No es una solución oficial (examen, libro de texto o clave de respuestas), así que no
  cuenta para la regla 11 como problema oficial resuelto.
* El ejemplo no imprime μ. El test usa μ = 3,986004418E14 m³/s², el valor IERS/WGS-84
  de la Tierra, elegido por el test y no por la fuente. Con 3,986005E14 la tercera cifra
  decimal de 608,825 cambia (608,826), así que la coincidencia depende de esa elección.

Por eso estos casos se comparan, pero no se cuentan como resueltos por el motor.
Tolerancia: una unidad del último dígito impreso. Los tiempos se comparan en la unidad y
el redondeo impresos (15 h 34 min; 17 días; 4,5 años).
"""

from __future__ import annotations

import decimal
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.orbital import problems as P

MU_CHOSEN = "3.986004418E14 m^3/s^2"  # no impreso en la fuente (ver docstring)
_ORB = dict(mu=MU_CHOSEN, r1="6700 km", r2="93800 km")


@pytest.fixture(autouse=True)
def _fifty_digits():
    with decimal.localcontext() as ctx:
        ctx.prec = 50
        yield


def hohmann():
    return P.hohmann_alrededor(**_ORB)


def bi(rb):
    return lambda: P.transferencia_bieliptica(rb=rb, **_ORB)


PARTIAL = [
    ("H-dv1", hohmann, "dv1_m_s", "2825.02"),
    ("H-dv2", hohmann, "dv2_m_s", "1308.70"),
    ("H-dvT", hohmann, "dv_total_m_s", "4133.72"),
    ("B268-dv1", bi("268000 km"), "dv1_m_s", "3061.04"),
    ("B268-dv2", bi("268000 km"), "dv2_m_s", "608.825"),
    ("B268-dv3", bi("268000 km"), "dv3_m_s", "447.662"),
    ("B268-dvT", bi("268000 km"), "dv_total_m_s", "4117.53"),
    ("B507-dv1", bi("507688 km"), "dv1_m_s", "3123.62"),
    ("B507-dv2", bi("507688 km"), "dv2_m_s", "351.836"),
    ("B507-dv3", bi("507688 km"), "dv3_m_s", "616.926"),
    ("B507-dvT", bi("507688 km"), "dv_total_m_s", "4092.38"),
    ("B1177-dv1", bi("11770000 km"), "dv1_m_s", "3191.79"),
    ("B1177-dv2", bi("11770000 km"), "dv2_m_s", "16.9336"),
    ("B1177-dv3", bi("11770000 km"), "dv3_m_s", "842.322"),
    ("B1177-dvT", bi("11770000 km"), "dv_total_m_s", "4051.04"),
]


def _tol(official: str) -> D:
    return D(1).scaleb(-len(official.split(".")[1]) if "." in official else 0)


@pytest.mark.parametrize("cid,problem,attr,official", PARTIAL, ids=[c[0] for c in PARTIAL])
def test_published_bielliptic_partial(cid, problem, attr, official):
    res = problem()
    assert res.verified
    engine = getattr(res, attr)
    assert (D(engine) - D(official)).copy_abs() <= _tol(official), (cid, engine, official)


def test_published_transfer_times_in_printed_rounding():
    h = hohmann()
    minutes = h.transfer_time_s / 60
    assert minutes.quantize(D(1)) == 15 * 60 + 34          # «15 hours and 34 minutes»
    days = bi("507688 km")().transfer_time_s / 86400
    assert days.quantize(D(1)) == 17                       # «17 days»
    years = bi("11770000 km")().transfer_time_s / (D("365.25") * 86400)
    assert years.quantize(D("0.1")) == D("4.5")            # «4.5 years» (año juliano)


def test_catalogue_counts():
    assert len(PARTIAL) == 15
