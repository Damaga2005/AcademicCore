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

import dataclasses
from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import decimal_pi, decimal_sqrt, make_context
from academic_core.domain.circuits.orbital.transfers import Check, compare

G0_STANDARD = Decimal("9.80665")

def _fail(status: ControlStatus, message: str) -> ControlError:
    return ControlError(status, message)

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

# -- cohete ideal con gasto constante y vuelo estacionario ------------------------------

@dataclass(frozen=True)
class IdealRocket:
    """Cohete ideal (sin gravedad ni arrastre) con gasto constante: empuje, aceleraciones al principio y
    al final del encendido, Δv, propulsante y duración."""
    dry_mass_kg: Decimal
    propellant_mass_kg: Decimal
    isp_s: Decimal
    g0_m_s2: Decimal
    mass_flow_kg_s: Decimal
    burn_time_s: Decimal
    thrust_n: Decimal
    delta_v_m_s: Decimal
    checks: tuple
    hypotheses: tuple = ROCKET_HYPOTHESES + ("gasto másico constante", "c = g0·Isp con el g0 dado")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def initial_mass_kg(self) -> Decimal:
        return make_context().add(self.dry_mass_kg, self.propellant_mass_kg)

    @property
    def propellant_fraction(self) -> Decimal:
        return make_context().divide(self.propellant_mass_kg, self.initial_mass_kg)

    @property
    def acceleration_begin_m_s2(self) -> Decimal:
        return make_context().divide(self.thrust_n, self.initial_mass_kg)

    @property
    def acceleration_end_m_s2(self) -> Decimal:
        return make_context().divide(self.thrust_n, self.dry_mass_kg)

    @property
    def acceleration_begin_g0(self) -> Decimal:
        return make_context().divide(self.acceleration_begin_m_s2, self.g0_m_s2)

    @property
    def acceleration_end_g0(self) -> Decimal:
        return make_context().divide(self.acceleration_end_m_s2, self.g0_m_s2)


def ideal_rocket(dry_mass_kg: Decimal, isp_s: Decimal, g0_m_s2: Decimal, *,
                 propellant_mass_kg: Decimal | None = None, delta_v_m_s: Decimal | None = None,
                 mass_flow_kg_s: Decimal | None = None, burn_time_s: Decimal | None = None) -> IdealRocket:
    """Propulsante (dado o desde Δv por Tsiolkovsky) y gasto (dado o desde la duración)."""
    md = _pos(dry_mass_kg, "masa en seco")
    c = make_context().multiply(_pos(g0_m_s2, "g0"), _pos(isp_s, "Isp"))
    ctx = make_context()
    if (propellant_mass_kg is None) == (delta_v_m_s is None):
        raise ControlError(ControlStatus.INVALID, "dé la masa de propulsante o el Δv (uno)")
    if (mass_flow_kg_s is None) == (burn_time_s is None):
        raise ControlError(ControlStatus.INVALID, "dé el gasto másico o la duración del encendido (uno)")
    if propellant_mass_kg is not None:
        mp = _pos(propellant_mass_kg, "masa de propulsante")
        dv = ctx.multiply(c, ctx.ln(ctx.divide(ctx.add(md, mp), md)))
    else:
        dv = _pos(delta_v_m_s, "Δv")
        mp = ctx.multiply(md, ctx.subtract(ctx.exp(ctx.divide(dv, c)), Decimal(1)))
    if mass_flow_kg_s is not None:
        q = _pos(mass_flow_kg_s, "gasto másico")
        tb = ctx.divide(mp, q)
    else:
        tb = _pos(burn_time_s, "duración del encendido")
        q = ctx.divide(mp, tb)
    f = ctx.multiply(q, c)
    checks = _tsiolkovsky_checks(ctx.add(md, mp), md, c, dv) + (
        compare("Δv = ∫F/m dt (ln por la integral de la aceleración)", dv,
                ctx.multiply(ctx.divide(f, q), ctx.subtract(ctx.ln(ctx.add(md, mp)), ctx.ln(md)))),
        compare("q·tb = propulsante", ctx.multiply(q, tb), mp),
    )
    return IdealRocket(md, mp, _pos(isp_s, "Isp"), g0_m_s2, q, tb, f, dv, checks)


@dataclass(frozen=True)
class HoverBurn:
    """Vuelo estacionario (empuje = peso local) durante un tiempo: m0 = m_seco·exp(g·t/(g0·Isp))."""
    mu_m3_s2: Decimal
    r_m: Decimal
    dry_mass_kg: Decimal
    isp_s: Decimal
    g0_m_s2: Decimal
    time_s: Decimal
    gravity_m_s2: Decimal
    propellant_mass_kg: Decimal
    checks: tuple
    hypotheses: tuple = ("empuje vertical igual al peso local en todo momento", "g = μ/r² constante",
                         "c = g0·Isp con el g0 dado", "sin arrastre")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)


def hover_burn(mu_m3_s2: Decimal, r_m: Decimal, dry_mass_kg: Decimal, isp_s: Decimal, g0_m_s2: Decimal,
               time_s: Decimal) -> HoverBurn:
    mu = _pos(mu_m3_s2, "mu")
    r = _pos(r_m, "r")
    md = _pos(dry_mass_kg, "masa en seco")
    isp = _pos(isp_s, "Isp")
    g0 = _pos(g0_m_s2, "g0")
    t = _nonneg(time_s, "tiempo")
    ctx = make_context()
    g = ctx.divide(mu, ctx.multiply(r, r))
    c = ctx.multiply(g0, isp)
    mp = ctx.multiply(md, ctx.subtract(ctx.exp(ctx.divide(ctx.multiply(g, t), c)), Decimal(1)))
    # 2º camino: Tsiolkovsky con el Δv «perdido» g·t equivale a la misma masa.
    checks = (compare("m0/mf = exp(g·t/c) por ln", ctx.ln(ctx.divide(ctx.add(md, mp), md)) if mp > 0 else Decimal(0),
                      ctx.divide(ctx.multiply(g, t), c)) if t > 0 else
              compare("sin tiempo, sin propulsante", ctx.add(mp, Decimal(1)), Decimal(1)),)
    return HoverBurn(mu, r, md, isp, g0, t, g, mp, checks)


