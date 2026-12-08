# SPDX-License-Identifier: MIT
"""AE transfers: pruebas de dominio del motor de transferencias.

Cubre (inventario en ``docs/labs/AEROSPACE_AE_TRANSFERS_MATRIX.md``):

- entrada de enunciado (``orbital.statement``): unidades admitidas,
  rechazos (unidad desconocida, magnitud cruzada, AU sin valor, no finito);
- Hohmann alrededor de un cuerpo: casos normales, subida/bajada,
  frontera r1 == r2, entradas inválidas, invariantes, metamórfica de
  escala y **oráculo independiente** (integración numérica RK4 de las
  ecuaciones de dos cuerpos en float, sin las fórmulas cerradas);
- Hohmann interplanetaria: coherencia con Hohmann heliocéntrica, hipérbola
  por segundo camino, aparcamiento por altitud;
- periodo sinódico: simetría, periodos iguales rechazados;
- fechas de salida/llegada: desplazamiento de 2π en θ2 = ± T_syn;
- ida y vuelta: destino interior/exterior, N mínimo, N vecino negativo;
- asistencia gravitatoria: límites (pericentro bajo la superficie, en
  radios < 1), **oráculo independiente** del ángulo de giro por
  integración numérica de la hipérbola;
- fallo cerrado: si una comprobación por segundo camino no cuadra, la
  entrada de enunciado lanza ``INCONSISTENT``;
- arquitectura: los módulos nuevos no importan nada peligroso ni de UI.

Lo que **no** demuestran: corrección general fuera de los casos
ejercitados; el modelo (dos cuerpos, órbitas circulares coplanarias,
maniobras impulsivas) no se contrasta con efemérides reales.
"""

from __future__ import annotations

import ast
import decimal
import math
from decimal import Decimal as D
from pathlib import Path

import pytest

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.orbital import interplanetary as IP
from academic_core.domain.circuits.orbital import problems as P
from academic_core.domain.circuits.orbital import statement as S
from academic_core.domain.circuits.orbital import transfers as T

MU_E = D("398600441800000")  # m^3/s^2


@pytest.fixture(autouse=True)
def _fifty_digits():
    """Aritmética de las aserciones a 50 dígitos, como el motor, sin tocar
    el contexto global (``localcontext`` se restaura al salir)."""
    with decimal.localcontext() as ctx:
        ctx.prec = 50
        yield

R_E = D("6378137")

# -- oráculo independiente: integración RK4 en float -------------------------


def _rk4_two_body(mu: float, r0: tuple, v0: tuple, t_end: float, steps: int) -> tuple:
    """Integra r'' = -mu r/|r|^3 en 2D con RK4 de paso fijo (float)."""
    def acc(x, y):
        r3 = (x * x + y * y) ** 1.5
        return -mu * x / r3, -mu * y / r3

    x, y = r0
    vx, vy = v0
    h = t_end / steps
    for _ in range(steps):
        ax1, ay1 = acc(x, y)
        x2, y2 = x + 0.5 * h * vx, y + 0.5 * h * vy
        vx2, vy2 = vx + 0.5 * h * ax1, vy + 0.5 * h * ay1
        ax2, ay2 = acc(x2, y2)
        x3, y3 = x + 0.5 * h * vx2, y + 0.5 * h * vy2
        vx3, vy3 = vx + 0.5 * h * ax2, vy + 0.5 * h * ay2
        ax3, ay3 = acc(x3, y3)
        x4, y4 = x + h * vx3, y + h * vy3
        vx4, vy4 = vx + h * ax3, vy + h * ay3
        ax4, ay4 = acc(x4, y4)
        x += h / 6 * (vx + 2 * vx2 + 2 * vx3 + vx4)
        y += h / 6 * (vy + 2 * vy2 + 2 * vy3 + vy4)
        vx += h / 6 * (ax1 + 2 * ax2 + 2 * ax3 + ax4)
        vy += h / 6 * (ay1 + 2 * ay2 + 2 * ay3 + ay4)
    return (x, y), (vx, vy)


# -- entrada de enunciado ---------------------------------------------------------


@pytest.mark.parametrize("text,kind,expected", [
    ("500 km", "length", D(500000)),
    ("6378137 m", "length", D(6378137)),
    ("398600 km^3/s^2", "mu", D("3.986E14")),
    ("7.5 km/s", "speed", D(7500)),
    ("2 day", "time", D(172800)),
    ("0 rad", "angle", D(0)),
])
def test_statement_units(text, kind, expected):
    assert S.parse(text, kind) == expected


