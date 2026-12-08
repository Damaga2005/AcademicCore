# SPDX-License-Identifier: MIT
"""Dominio de ``canonical_trip``: transferencia tangente en el perihelio e ida y vuelta canónica.

Oráculos independientes en float: el tiempo de vuelo por integración numérica de dt = r²/h dν
(Simpson), ΔV2 como diferencia de vectores 2D, y las posiciones de los planetas como n·t.
"""

from __future__ import annotations

import decimal
import math
import random
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.orbital import canonical_trip as CT
from academic_core.domain.circuits.orbital import problems as P


@pytest.fixture(autouse=True)
def _fifty():
    with decimal.localcontext() as c:
        c.prec = 50
        yield


def _tof_simpson(p, e, nu2, n=4000):
    h = math.sqrt(p)
    f = lambda nu: (p / (1 + e * math.cos(nu))) ** 2 / h
    s = f(0) + f(nu2)
    for k in range(1, n):
        s += (4 if k % 2 else 2) * f(k * nu2 / n)
    return s * nu2 / (3 * n)


def _float_transfer(r1, r2, a):
    """Oráculo float: a = None para la parábola."""
    if a is None:
        e, en = 1.0, 0.0
    else:
        e, en = 1 - r1 / a, -1 / (2 * a)
    p = r1 * (1 + e)
    cnu = max(-1.0, min(1.0, (p / r2 - 1) / e))
    nu = math.acos(cnu)
    v2 = math.sqrt(2 * (en + 1 / r2))
    h = math.sqrt(p)
    vt, vr = h / r2, math.copysign(math.sqrt(max(0.0, v2 * v2 - (h / r2) ** 2)), math.sin(nu))
    dv2 = math.hypot(vr, vt - math.sqrt(1 / r2))
    return nu, dv2, _tof_simpson(p, e, nu)


@pytest.mark.parametrize("r1,r2,a", [(1, 1.524, 1.4), (1, 5.2, 4.0), (0.723, 1.0, 0.95), (1, 19.28, None),
                                     (1, 2.0, None), (1, 30.0, 20.0)])
def test_oraculo_float(r1, r2, a):
    kind = "parabola" if a is None else "ellipse"
    t = CT.tangent_transfer(r1=D(str(r1)), r2=D(str(r2)), kind=kind, a=None if a is None else D(str(a)))
    assert t.verified
    nu, dv2, tof = _float_transfer(r1, r2, a)
    assert abs(float(t.nu2_rad) - nu) < 1e-9
    assert abs(float(t.dv2) - dv2) < 1e-9
    assert abs(float(t.tof) - tof) < 1e-7 * max(1.0, tof)
    assert -math.pi < float(t.phase_launch_rad) <= math.pi


def test_hohmann_igual_a_elipse_con_afelio_en_r2():
    h = CT.tangent_transfer(r1=D(1), r2=D("1.524"), kind="hohmann")
    e = CT.tangent_transfer(r1=D(1), r2=D("1.524"), kind="ellipse", a=D("1.262"))
    assert h.verified and e.verified
    assert abs(h.nu2_rad - e.nu2_rad) < D("1E-15")      # acos cerca de −1 pierde la mitad de las cifras
    assert abs(h.dv2 - e.dv2) < D("1E-20") and abs(h.tof - e.tof) < D("1E-15")
    assert h.phi2_rad.copy_abs() < D("1E-45")


def test_hohmann_dv2_es_diferencia_de_velocidades():
    h = CT.tangent_transfer(r1=D(1), r2=D("19.28"), kind="hohmann")
    assert abs(h.dv2 - (h.vc2 - h.v2)) < D("1E-40")


def test_elipse_no_tangente_cuesta_mas_que_hohmann():
    h = CT.tangent_transfer(r1=D(1), r2=D("1.524"), kind="hohmann")
    for a in ("1.3", "1.5", "3"):
        e = CT.tangent_transfer(r1=D(1), r2=D("1.524"), kind="ellipse", a=D(a))
        assert e.phi2_rad > 0 and e.dv_total > h.dv_total and e.tof < h.tof


def test_parabola_phi_es_medio_nu():
    t = CT.tangent_transfer(r1=D(1), r2=D("19.28"), kind="parabola")
    assert abs(t.phi2_rad - t.nu2_rad / 2) < D("1E-40")
    assert abs(t.dv1 - (D(2).sqrt() - 1)) < D("1E-40")


def test_rechazos():
    with pytest.raises(ControlError) as e:
        CT.tangent_transfer(r1=D(1), r2=D("1.6"), kind="ellipse", a=D("1.2"))   # afelio 1.4 < 1.6
    assert e.value.status is ControlStatus.UNSUPPORTED
    with pytest.raises(ControlError) as e:
        CT.tangent_transfer(r1=D(2), r2=D(1), kind="hohmann")
    assert e.value.status is ControlStatus.UNSUPPORTED
    with pytest.raises(ControlError) as e:
        CT.tangent_transfer(r1=D(1), r2=D(1), kind="parabola")
    assert e.value.status is ControlStatus.UNSUPPORTED
    for kw in ({"kind": "ellipse", "a": D("0.9")}, {"kind": "ellipse"}, {"kind": "hohmann", "a": D(2)},
               {"kind": "circle"}, {"kind": "parabola", "a": D(3)}):
        with pytest.raises(ControlError) as e:
            CT.tangent_transfer(r1=D(1), r2=D(2), **kw)
        assert e.value.status is ControlStatus.INVALID
    for bad in (D(0), D(-1), D("Infinity"), 1, True):
        with pytest.raises(ControlError):
            CT.tangent_transfer(r1=bad, r2=D(2), kind="hohmann")


