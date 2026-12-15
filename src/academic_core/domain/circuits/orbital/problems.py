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

import dataclasses
import re
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import decimal_cos, decimal_sqrt, make_context
from academic_core.domain.circuits.math.trig import decimal_pi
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
from academic_core.domain.circuits.orbital.maneuvers import (
    BiellipticTransfer,
    CircularOrbit,
    HohmannPlaneChange,
    HyperbolicExcess,
    LaunchBudget,
    OneTangentBurn,
    OptimalPlaneSplit,
    PlaneAngle,
    PlaneChange,
    SphereOfInfluence,
    bielliptic_transfer,
    circular_orbit,
    circular_orbit_from_period,
    hohmann_optimal_plane_split,
    hohmann_with_plane_change,
    hyperbolic_excess,
    launch_budget,
    one_tangent_burn,
    plane_change,
    plane_change_angle,
    sphere_of_influence,
)
from academic_core.domain.circuits.orbital import lambert as LB
from academic_core.domain.circuits.orbital import orbit_state as OS
from academic_core.domain.circuits.orbital import rocket as RK
from academic_core.domain.circuits.orbital import ascent as AS
from academic_core.domain.circuits.orbital import ground as GR
from academic_core.domain.circuits.orbital import orbit_design as OD
from academic_core.domain.circuits.orbital import state_vector as SV
from academic_core.domain.circuits.orbital.rocket import (
    MultistageRocket,
    RocketBurn,
    SpecificImpulse,
    Stage,
    Thrust,
    burn_for_time,
    burn_time_for_delta_v,
    multistage,
    propellant_for_delta_v,
    specific_impulse,
    thrust,
    tsiolkovsky,
)
from academic_core.domain.circuits.orbital.transfers import (
    HohmannTransfer,
    compare,
    compare_abs,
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


def _orbit_radius(*, mu: Decimal, r: str | None, altitude: str | None,
                  period: str | None, body_radius: str | None, who: str,
                  au: str | None = None) -> Decimal:
    """Radio de una órbita circular dado como radio, altitud o periodo (uno solo)."""
    given = [x is not None for x in (r, altitude, period)]
    if sum(given) != 1:
        raise ControlError(ControlStatus.INVALID,
                           f"{who}: da el radio, la altitud o el periodo (uno solo)")
    if r is not None:
        return S.parse_positive(r, "length", label=f"{who}: radio", au=au)
    if period is not None:
        return circular_orbit_from_period(
            S.parse_positive(period, "time", label=f"{who}: periodo"), mu).r_m
    if body_radius is None:
        raise ControlError(ControlStatus.INVALID,
                           f"{who}: con altitud hace falta el radio del cuerpo")
    return make_context().add(S.parse_positive(body_radius, "length", label="radio del cuerpo"),
                              S.parse_nonnegative(altitude, "length", label=f"{who}: altitud"))


def hohmann_alrededor(*, mu: str, r1: str | None = None, r2: str | None = None,
                      body_radius: str | None = None, altitude_1: str | None = None,
                      altitude_2: str | None = None, period_1: str | None = None,
                      period_2: str | None = None, au: str | None = None,
                      raise_2: str | None = None) -> HohmannTransfer:
    """Hohmann entre órbitas circulares de un mismo cuerpo.

    Cada órbita se da por su radio (``r1``/``r2``), por su altitud
    (``altitude_1``/``altitude_2``, con ``body_radius``) **o** por su
    periodo (``period_1``/``period_2``, p. ej. la geosíncrona con el día
    sidéreo que fije el enunciado). Radios en ``AU`` exigen ``au``. La órbita 2
    también puede darse como «``raise_2`` más alta» que la 1 (r2 = r1 + raise_2;
    negativo, más baja).
    """
    mu_v = S.parse_positive(mu, "mu", label="mu")
    r1_v = _orbit_radius(mu=mu_v, r=r1, altitude=altitude_1, period=period_1,
                         body_radius=body_radius, who="órbita 1", au=au)
    if raise_2 is not None:
        if r2 is not None or altitude_2 is not None or period_2 is not None:
            raise ControlError(ControlStatus.INVALID, "órbita 2: dé raise_2 o r2/altitude_2/period_2 (uno)")
        r2_v = make_context().add(r1_v, S.parse(raise_2, "length", label="subida de la órbita 2"))
        if r2_v <= 0:
            raise ControlError(ControlStatus.INVALID, "órbita 2: radio no positivo")
    else:
        r2_v = _orbit_radius(mu=mu_v, r=r2, altitude=altitude_2, period=period_2,
                             body_radius=body_radius, who="órbita 2", au=au)
    res = hohmann_transfer(r1_v, r2_v, mu_v)
    require_verified(res.checks, "Hohmann")
    if au is not None:
        res = dataclasses.replace(res, au_m=S.parse_positive(au, "length", label="1 AU"))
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
                   theta_1: str, theta_2: str, au: str | None = None,
                   epoch: str | None = None) -> HohmannPhasing:
    """Épocas de salida y llegada (relativas a la época común ``t0``).

    ``epoch`` es la fecha de calendario de ``t0`` tal como la da el enunciado
    («January 1, 2010»); con ella el resultado da también las fechas de salida y llegada.
    """
    res = hohmann_phasing(
        mu_sun_m3_s2=S.parse_positive(mu_sun, "mu", label="mu del Sol"),
        r1_m=S.parse_positive(distance_1, "length", label="distancia 1", au=au),
        r2_m=S.parse_positive(distance_2, "length", label="distancia 2", au=au),
        theta1_t0_rad=S.parse(theta_1, "angle", label="θ1(t0)"),
        theta2_t0_rad=S.parse(theta_2, "angle", label="θ2(t0)"),
        epoch=None if epoch is None else S.parse_date(epoch, label="fecha de t0"),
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


# -- AE maniobras: órbitas de un cuerpo -----------------------------------------

def _orbit_kw(mu_v: Decimal, kw: dict, suffix: str, who: str, body_radius, au=None) -> Decimal:
    return _orbit_radius(mu=mu_v, r=kw["r"], altitude=kw["altitude"], period=kw["period"],
                         body_radius=body_radius, who=who, au=au)


def orbita_circular(*, mu: str, r: str | None = None, altitude: str | None = None,
                    period: str | None = None, body_radius: str | None = None,
                    au: str | None = None, raise_by: str | None = None) -> CircularOrbit:
    """Órbita circular: velocidad, periodo, radio y velocidad de escape.

    Con ``raise_by`` la órbita es la dada (por radio, altitud o periodo) subida esa distancia
    (p. ej. «cementerio 300 km por encima de la GEO»)."""
    mu_v = S.parse_positive(mu, "mu", label="mu")
    if raise_by is not None:
        base = _orbit_radius(mu=mu_v, r=r, altitude=altitude, period=period,
                             body_radius=body_radius, who="órbita", au=au)
        res = circular_orbit(make_context().add(base, S.parse(raise_by, "length", label="subida")), mu_v)
    elif period is not None and r is None and altitude is None:
        res = circular_orbit_from_period(S.parse_positive(period, "time", label="periodo"), mu_v)
        if body_radius is not None:
            res = dataclasses.replace(res, body_radius_m=S.parse_positive(body_radius, "length",
                                                                          label="radio del cuerpo"))
    else:
        res = circular_orbit(_orbit_radius(mu=mu_v, r=r, altitude=altitude, period=period,
                                           body_radius=body_radius, who="órbita", au=au), mu_v)
    require_verified(res.checks, "órbita circular")
    return res


def cambio_de_plano(*, mu: str, inclination_1: str, inclination_2: str,
                    r: str | None = None, altitude: str | None = None,
                    period: str | None = None, body_radius: str | None = None,
                    raan_1: str | None = None, raan_2: str | None = None,
                    a: str | None = None) -> PlaneChange:
    """Cambio de plano simple en una órbita circular (mismo tamaño).

    Con ``raan_1`` y ``raan_2`` el giro es el ángulo entre los planos (i, Ω) (cambio combinado de
    inclinación y nodo). Con ``mu`` canónico («1 DU^3/TU^2») el radio se da en DU (``r`` o ``a``, que
    en la órbita circular es el radio) y la velocidad sale en DU/TU (en ``v_m_s``/``dv_m_s``,
    ``units = "canonical"``)."""
    if (raan_1 is None) != (raan_2 is None):
        raise ControlError(ControlStatus.INVALID, "dé los dos nodos ascendentes (Ω1 y Ω2) o ninguno")
    if a is not None and r is not None:
        raise ControlError(ControlStatus.INVALID, "dé el radio o el semieje mayor (uno)")
    i1 = S.parse(inclination_1, "angle", label="inclinación inicial")
    i2 = S.parse(inclination_2, "angle", label="inclinación final")
    if raan_1 is None:
        turn = make_context().subtract(i1, i2)
    else:
        ang = plane_change_angle(i1, S.parse(raan_1, "angle", label="Ω inicial"),
                                 i2, S.parse(raan_2, "angle", label="Ω final"))
        require_verified(ang.checks, "ángulo de cambio de plano")
        turn = ang.angle_rad
    if _is_canonical(mu):
        if altitude is not None or period is not None or body_radius is not None:
            raise ControlError(ControlStatus.INVALID, "con mu canónico dé el radio en DU (r o a)")
        rr = r if r is not None else a
        if rr is None:
            raise ControlError(ControlStatus.INVALID, "con mu canónico dé el radio en DU (r o a)")
        mu_v = _canon(mu, "mu", "mu")
        radius = _canon(rr, "length", "radio")
        if radius <= 0 or mu_v <= 0:
            raise ControlError(ControlStatus.INVALID, "radio y mu deben ser > 0")
        res = dataclasses.replace(plane_change(circular_orbit(radius, mu_v).v_m_s, turn), units="canonical")
    else:
        mu_v = S.parse_positive(mu, "mu", label="mu")
        radius = _orbit_radius(mu=mu_v, r=r if r is not None else a, altitude=altitude, period=period,
                               body_radius=body_radius, who="órbita")
        res = plane_change(circular_orbit(radius, mu_v).v_m_s, turn)
    require_verified(res.checks, "cambio de plano")
    return res


def hohmann_con_cambio_de_plano(*, mu: str, inclination_1: str, inclination_2: str,
                                body_radius: str | None = None, **orbits: str) -> HohmannPlaneChange:
    """Hohmann con el cambio de plano combinado en la segunda maniobra.

    Órbitas por ``r1``/``altitude_1``/``period_1`` y ``r2``/``altitude_2``/``period_2``.
    """
    _only(orbits, {"r1", "altitude_1", "period_1", "r2", "altitude_2", "period_2"})
    mu_v = S.parse_positive(mu, "mu", label="mu")
    r1 = _orbit_kw(mu_v, _sfx(orbits, "1"), "", "órbita 1", body_radius)
    r2 = _orbit_kw(mu_v, _sfx(orbits, "2"), "", "órbita 2", body_radius)
    d = make_context().subtract(S.parse(inclination_1, "angle", label="inclinación inicial"),
                                S.parse(inclination_2, "angle", label="inclinación final"))
    res = hohmann_with_plane_change(r1, r2, mu_v, d)
    if not res.verified:
        require_verified(res.hohmann.checks + res.checks, "Hohmann con cambio de plano")
    return res


def maniobra_combinada(*, speed_1: str, speed_2: str, angle: str):
    """Δv de una sola maniobra que pasa de la velocidad v1 a v2 girando el plano un ángulo θ (ley de cosenos)."""
    from academic_core.domain.circuits.orbital.maneuvers import combined_burn
    res = combined_burn(S.parse_positive(speed_1, "speed", label="v1"), S.parse_positive(speed_2, "speed", label="v2"),
                        S.parse(angle, "angle", label="ángulo"))
    require_verified(res.checks, "maniobra combinada")
    return res


def angulo_cambio_de_plano(*, inclination_1: str, raan_1: str,
                           inclination_2: str, raan_2: str) -> PlaneAngle:
    """Ángulo de giro del plano orbital al cambiar inclinación y nodo ascendente."""
    res = plane_change_angle(S.parse(inclination_1, "angle", label="i inicial"),
                             S.parse(raan_1, "angle", label="Ω inicial"),
                             S.parse(inclination_2, "angle", label="i final"),
                             S.parse(raan_2, "angle", label="Ω final"))
    require_verified(res.checks, "ángulo de cambio de plano")
    return res


def un_impulso_tangente(*, mu: str, a_transfer: str | None = None, departure_dv: str | None = None,
                        body_radius: str | None = None, au: str | None = None,
                        **orbits: str) -> OneTangentBurn:
    """Transferencia de un impulso tangente (salida en el pericentro hacia fuera, en el apocentro hacia dentro).

    Órbitas por ``r1``/``altitude_1``/``period_1`` (salida) y
    ``r2``/``altitude_2``/``period_2`` (llegada). La elipse se da por su semieje (``a_transfer``)
    o por el Δv tangencial de salida sobre la circular (``departure_dv``, módulo; suma hacia fuera y
    resta hacia dentro): a sale de vis-viva.
    """
    _only(orbits, {"r1", "altitude_1", "period_1", "r2", "altitude_2", "period_2"})
    if (a_transfer is None) == (departure_dv is None):
        raise ControlError(ControlStatus.INVALID, "dé a_transfer o departure_dv (uno de los dos)")
    mu_v = S.parse_positive(mu, "mu", label="mu")
    r1 = _orbit_kw(mu_v, _sfx(orbits, "1"), "", "órbita 1", body_radius, au)
    r2 = _orbit_kw(mu_v, _sfx(orbits, "2"), "", "órbita 2", body_radius, au)
    if a_transfer is not None:
        a = S.parse_positive(a_transfer, "length", label="a de transferencia", au=au)
        dv = None
    else:
        ctx = make_context()
        dv = S.parse_positive(departure_dv, "speed", label="Δv de salida")
        vc = decimal_sqrt(ctx.divide(mu_v, r1))
        v = ctx.add(vc, dv) if r2 > r1 else ctx.subtract(vc, dv)
        if v <= 0:
            raise ControlError(ControlStatus.INVALID, "Δv de salida mayor que la velocidad circular")
        inv_a = ctx.subtract(ctx.divide(Decimal(2), r1), ctx.divide(ctx.multiply(v, v), mu_v))
        if inv_a <= 0:
            raise ControlError(ControlStatus.UNSUPPORTED, "Δv de salida de escape: la transferencia no es elíptica")
        a = ctx.divide(Decimal(1), inv_a)
    res = one_tangent_burn(r1, r2, a, mu_v)
    if dv is not None:
        res = dataclasses.replace(res, checks=res.checks + (
            compare("Δv de salida recalculado = dado", res.dv_a_m_s, dv, Decimal("1E-25")),))
    if au is not None:
        res = dataclasses.replace(res, au_m=S.parse_positive(au, "length", label="1 AU"))
    require_verified(res.checks, "un impulso tangente")
    return res


def maniobra_con_propulsante(*, maneuver: str, initial_mass: str, isp: str | None = None,
                             exhaust_velocity: str | None = None, **data):
    """Δv de una maniobra (``"apside"``: ``maniobra_en_apside``; ``"hohmann"``: ``hohmann_alrededor``) y el
    propulsante que consume con la masa inicial dada (Tsiolkovsky, c dada o c = g0·Isp)."""
    from academic_core.domain.circuits.orbital.maneuvers import ManeuverPropellant
    if maneuver == "apside":
        man = maniobra_en_apside(**data)
        dv = man.dv_m_s
    elif maneuver == "hohmann":
        man = hohmann_alrededor(**data)
        dv = man.dv_total_m_s
    else:
        raise ControlError(ControlStatus.INVALID, "maneuver: 'apside' o 'hohmann'")
    burn = propulsante_desde_masa_inicial(initial_mass=initial_mass, delta_v=f"{dv} m/s",
                                          exhaust_velocity=exhaust_velocity, isp=isp)
    return ManeuverPropellant(man, burn)


def maniobra_en_apside(*, mu: str, body_radius: str | None = None, inclination_1: str = "0 deg",
                       inclination_2: str = "0 deg", **orbits: str):
    """Maniobra impulsiva en el ápside común de dos órbitas (coplanarias o con Δi = i1 − i2).

    Cada órbita k (1, 2) por ``altitude_k`` o ``r_k`` (circular) o por ``perigee_altitude_k`` y
    ``apogee_altitude_k`` (o ``r_perigee_k`` y ``r_apogee_k``); las altitudes exigen ``body_radius``.
    El motor busca el ápside común y da v en cada órbita y el Δv (ley de cosenos)."""
    from academic_core.domain.circuits.orbital.maneuvers import apsis_maneuver
    keys = {"altitude", "r", "perigee_altitude", "apogee_altitude", "r_perigee", "r_apogee"}
    _only(orbits, {f"{k}_{n}" for k in keys for n in ("1", "2")})
    ctx = make_context()

    def length(text: str, alt: bool, label: str) -> Decimal:
        if not alt:
            return S.parse_positive(text, "length", label=label)
        if body_radius is None:
            raise ControlError(ControlStatus.INVALID, f"{label}: con altitudes hace falta body_radius")
        return ctx.add(S.parse_positive(body_radius, "length", label="radio del cuerpo"),
                       S.parse_nonnegative(text, "length", label=label))

    def apsides(n: str) -> tuple:
        given = {k: orbits[f"{k}_{n}"] for k in keys if orbits.get(f"{k}_{n}") is not None}
        if set(given) in ({"altitude"}, {"r"}):
            (k, t), = given.items()
            r = length(t, k == "altitude", f"órbita {n}")
            return r, r
        if set(given) == {"perigee_altitude", "apogee_altitude"}:
            return (length(given["perigee_altitude"], True, f"perigeo {n}"),
                    length(given["apogee_altitude"], True, f"apogeo {n}"))
        if set(given) == {"r_perigee", "r_apogee"}:
            return (length(given["r_perigee"], False, f"perigeo {n}"),
                    length(given["r_apogee"], False, f"apogeo {n}"))
        raise ControlError(ControlStatus.INVALID,
                           f"órbita {n}: dé altitude/r (circular) o perigeo y apogeo (altitudes o radios)")

    (rp1, ra1), (rp2, ra2) = apsides("1"), apsides("2")
    di = ctx.subtract(S.parse(inclination_1, "angle", label="inclinación 1"),
                      S.parse(inclination_2, "angle", label="inclinación 2"))
    res = apsis_maneuver(rp1, ra1, rp2, ra2, S.parse_positive(mu, "mu", label="mu"), di)
    require_verified(res.checks, "maniobra en un ápside")
    return res


def fase_salida_un_impulso(*, target_angular_velocity: str, **transfer: str) -> Decimal:
    """Ángulo de fase en la salida (grados) de una transferencia de un impulso tangente.

    ``transfer`` son los datos de :func:`un_impulso_tangente`; la velocidad
    angular del destino se da con unidad (p. ej. ``"0.5240 deg/day"``).
    """
    res = un_impulso_tangente(**transfer)
    return res.departure_phase_angle_deg(
        S.parse_positive(target_angular_velocity, "angular_rate",
                         label="velocidad angular del destino"))


def transferencia_bieliptica(*, mu: str, rb: str, body_radius: str | None = None,
                             time_unit: str | None = None, **orbits: str) -> BiellipticTransfer:
    """Bielíptica entre dos órbitas circulares con apocentro intermedio ``rb``.

    Con ``mu`` canónico («1 DU^3/TU^2») el enunciado fija DU = ``body_radius``; las órbitas van como
    altitudes (km sobre ese radio) o radios en DU, y ``rb`` en DU. ``time_unit`` (opcional) es la TU
    del enunciado, para pasar el Δv a km/s y el tiempo a horas."""
    if _is_canonical(mu):
        _only(orbits, {"r1", "altitude_1", "r2", "altitude_2"})
        du = S.parse_positive(body_radius, "length", label="radio del cuerpo (fija la DU)")
        ctx = make_context()

        def radius(k: str) -> Decimal:
            r, alt = orbits.get(f"r{k}"), orbits.get(f"altitude_{k}")
            if (r is None) == (alt is None):
                raise ControlError(ControlStatus.INVALID, f"órbita {k}: da r{k} (DU) o altitude_{k} (uno)")
            if r is not None:
                return _canon(r, "length", f"r{k}")
            return ctx.add(Decimal(1), ctx.divide(S.parse_nonnegative(alt, "length", label=f"altitud {k}"), du))

        tu = None if time_unit is None else S.parse_positive(time_unit, "time", label="TU")
        res = bielliptic_transfer(radius("1"), radius("2"), _canon(rb, "length", "rb"), _canon(mu, "mu", "mu"))
        require_verified(res.checks, "bielíptica")
        return dataclasses.replace(res, units="canonical", du_m=du, tu_s=tu)
    if time_unit is not None:
        raise ControlError(ControlStatus.INVALID, "time_unit solo con mu canónico")
    _only(orbits, {"r1", "altitude_1", "period_1", "r2", "altitude_2", "period_2"})
    mu_v = S.parse_positive(mu, "mu", label="mu")
    r1 = _orbit_kw(mu_v, _sfx(orbits, "1"), "", "órbita 1", body_radius)
    r2 = _orbit_kw(mu_v, _sfx(orbits, "2"), "", "órbita 2", body_radius)
    res = bielliptic_transfer(r1, r2, S.parse_positive(rb, "length", label="rb"), mu_v)
    require_verified(res.checks, "bielíptica")
    return res


def exceso_hiperbolico(*, mu: str, burnout_speed: str | None = None, r: str | None = None,
                       altitude: str | None = None, body_radius: str | None = None,
                       speed_above_escape: str | None = None) -> HyperbolicExcess:
    """V∞ a partir de la velocidad de apagado a una altitud o radio, dada directamente o como
    «``speed_above_escape`` por encima de la de escape local»."""
    mu_v = S.parse_positive(mu, "mu", label="mu")
    radius = _orbit_radius(mu=mu_v, r=r, altitude=altitude, period=None,
                           body_radius=body_radius, who="apagado")
    if (burnout_speed is None) == (speed_above_escape is None):
        raise ControlError(ControlStatus.INVALID, "dé la velocidad de apagado o el exceso sobre la de escape (uno)")
    if burnout_speed is not None:
        v = S.parse_positive(burnout_speed, "speed", label="v de apagado")
    else:
        extra = S.parse_positive(speed_above_escape, "speed", label="exceso sobre la de escape")
        v = make_context().add(circular_orbit(radius, mu_v).v_escape_m_s, extra)
    res = hyperbolic_excess(v, radius, mu_v)
    if speed_above_escape is not None:
        res = dataclasses.replace(res, checks=res.checks + (
            compare("v − v_esc = exceso dado", make_context().subtract(res.v_burnout_m_s, res.v_escape_m_s),
                    S.parse_positive(speed_above_escape, "speed", label="exceso sobre la de escape")),))
    require_verified(res.checks, "exceso hiperbólico")
    return res


def punto_equilibrio_gravitatorio(*, mu_1: str, mu_2: str, distance: str, au: str | None = None):
    """Punto entre dos cuerpos donde sus atracciones gravitatorias se igualan (distancia desde el 1)."""
    res = OS.gravity_equilibrium(S.parse_positive(mu_1, "mu", label="μ1"),
                                 S.parse_positive(mu_2, "mu", label="μ2"),
                                 S.parse_positive(distance, "length", label="distancia", au=au))
    require_verified(res.checks, "punto de equilibrio gravitatorio")
    return res


def esfera_de_influencia(*, distance: str, planet_mass: str, sun_mass: str,
                         au: str | None = None) -> SphereOfInfluence:
    """Radio de la esfera de influencia (Laplace)."""
    res = sphere_of_influence(S.parse_positive(distance, "length", label="distancia", au=au),
                              S.parse_positive(planet_mass, "mass", label="masa del planeta"),
                              S.parse_positive(sun_mass, "mass", label="masa del Sol"))
    require_verified(res.checks, "esfera de influencia")
    return res


def _sfx(orbits: dict, k: str) -> dict:
    return {"r": orbits.get(f"r{k}"), "altitude": orbits.get(f"altitude_{k}"),
            "period": orbits.get(f"period_{k}")}


def _only(given: dict, allowed: set) -> None:
    extra = sorted(set(given) - allowed)
    if extra:
        raise ControlError(ControlStatus.INVALID, f"datos no reconocidos: {', '.join(extra)}")


# -- AE maniobras: propulsión ------------------------------------------------------

def empuje(*, mass_flow: str, exhaust_velocity: str, exit_pressure: str, exit_area: str,
           ambient_pressure: str | None = None, vacuum: bool = False) -> Thrust:
    """Empuje del motor; en vacío (``vacuum=True``) la presión ambiente es 0."""
    if vacuum == (ambient_pressure is not None):
        raise ControlError(ControlStatus.INVALID,
                           "da la presión ambiente o indica vacío (uno de los dos)")
    pa = Decimal(0) if vacuum else S.parse_nonnegative(ambient_pressure, "pressure",
                                                       label="presión ambiente")
    res = thrust(S.parse_positive(mass_flow, "mass_flow", label="caudal másico"),
                 S.parse_positive(exhaust_velocity, "speed", label="velocidad de salida"),
                 S.parse_nonnegative(exit_pressure, "pressure", label="presión de salida"),
                 pa, S.parse_positive(exit_area, "area", label="área de salida"))
    require_verified(res.checks, "empuje")
    return res


def impulso_especifico(*, thrust: str, mass_flow: str) -> SpecificImpulse:
    res = specific_impulse(S.parse_positive(thrust, "force", label="empuje"),
                           S.parse_positive(mass_flow, "mass_flow", label="caudal másico"))
    require_verified(res.checks, "impulso específico")
    return res


def delta_v_cohete(*, initial_mass: str, final_mass: str, exhaust_velocity: str) -> RocketBurn:
    res = tsiolkovsky(S.parse_positive(initial_mass, "mass", label="masa inicial"),
                      S.parse_positive(final_mass, "mass", label="masa final"),
                      S.parse_positive(exhaust_velocity, "speed", label="velocidad de salida"))
    require_verified(res.checks, "ecuación del cohete")
    return res


def delta_v_encendido(*, initial_mass: str, mass_flow: str, exhaust_velocity: str,
                      burn_time: str) -> RocketBurn:
    res = burn_for_time(S.parse_positive(initial_mass, "mass", label="masa inicial"),
                        S.parse_positive(mass_flow, "mass_flow", label="caudal másico"),
                        S.parse_positive(exhaust_velocity, "speed", label="velocidad de salida"),
                        S.parse_nonnegative(burn_time, "time", label="duración"))
    require_verified(res.checks, "encendido")
    return res


def propulsante_necesario(*, dry_mass: str, exhaust_velocity: str, delta_v: str) -> RocketBurn:
    res = propellant_for_delta_v(S.parse_positive(dry_mass, "mass", label="masa seca"),
                                 S.parse_positive(exhaust_velocity, "speed",
                                                  label="velocidad de salida"),
                                 S.parse_nonnegative(delta_v, "speed", label="Δv"))
    require_verified(res.checks, "propulsante necesario")
    return res


def propulsante_desde_masa_inicial(*, initial_mass: str, delta_v: str, exhaust_velocity: str | None = None,
                                   isp: str | None = None) -> RocketBurn:
    """Propulsante y fracción de propulsante para un Δv con masa inicial dada (c dada o c = g0·Isp, g0 estándar)."""
    from academic_core.domain.circuits.orbital.rocket import G0_STANDARD, propellant_from_initial_mass
    if (exhaust_velocity is None) == (isp is None):
        raise ControlError(ControlStatus.INVALID, "da la velocidad de salida o el Isp (uno de los dos)")
    c = (S.parse_positive(exhaust_velocity, "speed", label="velocidad de salida") if exhaust_velocity is not None
         else make_context().multiply(G0_STANDARD, S.parse_positive(isp, "time", label="Isp")))
    res = propellant_from_initial_mass(S.parse_positive(initial_mass, "mass", label="masa inicial"), c,
                                       S.parse_nonnegative(delta_v, "speed", label="Δv"))
    require_verified(res.checks, "propulsante desde la masa inicial")
    return res


def cohete_ideal(*, dry_mass: str, isp: str, g0: str = "9.80665 m/s^2", propellant_mass: str | None = None,
                 delta_v: str | None = None, mass_flow: str | None = None, burn_time: str | None = None):
    """Cohete ideal con gasto constante: empuje, aceleraciones inicial y final, Δv, propulsante y duración.
    ``g0`` es el del enunciado (por defecto el estándar)."""
    from academic_core.domain.circuits.orbital.rocket import ideal_rocket
    opt = lambda t, k, lab: None if t is None else S.parse_positive(t, k, label=lab)  # noqa: E731
    res = ideal_rocket(S.parse_positive(dry_mass, "mass", label="masa en seco"),
                       S.parse_positive(isp, "time", label="Isp"),
                       S.parse_positive(g0, "acceleration", label="g0"),
                       propellant_mass_kg=opt(propellant_mass, "mass", "masa de propulsante"),
                       delta_v_m_s=opt(delta_v, "speed", "Δv"),
                       mass_flow_kg_s=opt(mass_flow, "mass_flow", "gasto másico"),
                       burn_time_s=opt(burn_time, "time", "duración"))
    require_verified(res.checks, "cohete ideal")
    return res

def aceleracion_despegue_gasto_constante(*, total_mass: str, propellant_mass: str,
                                         burn_time: str, isp: str,
                                         g0: str = "9.80665 m/s^2"):
    """Aceleración neta en el despegue de un cohete ideal de gasto constante.

    Entrada literal de enunciado (masa total y propulsante dados); el motor
    deriva masa en seco y gasto. Devuelve el resultado de ``ideal_rocket``."""
    from academic_core.domain.circuits.orbital.rocket import ideal_rocket

    total = S.parse_positive(total_mass, "mass", label="masa total")
    prop = S.parse_positive(propellant_mass, "mass", label="masa de propulsante")
    if prop >= total:
        raise ControlError(ControlStatus.INVALID,
                           "el propulsante debe ser menor que la masa total")
    ctx = make_context()
    res = ideal_rocket(ctx.subtract(total, prop),
                       S.parse_positive(isp, "time", label="Isp"),
                       S.parse_positive(g0, "acceleration", label="g0"),
                       propellant_mass_kg=prop,
                       burn_time_s=S.parse_positive(burn_time, "time", label="duración"))
    require_verified(res.checks, "despegue gasto constante")
    return res

def aceleracion_neta_despegue_gasto_constante(*, total_mass: str, propellant_mass: str,
                                              burn_time: str, isp: str,
                                              g0: str = "9.80665 m/s^2") -> Decimal:
    """Aceleración neta (empuje/masa − g0) en el despegue vertical, gasto constante.

    Es la aceleración vivida por el vehículo al despegar (la de
    ``ideal_rocket`` es empuje/masa, sin restar la gravedad)."""
    res = aceleracion_despegue_gasto_constante(
        total_mass=total_mass, propellant_mass=propellant_mass,
        burn_time=burn_time, isp=isp, g0=g0)
    ctx = make_context()
    return ctx.subtract(res.acceleration_begin_m_s2,
                        S.parse_positive(g0, "acceleration", label="g0"))

def propulsante_suspension(*, mu: str, body_radius: str, height: str, dry_mass: str, isp: str,
                           time: str, g0: str = "9.80665 m/s^2"):
    """Propulsante para mantenerse suspendido a una altura sobre un cuerpo durante un tiempo."""
    from academic_core.domain.circuits.orbital.rocket import hover_burn
    r = make_context().add(S.parse_positive(body_radius, "length", label="radio del cuerpo"),
                           S.parse_nonnegative(height, "length", label="altura"))
    res = hover_burn(S.parse_positive(mu, "mu", label="mu"), r,
                     S.parse_positive(dry_mass, "mass", label="masa en seco"),
                     S.parse_positive(isp, "time", label="Isp"),
                     S.parse_positive(g0, "acceleration", label="g0"),
                     S.parse_nonnegative(time, "time", label="tiempo"))
    require_verified(res.checks, "vuelo estacionario")
    return res


def duracion_encendido(*, initial_mass: str, mass_flow: str, exhaust_velocity: str,
                       delta_v: str | None = None, v_initial: str | None = None,
                       v_final: str | None = None) -> RocketBurn:
    """Duración del encendido para un Δv, dado directamente o como v inicial y final."""
    if delta_v is not None:
        if v_initial is not None or v_final is not None:
            raise ControlError(ControlStatus.INVALID, "da Δv o las velocidades inicial y final")
        dv = S.parse_nonnegative(delta_v, "speed", label="Δv")
    else:
        if v_initial is None or v_final is None:
            raise ControlError(ControlStatus.INVALID, "faltan Δv o las velocidades inicial y final")
        ctx = make_context()
        dv = ctx.abs(ctx.subtract(S.parse_nonnegative(v_final, "speed", label="v final"),
                                  S.parse_nonnegative(v_initial, "speed", label="v inicial")))
    res = burn_time_for_delta_v(S.parse_positive(initial_mass, "mass", label="masa inicial"),
                                S.parse_positive(mass_flow, "mass_flow", label="caudal másico"),
                                S.parse_positive(exhaust_velocity, "speed",
                                                 label="velocidad de salida"),
                                dv)
    require_verified(res.checks, "duración del encendido")
    return res


def cohete_multietapa(*, stages: list, payload: str) -> MultistageRocket:
    """Cohete por etapas; cada etapa es ``{"propellant", "dry", "isp" | "exhaust_velocity"}`` (primera = la de abajo)."""
    if not isinstance(stages, (list, tuple)) or not stages:
        raise ControlError(ControlStatus.INVALID, "hace falta al menos una etapa")
    parsed = []
    for k, st in enumerate(stages, 1):
        who = f"etapa {k}"
        if isinstance(st, dict) and (("isp" in st) == ("exhaust_velocity" in st)):
            raise ControlError(ControlStatus.INVALID, f"{who}: da «isp» o «exhaust_velocity» (uno)")
        parsed.append(Stage(
            S.parse_positive(_req(st, "propellant", who), "mass", label=f"{who}: propulsante"),
            S.parse_nonnegative(_req(st, "dry", who), "mass", label=f"{who}: masa seca"),
            S.parse_positive(st["isp"], "time", label=f"{who}: Isp") if "isp" in st else None,
            None if "isp" in st else S.parse_positive(st["exhaust_velocity"], "speed",
                                                       label=f"{who}: velocidad de salida"),
        ))
    res = multistage(tuple(parsed), S.parse_nonnegative(payload, "mass", label="carga útil"))
    require_verified(res.checks, "cohete multietapa")
    return res


def dimensionar_etapas(*, exhaust_velocities: list, inert_fractions: list, payload: str,
                       delta_v: list | None = None, delta_v_total: str | None = None) -> RK.StageSizing:
    """Masas por etapa desde Δv, c y δ (δ = inerte/inicial de la etapa); primera = la de abajo.

    ``delta_v``: un Δv por etapa; o ``delta_v_total``: el motor reparte el Δv para minimizar m0."""
    if (delta_v is None) == (delta_v_total is None):
        raise ControlError(ControlStatus.INVALID, "da los Δv por etapa o el Δv total (uno de los dos)")
    if not isinstance(exhaust_velocities, (list, tuple)) or not isinstance(inert_fractions, (list, tuple)):
        raise ControlError(ControlStatus.INVALID, "c y δ van en listas, una entrada por etapa")
    cs = tuple(S.parse_positive(c, "speed", label="velocidad de salida") for c in exhaust_velocities)
    ds = tuple(_number(d, "δ") for d in inert_fractions)
    pl = S.parse_positive(payload, "mass", label="carga útil")
    if delta_v is not None:
        if not isinstance(delta_v, (list, tuple)):
            raise ControlError(ControlStatus.INVALID, "los Δv por etapa van en una lista")
        res = RK.stage_sizing(tuple(S.parse_positive(v, "speed", label="Δv de etapa") for v in delta_v), cs, ds, pl)
    else:
        res = RK.optimal_stage_split(S.parse_positive(delta_v_total, "speed", label="Δv total"), cs, ds, pl)
    require_verified(res.checks, "dimensionado de etapas")
    return res


def hohmann_reparto_optimo_plano(*, mu: str, inclination_1: str, inclination_2: str,
                                 body_radius: str | None = None,
                                 **orbits: str) -> OptimalPlaneSplit:
    """Hohmann con el giro de plano repartido entre las dos maniobras para minimizar Δv."""
    _only(orbits, {"r1", "altitude_1", "period_1", "r2", "altitude_2", "period_2"})
    mu_v = S.parse_positive(mu, "mu", label="mu")
    r1 = _orbit_kw(mu_v, _sfx(orbits, "1"), "", "órbita 1", body_radius)
    r2 = _orbit_kw(mu_v, _sfx(orbits, "2"), "", "órbita 2", body_radius)
    d = make_context().subtract(S.parse(inclination_1, "angle", label="inclinación inicial"),
                                S.parse(inclination_2, "angle", label="inclinación final"))
    res = hohmann_optimal_plane_split(r1, r2, mu_v, d)
    if not res.verified:
        require_verified(res.hohmann.checks + res.checks, "reparto óptimo del cambio de plano")
    return res


def presupuesto_lanzamiento(*, mu: str, body_radius: str, rotation_period: str, latitude: str,
                            azimuth: str, r: str | None = None, altitude: str | None = None,
                            gravity_loss: str | None = None, drag_loss: str | None = None,
                            steering_loss: str | None = None) -> LaunchBudget:
    """Δv de lanzamiento a una órbita circular desde un sitio que gira con la Tierra.

    Las pérdidas (gravedad, arrastre, guiado) son datos opcionales del
    enunciado; si no se dan, valen 0 y el resultado es el Δv ideal.
    """
    mu_v = S.parse_positive(mu, "mu", label="mu")
    radius = _orbit_radius(mu=mu_v, r=r, altitude=altitude, period=None,
                           body_radius=body_radius, who="órbita")

    def loss(text, label):
        return Decimal(0) if text is None else S.parse_nonnegative(text, "speed", label=label)

    res = launch_budget(radius, mu_v,
                        S.parse_positive(body_radius, "length", label="radio del cuerpo"),
                        S.parse_positive(rotation_period, "time", label="periodo de rotación"),
                        S.parse(latitude, "angle", label="latitud"),
                        S.parse(azimuth, "angle", label="acimut"),
                        loss(gravity_loss, "pérdida de gravedad"),
                        loss(drag_loss, "pérdida de arrastre"),
                        loss(steering_loss, "pérdida de guiado"))
    require_verified(res.checks, "presupuesto de lanzamiento")
    return res


# -- AE estado orbital (corte «huecos») ------------------------------------------------------

def _apsis_radius(mu_v, r, altitude, body_radius, who):
    return _orbit_radius(mu=mu_v, r=r, altitude=altitude, period=None, body_radius=body_radius,
                         who=who)


def _opt_mu(mu):
    return None if mu is None else S.parse_positive(mu, "mu", label="mu")


def _opt_radius(body_radius):
    return None if body_radius is None else S.parse_positive(body_radius, "length",
                                                             label="radio del cuerpo")


def elipse_por_apsides(*, mu: str | None = None, body_radius: str | None = None,
                       r_perigee: str | None = None, altitude_perigee: str | None = None,
                       r_apogee: str | None = None, altitude_apogee: str | None = None,
                       period_perigee: str | None = None,
                       apogee_above_perigee: str | None = None) -> OS.Ellipse:
    """Elipse por perigeo y apogeo (radio o altitud); velocidades si se da mu.

    El perigeo también puede darse como el radio de la circular de periodo ``period_perigee`` (exige
    mu), y el apogeo como ``apogee_above_perigee`` (ra = rp + esa distancia)."""
    mu_v = _opt_mu(mu)
    if period_perigee is not None:
        if r_perigee is not None or altitude_perigee is not None:
            raise ControlError(ControlStatus.INVALID, "perigeo: dé el radio, la altitud o el periodo (uno)")
        if mu_v is None:
            raise ControlError(ControlStatus.INVALID, "perigeo por periodo: falta mu")
        rp = circular_orbit_from_period(S.parse_positive(period_perigee, "time", label="periodo"), mu_v).r_m
    else:
        rp = _apsis_radius(mu_v, r_perigee, altitude_perigee, body_radius, "perigeo")
    if apogee_above_perigee is not None:
        if r_apogee is not None or altitude_apogee is not None:
            raise ControlError(ControlStatus.INVALID, "apogeo: dé el radio, la altitud o la subida (uno)")
        ra = make_context().add(rp, S.parse_nonnegative(apogee_above_perigee, "length",
                                                        label="apogeo sobre el perigeo"))
    else:
        ra = _apsis_radius(mu_v, r_apogee, altitude_apogee, body_radius, "apogeo")
    res = OS.ellipse_from_apsides(rp, ra, mu_v, _opt_radius(body_radius))
    require_verified(res.checks, "elipse por ápsides")
    return res



def orbita_desde_dos_radios(*, mu: str | None = None, body_radius: str | None = None,
                            radius_1: str, true_anomaly_1: str,
                            radius_2: str, true_anomaly_2: str) -> OS.Ellipse:
    """Elipse desde dos radios a anomalías verdaderas dadas (desde el periapsis).

    De 1/r_i = u + v·cosθ_i con u = 1/p, v = e/p (sistema lineal 2×2); exige
    cosθ_1 ≠ cosθ_2 y elipse resultante (0 ≤ e < 1)."""
    r1 = S.parse_positive(radius_1, "length", label="radio 1")
    r2 = S.parse_positive(radius_2, "length", label="radio 2")
    th1 = S.parse(true_anomaly_1, "angle", label="anomalía 1")
    th2 = S.parse(true_anomaly_2, "angle", label="anomalía 2")
    ctx = make_context()
    c1 = decimal_cos(th1)
    c2 = decimal_cos(th2)
    if c1 == c2:
        raise ControlError(ControlStatus.INVALID,
                           "anomalías con el mismo coseno: la elipse no queda determinada")
    inv1 = ctx.divide(1, r1)
    inv2 = ctx.divide(1, r2)
    v_coef = ctx.divide(ctx.subtract(inv2, inv1), ctx.subtract(c2, c1))
    u_coef = ctx.subtract(inv1, ctx.multiply(v_coef, c1))
    if u_coef <= 0:
        raise ControlError(ControlStatus.INVALID, "sin elipse (1/p ≤ 0) desde los dos radios")
    p_semi = ctx.divide(1, u_coef)
    ecc = ctx.divide(v_coef, u_coef)
    if ecc < 0 or ecc >= 1:
        raise ControlError(ControlStatus.INVALID,
                           "los dos radios no definen una elipse (e fuera de [0,1))")
    a_semi = ctx.divide(p_semi, ctx.subtract(1, ctx.multiply(ecc, ecc)))
    res = OS.ellipse_from_elements(a_semi, ecc, _opt_mu(mu), _opt_radius(body_radius))
    require_verified(res.checks, "órbita desde dos radios")
    return res


def altitud_orbita_circular_desde_periodo(*, periodo_s: str, masa_kg: str,
                                          constante_gravitacional: str,
                                          radio_m: str) -> Decimal:
    """Altitud de una órbita circular desde su periodo, con μ = G·M en el motor.

    Números llanos en SI (s, kg, N·m²/kg², m), como los imprime el enunciado;
    devuelve la altitud sobre la superficie del cuerpo."""
    periodo = _number(periodo_s, "periodo")
    masa = _number(masa_kg, "masa del planeta")
    grav = _number(constante_gravitacional, "constante gravitacional")
    radio = _number(radio_m, "radio del planeta")
    if periodo <= 0 or masa <= 0 or grav <= 0 or radio <= 0:
        raise ControlError(ControlStatus.INVALID,
                           "periodo, masa, constante y radio deben ser > 0")
    ctx = make_context()
    mu_v = ctx.multiply(grav, masa)
    orbit = circular_orbit_from_period(periodo, mu_v)
    return ctx.subtract(orbit.r_m, radio)

def razon_velocidades_apsides(*, body_radius: str | None = None,
                              r_perigee: str | None = None,
                              altitude_perigee: str | None = None,
                              r_apogee: str | None = None,
                              altitude_apogee: str | None = None) -> Decimal:
    """Cociente vp/va en una elipse desde sus ápsides: vp/va = ra/rp.

    Sale del momento angular específico (rp·vp = ra·va) de la elipse por
    ápsides del motor; no necesita μ (se cancela), así que el enunciado
    puede dar solo radios/altitudes."""
    el = elipse_por_apsides(body_radius=body_radius, r_perigee=r_perigee,
                            altitude_perigee=altitude_perigee,
                            r_apogee=r_apogee, altitude_apogee=altitude_apogee)
    ctx = make_context()
    return ctx.divide(el.ra_m, el.rp_m)


def elipse_desde_perigeo(*, mu: str, v_perigee: str, body_radius: str | None = None,
                         r_perigee: str | None = None,
                         altitude_perigee: str | None = None) -> OS.Ellipse:
    mu_v = S.parse_positive(mu, "mu", label="mu")
    res = OS.ellipse_from_perigee(
        _apsis_radius(mu_v, r_perigee, altitude_perigee, body_radius, "perigeo"),
        S.parse_positive(v_perigee, "speed", label="v en el perigeo"), mu_v,
        _opt_radius(body_radius))
    require_verified(res.checks, "elipse desde el perigeo")
    return res


def elipse_desde_elementos(*, a: str, e: str, mu: str | None = None,
                           body_radius: str | None = None) -> OS.Ellipse:
    res = OS.ellipse_from_elements(S.parse_positive(a, "length", label="a"), _number(e, "e"),
                                   _opt_mu(mu), _opt_radius(body_radius))
    require_verified(res.checks, "elipse desde a y e")
    return res


def _number(text: str, label: str) -> Decimal:
    try:
        v = Decimal(str(text).strip())
    except Exception:
        raise ControlError(ControlStatus.INVALID, f"{label}: número no válido")
    if not v.is_finite():
        raise ControlError(ControlStatus.INVALID, f"{label}: debe ser finito")
    return v


def orbita_desde_apagado(*, mu: str, speed: str, zenith_angle: str | None = None,
                         body_radius: str | None = None, r: str | None = None,
                         altitude: str | None = None, flight_path_angle: str | None = None,
                         reference_speed: str | None = None,
                         distance_unit: str | None = None) -> OS.BurnoutOrbit:
    """Órbita desde el apagado. Ángulo cenital γ o de trayectoria φ (γ = 90° − φ), uno de los dos.

    Con ``mu`` canónico («1 DU^3/TU^2») r va en DU y la velocidad dada en SI se pasa a DU/TU con
    ``reference_speed`` (km/s por DU/TU, ec. 7 de Lutze); el resultado queda en DU y DU/TU."""
    import dataclasses
    if (zenith_angle is None) == (flight_path_angle is None):
        raise ControlError(ControlStatus.INVALID, "dé el ángulo cenital o el de trayectoria (uno)")
    if zenith_angle is not None:
        gamma = S.parse(zenith_angle, "angle", label="ángulo cenital")
    else:
        gamma = make_context().subtract(make_context().divide(decimal_pi(), Decimal(2)),
                                        S.parse(flight_path_angle, "angle", label="ángulo de trayectoria"))
    if _is_canonical(mu):
        if reference_speed is None or r is None or altitude is not None or body_radius is not None:
            raise ControlError(ControlStatus.INVALID,
                               "canónicas: dé r en DU y reference_speed (sin altitude ni body_radius)")
        mu_v = _canon(mu, "mu", "mu")
        ctx = make_context()
        v_c = ctx.divide(S.parse_positive(speed, "speed", label="v de apagado"),
                         S.parse_positive(reference_speed, "speed", label="velocidad de referencia"))
        res = OS.burnout_orbit(_canon(r, "length", "r"), v_c, gamma, mu_v, None)
        if not res.verified:
            require_verified(res.ellipse.checks + res.checks, "órbita desde el apagado")
        du = None if distance_unit is None else S.parse_positive(distance_unit, "length", label="DU")
        return dataclasses.replace(res, units="canónicas (DU, TU)", du_m=du)
    if reference_speed is not None or distance_unit is not None:
        raise ControlError(ControlStatus.INVALID, "reference_speed y distance_unit solo con mu canónico")
    mu_v = S.parse_positive(mu, "mu", label="mu")
    res = OS.burnout_orbit(_apsis_radius(mu_v, r, altitude, body_radius, "apagado"),
                           S.parse_positive(speed, "speed", label="v de apagado"),
                           gamma, mu_v, _opt_radius(body_radius))
    if not res.verified:
        require_verified(res.ellipse.checks + res.checks, "órbita desde el apagado")
    return res


_EPOCH = re.compile(r"^\s*(\d{4})-(\d{1,2})-(\d{1,2})\s+(\d{1,2}):(\d{2})(?::(\d{2}(?:\.\d+)?))?\s*UT\s*$")


def _epoch_jd(text: str) -> Decimal:
    m = _EPOCH.match(text) if isinstance(text, str) else None
    if not m:
        raise ControlError(ControlStatus.INVALID,
                           f"época no válida {text!r} (formato «AAAA-MM-DD HH:MM UT»)")
    y, mo, d, h, mi = (int(m.group(k)) for k in range(1, 6))
    sec = Decimal(m.group(6)) if m.group(6) else Decimal(0)
    return OS.julian_date(y, mo, d, h, mi, sec)


def orientacion_lanzamiento(*, mu: str, speed: str, zenith_angle: str, latitude: str,
                            longitude: str, azimuth: str, epoch: str | None = None,
                            body_radius: str | None = None, r: str | None = None,
                            altitude: str | None = None) -> OS.LaunchOrientation:
    """i, ω y Ω de la órbita desde el apagado (posición, rumbo y, si se da, la época)."""
    burn = orbita_desde_apagado(mu=mu, speed=speed, zenith_angle=zenith_angle,
                                body_radius=body_radius, r=r, altitude=altitude)
    res = OS.launch_orientation(S.parse(latitude, "angle", label="latitud"),
                                S.parse(longitude, "angle", label="longitud"),
                                S.parse(azimuth, "angle", label="acimut"),
                                burn.true_anomaly_rad,
                                None if epoch is None else _epoch_jd(epoch))
    require_verified(res.checks, "orientación del lanzamiento")
    return res



def acimut_lanzamiento(*, inclination: str, latitude: str, raan: str | None = None) -> OS.LaunchAzimuth:
    """Acimutes de lanzamiento (paso ascendente y descendente) para una inclinación desde una latitud;
    con ``raan`` da también el tiempo sidéreo local del lanzamiento, θ = Ω + Δλ."""
    res = OS.launch_azimuth(S.parse(inclination, "angle", label="inclinación"),
                            S.parse(latitude, "angle", label="latitud"),
                            None if raan is None else OS._deg(S.parse(raan, "angle", label="Ω")))
    require_verified(res.checks, "acimut de lanzamiento")
    return res

def _ellipse_a_e(a, e, apsides: dict, who: str) -> tuple:
    """(a, e) dados, o calculados desde perigeo y apogeo (radio o altitud + radio del cuerpo)."""
    given = {k: v for k, v in apsides.items() if v is not None}
    if (a is None) != (e is None):
        raise ControlError(ControlStatus.INVALID, f"{who}: da a y e juntos")
    if a is not None:
        if given:
            raise ControlError(ControlStatus.INVALID, f"{who}: da (a, e) o los ápsides, no ambos")
        return S.parse_positive(a, "length", label="a"), _number(e, "e")
    if not given:
        raise ControlError(ControlStatus.INVALID, f"{who}: faltan (a, e) o los ápsides")
    ell = elipse_por_apsides(**apsides)
    return ell.a_m, ell.e


def tiempo_entre_anomalias(*, mu: str, true_anomaly_0: str, true_anomaly: str,
                           a: str | None = None, e: str | None = None,
                           body_radius: str | None = None, r_perigee: str | None = None,
                           altitude_perigee: str | None = None, r_apogee: str | None = None,
                           altitude_apogee: str | None = None) -> OS.KeplerTime:
    """Tiempo de ν0 a ν en una elipse dada por (a, e) o por perigeo y apogeo."""
    mu_v = S.parse_positive(mu, "mu", label="mu")
    a_v, e_v = _ellipse_a_e(a, e, dict(body_radius=body_radius, r_perigee=r_perigee,
                                             altitude_perigee=altitude_perigee, r_apogee=r_apogee,
                                             altitude_apogee=altitude_apogee),
                            "tiempo entre anomalías")
    res = OS.time_between_true_anomalies(a_v, e_v,
                                         S.parse(true_anomaly_0, "angle", label="ν0"),
                                         S.parse(true_anomaly, "angle", label="ν"), mu_v)
    require_verified(res.checks, "tiempo entre anomalías")
    return res


def anomalia_tras(*, mu: str, true_anomaly_0: str, elapsed: str, a: str | None = None,
                  e: str | None = None, body_radius: str | None = None,
                  r_perigee: str | None = None, altitude_perigee: str | None = None,
                  r_apogee: str | None = None, altitude_apogee: str | None = None) -> OS.KeplerTime:
    """ν tras Δt en una elipse dada por (a, e) o por perigeo y apogeo."""
    mu_v = S.parse_positive(mu, "mu", label="mu")
    a_v, e_v = _ellipse_a_e(a, e, dict(body_radius=body_radius, r_perigee=r_perigee,
                                             altitude_perigee=altitude_perigee, r_apogee=r_apogee,
                                             altitude_apogee=altitude_apogee),
                            "anomalía tras Δt")
    res = OS.propagate_true_anomaly(a_v, e_v,
                                    S.parse(true_anomaly_0, "angle", label="ν0"),
                                    S.parse(elapsed, "time", label="Δt"), mu_v)
    require_verified(res.checks, "propagación de la anomalía")
    return res


def estado_en_anomalia(*, mu: str, a: str, e: str, true_anomaly: str) -> OS.ConicState:
    res = OS.state_at_true_anomaly(S.parse(a, "length", label="a"), _number(e, "e"),
                                   S.parse(true_anomaly, "angle", label="ν"),
                                   S.parse_positive(mu, "mu", label="mu"))
    require_verified(res.checks, "estado en una anomalía")
    return res


def perturbaciones_lunisolares(*, inclination: str, period: str) -> OS.LunisolarRates:
    res = OS.lunisolar_rates(S.parse(inclination, "angle", label="i"),
                             S.parse_positive(period, "time", label="periodo"))
    require_verified(res.checks, "perturbaciones lunisolares")
    return res


def perturbaciones_j2(*, mu: str, body_radius: str, j2: str, a: str, e: str,
                      inclination: str) -> OS.SecularRates:
    res = OS.j2_rates(S.parse_positive(a, "length", label="a"), _number(e, "e"),
                      S.parse(inclination, "angle", label="i"),
                      S.parse_positive(mu, "mu", label="mu"),
                      S.parse_positive(body_radius, "length", label="radio del cuerpo"),
                      _number(j2, "J2"))
    require_verified(res.checks, "perturbaciones J2")
    return res


def arrastre(*, mu: str, area: str, mass: str, drag_coefficient: str, density: str,
             scale_height: str, body_radius: str | None = None, r: str | None = None,
             altitude: str | None = None) -> OS.DragDecay:
    """Arrastre en órbita circular con densidad y altura de escala dadas como datos."""
    mu_v = S.parse_positive(mu, "mu", label="mu")
    res = OS.drag_decay(_apsis_radius(mu_v, r, altitude, body_radius, "órbita"), mu_v,
                        S.parse_positive(area, "area", label="área"),
                        S.parse_positive(mass, "mass", label="masa"),
                        _number(drag_coefficient, "C_D"),
                        S.parse_positive(density, "density", label="densidad"),
                        S.parse_positive(scale_height, "length", label="altura de escala"))
    require_verified(res.checks, "arrastre")
    return res




def arrastre_desde_altitud(*, mu: str, body_radius: str, altitude: str, frontal_width: str,
                           frontal_height: str, mass: str, drag_coefficient: str) -> OS.DragDecay:
    """Arrastre en órbita circular resolviendo la entrada desde el enunciado: el área frontal
    es ancho×alto (datos), y la densidad y la altura de escala salen de la atmósfera estándar
    1976 del motor (0-86 km) o de su extensión 86-1000 km, con H = −1/(d·lnρ/dh) numérica.
    Sin ρ/H de tabla ajena: si el modelo de atmósfera difiere del de la fuente, el resultado
    difiere de la cifra impresa en esa misma proporción (queda como mismatch documentado)."""
    from academic_core.domain.circuits.orbital.us76_upper import upper_atmosphere

    mu_v = S.parse_positive(mu, "mu", label="mu")
    alt_m = S.parse_positive(altitude, "length", label="altitud")
    radius = _apsis_radius(mu_v, None, altitude, body_radius, "órbita")
    width = S.parse_positive(frontal_width, "length", label="ancho frontal")
    height = S.parse_positive(frontal_height, "length", label="alto frontal")
    ctx = make_context()
    area = ctx.multiply(width, height)

    def _density(h_m):
        if h_m <= 86000:
            return RK.standard_atmosphere(h_m).density_kg_m3
        return upper_atmosphere(h_m).density_kg_m3

    density = _density(alt_m)
    h_lo = max(alt_m - 1000, Decimal(0))
    h_hi = alt_m + 1000
    d_ln = ctx.subtract(ctx.ln(_density(h_hi)), ctx.ln(_density(h_lo)))
    if d_ln >= 0:
        raise ControlError(ControlStatus.INCONSISTENT, "atmósfera: la densidad no decrece con la altitud")
    scale_height = ctx.divide(ctx.minus(ctx.subtract(h_hi, h_lo)), d_ln)
    res = OS.drag_decay(radius, mu_v, area,
                        S.parse_positive(mass, "mass", label="masa"),
                        _number(drag_coefficient, "C_D"), density, scale_height)
    require_verified(res.checks, "arrastre desde altitud")
    return res

def nodos_interseccion(*, inclination_1: str, raan_1: str, inclination_2: str,
                       raan_2: str) -> OS.IntersectionNodes:
    res = OS.intersection_nodes(S.parse(inclination_1, "angle", label="i1"),
                                S.parse(raan_1, "angle", label="Ω1"),
                                S.parse(inclination_2, "angle", label="i2"),
                                S.parse(raan_2, "angle", label="Ω2"))
    require_verified(res.checks, "nodos de intersección")
    return res


def hiperbola_desde_estado(*, mu: str, speed: str, flight_path_angle: str, r: str | None = None,
                           altitude: str | None = None,
                           body_radius: str | None = None) -> OS.Hyperbola:
    """Hipérbola desde r (o altitud + radio del cuerpo), v y ángulo de trayectoria."""
    mu_v = S.parse_positive(mu, "mu", label="mu")
    res = OS.hyperbola_from_state(_apsis_radius(mu_v, r, altitude, body_radius, "r"),
                                  S.parse_positive(speed, "speed", label="v"),
                                  S.parse(flight_path_angle, "angle", label="ángulo de trayectoria"),
                                  mu_v)
    require_verified(res.checks, "hipérbola")
    return res


def estado_en_hiperbola(*, mu: str, r: str, speed: str, flight_path_angle: str,
                        true_anomaly: str) -> OS.ConicState:
    """Estado en otra anomalía de la hipérbola definida por (r, v, ángulo de trayectoria)."""
    hyp = hiperbola_desde_estado(mu=mu, r=r, speed=speed, flight_path_angle=flight_path_angle)
    res = OS.state_at_true_anomaly(hyp.a_m, hyp.e, S.parse(true_anomaly, "angle", label="ν"),
                                   hyp.mu_m3_s2)
    require_verified(res.checks, "estado en la hipérbola")
    return res


def _hyperbola_a_e(mu: str, a, e, v_perigee, perigee: dict, who: str) -> tuple:
    """(a, e) dados, o desde el perigeo (radio o altitud + radio del cuerpo) y su velocidad."""
    given = {k: v for k, v in perigee.items() if v is not None}
    if (a is None) != (e is None):
        raise ControlError(ControlStatus.INVALID, f"{who}: da a y e juntos")
    if a is not None:
        if given or v_perigee is not None:
            raise ControlError(ControlStatus.INVALID, f"{who}: da (a, e) o el perigeo, no ambos")
        return S.parse(a, "length", label="a"), _number(e, "e")
    if v_perigee is None or not given:
        raise ControlError(ControlStatus.INVALID, f"{who}: faltan (a, e) o el perigeo y su velocidad")
    hyp = hiperbola_desde_estado(mu=mu, speed=v_perigee, flight_path_angle="0 deg",
                                 r=perigee.get("r_perigee"), altitude=perigee.get("altitude_perigee"),
                                 body_radius=perigee.get("body_radius"))
    return hyp.a_m, hyp.e


def tiempo_hiperbolico(*, mu: str, true_anomaly_0: str, true_anomaly: str, a: str | None = None,
                       e: str | None = None, v_perigee: str | None = None,
                       body_radius: str | None = None, r_perigee: str | None = None,
                       altitude_perigee: str | None = None) -> OS.HyperbolicTime:
    """Tiempo de ν0 a ν en una hipérbola dada por (a, e) o por el perigeo y su velocidad."""
    a_v, e_v = _hyperbola_a_e(mu, a, e, v_perigee,
                              dict(body_radius=body_radius, r_perigee=r_perigee,
                                   altitude_perigee=altitude_perigee), "tiempo hiperbólico")
    res = OS.hyperbolic_time(a_v, e_v,
                             S.parse(true_anomaly_0, "angle", label="ν0"),
                             S.parse(true_anomaly, "angle", label="ν"),
                             S.parse_positive(mu, "mu", label="mu"))
    require_verified(res.checks, "tiempo hiperbólico")
    return res


def anomalia_tras_hiperbola(*, mu: str, true_anomaly_0: str, elapsed: str, a: str | None = None,
                            e: str | None = None, v_perigee: str | None = None,
                            body_radius: str | None = None, r_perigee: str | None = None,
                            altitude_perigee: str | None = None) -> OS.HyperbolicPropagation:
    """ν, r y v tras Δt en una hipérbola dada por (a, e) o por el perigeo y su velocidad."""
    a_v, e_v = _hyperbola_a_e(mu, a, e, v_perigee,
                              dict(body_radius=body_radius, r_perigee=r_perigee,
                                   altitude_perigee=altitude_perigee), "anomalía en la hipérbola")
    res = OS.propagate_hyperbolic_anomaly(a_v, e_v, S.parse(true_anomaly_0, "angle", label="ν0"),
                                          S.parse(elapsed, "time", label="Δt"),
                                          S.parse_positive(mu, "mu", label="mu"))
    require_verified(res.checks, "anomalía en la hipérbola")
    return res


def anomalia_tras_desde_r_v(*, mu: str, r: str, speed: str, true_anomaly_0: str,
                            elapsed: str) -> OS.UniversalAnomalyPropagation:
    """De (r0, v0, ν0) y Δt a ν, con a, e, v_r0, χ y la anomalía inicial (F0 o E0)."""
    res = OS.propagate_from_radius_speed_anomaly(
        S.parse_positive(r, "length", label="r0"), S.parse_positive(speed, "speed", label="v0"),
        S.parse(true_anomaly_0, "angle", label="ν0"), S.parse(elapsed, "time", label="Δt"),
        S.parse_positive(mu, "mu", label="mu"))
    require_verified(res.checks, "propagación desde (r, v, ν)")
    return res


def sombra_linea_apsides(*, mu: str, body_radius: str, r_perigee: str | None = None,
                         altitude_perigee: str | None = None, r_apogee: str | None = None,
                         altitude_apogee: str | None = None) -> OS.ApseLineShadow:
    """Sombra cilíndrica con la línea de ápsides paralela a la línea Tierra–Sol."""
    mu_v = S.parse_positive(mu, "mu", label="mu")
    rb = S.parse_positive(body_radius, "length", label="radio del cuerpo")
    res = OS.apse_line_shadow(_apsis_radius(mu_v, r_perigee, altitude_perigee, body_radius, "perigeo"),
                              _apsis_radius(mu_v, r_apogee, altitude_apogee, body_radius, "apogeo"),
                              rb, mu_v)
    require_verified(res.checks, "sombra con la línea de ápsides al Sol")
    return res


# -- Tiempo sidéreo local (AS-03) -----------------------------------------------------------

_CIVIL = re.compile(r"^\s*(\d{4})-(\d{1,2})-(\d{1,2})\s+(\d{1,2}):(\d{2})(?::(\d{2}(?:\.\d+)?))?\s*"
                    r"(?:UT1?|UTC)(?:\s*([+-])(\d{1,2}):(\d{2}))?\s*$")
_LON_DMS = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*deg(?:\s+(\d+(?:\.\d+)?)\s*arcmin)?"
                      r"(?:\s+(\d+(?:\.\d+)?)\s*arcsec)?\s*([EW])\s*$")


