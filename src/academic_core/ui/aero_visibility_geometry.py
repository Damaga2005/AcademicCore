"""Geometría de visibilidad y eclipse: horizonte, ventanas, sombra y márgenes.

Capa 224: módulo extraído de aero_advanced.py por tema (ver AGENTS.md, «Module organization»).
"""

from __future__ import annotations

import math
from .aero_orbit_geometry import _angular_cos, _slerp_unit
from .aero_station_geometry import _elevation_deg


def _horizon_cos_psi(radius_m, earth_radius_m=6371000.0):
    """cos(ψ) del radio angular del horizonte desde radio `radius_m`."""
    return min(1.0, earth_radius_m / radius_m)

def _cap_boundary(u, cos_psi, segments=36):
    """Puntos unidad a distancia angular arccos(cos_psi) del subpunto u."""
    sin_psi = math.sqrt(max(0.0, 1.0 - cos_psi ** 2))
    seed = (0.0, 0.0, 1.0) if abs(u[2]) < 0.9 else (1.0, 0.0, 0.0)
    dot = sum(seed[i] * u[i] for i in range(3))
    e1 = tuple(seed[i] - dot * u[i] for i in range(3))
    n1 = math.sqrt(sum(v * v for v in e1)) or 1.0
    e1 = tuple(v / n1 for v in e1)
    e2 = (u[1] * e1[2] - u[2] * e1[1], u[2] * e1[0] - u[0] * e1[2],
          u[0] * e1[1] - u[1] * e1[0])
    pts = []
    for k in range(segments + 1):
        t = math.radians(360.0 * k / segments)
        pts.append(tuple(cos_psi * u[i]
                         + sin_psi * (math.cos(t) * e1[i] + math.sin(t) * e2[i])
                         for i in range(3)))
    return pts

def _visibility_windows(track_units, radii_m, station_unit,
                        sample_step_s, earth_radius_m=6371000.0):
    """Ventanas (t0, t1, t_peak, elev_max_deg, n_muestras) en las que el
    subpunto está sobre el horizonte de la estación; bordes refinados
    por bisección sobre slerp entre muestras (objetivo cosψ medio de
    los extremos). Paso de muestra constante como dato."""
    n = len(track_units)
    if n == 0:
        return ()
    cos_psis = [_horizon_cos_psi(r, earth_radius_m) for r in radii_m]
    flags = [_angular_cos(station_unit, track_units[i]) >= cos_psis[i]
             for i in range(n)]
    windows = []
    i = 0
    while i < n:
        if not flags[i]:
            i += 1
            continue
        start = i
        while i + 1 < n and flags[i + 1]:
            i += 1
        end = i
        t0 = start * sample_step_s
        if start > 0:
            target = 0.5 * (cos_psis[start - 1] + cos_psis[start])
            lo_f, hi_f = 0.0, 1.0
            for _ in range(80):
                mid = 0.5 * (lo_f + hi_f)
                if _angular_cos(station_unit,
                                _slerp_unit(track_units[start - 1],
                                            track_units[start], mid)) < target:
                    lo_f = mid
                else:
                    hi_f = mid
            t0 = (start - 1 + 0.5 * (lo_f + hi_f)) * sample_step_s
        t1 = end * sample_step_s
        if end < n - 1:
            target = 0.5 * (cos_psis[end] + cos_psis[end + 1])
            lo_f, hi_f = 0.0, 1.0
            for _ in range(80):
                mid = 0.5 * (lo_f + hi_f)
                if _angular_cos(station_unit,
                                _slerp_unit(track_units[end],
                                            track_units[end + 1], mid)) >= target:
                    lo_f = mid
                else:
                    hi_f = mid
            t1 = (end + 0.5 * (lo_f + hi_f)) * sample_step_s
        peak_i = max(range(start, end + 1),
                     key=lambda k: _angular_cos(station_unit,
                                                track_units[k]))
        windows.append((t0, t1, peak_i * sample_step_s,
                        _elevation_deg(station_unit, track_units[peak_i],
                                       radii_m[peak_i], earth_radius_m),
                        end - start + 1))
        i += 1
    return tuple(windows)

