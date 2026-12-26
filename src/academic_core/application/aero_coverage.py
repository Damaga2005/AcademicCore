# SPDX-License-Identifier: MIT
"""«Cobertura y visibilidad»: huella, distancia, apuntamiento a un GEO y traza en tierra."""

from __future__ import annotations

import math
from decimal import Decimal

from academic_core.application import aero_orbits
from academic_core.application.aero_text import PLAIN, Figure, Line, Text, dec
from academic_core.domain.circuits.orbital import constants as C
from academic_core.domain.circuits.orbital import ground as GR
from academic_core.domain.circuits.orbital import satcom_geometry as SG
from academic_core.domain.circuits.orbital import state_vector as SV

C_KM_S = Decimal("299792.458")
_BCN = {"lat": "41.39", "lon": "2.11"}  # Barcelona, Campus Nord
EXAMPLES = {
    "LEO 780 km (Iridium)": {"h": "780", "elev": "10"},
    "MEO 20 200 km": {"h": "20200", "elev": "10"},
    "GEO": {"h": "35786", "elev": "5"},
    "Barcelona → Astra 19,2° E": {**_BCN, "geo": "19.2"},
    "Barcelona → Hispasat 30° O": {**_BCN, "geo": "-30"},
}


def _ms(say: Text, km: Decimal) -> str:
    return say.fmt(km / C_KM_S * 1000, 2)


def ground_track(orbit: dict, say: Text = PLAIN, turns: int = 3, samples: int = 72):
    """(longitud, latitud) de la órbita de la pestaña Órbitas, desde J2000; solo la Tierra."""
    name, mu, radius, _eq, el, inclination, raan, argp = aero_orbits.elements(orbit, say)
    if name != "Tierra":
        return ()
    start = aero_orbits.state_vector(mu, el, inclination, raan, argp)
    points = []
    for k in range(turns * samples + 1):
        t = el.period_s * k / samples
        st = SV.propagate_state(start.r_vec, start.v_vec, t, mu)
        g = GR.ground_track(st.r_vec, Decimal("2451545.0") + t / 86400, radius)
        points.append((dec(float(g.longitude_deg)), dec(float(g.geocentric_latitude_deg))))
    return tuple(points)


def solve(form: dict, say: Text = PLAIN) -> dict:
    radius, km = C.EARTH_RADIUS_M, Decimal(1000)
    radius_km = radius / km
    h = say.read(form, "h", "Altitud del satélite")
    elev = say.read(form, "elev", "Elevación mínima")

    def footprint(angle: Decimal):
        rad = Decimal(repr(math.radians(float(angle))))
        return GR.coverage(h * km, rad, radius, C.EARTH_MU_M3_S2)

    c = footprint(elev)
    lam_deg = Decimal(repr(math.degrees(float(c.central_angle_rad))))
    edge = c.max_range_m / km
    cards = [
        {"label": "Radio de cobertura", "value": say.fmt(radius_km * c.central_angle_rad, 0), "unit": "km",
         "note": f"ángulo central λ = {say.fmt(lam_deg, 2)}°"},
        {"label": "Superficie cubierta", "value": say.fmt(c.area_fraction * 100, 2), "unit": "%",
         "note": "de la Tierra"},
        {"label": "Distancia al borde", "value": say.fmt(edge, 0), "unit": "km", "note": f"retardo {_ms(say, edge)} ms"},
        {"label": "Distancia en el cénit", "value": say.fmt(h, 0), "unit": "km", "note": f"retardo {_ms(say, h)} ms"},
    ]
    eta_deg = Decimal(repr(math.degrees(float(c.nadir_angle_rad))))
    steps = [
        {"title": "Ángulo nadir", "text": f"sin η = R·cos ε/(R + h) → η = {say.fmt(eta_deg)}°"},
        {"title": "Ángulo central",
         "text": f"λ = 90° − ε − η = {say.fmt(lam_deg)}° → radio de cobertura R·λ = {say.fmt(radius_km * c.central_angle_rad, 1)} km"},
        {"title": "Distancia oblicua", "text": f"d = √((R+h)² − R²cos²ε) − R·sin ε = {say.fmt(edge, 1)} km"},
    ]
    curve = tuple((Decimal(a), dec(float(footprint(Decimal(a)).max_range_m) / 1000)) for a in range(0, 90, 2))
    lat, lon = say.read(form, "lat", "Latitud"), say.read(form, "lon", "Longitud")
    try:
        look = SG.geostationary_look_angles(
            station_latitude_deg=lat, station_longitude_deg=lon,
            satellite_longitude_deg=say.read(form, "geo", "Longitud del GEO"), body_radius_km=radius_km,
            orbit_altitude_km=SG.geostationary_radius_km() - radius_km)
        rows = [["Elevación", f"{say.fmt(look.elevation_deg, 2)}°"],
                ["Acimut (desde el norte, horario)", f"{say.fmt(look.azimuth_deg, 2)}°"],
                ["Distancia", f"{say.fmt(look.range_km, 0)} km · retardo {_ms(say, look.range_km)} ms"]]
        geo_range = str(look.range_km.quantize(Decimal(1)))
    except Exception as exc:  # no se ve: se dice, sin tumbar el resto de la pantalla
        rows, geo_range = [["Apuntamiento", str(getattr(exc, "detail", exc))]], ""
    orbit = dict(form.get("orbit") or {})
    if not str(orbit.get("inclination", "")).strip():  # «Órbitas» aún sin rellenar: su ejemplo inicial
        orbit = aero_orbits.EXAMPLES["ISS"]
    try:
        track = ground_track(orbit, say)
    except Exception as exc:  # una órbita mal escrita no tumba la cobertura
        track = ()
        rows = [*rows, ["Traza en tierra", str(getattr(exc, "detail", exc))]]
    return {
        "cards": cards, "steps": steps, "rows": rows, "geo_range": geo_range,
        "figure": Figure((Line("distancia", curve),), "elevación (°)", "distancia (km)"),
        "track": Figure((Line("traza de 3 vueltas", track, "puntos"),), "longitud (°)", "latitud (°)",
                        ((dec(float(lon)), dec(float(lat)), "estación"),)) if track else None,
    }