def _civil_jd_ut1(text: str) -> Decimal:
    """«AAAA-MM-DD HH:MM[:SS] UTC−05:00»: hora civil con su desfase respecto de UT (UT = civil − desfase)."""
    m = _CIVIL.match(text) if isinstance(text, str) else None
    if not m:
        raise ControlError(ControlStatus.INVALID,
                           f"fecha no válida {text!r} (formato «AAAA-MM-DD HH:MM[:SS] UT[±HH:MM]»)")
    y, mo, d, h, mi = (int(m.group(k)) for k in range(1, 6))
    sec = Decimal(m.group(6)) if m.group(6) else Decimal(0)
    jd = OS.julian_date(y, mo, d, h, mi, sec)
    if m.group(7):
        hh, mm = int(m.group(8)), int(m.group(9))
        if hh > 14 or mm >= 60:
            raise ControlError(ControlStatus.INVALID, "desfase horario fuera de rango")
        off = make_context().divide(Decimal(hh * 60 + mm), Decimal(1440))
        jd = jd - off if m.group(7) == "+" else jd + off
    return jd


def _longitude_deg(text: str) -> Decimal:
    """Longitud «80 deg 24.5 arcmin W» (o con «arcsec»), o un ángulo con signo (este > 0)."""
    m = _LON_DMS.match(text) if isinstance(text, str) else None
    if not m:
        ctx = make_context()
        return ctx.divide(ctx.multiply(S.parse(text, "angle", label="longitud"), 180), decimal_pi())
    ctx = make_context()
    v = ctx.add(ctx.add(Decimal(m.group(1)), ctx.divide(Decimal(m.group(2) or 0), 60)),
                ctx.divide(Decimal(m.group(3) or 0), 3600))
    if v > 180:
        raise ControlError(ControlStatus.INVALID, "longitud con E/O debe ser ≤ 180°")
    return v if m.group(4) == "E" else -v