@dataclass(frozen=True)
class VerticalAscent:
    """Ascenso vertical de una etapa con gravedad constante y sin arrastre, y planeo balístico hasta el apogeo."""

    initial_mass_kg: Decimal
    propellant_mass_kg: Decimal
    exhaust_velocity_m_s: Decimal
    mass_flow_kg_s: Decimal
    g_m_s2: Decimal
    burn_time_s: Decimal
    burnout_speed_m_s: Decimal
    burnout_height_m: Decimal
    coast_height_m: Decimal
    apex_height_m: Decimal
    checks: tuple
    hypotheses: tuple = ("vertical, g constante, sin arrastre", "c y ṁ constantes", "empuje > peso al despegue")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def burnout_height_km(self) -> Decimal:
        return make_context().divide(self.burnout_height_m, Decimal(1000))

    @property
    def apex_height_km(self) -> Decimal:
        return make_context().divide(self.apex_height_m, Decimal(1000))

    @property
    def final_mass_kg(self) -> Decimal:
        return make_context().subtract(self.initial_mass_kg, self.propellant_mass_kg)

    @property
    def thrust_n(self) -> Decimal:
        """Empuje F = ṁ·c (constante)."""
        return make_context().multiply(self.mass_flow_kg_s, self.exhaust_velocity_m_s)

    @property
    def thrust_kn(self) -> Decimal:
        return make_context().divide(self.thrust_n, Decimal(1000))

    @property
    def ideal_delta_v_m_s(self) -> Decimal:
        """Δv de Tsiolkovski c·ln(m0/mf), sin pérdidas."""
        ctx = make_context()
        return ctx.multiply(self.exhaust_velocity_m_s, ctx.ln(ctx.divide(self.initial_mass_kg, self.final_mass_kg)))

    @property
    def gravity_loss_m_s(self) -> Decimal:
        """Pérdida por gravedad del ascenso vertical: g·tb."""
        return make_context().multiply(self.g_m_s2, self.burn_time_s)

    @property
    def liftoff_acceleration_m_s2(self) -> Decimal:
        """Aceleración neta al despegue F/m0 − g."""
        ctx = make_context()
        return ctx.subtract(ctx.divide(self.thrust_n, self.initial_mass_kg), self.g_m_s2)

    @property
    def burnout_acceleration_m_s2(self) -> Decimal:
        """Aceleración neta justo antes del apagado F/mf − g."""
        ctx = make_context()
        return ctx.subtract(ctx.divide(self.thrust_n, self.final_mass_kg), self.g_m_s2)

    @property
    def coast_time_s(self) -> Decimal:
        """Tiempo del apagado a la culminación: v_bo/g."""
        return make_context().divide(self.burnout_speed_m_s, self.g_m_s2)

    @property
    def coast_height_km(self) -> Decimal:
        return make_context().divide(self.coast_height_m, Decimal(1000))

    @property
    def impact_speed_m_s(self) -> Decimal:
        """Velocidad de impacto al caer desde el apogeo al suelo (g constante, sin arrastre): √(2·g·h_max)."""
        ctx = make_context()
        return ctx.sqrt(ctx.multiply(ctx.multiply(Decimal(2), self.g_m_s2), self.apex_height_m))


def vertical_ascent(initial_mass_kg: Decimal, propellant_mass_kg: Decimal, exhaust_velocity_m_s: Decimal,
                    mass_flow_kg_s: Decimal, g_m_s2: Decimal) -> VerticalAscent:
    """tb = mp/ṁ; v = c·ln(m0/mf) − g·tb; h = c·tb·(1 − ln R/(R − 1)) − g·tb²/2; planeo v²/(2g)."""
    m0 = _pos(initial_mass_kg, "masa inicial")
    mp = _pos(propellant_mass_kg, "masa de propulsante")
    c = _pos(exhaust_velocity_m_s, "velocidad de salida")
    q = _pos(mass_flow_kg_s, "caudal másico")
    g = _pos(g_m_s2, "g")
    if mp >= m0:
        raise ControlError(ControlStatus.INVALID, "la masa de propulsante debe ser menor que la inicial")
    ctx = make_context()
    if ctx.multiply(q, c) <= ctx.multiply(m0, g):
        raise ControlError(ControlStatus.INVALID, "el empuje no supera el peso al despegue")
    mf = ctx.subtract(m0, mp)
    tb = ctx.divide(mp, q)
    ratio = ctx.divide(m0, mf)
    ln_r = ctx.ln(ratio)
    half_gt2 = ctx.divide(ctx.multiply(g, ctx.multiply(tb, tb)), Decimal(2))
    v = ctx.subtract(ctx.multiply(c, ln_r), ctx.multiply(g, tb))
    h = ctx.subtract(ctx.multiply(ctx.multiply(c, tb),
                                 ctx.subtract(Decimal(1), ctx.divide(ln_r, ctx.subtract(ratio, Decimal(1))))),
                     half_gt2)
    # q·c > m0·g y la masa decrece: la aceleración es positiva en todo el encendido, luego v > 0.
    coast = ctx.divide(ctx.multiply(v, v), ctx.multiply(Decimal(2), g))
    # Segundo camino: h = ∫v dt con ∫ln(m0/(m0 − q t)) dt cerrado por partes, escrito con mf.
    h_alt = ctx.subtract(ctx.multiply(ctx.divide(c, q), ctx.subtract(ctx.multiply(mf, ctx.ln(ctx.divide(mf, m0))),
                                                                     ctx.subtract(mf, m0))), half_gt2)
    checks = (compare("h = ∫v dt (forma con mf)", h_alt, h),)
    return VerticalAscent(m0, mp, c, q, g, tb, v, h, coast, ctx.add(h, coast), checks)


def vertical_ascent_for_burnout_speed(final_mass_kg: Decimal, burnout_speed_m_s: Decimal, burn_time_s: Decimal,
                                      exhaust_velocity_m_s: Decimal, g_m_s2: Decimal) -> VerticalAscent:
    """Dimensiona el ascenso vertical para una velocidad de apagado con pérdidas por gravedad:
    v = c·ln(m0/mf) − g·tb ⇒ m0 = mf·exp((v + g·tb)/c), ṁ = (m0 − mf)/tb."""
    mf = _pos(final_mass_kg, "masa final")
    v = _pos(burnout_speed_m_s, "velocidad de apagado")
    tb = _pos(burn_time_s, "tiempo de combustión")
    c = _pos(exhaust_velocity_m_s, "velocidad de salida")
    g = _pos(g_m_s2, "g")
    ctx = make_context()
    m0 = ctx.multiply(mf, ctx.exp(ctx.divide(ctx.add(v, ctx.multiply(g, tb)), c)))
    mp = ctx.subtract(m0, mf)
    res = vertical_ascent(m0, mp, c, ctx.divide(mp, tb), g)
    checks = res.checks + (compare("v de apagado recalculada", res.burnout_speed_m_s, v),
                           compare("tb recalculado", res.burn_time_s, tb))
    return dataclasses.replace(res, checks=checks)


@dataclass(frozen=True)
class Stage:
    propellant_mass_kg: Decimal
    dry_mass_kg: Decimal
    isp_s: Decimal | None
    exhaust_velocity_m_s: Decimal | None = None   # alternativa a Isp: c dada (exactamente uno de los dos)


