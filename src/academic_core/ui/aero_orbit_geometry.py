"""Geometría orbital pura: nodos, anomalías, elementos Kepler y energías por muestras.

Capa 224: módulo extraído de aero_advanced.py por tema (ver AGENTS.md, «Module organization»).
"""

from __future__ import annotations

import math


def _angular_cos(a, b):
    return sum(a[i] * b[i] for i in range(3))

def _slerp_unit(u, v, f):
    dot = max(-1.0, min(1.0, _angular_cos(u, v)))
    omega = math.acos(dot)
    if omega < 1e-12:
        return u
    so = math.sin(omega)
    a = math.sin((1.0 - f) * omega) / so
    b = math.sin(f * omega) / so
    return tuple(a * u[i] + b * v[i] for i in range(3))

def _orbit_plane_points(track_units, segments=36):
    """Círculo del plano orbital definido por los dos primeros puntos
    no colineales de la trayectoria (base ortonormal u0, e2)."""
    if len(track_units) < 2:
        return []
    u0 = track_units[0]
    other = None
    for u in track_units[1:]:
        d = _angular_cos(u0, u)
        cross = (u0[1] * u[2] - u0[2] * u[1], u0[2] * u[0] - u0[0] * u[2],
                 u0[0] * u[1] - u0[1] * u[0])
        if sum(v * v for v in cross) > 1e-18:
            other = u
            break
    if other is None:
        return []
    d = _angular_cos(u0, other)
    e2 = tuple(other[i] - d * u0[i] for i in range(3))
    n2 = math.sqrt(sum(v * v for v in e2))
    if n2 <= 0:
        return []
    e2 = tuple(v / n2 for v in e2)
    pts = []
    for k in range(segments + 1):
        t = math.radians(360.0 * k / segments)
        pts.append(tuple(math.cos(t) * u0[i] + math.sin(t) * e2[i]
                         for i in range(3)))
    return pts

def _solar_declination_deg(sun_dir):
    z = max(-1.0, min(1.0, sun_dir[2]))
    return math.degrees(math.asin(z))

def _next_pass_line(visibility_windows):
    """Línea de resumen del próximo pase GS sobre la trayectoria."""
    for t0, t1, _tp, _elev, _n in visibility_windows:
        if t1 > 0:
            if t0 <= 0:
                return f"Próximo pase GS: en curso hasta {t1:.0f} s"
            return f"Próximo pase GS: en {t0:.0f} s"
    return "Próximo pase GS: sin pases"

def _subpoint_label(u):
    """Lat/lon del subpunto de una dirección unitaria, formateados."""
    lat = math.degrees(math.asin(max(-1.0, min(1.0, u[2]))))
    lon = math.degrees(math.atan2(u[1], u[0]))
    ns = "N" if lat >= 0 else "S"
    eo = "E" if lon >= 0 else "O"
    return f"{abs(lat):.1f}° {ns}, {abs(lon):.1f}° {eo}"

def _head_tangent(track_units):
    """Tangente unitaria en la cabeza perpendicular al radio (primer
    par de muestras no degenerado), o None si no hay trayectoria."""
    if len(track_units) < 2:
        return None
    u0 = track_units[0]
    for u1 in track_units[1:]:
        diff = tuple(u1[i] - u0[i] for i in range(3))
        d = sum(diff[i] * u0[i] for i in range(3))
        tang = tuple(diff[i] - d * u0[i] for i in range(3))
        norm = math.sqrt(sum(v * v for v in tang))
        if norm > 1e-12:
            return tuple(v / norm for v in tang)
    return None

def _ascending_node_unit(track_units):
    """Primer nodo ascendente (z: − → ≥0) de la trayectoria unitaria,
    refinado por bisección sobre slerp; None si no hay cruce."""
    return _equator_crossing_unit(track_units, True)

def _head_altitude_speed(track_units, radii_m, step_s,
                         earth_radius_m=6371000.0):
    """(altitud_km, velocidad-cuerda_km/s) de la cabeza; la velocidad
    es la cuerda entre las dos primeras muestras dividida por el paso
    (None si no hay paso conocido o menos de 2 muestras)."""
    if not track_units or not radii_m:
        return None
    alt_km = (radii_m[0] - earth_radius_m) / 1000.0
    if step_s is None or len(track_units) < 2:
        return (alt_km, None)
    p0 = [track_units[0][i] * radii_m[0] for i in range(3)]
    p1 = [track_units[1][i] * radii_m[1] for i in range(3)]
    chord = math.sqrt(sum((p1[i] - p0[i]) ** 2 for i in range(3)))
    return (alt_km, chord / step_s / 1000.0)

def _equator_crossing_unit(track_units, ascending=True):
    """Primer cruce ecuatorial ascendente (z: −→≥0) o descendente
    (z: +→≤0), refinado por bisección sobre slerp; None si no hay."""
    for i in range(len(track_units) - 1):
        z0, z1 = track_units[i][2], track_units[i + 1][2]
        crosses = (z0 < 0.0 <= z1) if ascending else (z0 > 0.0 >= z1)
        if not crosses:
            continue
        lo_f, hi_f = 0.0, 1.0
        for _ in range(80):
            mid = 0.5 * (lo_f + hi_f)
            zm = _slerp_unit(track_units[i], track_units[i + 1], mid)[2]
            if ascending:
                if zm < 0:
                    lo_f = mid
                else:
                    hi_f = mid
            else:
                if zm > 0:
                    lo_f = mid
                else:
                    hi_f = mid
        return _slerp_unit(track_units[i], track_units[i + 1],
                           0.5 * (lo_f + hi_f))
    return None

def _vertex_latitude(track_units):
    """Latitud extrema (vértice) de la trayectoria: muestra de máximo
    |z| refinada por búsqueda ternaria sobre slerp entre sus vecinos.
    Devuelve (punto, latitud_grados) o None sin muestras."""
    if not track_units:
        return None
    m = max(range(len(track_units)), key=lambda i: abs(track_units[i][2]))
    if m == 0 or m == len(track_units) - 1:
        pt = track_units[m]
        return pt, math.degrees(math.asin(max(-1.0, min(1.0, pt[2]))))
    sign = 1.0 if track_units[m][2] >= 0 else -1.0
    lo_f, hi_f = 0.0, 1.0
    for _ in range(80):
        f1 = lo_f + (hi_f - lo_f) / 3.0
        f2 = hi_f - (hi_f - lo_f) / 3.0
        z1 = _slerp_unit(track_units[m - 1], track_units[m + 1], f1)[2] * sign
        z2 = _slerp_unit(track_units[m - 1], track_units[m + 1], f2)[2] * sign
        if z1 < z2:
            lo_f = f1
        else:
            hi_f = f2
    pt = _slerp_unit(track_units[m - 1], track_units[m + 1],
                     0.5 * (lo_f + hi_f))
    return pt, math.degrees(math.asin(max(-1.0, min(1.0, pt[2]))))