def tiempo_sidereo(*, date: str, longitude: str | None = None) -> OS.SiderealTime:
    """JD, JD0, T_UT1, GMST a 0 h, GMST y tiempo sidéreo local (UT1 ≈ UT: se ignora DUT1)."""
    res = OS.sidereal_time(_civil_jd_ut1(date), None if longitude is None else _longitude_deg(longitude))
    require_verified(res.checks, "tiempo sidéreo")
    return res


def tiempo_sidereo_desde_epoca(*, gst_epoch: str, epoch: str, date: str,
                               longitude: str | None = None) -> OS.SiderealFromEpoch:
    """Método de días transcurridos desde una época con θgST conocido (dato del enunciado)."""
    ctx = make_context()
    g = ctx.divide(ctx.multiply(S.parse(gst_epoch, "angle", label="θgST de la época"), 180), decimal_pi())
    res = OS.sidereal_time_from_epoch(g, _civil_jd_ut1(epoch), _civil_jd_ut1(date),
                                      None if longitude is None else _longitude_deg(longitude))
    require_verified(res.checks, "tiempo sidéreo desde la época")
    return res


# -- Parábola: ecuación de Barker (AS-29) ---------------------------------------------------

_CANON_RE = re.compile(r"^\s*([+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)\s*(\S+)\s*$")
_CANON_UNITS = {"length": {"DU", "AU"}, "time": {"TU"}, "mu": {"DU^3/TU^2", "AU^3/TU^2"},
                "speed": {"DU/TU", "AU/TU"}}


