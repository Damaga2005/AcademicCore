# SPDX-License-Identifier: MIT
"""AE intercepción a tiempo fijo (``intercept.py``): ramas de Lagrange, dominio y errores.

Evidencia independiente: v(t1), v(t2) de Lagrange frente a la iteración en p (otro código, f y g); la ecuación de
tiempo en a frente al Δt pedido; el blanco propagado frente a ``propagar_estado``. Las cuatro ramas (Δν ≶ π, Δt ≶ t_m)
se recorren con un blanco en órbita circular de 8000 km.
"""

from __future__ import annotations

import decimal
import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.orbital import problems as P
from academic_core.domain.circuits.orbital.intercept import INTERCEPT_VERSION, interception

MU = "398600 km^3/s^2"


@pytest.fixture(autouse=True)
def _fifty():
    with decimal.localcontext() as c:
        c.prec = 50
        yield


def _target(ang):
    vc = math.sqrt(398600 / 8000)
    th = math.radians(ang)
    return ([f"{8000 * math.cos(th):.6f} km", f"{8000 * math.sin(th):.6f} km", "0 km"],
            [f"{-vc * math.sin(th):.9f} km/s", f"{vc * math.cos(th):.9f} km/s", "0 km/s"])


def run(ang, tof, r1=("7000 km", "0 km", "0 km"), v1=("0 km/s", "7.5 km/s", "0 km/s")):
    rt, vt = _target(ang)
    return P.intercepcion(mu=MU, r1=list(r1), v1=list(v1), r_target=rt, v_target=vt, time_of_flight=tof)


def l10():
    return P.intercepcion(mu=MU, r1=["6045 km", "3490 km", "0 km"], v1=["-2.457 km/s", "6.618 km/s", "2.533 km/s"],
                          r_target=["12214.839 km", "10249.467 km", "2000 km"],
                          v_target=["-3.448 km/s", ".924 km/s", "0 km/s"], time_of_flight="30 min")


def test_version():
    assert INTERCEPT_VERSION == "ae-intercept/1"


@pytest.mark.parametrize("ang,tof,long_way,upper", [
    (200, "30 min", True, False), (200, "70 min", False, True), (200, "40 min", True, True)])
def test_ramas(ang, tof, long_way, upper):
    x = run(ang, tof)
    assert x.verified and (x.long_way, x.upper_alpha) == (long_way, upper)
    assert (x.lambert.delta_nu_rad > D(math.pi)) == long_way
    assert (x.tof_s > x.t_min_energy_s) == upper
    assert x.t_parabolic_s < x.tof_s
    assert x.beta_rad < 0 if long_way else x.beta_rad > 0
    assert x.alpha_rad > D(math.pi) if upper else x.alpha_rad < D(math.pi)
    # Δv + v1 = v(t1) de la iteración en p (otro código)
    for k in range(3):
        assert abs(x.dv_vec[k] + x.v1_vec[k] - x.lambert.v1_vec[k]) < D("1E-15")
        assert abs(x.v_transfer_2[k] - x.lambert.v2_vec[k]) < D("1E-15")


def test_l10_rama_corta_inferior():
    x = l10()
    assert (x.long_way, x.upper_alpha) == (False, False)
    assert x.alpha_rad < D(math.pi) and x.beta_rad > 0


def test_blanco_es_propagar_estado():
    x = l10()
    ref = P.propagar_estado(mu=MU, r=["12214.839 km", "10249.467 km", "2000 km"],
                            v=["-3.448 km/s", ".924 km/s", "0 km/s"], time="1800 s")
    for k in range(3):
        assert x.target.r_vec[k] == ref.r_vec[k]
        assert x.target_r_km(k) == ref.r_vec[k] / 1000
    assert abs(float(x.r2_m) - math.sqrt(sum(float(c) ** 2 for c in ref.r_vec))) < 1e-6


def test_geometria_y_unitarios():
    x = l10()
    assert x.s_m == (x.r1_m + x.r2_m + x.c_m) / 2
    assert x.a_min_m == x.s_m / 2
    for u in (x.u1, x.u2, x.uc):
        assert abs(sum(c * c for c in u) - 1) < D("1E-40")
    assert x.a_m == x.lambert.a_m
    assert abs(x.dv_total_km_s * 1000 - x.dv_m_s) < D("1E-40")


def test_vista_tof_en_a():
    x = l10()
    assert abs(x.time_of_flight_min(x.a_km) - x.tof_s / 60) < D("1E-20")
    # en a_m, α = π: es el tiempo de energía mínima
    assert abs(x.time_of_flight_min(x.a_min_km) - x.t_min_energy_min) < D("1E-20")
    # monótona decreciente en la rama inferior
    assert x.time_of_flight_min(D("7000")) > x.time_of_flight_min(D("9000"))
    with pytest.raises(ControlError) as e:
        x.time_of_flight_min(D("6000"))
    assert e.value.status is ControlStatus.INVALID
    for bad in (True, 6066, D("NaN")):
        with pytest.raises(ControlError) as e:
            x.time_of_flight_min(bad)
        assert e.value.status is ControlStatus.INVALID


