# SPDX-License-Identifier: MIT
"""UI-13 «Cobertura y visibilidad»: huella, distancia, apuntamiento a GEO y traza en tierra."""

from __future__ import annotations

import math
from decimal import Decimal

from academic_core.domain.circuits.orbital import constants as C
from academic_core.domain.circuits.orbital import ground as GR
from academic_core.domain.circuits.orbital import satcom_geometry as SG
from academic_core.domain.circuits.orbital import state_vector as SV

from . import qml_orbit
from .plot import Curva, Ejes, Marcador
from .qml_orbit import _d, _read, fmt
from .qml_screen import ScreenBridge

C_KM_S = Decimal("299792.458")
_BCN = {"lat": "41.39", "lon": "2.11"}  # Barcelona, Campus Nord
EXAMPLES = {
    "LEO 780 km (Iridium)": {"h": "780", "elev": "10"},
    "MEO 20 200 km": {"h": "20200", "elev": "10"},
    "GEO": {"h": "35786", "elev": "5"},
    "Barcelona → Astra 19,2° E": {**_BCN, "geo": "19.2"},
    "Barcelona → Hispasat 30° O": {**_BCN, "geo": "-30"},
}


def _ms(km: Decimal) -> str:
    return fmt(km / C_KM_S * 1000, 2)


def ground_track(orbit: dict, turns: int = 3, samples: int = 72):
    """(longitud, latitud) de la órbita de la pestaña Órbitas, desde J2000; solo la Tierra."""
    name, mu, radius, _eq, el, inclination, raan, argp = qml_orbit.elements(orbit)
    if name != "Tierra":
        return ()
    start = qml_orbit.state_vector(mu, el, inclination, raan, argp)
    points = []
    for k in range(turns * samples + 1):
        t = el.period_s * k / samples
        st = SV.propagate_state(start.r_vec, start.v_vec, t, mu)
        g = GR.ground_track(st.r_vec, Decimal("2451545.0") + t / 86400, radius)
        points.append((_d(float(g.longitude_deg)), _d(float(g.geocentric_latitude_deg))))
    return tuple(points)


def solve(form: dict) -> dict:
    radius, km = C.EARTH_RADIUS_M, Decimal(1000)
    radius_km = radius / km
    h = _read(form, "h", "Altitud del satélite")
    elev = _read(form, "elev", "Elevación mínima")

    def footprint(angle: Decimal):
        rad = Decimal(repr(math.radians(float(angle))))
        return GR.coverage(h * km, rad, radius, C.EARTH_MU_M3_S2)

    c = footprint(elev)
    lam_deg = Decimal(repr(math.degrees(float(c.central_angle_rad))))
    edge = c.max_range_m / km
    cards = [
        {"label": "Radio de cobertura", "value": fmt(radius_km * c.central_angle_rad, 0), "unit": "km",
         "note": f"ángulo central λ = {fmt(lam_deg, 2)}°"},
        {"label": "Superficie cubierta", "value": fmt(c.area_fraction * 100, 2), "unit": "%",
         "note": "de la Tierra"},
        {"label": "Distancia al borde", "value": fmt(edge, 0), "unit": "km", "note": f"retardo {_ms(edge)} ms"},
        {"label": "Distancia en el cénit", "value": fmt(h, 0), "unit": "km", "note": f"retardo {_ms(h)} ms"},
    ]
    eta_deg = Decimal(repr(math.degrees(float(c.nadir_angle_rad))))
    steps = [
        {"title": "Ángulo nadir", "text": f"sin η = R·cos ε/(R + h) → η = {fmt(eta_deg)}°"},
        {"title": "Ángulo central",
         "text": f"λ = 90° − ε − η = {fmt(lam_deg)}° → radio de cobertura R·λ = {fmt(radius_km * c.central_angle_rad, 1)} km"},
        {"title": "Distancia oblicua", "text": f"d = √((R+h)² − R²cos²ε) − R·sin ε = {fmt(edge, 1)} km"},
    ]
    curve = tuple((Decimal(a), _d(float(footprint(Decimal(a)).max_range_m) / 1000)) for a in range(0, 90, 2))
    lat, lon = _read(form, "lat", "Latitud"), _read(form, "lon", "Longitud")
    try:
        look = SG.geostationary_look_angles(
            station_latitude_deg=lat, station_longitude_deg=lon,
            satellite_longitude_deg=_read(form, "geo", "Longitud del GEO"), body_radius_km=radius_km,
            orbit_altitude_km=SG.geostationary_radius_km() - radius_km)
        rows = [["Elevación", f"{fmt(look.elevation_deg, 2)}°"],
                ["Acimut (desde el norte, horario)", f"{fmt(look.azimuth_deg, 2)}°"],
                ["Distancia", f"{fmt(look.range_km, 0)} km · retardo {_ms(look.range_km)} ms"]]
        geo_range = str(look.range_km.quantize(Decimal(1)))
    except Exception as exc:  # no se ve: se dice, sin tumbar el resto de la pantalla
        rows, geo_range = [["Apuntamiento", str(getattr(exc, "detail", exc))]], ""
    orbit = dict(form.get("orbit") or {})
    if not str(orbit.get("inclination", "")).strip():  # «Órbitas» aún sin rellenar: su ejemplo inicial
        orbit = qml_orbit.EXAMPLES["ISS"]
    try:
        track = ground_track(orbit)
    except Exception as exc:  # una órbita mal escrita no tumba la cobertura
        track = ()
        rows = [*rows, ["Traza en tierra", str(getattr(exc, "detail", exc))]]
    return {
        "cards": cards, "steps": steps, "rows": rows, "geo_range": geo_range,
        "figure": (Ejes(etiqueta_x="elevación (°)", etiqueta_izq="distancia (km)"), (Curva("distancia", curve),)),
        "track": (Ejes(etiqueta_x="longitud (°)", etiqueta_izq="latitud (°)"),
                  (Curva("traza de 3 vueltas", track, estilo="puntos"),), (),
                  (Marcador(_d(float(lon)), _d(float(lat)), "estación"),)) if track else None,
    }


class CoverageBridge(ScreenBridge):
    examples_by_name = EXAMPLES
    solver = staticmethod(solve)
