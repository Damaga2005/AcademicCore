"""Mecanica de estructuras: pandeo, vigas, recipientes y criterios de tension.

Capa 255: modulo extraido de advanced_orbit.py por tema (ver AGENTS.md, Module organization).
"""

from __future__ import annotations

import math
from academic_core.domain.circuits.control.errors import ControlStatus
from academic_core.domain.circuits.math import decimal_atan2, decimal_cos, decimal_pi, decimal_sqrt, make_context
from dataclasses import dataclass
from decimal import Decimal
from .orbit_common import D, _D, _dec, _fail, _nonneg, _pos


def euler_buckling_load_n(*, youngs_modulus_pa: object, second_moment_m4: object,
                          length_m: object, end_factor_k: object = 1) -> Decimal:
    """Carga crítica de Euler Pcr = π²EI/(KL)² (columna ideal, K como dato)."""
    e_mod = _pos(youngs_modulus_pa, "módulo de Young")
    inertia = _pos(second_moment_m4, "segundo momento")
    length = _pos(length_m, "longitud")
    kfac = _pos(end_factor_k, "factor de extremos K")
    ctx = make_context()
    leff = ctx.multiply(kfac, length)
    num = ctx.multiply(ctx.multiply(ctx.multiply(decimal_pi(), decimal_pi()), e_mod), inertia)
    return ctx.divide(num, ctx.multiply(leff, leff))

def cantilever_beam_frequency_hz(*, youngs_modulus_pa: object, second_moment_m4: object,
                                 density_kg_m3: object, area_m2: object,
                                 length_m: object) -> Decimal:
    """Frecuencia propia fundamental de viga en voladizo: f1 = (1.875²/2π)·√(EI/(ρA·L⁴))."""
    e_mod = _pos(youngs_modulus_pa, "módulo de Young")
    inertia = _pos(second_moment_m4, "segundo momento")
    rho = _pos(density_kg_m3, "densidad")
    area = _pos(area_m2, "área")
    length = _pos(length_m, "longitud")
    ctx = make_context()
    ratio = ctx.divide(ctx.multiply(e_mod, inertia),
                       ctx.multiply(ctx.multiply(rho, area), ctx.power(length, 4)))
    return ctx.multiply(ctx.divide(ctx.power(_D("1.8751040687"), 2),
                                   ctx.multiply(2, decimal_pi())),
                        decimal_sqrt(ratio))

def thin_wall_vessel_thickness_m(*, pressure_pa: object, radius_m: object,
                                 allowable_stress_pa: object,
                                 joint_efficiency: object = 1,
                                 safety_factor: object = 1) -> Decimal:
    """Espesor de pared delgada (Barlow): t = P·r·FS/(σ_allow·e_joint)."""
    p = _nonneg(pressure_pa, "presión")
    r = _pos(radius_m, "radio")
    sigma = _pos(allowable_stress_pa, "tensión admisible")
    eff = _dec(joint_efficiency, "eficiencia de junta")
    fs = _pos(safety_factor, "factor de seguridad")
    if not (0 < eff <= 1):
        raise _fail(ControlStatus.INVALID, "eficiencia de junta en (0, 1]")
    ctx = make_context()
    return ctx.divide(ctx.multiply(ctx.multiply(p, r), fs), ctx.multiply(sigma, eff))

def von_mises_mpa(*, s1_mpa: object, s2_mpa: object, s3_mpa: object) -> Decimal:
    """Von Mises desde tensiones principales (MPa): √[½((s1−s2)²+(s2−s3)²+(s3−s1)²)]."""
    s = [_dec(s1_mpa, "s1"), _dec(s2_mpa, "s2"), _dec(s3_mpa, "s3")]
    ctx = make_context()
    inside = _D(0)
    for i, j in ((0, 1), (1, 2), (2, 0)):
        d = ctx.subtract(s[i], s[j])
        inside = ctx.add(inside, ctx.multiply(d, d))
    return decimal_sqrt(ctx.divide(inside, 2))