def _eclipse_flags(track_units, radii_m, sun_dir, earth_radius_m=6371000.0):
    """Sombra cilíndrica de la Tierra por muestra: el satélite está en
    sombra si su dirección forma un ángulo ≤ asin(R/r) con la dirección
    anti-solar (dot(u, −sol) ≥ √(1−(R/r)²)); r ≤ R cuenta como sombra."""
    anti_sun = tuple(-v for v in sun_dir)
    flags = []
    for u, r in zip(track_units, radii_m):
        if r <= earth_radius_m:
            flags.append(True)
            continue
        ratio = earth_radius_m / r
        cos_lim = math.sqrt(max(0.0, 1.0 - ratio * ratio))
        flags.append(_angular_cos(u, anti_sun) >= cos_lim)
    return tuple(flags)

def _eclipse_fraction(flags):
    return sum(1 for f in flags if f) / len(flags) if flags else 0.0


def _eclipse_duration_s(flags, sample_step_s):
    """Duración total en sombra (s): muestras en sombra × paso
    muestral; None sin paso muestral positivo. Sin banderas, 0,0."""
    if sample_step_s is None or sample_step_s <= 0:
        return None
    return sum(1 for f in flags if f) * sample_step_s


def _eclipse_max_duration_s(flags, sample_step_s):
    """Duración del intervalo de sombra más largo (s): muestras
    del intervalo más largo × paso muestral; None sin paso
    positivo. Sin sombra, 0,0."""
    if sample_step_s is None or sample_step_s <= 0:
        return None
    intervals = _eclipse_intervals(flags)
    if not intervals:
        return 0.0
    return max(b - a for a, b in intervals) * sample_step_s


def _visibility_total_duration_s(windows):
    """Duración total visible (s): suma de (t1−t0) de las
    ventanas (t0, t1, t_peak, elev_max_deg, n_muestras).
    Sin ventanas, 0,0."""
    return float(sum(w[1] - w[0] for w in windows))

def _pass_eclipse_summary(visibility_windows, eclipse_flags):
    """Líneas de resumen en pantalla: pases sobre la estación (con la
    elevación máxima entre ventanas) y sombra de eclipse de la
    trayectoria cargada."""
    lines = []
    if visibility_windows:
        peak = max(w[3] for w in visibility_windows)
        lines.append(
            f"Pases GS: {len(visibility_windows)} (elev. máx {peak:.1f}°)")
    else:
        lines.append("Pases GS: 0 en la trayectoria cargada")
    if eclipse_flags:
        lines.append(
            f"Sombra: {_eclipse_fraction(eclipse_flags):.2f} "
            f"({sum(1 for f in eclipse_flags if f)}/{len(eclipse_flags)} muestras)")
    else:
        lines.append("Sombra: —")
    return tuple(lines)

def _eclipse_intervals(flags):
    """Intervalos (inicio, fin_exclusivo) en índices de muestra donde
    el satélite está en sombra, desde las banderas por muestra."""
    intervals = []
    start = None
    for idx, flag in enumerate(flags):
        if flag and start is None:
            start = idx
        elif not flag and start is not None:
            intervals.append((start, idx))
            start = None
    if start is not None:
        intervals.append((start, len(flags)))
    return tuple(intervals)

