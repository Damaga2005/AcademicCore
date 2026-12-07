"""Ángulos de visión y distancia entre dos puntos en coordenadas geodésicas, Rec. ITU-R P.1511-3 §3
(``ae-look-angles/2``).

Pasos 1-3 del texto (ecs. 5-13), elipsoide WGS 84 de §2.1 (a = 6 378,137 km, f = 1/298,257 223 563):
- coordenadas cartesianas de origen y destino (ecs. 6-8) y su diferencia (ec. 5);
- giro al sistema local este-norte-arriba del origen (ecs. 9-10);
- ν = atan2(u, √(e² + n²)), α = atan2(e, n), R = √(x² + y² + z²) (ecs. 11-13; atan2 de cuatro
  cuadrantes y atan2(0, 0) = 0, como dice el texto).

Las alturas h_g y h_s son sobre el elipsoide WGS 84, en km (el texto dice «above mean sea level
(e.g. above the WGS 84 reference ellipsoid)»: aquí se toman sobre el elipsoide; la conversión desde
el geoide es la ec. (3) de ``topography``). α se devuelve como sale de atan2, en (−180°, 180°].

Dominio: latitudes en [−90°, 90°], alturas > −a. Dominio puro. Sin caso oficial propio: ver la
documentación de validación.

``gso_look_angles`` (versión 2): satélite geoestacionario en el ecuador a r = 42 164,2 km del centro
(``GSO_RADIUS_KM``), es decir, a r − a sobre el elipsoide. Ese radio es el valor de uso habitual,
publicado por ejemplo en Maruddani y Dara, «Ka-Band Satellite Link Budget for Broadband Application
in Tropical Area», J. Commun. 14(7), 2019, ec. (9), y coincide con el de Kepler redondeado a 0,1 km
(GM = 398 600,4418 km³/s² de WGS 84, día sidéreo 86 164,0905 s → 42 164,170 km). Se adoptó **después**
de ajustarlo a los θ de las hojas de la UIT: la coincidencia muestra que las hojas usan ese radio,
no es una prueba independiente.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import decimal_cos, decimal_pi, decimal_sin, make_context
from academic_core.domain.circuits.math.trig import decimal_atan2
from academic_core.domain.circuits.satcom.itu_grid import _dec

ENGINE_VERSION = "ae-look-angles/2"

_D = Decimal
WGS84_A_KM = _D("6378.137")
WGS84_INV_F = _D("298.257223563")
GSO_RADIUS_KM = _D("42164.2")     # ver docstring del módulo (fuente y salvedad)


@dataclass(frozen=True)
class LookAngles:
    elevation_deg: Decimal      # ν
    azimuth_deg: Decimal        # α, en (−180°, 180°]
    range_km: Decimal           # R


def _rad(deg: Decimal, ctx) -> Decimal:
    return ctx.divide(ctx.multiply(deg, decimal_pi()), 180)


def _deg(rad: Decimal, ctx) -> Decimal:
    return ctx.divide(ctx.multiply(rad, 180), decimal_pi())


def _ecef(lat: Decimal, lon: Decimal, h: Decimal, a: Decimal, f: Decimal, ctx) -> tuple:
    """Ecs. (6)-(8)."""
    sp, cp = decimal_sin(lat), decimal_cos(lat)
    sl, cl = decimal_sin(lon), decimal_cos(lon)
    e2 = ctx.subtract(ctx.multiply(2, f), ctx.multiply(f, f))
    n = ctx.divide(a, ctx.sqrt(ctx.subtract(1, ctx.multiply(e2, ctx.multiply(sp, sp)))))
    nh = ctx.add(n, h)
    one_f = ctx.subtract(1, f)
    return (ctx.multiply(ctx.multiply(nh, cp), cl), ctx.multiply(ctx.multiply(nh, cp), sl),
            ctx.multiply(ctx.add(ctx.multiply(n, ctx.multiply(one_f, one_f)), h), sp))


def geodetic_look_angles(*, origin_latitude_deg: object, origin_longitude_deg: object, origin_height_km: object,
                         target_latitude_deg: object, target_longitude_deg: object, target_height_km: object,
                         semi_major_axis_km: object = WGS84_A_KM,
                         inverse_flattening: object = WGS84_INV_F) -> LookAngles:
    """ν, α y R desde el origen (lat, lon, h) al destino (lat, lon, h). ``semi_major_axis_km`` e
    ``inverse_flattening`` son los de WGS 84; solo se cambian para contrastes (p. ej. esfera)."""
    ctx = make_context()
    a = _dec(semi_major_axis_km, "semieje mayor")
    inv_f = _dec(inverse_flattening, "inverso del aplanamiento")
    if a <= 0 or (inv_f != 0 and inv_f <= 1):
        raise ControlError(ControlStatus.INVALID, "P.1511 §3: a > 0 y 1/f > 1 (o 0 para una esfera)")
    f = ctx.divide(1, inv_f) if inv_f != 0 else _D(0)
    vals = {}
    for key, v, label in (("pg", origin_latitude_deg, "latitud del origen"),
                          ("lg", origin_longitude_deg, "longitud del origen"),
                          ("hg", origin_height_km, "altura del origen"),
                          ("ps", target_latitude_deg, "latitud del destino"),
                          ("ls", target_longitude_deg, "longitud del destino"),
                          ("hs", target_height_km, "altura del destino")):
        vals[key] = _dec(v, label)
    for key in ("pg", "ps"):
        if abs(vals[key]) > 90:
            raise ControlError(ControlStatus.INVALID, "P.1511 §3: latitud fuera de [−90°, 90°]")
    for key in ("hg", "hs"):
        if vals[key] <= ctx.minus(a):
            raise ControlError(ControlStatus.INVALID, "P.1511 §3: altura por debajo del centro de la Tierra")
    pg, lg = _rad(vals["pg"], ctx), _rad(vals["lg"], ctx)
    g = _ecef(pg, lg, vals["hg"], a, f, ctx)
    s = _ecef(_rad(vals["ps"], ctx), _rad(vals["ls"], ctx), vals["hs"], a, f, ctx)
    x, y, z = (ctx.subtract(s[i], g[i]) for i in range(3))                       # ec. (5)
    sp, cp = decimal_sin(pg), decimal_cos(pg)
    sl, cl = decimal_sin(lg), decimal_cos(lg)
    e = ctx.add(ctx.multiply(ctx.minus(sl), x), ctx.multiply(cl, y))             # ecs. (9)-(10)
    n = ctx.add(ctx.subtract(ctx.multiply(ctx.minus(ctx.multiply(sp, cl)), x), ctx.multiply(ctx.multiply(sp, sl), y)),
                ctx.multiply(cp, z))
    u = ctx.add(ctx.add(ctx.multiply(ctx.multiply(cp, cl), x), ctx.multiply(ctx.multiply(cp, sl), y)),
                ctx.multiply(sp, z))
    horiz = ctx.sqrt(ctx.add(ctx.multiply(e, e), ctx.multiply(n, n)))
    nu = _deg(decimal_atan2(u, horiz, ctx), ctx)                                 # ec. (11)
    alpha = _deg(decimal_atan2(e, n, ctx), ctx)                                  # ec. (12)
    r = ctx.sqrt(ctx.add(ctx.add(ctx.multiply(x, x), ctx.multiply(y, y)), ctx.multiply(z, z)))   # ec. (13)
    return LookAngles(nu, alpha, r)


def gso_look_angles(*, latitude_deg: object, longitude_deg: object, height_km: object,
                    satellite_longitude_deg: object, orbit_radius_km: object = GSO_RADIUS_KM,
                    semi_major_axis_km: object = WGS84_A_KM, inverse_flattening: object = WGS84_INV_F) -> LookAngles:
    """ν, α y R de una estación (lat, lon, h sobre el elipsoide) a un GSO en la longitud dada (P.1511-3 §3)."""
    r = _dec(orbit_radius_km, "radio de la órbita")
    a = _dec(semi_major_axis_km, "semieje mayor")
    if r <= a:
        raise ControlError(ControlStatus.INVALID, "radio de la órbita GSO no mayor que el semieje terrestre")
    return geodetic_look_angles(origin_latitude_deg=latitude_deg, origin_longitude_deg=longitude_deg,
                                origin_height_km=height_km, target_latitude_deg=_D(0),
                                target_longitude_deg=satellite_longitude_deg,
                                target_height_km=make_context().subtract(r, a),
                                semi_major_axis_km=a, inverse_flattening=inverse_flattening)


def elevation_from_statement(*, elevation_deg: object, satellite_longitude_deg: object, latitude_deg: object,
                             longitude_deg: object, height_km: object) -> Decimal:
    """θ del enunciado: dado (``elevation_deg``) o calculado para un GSO en ``satellite_longitude_deg``
    con ``gso_look_angles`` (exactamente uno de los dos). Lo usan las cadenas desde lat/lon."""
    if (elevation_deg is None) == (satellite_longitude_deg is None):
        raise ControlError(ControlStatus.INVALID, "dar θ o la longitud del satélite GSO (exactamente uno)")
    if elevation_deg is not None:
        return _dec(elevation_deg, "elevación")
    return gso_look_angles(latitude_deg=latitude_deg, longitude_deg=longitude_deg, height_km=height_km,
                           satellite_longitude_deg=satellite_longitude_deg).elevation_deg