def test_statement_degrees_and_au():
    assert abs(S.parse("180 deg", "angle") - T.acos(D(-1))) < D("1E-45")
    assert S.parse("0.5 AU", "length", au="149.6E6 km") == D("7.48E10")


@pytest.mark.parametrize("text,kind", [
    ("500 miles", "length"), ("500 km", "speed"), ("5 km/s", "length"),
    ("1 AU", "length"), ("abc km", "length"), ("NaN km", "length"),
    ("12", "length"), ("3 deg", "mu"),
])
def test_statement_rejects(text, kind):
    with pytest.raises(ControlError) as exc:
        S.parse(text, kind)
    assert exc.value.status == ControlStatus.INVALID


def test_statement_rejects_non_text_and_sign():
    with pytest.raises(ControlError):
        S.parse(D(5), "length")
    with pytest.raises(ControlError):
        S.parse_positive("-5 km", "length")
    with pytest.raises(ControlError):
        S.parse_nonnegative("-1 km", "length")
    with pytest.raises(ControlError):
        S.parse("1 AU", "length", au="-3 km")
    with pytest.raises(ControlError):
        S.parse("1 m", "volume")


# -- Hohmann alrededor de un cuerpo ----------------------------------------------


def test_hohmann_leo_geo_values_and_checks():
    r1 = R_E + D(300000)
    r2 = D("42164137")
    h = T.hohmann_transfer(r1, r2, MU_E)
    assert h.verified
    assert h.a_m == (r1 + r2) / 2
    # Δv total LEO(300 km) -> GEO en el rango conocido de manual (~3.9 km/s)
    assert D(3800) < h.dv_total_m_s < D(4000)
    # tiempo de transferencia ~5.3 h
    assert D(5) * 3600 < h.transfer_time_s < D(6) * 3600
    assert h.dv_total_m_s == h.dv1_m_s + h.dv2_m_s


def test_hohmann_down_is_mirror_of_up():
    r1, r2 = R_E + D(400000), R_E + D(2000000)
    up = T.hohmann_transfer(r1, r2, MU_E)
    down = T.hohmann_transfer(r2, r1, MU_E)
    assert down.verified
    assert down.dv1_m_s == up.dv2_m_s and down.dv2_m_s == up.dv1_m_s
    assert down.transfer_time_s == up.transfer_time_s and down.e == up.e


def test_hohmann_scale_metamorphic():
    """Lengths × k, mu × k³: velocidades × k, tiempos sin cambio."""
    r1, r2, k = D(7000000), D(20000000), D(3)
    a = T.hohmann_transfer(r1, r2, MU_E)
    b = T.hohmann_transfer(r1 * k, r2 * k, MU_E * k ** 3)
    assert abs(b.dv_total_m_s / a.dv_total_m_s - k) < D("1E-40")
    assert abs(b.transfer_time_s / a.transfer_time_s - 1) < D("1E-40")


def test_hohmann_rk4_independent_oracle():
    """Integra la elipse desde r1 con v_T(r1) durante T_H: debe llegar a r2
    al otro lado con velocidad v_T(r2) (oráculo físico, no las fórmulas)."""
    r1, r2 = R_E + D(500000), R_E + D(5000000)
    h = T.hohmann_transfer(r1, r2, MU_E)
    (x, y), (vx, vy) = _rk4_two_body(float(MU_E), (float(r1), 0.0),
                                     (0.0, float(h.v_transfer_1_m_s)),
                                     float(h.transfer_time_s), 20000)
    assert math.hypot(x, y) == pytest.approx(float(r2), rel=1e-7)
    assert x == pytest.approx(-float(r2), rel=1e-7)          # 180° después
    assert math.hypot(vx, vy) == pytest.approx(float(h.v_transfer_2_m_s), rel=1e-7)


@pytest.mark.parametrize("args", [
    (D(7000000), D(7000000), MU_E),           # sin transferencia
    (D(0), D(7000000), MU_E),
    (D(7000000), D(-1), MU_E),
    (D(7000000), D(8000000), D(0)),
    (7000000, D(8000000), MU_E),              # no Decimal
    (D("Infinity"), D(8000000), MU_E),
])
def test_hohmann_invalid(args):
    with pytest.raises(ControlError) as exc:
        T.hohmann_transfer(*args)
    assert exc.value.status == ControlStatus.INVALID


