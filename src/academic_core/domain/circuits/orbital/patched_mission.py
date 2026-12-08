# SPDX-License-Identifier: MIT
"""AE misión por cónicas empalmadas en unidades canónicas (Lutze, AOE 4134, cap. 7) (NUEVO).

Órbita heliocéntrica de transferencia tangente a la órbita circular del planeta de salida, en
su perihelio (r1 = r_p). Se da su semieje mayor o su periodo. Unidades canónicas del Sol: μ = 1, AU, TU.
Cada planeta tiene sus unidades canónicas propias (μ = 1, DU = radio del planeta). Las velocidades se
pasan de un sistema a otro con las velocidades de referencia (ec. 7).

Salida (ecs. 5-16): V∞ por la ley de cosenos; quemado en el periapsis de la hipérbola de escape
desde una órbita de aparcamiento circular; e, ν∞, β1 y ángulo de lanzamiento θL = ν∞ + β1 − ν_bo,
con ν_bo = 0.

Llegada (ecs. 17-30): V2 y φ2 por energía y momento angular; V∞ y β2; captura tangencial en
el periapsis (ΔV < 0 frena); e, ν∞ y θ_captura = β2 + ν∞.

Sobrevuelo (ecs. 31-36): δ = 2 asen(1/e); β3 = β2 ± δ (+ bajo el planeta, − sobre él); V3, φ3,
y energía y momento angular de la nueva órbita heliocéntrica.

Comprobaciones: V∞ por componentes (V − Vc), conservación de la energía heliocéntrica,
h = V∞·d = r_p·V_p (ec. 24), e por h y En, y V3 por componentes.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import decimal_cos, decimal_sin, decimal_sqrt, make_context
from academic_core.domain.circuits.math.trig import decimal_asin, decimal_atan2, decimal_pi
from academic_core.domain.circuits.orbital.transfers import acos, compare, compare_abs

PATCHED_MISSION_VERSION = "ae-patched-mission/1"


def _pos(x: object, label: str) -> Decimal:
    if isinstance(x, bool) or not isinstance(x, Decimal) or not x.is_finite() or x <= 0:
        raise ControlError(ControlStatus.INVALID, f"{label} debe ser un Decimal finito > 0")
    return x


def _deg(rad: Decimal) -> Decimal:
    ctx = make_context()
    return ctx.divide(ctx.multiply(rad, Decimal(180)), decimal_pi())


@dataclass(frozen=True)
class PatchedMission:
    # heliocéntrica (AU, AU/TU)
    a_transfer: Decimal
    e_transfer: Decimal
    r1: Decimal
    r2: Decimal
    v1: Decimal
    phi1_rad: Decimal
    vc1: Decimal
    v_inf1_sun: Decimal
    beta1_rad: Decimal
    # salida (DU/TU del planeta de salida)
    v_inf1: Decimal
    r_bo: Decimal
    v_bo: Decimal
    dv_bo: Decimal
    e_escape: Decimal
    nu_inf1_rad: Decimal
    launch_angle_rad: Decimal
    # llegada
    v2: Decimal
    cos_phi2: Decimal
    phi2_rad: Decimal
    vc2: Decimal
    v_inf2_sun: Decimal
    beta2_rad: Decimal
    arrival_ref_speed_km_s: Decimal
    v_inf2: Decimal
    r_p: Decimal
    v_p: Decimal
    dv_capture: Decimal
    e_arrival: Decimal
    nu_inf2_rad: Decimal
    capture_angle_rad: Decimal
    aim_distance: Decimal
    # sobrevuelo
    flyby_side: str
    turn_rad: Decimal
    beta3_rad: Decimal
    v3: Decimal
    phi3_rad: Decimal
    energy3: Decimal
    h3: Decimal
    checks: tuple
    hypotheses: tuple = ("cónicas empalmadas: la esfera de influencia tiene radio nulo para el Sol e infinito "
                         "para el planeta", "órbitas planetarias circulares y coplanarias",
                         "transferencia tangente en el perihelio (r1 = r_p)",
                         "quemado de escape y captura tangentes en el periapsis (ν = φ = 0)",
                         "un año = periodo de la órbita de 1 AU = 2π TU (unidades canónicas del Sol)")

    @property
    def verified(self) -> bool:
        return bool(self.checks) and all(c.passed for c in self.checks)

    def deg(self, name: str) -> Decimal:
        return _deg(getattr(self, name))

    @property
    def v_inf2_sun_squared(self) -> Decimal:
        return make_context().multiply(self.v_inf2_sun, self.v_inf2_sun)

    @property
    def tan_beta2(self) -> Decimal:
        return make_context().divide(decimal_sin(self.beta2_rad), decimal_cos(self.beta2_rad))

    @property
    def tan_phi3(self) -> Decimal:
        return make_context().divide(decimal_sin(self.phi3_rad), decimal_cos(self.phi3_rad))


def _beta(v: Decimal, phi: Decimal, vc: Decimal) -> Decimal:
    """Ángulo de V∞ = V − Vc respecto de la velocidad del planeta, ecs. 15 y 18 (cuadrante por atan2)."""
    ctx = make_context()
    b = decimal_atan2(ctx.multiply(v, decimal_sin(phi)), ctx.subtract(ctx.multiply(v, decimal_cos(phi)), vc))
    return b


def patched_conic_mission(*, r1: Decimal, r2: Decimal, a_transfer: Decimal, sun_ref_speed: Decimal,
                          departure_ref_speed: Decimal, parking_radius: Decimal,
                          arrival_ref_speed: Decimal, periapsis_radius: Decimal,
                          flyby_side: str) -> PatchedMission:
    """Misión completa. Radios heliocéntricos en AU; radios planetarios en DU del planeta;
    velocidades de referencia en km/s (km/s por AU/TU y por DU/TU)."""
    r1, r2, a = _pos(r1, "r1"), _pos(r2, "r2"), _pos(a_transfer, "a de la transferencia")
    ref_s = _pos(sun_ref_speed, "velocidad de referencia del Sol")
    ref_d = _pos(departure_ref_speed, "velocidad de referencia del planeta de salida")
    ref_a = _pos(arrival_ref_speed, "velocidad de referencia del planeta de llegada")
    rbo, rp = _pos(parking_radius, "radio de aparcamiento"), _pos(periapsis_radius, "radio de periapsis")
    if flyby_side not in ("under", "over"):
        raise ControlError(ControlStatus.INVALID, "flyby_side: 'under' (β3 = β2 + δ) u 'over' (β3 = β2 − δ)")
    if rbo < 1 or rp < 1:
        raise ControlError(ControlStatus.INVALID, "el periapsis no puede estar bajo la superficie (r < 1 DU)")
    if a <= r1:
        raise ControlError(ControlStatus.INVALID, "transferencia hacia fuera tangente en el perihelio: a > r1")
    ctx = make_context()
    one, two = Decimal(1), Decimal(2)
    e = ctx.subtract(one, ctx.divide(r1, a))
    ra = ctx.multiply(a, ctx.add(one, e))
    if r2 <= r1 or r2 > ctx.multiply(ra, ctx.add(one, Decimal("1E-40"))):
        raise ControlError(ControlStatus.UNSUPPORTED,
                           "el planeta de llegada debe estar entre el perihelio y el afelio de la transferencia")
    energy = ctx.minus(ctx.divide(one, ctx.multiply(two, a)))
    h = decimal_sqrt(ctx.multiply(a, ctx.subtract(one, ctx.multiply(e, e))))

    def speed(r: Decimal) -> Decimal:
        return decimal_sqrt(ctx.multiply(two, ctx.add(energy, ctx.divide(one, r))))

    # -- salida
    v1 = speed(r1)
    phi1 = acos(min(one, ctx.divide(h, ctx.multiply(r1, v1))))
    vc1 = decimal_sqrt(ctx.divide(one, r1))
    vinf1s = decimal_sqrt(ctx.subtract(ctx.add(ctx.multiply(v1, v1), ctx.multiply(vc1, vc1)),
                                       ctx.multiply(ctx.multiply(two, ctx.multiply(v1, vc1)), decimal_cos(phi1))))
    beta1 = _beta(v1, phi1, vc1)
    vinf1 = ctx.divide(ctx.multiply(vinf1s, ref_s), ref_d)
    vbo = decimal_sqrt(ctx.add(ctx.multiply(vinf1, vinf1), ctx.divide(two, rbo)))
    dvbo = ctx.subtract(vbo, decimal_sqrt(ctx.divide(one, rbo)))
    e_esc = ctx.add(one, ctx.multiply(rbo, ctx.multiply(vinf1, vinf1)))
    nu1 = acos(ctx.divide(ctx.minus(one), e_esc))
    theta_l = ctx.add(nu1, beta1)
    # -- llegada
    v2 = speed(r2)
    cphi2 = ctx.divide(h, ctx.multiply(r2, v2))
    phi2 = acos(min(one, cphi2))          # rama de ida (antes del afelio): φ2 ≥ 0
    vc2 = decimal_sqrt(ctx.divide(one, r2))
    vinf2s = decimal_sqrt(ctx.subtract(ctx.add(ctx.multiply(v2, v2), ctx.multiply(vc2, vc2)),
                                       ctx.multiply(ctx.multiply(two, ctx.multiply(v2, vc2)), cphi2)))
    beta2 = _beta(v2, phi2, vc2)
    vinf2 = ctx.divide(ctx.multiply(vinf2s, ref_s), ref_a)
    vp = decimal_sqrt(ctx.add(ctx.multiply(vinf2, vinf2), ctx.divide(two, rp)))
    dvc = ctx.subtract(decimal_sqrt(ctx.divide(one, rp)), vp)
    e_arr = ctx.add(one, ctx.multiply(rp, ctx.multiply(vinf2, vinf2)))
    nu2 = acos(ctx.divide(ctx.minus(one), e_arr))
    theta_c = ctx.add(beta2, nu2)
    d = ctx.multiply(rp, decimal_sqrt(ctx.add(one, ctx.divide(two, ctx.multiply(rp, ctx.multiply(vinf2, vinf2))))))
    # -- sobrevuelo
    delta = ctx.multiply(two, decimal_asin(ctx.divide(one, e_arr)))
    beta3 = ctx.add(beta2, delta) if flyby_side == "under" else ctx.subtract(beta2, delta)
    v3 = decimal_sqrt(ctx.add(ctx.add(ctx.multiply(vinf2s, vinf2s), ctx.multiply(vc2, vc2)),
                              ctx.multiply(ctx.multiply(two, ctx.multiply(vinf2s, vc2)), decimal_cos(beta3))))
    phi3 = decimal_atan2(ctx.multiply(vinf2s, decimal_sin(beta3)),
                         ctx.add(ctx.multiply(vinf2s, decimal_cos(beta3)), vc2))
    en3 = ctx.subtract(ctx.divide(ctx.multiply(v3, v3), two), ctx.divide(one, r2))
    h3 = ctx.multiply(ctx.multiply(r2, v3), decimal_cos(phi3))

    # -- comprobaciones (segundo camino por componentes radial/transversal)
    def vinf_by_components(v, phi, vc):
        vr, vt = ctx.multiply(v, decimal_sin(phi)), ctx.subtract(ctx.multiply(v, decimal_cos(phi)), vc)
        return decimal_sqrt(ctx.add(ctx.multiply(vr, vr), ctx.multiply(vt, vt)))

    v3r = ctx.multiply(vinf2s, decimal_sin(beta3))
    v3t = ctx.add(ctx.multiply(vinf2s, decimal_cos(beta3)), vc2)
    checks = (
        compare("V∞ de salida por componentes", vinf_by_components(v1, phi1, vc1), vinf1s),
        compare("V∞ de llegada por componentes", vinf_by_components(v2, phi2, vc2), vinf2s),
        compare("h = r2·V2·cos φ2 (momento angular conservado)", ctx.multiply(ctx.multiply(r2, v2), cphi2), h),
        compare("h = r1·V1·cos φ1", ctx.multiply(ctx.multiply(r1, v1), decimal_cos(phi1)), h),
        compare("V∞·d = r_p·V_p (ec. 24)", ctx.multiply(vinf2, d), ctx.multiply(rp, vp)),
        compare("e² = 1 + 2h²En (llegada)", ctx.multiply(e_arr, e_arr),
                ctx.add(one, ctx.multiply(ctx.power(ctx.multiply(rp, vp), 2), ctx.multiply(vinf2, vinf2)))),
        compare("V3 por componentes", decimal_sqrt(ctx.add(ctx.multiply(v3r, v3r), ctx.multiply(v3t, v3t))), v3),
        compare_abs("|V3 − Vc| = V∞ (sobrevuelo conserva V∞)",
                    decimal_sqrt(ctx.add(ctx.multiply(v3r, v3r), ctx.power(ctx.subtract(v3t, vc2), 2))),
                    vinf2s, Decimal("1E-30")),
    )
    return PatchedMission(a, e, r1, r2, v1, phi1, vc1, vinf1s, beta1, vinf1, rbo, vbo, dvbo, e_esc, nu1,
                          theta_l, v2, cphi2, phi2, vc2, vinf2s, beta2, ref_a, vinf2, rp, vp, dvc, e_arr, nu2,
                          theta_c, d, flyby_side, delta, beta3, v3, phi3, en3, h3, checks)
