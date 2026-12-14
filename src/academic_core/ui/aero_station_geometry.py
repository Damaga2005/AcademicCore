"""Geometría estación-satelite: alcance, componentes N/E/U, ángulos y tasas.

Capa 224: módulo extraído de aero_advanced.py por tema (ver AGENTS.md, «Module organization»).
"""

from __future__ import annotations

import math
from .aero_orbit_geometry import _central_angle_deg, _subpoint_label


def _latlon_to_unit(lat_deg, lon_deg):
    lat = math.radians(lat_deg)
    lon = math.radians(lon_deg)
    return (math.cos(lat) * math.cos(lon), math.cos(lat) * math.sin(lon),
            math.sin(lat))

def _elevation_deg(station_unit, u, radius_m, earth_radius_m=6371000.0):
    sat = [u[i] * radius_m for i in range(3)]
    st = [station_unit[i] * earth_radius_m for i in range(3)]
    rng = [sat[i] - st[i] for i in range(3)]
    norm = math.sqrt(sum(v * v for v in rng))
    if norm <= 0:
        return 90.0
    sin_el = sum(rng[i] * station_unit[i] for i in range(3)) / norm
    return math.degrees(math.asin(max(-1.0, min(1.0, sin_el))))

def _station_range_km(station_unit, u, radius_m,
                      earth_radius_m=6371000.0):
    """Alcance inclinado (km) entre la estación (unidad × R) y el
    satélite (unidad × r): |r·u − R·s|."""
    return math.sqrt(sum((u[i] * radius_m
                          - station_unit[i] * earth_radius_m) ** 2
                         for i in range(3))) / 1000.0

def _station_range_components_km(station_unit, u, radius_m,
                                 earth_radius_m=6371000.0):
    """(norte, este) del vector alcance en km (base norte/east de la
    estación); None con la estación en un polo (norte indefinido)."""
    s = station_unit
    nz = tuple((1.0 if i == 2 else 0.0) - s[2] * s[i] for i in range(3))
    nn = math.sqrt(sum(v * v for v in nz))
    if nn <= 1e-12:
        return None
    north = tuple(v / nn for v in nz)
    east = (north[1] * s[2] - north[2] * s[1],
            north[2] * s[0] - north[0] * s[2],
            north[0] * s[1] - north[1] * s[0])
    rng = tuple(u[i] * radius_m - s[i] * earth_radius_m for i in range(3))
    rn = sum(rng[i] * north[i] for i in range(3))
    re_ = sum(rng[i] * east[i] for i in range(3))
    return (rn / 1000.0, re_ / 1000.0)

def _station_north_range_km(station_unit, u, radius_m,
                            earth_radius_m=6371000.0):
    """Componente norte del alcance (km, con signo); None en un polo."""
    comp = _station_range_components_km(station_unit, u, radius_m,
                                        earth_radius_m)
    return None if comp is None else comp[0]

def _station_east_range_km(station_unit, u, radius_m,
                           earth_radius_m=6371000.0):
    """Componente este del alcance (km, con signo); None en un polo."""
    comp = _station_range_components_km(station_unit, u, radius_m,
                                        earth_radius_m)
    return None if comp is None else comp[1]

def _station_azimuth_deg(station_unit, u, radius_m,
                         earth_radius_m=6371000.0):
    """Acimut (grados [0, 360), desde el norte en sentido horario) del
    satélite visto desde la estación; None en el cenit (componente
    horizontal nula) o con la estación en un polo (norte indefinido)."""
    comp = _station_range_components_km(station_unit, u, radius_m,
                                        earth_radius_m)
    if comp is None:
        return None
    rn, re_ = comp[0] * 1000.0, comp[1] * 1000.0
    norm = _station_range_km(station_unit, u, radius_m,
                             earth_radius_m) * 1000.0
    if norm <= 0 or math.hypot(rn, re_) <= 1e-12 * norm:
        return None
    return math.degrees(math.atan2(re_, rn)) % 360.0

def _subsolar_label(sun_dir):
    """Lat/lon del punto subsolar (dirección solar normalizada);
    None con Sol nulo."""
    norm = math.sqrt(sum(v * v for v in sun_dir))
    if norm <= 0:
        return None
    return _subpoint_label(tuple(v / norm for v in sun_dir))