def _orbit_period_s(track_units, sample_step_s):
    """Periodo estimado desde el paso angular medio entre muestras
    consecutivas (None sin paso o con <2 muestras)."""
    if sample_step_s is None or len(track_units) < 2:
        return None
    angles = []
    for a, b in zip(track_units, track_units[1:]):
        angles.append(math.acos(max(-1.0, min(1.0, _angular_cos(a, b)))))
    mean_angle = sum(angles) / len(angles)
    if mean_angle <= 0:
        return None
    return 2.0 * math.pi * sample_step_s / mean_angle

def _node_basis(track_units):
    """(nodo ascendente, e2 prograde en el plano orbital) o None.
    e2 sale de la componente en el plano de la diferencia del par de
    muestras que cruza el nodo (orientación prograde, no especular)."""
    node = _ascending_node_unit(track_units)
    if node is None or not track_units:
        return None
    pair = None
    for i in range(len(track_units) - 1):
        if track_units[i][2] < 0.0 <= track_units[i + 1][2]:
            pair = i
            break
    if pair is None:
        return None
    diff = tuple(track_units[pair + 1][i] - track_units[pair][i]
                 for i in range(3))
    d = sum(diff[i] * node[i] for i in range(3))
    cand = tuple(diff[i] - d * node[i] for i in range(3))
    norm = math.sqrt(sum(v * v for v in cand))
    if norm <= 1e-12:
        return None
    return node, tuple(v / norm for v in cand)

def _argument_of_latitude(track_units):
    """Argumento de latitud de la cabeza (grados [0,360)) desde el nodo
    ascendente dentro del plano orbital; None sin nodo o sin plano."""
    basis = _node_basis(track_units)
    if basis is None:
        return None
    node, e2 = basis
    head = track_units[0]
    return math.degrees(math.atan2(_angular_cos(head, e2),
                                   _angular_cos(head, node))) % 360.0

def _perigee_angles_deg(track_units, radii_m):
    """(ω, ν) en grados [0, 360) estimados desde las muestras: ω desde
    el nodo ascendente hasta la muestra de radio mínimo (perigeo por
    muestras) y ν desde ahí hasta la cabeza, prograde en el plano
    (ν con la perpendicular n×p). Identidad algebraica: ω+ν ≡ u.
    None sin base/normal o con radios desalineados."""
    if not track_units or len(radii_m) < len(track_units):
        return None
    basis = _node_basis(track_units)
    normal = _orbit_normal(track_units)
    if basis is None or normal is None:
        return None
    node, e2 = basis
    p = track_units[min(range(len(track_units)),
                        key=lambda k: radii_m[k])]
    omega = math.degrees(math.atan2(_angular_cos(p, e2),
                                    _angular_cos(p, node))) % 360.0
    q = (normal[1] * p[2] - normal[2] * p[1],
         normal[2] * p[0] - normal[0] * p[2],
         normal[0] * p[1] - normal[1] * p[0])
    head = track_units[0]
    nu = math.degrees(math.atan2(_angular_cos(head, q),
                                 _angular_cos(head, p))) % 360.0
    return (omega, nu)

def _orbit_normal(track_units):
    """Normal del plano orbital (primer par no colineal, orientada al
    movimiento), o None sin par válido."""
    for i in range(len(track_units) - 1):
        a, b = track_units[i], track_units[i + 1]
        c = (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2],
             a[0] * b[1] - a[1] * b[0])
        norm = math.sqrt(sum(v * v for v in c))
        if norm > 1e-12:
            return tuple(v / norm for v in c)
    return None

def _inclination_deg(track_units):
    """Inclinación del plano orbital en grados [0, 180], o None."""
    normal = _orbit_normal(track_units)
    if normal is None:
        return None
    return math.degrees(math.acos(max(-1.0, min(1.0, normal[2]))))

def _altitude_extremes(radii_m, earth_radius_m=6371000.0):
    """(perigeo_km, apogeo_km, excentricidad) desde los radios de la
    trayectoria: e = (rmax−rmin)/(rmax+rmin); None sin muestras."""
    if not radii_m:
        return None
    rmin, rmax = min(radii_m), max(radii_m)
    ecc = (rmax - rmin) / (rmax + rmin) if (rmax + rmin) > 0 else 0.0
    return ((rmin - earth_radius_m) / 1000.0,
            (rmax - earth_radius_m) / 1000.0, ecc)

def _beta_angle_deg(sun_dir, track_units):
    """Ángulo beta orbital en grados: asin(n·s) con n la normal del
    plano orientada al movimiento y s el Sol unitario (positivo con
    el Sol al norte del plano); None sin plano o sin Sol."""
    normal = _orbit_normal(track_units)
    if normal is None:
        return None
    norm_s = math.sqrt(sum(v * v for v in sun_dir))
    if norm_s <= 0:
        return None
    d = sum(normal[i] * sun_dir[i] for i in range(3)) / norm_s
    return math.degrees(math.asin(max(-1.0, min(1.0, d))))

def _raan_deg(track_units):
    """Ascensión recta del nodo ascendente, atan2(ny, nx) en [0, 360);
    None sin cruce ascendente."""
    node = _ascending_node_unit(track_units)
    if node is None:
        return None
    return math.degrees(math.atan2(node[1], node[0])) % 360.0

def _track_arc_length_km(track_units, radii_m):
    """Longitud (km) de la trayectoria por muestras: suma de las
    cuerdas |r_{i+1}u_{i+1} − r_i u_i| entre muestras consecutivas.
    None sin muestras o con radios desalineados; 0,0 con una."""
    if not track_units or len(radii_m) < len(track_units):
        return None
    total = 0.0
    for i in range(len(track_units) - 1):
        total += math.sqrt(sum(
            (track_units[i + 1][k] * radii_m[i + 1]
             - track_units[i][k] * radii_m[i]) ** 2
            for k in range(3)))
    return total / 1000.0

def _semimajor_axis_km(radii_m):
    """Semieje aproximado (km) desde los radios extremos por muestras:
    (rmin+rmax)/2; None sin muestras. Exacto si el perigeo y el
    apogeo están entre las muestras."""
    if not radii_m:
        return None
    return (min(radii_m) + max(radii_m)) / 2.0 / 1000.0

def _time_to_ascending_node_s(track_units, sample_step_s):
    """Segundos estimados hasta el próximo nodo ascendente suponiendo
    tasa angular media uniforme: ((360−u) mod 360)/360 · periodo.
    Estimación por muestras, no predicción de efemérides; None sin
    argumento de latitud o sin periodo."""
    u = _argument_of_latitude(track_units)
    period = _orbit_period_s(track_units, sample_step_s)
    if u is None or period is None:
        return None
    return ((360.0 - u) % 360.0) / 360.0 * period

