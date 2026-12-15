"""Propulsion y aerodinamica: toberas conicas, Prandtl-Meyer, ala finita y turbomaquinas.

Capa 255: modulo extraido de advanced_orbit.py por tema (ver AGENTS.md, Module organization).
"""

from __future__ import annotations

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import decimal_cos, decimal_pi, decimal_sin, decimal_sqrt, make_context
from decimal import Decimal
from .orbit_common import _D, _dec, _fail, _nonneg, _pos


def _isentropic_pe_pc_from_mach(ctx, mach: Decimal, gamma: Decimal) -> Decimal:
    return ctx.power(ctx.add(1, ctx.multiply(ctx.divide(ctx.subtract(gamma, 1), 2),
                                             ctx.multiply(mach, mach))),
                     ctx.minus(ctx.divide(gamma, ctx.subtract(gamma, 1))))

def conical_nozzle_thrust_coefficient(*, expansion_ratio: object, gamma: object,
                                      pe_over_pc: object) -> Decimal:
    """CF ideal 1D adaptada: √[γ/(γ−1)·(2/(γ+1))^((γ+1)/(γ−1))·(1−(Pe/Pc)^((γ−1)/γ))].
    ε se valida como dato geométrico consistente (vía área-Mach); la fórmula usa Pe/Pc."""
    eps = _pos(expansion_ratio, "relación de expansión")
    g = _pos(gamma, "γ")
    pe_pc = _pos(pe_over_pc, "Pe/Pc")
    if g <= 1:
        raise _fail(ControlStatus.INVALID, "γ > 1")
    if not (0 < pe_pc <= 1):
        raise _fail(ControlStatus.INVALID, "Pe/Pc debe estar en (0, 1]")
    ctx = make_context()
    gm1 = ctx.subtract(g, 1)
    inside = ctx.multiply(ctx.divide(g, gm1),
                          ctx.subtract(1, ctx.power(pe_pc, ctx.divide(gm1, g))))
    coef = ctx.power(ctx.divide(2, ctx.add(g, 1)), ctx.divide(ctx.add(g, 1), gm1))
    return decimal_sqrt(ctx.multiply(inside, coef))

def divergence_factor(*, cone_half_angle_rad: object) -> Decimal:
    """Factor de divergencia de tobera cónica (flujo uniforme): λ = (1+cosθ)/2."""
    theta = _dec(cone_half_angle_rad, "semiángulo del cono")
    ctx = make_context()
    if theta < 0 or theta > decimal_pi():
        raise _fail(ControlStatus.INVALID, "θ en [0, π]")
    return ctx.divide(ctx.add(1, decimal_cos(theta)), 2)

def conical_nozzle_cf(*, expansion_ratio: object, gamma: object, pe_over_pc: object,
                      cone_half_angle_rad: object,
                      friction_coeff: object = 0) -> Decimal:
    """CF cónica declarada: CF_id·λ(θ)·(1 − kf·L_cono/rt), con L_cono/rt de la geometría:
    (√ε−1)/sin θ para θ>0 (en θ=0 el término de fricción se anula por el límite dado
    de longitud cero)."""
    eps = _pos(expansion_ratio, "relación de expansión")
    theta = _nonneg(cone_half_angle_rad, "semiángulo del cono")
    kf = _nonneg(friction_coeff, "coeficiente de fricción kf")
    ctx = make_context()
    cf_id = conical_nozzle_thrust_coefficient(expansion_ratio=eps, gamma=gamma,
                                              pe_over_pc=pe_over_pc)
    lam = divergence_factor(cone_half_angle_rad=theta)
    if theta == 0:
        # L_cono/rt = (√ε−1)/sinθ → ∞ para ε>1: con fricción el CF tiende a 0
        # (un cono de 0° nunca alcanza ε); sin fricción queda CF_id·λ.
        if kf > 0 and eps > 1:
            return _D(0)
        return ctx.multiply(cf_id, lam)
    l_over_rt = ctx.divide(ctx.subtract(decimal_sqrt(eps), 1), decimal_sin(theta))
    fric = ctx.subtract(1, ctx.multiply(kf, l_over_rt))
    if fric <= 0:
        raise _fail(ControlStatus.INVALID, "pérdida por fricción >= 100%: modelo fuera de rango")
    return ctx.multiply(ctx.multiply(cf_id, lam), fric)