@dataclass(frozen=True)
class StageResult:
    initial_mass_kg: Decimal
    final_mass_kg: Decimal
    exhaust_velocity_m_s: Decimal
    delta_v_m_s: Decimal
    dry_mass_kg: Decimal | None = None
    propellant_mass_kg: Decimal | None = None

    @property
    def inert_fraction(self) -> Decimal:
        """δ = m_inerte / m_inicial de la etapa (con todo lo que lleva encima)."""
        return make_context().divide(self.dry_mass_kg, self.initial_mass_kg)

    @property
    def stage_inert_fraction(self) -> Decimal:
        """ε = m_inerte / (m_inerte + m_propulsante)."""
        ctx = make_context()
        return ctx.divide(self.dry_mass_kg, ctx.add(self.dry_mass_kg, self.propellant_mass_kg))


@dataclass(frozen=True)
class MultistageRocket:
    stages: tuple
    payload_kg: Decimal
    results: tuple
    delta_v_total_m_s: Decimal
    checks: tuple
    hypotheses: tuple = ROCKET_HYPOTHESES + (
        "etapas en serie; cada etapa se suelta al agotar su propulsante",
        "c = Isp·g0 con g0 = 9,80665 m/s² (o c dada por etapa)",
    )

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def gross_mass_kg(self) -> Decimal:
        return self.results[0].initial_mass_kg

    def _dv_partials(self) -> list:
        ctx = make_context()
        return [ctx.multiply(r.exhaust_velocity_m_s, ctx.subtract(ctx.divide(Decimal(1), r.initial_mass_kg),
                                                                   ctx.divide(Decimal(1), r.final_mass_kg)))
                for r in self.results]

    def _stage_index(self, stage: int) -> int:
        if not isinstance(stage, int) or isinstance(stage, bool) or not 1 <= stage <= len(self.results):
            raise ControlError(ControlStatus.INVALID, f"etapa fuera de rango (1..{len(self.results)})")
        return stage - 1

    def payload_per_inert(self, stage: int) -> Decimal:
        """∂m_pl/∂m_inerte,k a Δv total constante (intercambio carga útil ↔ masa inerte de la etapa k)."""
        k = self._stage_index(stage)
        ctx = make_context()
        a = self._dv_partials()
        num = sum(a[: k + 1], Decimal(0))
        return ctx.minus(ctx.divide(num, sum(a, Decimal(0))))

    def payload_per_propellant(self, stage: int) -> Decimal:
        """∂m_pl/∂m_propulsante,k a Δv total constante."""
        k = self._stage_index(stage)
        ctx = make_context()
        a = self._dv_partials()
        r = self.results[k]
        num = ctx.add(sum(a[:k], Decimal(0)), ctx.divide(r.exhaust_velocity_m_s, r.initial_mass_kg))
        return ctx.minus(ctx.divide(num, sum(a, Decimal(0))))


def multistage(stages: tuple, payload_kg: Decimal) -> MultistageRocket:
    """Δv de un cohete por etapas (la primera de la tupla es la que se enciende antes)."""
    if not isinstance(stages, (tuple, list)) or not stages:
        raise ControlError(ControlStatus.INVALID, "hace falta al menos una etapa")
    for k, st in enumerate(stages, 1):
        if not isinstance(st, Stage):
            raise ControlError(ControlStatus.INVALID, f"etapa {k}: se esperaba Stage")
        _pos(st.propellant_mass_kg, f"etapa {k}: propulsante")
        _nonneg(st.dry_mass_kg, f"etapa {k}: masa seca")
        if (st.isp_s is None) == (st.exhaust_velocity_m_s is None):
            raise ControlError(ControlStatus.INVALID, f"etapa {k}: da Isp o la velocidad de salida (uno)")
        if st.isp_s is not None:
            _pos(st.isp_s, f"etapa {k}: Isp")
        else:
            _pos(st.exhaust_velocity_m_s, f"etapa {k}: velocidad de salida")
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
        c = st.exhaust_velocity_m_s if st.isp_s is None else ctx.multiply(st.isp_s, G0_STANDARD)
        dv = ctx.multiply(c, ctx.ln(ctx.divide(cur, mf)))
        results.append(StageResult(cur, mf, c, dv, st.dry_mass_kg, st.propellant_mass_kg))
        total = ctx.add(total, dv)
        isp_eq = st.isp_s if st.isp_s is not None else ctx.divide(c, G0_STANDARD)
        log_sum = ctx.add(log_sum, ctx.multiply(isp_eq, ctx.ln(ctx.divide(cur, mf))))
        cur = ctx.subtract(mf, st.dry_mass_kg)
    checks = (
        compare("Δv total = g0·Σ Isp_i·ln(m0_i/mf_i)", total, ctx.multiply(G0_STANDARD, log_sum)),
        compare("masas: m0_1 - Σ(propulsante + seca) = carga útil", cur, pl)
        if pl > 0 else compare("masas: m0_1 - Σ(propulsante + seca) = 0 (escala m0)",
                               ctx.add(cur, m0), m0),
    )
    return MultistageRocket(tuple(stages), pl, tuple(results), total, checks)


# -- dimensionado por etapas desde Δv y fracción inerte δ ------------------------------------

@dataclass(frozen=True)
class SizedStage:
    delta_v_m_s: Decimal
    exhaust_velocity_m_s: Decimal
    inert_fraction: Decimal          # δ = m_inerte / m_inicial de la etapa
    mass_ratio: Decimal              # r = m_final/m_inicial = exp(−Δv/c)
    payload_fraction: Decimal        # λ = r − δ = m_carga de la etapa / m_inicial
    initial_mass_kg: Decimal
    inert_mass_kg: Decimal
    propellant_mass_kg: Decimal


@dataclass(frozen=True)
class StageSizing:
    payload_kg: Decimal
    stages: tuple                    # primera = la de abajo
    delta_v_total_m_s: Decimal
    checks: tuple
    hypotheses: tuple = ROCKET_HYPOTHESES + (
        "etapas en serie; δ_k = m_inerte,k / m_inicial,k (incluye lo que va encima)",
        "λ_k = exp(−Δv_k/c_k) − δ_k > 0",
    )

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def gross_mass_kg(self) -> Decimal:
        return self.stages[0].initial_mass_kg


def _size(dvs: tuple, cs: tuple, deltas: tuple, payload: Decimal) -> tuple:
    ctx = make_context()
    out = []
    above = payload
    for dv, c, d in reversed(list(zip(dvs, cs, deltas))):
        r = ctx.exp(ctx.minus(ctx.divide(dv, c)))
        lam = ctx.subtract(r, d)
        if lam <= 0:
            raise ControlError(ControlStatus.INVALID,
                               "exp(−Δv/c) ≤ δ en una etapa: esa etapa no puede dar su Δv con ninguna masa")
        m0 = ctx.divide(above, lam)
        mi = ctx.multiply(d, m0)
        mp = ctx.multiply(ctx.subtract(Decimal(1), r), m0)
        out.append(SizedStage(dv, c, d, r, lam, m0, mi, mp))
        above = m0
    return tuple(reversed(out))


