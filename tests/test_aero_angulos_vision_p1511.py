"""AE-A03: ángulos de visión y distancia de P.1511-3 §3 (``look_angles.geodetic_look_angles``).

**Sin caso oficial propio de §3.** P.1511-3 no publica ejemplos numéricos de §3. Desde ``ae-look-angles/2``
el motor trae ``gso_look_angles`` con el radio GSO de 42 164,2 km (valor publicado, ver ``look_angles``;
adoptado después del ajuste de abajo) y las cadenas de propagación calculan θ con él. Evidencia:
1. Diagnóstico con las hojas «A_Rain»/«Att_Tot» (NO cuenta como validación por la regla 11): con la
   estación a su altura hs y el satélite GSO a 35 786,063 km sobre el elipsoide (= 42 164,2 − 6 378,137),
   el motor reproduce el θ de los 9 emplazamientos a ≤ 1E-12°. Esa altura NO está en las hojas: se
   obtuvo ajustándola a θ oficial, y no se ha encontrado en un texto de la UIT (S.1003 da 42 164 km,
   S.484 42 165 km). Por eso θ sigue entrando como dato en las validaciones de propagación.
2. Oráculos independientes: cénit (ν = 90°, R = Δh), fórmula cerrada esférica de la elevación a un
   GSO (f = 0), simetrías de α, reciprocidad de R y límite de horizonte.
"""

from __future__ import annotations

from decimal import Decimal as D

import pytest
from mpmath import mp, mpf, acos, atan, cos, degrees, radians, sin, sqrt

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.satcom.look_angles import geodetic_look_angles

H_GSO_FITTED = D("35786.063")      # ajustada, ver arriba; no es dato de la hoja

# (lat, lon, hs km, lon. satélite, θ oficial) de «Att_Tot» (filas 26-73 y 81) y «A_Rain»
SHEET = [
    (51.5, -0.14, 0.031382983999999, 1, 31.076991235657),
    (41.9, 12.49, 0.0461229880100015, 1, 40.2320359963616),
    (33.94, 18.43, 0, 1, 46.3596926118634),
    (22.9, -43.23, 0, -100, 22.2783346840557),
    (25.78, -80.22, 0.00861727999508758, -100, 52.6789848590306),
    (28.717, 77.3, 0.209383698952704, 100, 48.2411705405115),
    (3.133, 101.7, 0.0512514559528945, 100, 85.8045956575008),
    (9.05, 38.7, 2.5398618775, 100, 20.1433580862612),
    (46.2208, 6.137, 0.412, 1, 36.6141654045094),
]


def _d(x):
    return x if isinstance(x, D) else D(repr(x))


def _look(lat, lon, h, tlat, tlon, th, **kw):
    return geodetic_look_angles(origin_latitude_deg=_d(lat), origin_longitude_deg=_d(lon), origin_height_km=_d(h),
                                target_latitude_deg=_d(tlat), target_longitude_deg=_d(tlon),
                                target_height_km=_d(th), **kw)


def test_diagnostico_theta_de_las_hojas_con_altura_ajustada():
    bad = [(lat, lon) for lat, lon, hs, sl, th in SHEET
           if abs(_look(lat, lon, hs, 0, sl, H_GSO_FITTED).elevation_deg - _d(th)) > D("1E-12")]
    assert bad == []


def test_gso_look_angles_theta_de_las_hojas():
    """θ de los 9 emplazamientos con la función GSO del motor (radio 42 164,2 km, constante del motor;
    ver la salvedad del docstring de ``look_angles``). Es la ruta que usan las cadenas desde lat/lon."""
    from academic_core.domain.circuits.satcom.look_angles import GSO_RADIUS_KM, gso_look_angles
    assert GSO_RADIUS_KM == D("6378.137") + H_GSO_FITTED
    bad = [(lat, lon) for lat, lon, hs, sl, th in SHEET
           if abs(gso_look_angles(latitude_deg=_d(lat), longitude_deg=_d(lon), height_km=_d(hs),
                                  satellite_longitude_deg=_d(sl)).elevation_deg - _d(th)) > D("1E-12")]
    assert bad == []


def test_gso_entradas():
    from academic_core.domain.circuits.satcom.look_angles import elevation_from_statement, gso_look_angles
    with pytest.raises(ControlError) as e:
        gso_look_angles(latitude_deg=D(0), longitude_deg=D(0), height_km=D(0), satellite_longitude_deg=D(0),
                        orbit_radius_km=D("6378.137"))
    assert e.value.status is ControlStatus.INVALID
    for kw in (dict(elevation_deg=None, satellite_longitude_deg=None),
               dict(elevation_deg=D(30), satellite_longitude_deg=D(1))):
        with pytest.raises(ControlError) as e:
            elevation_from_statement(latitude_deg=D(0), longitude_deg=D(0), height_km=D(0), **kw)
        assert e.value.status is ControlStatus.INVALID
    assert elevation_from_statement(elevation_deg=D(30), satellite_longitude_deg=None, latitude_deg=D(0),
                                    longitude_deg=D(0), height_km=D(0)) == 30
    # bajo el satélite (lat 0, misma longitud) el GSO está en el cénit
    r = gso_look_angles(latitude_deg=D(0), longitude_deg=D(7), height_km=D(0), satellite_longitude_deg=D(7))
    assert abs(r.elevation_deg - 90) < D("1E-40") and abs(r.range_km - (GSO_R - D("6378.137"))) < D("1E-40")


