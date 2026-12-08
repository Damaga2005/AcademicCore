# SPDX-License-Identifier: MIT
"""AE cohetes por etapas: problemas resueltos de la Universidad de Maryland, ENAE 483/788D, otoño 2024 (regla 11).

**Fuente.** University of Maryland, Space Systems Laboratory, ENAE 483/788D *Principles of Space Systems Design*
(D. L. Akin), «Lecture #02 (Rocket performance) problems» y «Lecture #03 (Systems analysis)», con soluciones:
<https://spacecraft.ssl.umd.edu/academics/483F24/483F24L02.performance/483F24L02_probs_solns.pdf> y
<https://spacecraft.ssl.umd.edu/academics/483F24/483F24L03.sysanal/483F24L03_probs_solns.pdf>, descargados el
2026-12-08 (texto extraído con ``pdftotext``).

**Casos:**
- **L02 (1)** Atlas V 501: masas vacías, de propulsante y velocidades de salida de las dos etapas y carga de
  8123 kg. ``cohete_multietapa(stages=[{dry, propellant, exhaust_velocity}], payload)`` (``exhaust_velocity`` nuevo;
  vistas nuevas δ, ε, ``gross_mass_kg``, ``payload_per_inert``, ``payload_per_propellant``).
- **L03 (1)** Δv = 4750 m/s por etapa, c = 3300/4500 m/s, δ = 0.05/0.08, carga 100 000 kg.
  ``dimensionar_etapas(delta_v=[…])`` (nuevo).
- **L03 (2)** el mismo con Δv total 9500 m/s repartido para minimizar m0. ``dimensionar_etapas(delta_v_total=…)``.

**Tolerancia.** Una unidad de la última cifra significativa impresa. En los enteros, los ceros finales son de
relleno: la solución redondea a 3-4 cifras («31,270» para el 31 269 que ella misma usa en (h); «336,400» para el
336 419 de (h)). En los decimales, los ceros finales cuentan (0.1000 → 0.0001).

**No soportado / excluido:**
- L02 (1f)-(1g) y L03 (3)-(5): excluidos, usan las regresiones empíricas ε(M) de las diapositivas del curso, que no
  son un modelo del motor.
- L02 (2): no soportado, etapas en paralelo con aceleradores que se sueltan a mitad de la combustión del núcleo.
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


atlas = lambda: P.cohete_multietapa(stages=[  # noqa: E731
    {"dry": "21050 kg", "propellant": "284100 kg", "exhaust_velocity": "3313 m/s"},
    {"dry": "2316 kg", "propellant": "20830 kg", "exhaust_velocity": "4418 m/s"}], payload="8123 kg")
SIZE = dict(exhaust_velocities=["3300 m/s", "4500 m/s"], inert_fractions=["0.05", "0.08"], payload="100000 kg")
l03_1 = lambda: P.dimensionar_etapas(**SIZE, delta_v=["4750 m/s", "4750 m/s"])  # noqa: E731
l03_2 = lambda: P.dimensionar_etapas(**SIZE, delta_v_total="9500 m/s")  # noqa: E731

CASES = [
    ("L02-1a-m0", atlas, lambda x: x.gross_mass_kg, "336400"),
    ("L02-1b-delta1", atlas, lambda x: x.results[0].inert_fraction, "0.06257"),
    ("L02-1c-delta2", atlas, lambda x: x.results[1].inert_fraction, "0.07407"),
    ("L02-1d-eps1", atlas, lambda x: x.results[0].stage_inert_fraction, "0.06898"),
    ("L02-1e-eps2", atlas, lambda x: x.results[1].stage_inert_fraction, "0.1000"),
    ("L02-1b-m02", atlas, lambda x: x.results[1].initial_mass_kg, "31270"),
    ("L02-1h-mf1", atlas, lambda x: x.results[0].final_mass_kg, "52319"),
    ("L02-1h-dv1", atlas, lambda x: x.results[0].delta_v_m_s, "6165"),
    ("L02-1i-mf2", atlas, lambda x: x.results[1].final_mass_kg, "10439"),
    ("L02-1i-dv2", atlas, lambda x: x.results[1].delta_v_m_s, "4847"),
    ("L02-1j-dv", atlas, lambda x: x.delta_v_total_m_s, "11012"),
    ("L02-1k", atlas, lambda x: x.payload_per_inert(1), "-0.1594"),
    ("L02-1l", atlas, lambda x: x.payload_per_propellant(1), "0.02936"),
    ("L03-1-r1", l03_1, lambda x: x.stages[0].mass_ratio, "0.2371"),
    ("L03-1-r2", l03_1, lambda x: x.stages[1].mass_ratio, "0.3480"),
    ("L03-1-lam2", l03_1, lambda x: x.stages[1].payload_fraction, "0.2680"),
    ("L03-1-m02", l03_1, lambda x: x.stages[1].initial_mass_kg, "373100"),
    ("L03-1-min2", l03_1, lambda x: x.stages[1].inert_mass_kg, "29850"),
    ("L03-1-mpr2", l03_1, lambda x: x.stages[1].propellant_mass_kg, "243300"),
    ("L03-1-lam1", l03_1, lambda x: x.stages[0].payload_fraction, "0.1871"),
    ("L03-1-m01", l03_1, lambda x: x.gross_mass_kg, "1995000"),
    ("L03-1-min1", l03_1, lambda x: x.stages[0].inert_mass_kg, "99730"),
    ("L03-1-mpr1", l03_1, lambda x: x.stages[0].propellant_mass_kg, "1522000"),
    ("L03-2-dv2", l03_2, lambda x: x.stages[1].delta_v_m_s, "6679"),
    ("L03-2-m02", l03_2, lambda x: x.stages[1].initial_mass_kg, "681700"),
    ("L03-2-min2", l03_2, lambda x: x.stages[1].inert_mass_kg, "54500"),
    ("L03-2-mpr2", l03_2, lambda x: x.stages[1].propellant_mass_kg, "527100"),
    ("L03-2-dv1", l03_2, lambda x: x.stages[0].delta_v_m_s, "2822"),
    ("L03-2-m01", l03_2, lambda x: x.gross_mass_kg, "1816000"),
    ("L03-2-min1", l03_2, lambda x: x.stages[0].inert_mass_kg, "90800"),
    ("L03-2-mpr1", l03_2, lambda x: x.stages[0].propellant_mass_kg, "1044000"),
]
EXCLUDED = ["L02 (1f)-(1g): regresión ε(M) del curso", "L03 (3)-(5): regresiones ε(M) del curso y sus derivados"]
UNSUPPORTED = ["L02 (2): etapas en paralelo (aceleradores GEM 63 con el núcleo)"]


def _tol(o):
    d = D(o)
    if "." not in o:
        d = d.normalize()   # ceros finales de un entero: relleno
    return D(1).scaleb(d.as_tuple().exponent)


@pytest.mark.parametrize("cid,f,get,official", CASES, ids=[c[0] for c in CASES])
def test_umd_enae483(cid, f, get, official):
    x = f()
    assert x.verified
    assert (D(get(x)) - D(official)).copy_abs() <= _tol(official), (cid, get(x), official)


def test_tolerancias_documentadas():
    assert (_tol("336400"), _tol("31270"), _tol("0.1000"), _tol("6165"), _tol("1995000")) == \
        (D(100), D(10), D("0.0001"), D(1), D(1000))


def test_la_fuente_usa_las_masas_exactas():
    # La misma solución imprime 336,419 y 31,269 en (h): el 336,400 y 31,270 de (a)-(b) son redondeos.
    x = atlas()
    assert x.gross_mass_kg == D(336419) and x.results[1].initial_mass_kg == D(31269)


def test_recuento():
    assert (len(CASES), len(EXCLUDED), len(UNSUPPORTED)) == (31, 2, 1)