def _head_angular_momentum_km2s(track_units, radii_m, sample_step_s):
    """|h| específico de la cabeza en km²/s desde la primera cuerda:
    |p0×p1|/Δt con p_i = r_i·u_i (Δt = paso de muestra conocido).
    None sin dos muestras/radios alineados o sin paso válido."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2 or len(radii_m) < 2):
        return None
    p0 = [track_units[0][i] * radii_m[0] for i in range(3)]
    p1 = [track_units[1][i] * radii_m[1] for i in range(3)]
    cx = p0[1] * p1[2] - p0[2] * p1[1]
    cy = p0[2] * p1[0] - p0[0] * p1[2]
    cz = p0[0] * p1[1] - p0[1] * p1[0]
    return math.sqrt(cx * cx + cy * cy + cz * cz) / sample_step_s / 1e6

def _eccentric_anomaly_from_nu_deg(nu_deg, ecc):
    """E (grados [0, 360)) desde ν y e:
    E=atan2(√(1−e²)·sinν, e+cosν)."""
    nu = math.radians(nu_deg)
    return math.degrees(math.atan2(
        math.sqrt(max(0.0, 1.0 - ecc * ecc)) * math.sin(nu),
        ecc + math.cos(nu))) % 360.0

def _mean_anomaly_from_nu_deg(nu_deg, ecc):
    """M (grados [0, 360)) desde ν y e: E=atan2(√(1−e²)·sinν, e+cosν)
    y M=E−e·sinE."""
    e_anom = math.radians(_eccentric_anomaly_from_nu_deg(nu_deg, ecc))
    return math.degrees(e_anom - ecc * math.sin(e_anom)) % 360.0

def _eccentric_anomaly_deg(track_units, radii_m):
    """Anomalía excéntrica de la cabeza (grados [0, 360)) desde ν por
    muestras y e por extremos; None si faltan los ángulos de
    perigeo o los radios."""
    pa = _perigee_angles_deg(track_units, radii_m)
    ext = _altitude_extremes(radii_m)
    if pa is None or ext is None:
        return None
    return _eccentric_anomaly_from_nu_deg(pa[1], ext[2])

def _mean_anomaly_deg(track_units, radii_m):
    """Anomalía media de la cabeza (grados [0, 360)) desde ν por
    muestras y e por extremos: E=atan2(√(1−e²)·sinν, e+cosν) y
    M=E−e·sinE. None si faltan los ángulos de perigeo o los radios."""
    pa = _perigee_angles_deg(track_units, radii_m)
    ext = _altitude_extremes(radii_m)
    if pa is None or ext is None:
        return None
    return _mean_anomaly_from_nu_deg(pa[1], ext[2])

def _mean_anomaly_rate_deg_s(track_units, radii_m, sample_step_s):
    """Tasa de anomalía media (°/s) por diferencia finita entre las
    dos primeras muestras, con el perigeo por muestras, la normal y
    e por extremos fijos (wrap a [−180, 180) en la diferencia de M).
    None sin dos muestras alineadas, sin normal/extremos o sin
    paso válido."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2 or len(radii_m) < 2):
        return None
    normal = _orbit_normal(track_units)
    ext = _altitude_extremes(radii_m)
    if normal is None or ext is None:
        return None
    n = min(len(track_units), len(radii_m))
    p = track_units[min(range(n), key=lambda k: radii_m[k])]
    q = (normal[1] * p[2] - normal[2] * p[1],
         normal[2] * p[0] - normal[0] * p[2],
         normal[0] * p[1] - normal[1] * p[0])

    def nu(u):
        return math.degrees(math.atan2(_angular_cos(u, q),
                                       _angular_cos(u, p))) % 360.0

    m0 = _mean_anomaly_from_nu_deg(nu(track_units[0]), ext[2])
    m1 = _mean_anomaly_from_nu_deg(nu(track_units[1]), ext[2])
    d = (m1 - m0 + 540.0) % 360.0 - 180.0
    return d / sample_step_s

def _revolutions_per_day(track_units, sample_step_s):
    """Revoluciones por día desde el periodo medio por muestras:
    86400/periodo; None sin periodo."""
    period = _orbit_period_s(track_units, sample_step_s)
    if period is None:
        return None
    return 86400.0 / period

def _time_since_perigee_s(track_units, radii_m, sample_step_s):
    """Segundos estimados desde el último perigeo suponiendo tasa
    angular media uniforme: (M mod 360)/360 · periodo. Estimación
    por muestras; None sin anomalía media o sin periodo."""
    mean_anom = _mean_anomaly_deg(track_units, radii_m)
    period = _orbit_period_s(track_units, sample_step_s)
    if mean_anom is None or period is None:
        return None
    return (mean_anom % 360.0) / 360.0 * period

def _time_to_descending_node_s(track_units, sample_step_s):
    """Segundos estimados hasta el próximo nodo descendente con
    tasa angular media uniforme: ((180−u) mod 360)/360 · periodo.
    Estimación por muestras; None sin argumento de latitud o
    sin periodo."""
    u = _argument_of_latitude(track_units)
    period = _orbit_period_s(track_units, sample_step_s)
    if u is None or period is None:
        return None
    return ((180.0 - u) % 360.0) / 360.0 * period

def _time_to_perigee_s(track_units, radii_m, sample_step_s):
    """Segundos estimados hasta el próximo perigeo: (periodo −
    tiempo desde el último perigeo) mod periodo, con la misma
    estimación por muestras; None si falta alguno de los dos."""
    since = _time_since_perigee_s(track_units, radii_m, sample_step_s)
    period = _orbit_period_s(track_units, sample_step_s)
    if since is None or period is None:
        return None
    return (period - since) % period

def _time_to_apogee_s(track_units, radii_m, sample_step_s):
    """Segundos estimados hasta el próximo apogeo con tasa angular
    media uniforme: ((180−M) mod 360)/360 · periodo. Estimación por
    muestras; None sin anomalía media o sin periodo."""
    mean_anom = _mean_anomaly_deg(track_units, radii_m)
    period = _orbit_period_s(track_units, sample_step_s)
    if mean_anom is None or period is None:
        return None
    return ((180.0 - mean_anom) % 360.0) / 360.0 * period

def _time_since_apogee_s(track_units, radii_m, sample_step_s):
    """Segundos estimados desde el último apogeo con tasa angular
    media uniforme: ((M−180) mod 360)/360 · periodo. Estimación por
    muestras; None sin anomalía media o sin periodo."""
    mean_anom = _mean_anomaly_deg(track_units, radii_m)
    period = _orbit_period_s(track_units, sample_step_s)
    if mean_anom is None or period is None:
        return None
    return ((mean_anom - 180.0) % 360.0) / 360.0 * period

def _flight_path_angle_deg(track_units, radii_m):
    """Ángulo de vuelo por cuerda (grados) de la primera muestra:
    asin((v·u0)/|v|) con v=p1−p0 la cuerda del primer intervalo.
    Es la dirección media del intervalo (en circular constante
    vale −Δ/2, no la instantánea 0); None sin dos muestras
    alineadas o con cuerda nula."""
    if len(track_units) < 2 or len(radii_m) < 2:
        return None
    p0 = [track_units[0][i] * radii_m[0] for i in range(3)]
    p1 = [track_units[1][i] * radii_m[1] for i in range(3)]
    v = [p1[i] - p0[i] for i in range(3)]
    norm = math.sqrt(sum(x * x for x in v))
    if norm <= 0:
        return None
    d = sum(v[i] * track_units[0][i] for i in range(3)) / norm
    return math.degrees(math.asin(max(-1.0, min(1.0, d))))

