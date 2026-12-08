# SPDX-License-Identifier: MIT
"""AE maniobras: ejemplos resueltos del material de UCSD Physics 141 «Maneuvering in Space» (regla 11).

**Fuente.** UC San Diego, Physics 141 (Winter 2019), lectura «Maneuvering in Space», sección 4.1.5,
Examples 4.1.5-1, 4.1.5-2 y 4.1.5-3, con «Analytical Solution» impresa. Descargada el 2026-12-08 de
<https://courses.physics.ucsd.edu/2019/Winter/physics141/Assignments/Hohmann2.pdf>.

El texto cita «Example 6-1» y «Chapter 14». Parece una adaptación del capítulo 6 de un libro de texto (creo que
*Understanding Space*, de Sellers), pero no puedo confirmarlo. Se cita como material del curso.

Datos de la fuente: μ = 3.986×10⁵ km³/s². En el ejemplo 2, R⊕ = 6378 km, que la solución usa (6378 + 250 km).

**Ejemplos y motor:**
- **ex1:** Hohmann LEO (6570 km) → GEO (42 160 km): energías, velocidades, ΔV y TOF. ``problems.hohmann_alrededor``.
- **ex2:** cambio de plano simple a 250 km de 28° a 57° (AM-04). ``problems.cambio_de_plano``; la energía de la
  órbita por ``problems.orbita_circular``.
- **ex3:** cita coplanaria LEO → GEO con fase inicial de 180°: TOF, ω, ángulo de adelanto, fase final y espera.
  ``problems.fechas_hohmann`` (θ1 = 0, θ2 = 180°).

**Excluido:** las presentaciones «315 min 25 s» y «5 hrs 15 min» del TOF. Repiten 18 925 s en otro formato y el
motor no da descomposiciones h/min/s.

**Discrepancias** (``xfail`` estricto):
- **ex3, espera = 1225.9 s y 20.4 min:** la fuente usa ω redondeadas (0.0012 y 0.000073 rad/s) y fase 1.76.
  (1.76 − π)/(0.000073 − 0.0012) = 1225.9. El motor da 1240.51 s = 20.675 min. Se reproduce en
  ``test_diagnosticos``.
"""

from __future__ import annotations

import decimal
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.math.trig import decimal_pi
from academic_core.domain.circuits.orbital import problems as P


@pytest.fixture(autouse=True)
def _fifty():
    with decimal.localcontext() as c:
        c.prec = 50
        yield


MU = "3.986E5 km^3/s^2"


def ex1():
    return P.hohmann_alrededor(mu=MU, r1="6570 km", r2="42160 km")


def ex2():
    return P.cambio_de_plano(mu=MU, inclination_1="28 deg", inclination_2="57 deg", altitude="250 km",
                             body_radius="6378 km")


def ex2_orbita():
    return P.orbita_circular(mu=MU, altitude="250 km", body_radius="6378 km")


def ex3():
    return P.fechas_hohmann(mu_sun=MU, distance_1="6570 km", distance_2="42160 km", theta_1="0 deg",
                            theta_2="180 deg")


RED = pytest.mark.xfail(strict=True, reason="la fuente usa ω redondeadas (0.0012, 0.000073 rad/s)")

CASES = [
    ("ex1-a", ex1, lambda x: x.a_km, "24365"),
    ("ex1-eps-t", ex1, lambda x: x.transfer_energy_km2_s2, "-8.1798"),
    ("ex1-eps-1", ex1, lambda x: x.energy_1_km2_s2, "-30.33"),
    ("ex1-V1", ex1, lambda x: x.v_circ_1_km_s, "7.789"),
    ("ex1-Vt1", ex1, lambda x: x.v_transfer_1_km_s, "10.246"),
    ("ex1-dV1", ex1, lambda x: x.dv1_km_s, "2.457"),
    ("ex1-Vt2", ex1, lambda x: x.v_transfer_2_km_s, "1.597"),
    ("ex1-eps-2", ex1, lambda x: x.energy_2_km2_s2, "-4.727"),
    ("ex1-V2", ex1, lambda x: x.v_circ_2_km_s, "3.075"),
    ("ex1-dV2", ex1, lambda x: x.dv2_km_s, "1.478"),
    ("ex1-dVtot", ex1, lambda x: x.dv_total_km_s, "3.935"),
    ("ex1-TOF", ex1, lambda x: x.transfer_time_s, "18925"),
    ("ex2-eps", ex2_orbita, lambda x: x.energy_km2_s2, "-30.069"),
    ("ex2-V", ex2, lambda x: x.v_km_s, "7.755"),
    ("ex2-V-orbita", ex2_orbita, lambda x: x.v_km_s, "7.755"),
    ("ex2-theta", ex2, lambda x: x.delta_i_deg, "29"),
    ("ex2-dV", ex2, lambda x: x.dv_km_s, "3.88"),
    ("ex3-TOF", ex3, lambda x: x.transfer_time_s, "18925"),
    ("ex3-w-int", ex3, lambda x: x.n1_rad_s, "0.0012"),
    ("ex3-w-tgt", ex3, lambda x: x.n2_rad_s, "0.000073"),
    ("ex3-lead", ex3, lambda x: x.lead_angle_rad, "1.38"),
    ("ex3-phi-final", ex3, lambda x: x.phase_at_departure_rad, "1.76"),
    pytest.param("ex3-espera-s", ex3, lambda x: x.departure_s, "1225.9", marks=RED, id="ex3-espera-s"),
    pytest.param("ex3-espera-min", ex3, lambda x: x.departure_min, "20.4", marks=RED, id="ex3-espera-min"),
]
EXCLUDED = ["ex1/ex3 «315 min 25 s» y «5 hrs 15 min»: formato del mismo TOF de 18 925 s"]


def _is_param(c):
    return hasattr(c, "marks")


def _tol(o):
    return D(1).scaleb(D(o).as_tuple().exponent)


@pytest.mark.parametrize("cid,f,get,official", CASES, ids=[c.id if _is_param(c) else c[0] for c in CASES])
def test_ucsd_maniobras(cid, f, get, official):
    x = f()
    assert x.verified
    assert (D(get(x)) - D(official)).copy_abs() <= _tol(official), (cid, get(x), official)


def test_diagnosticos():
    pi = decimal_pi()
    w = (D("1.76") - pi) / (D("0.000073") - D("0.0012"))
    assert abs(w - D("1225.9")) < D("0.05")
    assert abs(w / 60 - D("20.4")) < D("0.05")


def test_discrepancias_acotadas():
    x = ex3()
    assert (x.departure_s - D("1225.9")).copy_abs() < D(20)      # 1.2 %: ω redondeadas a 1-2 cifras


def test_recuento():
    assert (len(CASES), sum(_is_param(c) for c in CASES), len(EXCLUDED)) == (24, 2, 1)