def _is_canonical(mu: str) -> bool:
    m = _CANON_RE.match(mu or "")
    return bool(m) and m.group(2) in _CANON_UNITS["mu"]


def _canon(text: str, kind: str, label: str) -> Decimal:
    """Dato en unidades canónicas (DU/AU, TU, DU³/TU²): el número tal cual, sin conversión."""
    m = _CANON_RE.match(text or "")
    if not m or m.group(2) not in _CANON_UNITS[kind]:
        raise ControlError(ControlStatus.INVALID,
                           f"{label}: con mu canónico el dato debe ir en {sorted(_CANON_UNITS[kind])}"
                           f" (no se mezclan unidades canónicas y SI): {text!r}")
    v = Decimal(m.group(1))
    if not v.is_finite():
        raise ControlError(ControlStatus.INVALID, f"{label}: valor no finito")
    return v


def _parabola_inputs(mu, r_perigee, altitude_perigee, body_radius):
    if _is_canonical(mu):
        if altitude_perigee is not None or body_radius is not None:
            raise ControlError(ControlStatus.INVALID,
                               "parábola en unidades canónicas: da r_perigee (no altitud)")
        if r_perigee is None:
            raise ControlError(ControlStatus.INVALID, "parábola: falta r_perigee")
        return (_canon(mu, "mu", "mu"), _canon(r_perigee, "length", "r_p"),
                lambda t, kind, label: _canon(t, kind, label), "canónicas (DU, TU)")
    mu_v = S.parse_positive(mu, "mu", label="mu")
    rp = _apsis_radius(mu_v, r_perigee, altitude_perigee, body_radius, "perigeo")
    return (mu_v, rp, lambda t, kind, label: S.parse(t, kind, label=label), "SI")


def tiempo_parabolico(*, mu: str, true_anomaly: str | None = None, radius: str | None = None,
                      r_perigee: str | None = None, altitude_perigee: str | None = None,
                      body_radius: str | None = None) -> OS.ParabolicMotion:
    """Tiempo desde el perigeo hasta ν (o hasta el radio r, rama de salida) en una parábola.

    ``mu`` en ``DU^3/TU^2`` (o ``AU^3/TU^2``) activa las unidades canónicas:
    entonces las longitudes van en DU/AU y el resultado en TU.
    """
    mu_v, rp, parse, units = _parabola_inputs(mu, r_perigee, altitude_perigee, body_radius)
    if (true_anomaly is None) == (radius is None):
        raise ControlError(ControlStatus.INVALID, "parábola: da ν o el radio r (uno de los dos)")
    if true_anomaly is not None:
        nu = S.parse(true_anomaly, "angle", label="ν")
    else:
        r = parse(radius, "length", "r")
        if r < rp:
            raise ControlError(ControlStatus.INVALID, "parábola: r debe ser ≥ r_p")
        ctx = make_context()
        nu = OS.acos(ctx.subtract(ctx.divide(ctx.multiply(Decimal(2), rp), r), Decimal(1)))
    res = OS.parabolic_time(rp, nu, mu_v, units)
    require_verified(res.checks, "tiempo en la parábola")
    return res


def anomalia_tras_parabola(*, mu: str, elapsed: str, r_perigee: str | None = None,
                           altitude_perigee: str | None = None,
                           body_radius: str | None = None) -> OS.ParabolicMotion:
    """ν, r, v y γ tras t − τ desde el perigeo de una parábola (Barker inversa)."""
    mu_v, rp, parse, units = _parabola_inputs(mu, r_perigee, altitude_perigee, body_radius)
    res = OS.parabolic_anomaly_after(rp, parse(elapsed, "time", "t − τ"), mu_v, units)
    require_verified(res.checks, "anomalía en la parábola")
    return res


# -- Impulso tangencial (AM-08) -------------------------------------------------------------

_PCT = re.compile(r"^\s*([+-]?\d+(?:\.\d+)?)\s*%\s*$")


def impulso_tangencial(*, mu: str, r: str | None = None, a: str | None = None, e: str | None = None,
                       at: str = "periapsis", delta_v: str | None = None,
                       percent_of_speed: str | None = None) -> OS.TangentialImpulse:
    """Órbita tras un Δv tangencial en una órbita circular (``r``) o en un ápside de una elipse (``a``, ``e``).

    El Δv se da directo (``delta_v``, con signo) o como porcentaje de la velocidad local (``"20 %"``).
    ``mu`` en DU³/TU² activa las unidades canónicas (longitudes en DU, velocidades en DU/TU).
    """
    canon = _is_canonical(mu)
    if canon:
        mu_v = _canon(mu, "mu", "mu")
        parse = lambda t, kind, label: _canon(t, kind, label)  # noqa: E731
        units = "canónicas (DU, TU)"
    else:
        mu_v = S.parse_positive(mu, "mu", label="mu")
        parse = lambda t, kind, label: S.parse(t, kind, label=label)  # noqa: E731
        units = "SI"
    ctx = make_context()
    if (r is None) == (a is None and e is None):
        raise ControlError(ControlStatus.INVALID, "da r (órbita circular) o a y e (elipse)")
    if r is not None:
        rr = parse(r, "length", "r")
        if rr <= 0:
            raise ControlError(ControlStatus.INVALID, "r debe ser > 0")
        v0 = decimal_sqrt(ctx.divide(mu_v, rr))
    else:
        if a is None or e is None:
            raise ControlError(ControlStatus.INVALID, "faltan a o e")
        av, ev = parse(a, "length", "a"), _number(e, "e")
        if av <= 0 or not (0 <= ev < 1):
            raise ControlError(ControlStatus.INVALID, "elipse: a > 0 y 0 ≤ e < 1")
        if at not in ("periapsis", "apoapsis"):
            raise ControlError(ControlStatus.INVALID, "at: 'periapsis' o 'apoapsis'")
        rr = ctx.multiply(av, ctx.subtract(1, ev) if at == "periapsis" else ctx.add(1, ev))
        v0 = decimal_sqrt(ctx.multiply(mu_v, ctx.subtract(ctx.divide(2, rr), ctx.divide(1, av))))
    if (delta_v is None) == (percent_of_speed is None):
        raise ControlError(ControlStatus.INVALID, "da delta_v o percent_of_speed (uno de los dos)")
    if delta_v is not None:
        dv = parse(delta_v, "speed", "Δv")
    else:
        m = _PCT.match(percent_of_speed) if isinstance(percent_of_speed, str) else None
        if not m:
            raise ControlError(ControlStatus.INVALID, "porcentaje no válido (formato «20 %»)")
        dv = ctx.divide(ctx.multiply(Decimal(m.group(1)), v0), 100)
    res = OS.tangential_impulse(rr, v0, dv, mu_v, units)
    require_verified(res.checks, "impulso tangencial")
    return res


# -- AE propulsión: tobera, cámara, sólidos, aerodinámica (corte «huecos») ------------------

def _adapted_pressure(exit_pressure, adapted_altitude):
    if (exit_pressure is None) == (adapted_altitude is None):
        raise ControlError(ControlStatus.INVALID,
                           "da la presión de salida o la altitud a la que se adapta la tobera (uno de los dos)")
    if exit_pressure is not None:
        return S.parse_positive(exit_pressure, "pressure", label="presión de salida")
    return RK.standard_atmosphere(S.parse_nonnegative(adapted_altitude, "length",
                                                      label="altitud de adaptación")).pressure_pa


def velocidad_salida_tobera(*, k: str, molar_mass: str, chamber_temperature: str,
                            chamber_pressure: str, exit_pressure: str | None = None,
                            adapted_altitude: str | None = None) -> RK.ExhaustVelocity:
    """Velocidad de salida; la tobera adaptada a una altitud usa la atmósfera estándar."""
    res = RK.exhaust_velocity(_number(k, "k"), _number(molar_mass, "masa molar"),
                              _kelvin(chamber_temperature),
                              S.parse_positive(chamber_pressure, "pressure", label="Pc"),
                              _adapted_pressure(exit_pressure, adapted_altitude))
    require_verified(res.checks, "velocidad de salida")
    return res


def _kelvin(text: str) -> Decimal:
    m = re.match(r"^\s*([+-]?\d+(?:\.\d*)?(?:[eE][+-]?\d+)?)\s*K\s*$", text) if isinstance(text, str) else None
    if not m:
        raise ControlError(ControlStatus.INVALID, f"temperatura no válida {text!r} (en K)")
    v = Decimal(m.group(1))
    if v <= 0:
        raise ControlError(ControlStatus.INVALID, "la temperatura debe ser > 0 K")
    return v


def condiciones_garganta(*, chamber_pressure: str, chamber_temperature: str, k: str,
                         molar_mass: str, mass_flow: str) -> RK.ThroatConditions:
    res = RK.throat_conditions(S.parse_positive(chamber_pressure, "pressure", label="Pc"),
                               _kelvin(chamber_temperature), _number(k, "k"),
                               _number(molar_mass, "masa molar"),
                               S.parse_positive(mass_flow, "mass_flow", label="caudal másico"))
    require_verified(res.checks, "garganta")
    return res


def salida_tobera(*, chamber_pressure: str, chamber_temperature: str, k: str, molar_mass: str,
                  mass_flow: str, adapted_altitude: str | None = None,
                  exit_pressure: str | None = None) -> RK.NozzleExit:
    """Área de salida de la tobera (la garganta se calcula con los datos de cámara)."""
    th = condiciones_garganta(chamber_pressure=chamber_pressure,
                              chamber_temperature=chamber_temperature, k=k,
                              molar_mass=molar_mass, mass_flow=mass_flow)
    res = RK.nozzle_exit(S.parse_positive(chamber_pressure, "pressure", label="Pc"),
                         _adapted_pressure(exit_pressure, adapted_altitude), _number(k, "k"),
                         th.throat_area_m2)
    require_verified(res.checks, "salida de la tobera")
    return res


def tobera_garganta(*, chamber_pressure: str, chamber_temperature: str, k: str, throat_area: str,
                    molar_mass: str | None = None, gas_constant: str | None = None,
                    exit_pressure: str | None = None, exit_to_ambient_ratio: str | None = None,
                    exit_area: str | None = None, exit_area_ratio: str | None = None,
                    ambient_pressure: str | None = None) -> RK.ThroatNozzle:
    """Tobera fija dada por su garganta: c*, caudal, Me, Ae/At, ue, empujes e Isp en vacío y a pa.

    Gas: ``molar_mass`` (g/mol) o ``gas_constant`` (J/(kg·K), número), exactamente uno.
    Salida, exactamente una: ``exit_pressure``; ``exit_to_ambient_ratio`` (pe/pa, con ``ambient_pressure``);
    ``exit_area`` o ``exit_area_ratio`` (Me por la rama supersónica de Ae/At). Con ``ambient_pressure`` se calcula también el
    empuje a esa presión."""
    pa = None if ambient_pressure is None else S.parse_nonnegative(ambient_pressure, "pressure",
                                                                    label="presión ambiente")
    if sum(x is not None for x in (exit_pressure, exit_to_ambient_ratio, exit_area, exit_area_ratio)) != 1:
        raise ControlError(ControlStatus.INVALID,
                           "da la presión de salida, su cociente con la ambiente o el área de salida (una)")
    if (molar_mass is None) == (gas_constant is None):
        raise ControlError(ControlStatus.INVALID, "da la masa molar o la constante del gas (una de las dos)")
    pe = ae = ratio = None
    if exit_area_ratio is not None:
        ratio = _number(exit_area_ratio, "Ae/At")
    elif exit_pressure is not None:
        pe = S.parse_positive(exit_pressure, "pressure", label="presión de salida")
    elif exit_area is not None:
        ae = S.parse_positive(exit_area, "area", label="área de salida")
    else:
        if pa is None:  # pa = 0 da pe = 0, que throat_nozzle rechaza
            raise ControlError(ControlStatus.INVALID, "el cociente pe/pa necesita la presión ambiente")
        pe = make_context().multiply(_number(exit_to_ambient_ratio, "pe/pa"), pa)
    res = RK.throat_nozzle(S.parse_positive(chamber_pressure, "pressure", label="Pc"),
                           _kelvin(chamber_temperature), _number(k, "k"),
                           None if molar_mass is None else _number(molar_mass, "masa molar"),
                           S.parse_positive(throat_area, "area", label="área de garganta"), pe, pa,
                           exit_area_m2=ae, exit_area_ratio=ratio,
                           gas_constant_j_kg_k=None if gas_constant is None else _number(gas_constant,
                                                                                         "constante del gas"))
    require_verified(res.checks, "tobera por garganta")
    return res


