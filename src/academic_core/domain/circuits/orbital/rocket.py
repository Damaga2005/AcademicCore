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
from academic_core.domain.circuits.orbital.transfers import compare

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