def _sun_elevation_circle(sun_dir, elev_deg, segments=36):
    """Puntos unidad a elevación solar dada: círculo a ángulo
    (90°−elev) del eje solar, con la misma base del terminador."""
    s = sun_dir
    seed = (0.0, 0.0, 1.0) if abs(s[2]) < 0.9 else (1.0, 0.0, 0.0)
    dot = sum(seed[i] * s[i] for i in range(3))
    a = tuple(seed[i] - dot * s[i] for i in range(3))
    na = math.sqrt(sum(v * v for v in a)) or 1.0
    a = tuple(v / na for v in a)
    b = (s[1] * a[2] - s[2] * a[1], s[2] * a[0] - s[0] * a[2],
         s[0] * a[1] - s[1] * a[0])
    ang = math.radians(90.0 - elev_deg)
    ca, sa = math.cos(ang), math.sin(ang)
    pts = []
    for k in range(segments + 1):
        t = math.radians(360.0 * k / segments)
        pts.append(tuple(ca * s[i]
                         + sa * (math.cos(t) * a[i] + math.sin(t) * b[i])
                         for i in range(3)))
    return pts

def _eclipse_margin_deg(u, radius_m, sun_dir,
                        earth_radius_m=6371000.0):
    """Margen angular (grados) al borde de la sombra cilíndrica:
    ρ−α con α=∠(u, −s) y ρ=asin(R/r). Positivo dentro de la sombra,
    negativo fuera; None con r≤0 o Sol nulo."""
    if radius_m <= 0:
        return None
    ns = math.sqrt(sum(v * v for v in sun_dir))
    if ns <= 0:
        return None
    d = sum(u[i] * -sun_dir[i] for i in range(3)) / ns
    alpha = math.degrees(math.acos(max(-1.0, min(1.0, d))))
    rho = math.degrees(math.asin(max(0.0, min(1.0,
                                              earth_radius_m / radius_m))))
    return rho - alpha

def _earth_angular_radius_deg(radius_m, earth_radius_m=6371000.0):
    """Radio angular aparente de la Tierra desde el satélite (grados):
    asin(R/r); None con r≤0."""
    if radius_m <= 0:
        return None
    return math.degrees(math.asin(max(0.0, min(1.0,
                                              earth_radius_m / radius_m))))

def _eclipse_margin_rate_deg_s(track_units, radii_m, sun_dir,
                              sample_step_s):
    """Tasa del margen de eclipse (°/s) por diferencia finita
    entre las dos primeras muestras; None sin dos muestras/radios
    alineados o sin paso válido."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2 or len(radii_m) < 2):
        return None
    m0 = _eclipse_margin_deg(track_units[0], radii_m[0], sun_dir)
    m1 = _eclipse_margin_deg(track_units[1], radii_m[1], sun_dir)
    if m0 is None or m1 is None:
        return None
    return (m1 - m0) / sample_step_s

def _time_to_eclipse_entry_s(track_units, radii_m, sun_dir,
                             sample_step_s):
    """Segundos estimados hasta entrar en sombra por extrapolación
    lineal del margen (aproximación declarada): 0,0 si ya está en
    sombra; None si no se acerca (tasa ≤0 fuera de sombra) o sin
    datos válidos."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2 or len(radii_m) < 2):
        return None
    m0 = _eclipse_margin_deg(track_units[0], radii_m[0], sun_dir)
    rate = _eclipse_margin_rate_deg_s(track_units, radii_m, sun_dir,
                                      sample_step_s)
    if m0 is None or rate is None:
        return None
    if m0 >= 0:
        return 0.0
    if rate <= 0:
        return None
    return -m0 / rate

def _time_to_eclipse_exit_s(track_units, radii_m, sun_dir,
                            sample_step_s):
    """Segundos estimados hasta salir de sombra por extrapolación
    lineal del margen (aproximación declarada): 0,0 si ya está
    fuera de sombra; None si no se aleja (tasa ≥0 en sombra) o sin
    datos válidos."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2 or len(radii_m) < 2):
        return None
    m0 = _eclipse_margin_deg(track_units[0], radii_m[0], sun_dir)
    rate = _eclipse_margin_rate_deg_s(track_units, radii_m, sun_dir,
                                      sample_step_s)
    if m0 is None or rate is None:
        return None
    if m0 < 0:
        return 0.0
    if rate >= 0:
        return None
    return -m0 / rate