def ascenso_vertical(*, initial_mass: str | None = None, propellant_mass: str | None = None,
                     g: str = "9.80665 m/s^2", exhaust_velocity: str | None = None, mass_flow: str | None = None,
                     nozzle: dict | None = None, isp: str | None = None, g0: str = "9.80665 m/s^2",
                     dry_mass: str | None = None, ideal_delta_v: str | None = None, thrust: str | None = None,
                     thrust_to_weight: str | None = None, burn_time: str | None = None,
                     burnout_speed: str | None = None) -> RK.VerticalAscent:
    """Cohete sonda vertical sin arrastre con g constante: apagado y apogeo.

    Motor: ``exhaust_velocity`` o ``isp`` (c = Isp·``g0``), o ``nozzle`` (argumentos de ``tobera_garganta``), del
    que se toman ṁ y c = ue (velocidad de salida sin término de presión: tobera adaptada, hipótesis declarada).

    Masas: ``initial_mass`` con ``propellant_mass`` o con ``ideal_delta_v`` (mf = m0·e^(−Δv/c)), o ``dry_mass``
    (masa al apagado) con ``propellant_mass``. Caudal (uno): ``mass_flow``, ``thrust`` (ṁ = F/c),
    ``thrust_to_weight`` (F = n·m0·g con la g local) o ``burn_time`` (ṁ = mp/tb).

    Dimensionado: ``dry_mass`` + ``burnout_speed`` (con pérdida por gravedad g·tb) + ``burn_time`` dan m0 y mp."""
    ctx = make_context()
    gv = S.parse_positive(g, "acceleration", label="g")
    flows = {k: v for k, v in (("mass_flow", mass_flow), ("thrust", thrust), ("thrust_to_weight", thrust_to_weight),
                               ("burn_time", burn_time)) if v is not None}
    if nozzle is not None:
        if exhaust_velocity is not None or isp is not None or flows:
            raise ControlError(ControlStatus.INVALID,
                               "da la tobera o la velocidad de salida (o Isp) y el caudal, no ambos")
        nz = tobera_garganta(**nozzle)
        c, q = nz.exit_velocity_m_s, nz.mass_flow_kg_s
    else:
        if (exhaust_velocity is None) == (isp is None):
            raise ControlError(ControlStatus.INVALID, "da la velocidad de salida o el impulso específico (uno)")
        if exhaust_velocity is not None:
            c = S.parse_positive(exhaust_velocity, "speed", label="velocidad de salida")
        else:
            c = ctx.multiply(S.parse_positive(isp, "time", label="Isp"),
                             S.parse_positive(g0, "acceleration", label="g0"))
        q = None
    if burnout_speed is not None:
        if (nozzle is not None or set(flows) != {"burn_time"} or dry_mass is None or initial_mass is not None
                or propellant_mass is not None or ideal_delta_v is not None):
            raise ControlError(ControlStatus.INVALID,
                               "con la velocidad de apagado da la masa en seco y el tiempo de combustión (solo)")
        res = RK.vertical_ascent_for_burnout_speed(
            S.parse_positive(dry_mass, "mass", label="masa en seco"),
            S.parse_positive(burnout_speed, "speed", label="velocidad de apagado"),
            S.parse_positive(burn_time, "time", label="tiempo de combustión"), c, gv)
        require_verified(res.checks, "ascenso vertical")
        return res
    if dry_mass is not None:
        if initial_mass is not None or propellant_mass is None or ideal_delta_v is not None:
            raise ControlError(ControlStatus.INVALID, "con la masa en seco da la masa de propulsante")
        mp = S.parse_positive(propellant_mass, "mass", label="masa de propulsante")
        m0 = ctx.add(S.parse_positive(dry_mass, "mass", label="masa en seco"), mp)
    else:
        if initial_mass is None or (propellant_mass is None) == (ideal_delta_v is None):
            raise ControlError(ControlStatus.INVALID,
                               "da la masa inicial y la de propulsante o el Δv ideal (uno), o la masa en seco")
        m0 = S.parse_positive(initial_mass, "mass", label="masa inicial")
        if propellant_mass is not None:
            mp = S.parse_positive(propellant_mass, "mass", label="masa de propulsante")
        else:
            dv = S.parse_positive(ideal_delta_v, "speed", label="Δv ideal")
            mp = ctx.subtract(m0, ctx.multiply(m0, ctx.exp(ctx.minus(ctx.divide(dv, c)))))
    if q is None:
        if len(flows) != 1:
            raise ControlError(ControlStatus.INVALID,
                               "da un caudal: mass_flow, thrust, thrust_to_weight o burn_time (uno), o la tobera")
        (kind, text), = flows.items()
        if kind == "mass_flow":
            q = S.parse_positive(text, "mass_flow", label="caudal másico")
        elif kind == "thrust":
            q = ctx.divide(S.parse_positive(text, "force", label="empuje"), c)
        elif kind == "thrust_to_weight":
            q = ctx.divide(ctx.multiply(ctx.multiply(_number(text, "empuje/peso"), m0), gv), c)
        else:
            q = ctx.divide(mp, S.parse_positive(text, "time", label="tiempo de combustión"))
    res = RK.vertical_ascent(m0, mp, c, q, gv)
    require_verified(res.checks, "ascenso vertical")
    return res


def camara_combustion(*, chamber_pressure: str, chamber_temperature: str, k: str, molar_mass: str,
                      mass_flow: str, l_star: str, half_angle: str,
                      chamber_length: str) -> RK.CombustionChamber:
    th = condiciones_garganta(chamber_pressure=chamber_pressure,
                              chamber_temperature=chamber_temperature, k=k,
                              molar_mass=molar_mass, mass_flow=mass_flow)
    res = RK.combustion_chamber(th.throat_area_m2,
                                S.parse_positive(l_star, "length", label="L*"),
                                S.parse_positive(half_angle, "angle", label="semiángulo"),
                                S.parse_positive(chamber_length, "length", label="Lc"))
    require_verified(res.checks, "cámara de combustión")
    return res


def transferencia_optimizada(*, r1: str, r2: str, mu: str, initial_mass: str, isp: str,
                            delta_inclination: str = "0 deg", max_tof: str | None = None,
                            thrust: str | None = None) -> TrajectoryOptimizationResult:
    """Estrategia óptima de transferencia circular→circular desde enunciado
    (AE-PRO-002, capa 284): Hohmann con reparto óptimo de plano, bielíptica
    con plano en apoapsis y Edelbaum, con ToF por candidato, selección por
    `max_tof` si se da y pérdidas de quemado finito informadas si se da
    `thrust` (modelo declarado en `trajectory_transfer_optimize`)."""
    from academic_core.domain.circuits.orbital.maneuvers import (
        TrajectoryOptimizationResult,
        trajectory_transfer_optimize,
    )

    return trajectory_transfer_optimize(
        r1_m=S.parse_positive(r1, "length", label="r1"),
        r2_m=S.parse_positive(r2, "length", label="r2"),
        mu_m3_s2=S.parse_positive(mu, "mu", label="mu"),
        delta_inclination_rad=S.parse(delta_inclination, "angle", label="Δi"),
        initial_mass_kg=S.parse_positive(initial_mass, "mass", label="masa inicial"),
        isp_s=S.parse_positive(isp, "time", label="Isp"),
        max_tof_s=None if max_tof is None else S.parse_positive(max_tof, "time", label="ToF máximo"),
        thrust_n=None if thrust is None else S.parse_positive(thrust, "force", label="empuje"))


@dataclasses.dataclass(frozen=True)
class ResultadoCamaraAdiabatica:
    """Cámara adiabática con biblioteca NASA-7 embebida (AE-PRO-001, capa 283)."""

    temperature_k: Decimal
    pressure_bar: Decimal
    elements: tuple
    element_balance: tuple
    species_names: tuple
    moles: tuple
    reactant_enthalpy_j: Decimal
    product_enthalpy_j: Decimal
    hypotheses: tuple = ("biblioteca NASA-7 embebida (GRI-Mech 3.0 vía Cantera, ver thermo_species)",
                         "reactantes con el intervalo bajo y productos con el alto de la biblioteca",
                         "equilibrio químico a (T,P) del motor equilibrium; adiabaticidad a P constante")


def camara_equilibrio_adiabatica(*, elements: list, reactant_moles: dict,
                                reactant_temperature: str, pressure: str) -> ResultadoCamaraAdiabatica:
    """Temperatura adiabática de cámara desde un enunciado con la biblioteca
    NASA-7 embebida (`thermo_species`): `elements` (p. ej. ["H", "O"]),
    `reactant_moles` {especie: moles} con especies embebidas y
    `reactant_temperature`/`pressure` de enunciado. La entalpía de
    reactantes se evalúa con el intervalo bajo (debe cubrir su T) y el
    equilibrio de productos con el alto, por bisección en entalpía;
    fuera del corchete [min Tmax, max Tmin] de productos: UNSUPPORTED.
    Límite declarado: si el Newton de equilibrio no converge para el
    conjunto (p. ej. con CH4 en productos), la entrada falla cerrada con
    UNSUPPORTED del motor; el conjunto H2/O2 sí converge."""
    from academic_core.domain.circuits.orbital.equilibrium import (
        equilibrium_tp,
        species_enthalpy_j_mol,
    )
    from academic_core.domain.circuits.orbital.thermo_species import embedded_species

    els = tuple(elements) if isinstance(elements, (list, tuple)) else ()
    if not els or len(set(els)) != len(els) or any(not isinstance(e, str) or not e for e in els):
        raise ControlError(ControlStatus.INVALID, "elements: lista de elementos no vacía y sin repetidos")
    if not isinstance(reactant_moles, dict) or not reactant_moles:
        raise ControlError(ControlStatus.INVALID, "reactant_moles: dict no vacío")
    ctx = make_context()
    low = {sp.name: sp for sp in embedded_species(els, "low")}
    moles = {}
    for name, text in reactant_moles.items():
        if name not in low:
            raise ControlError(ControlStatus.INVALID, f"reactante no embebido: {name!r}")
        v = _number(text, f"moles {name}")
        if v < 0:
            raise ControlError(ControlStatus.INVALID, f"moles {name}: >= 0")
        moles[name] = v
    t_react = _kelvin(reactant_temperature)
    press_bar = ctx.divide(S.parse_positive(pressure, "pressure", label="presión"), Decimal(100000))
    for name, v in moles.items():
        sp = low[name]
        if v > 0 and not (sp.t_min_k <= t_react <= sp.t_max_k):
            raise ControlError(ControlStatus.INVALID,
                               f"{name}: T de reactantes fuera del intervalo bajo")
    bal = tuple(sum((ctx.multiply(low[name].atoms[j], moles.get(name, Decimal(0)))
                     for name in moles), Decimal(0)) for j in range(len(els)))
    if sum(bal, Decimal(0)) <= 0:
        raise ControlError(ControlStatus.INVALID, "balance atómico nulo")
    h_react = sum((ctx.multiply(moles[name],
                   species_enthalpy_j_mol(coeffs=low[name].nasa_coeffs,
                                          temperature_k=t_react))
                   for name in moles), Decimal(0))
    high = embedded_species(els, "high")
    lo = max(sp.t_min_k for sp in high)
    hi = min(sp.t_max_k for sp in high)

    def h_eq(temp):
        eq = equilibrium_tp(species=high, elements=els, atom_balance=bal,
                            temperature_k=temp, pressure_bar=press_bar)
        h = sum((ctx.multiply(eq.moles[i],
                   species_enthalpy_j_mol(coeffs=high[i].nasa_coeffs,
                                          temperature_k=temp))
                   for i in range(len(high))), Decimal(0))
        return h, eq

    h_lo, _ = h_eq(lo)
    h_hi, _ = h_eq(hi)
    if not (h_lo <= h_react <= h_hi):
        raise ControlError(ControlStatus.UNSUPPORTED,
                           "H de reactantes fuera del intervalo de productos")
    tol = Decimal("0.01")
    eq = None
    h_prod = h_lo
    mid = lo
    for _ in range(200):
        mid = ctx.divide(ctx.add(lo, hi), 2)
        h_prod, eq = h_eq(mid)
        if h_prod < h_react:
            lo = mid
        else:
            hi = mid
        if ctx.subtract(hi, lo) <= tol:
            break
    h_prod, eq = h_eq(mid)
    return ResultadoCamaraAdiabatica(temperature_k=mid, pressure_bar=press_bar,
                                      elements=els, element_balance=bal,
                                      species_names=tuple(sp.name for sp in high),
                                      moles=eq.moles, reactant_enthalpy_j=h_react,
                                      product_enthalpy_j=h_prod)


def combustion_solido(*, coefficient: str, exponent: str, chamber_pressure: str, density: str,
                      channel_length: str, channel_diameter: str) -> RK.SolidBurn:
    res = RK.solid_burn(_number(coefficient, "a"), _number(exponent, "n"),
                        S.parse_positive(chamber_pressure, "pressure", label="Pc"),
                        S.parse_positive(density, "density", label="densidad"),
                        S.parse_positive(channel_length, "length", label="longitud del canal"),
                        S.parse_positive(channel_diameter, "length", label="diámetro del canal"))
    require_verified(res.checks, "combustión de sólido")
    return res




def combustion_solido_acoplado(*, coefficient: str, exponent: str, density: str,
                               channel_length: str, channel_diameter: str, throat_area: str,
                               chamber_temperature: str, k: str, molar_mass: str) -> RK.CoupledSolidBurn:
    """Pc de equilibrio grano-tobera desde el enunciado (sin dar Pc): Saint-Robert acoplado a
    la garganta sónica. Tc, k y M son datos del enunciado (propiedades del gas)."""
    res = RK.coupled_solid_burn(_number(coefficient, "a"), _number(exponent, "n"),
                                S.parse_positive(density, "density", label="densidad"),
                                S.parse_positive(channel_length, "length", label="longitud del canal"),
                                S.parse_positive(channel_diameter, "length", label="diámetro del canal"),
                                S.parse_positive(throat_area, "area", label="área de garganta"),
                                S.parse_positive(chamber_temperature, "temperature", label="Tc"),
                                _number(k, "k"), _number(molar_mass, "M"))
    require_verified(res.checks, "combustión de sólido acoplada")
    return res

def grano_solido(*, burn_rate: str, density: str | None = None, burn_area: str | None = None,
                 end_burning_diameter: str | None = None, burn_time: str | None = None) -> RK.SolidGrain:
    """Grano con velocidad de regresión dada: gasto ṁ = ρ·r·S y espesor quemado r·tb.

    Superficie: ``burn_area`` o, para un grano cilíndrico de combustión frontal, ``end_burning_diameter``
    (S = π·D²/4); como mucho una."""
    if burn_area is not None and end_burning_diameter is not None:
        raise ControlError(ControlStatus.INVALID, "da la superficie o el diámetro del grano frontal, no ambos")
    s = None
    if burn_area is not None:
        s = S.parse_positive(burn_area, "area", label="superficie de combustión")
    elif end_burning_diameter is not None:
        from academic_core.domain.circuits.math import decimal_pi
        d = S.parse_positive(end_burning_diameter, "length", label="diámetro del grano")
        ctx = make_context()
        s = ctx.divide(ctx.multiply(decimal_pi(), ctx.multiply(d, d)), Decimal(4))
    res = RK.solid_grain(S.parse_positive(burn_rate, "speed", label="velocidad de regresión"), burn_area_m2=s,
                         density_kg_m3=None if density is None else S.parse_positive(density, "density",
                                                                                     label="densidad"),
                         burn_time_s=None if burn_time is None else S.parse_positive(burn_time, "time",
                                                                                     label="tiempo de combustión"))
    require_verified(res.checks, "grano sólido")
    return res


def densidad_propulsante(*, components: list) -> RK.MixtureDensity:
    """Densidad ideal; cada componente es ``{"fraction": "0.68", "density": "1.95 g/ml"}``."""
    if not isinstance(components, (list, tuple)) or not components:
        raise ControlError(ControlStatus.INVALID, "hace falta al menos un componente")
    ws, rs = [], []
    for k, c in enumerate(components, 1):
        ws.append(_number(_req(c, "fraction", f"componente {k}"), "fracción"))
        rs.append(S.parse_positive(_req(c, "density", f"componente {k}"), "density", label="densidad"))
    res = RK.mixture_density(tuple(ws), tuple(rs))
    require_verified(res.checks, "densidad del propulsante")
    return res


def centro_de_presiones(*, nose: str, fins: int, **dims: str) -> RK.Barrowman:
    """Barrowman: ``l_nose, d, d_front, d_rear, l_transition, x_transition, c_root, c_tip,
    span, l_mid_chord, r_body, x_r, x_b`` como longitudes con unidad.

    Cohete sin transición (cono de unión o falda): se omiten los cuatro datos de la transición
    (``d_front, d_rear, l_transition, x_transition``); su C_N es entonces 0. O los cuatro o ninguno."""
    keys = ("l_nose", "d", "d_front", "d_rear", "l_transition", "x_transition", "c_root", "c_tip",
            "span", "l_mid_chord", "r_body", "x_r", "x_b")
    _only(dims, set(keys))
    trans = ("d_front", "d_rear", "l_transition", "x_transition")
    given = [k for k in trans if k in dims]
    if given and len(given) != len(trans):
        raise ControlError(ControlStatus.INVALID,
                           "transición: se dan los cuatro datos (d_front, d_rear, l_transition, "
                           "x_transition) o ninguno")
    if not given:
        dims = {**dims, "d_front": _req(dims, "d", "Barrowman"), "d_rear": dims["d"],
                "l_transition": "0 m", "x_transition": "0 m"}
    vals = [S.parse(_req(dims, k, "Barrowman"), "length", label=k) for k in keys]
    res = RK.barrowman(nose, *vals, fins)
    require_verified(res.checks, "centro de presiones")
    return res


# -- AE vectores: Lambert, elementos, salida, aproximación, sobrevuelo -----------------------

def _vector(v, kind: str, label: str, au: str | None = None) -> tuple:
    if not isinstance(v, (list, tuple)) or len(v) != 3:
        raise ControlError(ControlStatus.INVALID, f"{label}: se esperaban 3 componentes con unidad")
    return tuple(S.parse(x, kind, label=f"{label}[{k}]", au=au) for k, x in enumerate(v))


def lambert(*, mu: str, r1: list, r2: list, time_of_flight: str,
            au: str | None = None) -> LB.LambertSolution:
    res = LB.lambert_p_iteration(_vector(r1, "length", "r1", au), _vector(r2, "length", "r2", au),
                                 S.parse_positive(time_of_flight, "time", label="tiempo de vuelo"),
                                 S.parse_positive(mu, "mu", label="mu"))
    require_verified(res.checks, "Lambert")
    if au is not None:
        import dataclasses
        res = dataclasses.replace(res, au_m=S.parse_positive(au, "length", label="1 AU"))
    return res


def elementos_desde_estado(*, mu: str, r: list, v: list, au: str | None = None) -> LB.OrbitalElements:
    res = LB.elements_from_state(_vector(r, "length", "r", au), _vector(v, "speed", "v"),
                                 S.parse_positive(mu, "mu", label="mu"))
    require_verified(res.checks, "elementos orbitales")
    return res


def elementos_transferencia_lambert(**lambert_data: str) -> LB.OrbitalElements:
    """Elementos de la órbita de Lambert desde (r1, v1)."""
    sol = lambert(**lambert_data)
    res = LB.elements_from_state(sol.r1_vec, sol.v1_vec, sol.mu_m3_s2)
    require_verified(res.checks, "elementos de la transferencia")
    return res


def salida_hiperbolica_lambert(*, v_planet: list, mu_planet: str, body_radius: str,
                               parking_altitude: str, **lambert_data) -> LB.HyperbolicDeparture:
    sol = lambert(**lambert_data)
    r0 = make_context().add(S.parse_positive(body_radius, "length", label="radio del planeta"),
                            S.parse_nonnegative(parking_altitude, "length", label="altitud de aparcamiento"))
    res = LB.hyperbolic_departure(sol.v1_vec, _vector(v_planet, "speed", "V planeta"), sol.r1_vec,
                                  S.parse_positive(mu_planet, "mu", label="mu del planeta"), r0)
    require_verified(res.checks, "salida hiperbólica")
    return res


def aproximacion_lambert(*, v_planet: list, mu_planet: str, miss_distance: str,
                         **lambert_data) -> LB.MissDistanceApproach:
    sol = lambert(**lambert_data)
    res = LB.miss_distance_approach(sol.v2_vec, _vector(v_planet, "speed", "V planeta"), sol.r2_vec,
                                    S.parse(miss_distance, "length", label="distancia de paso"),
                                    S.parse_positive(mu_planet, "mu", label="mu del planeta"))
    require_verified(res.checks, "aproximación")
    return res


def sobrevuelo_plano(*, v_planet: str, gamma_planet: str, v_spacecraft: str,
                     gamma_spacecraft: str, miss_distance: str, mu_planet: str) -> LB.PlanarFlyby:
    res = LB.planar_flyby(S.parse_positive(v_planet, "speed", label="V planeta"),
                          S.parse(gamma_planet, "angle", label="ángulo del planeta"),
                          S.parse_positive(v_spacecraft, "speed", label="V nave"),
                          S.parse(gamma_spacecraft, "angle", label="ángulo de la nave"),
                          S.parse(miss_distance, "length", label="distancia de paso"),
                          S.parse_positive(mu_planet, "mu", label="mu del planeta"))
    require_verified(res.checks, "sobrevuelo")
    return res


def atmosfera_estandar(*, altitude: str) -> RK.StandardAtmosphere:
    res = RK.standard_atmosphere(S.parse_nonnegative(altitude, "length", label="altitud"))
    require_verified(res.checks, "atmósfera estándar")
    return res


def atmosfera_superior(*, altitude: str):
    """Norma de 1976 entre 86 y 1000 km (difusión de N₂, O, O₂, Ar, He y H)."""
    from academic_core.domain.circuits.orbital.us76_upper import upper_atmosphere
    res = upper_atmosphere(S.parse_nonnegative(altitude, "length", label="altitud"))
    require_verified(res.checks, "atmósfera superior")
    return res


# -- AE astrometría: nutación, precesión y refracción ---------------------------------------

def _deg_from(text: str, label: str) -> Decimal:
    from academic_core.domain.circuits.orbital.astrometry import _deg
    return _deg(S.parse(text, "angle", label=label))


