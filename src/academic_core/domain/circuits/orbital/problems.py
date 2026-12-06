# SPDX-License-Identifier: MIT
"""AE transfers: entradas de enunciado (NUEVO).

Puntos de entrada públicos que reciben los datos **tal como los escribe
un enunciado** (texto «valor unidad», ver :mod:`.statement`) y devuelven el
resultado del motor ya verificado. Si la verificación por segundo camino
no cuadra se lanza ``ControlError(INCONSISTENT)``: no se devuelve un
resultado sin verificar.

Las distancias en ``AU`` exigen que el enunciado fije la UA (argumento
``au``); el motor no tiene una UA por defecto, para no mezclar en
silencio la UA de la IAU (149 597 870,7 km) con la de un enunciado.

Diccionario de un planeta (todas las claves son texto con unidad):

- ``mu``: parámetro gravitatorio (``km^3/s^2`` o ``m^3/s^2``);
- ``radius``: radio del planeta (solo si hay aparcamiento por altitud o
  pericentro en radios planetarios);
- ``distance``: radio de su órbita heliocéntrica (``AU``, ``km``, ``m``);
- ``parking_altitude``: altitud de la órbita de aparcamiento sobre la
  superficie.
"""

from __future__ import annotations

from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import make_context
from academic_core.domain.circuits.orbital import statement as S
from academic_core.domain.circuits.orbital.interplanetary import (
    GravityAssist,
    HohmannPhasing,
    InterplanetaryHohmann,
    RoundTrip,
    SynodicResult,
    gravity_assist,
    hohmann_phasing,
    interplanetary_hohmann,
    round_trip,
    synodic_period,
)
from academic_core.domain.circuits.orbital.transfers import (
    HohmannTransfer,
    hohmann_transfer,
    require_verified,
)


def _req(d: dict, key: str, who: str) -> str:
    if not isinstance(d, dict):
        raise ControlError(ControlStatus.INVALID, f"{who}: se esperaba un diccionario de datos")
    if key not in d:
        raise ControlError(ControlStatus.INVALID, f"{who}: falta el dato «{key}»")
    return d[key]


def _parking_radius(planet: dict, who: str) -> Decimal:
    radius = S.parse_positive(_req(planet, "radius", who), "length", label=f"{who}: radio")
    alt = S.parse_nonnegative(_req(planet, "parking_altitude", who), "length",
                              label=f"{who}: altitud de aparcamiento")
    return make_context().add(radius, alt)


def hohmann_alrededor(*, mu: str, r1: str | None = None, r2: str | None = None,
                      body_radius: str | None = None, altitude_1: str | None = None,
                      altitude_2: str | None = None, au: str | None = None) -> HohmannTransfer:
    """Hohmann entre órbitas circulares de un mismo cuerpo.

    Se da cada órbita por su radio (``r1``/``r2``) **o** por su altitud
    (``altitude_1``/``altitude_2``) junto con ``body_radius``. Radios en
    ``AU`` exigen ``au`` (la UA del enunciado).
    """
    mu_v = S.parse_positive(mu, "mu", label="mu")

    def radius(r: str | None, alt: str | None, k: int) -> Decimal:
        if (r is None) == (alt is None):
            raise ControlError(ControlStatus.INVALID,
                               f"órbita {k}: da el radio o la altitud (uno de los dos)")
        if r is not None:
            return S.parse_positive(r, "length", label=f"r{k}", au=au)
        if body_radius is None:
            raise ControlError(ControlStatus.INVALID,
                               f"órbita {k}: con altitud hace falta el radio del cuerpo")
        return make_context().add(S.parse_positive(body_radius, "length", label="radio del cuerpo"),
                                  S.parse_nonnegative(alt, "length", label=f"altitud {k}"))

    res = hohmann_transfer(radius(r1, altitude_1, 1), radius(r2, altitude_2, 2), mu_v)
    require_verified(res.checks, "Hohmann")
    return res


def hohmann_interplanetario(*, mu_sun: str, departure: dict, target: dict,
                            au: str) -> InterplanetaryHohmann:
    """Hohmann entre planetas con aparcamiento circular en salida y llegada."""
    res = interplanetary_hohmann(
        mu_sun_m3_s2=S.parse_positive(mu_sun, "mu", label="mu del Sol"),
        au_m=S.parse_positive(au, "length", label="1 AU"),
        r_dep_orbit_m=S.parse_positive(_req(departure, "distance", "salida"), "length",
                                       label="salida: distancia al Sol", au=au),
        r_tar_orbit_m=S.parse_positive(_req(target, "distance", "llegada"), "length",
                                       label="llegada: distancia al Sol", au=au),
        mu_dep_m3_s2=S.parse_positive(_req(departure, "mu", "salida"), "mu", label="salida: mu"),
        mu_tar_m3_s2=S.parse_positive(_req(target, "mu", "llegada"), "mu", label="llegada: mu"),
        r_park_dep_m=_parking_radius(departure, "salida"),
        r_park_tar_m=_parking_radius(target, "llegada"),
    )
    if not res.verified:
        require_verified(res.heliocentric.checks + res.checks, "Hohmann interplanetaria")
    return res


