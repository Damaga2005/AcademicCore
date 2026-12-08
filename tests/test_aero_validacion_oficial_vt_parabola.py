# SPDX-License-Identifier: MIT
"""AE parábola: ejemplos resueltos de un curso universitario (regla 11).

Fuente: Virginia Tech, Aerospace and Ocean Engineering, AOE 4134 *Astromechanics*, apuntes
del curso «8.0 Recovering the Time» (The Two Body Problem, continued), pp. 3-6, sección
«Time in a Parabolic Orbit»: el ejemplo de la transferencia parabólica Tierra–Marte y el
ejemplo de «The Kepler Problem (Parabolic Orbit)». Descargados el 2026-12-08 de
<https://archive.aoe.vt.edu/lutze/AOE4134/8IntroducingTime.pdf>. Es la solución impresa del
curso (no figura autor ni año en el PDF).

Datos del enunciado (unidades canónicas heliocéntricas, μ = 1 AU³/TU²):
- ejemplo 1: perihelio en la órbita de la Tierra, r_p = 1 AU; se llega a la órbita de Marte,
  r = 1.524 AU. El radio de Marte es el que adopta la solución impresa: no se deduce aquí;
- ejemplo 2: t − τ = 1.2025 TU con p = 2 AU, es decir, r_p = 1 AU. Se transcribe r_p porque
  el motor pide el perigeo; p = 2 r_p es la definición de la parábola, no un paso de la
  solución.

El motor hace las cuentas (``problems.tiempo_parabolico`` y ``problems.anomalia_tras_parabola``).
Tolerancia: una unidad del último dígito impreso. Los resultados de la fuente arrastran el
redondeo de sus pasos (cos ν2 = 0.312).

No soportado (cuenta aparte): los Δv de la transferencia (ΔV1, Vc2, ΔV2 y ΔV total en AU/TU y
en km/s) y la conversión de TU a días. Necesitan la velocidad circular y la ley de cosenos,
o el valor de TU_Sun, que esta entrada pública no calcula.
"""

from __future__ import annotations

import decimal
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.orbital import problems as P


@pytest.fixture(autouse=True)
def _fifty_digits():
    with decimal.localcontext() as ctx:
        ctx.prec = 50
        yield


def ej1():
    return P.tiempo_parabolico(mu="1 AU^3/TU^2", r_perigee="1 AU", radius="1.524 AU")


def ej2():
    return P.anomalia_tras_parabola(mu="1 AU^3/TU^2", r_perigee="1 AU", elapsed="1.2025 TU")


CASES = [
    ("ej1-nu2-deg", ej1, lambda r: r.true_deg, "71.80"),
    ("ej1-phi2-deg", ej1, lambda r: r.flight_path_deg, "35.90"),
    ("ej1-V2-AU/TU", ej1, lambda r: r.v, "1.1456"),
    ("ej1-TOF-TU", ej1, lambda r: r.dt, "1.2025"),
    ("ej2-nu-deg", ej2, lambda r: r.true_deg, "71.80"),
    ("ej2-r-AU", ej2, lambda r: r.r, "1.524"),
]

UNSUPPORTED = [
    ("ej1-dV1", "0.4142 AU/TU", "Δv circular → parábola: no lo da esta entrada"),
    ("ej1-Vc2", "0.8100 AU/TU", "velocidad circular en Marte: no la da esta entrada"),
    ("ej1-dV2", "0.6820 AU/TU", "ley de cosenos con Vc2: no la da esta entrada"),
    ("ej1-dVtot", "1.0962 AU/TU = 32.65 km/s", "suma de Δv y conversión a km/s"),
    ("ej1-TOF-days", "69.90 days", "TU_Sun no figura en el enunciado"),
]


def _tol(official: str) -> D:
    return D(1).scaleb(D(official).as_tuple().exponent)


@pytest.mark.parametrize("cid,solve,get,official", CASES, ids=[c[0] for c in CASES])
def test_vt_parabola(cid, solve, get, official):
    res = solve()
    assert res.verified and res.units.startswith("canónicas")
    engine = D(get(res))
    assert (engine - D(official)).copy_abs() <= _tol(official), (cid, engine, official)


def test_counts():
    assert (len(CASES), len(UNSUPPORTED)) == (6, 5)
