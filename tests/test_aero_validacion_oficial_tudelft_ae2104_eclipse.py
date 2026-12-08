# SPDX-License-Identifier: MIT
"""AE eclipse máximo (2D): TU Delft AE2104, diapositivas 10, preguntas 1 y 4, con la Q4d resuelta por el motor (regla 11).

**Fuente.** TU Delft OpenCourseWare, AE2104 «Flight and Orbital Mechanics», diapositivas 10 («Eclipse»):
- pregunta 1, diapositiva 8;
- pregunta 4, diapositiva 22;
- respuestas impresas bajo cada pregunta («Answers (TRY YOURSELF FIRST!!)»).

Descargadas de <https://ocw.tudelft.nl/wp-content/uploads/AE2104-Orbital-Mechanics-Slides_10.pdf>.

**Enunciados** («In all cases, a 2-dimensional situation is to be considered»; μ = 398600.4415 km³/s²):
- **Q1:**
  - a) periodo a 800 km (R = 6378.137 km);
  - b) eclipse máximo en minutos;
  - c) radio de una órbita de periodo 23h56m4s;
  - d) su eclipse máximo.
- **Q4:** semieje mayor 7178.137 km (órbita circular, así que el radio es ese mismo valor):
  - a) periodo;
  - b) eclipse máximo con R = 6356.753 km;
  - c) eclipse máximo con R = 6378.137 km;
  - d) «the difference in eclipse length between the two cases».

**Motor.** El motor calcula todo, incluida la Q4d:
- `orbita_circular` y `fraccion_eclipse` (sombra cilíndrica, β = 0);
- `comparar_eclipse`, que da la diferencia (2.º − 1.º) y la comprueba por un segundo camino.

Hasta ahora la Q4d era una resta de dos salidas en el test, y por eso TV-19 quedaba PARCIAL.

**Tolerancia.** Una unidad del último dígito impreso:
- **Q4d:** la fuente resta las dos cifras redondeadas, 35.13 − 34.93 = 0.20. El motor da 0.2072, dentro de la
  tolerancia, aunque con 2 decimales redondearía a 0.21. Se documenta y no se oculta.
"""

from __future__ import annotations

import decimal
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.orbital import problems as P

MU = "398600.4415 km^3/s^2"


@pytest.fixture(autouse=True)
def _fifty():
    with decimal.localcontext() as c:
        c.prec = 50
        yield


CASES = [
    ("Q1a-T_s", lambda: P.orbita_circular(altitude="800 km", body_radius="6378.137 km", mu=MU).period_s, "6052.4"),
    ("Q1b-Tecl_min", lambda: P.fraccion_eclipse(altitude="800 km", body_radius="6378.137 km", mu=MU).duration_min,
     "35.1"),
    ("Q1c-a_km", lambda: P.orbita_circular(period="23h56m4s", mu=MU).r_km, "42164.14"),
    ("Q1d-Tecl_min", lambda: P.fraccion_eclipse(period="23h56m4s", body_radius="6378.137 km", mu=MU).duration_min,
     "69.4"),
    ("Q4a-T_s", lambda: P.orbita_circular(r="7178.137 km", mu=MU).period_s, "6052.4"),
    ("Q4a-T_min", lambda: P.orbita_circular(r="7178.137 km", mu=MU).period_min, "100.87"),
    ("Q4b-Tecl_min", lambda: _q4().first.duration_min, "34.93"),
    ("Q4c-Tecl_min", lambda: _q4().second.duration_min, "35.13"),
    ("Q4d-dif_min", lambda: _q4().difference_min, "0.20"),
]


def _q4():
    res = P.comparar_eclipse(r="7178.137 km", body_radius_1="6356.753 km", body_radius_2="6378.137 km", mu=MU)
    assert res.verified
    return res


def _tol(o):
    return D(1).scaleb(D(o).as_tuple().exponent)


@pytest.mark.parametrize("cid,get,official", CASES, ids=[c[0] for c in CASES])
def test_tudelft_ae2104_eclipse(cid, get, official):
    v = D(get())
    assert (v - D(official)).copy_abs() <= _tol(official), (cid, v, official)


def test_q4d_redondeo_documentado():
    """El motor da 0.2072: con 2 decimales serían 0.21; la fuente resta valores ya redondeados (0.20)."""
    assert round(_q4().difference_min, 2) == D("0.21")


def test_recuento():
    assert len(CASES) == 9
