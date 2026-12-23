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


# Por encima de 86 km: interpolación logarítmica de la densidad impresa en la tabla I de la norma
# (fuente independiente del motor, que integra la difusión). Su error (≲30 % entre nodos) no se
# nota en estas pruebas: el arrastre por encima de 86 km es < 1E-8 relativo en la velocidad.
_TABLE_I_RHO = ((86e3, 6.958e-6), (90e3, 3.416e-6), (100e3, 5.604e-7), (110e3, 9.708e-8),
                (120e3, 2.222e-8), (150e3, 2.076e-9), (200e3, 2.541e-10), (300e3, 1.916e-11),
                (500e3, 5.215e-13), (700e3, 3.070e-14), (1000e3, 3.561e-15))


def rho76(z):
    if z > 1000e3:
        return 0.0
    if z > 86000.0:
        for (z0, r0), (z1, r1) in zip(_TABLE_I_RHO, _TABLE_I_RHO[1:]):
            if z <= z1:
                return math.exp(math.log(r0) + (math.log(r1) - math.log(r0)) * (z - z0) / (z1 - z0))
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
    assert base.steering_loss_m_s.copy_abs() < D("1E-30")  # sin rotación: û = v̂ salvo redondeo
    vac = engine(cd=0.0)
    assert vac.drag_loss_m_s == 0 and vac.burnout_speed_m_s > base.burnout_speed_m_s
    assert engine(cd=0.6).drag_loss_m_s > base.drag_loss_m_s
    assert engine(kick=3.0).burnout_gamma_rad < base.burnout_gamma_rad  # más desvío → más tendido
    assert engine(kick=3.0).gravity_loss_m_s < base.gravity_loss_m_s
    assert 0 < float(base.gravity_loss_m_s) < 9.80665 * burn  # nunca más que g0·t (γ ≤ 90°, g ≤ g0)


def test_drag_above_86_km_uses_upper_atmosphere(monkeypatch):
    """ae-ascent/3: por encima de 86 km el arrastre usa la atmósfera superior (antes, vacío)."""
    base = engine()
    assert base.burnout_altitude_m > 86000  # el caso de referencia cruza los 86 km

    class _Vacuum:
        density_kg_m3 = D(0)

    monkeypatch.setattr(A, "upper_atmosphere", lambda h: _Vacuum())
    vac_top = engine()
    assert base.drag_loss_m_s > vac_top.drag_loss_m_s  # el aire por encima de 86 km frena algo
    assert (base.drag_loss_m_s - vac_top.drag_loss_m_s) < D("0.01") * base.drag_loss_m_s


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


# -- varias etapas y rotación (ae-ascent/2) -------------------------------------------------------

OMEGA = 7.2921150e-5
STAGES = ((1.8e6, 280.0, 80000.0, 8000.0), (3.0e5, 320.0, 20000.0, 2000.0))
PAYLOAD = 3000.0