_DAYFRAC_TD = re.compile(r"^\s*(\d{4})-(\d{1,2})-(\d{1,2}\.\d+)\s*(?:TD|TT)\s*$")
_EPOCH_TD = re.compile(r"^\s*(\d{4})-(\d{1,2})-(\d{1,2})\s+(\d{1,2}):(\d{2})(?::(\d{2}(?:\.\d+)?))?\s*(?:TD|TT)\s*$")


def _jde_from(jde: str | None, date: str | None) -> Decimal:
    """Fecha en tiempo dinámico: JDE numérico o «AAAA-MM-DD HH:MM TD» (calendario gregoriano)."""
    if (jde is None) == (date is None):
        raise ControlError(ControlStatus.INVALID, "dé el JDE o la fecha «AAAA-MM-DD HH:MM TD» (solo uno)")
    if jde is not None:
        return _number(jde, "JDE")
    fr = _DAYFRAC_TD.match(date) if isinstance(date, str) else None
    if fr:  # «2028-11-13.19 TD»: día con fracción (Meeus)
        day = Decimal(fr.group(3))
        whole = int(day.to_integral_value(rounding="ROUND_FLOOR"))
        return make_context().add(OS.julian_date(int(fr.group(1)), int(fr.group(2)), whole),
                                  make_context().subtract(day, Decimal(whole)))
    m = _EPOCH_TD.match(date) if isinstance(date, str) else None
    if not m:
        raise ControlError(ControlStatus.INVALID, f"fecha no válida {date!r} (formato «AAAA-MM-DD HH:MM TD»)")
    y, mo, d, h, mi = (int(m.group(k)) for k in range(1, 6))
    return OS.julian_date(y, mo, d, h, mi, Decimal(m.group(6)) if m.group(6) else Decimal(0))


def nutacion(*, jde: str | None = None, date: str | None = None):
    """Nutación IAU 1980 (Δψ, Δε) y oblicuidad verdadera para una fecha en tiempo dinámico."""
    from academic_core.domain.circuits.orbital.astrometry import nutation
    res = nutation(_jde_from(jde, date))
    require_verified(res.checks, "nutación")
    return res


def precesion(*, right_ascension: str, declination: str, jde_from: str, jde_to: str):
    """Precesión rigurosa IAU 1976 de (α, δ) entre dos equinoccios (sin movimiento propio)."""
    from academic_core.domain.circuits.orbital.astrometry import precess_equatorial
    res = precess_equatorial(_deg_from(right_ascension, "α"), _deg_from(declination, "δ"),
                             _number(jde_from, "JDE inicial"), _number(jde_to, "JDE final"))
    require_verified(res.checks, "precesión")
    return res


def lugar_aparente(*, right_ascension: str, declination: str, jde: str | None = None, date: str | None = None,
                   proper_motion_ra: str = "0", proper_motion_dec: str = "0", epoch_jde: str = "2451545.0"):
    """Lugar aparente de una estrella (Meeus 23.a): movimiento propio (``proper_motion_ra`` en segundos de
    tiempo por año, ``proper_motion_dec`` en ″ por año), precesión, nutación y aberración anual."""
    from academic_core.domain.circuits.orbital.astrometry import apparent_place
    res = apparent_place(_deg_from(right_ascension, "α"), _deg_from(declination, "δ"), _jde_from(jde, date),
                         proper_motion_ra_s_per_year=_number(proper_motion_ra, "μα"),
                         proper_motion_dec_arcsec_per_year=_number(proper_motion_dec, "μδ"),
                         epoch_jde=_number(epoch_jde, "época"))
    require_verified(res.checks, "lugar aparente")
    return res


def refraccion(*, apparent_altitude: str | None = None, true_altitude: str | None = None,
               pressure: str = "101000 Pa", temperature: str = "283 K"):
    """Refracción: Bennett desde la altura aparente o Sæmundsson desde la verdadera (una de las dos)."""
    from academic_core.domain.circuits.orbital import astrometry as AS
    if (apparent_altitude is None) == (true_altitude is None):
        raise ControlError(ControlStatus.INVALID, "dé la altura aparente o la verdadera (solo una)")
    p_hpa = make_context().divide(S.parse(pressure, "pressure", label="presión"), Decimal(100))
    t_k = S.parse(temperature, "temperature", label="temperatura")
    if apparent_altitude is not None:
        res = AS.refraction_from_apparent(_deg_from(apparent_altitude, "altura aparente"), p_hpa, t_k)
    else:
        res = AS.refraction_from_true(_deg_from(true_altitude, "altura verdadera"), p_hpa, t_k)
    require_verified(res.checks, "refracción")
    return res


# -- AE vector de estado: elementos → (r, v) y propagación ------------------------------------

def _opt_angle(text, label):
    return None if text is None else S.parse(text, "angle", label=label)


def estado_desde_elementos(*, mu: str, e: str, inclination: str, raan: str | None = None,
                           arg_perigee: str | None = None, true_anomaly: str | None = None,
                           p: str | None = None, a: str | None = None, h: str | None = None,
                           arg_latitude: str | None = None,
                           true_longitude_of_perigee: str | None = None,
                           true_longitude: str | None = None) -> SV.StateVector:
    """(r, v) desde elementos clásicos (COE2RV); p, a o h, y los ángulos alternativos si e = 0 o i = 0.

    Con ``mu`` canónico («1 DU^3/TU^2») ``p``/``a`` van en DU y el resultado sale en DU y DU/TU
    (``units = "canonical"``)."""
    if _is_canonical(mu):
        if h is not None:
            raise ControlError(ControlStatus.INVALID, "con mu canónico dé p o a en DU (no h)")
        res = SV.state_from_elements(
            _canon(mu, "mu", "mu"), _number(e, "e"),
            S.parse(inclination, "angle", label="i"), _opt_angle(raan, "Ω"),
            _opt_angle(arg_perigee, "ω"), _opt_angle(true_anomaly, "ν"),
            p_m=None if p is None else _canon(p, "length", "p"),
            a_m=None if a is None else _canon(a, "length", "a"),
            arg_latitude_rad=_opt_angle(arg_latitude, "u"),
            true_longitude_of_perigee_rad=_opt_angle(true_longitude_of_perigee, "ϖ"),
            true_longitude_rad=_opt_angle(true_longitude, "λ"))
        require_verified(res.checks, "estado desde elementos")
        return dataclasses.replace(res, units="canonical")
    res = SV.state_from_elements(
        S.parse_positive(mu, "mu", label="mu"), _number(e, "e"),
        S.parse(inclination, "angle", label="i"), _opt_angle(raan, "Ω"),
        _opt_angle(arg_perigee, "ω"), _opt_angle(true_anomaly, "ν"),
        p_m=None if p is None else S.parse_positive(p, "length", label="p"),
        a_m=None if a is None else S.parse(a, "length", label="a"),
        h_m2_s=None if h is None else S.parse_positive(h, "specific_angular_momentum", label="h"),
        arg_latitude_rad=_opt_angle(arg_latitude, "u"),
        true_longitude_of_perigee_rad=_opt_angle(true_longitude_of_perigee, "ϖ"),
        true_longitude_rad=_opt_angle(true_longitude, "λ"))
    require_verified(res.checks, "estado desde elementos")
    return res


def intercepcion(*, mu: str, r1: list, v1: list, r_target: list, v_target: list, time_of_flight: str):
    """Intercepción a tiempo fijo: propaga el blanco, resuelve Lambert (forma de Lagrange) y da Δv."""
    from academic_core.domain.circuits.orbital.intercept import interception
    res = interception(_vector(r1, "length", "r1"), _vector(v1, "speed", "v1"),
                       _vector(r_target, "length", "r blanco"), _vector(v_target, "speed", "v blanco"),
                       S.parse_positive(time_of_flight, "time", label="tiempo de vuelo"),
                       S.parse_positive(mu, "mu", label="mu"))
    require_verified(res.checks, "intercepción")
    return res


def propagar_estado(*, mu: str, r: list, v: list, time: str) -> SV.PropagatedState:
    """(r, v) tras un tiempo (variables universales); time puede ser negativo (hacia atrás)."""
    res = SV.propagate_state(_vector(r, "length", "r"), _vector(v, "speed", "v"),
                             S.parse(time, "time", label="tiempo"),
                             S.parse_positive(mu, "mu", label="mu"))
    require_verified(res.checks, "propagación del estado")
    return res


# -- AE diseño con J2: sol-síncrona, inclinación crítica, Molniya -----------------------------

def orbita_sol_sincrona(*, mu: str, body_radius: str, j2: str, year: str, e: str = "0",
                        a: str | None = None, altitude: str | None = None,
                        time_unit: str | None = None) -> OD.SunSynchronous:
    """Inclinación sol-síncrona para (a o altitud circular, e); el año lo fija el enunciado.

    Con ``mu`` canónico («1 DU^3/TU^2») el enunciado fija DU = ``body_radius`` y TU = ``time_unit``;
    el motor pasa μ a SI (μ·DU³/TU²) y da también a en DU y n en rad/TU."""
    import dataclasses
    rb = S.parse_positive(body_radius, "length", label="radio del cuerpo")
    if _is_canonical(mu):
        if time_unit is None or not mu.strip().endswith("DU^3/TU^2"):
            raise ControlError(ControlStatus.INVALID, "mu canónico en DU³/TU²: dé time_unit (la TU del enunciado)")
        tu = S.parse_positive(time_unit, "time", label="TU")
        ctx = make_context()
        mu_si = ctx.divide(ctx.multiply(_canon(mu, "mu", "mu"), ctx.power(rb, 3)), ctx.multiply(tu, tu))
        res = orbita_sol_sincrona(mu=f"{mu_si} m^3/s^2", body_radius=body_radius, j2=j2, year=year, e=e,
                                  a=a, altitude=altitude)
        return dataclasses.replace(res, du_m=rb, tu_s=tu)
    if time_unit is not None:
        raise ControlError(ControlStatus.INVALID, "time_unit solo con mu canónico")
    if (a is None) == (altitude is None):
        raise ControlError(ControlStatus.INVALID, "da a o altitude (uno de los dos)")
    a_m = (S.parse_positive(a, "length", label="a") if a is not None else
           make_context().add(rb, S.parse_positive(altitude, "length", label="altitud")))
    res = OD.sun_synchronous_inclination(a_m, _number(e, "e"), S.parse_positive(mu, "mu", label="mu"),
                                         rb, _number(j2, "J2"),
                                         S.parse_positive(year, "time", label="año"))
    require_verified(res.checks, "órbita sol-síncrona")
    return res


def orbita_molniya(*, mu: str, body_radius: str, j2: str, period: str, perigee_altitude: str,
                   retrograde: bool = False) -> OD.MolniyaDesign:
    res = OD.molniya_design(S.parse_positive(period, "time", label="periodo"),
                            S.parse_positive(perigee_altitude, "length", label="altitud del perigeo"),
                            S.parse_positive(mu, "mu", label="mu"),
                            S.parse_positive(body_radius, "length", label="radio del cuerpo"),
                            _number(j2, "J2"), retrograde)
    require_verified(res.checks, "órbita Molniya")
    return res


# -- AE ascenso: pérdidas calculadas por giro gravitatorio ------------------------------------

def _parse_wind_profile(wind_profile) -> tuple | None:
    """Perfil de viento de enunciado [[h, wx, wy], ...] (textos con unidad) a
    tuplas Decimal para el motor; None si no se da."""
    if wind_profile is None:
        return None
    try:
        items = list(wind_profile)
    except TypeError:
        raise ControlError(ControlStatus.INVALID, "perfil de viento: lista de nodos")
    out = []
    for k, node in enumerate(items):
        try:
            h_, wx_, wy_ = node
        except (TypeError, ValueError):
            raise ControlError(ControlStatus.INVALID, f"perfil de viento nodo {k}: (h, wx, wy)")
        out.append((S.parse(h_, "length", label=f"h perfil {k}"),
                    S.parse(wx_, "speed", label=f"wx perfil {k}"),
                    S.parse(wy_, "speed", label=f"wy perfil {k}")))
    return tuple(out)


def ascenso_giro_gravitatorio(*, mu: str, body_radius: str, mass: str, thrust: str, isp: str,
                              burn_time: str, cd: str, area: str, pitch_time: str,
                              kick: str, wind_profile: list | None = None) -> AS.GravityTurn:
    """Pérdidas de gravedad y arrastre integradas (giro gravitatorio 2D, atmósfera 1976)."""
    res = AS.gravity_turn(S.parse_positive(mass, "mass", label="masa inicial"),
                          S.parse_positive(thrust, "force", label="empuje"),
                          S.parse_positive(isp, "time", label="Isp"),
                          S.parse_positive(burn_time, "time", label="tiempo de combustión"),
                          _number(cd, "Cd"), S.parse_nonnegative(area, "area", label="área"),
                          S.parse_positive(pitch_time, "time", label="instante del giro"),
                          S.parse(kick, "angle", label="desvío"),
                          S.parse_positive(mu, "mu", label="mu"),
                          S.parse_positive(body_radius, "length", label="radio del cuerpo"),
                          wind_profile=_parse_wind_profile(wind_profile))
    require_verified(res.checks, "giro gravitatorio")
    return res


def _parse_ascent_stages(stages) -> list:
    """Etapas de enunciado [{thrust, isp, propellant, dry}, ...] -> AscentStage."""
    if not isinstance(stages, (list, tuple)) or not stages:
        raise ControlError(ControlStatus.INVALID, "stages: lista de etapas no vacía")
    parsed = []
    for k, sg in enumerate(stages, start=1):
        if not isinstance(sg, dict) or set(sg) != {"thrust", "isp", "propellant", "dry"}:
            raise ControlError(ControlStatus.INVALID, f"etapa {k}: claves thrust, isp, propellant, dry")
        parsed.append(AS.AscentStage(S.parse_positive(sg["thrust"], "force", label=f"empuje {k}"),
                                     S.parse_positive(sg["isp"], "time", label=f"Isp {k}"),
                                     S.parse_positive(sg["propellant"], "mass", label=f"propulsante {k}"),
                                     S.parse_nonnegative(sg["dry"], "mass", label=f"masa seca {k}")))
    return parsed


def ascenso_varias_etapas(*, mu: str, body_radius: str, stages: list, payload: str, cd: str,
                          area: str, pitch_time: str, kick: str, rotation_rate: str = "0 rad/s",
                          latitude: str = "0 deg", guided_from_stage: int | None = None,
                          pitch_start: str | None = None, pitch_end: str | None = None,
                          wind_profile: list | None = None) -> AS.GravityTurn:
    """Ascenso de varias etapas con rotación. ``stages``: [{thrust, isp, propellant, dry}, ...].

    Con ``guided_from_stage``, ``pitch_start`` y ``pitch_end`` las etapas desde esa siguen la ley
    de tangente lineal (ángulo del empuje sobre la horizontal local)."""
    given = [x is not None for x in (guided_from_stage, pitch_start, pitch_end)]
    if any(given) and not all(given):
        raise ControlError(ControlStatus.INVALID, "guiado: dé guided_from_stage, pitch_start y pitch_end")
    guidance = None if not all(given) else AS.LinearTangentGuidance(
        guided_from_stage, S.parse(pitch_start, "angle", label="φ₀"), S.parse(pitch_end, "angle", label="φ₁"))
    parsed = _parse_ascent_stages(stages)
    res = AS.multistage_ascent(tuple(parsed), S.parse_nonnegative(payload, "mass", label="carga útil"),
                    _number(cd, "Cd"), S.parse_nonnegative(area, "area", label="área"),
                    S.parse_positive(pitch_time, "time", label="instante del giro"),
                    S.parse(kick, "angle", label="desvío"), S.parse_positive(mu, "mu", label="mu"),
                    S.parse_positive(body_radius, "length", label="radio del cuerpo"),
                    rotation_rate_rad_s=S.parse(rotation_rate, "angular_rate", label="rotación"),
                    latitude_rad=S.parse(latitude, "angle", label="latitud"), guidance=guidance,
                    wind_profile=_parse_wind_profile(wind_profile))
    require_verified(res.checks, "ascenso de varias etapas")
    return res


@dataclasses.dataclass(frozen=True)
class AscensoConEventos:
    """Ascenso multietapa + secuencia de eventos (AE-LCH-001, capa 282)."""

    result: AS.GravityTurn
    events: AS.AscentEventSequence


def ascenso_varias_etapas_con_eventos(*, mu: str, body_radius: str, stages: list, payload: str, cd: str,
                                      area: str, pitch_time: str, kick: str, rotation_rate: str = "0 rad/s",
                                      latitude: str = "0 deg", guided_from_stage: int | None = None,
                                      pitch_start: str | None = None, pitch_end: str | None = None,
                                      wind_profile: list | None = None) -> AscensoConEventos:
    """El mismo enunciado que `ascenso_varias_etapas` integrado con la secuencia
    de eventos de staging/guiado (`ascent_event_sequence`, capa 78): el cruce
    exige que el Δv ideal total de los eventos reproduzca el del integrador
    (rel. 1e-9); si no, UNSUPPORTED (nunca un resultado inconsistente)."""
    res = ascenso_varias_etapas(mu=mu, body_radius=body_radius, stages=stages, payload=payload, cd=cd,
                                area=area, pitch_time=pitch_time, kick=kick, rotation_rate=rotation_rate,
                                latitude=latitude, guided_from_stage=guided_from_stage,
                                pitch_start=pitch_start, pitch_end=pitch_end,
                                wind_profile=wind_profile)
    guidance = None if guided_from_stage is None else AS.LinearTangentGuidance(
        guided_from_stage, S.parse(pitch_start, "angle", label="φ₀"),
        S.parse(pitch_end, "angle", label="φ₁"))
    ev = AS.ascent_event_sequence(tuple(_parse_ascent_stages(stages)),
                                  S.parse_nonnegative(payload, "mass", label="carga útil"),
                                  S.parse_positive(pitch_time, "time", label="instante del giro"),
                                  guidance=guidance)
    diff = (ev.total_ideal_dv_m_s - res.ideal_dv_m_s).copy_abs()
    tol = res.ideal_dv_m_s.copy_abs() * Decimal("1e-9") + Decimal("1e-6")
    if diff > tol:
        raise ControlError(ControlStatus.UNSUPPORTED,
                           "eventos no reproducen el Δv ideal del integrador")
    return AscensoConEventos(res, ev)


# -- AE tierra–satélite: Sol, sitio, ángulos de observación, cobertura, eclipses, visibilidad -----

def posicion_sol(*, jde: str) -> GR.SunPosition:
    res = GR.sun_position(_number(jde, "JDE"))
    require_verified(res.checks, "posición del Sol")
    return res


_LAT_DMS = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*deg(?:\s+(\d+(?:\.\d+)?)\s*arcmin)?"
                      r"(?:\s+(\d+(?:\.\d+)?)\s*arcsec)?\s*([NS])?\s*$")


def _latitude_rad(text: str) -> Decimal:
    """Latitud «37 deg 12.8 arcmin [N|S]» (grados, minutos, segundos) o un ángulo con signo."""
    m = _LAT_DMS.match(text) if isinstance(text, str) else None
    if not m or (m.group(2) is None and m.group(3) is None and m.group(4) is None):
        return S.parse(text, "angle", label="latitud")
    ctx = make_context()
    if (m.group(2) and Decimal(m.group(2)) >= 60) or (m.group(3) and Decimal(m.group(3)) >= 60):
        raise ControlError(ControlStatus.INVALID, "latitud: minutos y segundos deben ser < 60")
    v = ctx.add(ctx.add(Decimal(m.group(1)), ctx.divide(Decimal(m.group(2) or 0), 60)),
                ctx.divide(Decimal(m.group(3) or 0), 3600))
    v = -v if m.group(4) == "S" else v
    return ctx.divide(ctx.multiply(v, decimal_pi()), Decimal(180))


def _site(latitude, longitude, height, equatorial_radius, flattening):
    return GR.site_position(_latitude_rad(latitude),
                            S.parse(longitude, "angle", label="longitud"),
                            S.parse(height, "length", label="altura"),
                            S.parse_positive(equatorial_radius, "length", label="radio ecuatorial"),
                            _number(flattening, "achatamiento"))


def _scaled(a: Decimal, tol: Decimal) -> Decimal:
    return make_context().multiply(a, tol)


def _flat(flattening: str | None, inverse_flattening: str | None) -> Decimal:
    """Achatamiento f, dado directamente o por 1/f (como lo da el enunciado)."""
    if (flattening is None) == (inverse_flattening is None):
        raise ControlError(ControlStatus.INVALID, "da el achatamiento o su inverso 1/f (uno)")
    if flattening is not None:
        return _number(flattening, "achatamiento")
    inv = _number(inverse_flattening, "1/f")
    if inv <= 1:
        raise ControlError(ControlStatus.INVALID, "1/f debe ser > 1")
    return make_context().divide(Decimal(1), inv)