def _head_radial_transverse_km_s(track_units, radii_m, sample_step_s):
    """(v_r, v_t) en km/s por cuerda del primer intervalo: componentes
    de v=p1−p0 paralela/perpendicular a u0 divididas por el paso.
    Dirección media del intervalo, como el ángulo de vuelo por
    cuerda; None sin dos muestras/radios o sin paso válido."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2 or len(radii_m) < 2):
        return None
    p0 = [track_units[0][i] * radii_m[0] for i in range(3)]
    p1 = [track_units[1][i] * radii_m[1] for i in range(3)]
    v = [p1[i] - p0[i] for i in range(3)]
    dot = sum(v[i] * track_units[0][i] for i in range(3))
    norm2 = sum(x * x for x in v)
    vt2 = max(0.0, norm2 - dot * dot)
    return (dot / sample_step_s / 1000.0,
            math.sqrt(vt2) / sample_step_s / 1000.0)

def _subpoint_rates_deg_s(track_units, sample_step_s):
    """(dlat/dt, dlon/dt) del subpunto en °/s entre las dos primeras
    muestras (diferencia finita hacia adelante; dlon con wrap a
    [−180, 180); sin sentido junto a los polos). None sin dos
    muestras o sin paso válido."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2):
        return None

    def latlon(u):
        lat = math.degrees(math.asin(max(-1.0, min(1.0, u[2]))))
        lon = math.degrees(math.atan2(u[1], u[0]))
        return lat, lon

    lat0, lon0 = latlon(track_units[0])
    lat1, lon1 = latlon(track_units[1])
    dlon = (lon1 - lon0 + 540.0) % 360.0 - 180.0
    return ((lat1 - lat0) / sample_step_s, dlon / sample_step_s)

def _kepler_period_s(radii_m, mu_km3_s2=398600.4418):
    """Periodo kepleriano (s) desde el semieje por muestras:
    2π√(a³/μ) con μ por defecto 398600,4418 km³/s² (el de los
    presets de μ de este panel). None sin semieje positivo o μ≤0."""
    sma_km = _semimajor_axis_km(radii_m)
    if sma_km is None or sma_km <= 0 or mu_km3_s2 <= 0:
        return None
    return 2.0 * math.pi * math.sqrt(sma_km ** 3 / mu_km3_s2)

def _vis_viva_speed_km_s(head_radius_m, radii_m,
                         mu_km3_s2=398600.4418):
    """Velocidad vis-viva (km/s) en la cabeza: √(μ(2/r−1/a)) con a
    el semieje por muestras y μ por defecto el de los presets del
    panel; None sin semieje válido o con radicando ≤0."""
    sma_km = _semimajor_axis_km(radii_m)
    if sma_km is None or sma_km <= 0 or mu_km3_s2 <= 0 \
            or head_radius_m <= 0:
        return None
    inside = mu_km3_s2 * (2.0 / (head_radius_m / 1000.0) - 1.0 / sma_km)
    if inside <= 0:
        return None
    return math.sqrt(inside)

def _specific_orbital_energy_km2s2(radii_m, mu_km3_s2=398600.4418):
    """Energía orbital específica (km²/s²) desde el semieje por
    muestras: −μ/(2a); None sin semieje positivo o con μ≤0."""
    sma_km = _semimajor_axis_km(radii_m)
    if sma_km is None or sma_km <= 0 or mu_km3_s2 <= 0:
        return None
    return -mu_km3_s2 / (2.0 * sma_km)

def _semilatus_rectum_km(track_units, radii_m, sample_step_s,
                        mu_km3_s2=398600.4418):
    """Semilato recto estimado (km): p=h²/μ con el |h| por cuerda de
    la primera muestra; en circular constante vale r·(sinΔ/Δ)² por
    el sesgo de cuerda de h (declarado). None sin |h| o con μ≤0."""
    h = _head_angular_momentum_km2s(track_units, radii_m, sample_step_s)
    if h is None or mu_km3_s2 <= 0:
        return None
    return h * h / mu_km3_s2

def _circular_speed_km_s(radius_m, mu_km3_s2=398600.4418):
    """Velocidad circular (km/s) a ese radio: √(μ/r) con r en km y
    μ por defecto el de los presets del panel; None con r≤0 o μ≤0."""
    if radius_m <= 0 or mu_km3_s2 <= 0:
        return None
    return math.sqrt(mu_km3_s2 / (radius_m / 1000.0))

def _escape_speed_km_s(radius_m, mu_km3_s2=398600.4418):
    """Velocidad de escape (km/s) a ese radio: √(2μ/r); None con
    r≤0 o μ≤0."""
    if radius_m <= 0 or mu_km3_s2 <= 0:
        return None
    return math.sqrt(2.0 * mu_km3_s2 / (radius_m / 1000.0))

def _semiminor_axis_km(radii_m):
    """Semieje menor (km) por muestras: a·√(1−e²) con a y e de los
    radios extremos; None sin radios."""
    sma_km = _semimajor_axis_km(radii_m)
    ext = _altitude_extremes(radii_m)
    if sma_km is None or ext is None:
        return None
    return sma_km * math.sqrt(max(0.0, 1.0 - ext[2] * ext[2]))

def _focus_offset_km(radii_m):
    """Desplazamiento focal (km) por muestras: c=a·e con a y e de
    los radios extremos; None sin radios."""
    sma_km = _semimajor_axis_km(radii_m)
    ext = _altitude_extremes(radii_m)
    if sma_km is None or ext is None:
        return None
    return sma_km * ext[2]

def _true_anomaly_rate_deg_s(track_units, radii_m, sample_step_s):
    """Tasa de anomalía verdadera (°/s) por diferencia finita entre
    las dos primeras muestras, con el perigeo por muestras (radio
    mínimo global) y la normal fijos: ν con base (p, n×p) y
    diferencia con wrap a [−180, 180). None sin dos muestras
    alineadas, sin normal o sin paso válido."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2 or len(radii_m) < 2):
        return None
    normal = _orbit_normal(track_units)
    if normal is None:
        return None
    n = min(len(track_units), len(radii_m))
    p = track_units[min(range(n), key=lambda k: radii_m[k])]
    q = (normal[1] * p[2] - normal[2] * p[1],
         normal[2] * p[0] - normal[0] * p[2],
         normal[0] * p[1] - normal[1] * p[0])

    def nu(u):
        return math.degrees(math.atan2(_angular_cos(u, q),
                                       _angular_cos(u, p))) % 360.0

    d = (nu(track_units[1]) - nu(track_units[0]) + 540.0) % 360.0 - 180.0
    return d / sample_step_s

def _eccentric_anomaly_rate_deg_s(track_units, radii_m, sample_step_s):
    """Tasa de anomalía excéntrica (°/s) por diferencia finita entre
    las dos primeras muestras, con el perigeo por muestras, la
    normal y e por extremos fijos (wrap a [−180, 180) en la
    diferencia de E). None sin dos muestras alineadas, sin
    normal/extremos o sin paso válido."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2 or len(radii_m) < 2):
        return None
    normal = _orbit_normal(track_units)
    ext = _altitude_extremes(radii_m)
    if normal is None or ext is None:
        return None
    n = min(len(track_units), len(radii_m))
    p = track_units[min(range(n), key=lambda k: radii_m[k])]
    q = (normal[1] * p[2] - normal[2] * p[1],
         normal[2] * p[0] - normal[0] * p[2],
         normal[0] * p[1] - normal[1] * p[0])

    def nu(u):
        return math.degrees(math.atan2(_angular_cos(u, q),
                                       _angular_cos(u, p))) % 360.0

    e0 = _eccentric_anomaly_from_nu_deg(nu(track_units[0]), ext[2])
    e1 = _eccentric_anomaly_from_nu_deg(nu(track_units[1]), ext[2])
    d = (e1 - e0 + 540.0) % 360.0 - 180.0
    return d / sample_step_s

