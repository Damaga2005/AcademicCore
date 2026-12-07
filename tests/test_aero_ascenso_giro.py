# SPDX-License-Identifier: MIT
"""AE ascenso por giro gravitatorio: pérdidas calculadas (``ascent.gravity_turn``).

Oráculo independiente: el mismo modelo físico integrado aquí en coma flotante con
``scipy.integrate.solve_ivp`` (DOP853, otro integrador de paso adaptativo) y una atmósfera
estándar 1976 escrita aquí desde la tabla de capas de la norma (no reutiliza el código del
motor). Coincidir con él prueba que el motor integra fielmente el MODELO descrito en el
módulo; no dice nada de lo bien que el modelo representa un lanzador real (sin rotación
terrestre, sin guiado, Cd constante). No hay caso oficial con solución impresa: hueco.
"""

from __future__ import annotations

import decimal
import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.orbital import ascent as A
from academic_core.domain.circuits.orbital import problems as P

scipy_integrate = pytest.importorskip("scipy.integrate")

MU, RE = 3.986004418e14, 6378137.0
BASE = dict(m0=120000.0, thrust=1.8e6, isp=290.0, burn=150.0, cd=0.3, area=10.0, pitch=10.0, kick=2.0)


@pytest.fixture(autouse=True)
def _fifty_digits():
    with decimal.localcontext() as ctx:
        ctx.prec = 50
        yield


_LAYERS = ((0.0, -6.5e-3), (11000.0, 0.0), (20000.0, 1.0e-3), (32000.0, 2.8e-3), (47000.0, 0.0),
           (51000.0, -2.8e-3), (71000.0, -2.0e-3), (84852.0, None))
_GMR = 9.80665 * 28.9644 / 8314.32


def rho76(z):
    if z > 86000.0:
        return 0.0
    h = 6356766.0 * z / (6356766.0 + z)
    t, p = 288.15, 101325.0
    for (hb, lapse), (hn, _) in zip(_LAYERS, _LAYERS[1:]):
        dh = min(h, hn) - hb
        if dh <= 0:
            break
        if lapse == 0:
            p *= math.exp(-_GMR * dh / t)
        else:
            t2 = t + lapse * dh
            p *= (t / t2) ** (_GMR / lapse)
            t = t2
    return p * 28.9644 / (8314.32 * t)


def oracle(m0, thrust, isp, burn, cd, area, pitch, kick):
    mdot = thrust / (isp * 9.80665)

    def f(t, y, vertical):
        v, gam, h = y[0], y[1], y[2]
        m, r = m0 - mdot * t, RE + y[2]
        g = MU / r ** 2
        dr = 0.5 * rho76(h) * v * v * cd * area / m
        sg, cg = (1.0, 0.0) if vertical else (math.sin(gam), math.cos(gam))
        dgam = 0.0 if vertical else -(g - v * v / r) * cg / v
        return [thrust / m - dr - g * sg, dgam, v * sg, g * sg, dr]

    opts = dict(method="DOP853", rtol=1e-12, atol=1e-9, max_step=0.25)
    s1 = scipy_integrate.solve_ivp(f, (0, pitch), [0, math.pi / 2, 0, 0, 0], args=(True,), **opts)
    y = list(s1.y[:, -1])
    y[1] = math.pi / 2 - math.radians(kick)
    s2 = scipy_integrate.solve_ivp(f, (pitch, burn), y, args=(False,), **opts)
    return s2.y[:, -1]


def engine(**kw):
    c = {**BASE, **kw}
    return A.gravity_turn(D(repr(c["m0"])), D(repr(c["thrust"])), D(repr(c["isp"])), D(repr(c["burn"])),
                          D(repr(c["cd"])), D(repr(c["area"])), D(repr(c["pitch"])),
                          D(repr(math.radians(c["kick"]))), D(repr(MU)), D(repr(RE)))


