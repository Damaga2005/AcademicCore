# SPDX-License-Identifier: MIT
"""«Órbitas»: de los campos escritos a tarjetas, pasos, J2 y figuras. Las cuentas son del motor orbital."""

from __future__ import annotations

import math
from decimal import Decimal

from academic_core.application.aero_text import PLAIN, Figure, Line, Text, dec
from academic_core.domain.circuits.orbital import constants as C
from academic_core.domain.circuits.orbital import orbit_design as OD
from academic_core.domain.circuits.orbital import orbit_state as OS
from academic_core.domain.circuits.orbital import orbits as O
from academic_core.domain.circuits.orbital import state_vector as SV
from academic_core.domain.circuits.orbital.bodies import MARS, MOON

#: (nombre, μ, radio medio, radio ecuatorial) en SI. J2 es un dato, solo para la Tierra.
BODIES = (("Tierra", C.EARTH_MU_M3_S2, C.EARTH_RADIUS_M, Decimal("6378137")),  # WGS84
          ("Luna", MOON.mu_m3_s2, MOON.mean_radius_m, MOON.equatorial_radius_m),
          ("Marte", MARS.mu_m3_s2, MARS.mean_radius_m, MARS.equatorial_radius_m))
J2_EARTH = Decimal("1.08263E-3")
YEAR_S = Decimal("365.2422") * 86400
MODES = ("altitudes", "ae", "periodo")

#: datos de entrada de cada ejemplo, como se escribirían en los campos
EXAMPLES = {
    "ISS": {"mode": 0, "perigee": "420", "apogee": "420", "inclination": "51.6"},
    "GPS": {"mode": 0, "perigee": "20200", "apogee": "20200", "inclination": "55"},
    "GEO (día sidéreo)": {"mode": 2, "period": "1436.0682", "e": "0", "inclination": "0"},
    "GTO": {"mode": 0, "perigee": "250", "apogee": "35786", "inclination": "28.5"},
    "Molniya": {"mode": 1, "a": "26600", "e": "0.74", "inclination": "63.4"},
    "Sol-síncrona 800": {"mode": 0, "perigee": "800", "apogee": "800", "inclination": "98.6"},
}


def elements(form: dict, say: Text = PLAIN):
    """Formulario de órbita → (cuerpo, μ, radio, radio ecuatorial, elipse, i°, Ω°, ω°)."""
    name, mu, mean_r, eq_r = BODIES[int(form.get("body", 0))]
    radius = eq_r if int(form.get("radius", 0)) else mean_r
    mode = MODES[int(form.get("mode", 0))]
    km = Decimal(1000)
    if mode == "altitudes":
        rp = radius + say.read(form, "perigee", "Altitud del perigeo") * km
        ra = radius + say.read(form, "apogee", "Altitud del apogeo") * km
        el = OS.ellipse_from_apsides(rp, ra, mu, radius)
    else:
        e = say.read(form, "e", "Excentricidad")
        a = (say.read(form, "a", "Semieje") * km if mode == "ae" else
             O.radius_from_period_m(say.read(form, "period", "Periodo") * 60, mu))
        el = OS.ellipse_from_elements(a, e, mu, radius)
    if el.rp_m <= radius:
        raise ValueError("El perigeo queda bajo la superficie: la órbita choca")
    inclination = say.read(form, "inclination", "Inclinación")
    raan, argp = (say.read(form, key, label) if str(form.get(key, "")).strip() else Decimal(0)
                  for key, label in (("raan", "Nodo Ω"), ("argp", "Argumento del perigeo ω")))
    return name, mu, radius, eq_r, el, inclination, raan, argp


def state_vector(mu, el, inclination, raan, argp, nu=Decimal(0)):
    """Vector de estado ECI en la anomalía `nu` (rad); las órbitas degeneradas van por sus casos."""
    i, o, w = (Decimal(repr(math.radians(float(x)))) for x in (inclination, raan, argp))
    circular, equatorial = el.e < Decimal("1e-12"), inclination in (0, 180)
    if circular and equatorial:
        args, kw = (None, None, None), {"true_longitude_rad": o + w + nu}
    elif circular:
        args, kw = (o, None, None), {"arg_latitude_rad": w + nu}
    elif equatorial:
        args, kw = (None, None, nu), {"true_longitude_of_perigee_rad": o + w}
    else:
        args, kw = (o, w, nu), {}
    return SV.state_from_elements(mu, el.e, i, *args, a_m=el.a_m, **kw)