def prandtl_meyer_rad(*, mach: object, gamma: object) -> Decimal:
    """Función de Prandtl-Meyer ν(M) (rad): √((γ+1)/(γ−1))·atan(√((γ−1)/(γ+1)(M²−1))) − atan(√(M²−1))."""
    m = _pos(mach, "Mach")
    g = _pos(gamma, "γ")
    ctx = make_context()
    if m < 1:
        raise _fail(ControlStatus.INVALID, "Mach >= 1 para Prandtl-Meyer")
    if g <= 1:
        raise _fail(ControlStatus.INVALID, "γ > 1")
    from academic_core.domain.circuits.math import decimal_atan2 as _at2
    ratio = ctx.divide(ctx.add(g, 1), ctx.subtract(g, 1))
    m2m1 = ctx.subtract(ctx.multiply(m, m), 1)
    return ctx.subtract(ctx.multiply(decimal_sqrt(ratio),
                                     _at2(decimal_sqrt(ctx.multiply(ctx.divide(1, ratio), m2m1)), 1)),
                        _at2(decimal_sqrt(m2m1), 1))

def mach_from_prandtl_meyer_rad(*, nu_rad: object, gamma: object,
                                initial_mach: object = 2,
                                tolerance: object = _D("1E-12")) -> Decimal:
    """Inversión de Prandtl-Meyer por Newton (derivada numérica Decimal)."""
    nu_t = _nonneg(nu_rad, "ν")
    g = _pos(gamma, "γ")
    m = _pos(initial_mach, "Mach inicial")
    tol = _pos(tolerance, "tolerancia")
    ctx = make_context()
    if m < 1:
        m = _D(1) + _D("1E-9")
    for _ in range(100):
        f = ctx.subtract(prandtl_meyer_rad(mach=m, gamma=g), nu_t)
        if ctx.abs(f) < tol:
            return m
        hstep = ctx.multiply(_D("1E-6"), m)
        dnu = ctx.divide(ctx.subtract(prandtl_meyer_rad(mach=ctx.add(m, hstep), gamma=g),
                                      prandtl_meyer_rad(mach=m, gamma=g)), hstep)
        if dnu == 0:
            raise _fail(ControlStatus.UNSUPPORTED, "derivada nula en inversión Prandtl-Meyer")
        m = ctx.add(m, ctx.minus(ctx.divide(f, dnu)))
        if m < 1:
            m = _D(1) + _D("1E-9")
    raise _fail(ControlStatus.UNSUPPORTED, "inversión Prandtl-Meyer sin converger")

def simply_supported_plate_frequency_hz(*, length_a_m: object, length_b_m: object,
                                        thickness_m: object, density_kg_m3: object,
                                        youngs_modulus_pa: object,
                                        poisson_ratio: object) -> Decimal:
    """Modo fundamental (1,1) de placa rectangular simplemente apoyada:
    f = (π/2)·√(D/(ρh))·(1/a² + 1/b²), D = Eh³/(12(1−ν²))."""
    a_len = _pos(length_a_m, "lado a")
    b_len = _pos(length_b_m, "lado b")
    h = _pos(thickness_m, "espesor")
    rho = _pos(density_kg_m3, "densidad")
    e_mod = _pos(youngs_modulus_pa, "módulo de Young")
    nu = _dec(poisson_ratio, "coeficiente de Poisson")
    if not (-1 < nu < _D("0.5")):
        raise _fail(ControlStatus.INVALID, "ν debe estar en (−1, 0.5)")
    ctx = make_context()
    flex_d = ctx.divide(ctx.multiply(e_mod, ctx.power(h, 3)),
                        ctx.multiply(12, ctx.subtract(1, ctx.multiply(nu, nu))))
    inside = ctx.divide(flex_d, ctx.multiply(rho, h))
    bracket = ctx.add(ctx.divide(1, ctx.multiply(a_len, a_len)),
                      ctx.divide(1, ctx.multiply(b_len, b_len)))
    from academic_core.domain.circuits.math import decimal_pi as _pi
    return ctx.divide(ctx.multiply(ctx.multiply(_pi(), decimal_sqrt(inside)), bracket), 2)