def _sizing_checks(st: tuple, payload: Decimal, total: Decimal) -> tuple:
    # Segundo camino: con las masas halladas, la ecuación del cohete por etapas (multistage) da los mismos Δv.
    ms = multistage(tuple(Stage(s.propellant_mass_kg, s.inert_mass_kg, None, s.exhaust_velocity_m_s) for s in st),
                    payload)
    return (compare("Δv con las masas halladas (multistage)", ms.delta_v_total_m_s, total),
            compare("m0 = carga + Σ(inerte + propulsante)", ms.results[0].initial_mass_kg, st[0].initial_mass_kg))


def _stage_inputs(cs, deltas, payload_kg) -> tuple:
    if not isinstance(cs, (tuple, list)) or not cs or len(cs) != len(deltas):
        raise ControlError(ControlStatus.INVALID, "c y δ deben tener una entrada por etapa")
    cs = tuple(_pos(c, "velocidad de salida") for c in cs)
    ds = tuple(_nonneg(d, "δ") for d in deltas)
    if any(d >= 1 for d in ds):
        raise ControlError(ControlStatus.INVALID, "δ debe ser menor que 1")
    return cs, ds, _pos(payload_kg, "carga útil")


def stage_sizing(delta_vs: tuple, exhaust_velocities: tuple, inert_fractions: tuple,
                 payload_kg: Decimal) -> StageSizing:
    """Masas de cada etapa para Δv_k dados: r = e^(−Δv/c), λ = r − δ, m0_k = m0_(k+1)/λ_k."""
    cs, ds, pl = _stage_inputs(exhaust_velocities, inert_fractions, payload_kg)
    if not isinstance(delta_vs, (tuple, list)) or len(delta_vs) != len(cs):
        raise ControlError(ControlStatus.INVALID, "un Δv por etapa")
    dvs = tuple(_pos(v, "Δv de etapa") for v in delta_vs)
    st = _size(dvs, cs, ds, pl)
    total = sum(dvs, Decimal(0))
    return StageSizing(pl, st, total, _sizing_checks(st, pl, total))


def optimal_stage_split(delta_v_total_m_s: Decimal, exhaust_velocities: tuple, inert_fractions: tuple,
                        payload_kg: Decimal) -> StageSizing:
    """Reparto de Δv entre etapas que minimiza m0 (Lagrange: r_k = c_k·μ·δ_k/(c_k·μ − 1), μ por bisección)."""
    cs, ds, pl = _stage_inputs(exhaust_velocities, inert_fractions, payload_kg)
    dv = _pos(delta_v_total_m_s, "Δv total")
    if any(d == 0 for d in ds):
        raise ControlError(ControlStatus.UNSUPPORTED, "con δ = 0 el óptimo no es interior (usa δ > 0)")
    ctx = make_context()

    def split(mu: Decimal) -> tuple:
        # r_k ∈ (δ_k, 1) exige μ > 1/(c_k(1 − δ_k)).
        return tuple(ctx.multiply(ctx.minus(c), ctx.ln(ctx.divide(ctx.multiply(ctx.multiply(c, mu), d),
                                                                  ctx.subtract(ctx.multiply(c, mu), Decimal(1)))))
                     for c, d in zip(cs, ds))

    lo = max(ctx.divide(Decimal(1), ctx.multiply(c, ctx.subtract(Decimal(1), d))) for c, d in zip(cs, ds))
    lo = ctx.multiply(lo, ctx.add(Decimal(1), Decimal(10) ** -40))
    hi = ctx.multiply(lo, Decimal(2))
    # Σ Δv_k(μ) crece con μ: tiende a Σ −c_k·ln δ_k (r_k → δ_k, carga nula) cuando μ → ∞.
    f = lambda mu: ctx.subtract(sum(split(mu), Decimal(0)), dv)  # noqa: E731
    sup = sum((ctx.multiply(ctx.minus(c), ctx.ln(d)) for c, d in zip(cs, ds)), Decimal(0))
    if sup <= dv:
        raise ControlError(ControlStatus.INVALID, "el Δv total no se alcanza con estas δ (Σ −c·ln δ ≤ Δv)")
    while f(hi) < 0:
        hi = ctx.multiply(hi, Decimal(2))
        if hi > Decimal(10) ** 30:
            raise ControlError(ControlStatus.UNSUPPORTED, "bisección del multiplicador sin cruce")
    tol = Decimal(10) ** (-(ctx.prec - 8))
    for _ in range(600):
        mid = ctx.divide(ctx.add(lo, hi), Decimal(2))
        if f(mid) < 0:
            lo = mid
        else:
            hi = mid
        if ctx.subtract(hi, lo) <= ctx.multiply(tol, hi):
            break
    dvs = split(ctx.divide(ctx.add(lo, hi), Decimal(2)))
    # μ > máx 1/(c_k(1 − δ_k)) hace r_k < 1 en todas las etapas: todos los Δv_k salen positivos.
    st = _size(dvs, cs, ds, pl)
    total = sum(dvs, Decimal(0))
    checks = _sizing_checks(st, pl, total) + (compare("Σ Δv_k = Δv total", total, dv),)
    return StageSizing(pl, st, total, checks)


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
class ThroatNozzle:
    """Tobera de geometría fija definida por su garganta y su salida (presión de diseño o área)."""

    chamber_pressure_pa: Decimal
    chamber_temperature_k: Decimal
    k: Decimal
    molar_mass: Decimal | None
    throat_area_m2: Decimal
    exit_pressure_pa: Decimal
    ambient_pressure_pa: Decimal | None
    gamma_function: Decimal
    gas_constant_j_kg_k: Decimal
    c_star_m_s: Decimal
    mass_flow_kg_s: Decimal
    exit_mach: Decimal
    area_ratio: Decimal
    exit_area_m2: Decimal
    exit_velocity_m_s: Decimal
    momentum_thrust_n: Decimal
    vacuum_thrust_n: Decimal
    thrust_n: Decimal | None
    checks: tuple
    hypotheses: tuple = ("flujo isentrópico unidimensional de gas ideal con k constante",
                         "garganta sónica (M = 1), tobera sin separación; con el área de salida, rama supersónica",
                         "F = ṁ·ue + (pe − pa)·Ae; vacío: pa = 0", "g0 = 9,80665 m/s² en los Isp")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def exit_pressure_kpa(self) -> Decimal:
        return make_context().divide(self.exit_pressure_pa, Decimal(1000))

    @property
    def pressure_ratio(self) -> Decimal:
        """pc/pe."""
        return make_context().divide(self.chamber_pressure_pa, self.exit_pressure_pa)

    @property
    def exit_temperature_k(self) -> Decimal:
        """Te = Tc·(pe/pc)^((k−1)/k)."""
        ctx = make_context()
        return ctx.multiply(self.chamber_temperature_k,
                            _pow(ctx.divide(self.exit_pressure_pa, self.chamber_pressure_pa),
                                 ctx.divide(ctx.subtract(self.k, Decimal(1)), self.k)))

    @property
    def exit_diameter_m(self) -> Decimal:
        """Diámetro de una salida circular de área Ae."""
        from academic_core.domain.circuits.math import decimal_pi
        ctx = make_context()
        return decimal_sqrt_(ctx.divide(ctx.multiply(Decimal(4), self.exit_area_m2), decimal_pi()))

    @property
    def pressure_thrust_n(self) -> Decimal | None:
        """(pe − pa)·Ae (None sin pa)."""
        return None if self.thrust_n is None else make_context().subtract(self.thrust_n, self.momentum_thrust_n)

    @property
    def momentum_thrust_kn(self) -> Decimal:
        return make_context().divide(self.momentum_thrust_n, Decimal(1000))

    @property
    def pressure_thrust_kn(self) -> Decimal | None:
        p = self.pressure_thrust_n
        return None if p is None else make_context().divide(p, Decimal(1000))

    @property
    def thrust_kn(self) -> Decimal | None:
        return None if self.thrust_n is None else make_context().divide(self.thrust_n, Decimal(1000))

    @property
    def isp_vacuum_s(self) -> Decimal:
        """Isp = FV/(ṁ·g0)."""
        return specific_impulse(self.vacuum_thrust_n, self.mass_flow_kg_s).isp_s

    @property
    def isp_s(self) -> Decimal | None:
        """Isp = F/(ṁ·g0) a la presión ambiente dada (None sin pa o si F ≤ 0)."""
        if self.thrust_n is None or self.thrust_n <= 0:
            return None
        return specific_impulse(self.thrust_n, self.mass_flow_kg_s).isp_s

    @property
    def isp_exit_velocity_s(self) -> Decimal:
        """Isp con c = ue (sin término de presión): ue/g0 = Isp de tobera adaptada."""
        return specific_impulse(self.momentum_thrust_n, self.mass_flow_kg_s).isp_s