def _argument_of_latitude_rate_deg_s(track_units, sample_step_s):
    """Tasa del argumento de latitud (°/s) por diferencia finita
    entre las dos primeras muestras, con la base nodal fija de la
    trayectoria completa y wrap a [−180, 180) en la diferencia.
    None sin dos muestras, sin base nodal o sin paso válido."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2):
        return None
    basis = _node_basis(track_units)
    if basis is None:
        return None
    node, e2 = basis

    def u_of(u):
        return math.degrees(math.atan2(_angular_cos(u, e2),
                                       _angular_cos(u, node))) % 360.0

    d = (u_of(track_units[1]) - u_of(track_units[0]) + 540.0) % 360.0 - 180.0
    return d / sample_step_s

def _subpoint_ground_speed_km_s(track_units, sample_step_s,
                                earth_radius_m=6371000.0):
    """Velocidad superficial del subpunto (km/s) por cuerda
    esférica entre las dos primeras muestras: |u1−u0|·R/Δt.
    None sin dos muestras o sin paso válido."""
    if sample_step_s is None or sample_step_s <= 0 or len(track_units) < 2:
        return None
    chord = math.sqrt(sum((track_units[1][i] - track_units[0][i]) ** 2
                          for i in range(3)))
    return chord * earth_radius_m / sample_step_s / 1000.0

def _subpoint_angular_speed_deg_s(track_units, sample_step_s):
    """Velocidad angular del subpunto (°/s) entre las dos primeras
    muestras: ángulo central/Δt; None sin dos muestras o sin
    paso válido."""
    if sample_step_s is None or sample_step_s <= 0 or len(track_units) < 2:
        return None
    return _central_angle_deg(track_units[0],
                              track_units[1]) / sample_step_s

def _subpoint_arc_length_km(track_units, earth_radius_m=6371000.0):
    """Longitud de arco (km) del subpunto entre las dos primeras
    muestras: R·ángulo central en radianes; None sin dos muestras."""
    if len(track_units) < 2:
        return None
    return math.radians(_central_angle_deg(track_units[0],
                                           track_units[1])) \
        * earth_radius_m / 1000.0

def _subpoint_total_angle_deg(track_units):
    """Recorrido angular total del subpunto (grados): suma de los
    ángulos centrales entre muestras consecutivas; None sin dos
    muestras."""
    if len(track_units) < 2:
        return None
    return sum(_central_angle_deg(track_units[i], track_units[i + 1])
               for i in range(len(track_units) - 1))

def _subpoint_total_arc_km(track_units, earth_radius_m=6371000.0):
    """Arco total del subpunto (km): R × recorrido angular total
    en radianes; None sin dos muestras."""
    total_deg = _subpoint_total_angle_deg(track_units)
    if total_deg is None:
        return None
    return math.radians(total_deg) * earth_radius_m / 1000.0

def _orbit_normal_ra_dec_deg(track_units):
    """(RA, Dec) en grados de la normal del plano orbital (momento
    angular unitario): RA=atan2(ny,nx) en [0,360) o None en los
    polos (|nz|≈1), Dec=asin(nz); None sin normal."""
    normal = _orbit_normal(track_units)
    if normal is None:
        return None
    dec = math.degrees(math.asin(max(-1.0, min(1.0, normal[2]))))
    if abs(normal[2]) >= 1.0 - 1e-12:
        return (None, dec)
    ra = math.degrees(math.atan2(normal[1], normal[0])) % 360.0
    return (ra, dec)

def _orbit_fraction_completed(track_units):
    """Fracción orbital cubierta por las muestras: recorrido
    angular total/360; None sin dos muestras."""
    total = _subpoint_total_angle_deg(track_units)
    if total is None:
        return None
    return total / 360.0

def _track_time_span_s(track_units, sample_step_s):
    """Span temporal (s) de la trayectoria de muestras:
    (n−1)·paso; None sin dos muestras o sin paso válido."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2):
        return None
    return (len(track_units) - 1) * sample_step_s

def _angular_momentum_vector_km2s(track_units, radii_m, sample_step_s):
    """Vector momento angular específico (km²/s) de la primera
    cuerda: (p0×p1)/Δt con p_i = r_i·u_i en km; None sin dos
    muestras/radios alineados o sin paso válido."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2 or len(radii_m) < 2):
        return None
    p0 = [track_units[0][i] * radii_m[0] / 1000.0 for i in range(3)]
    p1 = [track_units[1][i] * radii_m[1] / 1000.0 for i in range(3)]
    return ((p0[1] * p1[2] - p0[2] * p1[1]) / sample_step_s,
            (p0[2] * p1[0] - p0[0] * p1[2]) / sample_step_s,
            (p0[0] * p1[1] - p0[1] * p1[0]) / sample_step_s)

def _velocity_vector_km_s(track_units, radii_m, sample_step_s):
    """Vector velocidad por cuerda (km/s) del primer intervalo:
    (p1−p0)/Δt con p_i = r_i·u_i en km; None sin dos
    muestras/radios alineados o sin paso válido."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2 or len(radii_m) < 2):
        return None
    p0 = [track_units[0][i] * radii_m[0] / 1000.0 for i in range(3)]
    p1 = [track_units[1][i] * radii_m[1] / 1000.0 for i in range(3)]
    return tuple((p1[i] - p0[i]) / sample_step_s for i in range(3))

def _specific_kinetic_energy_km2s2(track_units, radii_m, sample_step_s):
    """Energía cinética específica (km²/s²) por cuerda: |v|²/2 con
    v el vector velocidad del primer intervalo; None sin v."""
    v = _velocity_vector_km_s(track_units, radii_m, sample_step_s)
    if v is None:
        return None
    return sum(x * x for x in v) / 2.0

def _specific_potential_energy_km2s2(radius_m, mu_km3_s2=398600.4418):
    """Energía potencial específica (km²/s²): −μ/r con μ por
    defecto el de los presets del panel; None con r≤0 o μ≤0."""
    if radius_m <= 0 or mu_km3_s2 <= 0:
        return None
    return -mu_km3_s2 / (radius_m / 1000.0)