def periodo_sinodico(*, mu_sun: str, distance_1: str, distance_2: str,
                     au: str | None = None) -> SynodicResult:
    """Periodos de dos órbitas circulares heliocéntricas y su periodo sinódico."""
    res = synodic_period(
        mu_sun_m3_s2=S.parse_positive(mu_sun, "mu", label="mu del Sol"),
        r1_m=S.parse_positive(distance_1, "length", label="distancia 1", au=au),
        r2_m=S.parse_positive(distance_2, "length", label="distancia 2", au=au),
    )
    require_verified(res.checks, "periodo sinódico")
    return res


def fechas_hohmann(*, mu_sun: str, distance_1: str, distance_2: str,
                   theta_1: str, theta_2: str, au: str | None = None) -> HohmannPhasing:
    """Épocas de salida y llegada (relativas a la época común ``t0``)."""
    res = hohmann_phasing(
        mu_sun_m3_s2=S.parse_positive(mu_sun, "mu", label="mu del Sol"),
        r1_m=S.parse_positive(distance_1, "length", label="distancia 1", au=au),
        r2_m=S.parse_positive(distance_2, "length", label="distancia 2", au=au),
        theta1_t0_rad=S.parse(theta_1, "angle", label="θ1(t0)"),
        theta2_t0_rad=S.parse(theta_2, "angle", label="θ2(t0)"),
    )
    require_verified(res.checks, "fechas de Hohmann")
    return res


def ida_y_vuelta(*, mu_sun: str, distance_home: str, distance_target: str,
                 au: str | None = None) -> RoundTrip:
    """Misión de ida y vuelta con dos Hohmann y estancia mínima."""
    res = round_trip(
        mu_sun_m3_s2=S.parse_positive(mu_sun, "mu", label="mu del Sol"),
        r_home_m=S.parse_positive(distance_home, "length", label="distancia de origen", au=au),
        r_target_m=S.parse_positive(distance_target, "length", label="distancia de destino", au=au),
    )
    require_verified(res.checks, "ida y vuelta")
    return res


def asistencia_gravitatoria(*, mu_sun: str, mu_planet: str, distance: str, v_inf: str,
                            pericenter: str | None = None,
                            pericenter_in_radii: str | None = None,
                            planet_radius: str | None = None,
                            au: str | None = None) -> GravityAssist:
    """Asistencia gravitatoria simétrica.

    El pericentro se da como distancia al centro (``pericenter``) **o** en
    radios planetarios (``pericenter_in_radii`` con ``planet_radius``),
    como lo escriba el enunciado.
    """
    if (pericenter is None) == (pericenter_in_radii is None):
        raise ControlError(ControlStatus.INVALID,
                           "da el pericentro como distancia o en radios planetarios (uno de los dos)")
    if pericenter is not None:
        rp = S.parse_positive(pericenter, "length", label="pericentro")
    else:
        if planet_radius is None:
            raise ControlError(ControlStatus.INVALID,
                               "pericentro en radios planetarios: falta el radio del planeta")
        try:
            k = Decimal(str(pericenter_in_radii).strip())
        except Exception:
            raise ControlError(ControlStatus.INVALID, "pericentro en radios: número no válido")
        if not k.is_finite() or k < 1:
            raise ControlError(ControlStatus.INVALID,
                               "pericentro en radios debe ser >= 1 (por debajo, choca con el planeta)")
        rp = make_context().multiply(
            k, S.parse_positive(planet_radius, "length", label="radio del planeta"))
    if planet_radius is not None and pericenter is not None:
        if rp < S.parse_positive(planet_radius, "length", label="radio del planeta"):
            raise ControlError(ControlStatus.INVALID,
                               "el pericentro queda por debajo de la superficie del planeta")
    res = gravity_assist(
        mu_sun_m3_s2=S.parse_positive(mu_sun, "mu", label="mu del Sol"),
        r_planet_orbit_m=S.parse_positive(distance, "length", label="distancia al Sol", au=au),
        mu_planet_m3_s2=S.parse_positive(mu_planet, "mu", label="mu del planeta"),
        periapsis_m=rp,
        v_inf_m_s=S.parse_positive(v_inf, "speed", label="V∞"),
    )
    require_verified(res.checks, "asistencia gravitatoria")
    return res
