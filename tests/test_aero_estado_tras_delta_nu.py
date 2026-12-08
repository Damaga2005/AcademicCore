# SPDX-License-Identifier: MIT
"""Dominio de ``state_after_true_anomaly_change`` / ``problems.estado_tras_delta_nu``.

Oráculo independiente: ``propagate_state`` (variables universales con Stumpff, otro algoritmo). Se propaga
(r0, v0) durante el Δt que da el motor y se compara (r, v). También ida y vuelta con Δν y −Δν.
"""

from __future__ import annotations

import decimal
import random
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import decimal_pi
from academic_core.domain.circuits.orbital import problems as P
from academic_core.domain.circuits.orbital import state_vector as SV


@pytest.fixture(autouse=True)
def _fifty():
    with decimal.localcontext() as c:
        c.prec = 50
        yield


def rad(x):
    return D(x) * decimal_pi() / 180


MU = D(1)


def _close_vec(a, b, tol):
    return all((x - y).copy_abs() <= tol for x, y in zip(a, b))


@pytest.mark.parametrize("seed", range(30))
def test_frente_a_propagacion_universal(seed):
    rng = random.Random(seed)
    r0 = tuple(D(str(round(rng.uniform(-2, 2), 4))) for _ in range(3))
    rn = sum(x * x for x in r0).sqrt()
    if rn < D("0.3"):
        r0 = (D(1), r0[1], r0[2])
        rn = sum(x * x for x in r0).sqrt()
    vesc = (2 * MU / rn).sqrt()
    k = D(str(round(rng.uniform(0.3, 1.6), 3)))          # elipse o hipérbola
    d = tuple(D(str(round(rng.uniform(-1, 1), 4))) for _ in range(3))
    dn = sum(x * x for x in d).sqrt()
    v0 = tuple(x * vesc * k / dn for x in d)
    dnu_deg = D(str(round(rng.uniform(5, 120), 3))) * (1 if seed % 3 else -1)
    try:
        st = SV.state_after_true_anomaly_change(r0, v0, rad(dnu_deg), MU)
    except ControlError as exc:     # solo admisible en hipérbola con ν0 + Δν fuera de las asíntotas
        assert k > 1 and exc.status == ControlStatus.INVALID and "asíntotas" in str(exc)
        return
    assert st.verified
    pr = SV.propagate_state(r0, v0, st.dt, MU)
    tol = D("1E-18") * (1 + st.r)
    assert _close_vec(st.r_vec, pr.r_vec, tol) and _close_vec(st.v_vec, pr.v_vec, tol)


def test_ida_y_vuelta():
    r0, v0 = (D(1), D("0.2"), D("0.1")), (D("-0.1"), D("1.1"), D("0.3"))
    a = SV.state_after_true_anomaly_change(r0, v0, rad(75), MU)
    b = SV.state_after_true_anomaly_change(a.r_vec, a.v_vec, rad(-75), MU)
    assert _close_vec(b.r_vec, r0, D("1E-40")) and _close_vec(b.v_vec, v0, D("1E-40"))
    assert (a.dt + b.dt).copy_abs() < D("1E-40")


def test_circular_tiempo_exacto():
    # r = 4, v = 1/2: T = 2π·8, un cuarto de vuelta dura 4π
    st = SV.state_after_true_anomaly_change((D(4), D(0), D(0)), (D(0), D("0.5"), D(0)), rad(90), MU)
    assert st.nu_rad is None and (st.dt - 4 * decimal_pi()).copy_abs() < D("1E-40")
    assert _close_vec(st.r_vec, (D(0), D(4), D(0)), D("1E-40"))


def test_hiperbola_entrante_cruza_el_periapsis():
    """ν0 > 180° (rama entrante, v_r0 < 0): el motor la lleva a (−π, π] para Kepler hiperbólico."""
    r0, v0 = (D(1), D(0), D(0)), (D("-0.5"), D("1.5"), D(0))
    st = SV.state_after_true_anomaly_change(r0, v0, rad(60), MU)
    assert st.a < 0 and st.nu0_deg > 180 and st.dt > 0
    pr = SV.propagate_state(r0, v0, st.dt, MU)
    assert _close_vec(st.r_vec, pr.r_vec, D("1E-30")) and _close_vec(st.v_vec, pr.v_vec, D("1E-30"))


def test_elipse_mas_de_media_vuelta():
    st = SV.state_after_true_anomaly_change((D(1), D(0), D(0)), (D(0), D("1.2"), D(0)), rad(300), MU)
    pr = SV.propagate_state((D(1), D(0), D(0)), (D(0), D("1.2"), D(0)), st.dt, MU)
    assert _close_vec(st.r_vec, pr.r_vec, D("1E-30"))


def test_delta_180_sin_singularidad():
    st = SV.state_after_true_anomaly_change((D(1), D(0), D(0)), (D(0), D("1.2"), D(0)), rad(180), MU)
    assert st.verified and (st.r - D("1.44") / (2 - D("1.44"))).copy_abs() < D("1E-40")   # r_a = p/(1 − e)


@pytest.mark.parametrize("dnu", ["0", "360", "-360", "400"])
def test_delta_nu_invalido(dnu):
    with pytest.raises(ControlError) as ei:
        SV.state_after_true_anomaly_change((D(1), D(0), D(0)), (D(0), D(1), D(0)), rad(dnu), MU)
    assert ei.value.status == ControlStatus.INVALID


def test_hiperbola_mas_alla_de_la_asintota():
    with pytest.raises(ControlError) as ei:
        SV.state_after_true_anomaly_change((D(1), D(0), D(0)), (D(0), D(2), D(0)), rad(150), MU)
    assert ei.value.status == ControlStatus.INVALID


def test_parabola_no_soportada():
    with pytest.raises(ControlError) as ei:
        SV.state_after_true_anomaly_change((D(1), D(0), D(0)), (D(0), D(2).sqrt(), D(0)), rad(30), MU)
    assert ei.value.status == ControlStatus.UNSUPPORTED


def test_entrada_si_igual_que_canonica():
    a = P.estado_tras_delta_nu(mu="398600.4418 km^3/s^2", r=["7000 km", "0 km", "0 km"],
                               v=["0 km/s", "8 km/s", "1 km/s"], delta_true_anomaly="45 deg")
    assert a.verified and a.r_vec[0] > 0


def test_mezcla_unidades_rechazada():
    with pytest.raises(ControlError):
        P.estado_tras_delta_nu(mu="1 DU^3/TU^2", r=["1 km", "0 DU", "0 DU"],
                               v=["0 DU/TU", "1 DU/TU", "0 DU/TU"], delta_true_anomaly="10 deg")