def test_hohmann_statement_entry_altitudes_and_radii():
    a = P.hohmann_alrededor(mu="398600.4418 km^3/s^2", body_radius="6378.137 km",
                            altitude_1="300 km", altitude_2="35786 km")
    b = P.hohmann_alrededor(mu="398600.4418 km^3/s^2", r1="6678.137 km", r2="42164.137 km")
    assert a.dv_total_m_s == b.dv_total_m_s
    with pytest.raises(ControlError):
        P.hohmann_alrededor(mu="398600 km^3/s^2", r1="7000 km", altitude_1="300 km",
                            r2="8000 km")
    with pytest.raises(ControlError):
        P.hohmann_alrededor(mu="398600 km^3/s^2", altitude_1="300 km", r2="8000 km")


# -- Hohmann interplanetaria --------------------------------------------------------

AU = "149.6E6 km"
MU_SUN = "1.3271E11 km^3/s^2"
EARTH = {"mu": "398600 km^3/s^2", "radius": "6378 km", "distance": "1 AU",
         "parking_altitude": "200 km"}
MARS = {"mu": "42832 km^3/s^2", "radius": "3397 km", "distance": "1.52 AU",
        "parking_altitude": "300 km"}


def test_interplanetary_consistency():
    r = P.hohmann_interplanetario(mu_sun=MU_SUN, departure=EARTH, target=MARS, au=AU)
    assert r.verified
    helio = T.hohmann_transfer(S.parse("1 AU", "length", au=AU),
                               S.parse("1.52 AU", "length", au=AU),
                               S.parse(MU_SUN, "mu"))
    assert r.heliocentric.a_m == helio.a_m and r.v_inf_dep_m_s == helio.dv1_m_s
    # Pericentro: la energía hiperbólica es V∞²/2
    for v_hyp, mu, r_p, v_inf in ((r.v_hyp_dep_m_s, S.parse(EARTH["mu"], "mu"),
                                   r.r_park_dep_m, r.v_inf_dep_m_s),
                                  (r.v_hyp_tar_m_s, S.parse(MARS["mu"], "mu"),
                                   r.r_park_tar_m, r.v_inf_tar_m_s)):
        energy = v_hyp * v_hyp / 2 - mu / r_p
        assert abs(energy - v_inf * v_inf / 2) / (v_inf * v_inf) < D("1E-25")
    # Δv de salida desde aparcamiento < V∞ + escape directo desde superficie
    assert r.dv_dep_m_s > 0 and r.dv_total_m_s == r.dv_dep_m_s + r.dv_tar_m_s


def test_interplanetary_missing_data():
    bad = dict(EARTH)
    del bad["parking_altitude"]
    with pytest.raises(ControlError) as exc:
        P.hohmann_interplanetario(mu_sun=MU_SUN, departure=bad, target=MARS, au=AU)
    assert "altitud" in str(exc.value) or "parking_altitude" in str(exc.value)
    with pytest.raises(ControlError):
        P.hohmann_interplanetario(mu_sun=MU_SUN, departure=EARTH, target=EARTH, au=AU)


def test_hyperbolic_speed_rejects_negative_v_inf():
    with pytest.raises(ControlError):
        IP.hyperbolic_periapsis_speed_m_s(MU_E, R_E, D(-1))


def test_hyperbola_zero_v_inf_is_escape_speed():
    from academic_core.domain.circuits.orbital.orbits import escape_velocity_m_s
    assert abs(IP.hyperbolic_periapsis_speed_m_s(MU_E, R_E, D(0))
               - escape_velocity_m_s(R_E, MU_E)) < D("1E-40")


# -- periodo sinódico -----------------------------------------------------------------


def test_synodic_symmetric_and_equal_rejected():
    a = P.periodo_sinodico(mu_sun=MU_SUN, distance_1="1 AU", distance_2="5.2 AU", au=AU)
    b = P.periodo_sinodico(mu_sun=MU_SUN, distance_1="5.2 AU", distance_2="1 AU", au=AU)
    assert a.synodic_s == b.synodic_s and a.verified
    with pytest.raises(ControlError):
        P.periodo_sinodico(mu_sun=MU_SUN, distance_1="1 AU", distance_2="1 AU", au=AU)


def test_synodic_close_orbits_long_period():
    near = P.periodo_sinodico(mu_sun=MU_SUN, distance_1="1 AU", distance_2="1.001 AU", au=AU)
    far = P.periodo_sinodico(mu_sun=MU_SUN, distance_1="1 AU", distance_2="1.1 AU", au=AU)
    assert near.synodic_s > far.synodic_s > near.period_1_s


# -- fechas de salida y llegada -------------------------------------------------------