def oracle_cartesian(stages, payload, cd, area, pitch, kick, omega):
    """Mismo modelo en cartesianas inerciales con scipy (código independiente del motor)."""
    w = omega

    def f(t, s, thrust, mdot, m0, t0, vertical):
        x, y, vx, vy = s[:4]
        r = math.hypot(x, y)
        m = m0 - mdot * (t - t0)
        wx, wy = vx + w * y, vy - w * x
        vrel = math.hypot(wx, wy)
        ux, uy = (x / r, y / r) if vertical else (wx / vrel, wy / vrel)
        d = 0.5 * rho76(r - RE) * vrel * vrel * cd * area / m
        g = MU / r ** 2
        ax = thrust / m * ux - d * (wx / vrel if vrel else 0) - g * x / r
        ay = thrust / m * uy - d * (wy / vrel if vrel else 0) - g * y / r
        return [vx, vy, ax, ay]

    opts = dict(method="DOP853", rtol=1e-12, atol=1e-9, max_step=0.25)
    s = [RE, 0.0, 0.0, w * RE]
    m = payload + sum(p + d for _, _, p, d in stages)
    t = 0.0
    for k, (thrust, isp, prop, dry) in enumerate(stages):
        mdot = thrust / (isp * 9.80665)
        t_end = t + prop / mdot
        if k == 0:
            s = scipy_integrate.solve_ivp(f, (0, pitch), s, args=(thrust, mdot, m, 0.0, True), **opts).y[:, -1]
            wx, wy = s[2] + w * s[1], s[3] - w * s[0]
            c, sn = math.cos(math.radians(kick)), math.sin(math.radians(kick))
            nx, ny = c * wx - sn * wy, sn * wx + c * wy
            s = [s[0], s[1], nx - w * s[1], ny + w * s[0]]
            s = scipy_integrate.solve_ivp(f, (pitch, t_end), s, args=(thrust, mdot, m, 0.0, False),
                                          **opts).y[:, -1]
        else:
            s = scipy_integrate.solve_ivp(f, (t, t_end), s, args=(thrust, mdot, m, t, False), **opts).y[:, -1]
        m, t = m - prop - dry, t_end
    return s


def engine_multi(omega=OMEGA, lat=0.0, stages=STAGES, cd=0.3, area=10.0):
    st = tuple(A.AscentStage(*(D(repr(v)) for v in sg)) for sg in stages)
    return A.multistage_ascent(st, D(repr(PAYLOAD)), D(repr(cd)), D(repr(area)), D(10), D(repr(math.radians(2.0))),
                    D(repr(MU)), D(repr(RE)), rotation_rate_rad_s=D(repr(omega)),
                    latitude_rad=D(repr(math.radians(lat))))


@pytest.mark.parametrize("omega", [0.0, OMEGA])
def test_multistage_rotation_matches_cartesian_scipy(omega):
    res = engine_multi(omega=omega)
    assert res.verified, [(c.name, c.residual) for c in res.checks]
    assert res.stage_count == 2
    x, y, vx, vy = oracle_cartesian(STAGES, PAYLOAD, 0.3, 10.0, 10.0, 2.0, omega)
    assert float(res.burnout_speed_m_s) == pytest.approx(math.hypot(vx, vy), rel=2e-5)
    assert float(res.burnout_altitude_m) == pytest.approx(math.hypot(x, y) - RE, rel=2e-5)
    assert float(res.initial_speed_m_s) == pytest.approx(omega * RE, rel=1e-15)


def test_multistage_ideal_dv_and_rotation_effects():
    res = engine_multi()
    m0 = PAYLOAD + sum(p + d for _, _, p, d in STAGES)
    ideal = (280 * 9.80665 * math.log(m0 / (m0 - 80000))
             + 320 * 9.80665 * math.log((m0 - 88000) / (m0 - 108000)))
    assert float(res.ideal_dv_m_s) == pytest.approx(ideal, rel=1e-14)
    assert float(res.final_mass_kg) == pytest.approx(PAYLOAD + 2000, rel=1e-15)
    still = engine_multi(omega=0.0)
    assert res.burnout_speed_m_s > still.burnout_speed_m_s       # el sitio aporta ω·R hacia el este
    assert res.steering_loss_m_s > 0 and still.steering_loss_m_s.copy_abs() < D("1E-30")
    assert res.relative_speed_m_s < res.burnout_speed_m_s
    high = engine_multi(lat=60.0)                                   # ω·cos φ: la mitad a 60°
    assert float(high.initial_speed_m_s) == pytest.approx(OMEGA * math.cos(math.radians(60)) * RE, rel=1e-14)
    assert high.burnout_speed_m_s < res.burnout_speed_m_s