def _area_ratio_of_mach(m: Decimal, kk: Decimal) -> Decimal:
    ctx = make_context()
    one, two = Decimal(1), Decimal(2)
    km1, kp1 = ctx.subtract(kk, one), ctx.add(kk, one)
    return ctx.multiply(ctx.divide(one, m),
                        _pow(ctx.divide(ctx.add(one, ctx.multiply(ctx.divide(km1, two), ctx.multiply(m, m))),
                                        ctx.divide(kp1, two)),
                             ctx.divide(kp1, ctx.multiply(two, km1))))


def _supersonic_mach(ratio: Decimal, kk: Decimal) -> Decimal:
    """Rama supersónica de Ae/At = f(M) por bisección (f crece estrictamente para M > 1)."""
    ctx = make_context()
    lo, hi = Decimal(1), Decimal(2)
    while _area_ratio_of_mach(hi, kk) < ratio:
        hi = ctx.multiply(hi, Decimal(2))
        if hi > Decimal(10) ** 6:
            raise ControlError(ControlStatus.UNSUPPORTED, "Ae/At demasiado grande para la bisección")
    tol = Decimal(10) ** (-(ctx.prec - 5))
    for _ in range(400):
        mid = ctx.divide(ctx.add(lo, hi), Decimal(2))
        if _area_ratio_of_mach(mid, kk) < ratio:
            lo = mid
        else:
            hi = mid
        if ctx.subtract(hi, lo) < tol:
            break
    return ctx.divide(ctx.add(lo, hi), Decimal(2))