def _station_range_rate_km_s(station_unit, track_units, radii_m,
                             sample_step_s):
    """Velocidad radial GS media (km/s) del primer intervalo por
    muestras: (alcance1−alcance0)/Δt con alcances inclinados de las
    dos primeras muestras. None sin dos muestras/radios alineados
    o sin paso válido."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2 or len(radii_m) < 2):
        return None
    r0 = _station_range_km(station_unit, track_units[0], radii_m[0])
    r1 = _station_range_km(station_unit, track_units[1], radii_m[1])
    return (r1 - r0) / sample_step_s

def _satellite_sun_elevation_deg(u, sun_dir):
    """Elevación del Sol sobre el horizonte local de la muestra
    (grados): asin(u·s) con s unitario; None con Sol nulo."""
    ns = math.sqrt(sum(v * v for v in sun_dir))
    if ns <= 0:
        return None
    d = sum(u[i] * sun_dir[i] for i in range(3)) / ns
    return math.degrees(math.asin(max(-1.0, min(1.0, d))))

def _station_azimuth_rate_deg_s(station_unit, track_units, radii_m,
                                sample_step_s):
    """Tasa de acimut GS (°/s) por diferencia finita entre las dos
    primeras muestras (wrap a [−180, 180) en la diferencia); None
    sin dos muestras/radios, sin paso válido o con acimut
    indefinido en alguna de las dos."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2 or len(radii_m) < 2):
        return None
    az0 = _station_azimuth_deg(station_unit, track_units[0], radii_m[0])
    az1 = _station_azimuth_deg(station_unit, track_units[1], radii_m[1])
    if az0 is None or az1 is None:
        return None
    d = (az1 - az0 + 540.0) % 360.0 - 180.0
    return d / sample_step_s

def _station_elevation_rate_deg_s(station_unit, track_units, radii_m,
                                  sample_step_s):
    """Tasa de elevación GS (°/s) por diferencia finita entre las
    dos primeras muestras; None sin dos muestras/radios alineados
    o sin paso válido."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2 or len(radii_m) < 2):
        return None
    el0 = _elevation_deg(station_unit, track_units[0], radii_m[0])
    el1 = _elevation_deg(station_unit, track_units[1], radii_m[1])
    return (el1 - el0) / sample_step_s

def _horizon_margin_deg(station_unit, u, radius_m,
                        earth_radius_m=6371000.0):
    """Margen al horizonte geométrico (grados): ψ_hor−ψ con
    ψ_hor=acos(R/r) y ψ el ángulo central estación-cabeza.
    Positivo sobre el horizonte; None con r≤0."""
    if radius_m <= 0:
        return None
    psi_hor = math.degrees(math.acos(max(0.0, min(1.0,
                                                  earth_radius_m / radius_m))))
    return psi_hor - _central_angle_deg(station_unit, u)

def _central_angle_rate_deg_s(station_unit, track_units, sample_step_s):
    """Tasa del ángulo central GS (°/s) por diferencia finita entre
    las dos primeras muestras; None sin dos muestras o sin paso
    válido."""
    if sample_step_s is None or sample_step_s <= 0 or len(track_units) < 2:
        return None
    d = (_central_angle_deg(station_unit, track_units[1])
         - _central_angle_deg(station_unit, track_units[0]))
    return d / sample_step_s

def _horizon_margin_rate_deg_s(station_unit, track_units, radii_m,
                               sample_step_s):
    """Tasa del margen al horizonte (°/s) por diferencia finita
    entre las dos primeras muestras (cada una con su radio); None
    sin dos muestras/radios alineados o sin paso válido."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2 or len(radii_m) < 2):
        return None
    m0 = _horizon_margin_deg(station_unit, track_units[0], radii_m[0])
    m1 = _horizon_margin_deg(station_unit, track_units[1], radii_m[1])
    if m0 is None or m1 is None:
        return None
    return (m1 - m0) / sample_step_s

def _station_horizontal_distance_km(station_unit, u, radius_m,
                                    earth_radius_m=6371000.0):
    """Distancia horizontal (km) estación-cabeza: norma de las
    componentes norte/este del vector alcance (0 en el cenit);
    None con la estación en un polo (norte indefinido)."""
    comp = _station_range_components_km(station_unit, u, radius_m,
                                        earth_radius_m)
    if comp is None:
        return None
    return math.hypot(comp[0], comp[1])

def _station_zenith_angle_deg(station_unit, u, radius_m,
                              earth_radius_m=6371000.0):
    """Ángulo cenital (grados) de la cabeza desde la estación:
    90° − elevación."""
    return 90.0 - _elevation_deg(station_unit, u, radius_m,
                                 earth_radius_m)