def test_multistage_invalid():
    good = A.AscentStage(D("1.8E6"), D(280), D(80000), D(8000))
    for bad in ((), ("etapa",), (A.AscentStage(D("1.8E6"), D(280), D(80000), D(-1)),)):
        with pytest.raises(ControlError):
            A.multistage_ascent(bad, D(3000), D("0.3"), D(10), D(10), D("0.03"), D(repr(MU)), D(repr(RE)))
    with pytest.raises(ControlError):  # el giro debe caer en la 1.ª etapa
        A.multistage_ascent((good,), D(3000), D("0.3"), D(10), D(1000), D("0.03"), D(repr(MU)), D(repr(RE)))
    with pytest.raises(ControlError):
        A.multistage_ascent((good,), D(3000), D("0.3"), D(10), D(10), D("0.03"), D(repr(MU)), D(repr(RE)),
                 latitude_rad=D("1.6"))


def test_multistage_statement_entry():
    res = P.ascenso_varias_etapas(
        mu="3.986004418E14 m^3/s^2", body_radius="6378.137 km", payload="3 t", cd="0.3", area="10 m^2",
        pitch_time="10 s", kick="2 deg", rotation_rate="7.2921150E-5 rad/s", latitude="0 deg",
        stages=[dict(thrust="1.8 MN", isp="280 s", propellant="80 t", dry="8 t"),
                dict(thrust="300 kN", isp="320 s", propellant="20 t", dry="2 t")])
    assert float(res.burnout_speed_m_s) == pytest.approx(float(engine_multi().burnout_speed_m_s), rel=1e-12)
    with pytest.raises(ControlError):
        P.ascenso_varias_etapas(mu="3.986004418E14 m^3/s^2", body_radius="6378.137 km", payload="3 t",
                                cd="0.3", area="10 m^2", pitch_time="10 s", kick="2 deg",
                                stages=[dict(thrust="1.8 MN", isp="280 s")])


def test_kick_jump_only_with_rotation():
    assert engine_multi(omega=0.0).kick_jump_m_s.copy_abs() < D("1E-40")
    assert engine_multi().kick_jump_m_s != 0


# -- guiado programado de tangente lineal (séptimo corte) ---------------------------------------

def oracle_guided(stages, payload, cd, area, pitch, kick, omega, from_stage, phi0, phi1):
    """Como ``oracle_cartesian``, pero desde ``from_stage`` el empuje sigue tan φ lineal en t sobre la
    horizontal local (−y, x)/r. Código independiente del motor."""
    w = omega
    m_all = payload + sum(p + d for _, _, p, d in stages)
    times, t, m = [], 0.0, m_all
    for thrust, isp, prop, _dry in stages:
        times.append(t)
        t += prop / (thrust / (isp * 9.80665))
    ts, tb = times[from_stage - 1], t
    tan0, tan1 = math.tan(phi0), math.tan(phi1)

    def f(tt, s, thrust, mdot, m0, t0, mode):
        x, y, vx, vy = s[:4]
        r = math.hypot(x, y)
        m = m0 - mdot * (tt - t0)
        wx, wy = vx + w * y, vy - w * x
        vrel = math.hypot(wx, wy)
        if mode == "vertical":
            ux, uy = x / r, y / r
        elif mode == "guided":
            tn = tan0 + (tan1 - tan0) * (tt - ts) / (tb - ts)
            phi = math.atan(tn)
            ux = math.sin(phi) * x / r - math.cos(phi) * y / r
            uy = math.sin(phi) * y / r + math.cos(phi) * x / r
        else:
            ux, uy = wx / vrel, wy / vrel
        d = 0.5 * rho76(r - RE) * vrel * vrel * cd * area / m
        g = MU / r ** 2
        qx, qy = (wx / vrel, wy / vrel) if vrel else (0.0, 0.0)  # en el despegue v_rel = 0
        return [vx, vy, thrust / m * ux - d * qx - g * x / r, thrust / m * uy - d * qy - g * y / r]

    opts = dict(method="DOP853", rtol=1e-12, atol=1e-9, max_step=0.25)
    s = [RE, 0.0, 0.0, w * RE]
    t, m = 0.0, m_all
    for k, (thrust, isp, prop, dry) in enumerate(stages):
        mdot = thrust / (isp * 9.80665)
        t_end = t + prop / mdot
        mode = "guided" if k + 1 >= from_stage else "turn"
        if k == 0:
            s = scipy_integrate.solve_ivp(f, (0, pitch), s, args=(thrust, mdot, m, 0.0, "vertical"), **opts).y[:, -1]
            wx, wy = s[2] + w * s[1], s[3] - w * s[0]
            c, sn = math.cos(math.radians(kick)), math.sin(math.radians(kick))
            s = [s[0], s[1], c * wx - sn * wy - w * s[1], sn * wx + c * wy + w * s[0]]
            s = scipy_integrate.solve_ivp(f, (pitch, t_end), s, args=(thrust, mdot, m, 0.0, mode), **opts).y[:, -1]
        else:
            s = scipy_integrate.solve_ivp(f, (t, t_end), s, args=(thrust, mdot, m, t, mode), **opts).y[:, -1]
        m, t = m - prop - dry, t_end
    return s