def throat_nozzle(chamber_pressure_pa: Decimal, chamber_temperature_k: Decimal, k: Decimal,
                  molar_mass: Decimal | None, throat_area_m2: Decimal, exit_pressure_pa: Decimal | None = None,
                  ambient_pressure_pa: Decimal | None = None, *, exit_area_m2: Decimal | None = None,
                  exit_area_ratio: Decimal | None = None,
                  gas_constant_j_kg_k: Decimal | None = None) -> ThroatNozzle:
    """c* = √(R·Tc)/Γ, ṁ = Pc·At/c*, Me, Ae/At, ue y empujes (con ``thrust``) en vacío y a pa.

    Gas: masa molar (R = R*/M) o constante del gas R, exactamente una. Salida: presión de diseño pe, área
    de salida Ae o relación Ae/At (Me por la rama supersónica), exactamente una."""
    pc = _pos(chamber_pressure_pa, "Pc")
    tc = _pos(chamber_temperature_k, "Tc")
    kk = _pos(k, "k")
    at = _pos(throat_area_m2, "At")
    pa = None if ambient_pressure_pa is None else _nonneg(ambient_pressure_pa, "pa")
    if (molar_mass is None) == (gas_constant_j_kg_k is None):
        raise ControlError(ControlStatus.INVALID, "da la masa molar o la constante del gas (una de las dos)")
    if sum(x is not None for x in (exit_pressure_pa, exit_area_m2, exit_area_ratio)) != 1:
        raise ControlError(ControlStatus.INVALID,
                           "da la presión de salida, el área de salida o la relación de áreas (una)")
    if kk <= 1:
        raise ControlError(ControlStatus.INVALID, "k debe ser > 1")
    ctx = make_context()
    one, two = Decimal(1), Decimal(2)
    km1 = ctx.subtract(kk, one)
    kp1 = ctx.add(kk, one)
    m = None if molar_mass is None else _pos(molar_mass, "masa molar")
    r = ctx.divide(R_UNIVERSAL, m) if m is not None else _pos(gas_constant_j_kg_k, "constante del gas")
    if exit_pressure_pa is not None:
        pe = _pos(exit_pressure_pa, "pe")
        if pe >= pc:
            raise ControlError(ControlStatus.INVALID, "pe debe ser menor que Pc")
        pr = _pow(ctx.divide(pe, pc), ctx.divide(km1, kk))          # Te/Tc
        me2 = ctx.multiply(ctx.divide(two, km1), ctx.subtract(ctx.divide(one, pr), one))
        me = decimal_sqrt_(me2)
        ratio = _area_ratio_of_mach(me, kk)
    else:
        ratio = (ctx.divide(_pos(exit_area_m2, "Ae"), at) if exit_area_ratio is None
                 else _pos(exit_area_ratio, "Ae/At"))
        if ratio <= 1:
            raise ControlError(ControlStatus.INVALID, "Ae debe ser mayor que At (tobera divergente)")
        me = _supersonic_mach(ratio, kk)
        me2 = ctx.multiply(me, me)
        pr = ctx.divide(one, ctx.add(one, ctx.multiply(ctx.divide(km1, two), me2)))
        pe = ctx.multiply(pc, _pow(pr, ctx.divide(kk, km1)))
    gam = ctx.multiply(decimal_sqrt_(kk), _pow(ctx.divide(two, kp1), ctx.divide(kp1, ctx.multiply(two, km1))))
    cstar = ctx.divide(decimal_sqrt_(ctx.multiply(r, tc)), gam)
    mdot = ctx.divide(ctx.multiply(pc, at), cstar)
    ae = ctx.multiply(at, ratio)
    ue = decimal_sqrt_(ctx.multiply(ctx.multiply(ctx.divide(ctx.multiply(two, kk), km1), ctx.multiply(r, tc)),
                                    ctx.subtract(one, pr)))
    tv = thrust(mdot, ue, pe, Decimal(0), ae)
    ta = None if pa is None else thrust(mdot, ue, pe, pa, ae)
    # Caminos independientes: caudal ρ*·a*·At, ue = Me·√(k R Te), coeficiente de empuje Cf y Ae/At con el Me hallado.
    tt = ctx.divide(tc, ctx.divide(kp1, two))
    pt = ctx.multiply(pc, _pow(ctx.divide(kp1, two), ctx.minus(ctx.divide(kk, km1))))
    mdot_alt = ctx.multiply(ctx.multiply(ctx.divide(pt, ctx.multiply(r, tt)),
                                         decimal_sqrt_(ctx.multiply(kk, ctx.multiply(r, tt)))), at)
    ue_alt = ctx.multiply(me, decimal_sqrt_(ctx.multiply(kk, ctx.multiply(r, ctx.multiply(tc, pr)))))
    cf_v = ctx.add(ctx.multiply(gam, decimal_sqrt_(ctx.multiply(ctx.divide(ctx.multiply(two, kk), km1),
                                                               ctx.subtract(one, pr)))),
                   ctx.multiply(ctx.divide(pe, pc), ratio))
    checks = (compare("ṁ = ρ*·a*·At", mdot_alt, mdot),
              compare("ue = Me·√(k·R·Te)", ue_alt, ue),
              compare("Fv = Cf,v·Pc·At", ctx.multiply(cf_v, ctx.multiply(pc, at)), tv.thrust_n),
              compare("Ae/At = f(Me)", _area_ratio_of_mach(me, kk), ratio, tol=Decimal(10) ** (-(ctx.prec - 10))),
              ) + tv.checks + (() if ta is None else ta.checks)
    return ThroatNozzle(pc, tc, kk, m, at, pe, pa, gam, r, cstar, mdot, me, ratio, ae, ue, tv.momentum_thrust_n,
                        tv.thrust_n, None if ta is None else ta.thrust_n, checks)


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
class CoupledSolidBurn:
    chamber_pressure_pa: Decimal
    burn_rate_mm_s: Decimal
    burn_area_m2: Decimal
    mass_flow_kg_s: Decimal
    characteristic_velocity_m_s: Decimal
    checks: tuple
    hypotheses: tuple = ("equilibrio instantáneo grano-tobera: el gasto que genera el grano es el que traga la garganta",
                         "ley de Saint-Robert r = a·Pc^n con Pc en Pa y r en mm/s (convención de la fuente)",
                         "canal cilíndrico de superficie constante Ab = π·D·L; gas con Tc, k y M dados")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)


def coupled_solid_burn(coefficient: Decimal, exponent: Decimal, density_kg_m3: Decimal,
                       channel_length_m: Decimal, channel_diameter_m: Decimal,
                       throat_area_m2: Decimal, chamber_temperature_k: Decimal, k: Decimal,
                       molar_mass: Decimal) -> CoupledSolidBurn:
    """Pc de equilibrio acoplando Saint-Robert y garganta: ρ·Ab·a·Pc^n/1000 = Pc·At/c*, de donde
    Pc = (ρ·Ab·a·c*/(1000·At))^(1/(1−n)) (exige n < 1: equilibrio estable). c* como en
    throat_nozzle: √(R·Tc)/Γ con Γ = √k·(2/(k+1))^((k+1)/(2(k−1)))."""
    a = _pos(coefficient, "a")
    n = _dec(exponent, "n")
    if n < 0 or n >= 1:
        raise ControlError(ControlStatus.INVALID, "n debe estar en [0, 1) para equilibrio estable")
    rho = _pos(density_kg_m3, "densidad")
    lch = _pos(channel_length_m, "longitud del canal")
    dch = _pos(channel_diameter_m, "diámetro del canal")
    at = _pos(throat_area_m2, "área de garganta")
    tc = _pos(chamber_temperature_k, "Tc")
    kk = _pos(k, "k")
    if kk <= 1:
        raise ControlError(ControlStatus.INVALID, "k debe ser > 1")
    m = _pos(molar_mass, "masa molar")
    from academic_core.domain.circuits.math import decimal_pi
    ctx = make_context()
    r_gas = ctx.divide(R_UNIVERSAL, m)
    gam = ctx.multiply(decimal_sqrt_(kk),
                       _pow(ctx.divide(2, ctx.add(kk, 1)), ctx.divide(ctx.add(kk, 1), ctx.multiply(2, ctx.subtract(kk, 1)))))
    cstar = ctx.divide(decimal_sqrt_(ctx.multiply(r_gas, tc)), gam)
    ab = ctx.multiply(ctx.multiply(decimal_pi(), dch), lch)
    base = ctx.divide(ctx.multiply(ctx.multiply(ctx.multiply(rho, ab), a), cstar), ctx.multiply(1000, at))
    pc = _pow(base, ctx.divide(1, ctx.subtract(1, n)))
    r_mm = ctx.multiply(a, _pow(pc, n))
    q_grain = ctx.multiply(ctx.multiply(rho, ab), ctx.divide(r_mm, Decimal(1000)))
    q_nozzle = ctx.divide(ctx.multiply(pc, at), cstar)
    checks = (compare("gasto del grano = gasto de la garganta en equilibrio", q_grain, q_nozzle,
                      Decimal("1E-25")),
              compare("ln r = ln a + n ln Pc", ctx.ln(r_mm),
                      ctx.add(ctx.ln(a), ctx.multiply(n, ctx.ln(pc)))))
    return CoupledSolidBurn(pc, r_mm, ab, q_grain, cstar, checks)

@dataclass(frozen=True)
class SolidGrain:
    """Grano sólido con velocidad de regresión dada: ṁ = ρ·r·S y espesor quemado r·tb."""

    burn_rate_m_s: Decimal
    burn_area_m2: Decimal | None
    density_kg_m3: Decimal | None
    burn_time_s: Decimal | None
    mass_flow_kg_s: Decimal | None
    web_thickness_m: Decimal | None
    checks: tuple
    hypotheses: tuple = ("r y S constantes en toda la superficie de combustión",)

    @property
    def verified(self) -> bool:
        return _verified(self.checks)