def _station_vertical_range_km(station_unit, u, radius_m,
                               earth_radius_m=6371000.0):
    """Componente vertical del alcance (km) a lo largo de la
    vertical local de la estación: (r·(u·s) − R)/1000. Cero a la
    altura de la estación; negativa bajo su plano tangente."""
    d = sum(u[i] * station_unit[i] for i in range(3))
    return (radius_m * d - earth_radius_m) / 1000.0

def _station_north_rate_km_s(station_unit, track_units, radii_m,
                             sample_step_s):
    """Tasa de la componente norte del alcance (km/s) por
    diferencia finita entre las dos primeras muestras; None sin
    dos muestras/radios, sin paso válido o en un polo."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2 or len(radii_m) < 2):
        return None
    c0 = _station_range_components_km(station_unit, track_units[0],
                                      radii_m[0])
    c1 = _station_range_components_km(station_unit, track_units[1],
                                      radii_m[1])
    if c0 is None or c1 is None:
        return None
    return (c1[0] - c0[0]) / sample_step_s

def _station_east_rate_km_s(station_unit, track_units, radii_m,
                            sample_step_s):
    """Tasa de la componente este del alcance (km/s) por
    diferencia finita entre las dos primeras muestras; None sin
    dos muestras/radios, sin paso válido o en un polo."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2 or len(radii_m) < 2):
        return None
    c0 = _station_range_components_km(station_unit, track_units[0],
                                      radii_m[0])
    c1 = _station_range_components_km(station_unit, track_units[1],
                                      radii_m[1])
    if c0 is None or c1 is None:
        return None
    return (c1[1] - c0[1]) / sample_step_s

def _station_vertical_rate_km_s(station_unit, track_units, radii_m,
                                sample_step_s):
    """Tasa de la componente vertical del alcance (km/s) por
    diferencia finita entre las dos primeras muestras; None sin
    dos muestras/radios alineados o sin paso válido."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2 or len(radii_m) < 2):
        return None
    v0 = _station_vertical_range_km(station_unit, track_units[0],
                                    radii_m[0])
    v1 = _station_vertical_range_km(station_unit, track_units[1],
                                    radii_m[1])
    return (v1 - v0) / sample_step_s

def _solar_zenith_angle_deg(u, sun_dir):
    """Cenit solar en la muestra (grados): ángulo entre la
    dirección de la muestra y el Sol; None con Sol nulo."""
    ns = math.sqrt(sum(v * v for v in sun_dir))
    if ns <= 0:
        return None
    d = sum(u[i] * sun_dir[i] for i in range(3)) / ns
    return math.degrees(math.acos(max(-1.0, min(1.0, d))))

def _position_vector_km(u, radius_m):
    """Vector posición (km) de una muestra: r·u/1000."""
    return tuple(u[i] * radius_m / 1000.0 for i in range(3))

def _range_vector_km(station_unit, u, radius_m,
                     earth_radius_m=6371000.0):
    """Vector alcance (km) estación→muestra:
    r·u − R·s (todo en km)."""
    return tuple((u[i] * radius_m - station_unit[i] * earth_radius_m)
                 / 1000.0 for i in range(3))

def _station_direction_from_head(station_unit, u, radius_m,
                                 earth_radius_m=6371000.0):
    """Dirección unitaria cabeza→estación: (R·s−r·u)/|R·s−r·u|;
    None si el vector es nulo (satélite en el punto de la
    estación)."""
    v = [station_unit[i] * earth_radius_m - u[i] * radius_m
         for i in range(3)]
    norm = math.sqrt(sum(x * x for x in v))
    if norm <= 0:
        return None
    return tuple(x / norm for x in v)

def _station_direction_rate(station_unit, track_units, radii_m,
                            sample_step_s):
    """Tasa de la dirección a la estación (1/s) por diferencia
    finita entre las dos primeras muestras; None sin dos
    muestras/radios, sin paso válido o con dirección indefinida
    en alguna de las dos."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2 or len(radii_m) < 2):
        return None
    d0 = _station_direction_from_head(station_unit, track_units[0],
                                      radii_m[0])
    d1 = _station_direction_from_head(station_unit, track_units[1],
                                      radii_m[1])
    if d0 is None or d1 is None:
        return None
    return tuple((d1[i] - d0[i]) / sample_step_s for i in range(3))