def solve(form: dict, say: Text = PLAIN) -> dict:
    """Los datos del formulario → resultados del motor, ya escritos, y figuras."""
    name, mu, radius, eq_r, el, inclination, raan, argp = elements(form, say)
    km = Decimal(1000)
    escape = O.escape_velocity_m_s(el.rp_m, mu)
    energy = O.specific_energy_j_kg(el.vp_m_s, el.rp_m, mu)
    out = {
        "elements": (el.a_m, el.e, mu, radius, el.period_s),
        "orientation": (el, inclination, raan, argp),
        "cards": [
            {"label": "Periodo", "value": say.fmt(el.period_s / 60, 2), "unit": "min",
             "note": f"{say.fmt(Decimal(86400) / el.period_s, 2)} vueltas/día"},
            {"label": "Semieje a", "value": say.fmt(el.a_m / km, 0), "unit": "km", "note": f"e = {say.fmt(el.e, 4)}"},
            {"label": "v en perigeo", "value": say.fmt(el.vp_m_s / km), "unit": "km/s",
             "note": f"v en apogeo {say.fmt(el.va_m_s / km)} km/s"},
            {"label": "Escape en perigeo", "value": say.fmt(escape / km), "unit": "km/s",
             "note": f"faltan {say.fmt((escape - el.vp_m_s) / km)} km/s"},
            {"label": "Energía específica", "value": say.fmt(energy / 1_000_000), "unit": "MJ/kg",
             "note": "ε = −μ/2a"},
        ],
        "steps": [
            {"title": "Radios de perigeo y apogeo",
             "text": f"rp = {say.fmt(el.rp_m / km, 1)} km · ra = {say.fmt(el.ra_m / km, 1)} km "
                     f"(R = {say.fmt(radius / km)} km)"},
            {"title": "Semieje y excentricidad",
             "text": f"a = (rp + ra)/2 = {say.fmt(el.a_m / km, 1)} km · "
                     f"e = (ra − rp)/(ra + rp) = {say.fmt(el.e, 5)}"},
            {"title": "Periodo (3.ª ley de Kepler)",
             "text": f"T = 2π·√(a³/μ) = {say.fmt(el.period_s, 1)} s = {say.fmt(el.period_s / 60, 2)} min "
                     f"(μ = {say.fmt(mu / 1_000_000_000, 4)} km³/s²)"},
            {"title": "Velocidades (vis-viva)",
             "text": f"v = √(μ·(2/r − 1/a)) → perigeo {say.fmt(el.vp_m_s / km)} km/s, "
                     f"apogeo {say.fmt(el.va_m_s / km)} km/s"},
        ],
        "j2": [], "j2_note": "J2 solo está como dato para la Tierra.",
    }
    if name == "Tierra":
        inc = Decimal(math.radians(float(inclination)).__repr__())
        rates = OS.j2_rates(el.a_m, el.e, inc, mu, eq_r, J2_EARTH)
        out["j2"] = [["Regresión del nodo dΩ/dt", f"{say.fmt(rates.raan_rate_deg_day, 4)} °/día"],
                     ["Giro del perigeo dω/dt", f"{say.fmt(rates.perigee_rate_deg_day, 4)} °/día"]]
        out["j2_note"] = "Modelo secular de primer orden en J2 = 1,08263·10⁻³."
        try:
            sso = OD.sun_synchronous_inclination(el.a_m, el.e, mu, eq_r, J2_EARTH, YEAR_S)
            out["j2_note"] = (f"Para ser sol-síncrona haría falta i ≈ "
                              f"{say.fmt(Decimal(repr(math.degrees(float(sso.inclination_rad)))), 2)}°. "
                              + out["j2_note"])
        except Exception:  # fuera del alcance de J2: no hay inclinación sol-síncrona
            out["j2_note"] = "A esta altura no hay órbita sol-síncrona. " + out["j2_note"]
    # la elipse (foco en el origen) y altitud y velocidad a lo largo de un periodo
    ellipse, altitude, speed = [], [], []
    for k in range(121):
        nu = Decimal(repr(2 * math.pi * k / 120))
        r = float(OS.state_at_true_anomaly(el.a_m, el.e, nu, mu).r_m) / 1000
        ellipse.append((dec(r * math.cos(float(nu))), dec(r * math.sin(float(nu)))))
        t = el.period_s * k / 120
        state = _state(el.a_m, el.e, mu, t)[1]
        altitude.append((dec(float(t) / 60), dec(float(state.r_m - radius) / 1000)))
        speed.append((dec(float(t) / 60), dec(float(state.v_m_s) / 1000)))
    body_r = float(radius) / 1000
    out["ellipse"] = tuple(ellipse)
    out["body"] = tuple((dec(body_r * math.cos(k / 20)), dec(body_r * math.sin(k / 20))) for k in range(127))
    out["body_name"] = name
    out["series"] = (tuple(altitude), tuple(speed))
    return out


def _state(a, e, mu, t):
    anomaly = OS.propagate_true_anomaly(a, e, Decimal(0), t, mu)
    return anomaly, OS.state_at_true_anomaly(a, e, anomaly.true_rad, mu)


def now(result: dict, fraction: float, say: Text = PLAIN) -> dict:
    """El satélite en esa fracción del periodo."""
    a, e, mu, radius, period = result["elements"]
    t = period * Decimal(repr(round(fraction, 4)))
    anomaly, state = _state(a, e, mu, t)
    nu = float(anomaly.true_rad)
    r_km = float(state.r_m) / 1000

    def degrees(rad) -> str:
        return f"{say.fmt(Decimal(repr(math.degrees(float(rad)) % 360)), 1)}°"

    return {
        "minutes": float(t) / 60,
        "point": (dec(r_km * math.cos(nu)), dec(r_km * math.sin(nu))),
        "values": [
            ["t", f"{say.fmt(t / 60, 1)} min"],
            ["M (anomalía media)", degrees(anomaly.mean_rad)],
            ["E (Kepler)", degrees(anomaly.eccentric_rad)],
            ["ν (anomalía verdadera)", degrees(anomaly.true_rad)],
            ["r", f"{say.fmt(state.r_m / 1000, 0)} km"],
            ["altitud", f"{say.fmt((state.r_m - radius) / 1000, 0)} km"],
            ["v", f"{say.fmt(state.v_m_s / 1000)} km/s"],
            ["ángulo de trayectoria γ", f"{say.fmt(state.flight_path_angle_deg, 1)}°"],
            ["r ECI (km)", " · ".join(say.fmt(x / 1000, 0) for x in state_vector(
                mu, *result["orientation"], nu=anomaly.true_rad).r_vec)],
        ],
    }


def orbit_figure(result: dict, at: dict) -> Figure:
    return Figure((Line(result["body_name"], result["body"]), Line("órbita", result["ellipse"])), marks=((*at["point"], ""),))