def test_phasing_shift_by_two_pi_moves_one_synodic_period():
    base = P.fechas_hohmann(mu_sun=MU_SUN, distance_1="1 AU", distance_2="1.52 AU",
                            theta_1="10 deg", theta_2="40 deg", au=AU)
    shifted = P.fechas_hohmann(mu_sun=MU_SUN, distance_1="1 AU", distance_2="1.52 AU",
                               theta_1="10 deg", theta_2="400 deg", au=AU)
    assert base.verified and shifted.verified
    # n1 > n2 (destino exterior): +2π en θ2 retrasa la salida un T_syn
    assert abs((shifted.departure_s - base.departure_s) - base.synodic_s) / base.synodic_s \
        < D("1E-30")
    assert base.arrival_s - base.departure_s == base.transfer_time_s


def test_phasing_inner_target():
    r = P.fechas_hohmann(mu_sun=MU_SUN, distance_1="1 AU", distance_2="0.723 AU",
                         theta_1="0 deg", theta_2="0 deg", au=AU)
    assert r.verified and r.n2_rad_s > r.n1_rad_s


def test_phasing_rejects_bad_angle_unit():
    with pytest.raises(ControlError):
        P.fechas_hohmann(mu_sun=MU_SUN, distance_1="1 AU", distance_2="2 AU",
                         theta_1="10 grad", theta_2="40 deg", au=AU)


# -- ida y vuelta ------------------------------------------------------------------------


@pytest.mark.parametrize("target", ["1.52 AU", "5.2 AU", "0.723 AU", "0.387 AU"])
def test_round_trip_min_stay(target):
    r = P.ida_y_vuelta(mu_sun=MU_SUN, distance_home="1 AU", distance_target=target, au=AU)
    assert r.verified and r.stay_min_s >= 0
    step = -1 if r.n_home_rad_s > r.n_target_rad_s else 1
    assert r.stay_s(r.n_min + step) < 0
    assert r.stay_s(r.n_min) == r.stay_min_s
    assert r.total_min_s == 2 * r.transfer_time_s + r.stay_min_s


def test_round_trip_rejects_non_int_n_and_equal_orbits():
    r = P.ida_y_vuelta(mu_sun=MU_SUN, distance_home="1 AU", distance_target="1.52 AU", au=AU)
    with pytest.raises(ControlError):
        r.stay_s(1.0)
    with pytest.raises(ControlError):
        r.stay_s(True)
    with pytest.raises(ControlError):
        P.ida_y_vuelta(mu_sun=MU_SUN, distance_home="1 AU", distance_target="1 AU", au=AU)


# -- asistencia gravitatoria ----------------------------------------------------------------


def test_gravity_assist_bending_independent_oracle():
    """Integra la hipérbola en el marco del planeta y mide el giro de la
    velocidad entre entrada y salida (lejos del planeta)."""
    mu = 1.267e17       # Júpiter, m^3/s^2
    v_inf = 10_000.0
    rp = 2.0e8
    g = IP.gravity_assist(mu_sun_m3_s2=D("1.3271E20"), r_planet_orbit_m=D("7.7792E11"),
                          mu_planet_m3_s2=D("1.267E17"), periapsis_m=D("2E8"),
                          v_inf_m_s=D(10000))
    # Desde el pericentro, integrar hacia fuera hasta r grande en las dos ramas.
    vp = float(IP.hyperbolic_periapsis_speed_m_s(D("1.267E17"), D("2E8"), D(10000)))
    t_out = 3.0e7
    (_, _), (vx_out, vy_out) = _rk4_two_body(mu, (rp, 0.0), (0.0, vp), t_out, 60000)
    (_, _), (vx_in, vy_in) = _rk4_two_body(mu, (rp, 0.0), (0.0, -vp), t_out, 60000)
    # La rama de entrada se recorre al revés: su velocidad de llegada es -v_in.
    ang_in = math.atan2(-vy_in, -vx_in)
    ang_out = math.atan2(vy_out, vx_out)
    bending = abs(ang_out - ang_in)
    bending = min(bending, 2 * math.pi - bending)
    # A distancia finita el giro aún no es asintótico: tolerancia 1e-3 rad.
    assert bending == pytest.approx(float(g.bending_rad), abs=1e-3)
    assert g.verified