def cylinder_external_buckling_pressure_pa(*, youngs_modulus_pa: object, diameter_m: object,
                                           thickness_m: object,
                                           length_m: object) -> Decimal:
    """Presión externa crítica de pandeo (fórmula de von Mises para carcasa cilíndrica):
    Pcr = 2.6·E·(t/D)^2.5/(L/D) (aproximación empírica clásica, L/D moderado)."""
    e_mod = _pos(youngs_modulus_pa, "módulo de Young")
    diam = _pos(diameter_m, "diámetro")
    thick = _pos(thickness_m, "espesor")
    length = _pos(length_m, "longitud")
    ctx = make_context()
    td = ctx.divide(thick, diam)
    ld = ctx.divide(length, diam)
    return ctx.divide(ctx.multiply(ctx.multiply(_D("2.6"), e_mod), ctx.power(td, _D("2.5"))), ld)

def goodman_allowable_alternating_mpa(*, endurance_limit_mpa: object,
                                      ultimate_strength_mpa: object,
                                      mean_stress_mpa: object) -> Decimal:
    """Diagrama de Goodman: σa,adm = Se·(1 − σm/Sut) (lineal, σm < Sut)."""
    se = _nonneg(endurance_limit_mpa, "límite de fatiga Se")
    sut = _pos(ultimate_strength_mpa, "resistencia última Sut")
    sm = _dec(mean_stress_mpa, "tensión media")
    ctx = make_context()
    if sm >= sut:
        raise _fail(ControlStatus.INVALID, "σm >= Sut: fuera del diagrama de Goodman")
    return ctx.multiply(se, ctx.subtract(1, ctx.divide(sm, sut)))

@dataclass(frozen=True)
class CombinedStress:
    max_stress_pa: Decimal
    min_stress_pa: Decimal

def combined_axial_bending_stress(*, axial_force_n: object, section_area_m2: object,
                                  bending_moment_n_m: object,
                                  section_modulus_m3: object) -> CombinedStress:
    """σ = ±P/A ± M/Z: devuelve las tensiones extremas (tracción del axial como dato con signo)."""
    force = _dec(axial_force_n, "esfuerzo axial")
    area = _pos(section_area_m2, "área")
    moment = _dec(bending_moment_n_m, "momento flector")
    z_mod = _pos(section_modulus_m3, "módulo resistente")
    ctx = make_context()
    s_axial = ctx.divide(force, area)
    s_bend = ctx.divide(ctx.abs(moment), z_mod)
    return CombinedStress(ctx.add(s_axial, s_bend), ctx.subtract(s_axial, s_bend))

def plate_buckling_stress_pa(*, youngs_modulus_pa: object, poisson_ratio: object,
                             thickness_m: object, width_m: object,
                             buckling_coeff_k: object = 4) -> Decimal:
    """Tensión crítica de pandeo de placa (compresión uniaxial): σcr = kπ²E/(12(1−ν²))·(t/b)².
    k = 4 placa simplemente apoyada larga (dato por defecto)."""
    e_mod = _pos(youngs_modulus_pa, "módulo de Young")
    nu = _dec(poisson_ratio, "coeficiente de Poisson")
    thick = _pos(thickness_m, "espesor")
    width = _pos(width_m, "ancho")
    kfac = _pos(buckling_coeff_k, "coeficiente de pandeo k")
    if not (-1 < nu < _D("0.5")):
        raise _fail(ControlStatus.INVALID, "ν debe estar en (−1, 0.5)")
    ctx = make_context()
    ratio = ctx.divide(thick, width)
    return ctx.divide(ctx.multiply(ctx.multiply(ctx.multiply(kfac, ctx.multiply(decimal_pi(), decimal_pi())),
                                               e_mod), ctx.multiply(ratio, ratio)),
                      ctx.multiply(12, ctx.subtract(1, ctx.multiply(nu, nu))))