def _total_specific_energy_km2s2(track_units, radii_m, sample_step_s,
                                 mu_km3_s2=398600.4418):
    """Energía específica total (km²/s²) de la cabeza: cinética por
    cuerda del primer intervalo + potencial −μ/r en la cabeza;
    None si falta alguna de las dos."""
    ke = _specific_kinetic_energy_km2s2(track_units, radii_m,
                                        sample_step_s)
    if ke is None or not radii_m:
        return None
    pe = _specific_potential_energy_km2s2(radii_m[0], mu_km3_s2)
    if pe is None:
        return None
    return ke + pe

def _mean_motion_rad_s_kepler(radii_m, mu_km3_s2=398600.4418):
    """Movimiento medio kepleriano (rad/s): √(μ/a³) con a el
    semieje por muestras y μ por defecto el de los presets del
    panel; None sin semieje positivo o con μ≤0."""
    sma_km = _semimajor_axis_km(radii_m)
    if sma_km is None or sma_km <= 0 or mu_km3_s2 <= 0:
        return None
    return math.sqrt(mu_km3_s2 / sma_km ** 3)

def _mean_motion_deg_s_kepler(radii_m, mu_km3_s2=398600.4418):
    """Movimiento medio kepleriano en °/s; None sin movimiento
    medio en rad/s."""
    rad_s = _mean_motion_rad_s_kepler(radii_m, mu_km3_s2)
    if rad_s is None:
        return None
    return math.degrees(rad_s)

def _kepler_to_sample_period_ratio(track_units, radii_m, sample_step_s):
    """Razón periodo Kepler/periodo por muestras (adimensional):
    1,0 si ambas vías concuerdan; None si falta alguna."""
    t_kep = _kepler_period_s(radii_m)
    t_samp = _orbit_period_s(track_units, sample_step_s)
    if t_kep is None or t_samp is None or t_samp <= 0:
        return None
    return t_kep / t_samp

def _mean_motion_deg_s_sample(track_units, sample_step_s):
    """Movimiento medio por muestras (°/s): 360/periodo muestral;
    None sin periodo por muestras."""
    period = _orbit_period_s(track_units, sample_step_s)
    if period is None:
        return None
    return 360.0 / period


def _mean_motion_rad_s_sample(track_units, sample_step_s):
    """Movimiento medio por muestras (rad/s): 2\u03c0/periodo muestral;
    None sin periodo por muestras."""
    period = _orbit_period_s(track_units, sample_step_s)
    if period is None:
        return None
    return 2.0 * math.pi / period

def _orbit_normal_sun_angle_deg(track_units, sun_dir):
    """Ángulo (grados) entre la normal del plano orbital y el Sol:
    acos(n·ŝ); None sin normal o con Sol nulo."""
    normal = _orbit_normal(track_units)
    ns = math.sqrt(sum(v * v for v in sun_dir))
    if normal is None or ns <= 0:
        return None
    d = sum(normal[i] * sun_dir[i] for i in range(3)) / ns
    return math.degrees(math.acos(max(-1.0, min(1.0, d))))

def _sun_to_orbit_plane_angle_deg(track_units, sun_dir):
    """Ángulo (grados) entre el Sol y el plano orbital:
    asin(|n·ŝ|) en [0, 90]; None sin normal o con Sol nulo."""
    normal = _orbit_normal(track_units)
    ns = math.sqrt(sum(v * v for v in sun_dir))
    if normal is None or ns <= 0:
        return None
    d = abs(sum(normal[i] * sun_dir[i] for i in range(3))) / ns
    return math.degrees(math.asin(max(0.0, min(1.0, d))))


def _central_angle_deg(a, b):
    """Ángulo central (grados) entre dos direcciones unidad."""
    d = sum(a[i] * b[i] for i in range(3))
    return math.degrees(math.acos(max(-1.0, min(1.0, d))))

def _true_anomaly_from_eccentric_deg(eccentric_deg, ecc):
    """ν (grados [0, 360)) desde E y e:
    ν=atan2(√(1−e²)·sinE, cosE−e) (inversa de _eccentric_anomaly_from_nu_deg)."""
    e_anom = math.radians(eccentric_deg)
    return math.degrees(math.atan2(
        math.sqrt(max(0.0, 1.0 - ecc * ecc)) * math.sin(e_anom),
        math.cos(e_anom) - ecc)) % 360.0

def _true_anomaly_from_mean_deg(mean_anom_deg, ecc):
    """ν (grados [0, 360)) desde M y e: resuelve E−e·sinE=M por
    Newton (60 iteraciones, tolerancia 1e-12 rad) y convierte con
    _true_anomaly_from_eccentric_deg. Solo elíptico (0≤e<1);
    None en caso contrario."""
    if ecc is None or ecc < 0 or ecc >= 1:
        return None
    m_rad = math.radians(mean_anom_deg % 360.0)
    e_anom = m_rad + ecc * math.sin(m_rad)
    for _ in range(60):
        f_val = e_anom - ecc * math.sin(e_anom) - m_rad
        f_der = 1.0 - ecc * math.cos(e_anom)
        if f_der == 0:
            return None
        step = f_val / f_der
        e_anom -= step
        if abs(step) < 1e-12:
            break
    return _true_anomaly_from_eccentric_deg(math.degrees(e_anom) % 360.0,
                                            ecc)


def _mean_anomaly_from_eccentric_deg(eccentric_deg, ecc):
    """M (grados [0, 360)) desde E y e: M=E\u2212e\u00b7sinE."""
    e_rad = math.radians(eccentric_deg)
    return math.degrees(e_rad - ecc * math.sin(e_rad)) % 360.0


def _eccentric_anomaly_from_mean_deg(mean_anom_deg, ecc):
    """E (grados [0, 360)) desde M y e: resuelve E\u2212e\u00b7sinE=M por
    Newton (60 iteraciones, tolerancia 1e-12 rad). Solo el\u00edptico
    (0\u2264e<1); None en caso contrario."""
    if ecc is None or ecc < 0 or ecc >= 1:
        return None
    m_rad = math.radians(mean_anom_deg % 360.0)
    e_anom = m_rad + ecc * math.sin(m_rad)
    for _ in range(60):
        f_val = e_anom - ecc * math.sin(e_anom) - m_rad
        f_der = 1.0 - ecc * math.cos(e_anom)
        if f_der == 0:
            return None
        step = f_val / f_der
        e_anom -= step
        if abs(step) < 1e-12:
            break
    return math.degrees(e_anom) % 360.0


def _time_between_mean_anomalies_s(from_deg, to_deg, radii_m,
                                   mu_km3_s2=398600.4418):
    """Tiempo (s) para avanzar en anomalía media de `from_deg`
    a `to_deg` en sentido directo (grados, módulo 360) en la
    vía Kepler: ΔM/n con n=_mean_motion_rad_s_kepler.
    None sin movimiento medio."""
    n_rad = _mean_motion_rad_s_kepler(radii_m, mu_km3_s2)
    if n_rad is None:
        return None
    delta_rad = math.radians((to_deg - from_deg) % 360.0)
    return delta_rad / n_rad


