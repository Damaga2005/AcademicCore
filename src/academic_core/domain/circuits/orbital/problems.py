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
from academic_core.domain.circuits.orbital.maneuvers import (
    BiellipticTransfer,
    CircularOrbit,
    HohmannPlaneChange,
    HyperbolicExcess,
    OneTangentBurn,
    PlaneAngle,
    PlaneChange,
    SphereOfInfluence,
    bielliptic_transfer,
    circular_orbit,
    circular_orbit_from_period,
    hohmann_with_plane_change,
    hyperbolic_excess,
    one_tangent_burn,
    plane_change,
    plane_change_angle,
    sphere_of_influence,
)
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
                      period_2: str | None = None, au: str | None = None) -> HohmannTransfer:
    """Hohmann entre órbitas circulares de un mismo cuerpo.

    Cada órbita se da por su radio (``r1``/``r2``), por su altitud
    (``altitude_1``/``altitude_2``, con ``body_radius``) **o** por su
    periodo (``period_1``/``period_2``, p. ej. la geosíncrona con el día
    sidéreo que fije el enunciado). Radios en ``AU`` exigen ``au``.
    """
    mu_v = S.parse_positive(mu, "mu", label="mu")
    res = hohmann_transfer(
        _orbit_radius(mu=mu_v, r=r1, altitude=altitude_1, period=period_1,
                      body_radius=body_radius, who="órbita 1", au=au),
        _orbit_radius(mu=mu_v, r=r2, altitude=altitude_2, period=period_2,
                      body_radius=body_radius, who="órbita 2", au=au),
        mu_v)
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


# -- AE maniobras: órbitas de un cuerpo -----------------------------------------

def _orbit_kw(mu_v: Decimal, kw: dict, suffix: str, who: str, body_radius, au=None) -> Decimal:
    return _orbit_radius(mu=mu_v, r=kw["r"], altitude=kw["altitude"], period=kw["period"],
                         body_radius=body_radius, who=who, au=au)


def orbita_circular(*, mu: str, r: str | None = None, altitude: str | None = None,
                    period: str | None = None, body_radius: str | None = None,
                    au: str | None = None) -> CircularOrbit:
    """Órbita circular: velocidad, periodo, radio y velocidad de escape."""
    mu_v = S.parse_positive(mu, "mu", label="mu")
    if period is not None and r is None and altitude is None:
        res = circular_orbit_from_period(S.parse_positive(period, "time", label="periodo"), mu_v)
    else:
        res = circular_orbit(_orbit_radius(mu=mu_v, r=r, altitude=altitude, period=period,
                                           body_radius=body_radius, who="órbita", au=au), mu_v)
    require_verified(res.checks, "órbita circular")
    return res


def cambio_de_plano(*, mu: str, inclination_1: str, inclination_2: str,
                    r: str | None = None, altitude: str | None = None,
                    period: str | None = None, body_radius: str | None = None) -> PlaneChange:
    """Cambio de plano simple en una órbita circular (mismo tamaño)."""
    mu_v = S.parse_positive(mu, "mu", label="mu")
    radius = _orbit_radius(mu=mu_v, r=r, altitude=altitude, period=period,
                           body_radius=body_radius, who="órbita")
    i1 = S.parse(inclination_1, "angle", label="inclinación inicial")
    i2 = S.parse(inclination_2, "angle", label="inclinación final")
    res = plane_change(circular_orbit(radius, mu_v).v_m_s, make_context().subtract(i1, i2))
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


def angulo_cambio_de_plano(*, inclination_1: str, raan_1: str,
                           inclination_2: str, raan_2: str) -> PlaneAngle:
    """Ángulo de giro del plano orbital al cambiar inclinación y nodo ascendente."""
    res = plane_change_angle(S.parse(inclination_1, "angle", label="i inicial"),
                             S.parse(raan_1, "angle", label="Ω inicial"),
                             S.parse(inclination_2, "angle", label="i final"),
                             S.parse(raan_2, "angle", label="Ω final"))
    require_verified(res.checks, "ángulo de cambio de plano")
    return res


def un_impulso_tangente(*, mu: str, a_transfer: str, body_radius: str | None = None,
                        au: str | None = None, **orbits: str) -> OneTangentBurn:
    """Transferencia de un impulso tangente (salida en el pericentro).

    Órbitas por ``r1``/``altitude_1``/``period_1`` (salida) y
    ``r2``/``altitude_2``/``period_2`` (llegada).
    """
    _only(orbits, {"r1", "altitude_1", "period_1", "r2", "altitude_2", "period_2"})
    mu_v = S.parse_positive(mu, "mu", label="mu")
    r1 = _orbit_kw(mu_v, _sfx(orbits, "1"), "", "órbita 1", body_radius, au)
    r2 = _orbit_kw(mu_v, _sfx(orbits, "2"), "", "órbita 2", body_radius, au)
    res = one_tangent_burn(r1, r2, S.parse_positive(a_transfer, "length",
                                                    label="a de transferencia", au=au),
                           mu_v)
    require_verified(res.checks, "un impulso tangente")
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
                             **orbits: str) -> BiellipticTransfer:
    """Bielíptica entre dos órbitas circulares con apocentro intermedio ``rb``."""
    _only(orbits, {"r1", "altitude_1", "period_1", "r2", "altitude_2", "period_2"})
    mu_v = S.parse_positive(mu, "mu", label="mu")
    r1 = _orbit_kw(mu_v, _sfx(orbits, "1"), "", "órbita 1", body_radius)
    r2 = _orbit_kw(mu_v, _sfx(orbits, "2"), "", "órbita 2", body_radius)
    res = bielliptic_transfer(r1, r2, S.parse_positive(rb, "length", label="rb"), mu_v)
    require_verified(res.checks, "bielíptica")
    return res


def exceso_hiperbolico(*, mu: str, burnout_speed: str, r: str | None = None,
                       altitude: str | None = None, body_radius: str | None = None) -> HyperbolicExcess:
    """V∞ a partir de la velocidad de apagado a una altitud o radio."""
    mu_v = S.parse_positive(mu, "mu", label="mu")
    radius = _orbit_radius(mu=mu_v, r=r, altitude=altitude, period=None,
                           body_radius=body_radius, who="apagado")
    res = hyperbolic_excess(S.parse_positive(burnout_speed, "speed", label="v de apagado"),
                            radius, mu_v)
    require_verified(res.checks, "exceso hiperbólico")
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
    """Cohete por etapas; cada etapa es ``{"propellant", "dry", "isp"}`` (primera = la de abajo)."""
    if not isinstance(stages, (list, tuple)) or not stages:
        raise ControlError(ControlStatus.INVALID, "hace falta al menos una etapa")
    parsed = []
    for k, st in enumerate(stages, 1):
        who = f"etapa {k}"
        parsed.append(Stage(
            S.parse_positive(_req(st, "propellant", who), "mass", label=f"{who}: propulsante"),
            S.parse_nonnegative(_req(st, "dry", who), "mass", label=f"{who}: masa seca"),
            S.parse_positive(_req(st, "isp", who), "time", label=f"{who}: Isp"),
        ))
    res = multistage(tuple(parsed), S.parse_nonnegative(payload, "mass", label="carga útil"))
    require_verified(res.checks, "cohete multietapa")
    return res