def test_linear_tangent_guidance_matches_scipy_and_budget():
    res = P.ascenso_varias_etapas(
        mu="3.986004418E14 m^3/s^2", body_radius="6378.137 km", payload="3 t", cd="0.3", area="10 m^2",
        pitch_time="10 s", kick="2 deg", rotation_rate="7.2921150E-5 rad/s", latitude="0 deg",
        stages=[dict(thrust="1.8 MN", isp="280 s", propellant="80 t", dry="8 t"),
                dict(thrust="300 kN", isp="320 s", propellant="20 t", dry="2 t")],
        guided_from_stage=2, pitch_start="30 deg", pitch_end="-5 deg")
    assert res.verified, [(c.name, c.residual) for c in res.checks]  # incluye el balance de Δv
    x, y, vx, vy = oracle_guided(STAGES, PAYLOAD, 0.3, 10.0, 10.0, 2.0, OMEGA, 2,
                                 math.radians(30), math.radians(-5))
    assert float(res.burnout_speed_m_s) == pytest.approx(math.hypot(vx, vy), rel=2e-5)
    assert float(res.burnout_altitude_m) == pytest.approx(math.hypot(x, y) - RE, rel=2e-5)
    gamma = math.atan2(x * vx + y * vy, x * vy - y * vx)
    assert float(res.burnout_gamma_rad) == pytest.approx(gamma, abs=2e-5)
    # Empuje fuera de la velocidad: la pérdida de guiado es claramente mayor que sin guiado activo.
    assert res.steering_loss_m_s > 10


def test_linear_tangent_guidance_invalid():
    st = (A.AscentStage(D("1.8E6"), D(280), D(80000), D(8000)), A.AscentStage(D("3E5"), D(320), D(20000), D(2000)))
    args = (D(3000), D("0.3"), D(10), D(10), D("0.03"), D(repr(MU)), D(repr(RE)))
    for g in (A.LinearTangentGuidance(1, D("0.5"), D(0)), A.LinearTangentGuidance(3, D("0.5"), D(0)),
              A.LinearTangentGuidance(2, D("1.6"), D(0)), A.LinearTangentGuidance(True, D("0.5"), D(0)), "lt"):
        with pytest.raises(ControlError):
            A.multistage_ascent(st, *args, guidance=g)
    with pytest.raises(ControlError):
        P.ascenso_varias_etapas(mu="3.986004418E14 m^3/s^2", body_radius="6378.137 km", payload="3 t",
                                cd="0.3", area="10 m^2", pitch_time="10 s", kick="2 deg",
                                stages=[dict(thrust="1.8 MN", isp="280 s", propellant="80 t", dry="8 t"),
                                        dict(thrust="300 kN", isp="320 s", propellant="20 t", dry="2 t")],
                                guided_from_stage=2, pitch_start="30 deg")