def geocentricas(*, latitude: str, longitude: str, height: str, equatorial_radius: str,
                 flattening: str | None = None, inverse_flattening: str | None = None) -> GR.Site:
    """Geográficas (φ, λ, h) → geocéntricas X, Y, Z (EPSG 9602, directa); X, Y, Z en ``ecef``.
    Comprobación: la inversa geodésica devuelve φ, λ y h."""
    a = S.parse_positive(equatorial_radius, "length", label="radio ecuatorial")
    f = _flat(flattening, inverse_flattening)
    site = GR.site_position(_latitude_rad(latitude), S.parse(longitude, "angle", label="longitud"),
                            S.parse(height, "length", label="altura"), a, f)
    back = GR.geodetic_from_ecef(site.ecef, a, f)
    tol = Decimal("1E-30")
    checks = back.checks + (
        compare_abs("φ de vuelta", back.latitude_rad, site.latitude_rad, tol),
        compare_abs("h de vuelta", back.height_m, site.height_m, _scaled(a, tol)),
    )
    site = dataclasses.replace(site, checks=checks)
    require_verified(site.checks, "geocéntricas")
    return site


def geodesicas(*, x: str, y: str, z: str, equatorial_radius: str, flattening: str | None = None,
               inverse_flattening: str | None = None) -> GR.Geodetic:
    """Geocéntricas X, Y, Z → geográficas (φ, λ, h) (EPSG 9602, inversa; iteración de punto fijo)."""
    res = GR.geodetic_from_ecef(tuple(S.parse(t, "length", label=k) for t, k in ((x, "X"), (y, "Y"), (z, "Z"))),
                                S.parse_positive(equatorial_radius, "length", label="radio ecuatorial"),
                                _flat(flattening, inverse_flattening))
    require_verified(res.checks, "geodésicas")
    return res


def _ecef_of(pt: dict, a: Decimal, f: Decimal, who: str) -> tuple:
    if set(pt) == {"x", "y", "z"}:
        return tuple(S.parse(pt[k], "length", label=f"{who}: {k.upper()}") for k in ("x", "y", "z"))
    if set(pt) == {"latitude", "longitude", "height"}:
        return GR.site_position(_latitude_rad(pt["latitude"]), S.parse(pt["longitude"], "angle", label="longitud"),
                                S.parse(pt["height"], "length", label="altura"), a, f).ecef
    raise ControlError(ControlStatus.INVALID, f"{who}: da x, y, z o latitude, longitude, height")


def topocentricas(*, origin: dict, point: dict, equatorial_radius: str, flattening: str | None = None,
                  inverse_flattening: str | None = None) -> GR.Topocentric:
    """Coordenadas topocéntricas U, V, W de un punto respecto de un origen (EPSG 9836/9837); origen y punto por
    geocéntricas (x, y, z) o geográficas (latitude, longitude, height)."""
    a = S.parse_positive(equatorial_radius, "length", label="radio ecuatorial")
    f = _flat(flattening, inverse_flattening)
    res = GR.topocentric(_ecef_of(point, a, f, "punto"), _ecef_of(origin, a, f, "origen"), a, f)
    require_verified(res.checks + res.origin.checks, "topocéntricas")
    return res


def desde_topocentricas(*, east: str, north: str, up: str, origin: dict, equatorial_radius: str,
                        flattening: str | None = None, inverse_flattening: str | None = None):
    """Inversa (EPSG 9836/9837): U, V, W y el origen → X, Y, Z (``point_ecef``) y (φ, λ, h) (``point``)."""
    a = S.parse_positive(equatorial_radius, "length", label="radio ecuatorial")
    f = _flat(flattening, inverse_flattening)
    res = GR.from_topocentric(tuple(S.parse(t, "length", label=k) for t, k in ((east, "U"), (north, "V"), (up, "W"))),
                              _ecef_of(origin, a, f, "origen"), a, f)
    require_verified(res.checks + res.origin.checks, "desde topocéntricas")
    point = GR.geodetic_from_ecef(res.point_ecef, a, f)
    require_verified(point.checks, "desde topocéntricas")
    return res, point


def angulos_observacion(*, r: list, latitude: str, height: str, equatorial_radius: str,
                        jd_ut: str | None = None, longitude: str = "0 deg", flattening: str = "0",
                        v: list | None = None, rotation_rate: str = "0 rad/s",
                        local_sidereal: str | None = None, delta_t: str | None = None,
                        pressure: str | None = None, temperature: str | None = None) -> GR.LookAngles:
    """Ángulos de observación. Fecha juliana UT (y longitud) o ángulo sidéreo local del sitio.

    Con ``delta_t`` (TT − UT) r se toma en J2000 y se pasa al verdadero de la fecha (precesión,
    nutación, GAST). Con ``pressure`` y ``temperature`` se aplica la refracción a la elevación."""
    if (pressure is None) != (temperature is None):
        raise ControlError(ControlStatus.INVALID, "refracción: dé presión y temperatura")
    if _CANON_RE.match(equatorial_radius or "") and _CANON_RE.match(equatorial_radius).group(2) == "DU":
        return _look_angles_canonical(r, latitude, height, equatorial_radius, longitude, flattening,
                                      local_sidereal, dict(jd_ut=jd_ut, v=v, delta_t=delta_t,
                                                           pressure=pressure))
    refr = None if pressure is None else (
        make_context().divide(S.parse(pressure, "pressure", label="presión"), Decimal(100)),
        S.parse(temperature, "temperature", label="temperatura"))
    site = _site(latitude, longitude, height, equatorial_radius, flattening)
    res = GR.look_angles(_vector(r, "length", "r"),
                         None if jd_ut is None else _number(jd_ut, "fecha juliana UT"), site,
                         None if v is None else _vector(v, "speed", "v"),
                         S.parse(rotation_rate, "angular_rate", label="rotación"),
                         local_sidereal_rad=None if local_sidereal is None else
                         S.parse(local_sidereal, "angle", label="ángulo sidéreo local"),
                         apparent=delta_t is not None,
                         delta_t_s=None if delta_t is None else S.parse(delta_t, "time", label="ΔT"),
                         refraction=refr)
    require_verified(res.checks, "ángulos de observación")
    return res


def _look_angles_canonical(r, latitude, height, equatorial_radius, longitude, flattening,
                           local_sidereal, si_only: dict) -> GR.LookAngles:
    """Ángulos con longitudes en DU: la geometría es homogénea en longitud, el alcance sale en DU."""
    import dataclasses
    extra = [k for k, val in si_only.items() if val is not None]
    if extra:
        raise ControlError(ControlStatus.INVALID,
                           f"en unidades canónicas solo hay geometría con ángulo sidéreo local: {extra}")
    if local_sidereal is None:
        raise ControlError(ControlStatus.INVALID, "unidades canónicas: dé el ángulo sidéreo local")
    if not isinstance(r, (list, tuple)) or len(r) != 3:
        raise ControlError(ControlStatus.INVALID, "r: se esperaban 3 componentes")
    re_ = _canon(equatorial_radius, "length", "radio ecuatorial")
    if re_ <= 0:
        raise ControlError(ControlStatus.INVALID, "radio ecuatorial debe ser > 0")
    site = GR.site_position(_latitude_rad(latitude), S.parse(longitude, "angle", label="longitud"),
                            _canon(height, "length", "altura"), re_, _number(flattening, "achatamiento"))
    res = GR.look_angles(tuple(_canon_exact(x, "length", f"r[{k}]") for k, x in enumerate(r)), None, site,
                         local_sidereal_rad=S.parse(local_sidereal, "angle", label="ángulo sidéreo local"))
    require_verified(res.checks, "ángulos de observación")
    return dataclasses.replace(res, units="canónicas (DU)")


def traza_en_tierra(*, r: list, jd_ut: str, equatorial_radius: str, flattening: str = "0") -> GR.Geodetic:
    res = GR.ground_track(_vector(r, "length", "r"), _number(jd_ut, "fecha juliana UT"),
                          S.parse_positive(equatorial_radius, "length", label="radio ecuatorial"),
                          _number(flattening, "achatamiento"))
    require_verified(res.checks, "traza en tierra")
    return res


def cobertura(*, altitude: str, min_elevation: str, body_radius: str, mu: str | None = None) -> GR.Coverage:
    """Cobertura de una órbita circular; con ``mu`` también la duración del paso más largo (Tierra sin rotar)."""
    res = GR.coverage(S.parse_positive(altitude, "length", label="altitud"),
                      S.parse(min_elevation, "angle", label="elevación mínima"),
                      S.parse_positive(body_radius, "length", label="radio"),
                      None if mu is None else S.parse_positive(mu, "mu", label="mu"))
    require_verified(res.checks, "cobertura")
    return res


def distancia_minima_estacion(*, altitude: str, inclination: str, latitude: str,
                              body_radius: str) -> GR.MinimumRange:
    """Distancia mínima de una estación (latitud dada) a un satélite en órbita circular inclinada."""
    res = GR.minimum_range(S.parse_positive(altitude, "length", label="altitud"),
                           S.parse(inclination, "angle", label="inclinación"),
                           S.parse(latitude, "angle", label="latitud"),
                           S.parse_positive(body_radius, "length", label="radio"))
    require_verified(res.checks, "distancia mínima")
    return res


def fraccion_eclipse(*, body_radius: str, mu: str, beta: str = "0 deg",
                     altitude: str | None = None, r: str | None = None,
                     period: str | None = None) -> GR.EclipseFraction:
    """Eclipse cilíndrico de una órbita circular dada por altitud, radio o periodo (uno solo);
    β = 0 por defecto (caso 2D, eclipse máximo)."""
    mu_v = S.parse_positive(mu, "mu", label="mu")
    rb = S.parse_positive(body_radius, "length", label="radio")
    radius = _orbit_radius(mu=mu_v, r=r, altitude=altitude, period=period,
                           body_radius=body_radius, who="eclipse")
    if radius <= rb:
        raise ControlError(ControlStatus.INVALID, "eclipse: la órbita debe quedar fuera del cuerpo")
    res = GR.eclipse_fraction(make_context().subtract(radius, rb),
                              S.parse(beta, "angle", label="β"), rb, mu_v)
    require_verified(res.checks, "fracción de eclipse")
    return res



def comparar_eclipse(*, body_radius_1: str, body_radius_2: str, mu: str, beta: str = "0 deg",
                     r: str | None = None, period: str | None = None) -> GR.EclipseComparison:
    """Misma órbita circular (radio o periodo, uno solo) con dos radios del cuerpo: duración del eclipse
    cilíndrico con cada uno y su diferencia (2.º − 1.º)."""
    mu_v = S.parse_positive(mu, "mu", label="mu")
    radius = _orbit_radius(mu=mu_v, r=r, altitude=None, period=period, body_radius=body_radius_1,
                           who="eclipse")
    res = GR.eclipse_comparison(radius, S.parse(beta, "angle", label="β"),
                                S.parse_positive(body_radius_1, "length", label="radio 1"),
                                S.parse_positive(body_radius_2, "length", label="radio 2"), mu_v)
    require_verified(res.checks, "comparación de eclipses")
    return res

def propagar_estado_j2(*, mu: str, r: list, v: list, time: str, body_radius: str, j2: str,
                       model: str = "numeric", step: str = "20 s"):
    """Estado tras ``time`` con J2: ``model="numeric"`` (campo completo, RK4 + Richardson) o
    ``"secular"`` (derivas medias de primer orden; solo devuelve la posición)."""
    from academic_core.domain.circuits.orbital import j2_numeric as JN
    args = (_vector(r, "length", "r"), _vector(v, "speed", "v"), S.parse_positive(time, "time", label="tiempo"),
            S.parse_positive(mu, "mu", label="mu"), S.parse_positive(body_radius, "length", label="radio"),
            _number(j2, "J2"))
    if model == "numeric":
        res = JN.propagate_j2_numeric(*args, step_s=S.parse_positive(step, "time", label="paso"))
    elif model == "secular":
        res = GR.propagate_j2_secular(*args)
    else:
        raise ControlError(ControlStatus.INVALID, "model: 'numeric' o 'secular'")
    require_verified(res.checks, "propagación con J2")
    return res


def ventanas_visibilidad(*, mu: str, r: list, v: list, jd_ut: str, latitude: str, longitude: str,
                         height: str, equatorial_radius: str, duration: str, step: str,
                         min_elevation: str, flattening: str = "0", j2: str | None = None,
                         j2_model: str = "secular") -> GR.Visibility:
    """Ventanas de visibilidad; con ``j2`` propaga con J2 (radio = radio ecuatorial):
    ``j2_model="secular"`` o ``"numeric"`` (campo J2 completo integrado)."""
    site = _site(latitude, longitude, height, equatorial_radius, flattening)
    extra = {} if j2 is None else dict(
        body_radius_m=S.parse_positive(equatorial_radius, "length", label="radio ecuatorial"),
        j2=_number(j2, "J2"), j2_model=j2_model)
    res = GR.visibility_windows(_vector(r, "length", "r"), _vector(v, "speed", "v"),
                                _number(jd_ut, "fecha juliana UT"), site,
                                S.parse_positive(duration, "time", label="duración"),
                                S.parse_positive(step, "time", label="paso"),
                                S.parse(min_elevation, "angle", label="máscara"),
                                S.parse_positive(mu, "mu", label="mu"), **extra)
    require_verified(res.checks, "ventanas de visibilidad")
    return res


# -- AE exámenes AE2104: perturbaciones, repetición sol-síncrona, estrategias, fase, salida ----

from academic_core.domain.circuits.orbital import mission as MS  # noqa: E402
from academic_core.domain.circuits.orbital import perturbations as PT  # noqa: E402