def test_gravity_assist_limits():
    common = dict(mu_sun=MU_SUN, mu_planet="42832 km^3/s^2", distance="1.52 AU",
                  v_inf="4 km/s", au=AU)
    with pytest.raises(ControlError):
        P.asistencia_gravitatoria(**common, pericenter="3000 km", planet_radius="3397 km")
    with pytest.raises(ControlError):
        P.asistencia_gravitatoria(**common, pericenter_in_radii="0.9", planet_radius="3397 km")
    with pytest.raises(ControlError):
        P.asistencia_gravitatoria(**common, pericenter_in_radii="1.1")
    with pytest.raises(ControlError):
        P.asistencia_gravitatoria(**common)
    with pytest.raises(ControlError):
        P.asistencia_gravitatoria(**common, pericenter="4000 km", pericenter_in_radii="1.2",
                                  planet_radius="3397 km")


def test_gravity_assist_monotonic_bending():
    """El giro crece al acercarse el pericentro y al bajar V∞."""
    def bend(rp, v):
        return IP.gravity_assist(mu_sun_m3_s2=D("1.3271E20"), r_planet_orbit_m=D("2.27E11"),
                                 mu_planet_m3_s2=D("4.2832E13"), periapsis_m=D(rp),
                                 v_inf_m_s=D(v)).bending_rad
    assert bend(4000000, 4000) > bend(8000000, 4000)
    assert bend(4000000, 3000) > bend(4000000, 6000)


# -- fallo cerrado -----------------------------------------------------------------------------


def test_fail_closed_when_a_check_does_not_hold(monkeypatch):
    real = IP.compare

    def broken(name, value, reference, tol=T.CHECK_REL_TOL):
        c = real(name, value, reference, tol)
        return T.Check(c.name, False, c.residual, c.tolerance)

    monkeypatch.setattr(IP, "compare", broken)
    with pytest.raises(ControlError) as exc:
        P.periodo_sinodico(mu_sun=MU_SUN, distance_1="1 AU", distance_2="2 AU", au=AU)
    assert exc.value.status == ControlStatus.INCONSISTENT
    with pytest.raises(ControlError) as exc:
        P.hohmann_interplanetario(mu_sun=MU_SUN, departure=EARTH, target=MARS, au=AU)
    assert exc.value.status == ControlStatus.INCONSISTENT


def test_require_verified_and_empty_checks():
    with pytest.raises(ControlError):
        T.require_verified((T.Check("x", False, D(1), D(0)),), "prueba")
    T.require_verified((T.Check("x", True, D(0), D(0)),), "prueba")
    h = T.hohmann_transfer(D(7000000), D(8000000), MU_E)
    assert T.HohmannTransfer(*[getattr(h, f) for f in (
        "mu_m3_s2", "r1_m", "r2_m", "a_m", "e", "v_circ_1_m_s", "v_circ_2_m_s",
        "v_transfer_1_m_s", "v_transfer_2_m_s", "dv1_m_s", "dv2_m_s", "dv_total_m_s",
        "transfer_time_s")], checks=()).verified is False


def test_acos_asin_domain():
    with pytest.raises(ControlError):
        T.acos(D("1.0000001"))
    with pytest.raises(ControlError):
        T.asin(D("-1.5"))


# -- arquitectura -------------------------------------------------------------------------------


def test_new_modules_no_dangerous_or_ui_imports():
    root = Path(__file__).resolve().parents[1] / "src" / "academic_core" / "domain" / "circuits" / "orbital"
    files = [root / n for n in ("statement.py", "transfers.py", "interplanetary.py", "problems.py")]
    forbidden = {"pickle", "marshal", "shelve", "subprocess", "socket", "urllib", "http",
                 "requests", "PySide6", "ctypes", "os", "threading", "pathlib", "sqlite3"}
    bad = []
    for p in files:
        tree = ast.parse(p.read_text(encoding="utf-8"), str(p))
        for n in ast.walk(tree):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) \
                    and n.func.id in ("eval", "exec", "compile", "__import__", "open"):
                bad.append(f"{p.name}:{n.lineno}:{n.func.id}")
            mods = [a.name for a in n.names] if isinstance(n, ast.Import) else (
                [n.module or ""] if isinstance(n, ast.ImportFrom) else [])
            for m in mods:
                if m.split(".")[0] in forbidden or ".ui" in m or ".application" in m:
                    bad.append(f"{p.name}:{m}")
    assert bad == []


def test_determinism_same_inputs_same_outputs():
    a = P.hohmann_interplanetario(mu_sun=MU_SUN, departure=EARTH, target=MARS, au=AU)
    b = P.hohmann_interplanetario(mu_sun=MU_SUN, departure=EARTH, target=MARS, au=AU)
    assert a == b