def _true_anomaly_rate_deg_s_kepler(nu_deg, ecc, radii_m,
                                   mu_km3_s2=398600.4418):
    """Taxa analítica kepleriana de ν (°/s): n(1+e·cosν)²/
    (1−e²)^(3/2) con n en rad/s. None sin n o con e fuera
    de [0,1)."""
    if ecc is None or ecc < 0 or ecc >= 1:
        return None
    n_rad = _mean_motion_rad_s_kepler(radii_m, mu_km3_s2)
    if n_rad is None:
        return None
    nu = math.radians(nu_deg)
    factor = (1.0 + ecc * math.cos(nu)) ** 2 / (1.0 - ecc * ecc) ** 1.5
    return math.degrees(n_rad * factor)


def _eccentric_anomaly_rate_deg_s_kepler(eccentric_deg, ecc, radii_m,
                                       mu_km3_s2=398600.4418):
    """Tasa analítica kepleriana de E (°/s): n/(1−e·cosE)
    con n en rad/s. None sin n o con e fuera de [0,1)."""
    if ecc is None or ecc < 0 or ecc >= 1:
        return None
    n_rad = _mean_motion_rad_s_kepler(radii_m, mu_km3_s2)
    if n_rad is None:
        return None
    e_rad = math.radians(eccentric_deg)
    return math.degrees(n_rad / (1.0 - ecc * math.cos(e_rad)))


def _radial_velocity_km_s_kepler(eccentric_deg, ecc, radii_m,
                                  mu_km3_s2=398600.4418):
    """Velocidad radial analítica kepleriana (km/s):
    n·a·e·sinE/(1−e·cosE) con n en rad/s y a en km.
    None sin n/a o con e fuera de [0,1)."""
    if ecc is None or ecc < 0 or ecc >= 1:
        return None
    sma_km = _semimajor_axis_km(radii_m)
    n_rad = _mean_motion_rad_s_kepler(radii_m, mu_km3_s2)
    if sma_km is None or sma_km <= 0 or n_rad is None:
        return None
    e_rad = math.radians(eccentric_deg)
    return n_rad * sma_km * ecc * math.sin(e_rad) / (1.0 - ecc * math.cos(e_rad))


def _transverse_velocity_km_s_kepler(eccentric_deg, ecc, radii_m,
                                     mu_km3_s2=398600.4418):
    """Velocidad transversa analítica kepleriana (km/s):
    n·a·√(1−e²)/(1−e·cosE). None sin n/a o con
    e fuera de [0,1)."""
    if ecc is None or ecc < 0 or ecc >= 1:
        return None
    sma_km = _semimajor_axis_km(radii_m)
    n_rad = _mean_motion_rad_s_kepler(radii_m, mu_km3_s2)
    if sma_km is None or sma_km <= 0 or n_rad is None:
        return None
    e_rad = math.radians(eccentric_deg)
    return (n_rad * sma_km * math.sqrt(1.0 - ecc * ecc)
            / (1.0 - ecc * math.cos(e_rad)))


def _speed_km_s_kepler(eccentric_deg, ecc, radii_m,
                         mu_km3_s2=398600.4418):
    """Velocidad orbital analítica kepleriana (km/s) en E:
    √(μ/a·(1+e·cosE)/(1−e·cosE)) (vis-viva con
    r=a(1−e·cosE)). None sin a o con e fuera de [0,1)."""
    if ecc is None or ecc < 0 or ecc >= 1:
        return None
    sma_km = _semimajor_axis_km(radii_m)
    if sma_km is None or sma_km <= 0 or mu_km3_s2 <= 0:
        return None
    e_rad = math.radians(eccentric_deg)
    return math.sqrt(mu_km3_s2 / sma_km
                     * (1.0 + ecc * math.cos(e_rad))
                     / (1.0 - ecc * math.cos(e_rad)))


def _flight_path_angle_deg_kepler(eccentric_deg, ecc, radii_m,
                                   mu_km3_s2=398600.4418):
    """Ángulo de vuelo analítico kepleriano (grados):
    atan2(e·sinE, √(1−e²)) = atan2(vr, vt); independiente
    de a y n (exige radios/μ válidos como en las hermanas).
    None sin radios válidos o con e fuera de [0,1)."""
    if ecc is None or ecc < 0 or ecc >= 1:
        return None
    sma_km = _semimajor_axis_km(radii_m)
    if sma_km is None or sma_km <= 0 or mu_km3_s2 <= 0:
        return None
    e_rad = math.radians(eccentric_deg)
    return math.degrees(math.atan2(ecc * math.sin(e_rad),
                                  math.sqrt(1.0 - ecc * ecc)))


def _radius_from_eccentric_km(eccentric_deg, ecc, radii_m):
    """Radio kepleriano (km) en E: a(1−e·cosE) con a el
    semieje por muestras. None sin semieje válido o con e
    fuera de [0,1)."""
    if ecc is None or ecc < 0 or ecc >= 1:
        return None
    sma_km = _semimajor_axis_km(radii_m)
    if sma_km is None or sma_km <= 0:
        return None
    e_rad = math.radians(eccentric_deg)
    return sma_km * (1.0 - ecc * math.cos(e_rad))


def _altitude_from_eccentric_km(eccentric_deg, ecc, radii_m,
                                   earth_radius_km=6371.0):
    """Altitud kepleriana (km) en E: a(1−e·cosE) menos el
    radio terrestre dado. None sin radio kepleriano."""
    r_km = _radius_from_eccentric_km(eccentric_deg, ecc, radii_m)
    if r_km is None:
        return None
    return r_km - earth_radius_km


def _angular_momentum_kepler_km2s(ecc, radii_m,
                                 mu_km3_s2=398600.4418):
    """Momento angular específico kepleriano h (km²/s):
    n·a²·√(1−e²); constante de la órbita (sin E).
    None sin n/a o con e fuera de [0,1)."""
    if ecc is None or ecc < 0 or ecc >= 1:
        return None
    sma_km = _semimajor_axis_km(radii_m)
    n_rad = _mean_motion_rad_s_kepler(radii_m, mu_km3_s2)
    if sma_km is None or sma_km <= 0 or n_rad is None:
        return None
    return n_rad * sma_km ** 2 * math.sqrt(1.0 - ecc * ecc)


def _radius_from_true_km(true_deg, ecc, radii_m):
    """Radio kepleriano (km) en ν: p/(1+e·cosν) con
    p=a(1−e²) y a el semieje por muestras. None sin
    semieje válido o con e fuera de [0,1)."""
    if ecc is None or ecc < 0 or ecc >= 1:
        return None
    sma_km = _semimajor_axis_km(radii_m)
    if sma_km is None or sma_km <= 0:
        return None
    nu = math.radians(true_deg)
    return sma_km * (1.0 - ecc * ecc) / (1.0 + ecc * math.cos(nu))