def _int_count(value: object, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ControlError(ControlStatus.INVALID, f"{label} debe ser un entero >= 1")
    return value


def perturbacion_j2_norte_sur(*, mu: str, body_radius: str, j2: str, r: str | None = None,
                              altitude: str | None = None,
                              period: str | None = None) -> PT.J2NorthSouth:
    """Coeficiente de a_NS (J2) = −3μJ2R²/r⁴; órbita por radio, altitud o periodo (uno solo)."""
    mu_v = S.parse_positive(mu, "mu", label="mu")
    rb = S.parse_positive(body_radius, "length", label="radio del cuerpo")
    radius = _orbit_radius(mu=mu_v, r=r, altitude=altitude, period=period,
                           body_radius=body_radius, who="J2 norte-sur")
    res = PT.j2_north_south(mu_v, rb, _number(j2, "J2"), radius)
    require_verified(res.checks, "aceleración norte-sur de J2")
    return res


def perturbacion_j22_este_oeste(*, mu: str, body_radius: str, j22: str, lambda22: str,
                                latitude: str, r: str | None = None, altitude: str | None = None,
                                period: str | None = None) -> PT.J22EastWest:
    """Coeficiente de a_EW (J2,2) = −6μJ2,2R²cos δ/r⁴ y longitudes de equilibrio.

    La latitud la fija el enunciado (un geoestacionario está en δ = 0)."""
    mu_v = S.parse_positive(mu, "mu", label="mu")
    rb = S.parse_positive(body_radius, "length", label="radio del cuerpo")
    radius = _orbit_radius(mu=mu_v, r=r, altitude=altitude, period=period,
                           body_radius=body_radius, who="J2,2 este-oeste")
    res = PT.j22_east_west(mu_v, rb, _number(j22, "J2,2"), S.parse(lambda22, "angle", label="λ2,2"),
                           radius, S.parse(latitude, "angle", label="latitud"))
    require_verified(res.checks, "aceleración este-oeste de J2,2")
    return res


def perturbacion_tercer_cuerpo(*, body_orbit_radius: str, earth_orbit_radius: str,
                               satellite_radius: str, mu_body: str | None = None,
                               body_mass: str | None = None,
                               gravitational_constant: str | None = None,
                               au: str | None = None) -> PT.ThirdBodyPerturbation:
    """Aceleración perturbadora máxima de un tercer cuerpo (μ dado, o masa y G: μ = G·M)."""
    if mu_body is not None:
        if body_mass is not None or gravitational_constant is not None:
            raise ControlError(ControlStatus.INVALID, "da μ del cuerpo, o su masa y G (no ambos)")
        mu_v = S.parse_positive(mu_body, "mu", label="mu del cuerpo")
    else:
        if body_mass is None or gravitational_constant is None:
            raise ControlError(ControlStatus.INVALID, "da μ del cuerpo, o su masa y G")
        mu_v = make_context().multiply(
            S.parse_positive(gravitational_constant, "gravitational_constant", label="G"),
            S.parse_positive(body_mass, "mass", label="masa del cuerpo"))
    res = PT.third_body_max_perturbation(
        mu_v, S.parse_positive(body_orbit_radius, "length", label="radio orbital del cuerpo", au=au),
        S.parse_positive(earth_orbit_radius, "length", label="radio orbital de la Tierra", au=au),
        S.parse_positive(satellite_radius, "length", label="radio del satélite", au=au))
    require_verified(res.checks, "perturbación de tercer cuerpo")
    return res


def orbita_repeticion_sol_sincrona(*, mu: str, body_radius: str, j2: str, sidereal_day: str,
                                   year: str, revolutions: int, days: int,
                                   e: str = "0") -> OD.RepeatSunSynchronous:
    """Órbita de repetición (j revoluciones, k días) y sol-síncrona: T, a, i."""
    res = OD.repeat_sun_synchronous(
        _int_count(revolutions, "j"), _int_count(days, "k"),
        S.parse_positive(sidereal_day, "time", label="día sidéreo"),
        S.parse_positive(year, "time", label="año"), S.parse_positive(mu, "mu", label="mu"),
        S.parse_positive(body_radius, "length", label="radio del cuerpo"), _number(j2, "J2"),
        _number(e, "e"))
    if not res.verified:
        require_verified(res.checks + res.sun_synchronous.checks, "órbita de repetición sol-síncrona")
    return res


def estrategias_cambio_de_plano(*, mu: str, inclination_1: str, inclination_2: str,
                                body_radius: str | None = None,
                                **orbits: str) -> MS.PlaneChangeStrategies:
    """Subir de la órbita 1 a la 2 y girar el plano: giro en r1, en r2 o combinado.

    Órbitas por ``r1``/``altitude_1``/``period_1`` y ``r2``/``altitude_2``/``period_2``.
    """
    _only(orbits, {"r1", "altitude_1", "period_1", "r2", "altitude_2", "period_2"})
    mu_v = S.parse_positive(mu, "mu", label="mu")
    r1 = _orbit_kw(mu_v, _sfx(orbits, "1"), "", "órbita 1", body_radius)
    r2 = _orbit_kw(mu_v, _sfx(orbits, "2"), "", "órbita 2", body_radius)
    d = make_context().subtract(S.parse(inclination_1, "angle", label="inclinación inicial"),
                                S.parse(inclination_2, "angle", label="inclinación final"))
    res = MS.plane_change_strategies(r1, r2, mu_v, d)
    if not res.verified:
        require_verified(res.checks + res.hohmann.checks + res.plane_at_r1.checks
                         + res.plane_at_r2.checks + res.combined.checks, "estrategias de cambio de plano")
    return res


def fase_coorbital(*, mu: str, lead_angle: str, revolutions: int, body_radius: str | None = None,
                   r: str | None = None, altitude: str | None = None,
                   period: str | None = None) -> MS.CoorbitalPhasing:
    """Encuentro coorbital: el objetivo va ``lead_angle`` por delante; N revoluciones de fase."""
    mu_v = S.parse_positive(mu, "mu", label="mu")
    radius = _orbit_radius(mu=mu_v, r=r, altitude=altitude, period=period,
                           body_radius=body_radius, who="fase coorbital")
    rb = None if body_radius is None else S.parse_positive(body_radius, "length", label="radio del cuerpo")
    res = MS.coorbital_phasing(radius, mu_v, S.parse(lead_angle, "angle", label="adelanto del objetivo"),
                               _int_count(revolutions, "N"), rb)
    if not res.verified:
        require_verified(res.checks + res.orbit.checks, "fase coorbital")
    return res


def salida_tangente(*, mu_sun: str, distance_departure: str, distance_target: str,
                    v_inf: str | None = None, au: str | None = None) -> MS.TangentialDeparture:
    """Salida heliocéntrica tangente con V∞ dado (sin V∞: la de Hohmann al destino)."""
    res = MS.tangential_departure(
        S.parse_positive(mu_sun, "mu", label="mu del Sol"),
        S.parse_positive(distance_departure, "length", label="distancia de salida", au=au),
        S.parse_positive(distance_target, "length", label="distancia de destino", au=au),
        None if v_inf is None else S.parse_positive(v_inf, "speed", label="V∞"),
        None if au is None else S.parse_positive(au, "length", label="1 AU"))
    require_verified(res.checks, "salida tangente")
    return res


def perturbacion_radial_armonico(*, mu: str, body_radius: str, degree: int, order: int,
                                 coefficient: str, lambda_nm: str | None = None,
                                 r: str | None = None, altitude: str | None = None,
                                 period: str | None = None) -> PT.RadialHarmonic:
    """Aceleración radial del término Jn (orden 0) o Jn,m del potencial y sus ceros en latitud.

    a_r = coeficiente · Pn,m(sin δ) · cos(m(λ − λn,m)); con orden >= 1 hace falta ``lambda_nm``.
    Órbita por radio, altitud o periodo (uno solo)."""
    if isinstance(order, bool) or not isinstance(order, int):
        raise ControlError(ControlStatus.INVALID, "orden m debe ser entero")
    if order >= 1 and lambda_nm is None:
        raise ControlError(ControlStatus.INVALID, "con orden m >= 1 hace falta λn,m")
    if order == 0 and lambda_nm is not None:
        raise ControlError(ControlStatus.INVALID, "un término zonal (m = 0) no tiene λn,m")
    mu_v = S.parse_positive(mu, "mu", label="mu")
    rb = S.parse_positive(body_radius, "length", label="radio del cuerpo")
    radius = _orbit_radius(mu=mu_v, r=r, altitude=altitude, period=period,
                           body_radius=body_radius, who="armónico radial")
    lam = Decimal(0) if lambda_nm is None else S.parse(lambda_nm, "angle", label="λn,m")
    res = PT.radial_harmonic(mu_v, rb, degree, order, _number(coefficient, "Jn,m"), radius, lam)
    require_verified(res.checks, "aceleración radial del armónico")
    return res


def perturbacion_borde_esfera_influencia(*, distance: str, main_mass: str, third_mass: str,
                                         mu_main: str, mu_third: str,
                                         au: str | None = None) -> PT.SoiPerturbation:
    """Radio de la esfera de influencia (con las masas) y, en su borde hacia el tercer cuerpo,
    la atracción del principal, la perturbación efectiva del tercero y su cociente."""
    res = PT.soi_perturbation(
        S.parse_positive(mu_main, "mu", label="mu del cuerpo principal"),
        S.parse_positive(mu_third, "mu", label="mu del tercer cuerpo"),
        S.parse_positive(main_mass, "mass", label="masa del cuerpo principal"),
        S.parse_positive(third_mass, "mass", label="masa del tercer cuerpo"),
        S.parse_positive(distance, "length", label="distancia al tercer cuerpo", au=au))
    require_verified(res.checks, "perturbación en el borde de la esfera de influencia")
    return res


def etapas_identicas(*, isp: str, g0: str, payload_fraction: str, structural_ratio: str,
                     stages: int) -> RK.IdenticalStages:
    """Δv de N etapas idénticas (misma Isp, σ = m_estructura/m_propulsante y p_i = p_tot^(1/N))."""
    res = RK.identical_stages(S.parse_positive(isp, "time", label="Isp"),
                              S.parse_positive(g0, "acceleration", label="g0"),
                              _number(payload_fraction, "fracción de carga útil"),
                              _number(structural_ratio, "σ"), _int_count(stages, "N"))
    require_verified(res.checks, "etapas idénticas")
    return res


def orbita_repeticion_j2(*, mu: str, body_radius: str, j2: str, sidereal_day: str, a: str,
                         revolutions: int, days: int, e: str = "0") -> OD.EarthRepeatOrbit:
    """Inclinación de una órbita de semieje ``a`` que repite la traza (j revoluciones, k días) con J2."""
    res = OD.earth_repeat_inclination(
        _int_count(revolutions, "j"), _int_count(days, "k"),
        S.parse_positive(sidereal_day, "time", label="día sidéreo"),
        S.parse_positive(a, "length", label="semieje mayor"), S.parse_positive(mu, "mu", label="mu"),
        S.parse_positive(body_radius, "length", label="radio del cuerpo"), _number(j2, "J2"), _number(e, "e"))
    require_verified(res.checks, "órbita de repetición con J2")
    return res


# -- AE orientación de la Tierra (IAU 1976/1980/1982/1994) -------------------------------------

def orientacion_tierra_iau1980(*, date: str, ut1_minus_utc: str, xp: str, yp: str,
                               dpsi: str = "0 arcsec", deps: str = "0 arcsec"):
    """Matriz GCRS → ITRS clásica en un instante UTC con los datos del IERS del enunciado."""
    from academic_core.domain.circuits.orbital import earth_attitude as EA

    when = S.parse_date(date)
    ctx = make_context()

    def arcsec(text: str, label: str) -> Decimal:
        return ctx.divide(ctx.multiply(S.parse(text, "angle", label=label), Decimal(648000)), decimal_pi())

    sec = ctx.add(Decimal(when.second), ctx.divide(Decimal(when.microsecond), Decimal(1000000)))
    res = EA.earth_attitude_iau1980(when.year, when.month, when.day, when.hour, when.minute, sec,
                                    S.parse(ut1_minus_utc, "time", label="UT1 − UTC"),
                                    arcsec(xp, "xp"), arcsec(yp, "yp"), arcsec(dpsi, "dψ"),
                                    arcsec(deps, "dε"))
    require_verified(res.checks, "orientación de la Tierra")
    return res


# -- Elementos desde (r, v) con casos especiales (AS-11b) ----------------------------------

_EXACT_RE = re.compile(
    r"^\s*([+-])?\s*(sqrt\(\s*(?P<a>[^()]+?)\s*\)|(?P<b>[^\s()]+))\s*(?P<u>\S+)\s*$")
_NUM_RE = re.compile(r"^(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?$")


def _exact_value(body: str, label: str) -> Decimal:
    """«número» o «número/número» positivo tal como lo escribe el enunciado."""
    parts = [x.strip() for x in body.split("/")]
    if len(parts) not in (1, 2) or not all(_NUM_RE.match(x) for x in parts):
        raise ControlError(ControlStatus.INVALID, f"{label}: número no reconocido: {body!r}")
    num = Decimal(parts[0])
    if len(parts) == 1:
        return num
    den = Decimal(parts[1])
    if den == 0:
        raise ControlError(ControlStatus.INVALID, f"{label}: división por cero")
    return make_context().divide(num, den)


def _canon_exact(text: str, kind: str, label: str) -> Decimal:
    """Componente canónica escrita como en el enunciado: «-sqrt(1/2) DU», «1/2 DU/TU», «0 DU»."""
    m = _EXACT_RE.match(text or "") if isinstance(text, str) else None
    if not m or m.group("u") not in _CANON_UNITS[kind]:
        raise ControlError(ControlStatus.INVALID,
                           f"{label}: se esperaba «[−]número|a/b|sqrt(a/b) unidad» con unidad en "
                           f"{sorted(_CANON_UNITS[kind])} (no se mezclan canónicas y SI): {text!r}")
    if m.group("a") is not None:
        val = decimal_sqrt(_exact_value(m.group("a"), label))
    else:
        val = _exact_value(m.group("b"), label)
    return -val if m.group(1) == "-" else val


def elementos_orbitales(*, mu: str, r: list, v: list, au: str | None = None,
                        du: str | None = None) -> LB.GeneralElements:
    """Elementos desde (r, v) incluidos ecuatorial y circular (ϖ, u, l; Ω/ω/ν indefinidos = None).

    Con ``mu`` canónico (DU³/TU², AU³/TU²) las componentes van en DU y DU/TU y admiten la
    escritura exacta del enunciado (``sqrt(1/2)``, ``1/2``); con ``mu`` SI, unidades SI. Con ``mu`` SI y
    ``du`` (p. ej. «6378.14 km») el resultado sale en unidades canónicas DU y TU = √(DU³/μ) (μ = 1).
    """
    if du is not None:
        if _is_canonical(mu) or au is not None:
            raise ControlError(ControlStatus.INVALID, "du solo con mu en SI y sin au")
        mu_si = S.parse_positive(mu, "mu", label="mu")
        du_m = S.parse_positive(du, "length", label="unidad de distancia")
        ctx = make_context()
        speed_unit = decimal_sqrt(ctx.divide(mu_si, du_m))  # DU/TU con TU = √(DU³/μ)
        r_v = tuple(ctx.divide(x, du_m) for x in _vector(r, "length", "r"))
        v_v = tuple(ctx.divide(x, speed_unit) for x in _vector(v, "speed", "v"))
        res = LB.elements_from_state_general(r_v, v_v, Decimal(1))
        si = LB.elements_from_state_general(_vector(r, "length", "r"), _vector(v, "speed", "v"), mu_si)
        res = dataclasses.replace(res, checks=res.checks + (
            compare("a canónico · DU = a en SI", ctx.multiply(res.a, du_m), si.a),
            compare_abs("e canónica = e en SI", res.e, si.e, Decimal("1E-30"))))
        require_verified(res.checks, "elementos orbitales (canónicos desde SI)")
        return res
    if _is_canonical(mu):
        if au is not None:
            raise ControlError(ControlStatus.INVALID, "au no aplica con unidades canónicas")
        mu_v = _canon(mu, "mu", "mu")
        if mu_v <= 0:
            raise ControlError(ControlStatus.INVALID, "mu debe ser > 0")
        for vec, lab in ((r, "r"), (v, "v")):
            if not isinstance(vec, (list, tuple)) or len(vec) != 3:
                raise ControlError(ControlStatus.INVALID, f"{lab}: se esperaban 3 componentes")
        r_v = tuple(_canon_exact(x, "length", f"r[{k}]") for k, x in enumerate(r))
        v_v = tuple(_canon_exact(x, "speed", f"v[{k}]") for k, x in enumerate(v))
    else:
        mu_v = S.parse_positive(mu, "mu", label="mu")
        r_v = _vector(r, "length", "r", au)
        v_v = _vector(v, "speed", "v")
    res = LB.elements_from_state_general(r_v, v_v, mu_v)
    require_verified(res.checks, "elementos orbitales (casos especiales)")
    return res


def _state_inputs(mu, r, v, au, who):
    if _is_canonical(mu):
        if au is not None:
            raise ControlError(ControlStatus.INVALID, "au no aplica con unidades canónicas")
        mu_v = _canon(mu, "mu", "mu")
        if mu_v <= 0:
            raise ControlError(ControlStatus.INVALID, "mu debe ser > 0")
        for vec, lab in ((r, "r"), (v, "v")):
            if not isinstance(vec, (list, tuple)) or len(vec) != 3:
                raise ControlError(ControlStatus.INVALID, f"{who}: {lab}: se esperaban 3 componentes")
        return (mu_v, tuple(_canon_exact(x, "length", f"r[{k}]") for k, x in enumerate(r)),
                tuple(_canon_exact(x, "speed", f"v[{k}]") for k, x in enumerate(v)))
    return (S.parse_positive(mu, "mu", label="mu"), _vector(r, "length", "r", au),
            _vector(v, "speed", "v"))


def estado_tras_delta_nu(*, mu: str, r: list, v: list, delta_true_anomaly: str,
                         au: str | None = None) -> SV.TrueAnomalyStep:
    """(r, v) tras un cambio Δν de anomalía verdadera (funciones f y g) y el tiempo de vuelo."""
    mu_v, r_v, v_v = _state_inputs(mu, r, v, au, "estado tras Δν")
    res = SV.state_after_true_anomaly_change(r_v, v_v, S.parse(delta_true_anomaly, "angle", label="Δν"), mu_v)
    require_verified(res.checks, "estado tras Δν")
    return res


# -- Misión por cónicas empalmadas en unidades canónicas (Lutze cap. 7) ---------------------

def _canon_unit(text: str, units: set, label: str) -> Decimal:
    m = _CANON_RE.match(text or "") if isinstance(text, str) else None
    if not m or m.group(2) not in units:
        raise ControlError(ControlStatus.INVALID, f"{label}: se esperaba un valor en {sorted(units)}: {text!r}")
    v = Decimal(m.group(1))
    if not v.is_finite() or v <= 0:
        raise ControlError(ControlStatus.INVALID, f"{label}: debe ser > 0")
    return v


def _ref_speed_km_s(ref_speed, mu, radius, label):
    """Velocidad de referencia (km/s por DU/TU): dada, o √(μ/R) del planeta."""
    if (ref_speed is None) == (mu is None or radius is None):
        raise ControlError(ControlStatus.INVALID, f"{label}: dé la velocidad de referencia o (μ, radio)")
    if ref_speed is not None:
        return make_context().divide(S.parse_positive(ref_speed, "speed", label=label), Decimal(1000))
    ctx = make_context()
    mu_v = S.parse_positive(mu, "mu", label=f"μ ({label})")
    r_v = S.parse_positive(radius, "length", label=f"radio ({label})")
    return ctx.divide(decimal_sqrt(ctx.divide(mu_v, r_v)), Decimal(1000))


def mision_conicas_empalmadas(*, departure_radius: str, arrival_radius: str, sun_ref_speed: str,
                              parking_radius: str, periapsis_radius: str, flyby_side: str,
                              transfer_period: str | None = None, transfer_a: str | None = None,
                              departure_ref_speed: str | None = None, departure_mu: str | None = None,
                              departure_body_radius: str | None = None, arrival_ref_speed: str | None = None,
                              arrival_mu: str | None = None, arrival_body_radius: str | None = None):
    """Salida, llegada con captura y sobrevuelo (cónicas empalmadas, canónicas del Sol y de cada planeta).

    ``transfer_period`` en años («2 yr»; 1 yr = 2π TU del Sol) o ``transfer_a`` en AU. Radios planetarios en
    DU del planeta. Velocidades de referencia en km/s o desde (μ, radio) del planeta."""
    from academic_core.domain.circuits.orbital import patched_mission as PM
    if (transfer_period is None) == (transfer_a is None):
        raise ControlError(ControlStatus.INVALID, "dé el periodo o el semieje mayor de la transferencia (uno)")
    ctx = make_context()
    if transfer_period is not None:
        t = _canon_unit(transfer_period, {"yr"}, "periodo de la transferencia")
        a = ctx.exp(ctx.divide(ctx.multiply(Decimal(2), ctx.ln(t)), Decimal(3)))   # a³ = T² (AU, años)
    else:
        a = _canon_unit(transfer_a, {"AU"}, "a de la transferencia")
    res = PM.patched_conic_mission(
        r1=_canon_unit(departure_radius, {"AU"}, "radio de salida"),
        r2=_canon_unit(arrival_radius, {"AU"}, "radio de llegada"),
        a_transfer=a,
        sun_ref_speed=ctx.divide(S.parse_positive(sun_ref_speed, "speed", label="referencia del Sol"), Decimal(1000)),
        departure_ref_speed=_ref_speed_km_s(departure_ref_speed, departure_mu, departure_body_radius, "salida"),
        parking_radius=_canon_unit(parking_radius, {"DU"}, "radio de aparcamiento"),
        arrival_ref_speed=_ref_speed_km_s(arrival_ref_speed, arrival_mu, arrival_body_radius, "llegada"),
        periapsis_radius=_canon_unit(periapsis_radius, {"DU"}, "radio de periapsis"),
        flyby_side=flyby_side)
    require_verified(res.checks, "misión por cónicas empalmadas")
    return res


def inclinacion_critica(*, retrograde: bool = False) -> Decimal:
    """Inclinación crítica en grados (ω̇ = 0 con J2: 5 sen² i − 4 = 0)."""
    if not isinstance(retrograde, bool):
        raise ControlError(ControlStatus.INVALID, "retrograde debe ser bool")
    ctx = make_context()
    return ctx.divide(ctx.multiply(OD.critical_inclination(retrograde), Decimal(180)), decimal_pi())


def energia_orbital(*, mu: str, speed: str, r: str | None = None, altitude: str | None = None,
                    body_radius: str | None = None, r_target: str | None = None,
                    altitude_target: str | None = None) -> OS.EnergyState:
    """Ecuación de la energía desde (r0, v0): velocidad en otro radio, altura máxima vertical, V∞, v_esc."""
    mu_v = S.parse_positive(mu, "mu", label="mu")
    r0 = _apsis_radius(mu_v, r, altitude, body_radius, "energía (inicio)")
    rt = None
    if r_target is not None or altitude_target is not None:
        rt = _apsis_radius(mu_v, r_target, altitude_target, body_radius, "energía (destino)")
    res = OS.energy_state(r0, S.parse(speed, "speed", label="v0"), mu_v, rt, _opt_radius(body_radius))
    require_verified(res.checks, "ecuación de la energía")
    return res


def _sun_canonical(mu: str, time_unit: str | None, reference_speed: str | None):
    """μ del Sol en AU³/TU² (= 1) y conversiones opcionales: TU en días y AU/TU en km/s."""
    m = _CANON_RE.match(mu or "") if isinstance(mu, str) else None
    if not m or m.group(2) != "AU^3/TU^2" or Decimal(m.group(1)) != 1:
        raise ControlError(ControlStatus.INVALID,
                           "unidades canónicas del Sol: mu = «1 AU^3/TU^2» (no se mezclan canónicas y SI)")
    tu_days = None if time_unit is None else make_context().divide(
        S.parse_positive(time_unit, "time", label="TU"), Decimal(86400))
    ref = None if reference_speed is None else make_context().divide(
        S.parse_positive(reference_speed, "speed", label="velocidad de referencia (por AU/TU)"), Decimal(1000))
    return tu_days, ref


def transferencia_tangente_perihelio(*, mu: str, r1: str, r2: str, transfer: str | None = None,
                                     transfer_a: str | None = None, time_unit: str | None = None,
                                     reference_speed: str | None = None):
    """Transferencia heliocéntrica tangente a la órbita interior (perihelio r1) hasta la órbita r2.

    ``transfer``: «hohmann» (tangente a ambas) o «parabola»; o bien ``transfer_a`` (AU) para una elipse.
    Llegada no tangente: ΔV2 por la ley de cosenos. ``time_unit`` (días por TU, «58.1328 d») y
    ``reference_speed`` (km/s por AU/TU) solo convierten las salidas."""
    from academic_core.domain.circuits.orbital import canonical_trip as CT
    tu_days, ref = _sun_canonical(mu, time_unit, reference_speed)
    if (transfer is None) == (transfer_a is None):
        raise ControlError(ControlStatus.INVALID, "dé el tipo de transferencia o su semieje mayor (uno)")
    if transfer is not None and transfer not in ("hohmann", "parabola"):
        raise ControlError(ControlStatus.INVALID, "transfer: «hohmann» o «parabola»")
    res = CT.tangent_transfer(
        r1=_canon_unit(r1, {"AU"}, "r1"), r2=_canon_unit(r2, {"AU"}, "r2"),
        kind=transfer or "ellipse",
        a=None if transfer_a is None else _canon_unit(transfer_a, {"AU"}, "a de la transferencia"),
        ref_speed_km_s=ref, tu_days=tu_days)
    require_verified(res.checks, "transferencia tangente en el perihelio")
    return res


def ida_y_vuelta_canonica(*, mu: str, r_home: str, r_target: str, phase_epoch: str,
                          time_unit: str | None = None, reference_speed: str | None = None):
    """Ida y vuelta por Hohmann en unidades canónicas del Sol con el diario del viaje (VT cap. 6).

    ``phase_epoch``: θ2 − θ1 en la época (ángulo con unidad; «0 deg» en conjunción)."""
    from academic_core.domain.circuits.orbital import canonical_trip as CT
    tu_days, ref = _sun_canonical(mu, time_unit, reference_speed)
    res = CT.hohmann_round_trip(
        r1=_canon_unit(r_home, {"AU"}, "radio de origen"), r2=_canon_unit(r_target, {"AU"}, "radio de destino"),
        phase_epoch_rad=S.parse(phase_epoch, "angle", label="fase en la época"),
        ref_speed_km_s=ref, tu_days=tu_days)
    require_verified(res.checks + res.transfer.checks, "ida y vuelta canónica")
    return res


def paso_por_radio(*, mu: str, r: str, e: str, a: str | None = None, v_inf: str | None = None):
    """Anomalías y tiempos desde el periapsis en que la cónica pasa por el radio r.

    Elipse: ``a`` y ``e``. Hipérbola: ``a`` (negativo) o ``v_inf``, y ``e``."""
    from academic_core.domain.circuits.orbital import radius_crossing as RC
    res = RC.radius_crossing(
        mu_m3_s2=S.parse_positive(mu, "mu", label="mu"), e=_number(e, "e"),
        r_m=S.parse_positive(r, "length", label="r"),
        a_m=None if a is None else S.parse(a, "length", label="a"),
        v_inf_m_s=None if v_inf is None else S.parse_positive(v_inf, "speed", label="V∞"))
    require_verified(res.checks, "paso por un radio")
    return res