def _range_vector_rate_km_s(station_unit, track_units, radii_m,
                            sample_step_s):
    """Tasa del vector alcance (km/s) por diferencia finita entre
    las dos primeras muestras; None sin dos muestras/radios
    alineados o sin paso válido. Con la estación fija en el marco
    coincide con el vector velocidad por cuerda."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2 or len(radii_m) < 2):
        return None
    r0 = _range_vector_km(station_unit, track_units[0], radii_m[0])
    r1 = _range_vector_km(station_unit, track_units[1], radii_m[1])
    return tuple((r1[i] - r0[i]) / sample_step_s for i in range(3))

def _station_sun_angle_deg(station_unit, sun_dir):
    """Ángulo (grados) estación-Sol: acos(s·ŝ); None con Sol nulo."""
    ns = math.sqrt(sum(v * v for v in sun_dir))
    if ns <= 0:
        return None
    d = sum(station_unit[i] * sun_dir[i] for i in range(3)) / ns
    return math.degrees(math.acos(max(-1.0, min(1.0, d))))

def _head_station_sun_angle_deg(station_unit, u, radius_m, sun_dir,
                                earth_radius_m=6371000.0):
    """Ángulo (grados) en la cabeza entre la dirección a la
    estación y el Sol; None sin dirección a la estación o con
    Sol nulo."""
    direction = _station_direction_from_head(station_unit, u, radius_m,
                                             earth_radius_m)
    ns = math.sqrt(sum(v * v for v in sun_dir))
    if direction is None or ns <= 0:
        return None
    d = sum(direction[i] * sun_dir[i] for i in range(3)) / ns
    return math.degrees(math.acos(max(-1.0, min(1.0, d))))

def _station_direction_from_head_azimuth_deg(station_unit, u, radius_m,
                                             earth_radius_m=6371000.0):
    """Acimut (grados [0, 360), desde el norte horario en la
    cabeza) de la estación vista desde la muestra; None sin
    dirección a la estación, en el polo de la muestra o nadir/
    cenit (componente horizontal nula)."""
    direction = _station_direction_from_head(station_unit, u, radius_m,
                                             earth_radius_m)
    if direction is None:
        return None
    nz = tuple((1.0 if i == 2 else 0.0) - u[2] * u[i] for i in range(3))
    nn = math.sqrt(sum(v * v for v in nz))
    if nn <= 1e-12:
        return None
    north = tuple(v / nn for v in nz)
    east = (north[1] * u[2] - north[2] * u[1],
            north[2] * u[0] - north[0] * u[2],
            north[0] * u[1] - north[1] * u[0])
    hn = sum(direction[i] * north[i] for i in range(3))
    he = sum(direction[i] * east[i] for i in range(3))
    if math.hypot(hn, he) <= 1e-12:
        return None
    return math.degrees(math.atan2(he, hn)) % 360.0

def _station_direction_from_head_elevation_deg(station_unit, u, radius_m,
                                               earth_radius_m=6371000.0):
    """Elevación (grados) de la estación sobre el horizonte local
    de la muestra: asin(dir·u); None sin dirección a la estación."""
    direction = _station_direction_from_head(station_unit, u, radius_m,
                                             earth_radius_m)
    if direction is None:
        return None
    d = sum(direction[i] * u[i] for i in range(3))
    return math.degrees(math.asin(max(-1.0, min(1.0, d))))

def _station_direction_from_head_azimuth_rate_deg_s(station_unit,
                                                    track_units, radii_m,
                                                    sample_step_s):
    """Tasa del acimut de la estación desde la cabeza (°/s) por
    diferencia finita entre las dos primeras muestras (wrap a
    [−180, 180)); None sin dos muestras/radios, sin paso válido
    o con acimut indefinido en alguna de las dos."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2 or len(radii_m) < 2):
        return None
    a0 = _station_direction_from_head_azimuth_deg(
        station_unit, track_units[0], radii_m[0])
    a1 = _station_direction_from_head_azimuth_deg(
        station_unit, track_units[1], radii_m[1])
    if a0 is None or a1 is None:
        return None
    return ((a1 - a0 + 540.0) % 360.0 - 180.0) / sample_step_s

def _station_direction_from_head_elevation_rate_deg_s(station_unit,
                                                      track_units,
                                                      radii_m,
                                                      sample_step_s):
    """Tasa de la elevación de la estación desde la cabeza (°/s)
    por diferencia finita entre las dos primeras muestras; None
    sin dos muestras/radios alineados o sin paso válido."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2 or len(radii_m) < 2):
        return None
    e0 = _station_direction_from_head_elevation_deg(
        station_unit, track_units[0], radii_m[0])
    e1 = _station_direction_from_head_elevation_deg(
        station_unit, track_units[1], radii_m[1])
    if e0 is None or e1 is None:
        return None
    return (e1 - e0) / sample_step_s