def _altitude_from_true_km(true_deg, ecc, radii_m,
                            earth_radius_km=6371.0):
    """Altitud kepleriana (km) en ν: r(ν) menos el radio
    terrestre dado. None sin radio kepleriano."""
    r_km = _radius_from_true_km(true_deg, ecc, radii_m)
    if r_km is None:
        return None
    return r_km - earth_radius_km


def _radius_from_mean_km(mean_deg, ecc, radii_m):
    """Radio kepleriano (km) en M: a(1\u2212e\u00b7cosE) con E(M) por
    Newton. None sin E definida o semieje inv\u00e1lido."""
    e_deg = _eccentric_anomaly_from_mean_deg(mean_deg, ecc)
    if e_deg is None:
        return None
    return _radius_from_eccentric_km(e_deg, ecc, radii_m)


def _altitude_from_mean_km(mean_deg, ecc, radii_m,
                           earth_radius_km=6371.0):
    """Altitud kepleriana (km) en M: r(M) menos el radio terrestre.
    None sin radio kepleriano."""
    r_km = _radius_from_mean_km(mean_deg, ecc, radii_m)
    if r_km is None:
        return None
    return r_km - earth_radius_km


def _radial_velocity_from_mean_km_s(mean_deg, ecc, radii_m,
                                  mu_km3_s2=398600.4418):
    """Vr kepleriana (km/s) en M, v\u00eda E(M). None sin definir."""
    e_deg = _eccentric_anomaly_from_mean_deg(mean_deg, ecc)
    if e_deg is None:
        return None
    return _radial_velocity_km_s_kepler(e_deg, ecc, radii_m, mu_km3_s2)


def _transverse_velocity_from_mean_km_s(mean_deg, ecc, radii_m,
                                    mu_km3_s2=398600.4418):
    """Vt kepleriana (km/s) en M, v\u00eda E(M). None sin definir."""
    e_deg = _eccentric_anomaly_from_mean_deg(mean_deg, ecc)
    if e_deg is None:
        return None
    return _transverse_velocity_km_s_kepler(e_deg, ecc, radii_m, mu_km3_s2)


def _speed_from_mean_km_s(mean_deg, ecc, radii_m,
                        mu_km3_s2=398600.4418):
    """Velocidad kepleriana (km/s) en M, v\u00eda E(M). None sin definir."""
    e_deg = _eccentric_anomaly_from_mean_deg(mean_deg, ecc)
    if e_deg is None:
        return None
    return _speed_km_s_kepler(e_deg, ecc, radii_m, mu_km3_s2)


def _flight_path_angle_from_mean_deg(mean_deg, ecc, radii_m):
    """\u03b3 kepleriano (grados) en M, v\u00eda E(M). None sin definir."""
    e_deg = _eccentric_anomaly_from_mean_deg(mean_deg, ecc)
    if e_deg is None:
        return None
    return _flight_path_angle_deg_kepler(e_deg, ecc, radii_m)


def _time_between_true_anomalies_s(from_nu_deg, to_nu_deg, ecc, radii_m,
                                   mu_km3_s2=398600.4418):
    """Tiempo kepleriano (s) entre \u03bd y \u03bd (directo, m\u00f3dulo 360)
    v\u00eda M(\u03bd): (M2\u2212M1 mod 360 en rad)/n. Solo el\u00edptico
    (0\u2264e<1); None en caso contrario o sin movimiento medio."""
    if ecc is None or ecc < 0 or ecc >= 1:
        return None
    m1 = _mean_anomaly_from_nu_deg(from_nu_deg, ecc)
    m2 = _mean_anomaly_from_nu_deg(to_nu_deg, ecc)
    return _time_between_mean_anomalies_s(m1, m2, radii_m, mu_km3_s2)


def _mean_anomaly_rate_deg_s_kepler(radii_m, mu_km3_s2=398600.4418):
    """Tasa anal\u00edtica kepleriana de M (\u00b0/s): constante = n.
    Delega en `_mean_motion_deg_s_kepler` sin duplicar la f\u00f3rmula."""
    return _mean_motion_deg_s_kepler(radii_m, mu_km3_s2)


def _argument_of_latitude_rate_deg_s_kepler(nu_deg, ecc, radii_m,
                                         mu_km3_s2=398600.4418):
    """Tasa anal\u00edtica kepleriana de u (\u00b0/s): en Kepler u=\u03c9+\u03bd
    con \u03c9 constante, u\u0307=\u03bd\u0307; delega en
    `_true_anomaly_rate_deg_s_kepler`. None en los mismos casos."""
    return _true_anomaly_rate_deg_s_kepler(nu_deg, ecc, radii_m, mu_km3_s2)


def _radial_velocity_from_true_km_s(true_deg, ecc, radii_m,
                                  mu_km3_s2=398600.4418):
    """Velocidad radial kepleriana (km/s) en \u03bd: (μ/h)·e·sinν
    con h=_angular_momentum_kepler_km2s. None sin h o con e
    fuera de [0,1) (e=0 → 0)."""
    h = _angular_momentum_kepler_km2s(ecc, radii_m, mu_km3_s2)
    if h is None or h == 0:
        return None
    return (mu_km3_s2 / h) * ecc * math.sin(math.radians(true_deg))


def _transverse_velocity_from_true_km_s(true_deg, ecc, radii_m,
                                    mu_km3_s2=398600.4418):
    """Velocidad transversa kepleriana (km/s) en \u03bd: h/r(ν).
    None sin h/r válidos o con e fuera de [0,1)."""
    h = _angular_momentum_kepler_km2s(ecc, radii_m, mu_km3_s2)
    r_km = _radius_from_true_km(true_deg, ecc, radii_m)
    if h is None or r_km is None or r_km <= 0:
        return None
    return h / r_km


def _speed_from_true_km_s(true_deg, ecc, radii_m,
                        mu_km3_s2=398600.4418):
    """Velocidad kepleriana (km/s) en \u03bd por vis-viva con r(ν):
    √(μ(2/r−1/a)). None sin a/r válidos o radicando ≤0."""
    sma_km = _semimajor_axis_km(radii_m)
    r_km = _radius_from_true_km(true_deg, ecc, radii_m)
    if sma_km is None or sma_km <= 0 or r_km is None or mu_km3_s2 <= 0:
        return None
    inside = mu_km3_s2 * (2.0 / r_km - 1.0 / sma_km)
    if inside <= 0:
        return None
    return math.sqrt(inside)


def _flight_path_angle_from_true_deg(true_deg, ecc, radii_m):
    """\u03b3 kepleriano (grados) en \u03bd: atan2(e·sinν, 1+e·cosν)
    (= atan2(vr, vt) desde \u03bd). None sin semieje válido o con
    e fuera de [0,1)."""
    if ecc is None or ecc < 0 or ecc >= 1:
        return None
    sma_km = _semimajor_axis_km(radii_m)
    if sma_km is None or sma_km <= 0:
        return None
    nu = math.radians(true_deg)
    return math.degrees(math.atan2(ecc * math.sin(nu),
                                  1.0 + ecc * math.cos(nu)))