def test_afelio_justo_en_r2_con_elipse():
    t = CT.tangent_transfer(r1=D(1), r2=D(3), kind="ellipse", a=D(2))
    assert t.verified and abs(t.nu2_rad - CT.decimal_pi()) < D("1E-20")


def test_unidades_de_salida_exigen_conversion():
    t = CT.tangent_transfer(r1=D(1), r2=D(2), kind="hohmann")
    with pytest.raises(ControlError):
        t.km_s("dv1")
    with pytest.raises(ControlError):
        _ = t.tof_days


def test_ida_y_vuelta_oraculo_float():
    rng = random.Random(7)
    for _ in range(20):
        r2 = rng.uniform(1.05, 30.0)
        ph0 = rng.uniform(-3.0, 3.0)
        rt = CT.hohmann_round_trip(r1=D(1), r2=D(repr(r2)), phase_epoch_rad=D(repr(ph0)))
        assert rt.verified
        n2 = r2 ** -1.5
        tof = math.pi * ((1 + r2) / 2) ** 1.5
        syn = 2 * math.pi / (1 - n2)
        w1 = float(rt.wait_launch)
        assert 0 <= w1 < syn
        # en el lanzamiento, la fase propagada desde la época es π − n2·TOF (mod 2π)
        x = (ph0 + (n2 - 1) * w1) - (math.pi - n2 * tof)
        assert abs(math.remainder(x, 2 * math.pi)) < 1e-9
        t4 = rt.event("t4")
        tl2 = rt.event("t_L2")
        assert abs(math.remainder(float(t4.theta1_rad) - float(tl2.theta2_rad) - math.pi, 2 * math.pi)) < 1e-9
        assert abs(float(t4.t) - (2 * tof + float(rt.wait_target))) < 1e-9


def test_ida_y_vuelta_espera_cero_si_ya_esta_alineado():
    rt0 = CT.hohmann_round_trip(r1=D(1), r2=D("1.524"), phase_epoch_rad=D(0))
    ph = rt0.transfer.phase_launch_rad
    rt = CT.hohmann_round_trip(r1=D(1), r2=D("1.524"), phase_epoch_rad=ph)
    assert rt.wait_launch < D("1E-30") or abs(rt.wait_launch - D(2) * CT.decimal_pi() / (rt.n1 - rt.n2)) < D("1E-30")


def test_ida_y_vuelta_rechazos():
    with pytest.raises(ControlError):
        CT.hohmann_round_trip(r1=D(1), r2=D("1.5"), phase_epoch_rad=0.1)
    with pytest.raises(ControlError):
        CT.hohmann_round_trip(r1=D("1.5"), r2=D(1), phase_epoch_rad=D(0))
    rt = CT.hohmann_round_trip(r1=D(1), r2=D("1.5"), phase_epoch_rad=D(0))
    with pytest.raises(ControlError):
        rt.event("t9")


def test_entradas_problems():
    mu = "1 AU^3/TU^2"
    for kw in ({}, {"transfer": "hohmann", "transfer_a": "2 AU"}, {"transfer": "biellipse"}):
        with pytest.raises(ControlError):
            P.transferencia_tangente_perihelio(mu=mu, r1="1 AU", r2="2 AU", **kw)
    with pytest.raises(ControlError):
        P.transferencia_tangente_perihelio(mu="2 AU^3/TU^2", r1="1 AU", r2="2 AU", transfer="hohmann")
    with pytest.raises(ControlError):
        P.transferencia_tangente_perihelio(mu="1 DU^3/TU^2", r1="1 AU", r2="2 AU", transfer="hohmann")
    e = P.transferencia_tangente_perihelio(mu=mu, r1="1 AU", r2="1.524 AU", transfer_a="1.4 AU")
    assert e.kind == "ellipse" and e.verified
    with pytest.raises(ControlError):
        P.ida_y_vuelta_canonica(mu=mu, r_home="1 AU", r_target="1.524 AU", phase_epoch="0")


@pytest.mark.parametrize("r1,a,r2", [("0.723", "0.8615005", "1.000001"), ("1.524", "3.362", "5.2")])
def test_afelio_con_cos_nu_bajo_menos_uno_por_redondeo(r1, a, r2):
    """cos ν2 = −1 − 1E-49 por redondeo: se acota a −1 y ν2 = π (no es un error)."""
    t = CT.tangent_transfer(r1=D(r1), r2=D(r2), kind="ellipse", a=D(a))
    assert t.verified and t.cos_nu2 == -1 and abs(t.nu2_rad - CT.decimal_pi()) < D("1E-40")


def test_justo_fuera_del_afelio_no_soportado():
    with pytest.raises(ControlError) as e:
        CT.tangent_transfer(r1=D(1), r2=D("1.400001"), kind="ellipse", a=D("1.2"))
    assert e.value.status is ControlStatus.UNSUPPORTED


def test_a_igual_a_r1_invalido():
    with pytest.raises(ControlError) as e:
        CT.tangent_transfer(r1=D(1), r2=D(2), kind="ellipse", a=D(1))
    assert e.value.status is ControlStatus.INVALID