GSO_R = D("42164.2")


def test_diagnostico_la_altura_importa():
    """Con 35 786 km (sin los 63 m) ya no cuadra: la coincidencia no es trivial."""
    lat, lon, hs, sl, th = SHEET[0]
    assert abs(_look(lat, lon, hs, 0, sl, D(35786)).elevation_deg - _d(th)) > D("1E-6")


def test_cenit():
    for lat in (D(-90), D(-33), D(0), D("45.5"), D(89)):
        r = _look(lat, 17, D("0.3"), lat, 17, D(500))
        assert abs(r.elevation_deg - 90) < D("1E-40")
        assert abs(r.range_km - D("499.7")) < D("1E-40")


def test_esfera_contra_formula_cerrada_gso():
    """f = 0: el = atan((cos γ − Re/r)/sin γ), cos γ = cos φ·cos Δλ (geometría esférica clásica, en mpmath)."""
    mp.dps = 40
    re, hsat = mpf("6371"), mpf("35786")
    for lat, dlon in ((10, 5), (40, -30), (60, 20), (-35, 50), (0, 70)):
        g = acos(cos(radians(lat)) * cos(radians(dlon)))
        el = degrees(atan((cos(g) - re / (re + hsat)) / sin(g)))
        r = _look(lat, 0, 0, 0, dlon, D(35786), semi_major_axis_km=D(6371), inverse_flattening=D(0))
        assert abs(float(r.elevation_deg) - float(el)) < 1e-12
        rr = sqrt(re ** 2 + (re + hsat) ** 2 - 2 * re * (re + hsat) * cos(g))
        assert abs(float(r.range_km) - float(rr)) < 1e-9


def test_acimut_simetrias():
    n = _look(10, 0, 0, 20, 0, 0)
    s = _look(10, 0, 0, -5, 0, 0)
    e = _look(0, 0, 0, 0, 10, 0)
    w = _look(0, 0, 0, 0, -10, 0)
    assert abs(n.azimuth_deg) < D("1E-40") and abs(s.azimuth_deg - 180) < D("1E-40")
    assert abs(e.azimuth_deg - 90) < D("1E-40") and abs(w.azimuth_deg + 90) < D("1E-40")
    a = _look(40, 5, 0, 0, 25, D(35786))
    b = _look(40, 5, 0, 0, -15, D(35786))
    assert abs(a.azimuth_deg + b.azimuth_deg) < D("1E-40") and abs(a.elevation_deg - b.elevation_deg) < D("1E-40")


def test_reciprocidad_de_la_distancia():
    a = _look(51.5, -0.14, D("0.03"), 0, 1, D(35786))
    b = _look(0, 1, D(35786), 51.5, -0.14, D("0.03"))
    assert abs(a.range_km - b.range_km) < D("1E-40")


def test_horizonte():
    """Un punto en la superficie a 90° de longitud en el ecuador queda bajo el horizonte local (ν = −45°
    en la esfera), y el antípoda a −90°."""
    r = _look(0, 0, 0, 0, 90, 0, semi_major_axis_km=D(6371), inverse_flattening=D(0))
    assert abs(r.elevation_deg + 45) < D("1E-40")
    anti = _look(0, 0, 0, 0, 180, 0)
    assert abs(anti.elevation_deg + 90) < D("1E-40")


def test_mismo_punto_atan2_0_0():
    r = _look(10, 10, 0, 10, 10, 0)
    assert r.range_km == 0 and r.elevation_deg == 0 and r.azimuth_deg == 0


def test_entradas():
    for kw in ({"tlat": 91}, {"th": -7000}, {"lat": D("-90.1")}):
        args = {"lat": 0, "lon": 0, "h": 0, "tlat": 0, "tlon": 1, "th": 0, **kw}
        with pytest.raises(ControlError) as e:
            _look(**args)
        assert e.value.status is ControlStatus.INVALID
    with pytest.raises(ControlError):
        _look(0, 0, 0, 0, 1, 0, inverse_flattening=D("0.5"))
    with pytest.raises(ControlError):                     # float no admitido
        geodetic_look_angles(origin_latitude_deg=0.5, origin_longitude_deg=0, origin_height_km=0,
                             target_latitude_deg=0, target_longitude_deg=1, target_height_km=0)