def test_tiempo_parabolico_rama_larga_mayor():
    corto, largo = run(200, "70 min"), run(200, "30 min")
    # t_p con + en la rama larga: cota superior al término s^{3/2}
    s, c = float(largo.s_m), float(largo.c_m)
    tp = (math.sqrt(2 / 3.986e14) / 3) * (s ** 1.5 + (s - c) ** 1.5)
    assert abs(float(largo.t_parabolic_s) - tp) / tp < 1e-12
    s, c = float(corto.s_m), float(corto.c_m)
    tp = (math.sqrt(2 / 3.986e14) / 3) * (s ** 1.5 - (s - c) ** 1.5)
    assert abs(float(corto.t_parabolic_s) - tp) / tp < 1e-12


def test_hiperbolica_no_soportada():
    with pytest.raises(ControlError) as e:
        run(100, "10 min")
    assert e.value.status is ControlStatus.UNSUPPORTED


def test_delta_nu_180_no_soportado():
    # blanco en (−8000, 0, 0) tras Δt: r2 antiparalelo a r1
    vc = math.sqrt(398600 / 8000)
    with pytest.raises(ControlError) as e:
        P.intercepcion(mu=MU, r1=["7000 km", "0 km", "0 km"], v1=["0 km/s", "7.5 km/s", "0 km/s"],
                       r_target=["-8000 km", "0 km", "0 km"], v_target=["0 km/s", f"{-vc} km/s", "0 km/s"],
                       time_of_flight="1E-30 s")
    assert e.value.status in (ControlStatus.UNSUPPORTED, ControlStatus.INVALID)


@pytest.mark.parametrize("kw", [
    {"time_of_flight": "0 s"}, {"time_of_flight": "-5 min"}, {"mu": "0 km^3/s^2"},
    {"r1": ["7000 km", "0 km"]}, {"r1": ["0 km", "0 km", "0 km"]},
])
def test_entradas_invalidas(kw):
    rt, vt = _target(200)
    base = dict(mu=MU, r1=["7000 km", "0 km", "0 km"], v1=["0 km/s", "7.5 km/s", "0 km/s"], r_target=rt,
                v_target=vt, time_of_flight="30 min")
    base.update(kw)
    with pytest.raises(ControlError) as e:
        P.intercepcion(**base)
    assert e.value.status is ControlStatus.INVALID


@pytest.mark.parametrize("args", [
    ((D(1), D(0)), (D(0),) * 3, (D(8), D(0), D(0)), (D(0), D(1), D(0)), D(1), D(1)),
    ((D(1), D(0), True), (D(0),) * 3, (D(8), D(0), D(0)), (D(0), D(1), D(0)), D(1), D(1)),
    ((D(1), D(0), D("Inf")), (D(0),) * 3, (D(8), D(0), D(0)), (D(0), D(1), D(0)), D(1), D(1)),
    ((D(1), D(0), D(0)), (D(0),) * 3, (D(8), D(0), D(0)), (D(0), D(1), D(0)), D(0), D(1)),
    ((D(1), D(0), D(0)), (D(0),) * 3, (D(8), D(0), D(0)), (D(0), D(1), D(0)), D(1), True),
    ((D(0), D(0), D(0)), (D(0),) * 3, (D(8), D(0), D(0)), (D(0), D(1), D(0)), D(1), D(1)),
])
def test_nucleo_invalido(args):
    with pytest.raises(ControlError) as e:
        interception(*args)
    assert e.value.status is ControlStatus.INVALID


def test_comprobaciones_presentes():
    names = [c.name for c in l10().checks]
    assert "Δt de Lagrange en a = Δt pedido" in names
    assert any("v(t1) Lagrange" in n for n in names) and any("v(t2) Lagrange" in n for n in names)
    assert any("energía" in n for n in names)


def test_tiempo_energia_minima_rama_larga():
    x = run(200, "30 min")
    s, c = float(x.s_m), float(x.c_m)
    bm = -2 * math.asin(math.sqrt((s - c) / s))
    tm = math.sqrt(s ** 3 / (8 * 3.986e14)) * (math.pi - bm + math.sin(bm))
    assert x.long_way and abs(float(x.t_min_energy_s) - tm) / tm < 1e-12


def test_frontera_t_m():
    """Justo por encima de Δt = t_m la rama es la superior (α > π) y la solución se verifica."""
    lo, hi = D(1800), D(2400)  # 30 min: inferior; 40 min: superior (test_ramas)
    for _ in range(14):
        mid = (lo + hi) / 2
        if run(200, f"{mid} s").upper_alpha:
            hi = mid
        else:
            lo = mid
    x = run(200, f"{hi} s")
    assert x.upper_alpha and x.verified and D(0) < x.tof_s - x.t_min_energy_s < D("0.5")
    y = run(200, f"{lo} s")
    assert not y.upper_alpha and y.verified and D(0) < y.t_min_energy_s - y.tof_s < D("0.5")