def test_targeted_linear_tangent_reaches_orbit_target_independently():
    """Guiado con objetivo: el motor halla φ₀, φ₁ para apagar a 300 km con γ = 0; scipy, con esos φ
    y su propia integración, llega al mismo objetivo (altitud a 50 m, γ a 1E-4 rad)."""
    st = tuple(A.AscentStage(*(D(repr(v)) for v in sg)) for sg in STAGES)
    res = A.target_linear_tangent(st, D(repr(PAYLOAD)), D("0.3"), D(10), D(10), D(repr(math.radians(2.0))),
                                  D(repr(MU)), D(repr(RE)), from_stage=2, target_altitude_m=D(300000),
                                  rotation_rate_rad_s=D(repr(OMEGA)))
    assert res.verified and res.iterations <= 20
    phi0, phi1 = float(res.guidance.pitch_start_rad), float(res.guidance.pitch_end_rad)
    x, y, vx, vy = oracle_guided(STAGES, PAYLOAD, 0.3, 10.0, 10.0, 2.0, OMEGA, 2, phi0, phi1)
    assert math.hypot(x, y) - RE == pytest.approx(300000.0, abs=50.0)
    assert math.atan2(x * vx + y * vy, x * vy - y * vx) == pytest.approx(0.0, abs=1e-4)


def test_targeted_linear_tangent_fails_closed_when_unreachable():
    st = tuple(A.AscentStage(*(D(repr(v)) for v in sg)) for sg in STAGES)
    with pytest.raises(ControlError) as exc:
        A.target_linear_tangent(st, D(repr(PAYLOAD)), D("0.3"), D(10), D(10), D(repr(math.radians(2.0))),
                                D(repr(MU)), D(repr(RE)), from_stage=2, target_altitude_m=D(3000000),
                                max_iterations=2)
    assert exc.value.status in (ControlStatus.MAX_ITERATIONS, ControlStatus.DIVERGED)


def oracle_piecewise(stages, payload, cd, area, pitch, kick, omega, from_stage, laws):
    """Vuelo con leyes de tangente lineal por tramos: ``laws`` = [(t_inicio, φ₀, φ₁), ...]; cada ley va
    de su t_inicio al apagado final. Integración scipy partida en los cambios de ley."""
    w = omega
    m_all = payload + sum(p + d for _, _, p, d in stages)
    starts, t = [], 0.0
    for thrust, isp, prop, _dry in stages:
        starts.append(t)
        t += prop / (thrust / (isp * 9.80665))
    tb = t

    def f(tt, s, thrust, mdot, m0, t0, mode, law):
        x, y, vx, vy = s[:4]
        r = math.hypot(x, y)
        m = m0 - mdot * (tt - t0)
        wx, wy = vx + w * y, vy - w * x
        vrel = math.hypot(wx, wy)
        if mode == "vertical":
            ux, uy = x / r, y / r
        elif mode == "guided":
            ts, p0, p1 = law[:3]
            t_end = law[3] if len(law) > 3 else tb
            phi = math.atan(math.tan(p0) + (math.tan(p1) - math.tan(p0)) * (tt - ts) / (t_end - ts))
            ux = math.sin(phi) * x / r - math.cos(phi) * y / r
            uy = math.sin(phi) * y / r + math.cos(phi) * x / r
        else:
            ux, uy = wx / vrel, wy / vrel
        d = 0.5 * rho76(r - RE) * vrel * vrel * cd * area / m
        qx, qy = (wx / vrel, wy / vrel) if vrel else (0.0, 0.0)
        g = MU / r ** 2
        return [vx, vy, thrust / m * ux - d * qx - g * x / r, thrust / m * uy - d * qy - g * y / r]

    opts = dict(method="DOP853", rtol=1e-12, atol=1e-9, max_step=0.25)
    s = [RE, 0.0, 0.0, w * RE]
    m = m_all
    for k, (thrust, isp, prop, dry) in enumerate(stages):
        mdot = thrust / (isp * 9.80665)
        t0, t_end = starts[k], starts[k] + prop / mdot
        if k == 0:
            s = scipy_integrate.solve_ivp(f, (0, pitch), s, args=(thrust, mdot, m, 0.0, "vertical", None),
                                          **opts).y[:, -1]
            wx, wy = s[2] + w * s[1], s[3] - w * s[0]
            c, sn = math.cos(math.radians(kick)), math.sin(math.radians(kick))
            s = [s[0], s[1], c * wx - sn * wy - w * s[1], sn * wx + c * wy + w * s[0]]
            t0_int = pitch
        else:
            t0_int = t0
        if k + 1 < from_stage:
            s = scipy_integrate.solve_ivp(f, (t0_int, t_end), s, args=(thrust, mdot, m, t0, "turn", None),
                                          **opts).y[:, -1]
        else:
            cuts = [t0_int] + [lw[0] for lw in laws if t0_int < lw[0] < t_end] + [t_end]
            for a, b in zip(cuts, cuts[1:]):
                # antes del inicio de la primera ley (etapa real adelantada) se extrapola esa ley
                law = max((lw for lw in laws if lw[0] <= a + 1e-9), key=lambda lw: lw[0], default=laws[0])
                s = scipy_integrate.solve_ivp(f, (a, b), s, args=(thrust, mdot, m, t0, "guided", law),
                                              **opts).y[:, -1]
        m = m - prop - dry
    return s