def axial_shell_buckling_stress_pa(*, youngs_modulus_pa: object, poisson_ratio: object,
                                   thickness_m: object, radius_m: object,
                                   knockdown_factor: object = _D(1)) -> Decimal:
    """Tensión crítica clásica de pandeo elástico de un cilindro bajo compresión axial.

    σ_cr = k·E·t / (R·√(3(1−ν²))) (fórmula clásica lineal de Donnell; para
    ν=0,3 vale ≈0,605·k·E·t/R). ``knockdown_factor`` en (0,1] como dato
    (imperfección real; 1 = clásico sin reducir). Sin presión ni cargas
    combinadas (declarado)."""
    e_mod = _pos(youngs_modulus_pa, "módulo de Young")
    nu = _dec(poisson_ratio, "coeficiente de Poisson")
    if not (-1 < nu < _D("0.5")):
        raise _fail(ControlStatus.INVALID, "ν debe estar en (−1, 0.5)")
    thick = _pos(thickness_m, "espesor")
    radius = _pos(radius_m, "radio")
    knock = _dec(knockdown_factor, "factor de reducción")
    if not (0 < knock <= 1):
        raise _fail(ControlStatus.INVALID, "el factor de reducción debe estar en (0, 1]")
    ctx = make_context()
    denom = ctx.multiply(radius, decimal_sqrt(
        ctx.multiply(3, ctx.subtract(1, ctx.multiply(nu, nu)))))
    return ctx.divide(ctx.multiply(ctx.multiply(knock, e_mod), thick), denom)

def eccentric_column_max_stress_pa(*, load_n: object, eccentricity_m: object,
                                   section_area_m2: object, outer_fiber_m: object,
                                   radius_of_gyration_m: object, youngs_modulus_pa: object,
                                   length_m: object, end_factor_k: object = 1) -> Decimal:
    """Fórmula secante: σmax = (P/A)·[1 + (e·c/r²)·sec((KL/2r)·√(P/(EA)))])."""
    load = _nonneg(load_n, "carga")
    ecc = _nonneg(eccentricity_m, "excentricidad")
    area = _pos(section_area_m2, "área")
    c_fiber = _pos(outer_fiber_m, "fibra extrema c")
    r_g = _pos(radius_of_gyration_m, "radio de giro")
    e_mod = _pos(youngs_modulus_pa, "módulo de Young")
    length = _pos(length_m, "longitud")
    kfac = _pos(end_factor_k, "factor K")
    ctx = make_context()
    p_over_a = ctx.divide(load, area)
    arg = ctx.multiply(ctx.divide(ctx.multiply(kfac, length), ctx.multiply(2, r_g)),
                       decimal_sqrt(ctx.divide(load, ctx.multiply(e_mod, area))))
    # sec(arg) = 1/cos(arg); si cos(arg) <= 0 la columna ya pandearía: UNSUPPORTED.
    cos_arg = decimal_cos(arg)
    if cos_arg <= 0:
        raise _fail(ControlStatus.UNSUPPORTED, "argumento secante >= π/2: pandeo alcanzado")
    factor = ctx.add(1, ctx.multiply(ctx.divide(ctx.multiply(ecc, c_fiber),
                                                ctx.multiply(r_g, r_g)),
                                     ctx.divide(1, cos_arg)))
    return ctx.multiply(p_over_a, factor)

def margin_of_safety(*, allowable: object, applied: object,
                     safety_factor: object = 1) -> Decimal:
    """Margen de seguridad MS = admisible/(aplicado·FS) − 1 (adimensional; negativo = falla)."""
    allow = _dec(allowable, "admisible")
    appl = _pos(applied, "aplicado")
    fs = _pos(safety_factor, "factor de seguridad")
    ctx = make_context()
    return ctx.subtract(ctx.divide(allow, ctx.multiply(appl, fs)), 1)
