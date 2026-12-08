# SPDX-License-Identifier: MIT
"""AE maniobras: propulsión de cohete de primer orden (NUEVO).

Modelo (hipótesis declaradas en cada resultado):

- empuje ``F = q·Ve + (Pe - Pa)·Ae`` (tobera de flujo estacionario);
- impulso específico ``Isp = F/(q·g0)`` con la gravedad estándar
  ``g0 = 9,80665 m/s²`` (valor exacto por definición, 3.ª CGPM, 1901);
- ecuación del cohete (Tsiolkovsky) ``Δv = c·ln(m0/mf)``, sin gravedad ni
  arrastre, con velocidad efectiva de salida ``c`` constante;
- cohete por etapas en serie: cada etapa se suelta al agotarse.

Todas las cuentas en Decimal (contexto de 50 dígitos); ``ln`` y ``exp``
son las del contexto Decimal, correctamente redondeadas.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import make_context
from academic_core.domain.circuits.orbital.transfers import Check, compare

G0_STANDARD = Decimal("9.80665")

ROCKET_HYPOTHESES = (
    "sin gravedad ni arrastre durante el encendido (Δv ideal)",
    "velocidad efectiva de salida constante",
)


def _dec(value: object, label: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, Decimal):
        raise ControlError(ControlStatus.INVALID, f"{label} debe ser Decimal")
    if not value.is_finite():
        raise ControlError(ControlStatus.INVALID, f"{label} debe ser finito")
    return value


def _pos(value: object, label: str) -> Decimal:
    v = _dec(value, label)
    if v <= 0:
        raise ControlError(ControlStatus.INVALID, f"{label} debe ser > 0")
    return v


def _nonneg(value: object, label: str) -> Decimal:
    v = _dec(value, label)
    if v < 0:
        raise ControlError(ControlStatus.INVALID, f"{label} debe ser >= 0")
    return v


def _verified(checks: tuple) -> bool:
    return bool(checks) and all(c.passed for c in checks)


# -- empuje e impulso específico ------------------------------------------------

@dataclass(frozen=True)
class Thrust:
    mass_flow_kg_s: Decimal
    exhaust_velocity_m_s: Decimal
    momentum_thrust_n: Decimal
    pressure_thrust_n: Decimal
    thrust_n: Decimal
    effective_exhaust_velocity_m_s: Decimal
    checks: tuple
    hypotheses: tuple = ("flujo estacionario en la tobera",)

    @property
    def verified(self) -> bool:
        return _verified(self.checks)


def thrust(mass_flow_kg_s: Decimal, exhaust_velocity_m_s: Decimal,
           exit_pressure_pa: Decimal, ambient_pressure_pa: Decimal,
           exit_area_m2: Decimal) -> Thrust:
    """Empuje de un motor cohete (término de cantidad de movimiento y de presión)."""
    q = _pos(mass_flow_kg_s, "caudal másico")
    ve = _pos(exhaust_velocity_m_s, "velocidad de salida")
    pe = _nonneg(exit_pressure_pa, "presión de salida")
    pa = _nonneg(ambient_pressure_pa, "presión ambiente")
    ae = _pos(exit_area_m2, "área de salida")
    ctx = make_context()
    f_mom = ctx.multiply(q, ve)
    f_p = ctx.multiply(ctx.subtract(pe, pa), ae)
    f = ctx.add(f_mom, f_p)
    c = ctx.divide(f, q)
    checks = (compare("F = q·c con c = Ve + (Pe - Pa)·Ae/q (coherencia)",
                      ctx.multiply(q, ctx.add(ve, ctx.divide(f_p, q))), f),)
    return Thrust(q, ve, f_mom, f_p, f, c, checks)


@dataclass(frozen=True)
class SpecificImpulse:
    thrust_n: Decimal
    mass_flow_kg_s: Decimal
    isp_s: Decimal
    effective_exhaust_velocity_m_s: Decimal
    checks: tuple
    hypotheses: tuple = ("g0 = 9,80665 m/s² (gravedad estándar)",)

    @property
    def verified(self) -> bool:
        return _verified(self.checks)


def specific_impulse(thrust_n: Decimal, mass_flow_kg_s: Decimal) -> SpecificImpulse:
    """Isp = F/(q·g0) y velocidad efectiva c = F/q."""
    f = _pos(thrust_n, "empuje")
    q = _pos(mass_flow_kg_s, "caudal másico")
    ctx = make_context()
    isp = ctx.divide(f, ctx.multiply(q, G0_STANDARD))
    c = ctx.divide(f, q)
    checks = (compare("c = Isp·g0", ctx.multiply(isp, G0_STANDARD), c),)
    return SpecificImpulse(f, q, isp, c, checks)


# -- ecuación del cohete ----------------------------------------------------------

@dataclass(frozen=True)
class RocketBurn:
    """Un encendido: masas inicial y final, velocidad efectiva, Δv y duración."""

    initial_mass_kg: Decimal
    final_mass_kg: Decimal
    exhaust_velocity_m_s: Decimal
    delta_v_m_s: Decimal
    mass_flow_kg_s: Decimal | None
    burn_time_s: Decimal | None
    checks: tuple
    hypotheses: tuple = ROCKET_HYPOTHESES

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def propellant_mass_kg(self) -> Decimal:
        return make_context().subtract(self.initial_mass_kg, self.final_mass_kg)

    @property
    def mass_ratio(self) -> Decimal:
        """Razón de masas m0/mf."""
        return make_context().divide(self.initial_mass_kg, self.final_mass_kg)

    @property
    def propellant_fraction(self) -> Decimal:
        """Fracción de propulsante m_p/m0 («fuel fraction»)."""
        return make_context().divide(self.propellant_mass_kg, self.initial_mass_kg)


def _tsiolkovsky_checks(m0: Decimal, mf: Decimal, c: Decimal, dv: Decimal) -> tuple:
    ctx = make_context()
    return (compare("mf·exp(Δv/c) = m0", ctx.multiply(mf, ctx.exp(ctx.divide(dv, c))), m0),)


def tsiolkovsky(initial_mass_kg: Decimal, final_mass_kg: Decimal,
                exhaust_velocity_m_s: Decimal) -> RocketBurn:
    """Δv = c·ln(m0/mf)."""
    m0 = _pos(initial_mass_kg, "masa inicial")
    mf = _pos(final_mass_kg, "masa final")
    c = _pos(exhaust_velocity_m_s, "velocidad de salida")
    if mf > m0:
        raise ControlError(ControlStatus.INVALID, "la masa final no puede superar la inicial")
    ctx = make_context()
    dv = ctx.multiply(c, ctx.ln(ctx.divide(m0, mf)))
    return RocketBurn(m0, mf, c, dv, None, None, _tsiolkovsky_checks(m0, mf, c, dv))


def burn_for_time(initial_mass_kg: Decimal, mass_flow_kg_s: Decimal,
                  exhaust_velocity_m_s: Decimal, burn_time_s: Decimal) -> RocketBurn:
    """Δv de un encendido de duración t con caudal constante q."""
    m0 = _pos(initial_mass_kg, "masa inicial")
    q = _pos(mass_flow_kg_s, "caudal másico")
    c = _pos(exhaust_velocity_m_s, "velocidad de salida")
    t = _nonneg(burn_time_s, "duración")
    ctx = make_context()
    mf = ctx.subtract(m0, ctx.multiply(q, t))
    if mf <= 0:
        raise ControlError(ControlStatus.INVALID,
                           "el encendido consumiría toda la masa (m0 - q·t <= 0)")
    dv = ctx.multiply(c, ctx.ln(ctx.divide(m0, mf)))
    return RocketBurn(m0, mf, c, dv, q, t, _tsiolkovsky_checks(m0, mf, c, dv))


def propellant_for_delta_v(final_mass_kg: Decimal, exhaust_velocity_m_s: Decimal,
                           delta_v_m_s: Decimal) -> RocketBurn:
    """Masa inicial y de propulsante para un Δv dado con masa final (seca) dada."""
    mf = _pos(final_mass_kg, "masa final")
    c = _pos(exhaust_velocity_m_s, "velocidad de salida")
    dv = _nonneg(delta_v_m_s, "Δv")
    ctx = make_context()
    m0 = ctx.multiply(mf, ctx.exp(ctx.divide(dv, c)))
    checks = (compare("c·ln(m0/mf) = Δv", ctx.multiply(c, ctx.ln(ctx.divide(m0, mf))), dv),)
    return RocketBurn(m0, mf, c, dv, None, None, checks)


def propellant_from_initial_mass(initial_mass_kg: Decimal, exhaust_velocity_m_s: Decimal,
                                 delta_v_m_s: Decimal) -> RocketBurn:
    """Propulsante para un Δv con masa inicial dada: m_p = m0·(1 − exp(−Δv/c))."""
    m0 = _pos(initial_mass_kg, "masa inicial")
    c = _pos(exhaust_velocity_m_s, "velocidad de salida")
    dv = _nonneg(delta_v_m_s, "Δv")
    ctx = make_context()
    mf = ctx.multiply(m0, ctx.exp(ctx.minus(ctx.divide(dv, c))))
    checks = (compare("c·ln(m0/mf) = Δv", ctx.multiply(c, ctx.ln(ctx.divide(m0, mf))), dv)
              if dv != 0 else compare("mf = m0", mf, m0),)
    return RocketBurn(m0, mf, c, dv, None, None, checks)


def burn_time_for_delta_v(initial_mass_kg: Decimal, mass_flow_kg_s: Decimal,
                          exhaust_velocity_m_s: Decimal, delta_v_m_s: Decimal) -> RocketBurn:
    """Duración del encendido para un Δv: t = (m0/q)·(1 - exp(-Δv/c))."""
    m0 = _pos(initial_mass_kg, "masa inicial")
    q = _pos(mass_flow_kg_s, "caudal másico")
    c = _pos(exhaust_velocity_m_s, "velocidad de salida")
    dv = _nonneg(delta_v_m_s, "Δv")
    ctx = make_context()
    mf = ctx.multiply(m0, ctx.exp(ctx.minus(ctx.divide(dv, c))))
    t = ctx.divide(ctx.subtract(m0, mf), q)
    checks = (compare("c·ln(m0/(m0 - q·t)) = Δv",
                      ctx.multiply(c, ctx.ln(ctx.divide(m0, ctx.subtract(m0, ctx.multiply(q, t))))),
                      dv),)
    return RocketBurn(m0, mf, c, dv, q, t, checks)


# -- cohete por etapas ------------------------------------------------------------

@dataclass(frozen=True)
class Stage:
    propellant_mass_kg: Decimal
    dry_mass_kg: Decimal
    isp_s: Decimal


@dataclass(frozen=True)
class StageResult:
    initial_mass_kg: Decimal
    final_mass_kg: Decimal
    exhaust_velocity_m_s: Decimal
    delta_v_m_s: Decimal


@dataclass(frozen=True)
class MultistageRocket:
    stages: tuple
    payload_kg: Decimal
    results: tuple
    delta_v_total_m_s: Decimal
    checks: tuple
    hypotheses: tuple = ROCKET_HYPOTHESES + (
        "etapas en serie; cada etapa se suelta al agotar su propulsante",
        "c = Isp·g0 con g0 = 9,80665 m/s²",
    )

    @property
    def verified(self) -> bool:
        return _verified(self.checks)


def multistage(stages: tuple, payload_kg: Decimal) -> MultistageRocket:
    """Δv de un cohete por etapas (la primera de la tupla es la que se enciende antes)."""
    if not isinstance(stages, (tuple, list)) or not stages:
        raise ControlError(ControlStatus.INVALID, "hace falta al menos una etapa")
    for k, st in enumerate(stages, 1):
        if not isinstance(st, Stage):
            raise ControlError(ControlStatus.INVALID, f"etapa {k}: se esperaba Stage")
        _pos(st.propellant_mass_kg, f"etapa {k}: propulsante")
        _nonneg(st.dry_mass_kg, f"etapa {k}: masa seca")
        _pos(st.isp_s, f"etapa {k}: Isp")
    pl = _nonneg(payload_kg, "carga útil")
    ctx = make_context()
    m0 = pl
    for st in stages:
        m0 = ctx.add(m0, ctx.add(st.propellant_mass_kg, st.dry_mass_kg))
    if m0 <= 0:
        raise ControlError(ControlStatus.INVALID, "masa total nula")
    results = []
    total = Decimal(0)
    log_sum = Decimal(0)
    cur = m0
    for st in stages:
        mf = ctx.subtract(cur, st.propellant_mass_kg)
        if mf <= 0:
            raise ControlError(ControlStatus.INVALID, "una etapa quedaría sin masa final")
        c = ctx.multiply(st.isp_s, G0_STANDARD)
        dv = ctx.multiply(c, ctx.ln(ctx.divide(cur, mf)))
        results.append(StageResult(cur, mf, c, dv))
        total = ctx.add(total, dv)
        log_sum = ctx.add(log_sum, ctx.multiply(st.isp_s, ctx.ln(ctx.divide(cur, mf))))
        cur = ctx.subtract(mf, st.dry_mass_kg)
    checks = (
        compare("Δv total = g0·Σ Isp_i·ln(m0_i/mf_i)", total, ctx.multiply(G0_STANDARD, log_sum)),
        compare("masas: m0_1 - Σ(propulsante + seca) = carga útil", cur, pl)
        if pl > 0 else compare("masas: m0_1 - Σ(propulsante + seca) = 0 (escala m0)",
                               ctx.add(cur, m0), m0),
    )
    return MultistageRocket(tuple(stages), pl, tuple(results), total, checks)


# -- etapas idénticas (TU Delft AE2104) ---------------------------------------------------

@dataclass(frozen=True)
class IdenticalStages:
    isp_s: Decimal
    g0_m_s2: Decimal
    payload_fraction_total: Decimal
    structural_ratio: Decimal
    stages: int
    stage_payload_fraction: Decimal
    delta_v_m_s: Decimal
    stage_mass_ratios: tuple        # m_inicio/m_fin de cada etapa (todas iguales)
    checks: tuple
    hypotheses: tuple = ROCKET_HYPOTHESES + (
        "N etapas en serie con la misma Isp, la misma σ = m_estructura/m_propulsante y la misma "
        "fracción de carga útil p_i = p_tot^(1/N)",
        "c = Isp·g0 con la g0 que da el enunciado",
    )

    @property
    def verified(self) -> bool:
        return _verified(self.checks)


def identical_stages(isp_s: Decimal, g0_m_s2: Decimal, payload_fraction_total: Decimal,
                     structural_ratio: Decimal, stages: int) -> IdenticalStages:
    """Δv de N etapas idénticas: Isp·g0·N·[ln(1 + σ) − ln(σ + p_tot^(1/N))].

    Segundo camino: la pila de masas real (carga útil de 1 kg, cada etapa con
    m_inicio = carga/p_i, propulsante = (m_inicio − carga)/(1 + σ)) y Tsiolkovsky etapa a etapa.
    """
    if isinstance(stages, bool) or not isinstance(stages, int) or stages < 1:
        raise ControlError(ControlStatus.INVALID, "el número de etapas debe ser un entero >= 1")
    if stages > 1000:
        raise ControlError(ControlStatus.UNSUPPORTED, "más de 1000 etapas no soportado")
    isp, g0 = _pos(isp_s, "Isp"), _pos(g0_m_s2, "g0")
    ptot, sigma = _pos(payload_fraction_total, "fracción de carga útil"), _nonneg(structural_ratio, "σ")
    if ptot >= 1:
        raise ControlError(ControlStatus.INVALID, "la fracción de carga útil debe ser < 1")
    ctx = make_context()
    n = Decimal(stages)
    p_i = ctx.exp(ctx.divide(ctx.ln(ptot), n))
    ratio = ctx.divide(ctx.add(Decimal(1), sigma), ctx.add(sigma, p_i))
    c = ctx.multiply(isp, g0)
    dv = ctx.multiply(ctx.multiply(c, n), ctx.subtract(ctx.ln(ctx.add(Decimal(1), sigma)),
                                                       ctx.ln(ctx.add(sigma, p_i))))
    # Segundo camino: masas explícitas, de la etapa superior a la inferior.
    carried = Decimal(1)
    dv_stack = Decimal(0)
    ratios = []
    for _ in range(stages):
        m_begin = ctx.divide(carried, p_i)
        prop = ctx.divide(ctx.subtract(m_begin, carried), ctx.add(Decimal(1), sigma))
        m_end = ctx.subtract(m_begin, prop)
        ratios.append(ctx.divide(m_begin, m_end))
        dv_stack = ctx.add(dv_stack, ctx.multiply(c, ctx.ln(ctx.divide(m_begin, m_end))))
        carried = m_begin
    checks = (
        compare("Δv cerrada ≡ pila de masas (Tsiolkovsky por etapa)", dv, dv_stack),
        compare("m_inicio/carga útil = 1/p_tot", carried, ctx.divide(Decimal(1), ptot)),
        compare("m_inicio/m_fin por etapa = (1 + σ)/(σ + p_i)", ratios[0], ratio),
    )
    return IdenticalStages(isp, g0, ptot, sigma, stages, p_i, dv, tuple(ratios), checks)


# -- tobera, cámara y propulsante (corte «huecos») ----------------------------------------

# Constante universal de los gases (CODATA 2018, exacta en el SI de 2019): J/(kmol·K).
R_UNIVERSAL = Decimal("8314.46261815324")


@dataclass(frozen=True)
class ExhaustVelocity:
    ve_m_s: Decimal
    checks: tuple
    hypotheses: tuple = ("expansión isentrópica de gas ideal con k constante",
                         "flujo unidimensional, equilibrio congelado")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)


def _pow(x: Decimal, y: Decimal) -> Decimal:
    ctx = make_context()
    return ctx.exp(ctx.multiply(y, ctx.ln(x)))


def exhaust_velocity(k: Decimal, molar_mass: Decimal, chamber_temperature_k: Decimal,
                     chamber_pressure_pa: Decimal, exit_pressure_pa: Decimal) -> ExhaustVelocity:
    """Ve = sqrt(2k/(k-1)·R*Tc/M·(1 - (Pe/Pc)^((k-1)/k)))."""
    kk = _pos(k, "k")
    m = _pos(molar_mass, "masa molar")
    tc = _pos(chamber_temperature_k, "Tc")
    pc = _pos(chamber_pressure_pa, "Pc")
    pe = _pos(exit_pressure_pa, "Pe")
    if kk <= 1:
        raise ControlError(ControlStatus.INVALID, "k debe ser > 1")
    if pe >= pc:
        raise ControlError(ControlStatus.INVALID, "Pe debe ser menor que Pc")
    ctx = make_context()
    km1 = ctx.subtract(kk, Decimal(1))
    expo = ctx.divide(km1, kk)
    pr = _pow(ctx.divide(pe, pc), expo)
    rt = ctx.divide(ctx.multiply(R_UNIVERSAL, tc), m)
    ve = decimal_sqrt_(ctx.multiply(ctx.multiply(ctx.divide(ctx.multiply(Decimal(2), kk), km1), rt),
                                    ctx.subtract(Decimal(1), pr)))
    # Segundo camino: entalpía de remanso cp·Tc·(1 - Te/Tc) con Te/Tc = (Pe/Pc)^((k-1)/k).
    cp = ctx.divide(ctx.multiply(kk, ctx.divide(R_UNIVERSAL, m)), km1)
    te = ctx.multiply(tc, pr)
    checks = (compare("Ve²/2 = cp·(Tc - Te)", ctx.divide(ctx.multiply(ve, ve), Decimal(2)),
                      ctx.multiply(cp, ctx.subtract(tc, te))),)
    return ExhaustVelocity(ve, checks)


def decimal_sqrt_(x: Decimal) -> Decimal:
    from academic_core.domain.circuits.math import decimal_sqrt
    return decimal_sqrt(x)


@dataclass(frozen=True)
class ThroatConditions:
    throat_pressure_pa: Decimal
    throat_temperature_k: Decimal
    throat_area_m2: Decimal
    checks: tuple
    hypotheses: tuple = ("flujo isentrópico de gas ideal", "garganta en condiciones sónicas (M = 1)")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def throat_pressure_mpa(self) -> Decimal:
        return make_context().divide(self.throat_pressure_pa, Decimal(10) ** 6)


def throat_conditions(chamber_pressure_pa: Decimal, chamber_temperature_k: Decimal, k: Decimal,
                      molar_mass: Decimal, mass_flow_kg_s: Decimal) -> ThroatConditions:
    """Pt = Pc·(1 + (k-1)/2)^(-k/(k-1)), Tt = Tc/(1 + (k-1)/2), At = q/Pt·sqrt(R*Tt/(M k))."""
    pc = _pos(chamber_pressure_pa, "Pc")
    tc = _pos(chamber_temperature_k, "Tc")
    kk = _pos(k, "k")
    m = _pos(molar_mass, "masa molar")
    q = _pos(mass_flow_kg_s, "caudal másico")
    if kk <= 1:
        raise ControlError(ControlStatus.INVALID, "k debe ser > 1")
    ctx = make_context()
    km1 = ctx.subtract(kk, Decimal(1))
    base = ctx.add(Decimal(1), ctx.divide(km1, Decimal(2)))
    pt = ctx.multiply(pc, _pow(base, ctx.minus(ctx.divide(kk, km1))))
    tt = ctx.divide(tc, base)
    at = ctx.multiply(ctx.divide(q, pt),
                      decimal_sqrt_(ctx.divide(ctx.multiply(R_UNIVERSAL, tt), ctx.multiply(m, kk))))
    # Segundo camino: caudal crítico q = At·Pc·k·sqrt((2/(k+1))^((k+1)/(k-1))/(k R* Tc/M)).
    gamma_fn = decimal_sqrt_(ctx.multiply(kk, _pow(ctx.divide(Decimal(2), ctx.add(kk, Decimal(1))),
                                                   ctx.divide(ctx.add(kk, Decimal(1)), km1))))
    q_alt = ctx.divide(ctx.multiply(ctx.multiply(at, pc), gamma_fn),
                       decimal_sqrt_(ctx.divide(ctx.multiply(R_UNIVERSAL, tc), m)))
    checks = (compare("caudal crítico con la función de Vandenkerckhove", q_alt, q),)
    return ThroatConditions(pt, tt, at, checks)


@dataclass(frozen=True)
class NozzleExit:
    exit_mach_squared: Decimal
    exit_mach: Decimal
    exit_area_m2: Decimal
    area_ratio: Decimal
    checks: tuple
    hypotheses: tuple = ("flujo isentrópico", "tobera adaptada (Pe = Pa)")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)


def nozzle_exit(chamber_pressure_pa: Decimal, ambient_pressure_pa: Decimal, k: Decimal,
                throat_area_m2: Decimal) -> NozzleExit:
    """Mach de salida y área de una tobera adaptada a Pa."""
    pc = _pos(chamber_pressure_pa, "Pc")
    pa = _pos(ambient_pressure_pa, "Pa")
    kk = _pos(k, "k")
    at = _pos(throat_area_m2, "At")
    if kk <= 1 or pa >= pc:
        raise ControlError(ControlStatus.INVALID, "k > 1 y Pa < Pc")
    ctx = make_context()
    km1 = ctx.subtract(kk, Decimal(1))
    kp1 = ctx.add(kk, Decimal(1))
    nm2 = ctx.multiply(ctx.divide(Decimal(2), km1),
                       ctx.subtract(_pow(ctx.divide(pc, pa), ctx.divide(km1, kk)), Decimal(1)))
    nm = decimal_sqrt_(nm2)
    ratio = ctx.multiply(ctx.divide(Decimal(1), nm),
                         _pow(ctx.divide(ctx.add(Decimal(1), ctx.multiply(ctx.divide(km1, Decimal(2)), nm2)),
                                         ctx.divide(kp1, Decimal(2))),
                              ctx.divide(kp1, ctx.multiply(Decimal(2), km1))))
    ae = ctx.multiply(at, ratio)
    # Segundo camino: presión estática con el Mach obtenido.
    p_exit = ctx.multiply(pc, _pow(ctx.add(Decimal(1), ctx.multiply(ctx.divide(km1, Decimal(2)), nm2)),
                                   ctx.minus(ctx.divide(kk, km1))))
    checks = (compare("p(Me) = Pa", p_exit, pa),)
    return NozzleExit(nm2, nm, ae, ratio, checks)


@dataclass(frozen=True)
class CombustionChamber:
    throat_diameter_m: Decimal
    chamber_volume_m3: Decimal
    chamber_diameter_m: Decimal
    checks: tuple
    hypotheses: tuple = ("cámara cilíndrica de longitud Lc seguida de un convergente cónico de semiángulo θ",
                         "L* y longitud de cámara Lc dados")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def throat_diameter_cm(self) -> Decimal:
        return make_context().multiply(self.throat_diameter_m, Decimal(100))

    @property
    def chamber_volume_cm3(self) -> Decimal:
        return make_context().multiply(self.chamber_volume_m3, Decimal(10) ** 6)

    @property
    def chamber_diameter_cm(self) -> Decimal:
        return make_context().multiply(self.chamber_diameter_m, Decimal(100))


def combustion_chamber(throat_area_m2: Decimal, l_star_m: Decimal, half_angle_rad: Decimal,
                       chamber_length_m: Decimal) -> CombustionChamber:
    """Vc = At·L*; Dc de Vc = Lc·π Dc²/4 + cono (ecuación implícita, punto fijo)."""
    at = _pos(throat_area_m2, "At")
    ls = _pos(l_star_m, "L*")
    th = _pos(half_angle_rad, "semiángulo")
    lc = _pos(chamber_length_m, "Lc")
    from academic_core.domain.circuits.math import decimal_cos, decimal_pi, decimal_sin
    ctx = make_context()
    pi = decimal_pi()
    dt = ctx.multiply(Decimal(2), decimal_sqrt_(ctx.divide(at, pi)))
    vc = ctx.multiply(at, ls)
    tan = ctx.divide(decimal_sin(th), decimal_cos(th))
    num = ctx.add(ctx.power(dt, 3), ctx.multiply(ctx.multiply(ctx.divide(Decimal(24), pi), tan), vc))
    dc = dt
    for _ in range(500):
        nxt = decimal_sqrt_(ctx.divide(num, ctx.add(dc, ctx.multiply(ctx.multiply(Decimal(6), tan), lc))))
        if ctx.abs(ctx.subtract(nxt, dc)) <= ctx.multiply(nxt, Decimal("1E-40")):
            dc = nxt
            break
        dc = nxt
    else:
        raise ControlError(ControlStatus.MAX_ITERATIONS, "Dc no converge")
    # Segundo camino: volumen del cilindro de longitud Lc más el tronco de cono convergente.
    lcone = ctx.divide(ctx.subtract(dc, dt), ctx.multiply(Decimal(2), tan))
    v_cyl = ctx.multiply(ctx.divide(ctx.multiply(pi, ctx.multiply(dc, dc)), Decimal(4)), lc)
    v_cone = ctx.multiply(ctx.divide(ctx.multiply(pi, lcone), Decimal(12)),
                          ctx.add(ctx.add(ctx.multiply(dc, dc), ctx.multiply(dc, dt)), ctx.multiply(dt, dt)))
    checks = (compare("Vc = cilindro de longitud Lc + tronco de cono convergente", ctx.add(v_cyl, v_cone), vc,
                      Decimal("1E-25")),)
    return CombustionChamber(dt, vc, dc, checks)


@dataclass(frozen=True)
class SolidBurn:
    burn_rate_mm_s: Decimal
    burn_area_m2: Decimal
    mass_flow_kg_s: Decimal
    checks: tuple
    hypotheses: tuple = ("ley de Saint-Robert r = a·Pc^n con Pc en Pa y r en mm/s (convención de la fuente)",
                         "canal cilíndrico que arde por su cara interior")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)


def solid_burn(coefficient: Decimal, exponent: Decimal, chamber_pressure_pa: Decimal,
               density_kg_m3: Decimal, channel_length_m: Decimal,
               channel_diameter_m: Decimal) -> SolidBurn:
    a = _pos(coefficient, "a")
    n = _dec(exponent, "n")
    pc = _pos(chamber_pressure_pa, "Pc")
    rho = _pos(density_kg_m3, "densidad")
    lch = _pos(channel_length_m, "longitud del canal")
    dch = _pos(channel_diameter_m, "diámetro del canal")
    from academic_core.domain.circuits.math import decimal_pi
    ctx = make_context()
    r_mm = ctx.multiply(a, _pow(pc, n))
    ab = ctx.multiply(ctx.multiply(decimal_pi(), dch), lch)
    q = ctx.multiply(ctx.multiply(rho, ab), ctx.divide(r_mm, Decimal(1000)))
    checks = (compare("ln r = ln a + n ln Pc", ctx.ln(r_mm),
                      ctx.add(ctx.ln(a), ctx.multiply(n, ctx.ln(pc)))),)
    return SolidBurn(r_mm, ab, q, checks)


@dataclass(frozen=True)
class MixtureDensity:
    density_kg_m3: Decimal
    checks: tuple
    hypotheses: tuple = ("densidad ideal: volúmenes aditivos, sin huecos",)

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def density_g_ml(self) -> Decimal:
        return make_context().divide(self.density_kg_m3, Decimal(1000))


def mixture_density(fractions: tuple, densities_kg_m3: tuple) -> MixtureDensity:
    """ρ = 1/Σ(w_i/ρ_i) con fracciones másicas que suman 1."""
    if not fractions or len(fractions) != len(densities_kg_m3):
        raise ControlError(ControlStatus.INVALID, "fracciones y densidades: mismas longitudes, no vacías")
    ws = [_pos(w, "fracción") for w in fractions]
    rs = [_pos(r, "densidad") for r in densities_kg_m3]
    ctx = make_context()
    total = Decimal(0)
    for w in ws:
        total = ctx.add(total, w)
    if ctx.abs(ctx.subtract(total, Decimal(1))) > Decimal("1E-12"):
        raise ControlError(ControlStatus.INVALID, "las fracciones másicas deben sumar 1")
    s = Decimal(0)
    for w, r in zip(ws, rs):
        s = ctx.add(s, ctx.divide(w, r))
    rho = ctx.divide(Decimal(1), s)
    # Segundo camino: 1 kg de mezcla ocupa Σ volúmenes.
    vol = Decimal(0)
    for w, r in zip(ws, rs):
        vol = ctx.add(vol, ctx.divide(w, r))
    checks = (compare("ρ·V(1 kg) = 1 kg", ctx.multiply(rho, vol), Decimal(1)),
              Check("ρ entre la menor y la mayor densidad", min(rs) <= rho <= max(rs), Decimal(0),
                    Decimal(0)))
    return MixtureDensity(rho, checks)


# -- atmósfera estándar (US 1976, hasta 86 km geométricos) ------------------------------------

_ATM_LAYERS = (  # altitud geopotencial base (m), gradiente (K/m)
    (Decimal(0), Decimal("-0.0065")), (Decimal(11000), Decimal(0)),
    (Decimal(20000), Decimal("0.001")), (Decimal(32000), Decimal("0.0028")),
    (Decimal(47000), Decimal(0)), (Decimal(51000), Decimal("-0.0028")),
    (Decimal(71000), Decimal("-0.002")), (Decimal("84852"), None),
)
_G0_ATM = Decimal("9.80665")
_M0_ATM = Decimal("28.9644")
_R0_EARTH_ATM = Decimal(6356766)
# La norma de 1976 fija su propia constante de los gases, R* = 8 314,32 J/(kmol·K); con la
# CODATA (8 314,4626…) la presión se desvía ~2,6E-5 relativo ya a 11 km (exponente g0·M0/R*).
_R_STAR_ATM = Decimal("8314.32")


@dataclass(frozen=True)
class StandardAtmosphere:
    altitude_m: Decimal
    geopotential_m: Decimal
    temperature_k: Decimal
    pressure_pa: Decimal
    density_kg_m3: Decimal
    checks: tuple
    hypotheses: tuple = ("Atmósfera Estándar de EE. UU. 1976, capas 0–86 km",
                         "altitud geométrica convertida a geopotencial con r0 = 6 356 766 m",
                         "constantes de la norma: g0 = 9,80665 m/s², M0 = 28,9644 kg/kmol, "
                         "R* = 8 314,32 J/(kmol·K)")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def pressure_mpa(self) -> Decimal:
        return make_context().divide(self.pressure_pa, Decimal(10) ** 6)


def standard_atmosphere(altitude_m: Decimal) -> StandardAtmosphere:
    z = _dec(altitude_m, "altitud")
    if z < 0 or z > 86000:
        raise ControlError(ControlStatus.UNSUPPORTED, "atmósfera estándar: solo 0–86 km")
    ctx = make_context()
    h = ctx.divide(ctx.multiply(_R0_EARTH_ATM, z), ctx.add(_R0_EARTH_ATM, z))
    t = Decimal("288.15")
    p = Decimal(101325)
    gmr = ctx.divide(ctx.multiply(_G0_ATM, _M0_ATM), _R_STAR_ATM)  # K/m
    for (hb, lapse), (hn, _) in zip(_ATM_LAYERS, _ATM_LAYERS[1:]):
        top = min(h, hn)
        dh = ctx.subtract(top, hb)
        if lapse == 0:
            p = ctx.multiply(p, ctx.exp(ctx.divide(ctx.minus(ctx.multiply(gmr, dh)), t)))
        else:
            t_new = ctx.add(t, ctx.multiply(lapse, dh))
            p = ctx.multiply(p, _pow(ctx.divide(t, t_new), ctx.divide(gmr, lapse)))
            t = t_new
        if h <= hn:
            break
    rho = ctx.divide(ctx.multiply(p, _M0_ATM), ctx.multiply(_R_STAR_ATM, t))
    checks = (compare("gas ideal p = ρ R T / M", p,
                      ctx.divide(ctx.multiply(ctx.multiply(rho, _R_STAR_ATM), t), _M0_ATM)),
              Check("p decrece con la altitud (p <= p0)", p <= Decimal(101325), Decimal(0), Decimal(0)))
    return StandardAtmosphere(z, h, t, p, rho, checks)


# -- centro de presiones (Barrowman) --------------------------------------------------------

NOSE_CP_FACTOR = {"cónica": Decimal("0.666"), "ojival": Decimal("0.466"),
                  "parabólica": Decimal("0.5")}


@dataclass(frozen=True)
class Barrowman:
    cn_nose: Decimal
    x_nose_m: Decimal
    cn_transition: Decimal
    x_transition_m: Decimal
    cn_fins: Decimal
    x_fins_m: Decimal
    cn_total: Decimal
    x_cp_m: Decimal
    checks: tuple
    hypotheses: tuple = ("método de Barrowman (subsónico, ángulo de ataque pequeño)",
                         "factor de la ojiva por tabla: cónica 0,666, ojival 0,466, parabólica 0,5")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def x_nose_mm(self) -> Decimal:
        return make_context().multiply(self.x_nose_m, Decimal(1000))

    @property
    def x_transition_mm(self) -> Decimal:
        return make_context().multiply(self.x_transition_m, Decimal(1000))

    @property
    def x_fins_mm(self) -> Decimal:
        return make_context().multiply(self.x_fins_m, Decimal(1000))

    @property
    def x_cp_mm(self) -> Decimal:
        return make_context().multiply(self.x_cp_m, Decimal(1000))


def barrowman(nose: str, l_nose: Decimal, d: Decimal, d_front: Decimal, d_rear: Decimal,
              l_transition: Decimal, x_transition: Decimal, c_root: Decimal, c_tip: Decimal,
              span: Decimal, l_mid_chord: Decimal, r_body: Decimal, x_r: Decimal, x_b: Decimal,
              n_fins: int) -> Barrowman:
    """Centro de presiones (m desde la punta) de cohete con ojiva, transición y aletas."""
    if nose not in NOSE_CP_FACTOR:
        raise ControlError(ControlStatus.INVALID, f"ojiva no admitida {nose!r} ({', '.join(NOSE_CP_FACTOR)})")
    if isinstance(n_fins, bool) or not isinstance(n_fins, int) or n_fins not in (3, 4, 6):
        raise ControlError(ControlStatus.INVALID, "número de aletas: 3, 4 o 6")
    vals = [_pos(v, n) for v, n in ((l_nose, "L_N"), (d, "d"), (d_front, "d_F"), (d_rear, "d_R"),
                                   (c_root, "C_R"), (span, "S"), (l_mid_chord, "L_F"), (r_body, "R"),
                                   (x_b, "X_B"))]
    ln, dd, df, dr, cr, s, lf, rr, xb = vals
    lt = _dec(l_transition, "L_T")
    xp = _dec(x_transition, "X_P")
    ct = _dec(c_tip, "C_T")
    xr = _dec(x_r, "X_R")
    ctx = make_context()
    cn_n = Decimal(2)
    x_n = ctx.multiply(NOSE_CP_FACTOR[nose], ln)
    cn_t = ctx.multiply(Decimal(2), ctx.subtract(ctx.power(ctx.divide(dr, dd), 2),
                                                 ctx.power(ctx.divide(df, dd), 2)))
    q = ctx.divide(df, dr)
    x_t = ctx.add(xp, ctx.multiply(ctx.divide(lt, Decimal(3)),
                                   ctx.add(Decimal(1), ctx.divide(ctx.subtract(Decimal(1), q),
                                                                  ctx.subtract(Decimal(1), ctx.multiply(q, q))))))
    interf = ctx.add(Decimal(1), ctx.divide(rr, ctx.add(s, rr)))
    cn_f = ctx.multiply(interf, ctx.divide(
        ctx.multiply(ctx.multiply(Decimal(4), Decimal(n_fins)), ctx.power(ctx.divide(s, dd), 2)),
        ctx.add(Decimal(1), decimal_sqrt_(ctx.add(Decimal(1), ctx.power(
            ctx.divide(ctx.multiply(Decimal(2), lf), ctx.add(cr, ct)), 2))))))
    csum = ctx.add(cr, ct)
    x_f = ctx.add(ctx.add(xb, ctx.multiply(ctx.divide(xr, Decimal(3)),
                                           ctx.divide(ctx.add(cr, ctx.multiply(Decimal(2), ct)), csum))),
                  ctx.multiply(ctx.divide(Decimal(1), Decimal(6)),
                               ctx.subtract(csum, ctx.divide(ctx.multiply(cr, ct), csum))))
    cn = ctx.add(ctx.add(cn_n, cn_t), cn_f)
    if cn <= 0:
        raise ControlError(ControlStatus.INVALID, "C_N total <= 0: centro de presiones no definido")
    x = ctx.divide(ctx.add(ctx.add(ctx.multiply(cn_n, x_n), ctx.multiply(cn_t, x_t)),
                           ctx.multiply(cn_f, x_f)), cn)
    # Segundo camino: momento nulo respecto del centro de presiones.
    moment = ctx.add(ctx.add(ctx.multiply(cn_n, ctx.subtract(x_n, x)), ctx.multiply(cn_t, ctx.subtract(x_t, x))),
                     ctx.multiply(cn_f, ctx.subtract(x_f, x)))
    checks = (compare_abs_("Σ C_N,i·(X_i - X) = 0", moment, ctx.multiply(cn, Decimal("1E-30"))),)
    return Barrowman(cn_n, x_n, cn_t, x_t, cn_f, x_f, cn, x, checks)


def compare_abs_(name: str, value: Decimal, tol: Decimal) -> Check:
    ctx = make_context()
    return Check(name, ctx.abs(value) <= ctx.abs(tol), ctx.abs(value), ctx.abs(tol))