def test_closed_loop_reguidance_against_thrust_error_and_scipy():
    """Empuje real un 3 % menor de lo previsto. Sin corregir, el apagado falla por decenas de km; el
    re-guiado en vuelo (3 instantes) lo deja en < 2 km y γ < 0,002 rad. scipy, con las leyes por tramos
    que eligió el motor y el empuje real, reproduce el mismo apagado (integración independiente)."""
    st = tuple(A.AscentStage(*(D(repr(v)) for v in sg)) for sg in STAGES)
    res = A.closed_loop_linear_tangent(st, D(repr(PAYLOAD)), D("0.3"), D(10), D(10), D(repr(math.radians(2.0))),
                                       D(repr(MU)), D(repr(RE)), from_stage=2, target_altitude_m=D(300000),
                                       thrust_factor=D("0.97"), update_times_s=(D(180), D(280), D(315)),
                                       rotation_rate_rad_s=D(repr(OMEGA)))
    assert res.verified
    assert res.open_loop_altitude_error_m.copy_abs() > 10 * res.altitude_error_m.copy_abs()
    assert res.open_loop_gamma_error_rad.copy_abs() > 5 * res.gamma_error_rad.copy_abs()
    true_stages = tuple((th * 0.97, isp * 0.97, p, d) for th, isp, p, d in STAGES)
    laws = [tuple(float(c) for c in law) for law in res.updates]
    x, y, vx, vy = oracle_piecewise(true_stages, PAYLOAD, 0.3, 10.0, 10.0, 2.0, OMEGA, 2, laws)
    assert math.hypot(x, y) - RE - 300000 == pytest.approx(float(res.altitude_error_m), abs=20.0)
    assert math.atan2(x * vx + y * vy, x * vy - y * vx) == pytest.approx(float(res.gamma_error_rad), abs=2e-5)
    assert math.hypot(vx, vy) == pytest.approx(float(res.burnout_speed_m_s), rel=2e-5)


def test_closed_loop_invalid_update_times():
    st = tuple(A.AscentStage(*(D(repr(v)) for v in sg)) for sg in STAGES)
    for times in ((D(50),), (D(280), D(180))):
        with pytest.raises(ControlError):
            A.closed_loop_linear_tangent(st, D(repr(PAYLOAD)), D("0.3"), D(10), D(10), D(repr(math.radians(2.0))),
                                         D(repr(MU)), D(repr(RE)), from_stage=2, target_altitude_m=D(300000),
                                         thrust_factor=D("0.97"), update_times_s=times)