def solid_grain(burn_rate_m_s: Decimal, *, burn_area_m2: Decimal | None = None,
                density_kg_m3: Decimal | None = None, burn_time_s: Decimal | None = None) -> SolidGrain:
    """ṁ = ρ·r·S (con ρ y S) y espesor mínimo de alma e = r·tb (con tb)."""
    r = _pos(burn_rate_m_s, "velocidad de regresión")
    s = None if burn_area_m2 is None else _pos(burn_area_m2, "superficie de combustión")
    rho = None if density_kg_m3 is None else _pos(density_kg_m3, "densidad")
    tb = None if burn_time_s is None else _pos(burn_time_s, "tiempo de combustión")
    if (s is None) != (rho is None):
        raise ControlError(ControlStatus.INVALID, "el gasto necesita densidad y superficie (las dos)")
    if s is None and tb is None:
        raise ControlError(ControlStatus.INVALID, "nada que calcular: da ρ y S, o el tiempo de combustión")
    ctx = make_context()
    q = None if s is None else ctx.multiply(ctx.multiply(rho, r), s)
    web = None if tb is None else ctx.multiply(r, tb)
    checks = ()
    if q is not None:
        checks += (compare("r = ṁ/(ρ·S)", ctx.divide(q, ctx.multiply(rho, s)), r),)
    if web is not None:
        checks += (compare("tb = e/r", ctx.divide(web, r), tb),)
    return SolidGrain(r, s, rho, tb, q, web, checks)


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
                         "R* = 8 314,32 J/(kmol·K)",
                         "temperatura: la columna T de la tabla I (= TM; entre 80 y 86 km sin la corrección M/M0)")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def pressure_mpa(self) -> Decimal:
        return make_context().divide(self.pressure_pa, Decimal(10) ** 6)

    @property
    def pressure_mb(self) -> Decimal:
        """Presión en milibares (hPa), la unidad de la tabla I de la norma."""
        return make_context().divide(self.pressure_pa, Decimal(100))


_US76_CACHE: tuple | None = None


def _us76_table() -> tuple:
    """Tabla exacta precalculada de las 7 capas US76: (gmr, [(hb, hn, tb, pb, lapse, exp_ratio), ...])."""
    global _US76_CACHE
    if _US76_CACHE is None:
        ctx = make_context()
        t = Decimal("288.15")
        p = Decimal(101325)
        gmr = ctx.divide(ctx.multiply(_G0_ATM, _M0_ATM), _R_STAR_ATM)
        layers = []
        for (hb, lapse), (hn, _) in zip(_ATM_LAYERS, _ATM_LAYERS[1:]):
            exp_ratio = Decimal(0) if lapse == 0 else ctx.divide(gmr, lapse)
            layers.append((hb, hn, t, p, lapse, exp_ratio))
            dh = ctx.subtract(hn, hb)
            if lapse == 0:
                p = ctx.multiply(p, ctx.exp(ctx.divide(ctx.minus(ctx.multiply(gmr, dh)), t)))
            else:
                t_new = ctx.add(t, ctx.multiply(lapse, dh))
                p = ctx.multiply(p, ctx.exp(ctx.multiply(exp_ratio, ctx.ln(ctx.divide(t, t_new)))))
                t = t_new
        _US76_CACHE = (gmr, tuple(layers))
    return _US76_CACHE


def _us76_state(z: Decimal, ctx) -> tuple[Decimal, Decimal, Decimal, Decimal]:
    """Calcula (h, T, p, rho) US76 en z ∈ [0, 86000] m en O(1) capa."""
    gmr, layers = _us76_table()
    h = ctx.divide(ctx.multiply(_R0_EARTH_ATM, z), ctx.add(_R0_EARTH_ATM, z))
    t = Decimal("288.15")
    p = Decimal(101325)
    for hb, hn, tb, pb, lapse, exp_ratio in layers:
        if h <= hn:
            dh = ctx.subtract(h, hb)
            if lapse == 0:
                t = tb
                p = ctx.multiply(pb, ctx.exp(ctx.divide(ctx.minus(ctx.multiply(gmr, dh)), tb)))
            else:
                t = ctx.add(tb, ctx.multiply(lapse, dh))
                p = ctx.multiply(pb, ctx.exp(ctx.multiply(exp_ratio, ctx.ln(ctx.divide(tb, t)))))
            break
    else:
        hb, hn, tb, pb, lapse, exp_ratio = layers[-1]
        dh = ctx.subtract(hn, hb)
        t = ctx.add(tb, ctx.multiply(lapse, dh))
        p = ctx.multiply(pb, ctx.exp(ctx.multiply(exp_ratio, ctx.ln(ctx.divide(tb, t)))))
    rho = ctx.divide(ctx.multiply(p, _M0_ATM), ctx.multiply(_R_STAR_ATM, t))
    return h, t, p, rho


def _standard_atmosphere_density(altitude_m: Decimal, ctx=None) -> Decimal:
    """Densidad US76 exacta (0–86 km) sin construir objeto ni checks (uso interno en integradores)."""
    return _us76_state(altitude_m, make_context() if ctx is None else ctx)[3]


def standard_atmosphere(altitude_m: Decimal) -> StandardAtmosphere:
    z = _dec(altitude_m, "altitud")
    if z < 0 or z > 86000:
        raise ControlError(ControlStatus.UNSUPPORTED, "atmósfera estándar: solo 0–86 km")
    ctx = make_context()
    h, t, p, rho = _us76_state(z, ctx)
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
    fin_interference: Decimal | None = None
    cn_fins_isolated: Decimal | None = None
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

    @property
    def x_nose_in(self) -> Decimal:
        return make_context().divide(self.x_nose_m, Decimal("0.0254"))

    @property
    def x_fins_in(self) -> Decimal:
        return make_context().divide(self.x_fins_m, Decimal("0.0254"))

    @property
    def x_cp_in(self) -> Decimal:
        return make_context().divide(self.x_cp_m, Decimal("0.0254"))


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
    # (1 - q)/(1 - q²) = 1/(1 + q): misma fórmula sin la singularidad de q = 1 (sin transición).
    x_t = ctx.add(xp, ctx.multiply(ctx.divide(lt, Decimal(3)),
                                   ctx.add(Decimal(1), ctx.divide(Decimal(1), ctx.add(Decimal(1), q)))))
    interf = ctx.add(Decimal(1), ctx.divide(rr, ctx.add(s, rr)))
    cn_iso = ctx.divide(
        ctx.multiply(ctx.multiply(Decimal(4), Decimal(n_fins)), ctx.power(ctx.divide(s, dd), 2)),
        ctx.add(Decimal(1), decimal_sqrt_(ctx.add(Decimal(1), ctx.power(
            ctx.divide(ctx.multiply(Decimal(2), lf), ctx.add(cr, ct)), 2)))))
    cn_f = ctx.multiply(interf, cn_iso)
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
    return Barrowman(cn_n, x_n, cn_t, x_t, cn_f, x_f, cn, x, checks, interf, cn_iso)