def optimum_cone_half_angle_rad(*, expansion_ratio: object, gamma: object,
                                pe_over_pc: object, friction_coeff: object,
                                search_step_deg: object = _D("0.25")) -> Decimal:
    """Barrido del modelo declarado CF(θ) en [0, 45°] con el paso dado; devuelve el
    semiángulo de máximo CF (primer máximo en caso de empate)."""
    eps = _pos(expansion_ratio, "relación de expansión")
    kf = _pos(friction_coeff, "coeficiente de fricción kf")
    step_deg = _pos(search_step_deg, "paso del barrido")
    if step_deg > 45:
        raise _fail(ControlStatus.INVALID, "paso del barrido <= 45 grados")
    ctx = make_context()
    best_theta, best_cf = _D(0), None
    deg = _D(0)
    while deg <= 45:
        theta = ctx.multiply(deg, ctx.divide(decimal_pi(), 180))
        try:
            cf = conical_nozzle_cf(expansion_ratio=eps, gamma=gamma, pe_over_pc=pe_over_pc,
                                   cone_half_angle_rad=theta, friction_coeff=kf)
        except ControlError:
            deg = ctx.add(deg, step_deg)
            continue
        if best_cf is None or cf > best_cf:
            best_theta, best_cf = theta, cf
        deg = ctx.add(deg, step_deg)
    if best_cf is None:
        raise _fail(ControlStatus.UNSUPPORTED, "sin ángulo válido en el barrido")
    return best_theta

def finite_wing_lift_slope_per_rad(*, section_lift_slope_per_rad: object,
                                   aspect_ratio: object,
                                   oswald_efficiency: object) -> Decimal:
    """Pendiente de sustentación de ala finita (línea sustentadora simple).

    a = a0 / (1 + a0/(π·AR·e)), con a0 la pendiente del perfil por radián,
    AR la relación de aspecto y e el factor de Oswald (datos)."""
    a0 = _pos(section_lift_slope_per_rad, "pendiente del perfil a0")
    ar = _pos(aspect_ratio, "relación de aspecto")
    eff = _pos(oswald_efficiency, "factor de Oswald e")
    ctx = make_context()
    denom = ctx.add(1, ctx.divide(a0, ctx.multiply(ctx.multiply(decimal_pi(), ar), eff)))
    return ctx.divide(a0, denom)

def finite_wing_lift_coefficient(*, section_lift_slope_per_deg: object,
                                 aspect_ratio: object, oswald_efficiency: object,
                                 angle_of_attack_deg: object,
                                 zero_lift_angle_deg: object) -> Decimal:
    """C_L de ala finita desde datos de enunciado en grados.

    Convierte a0 de por grado a por radián dentro del motor y aplica
    C_L = a·(α − α0) con la pendiente de ala finita
    (:func:`finite_wing_lift_slope_per_rad`)."""
    a0_deg = _pos(section_lift_slope_per_deg, "pendiente del perfil a0")
    alpha = _dec(angle_of_attack_deg, "ángulo de ataque")
    alpha0 = _dec(zero_lift_angle_deg, "ángulo de sustentación nula")
    ctx = make_context()
    a0_rad = ctx.multiply(a0_deg, ctx.divide(180, decimal_pi()))
    slope = finite_wing_lift_slope_per_rad(
        section_lift_slope_per_rad=a0_rad, aspect_ratio=aspect_ratio,
        oswald_efficiency=oswald_efficiency)
    delta_rad = ctx.multiply(ctx.subtract(alpha, alpha0),
                             ctx.divide(decimal_pi(), 180))
    return ctx.multiply(slope, delta_rad)

def turbomachinery_euler_specific_work_j_kg(
        *, inlet_blade_speed_m_s: object, inlet_tangential_velocity_m_s: object,
        outlet_blade_speed_m_s: object, outlet_tangential_velocity_m_s: object) -> Decimal:
    """Trabajo específico de Euler w = U2·Vθ2 − U1·Vθ1 (J/kg).

    Positivo = trabajo entregado al fluido (compresor); en turbina con
    triángulos típicos resulta negativo (trabajo extraído). Componentes
    tangenciales Vθ como datos (signo según el sentido de rotación dado)."""
    u1 = _dec(inlet_blade_speed_m_s, "velocidad de pala entrada U1")
    v1 = _dec(inlet_tangential_velocity_m_s, "velocidad tangencial entrada Vθ1")
    u2 = _dec(outlet_blade_speed_m_s, "velocidad de pala salida U2")
    v2 = _dec(outlet_tangential_velocity_m_s, "velocidad tangencial salida Vθ2")
    ctx = make_context()
    return ctx.subtract(ctx.multiply(u2, v2), ctx.multiply(u1, v1))

def turbomachinery_temperature_rise_k(*, specific_work_j_kg: object,
                                      specific_heat_capacity_j_kg_k: object) -> Decimal:
    """Salto de temperatura de estancamiento: ΔT0 = w/cp (trabajo de Euler)."""
    work = _dec(specific_work_j_kg, "trabajo específico")
    cp = _pos(specific_heat_capacity_j_kg_k, "calor específico cp")
    ctx = make_context()
    return ctx.divide(work, cp)