def _cl(**kw):
    st = tuple(A.AscentStage(*(D(repr(v)) for v in sg)) for sg in STAGES)
    return A.closed_loop_linear_tangent(st, D(repr(PAYLOAD)), D("0.3"), D(10), D(10), D(repr(math.radians(2.0))),
                                        D(repr(MU)), D(repr(RE)), from_stage=2, target_altitude_m=D(300000),
                                        rotation_rate_rad_s=D(repr(OMEGA)), **kw)


def test_closed_loop_isp_error_needs_thrust_estimation():
    """Isp real un 3 % menor (mismo empuje: más gasto, apagado ~6 s antes). Con el modelo nominal el guía
    no sabe que el apagado se adelanta y el lazo cerrado no llega (sin verificar: falla cerrado). Con dos
    lecturas de acelerómetro (1/a lineal en t ⇒ v_e y T con la masa nominal) sí llega; scipy, con las
    leyes que eligió el motor y el vehículo real, reproduce el apagado."""
    blind = _cl(isp_factor=D("0.97"), update_period_s=D(40))
    assert not blind.verified
    res = _cl(isp_factor=D("0.97"), update_period_s=D(40), estimate_thrust=True)
    assert res.verified
    assert res.altitude_error_m.copy_abs() < 50 and res.gamma_error_rad.copy_abs() < 1e-4
    assert res.open_loop_altitude_error_m.copy_abs() > 5000
    # la ley de cada re-guiado se normaliza al apagado estimado, que es el real (~6 s antes del nominal)
    true_stages = tuple((th, isp * 0.97, p, d) for th, isp, p, d in STAGES)
    tb_true = sum(p / (th / (isp * 9.80665)) for th, isp, p, _ in true_stages)
    assert float(res.updates[-1][3]) == pytest.approx(tb_true, abs=1e-6)
    laws = [tuple(float(c) for c in law) for law in res.updates]
    x, y, vx, vy = oracle_piecewise(true_stages, PAYLOAD, 0.3, 10.0, 10.0, 2.0, OMEGA, 2, laws)
    assert math.hypot(x, y) - RE - 300000 == pytest.approx(float(res.altitude_error_m), abs=20.0)
    assert math.atan2(x * vx + y * vy, x * vy - y * vx) == pytest.approx(float(res.gamma_error_rad), abs=2e-5)


@pytest.mark.parametrize("kw", [dict(cd_factor=D("1.5")), dict(thrust_factor=D("1.04"))], ids=["cd1.5", "thr1.04"])
def test_closed_loop_periodic_reguidance_other_disturbances(kw):
    res = _cl(update_period_s=D(40), **kw)
    assert res.verified
    assert res.open_loop_altitude_error_m.copy_abs() > 10 * res.altitude_error_m.copy_abs()
    assert len(res.updates) - 1 == 4  # 40 s entre re-guiados, congelado 20 s antes del apagado nominal


def test_closed_loop_new_options_validation():
    for kw in (dict(update_times_s=(D(200),), update_period_s=D(40)), dict(),
               dict(update_period_s=D(40), cd_factor=D(-1)), dict(update_period_s=D(40), payload_delta_kg=D(-4000)),
               dict(update_period_s=D(400))):
        with pytest.raises(ControlError):
            _cl(**kw)


def test_thrust_and_mass_errors_are_indistinguishable_with_accelerometer_only():
    """Límite del sensor, no del código: con v_e igual, un empuje × k y una masa inicial de etapa / k dan
    a(t) = T/m(t) idéntica en todo instante, luego el estimador devuelve lo mismo aunque los apagados
    reales difieran. Por eso estimate_thrust supone la masa nominal y no corrige errores de masa."""
    ve, k, prop, t0 = D(320) * D("9.80665"), D("0.95"), D(20000), D(150)

    def seg(m0, thrust):
        return {"m0": m0, "t0": t0, "t1": t0 + prop * ve / thrust, "mdot": thrust / ve, "thrust": thrust,
                "vertical": False, "stage": 2}

    a = {"segments": [seg(D(25000), D(300000) * k)]}
    b = {"segments": [seg(D(25000) / k, D(300000))]}
    st = tuple(A.AscentStage(*(D(repr(v)) for v in sg)) for sg in STAGES)
    for t in (D(170), D(200), D(260)):
        def rel(x, y):
            return ((x - y) / y).copy_abs()
        assert rel(A._sensed_acceleration(a, t)[0], A._sensed_acceleration(b, t)[0]) < D("1E-40")
        ea, eb = A._estimate_stage(a, t, D(10), st), A._estimate_stage(b, t, D(10), st)
        assert rel(ea["ve"], eb["ve"]) < D("1E-30") and rel(ea["a"], eb["a"]) < D("1E-40")
        assert rel(ea["ve"], ve) < D("1E-25")  # v_e sí es observable (pendiente de 1/a)
    assert a["segments"][0]["t1"] != b["segments"][0]["t1"]  # apagados reales distintos