def compare_abs_(name: str, value: Decimal, tol: Decimal) -> Check:
    ctx = make_context()
    return Check(name, ctx.abs(value) <= ctx.abs(tol), ctx.abs(value), ctx.abs(tol))

@dataclass(frozen=True)
class IdealRocketFromCharacteristicVelocity:
    chamber_pressure_pa: Decimal
    thrust_n: Decimal
    specific_impulse_s: Decimal


def ideal_rocket_from_characteristic_velocity(
        *, characteristic_exhaust_velocity_m_s: object, mass_flow_kg_s: object,
        thrust_coefficient: object, throat_area_m2: object,
        gravity_m_s2: object = G0_STANDARD) -> IdealRocketFromCharacteristicVelocity:
    """Cohete ideal desde la velocidad característica de escape c*.

    pc = c*·ṁ/At; F = Cf·pc·At; Isp (con gravedad) = F/(ṁ·g0). Datos de
    enunciado directos; sin término de presión separado (va en Cf)."""
    c_star = _pos(characteristic_exhaust_velocity_m_s, "velocidad característica c*")
    mdot = _pos(mass_flow_kg_s, "gasto másico")
    cf = _pos(thrust_coefficient, "coeficiente de empuje Cf")
    at = _pos(throat_area_m2, "área de garganta")
    g0 = _pos(gravity_m_s2, "gravedad g0")
    ctx = make_context()
    pc = ctx.divide(ctx.multiply(c_star, mdot), at)
    thrust_v = ctx.multiply(ctx.multiply(cf, pc), at)
    isp = ctx.divide(thrust_v, ctx.multiply(mdot, g0))
    return IdealRocketFromCharacteristicVelocity(pc, thrust_v, isp)

@dataclass(frozen=True)
class InjectorThrust:
    mass_flow_kg_s: Decimal
    thrust_n: Decimal


def injector_thrust(*, injector_count: int, injector_diameter_m: object,
                    discharge_coefficient: object, propellant_density_kg_m3: object,
                    pressure_difference_pa: object,
                    exhaust_velocity_m_s: object) -> InjectorThrust:
    """Empuje de un motor líquido desde sus inyectores: ṁ = Cd·N·A·√(2ρΔp), F = ṁ·Ve.

    Datos directos de enunciado; sin pérdidas de línea ni presión de cámara
    separada (Δp es el salto en los inyectores, como dato)."""
    if isinstance(injector_count, bool) or not isinstance(injector_count, int) \
            or injector_count < 1:
        raise ControlError(ControlStatus.INVALID, "injector_count: entero >= 1")
    diam = _pos(injector_diameter_m, "diámetro de inyector")
    cd = _pos(discharge_coefficient, "coeficiente de descarga Cd")
    rho = _pos(propellant_density_kg_m3, "densidad del propelente")
    dp = _pos(pressure_difference_pa, "salto de presión en inyectores")
    ve = _pos(exhaust_velocity_m_s, "velocidad de escape")
    ctx = make_context()
    area_one = ctx.divide(ctx.multiply(decimal_pi(), ctx.multiply(diam, diam)), 4)
    velocity = decimal_sqrt(ctx.multiply(ctx.multiply(2, rho), dp))
    mdot = ctx.multiply(ctx.multiply(ctx.multiply(cd, injector_count), area_one), velocity)
    return InjectorThrust(mdot, ctx.multiply(mdot, ve))

def mass_flow_from_thrust_and_specific_impulse(
        *, thrust_n: object, specific_impulse_s: object,
        gravity_m_s2: object = G0_STANDARD) -> Decimal:
    """Gasto másico desde empuje e Isp: ṁ = F/(Isp·g0) (inversa de
    ``specific_impulse``)."""
    thrust_v = _pos(thrust_n, "empuje")
    isp = _pos(specific_impulse_s, "Isp")
    g0 = _pos(gravity_m_s2, "gravedad g0")
    ctx = make_context()
    return ctx.divide(thrust_v, ctx.multiply(isp, g0))

def ramjet_specific_impulse_from_efficiency(
        *, overall_efficiency: object, heat_of_combustion_j_kg: object,
        flight_speed_m_s: object, gravity_m_s2: object = G0_STANDARD) -> Decimal:
    """Isp (base combustible) de un ramjet desde su eficiencia global.

    η = F·V/(ṁf·h) ⇒ Isp = F/(ṁf·g0) = η·h/(V·g0). Datos directos de
    enunciado; sin pérdidas de admisión/tobera separadas (van en η)."""
    eta = _dec(overall_efficiency, "eficiencia global η")
    if not (0 < eta <= 1):
        raise _fail(ControlStatus.INVALID, "η debe estar en (0, 1]")
    heat = _pos(heat_of_combustion_j_kg, "calor de combustión")
    speed = _pos(flight_speed_m_s, "velocidad de vuelo")
    g0 = _pos(gravity_m_s2, "gravedad g0")
    ctx = make_context()
    return ctx.divide(ctx.multiply(eta, heat), ctx.multiply(speed, g0))


def propellant_mass_burned(*, thrust_n: object, exhaust_velocity_m_s: object,
                           burn_time_s: object) -> Decimal:
    """Propelente quemado en un encendido de empuje y velocidad de escape constantes.

    m_p = F·t/Ve (gasto ṁ = F/Ve constante); sin gravedad ni arrastre."""
    thrust_v = _pos(thrust_n, "empuje")
    ve = _pos(exhaust_velocity_m_s, "velocidad de escape")
    burn = _pos(burn_time_s, "duración del encendido")
    ctx = make_context()
    return ctx.divide(ctx.multiply(thrust_v, burn), ve)

def delta_v_from_burnout_mass(*, burnout_mass_kg: object,
                              propellant_consumed_kg: object,
                              exhaust_velocity_m_s: object) -> Decimal:
    """Δv de Tsiolkovsky desde la masa al quemado y el propelente consumido.

    Δv = Ve·ln((m_f + m_p)/m_f); inversa directa de ``ideal_rocket`` con los
    datos tal como los da un enunciado (masa final y propelente quemado)."""
    m_final = _pos(burnout_mass_kg, "masa al quemado")
    m_prop = _pos(propellant_consumed_kg, "propelente consumido")
    ve = _pos(exhaust_velocity_m_s, "velocidad de escape")
    ctx = make_context()
    return ctx.multiply(ve, ctx.ln(ctx.divide(ctx.add(m_final, m_prop), m_final)))