@pytest.mark.parametrize("over", [dict(), dict(cd=0.0), dict(kick=3.0, pitch=12.0), dict(cd=0.6, area=20.0)])
def test_gravity_turn_matches_scipy_oracle(over):
    res = engine(**over)
    assert res.verified, [(c.name, c.residual) for c in res.checks]
    v, gam, h, gl, dl = oracle(**{**BASE, **over})
    assert float(res.burnout_speed_m_s) == pytest.approx(v, rel=2e-5)
    assert float(res.burnout_altitude_m) == pytest.approx(h, rel=2e-5)
    assert float(res.burnout_gamma_rad) == pytest.approx(gam, rel=2e-5)
    assert float(res.gravity_loss_m_s) == pytest.approx(gl, rel=2e-5)
    assert float(res.drag_loss_m_s) == pytest.approx(dl, rel=1e-4, abs=1e-9)


def test_gravity_turn_identities_and_trends():
    base = engine()
    m0, thrust, isp, burn = BASE["m0"], BASE["thrust"], BASE["isp"], BASE["burn"]
    mf = m0 - thrust / (isp * 9.80665) * burn
    assert float(base.ideal_dv_m_s) == pytest.approx(isp * 9.80665 * math.log(m0 / mf), rel=1e-14)
    # v_apagado = Δv ideal − pérdidas (empuje alineado con v): residuo del integrador
    assert float(base.burnout_speed_m_s) == pytest.approx(
        float(base.ideal_dv_m_s - base.gravity_loss_m_s - base.drag_loss_m_s), rel=1e-9)
    assert base.steering_loss_m_s == 0
    vac = engine(cd=0.0)
    assert vac.drag_loss_m_s == 0 and vac.burnout_speed_m_s > base.burnout_speed_m_s
    assert engine(cd=0.6).drag_loss_m_s > base.drag_loss_m_s
    assert engine(kick=3.0).burnout_gamma_rad < base.burnout_gamma_rad  # más desvío → más tendido
    assert engine(kick=3.0).gravity_loss_m_s < base.gravity_loss_m_s
    assert 0 < float(base.gravity_loss_m_s) < 9.80665 * burn  # nunca más que g0·t (γ ≤ 90°, g ≤ g0)


def test_gravity_turn_invalid_inputs():
    for kw in (dict(thrust=1.0e6),            # T < m0·g: no despega
               dict(burn=1000.0),             # mf <= 0
               dict(pitch=0.0), dict(pitch=200.0),
               dict(kick=0.0), dict(kick=90.0), dict(cd=-0.1)):
        with pytest.raises(ControlError):
            engine(**kw)
    with pytest.raises(ControlError) as exc:  # empuje justo para despegar y desvío grande: cae
        engine(thrust=1.25e6, kick=60.0, pitch=2.0)
    assert exc.value.status is ControlStatus.INVALID


def test_statement_entry_and_fail_closed(monkeypatch):
    res = P.ascenso_giro_gravitatorio(mu="3.986004418E14 m^3/s^2", body_radius="6378.137 km",
                                      mass="120 t", thrust="1.8 MN", isp="290 s", burn_time="150 s",
                                      cd="0.3", area="10 m^2", pitch_time="10 s", kick="2 deg")
    assert float(res.burnout_speed_m_s) == pytest.approx(float(engine().burnout_speed_m_s), rel=1e-14)
    from academic_core.domain.circuits.orbital import transfers as T

    def broken(name, value, reference, tol=T.CHECK_REL_TOL):
        return T.Check(name, False, D(1), tol)

    monkeypatch.setattr(A, "compare", broken)
    with pytest.raises(ControlError) as exc:
        P.ascenso_giro_gravitatorio(mu="3.986004418E14 m^3/s^2", body_radius="6378.137 km",
                                    mass="120 t", thrust="1.8 MN", isp="290 s", burn_time="150 s",
                                    cd="0.3", area="10 m^2", pitch_time="10 s", kick="2 deg")
    assert exc.value.status is ControlStatus.INCONSISTENT