def test_nav_state_bias_geometry():
    s = (D(6500000), D(1000000), D(100), D(7500), D(1), D(2), D(3), D(4))
    n = A._nav_state(s, D(100), D(2))
    r0, r1 = math.hypot(float(s[0]), float(s[1])), math.hypot(float(n[0]), float(n[1]))
    v0, v1 = math.hypot(float(s[2]), float(s[3])), math.hypot(float(n[2]), float(n[3]))
    assert r1 - r0 == pytest.approx(100, abs=1e-6) and v1 - v0 == pytest.approx(2, abs=1e-9)
    assert n[4:] == s[4:] and A._nav_state(s, D(0), D(0)) is s


def test_closed_loop_navigation_bias_passes_to_burnout_altitude():
    """Sesgo de navegación de +100 m radial y +1 m/s: el guía apunta al objetivo con el estado que cree,
    así que el apagado real queda ~100 m por debajo (el sesgo radial se transmite casi 1:1; medido:
    −111 m con 100 m y −1111 m con 1000 m). γ sigue dentro de tolerancia."""
    res = _cl(thrust_factor=D("0.97"), update_period_s=D(40), estimate_thrust=True,
              nav_radial_error_m=D(100), nav_speed_error_m_s=D(1))
    assert res.verified
    assert -140 < float(res.altitude_error_m) < -80
    assert abs(float(res.gamma_error_rad)) < 2e-4


def test_statement_multistage_with_events():
    stages = [{"thrust": "1.8 MN", "isp": "280 s", "propellant": "80 t", "dry": "8 t"},
              {"thrust": "0.3 MN", "isp": "320 s", "propellant": "20 t", "dry": "2 t"}]
    kw = dict(mu="3.986004418E14 m^3/s^2", body_radius="6378.137 km", stages=stages,
              payload="10 t", cd="0.3", area="10 m^2", pitch_time="10 s", kick="2 deg")
    base = P.ascenso_varias_etapas(**kw)
    wrap = P.ascenso_varias_etapas_con_eventos(**kw)
    assert float(wrap.result.burnout_speed_m_s) == pytest.approx(
        float(base.burnout_speed_m_s), rel=1e-12)
    assert [e.kind for e in wrap.events.events] == [
        "ignition", "pitch_kick", "burnout", "staging_jettison", "ignition", "burnout", "final"]
    assert float(wrap.events.total_ideal_dv_m_s) == pytest.approx(
        float(base.ideal_dv_m_s), rel=1e-9)
    assert float(wrap.events.events[1].time_s) == pytest.approx(10.0, rel=1e-12)
    assert len(wrap.events.stage_ideal_dv_m_s) == 2
    guided = P.ascenso_varias_etapas_con_eventos(
        **kw, guided_from_stage=2, pitch_start="80 deg", pitch_end="20 deg")
    assert float(guided.events.total_ideal_dv_m_s) == pytest.approx(
        float(guided.result.ideal_dv_m_s), rel=1e-9)
    with pytest.raises(ControlError):
        P.ascenso_varias_etapas_con_eventos(**{**kw, "stages": [{"thrust": "1 MN"}]})
