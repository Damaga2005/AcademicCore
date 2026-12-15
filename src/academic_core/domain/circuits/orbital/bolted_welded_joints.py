"""Uniones atornilladas y soldadas: precarga, cortante, traccion, prying y grupos.

Capa 255: modulo extraido de advanced_orbit.py por tema (ver AGENTS.md, Module organization).
"""

from __future__ import annotations

from academic_core.domain.circuits.control.errors import ControlStatus
from academic_core.domain.circuits.math import decimal_sqrt, make_context
from dataclasses import dataclass
from decimal import Decimal
from .orbit_common import _D, _dec, _fail, _nonneg, _pos, _solve


@dataclass(frozen=True)
class BoltPreload:
    preload_n: Decimal
    tightening_torque_n_m: Decimal

def bolt_preload(*, tightening_torque_n_m: object = None, preload_n: object = None,
                 nominal_diameter_m: object, nut_factor_k: object = _D("0.2")) -> BoltPreload:
    """Precarga de tornillo: T = K·d·F (K = factor de tuerca como dato, ~0.2 en seco).
    Exactamente uno de (torque, precarga) debe darse; el otro se calcula."""
    if (tightening_torque_n_m is None) == (preload_n is None):
        raise _fail(ControlStatus.INVALID, "dé exactamente uno: par o precarga")
    diam = _pos(nominal_diameter_m, "diámetro nominal")
    kfac = _pos(nut_factor_k, "factor de tuerca K")
    ctx = make_context()
    if tightening_torque_n_m is not None:
        torque = _nonneg(tightening_torque_n_m, "par de apriete")
        preload = ctx.divide(torque, ctx.multiply(kfac, diam))
    else:
        preload = _nonneg(preload_n, "precarga")
        torque = ctx.multiply(ctx.multiply(kfac, diam), preload)
    return BoltPreload(preload, torque)

@dataclass(frozen=True)
class BoltGroupResult:
    bolt_forces_n: tuple
    max_force_n: Decimal

def bolted_joint_shear_group(*, bolt_positions_m: tuple, shear_force_x_n: object,
                             shear_force_y_n: object,
                             torque_n_m: object = 0) -> BoltGroupResult:
    """Fuerza por tornillo: cortante directo uniforme + torsor F_i = T·r_i/Σr² (2D,
    torsor perpendicular al plano, sin levantamento). Posiciones relativas al centroide
    del grupo como datos."""
    if not bolt_positions_m:
        raise _fail(ControlStatus.INVALID, "sin tornillos")
    ctx = make_context()
    positions = [(_dec(x, "x del tornillo"), _dec(y, "y del tornillo"))
                 for x, y in bolt_positions_m]
    fx = _dec(shear_force_x_n, "cortante x")
    fy = _dec(shear_force_y_n, "cortante y")
    torque = _dec(torque_n_m, "torsor")
    n_bolts = len(positions)
    sum_r2 = sum((ctx.add(ctx.multiply(x, x), ctx.multiply(y, y)) for x, y in positions), _D(0))
    if torque != 0 and sum_r2 == 0:
        raise _fail(ControlStatus.INVALID, "torsor con Σr² = 0 (todos en el centroide)")
    forces = []
    for x, y in positions:
        f_direct = (ctx.divide(fx, n_bolts), ctx.divide(fy, n_bolts))
        if torque != 0:
            f_torsion = (ctx.divide(ctx.minus(ctx.multiply(torque, y)), sum_r2),
                         ctx.divide(ctx.multiply(torque, x), sum_r2))
        else:
            f_torsion = (_D(0), _D(0))
        combined = (ctx.add(f_direct[0], f_torsion[0]), ctx.add(f_direct[1], f_torsion[1]))
        forces.append(decimal_sqrt(ctx.add(ctx.multiply(combined[0], combined[0]),
                                           ctx.multiply(combined[1], combined[1]))))
    return BoltGroupResult(tuple(forces), max(forces))

@dataclass(frozen=True)
class BoltTensionGroupResult:
    bolt_forces_n: tuple
    max_force_n: Decimal

def bolted_joint_tension_group(*, bolt_offsets_m: tuple, axial_force_n: object,
                               overturning_moment_n_m: object) -> BoltTensionGroupResult:
    """Tracción excéntrica en grupo de tornillos (eje y como brazo): F_i = P/n ± M·y_i/Σy².
    Levantamiento (F_i < 0) se devuelve tal cual: el modelo lineal no reparte tras despegar."""
    if not bolt_offsets_m:
        raise _fail(ControlStatus.INVALID, "sin tornillos")
    ctx = make_context()
    offs = [_dec(y, "offset del tornillo") for y in bolt_offsets_m]
    axial = _dec(axial_force_n, "carga axial")
    moment = _dec(overturning_moment_n_m, "momento de vuelco")
    sum_y2 = sum((ctx.multiply(y, y) for y in offs), _D(0))
    if moment != 0 and sum_y2 == 0:
        raise _fail(ControlStatus.INVALID, "momento con Σy² = 0")
    n_bolts = len(offs)
    forces = tuple(ctx.add(ctx.divide(axial, n_bolts),
                           ctx.divide(ctx.multiply(moment, y), sum_y2) if sum_y2 else _D(0))
                   for y in offs)
    return BoltTensionGroupResult(forces, max(forces))

def bolt_bearing_stress_pa(*, force_n: object, bolt_diameter_m: object,
                           plate_thickness_m: object) -> Decimal:
    """Tensión de contacto (bearing) tornillo-placa: σ = F/(d·t)."""
    force = _nonneg(force_n, "fuerza")
    diam = _pos(bolt_diameter_m, "diámetro del tornillo")
    thick = _pos(plate_thickness_m, "espesor de placa")
    ctx = make_context()
    return ctx.divide(force, ctx.multiply(diam, thick))

@dataclass(frozen=True)
class WeldGroupResult:
    perimeter_m: Decimal
    polar_moment_m4: Decimal
    direct_shear_pa: Decimal
    torsional_shear_pa: Decimal
    max_shear_pa: Decimal
    critical_point_m: tuple
    utilization: object  # Decimal si se da admisible; None en caso contrario

def weld_rectangular_group(*, width_m: object, depth_m: object, throat_m: object,
                           shear_force_n: object, in_plane_moment_n_m: object,
                           allowable_shear_pa: object = None) -> WeldGroupResult:
    """Grupo soldado rectangular cerrado (4 cordones) por el área de garganta.

    Lados b (x) × d (y), garganta ``throat_m`` (para cordón de lados iguales,
    g = 0,707·h; se da como dato). Cortante directo uniforme en el plano
    (dirección y) más cortante torsor por momento en el plano (M_z), con el
    momento polar de la garganta J = g·∫(x²+y²)ds sobre los 4 segmentos;
    resultante máxima en las 4 esquinas. Sin flexión fuera del plano ni
    reparto por rigidez (método simplificado declarado, tipo Shigley).
    """
    b = _pos(width_m, "ancho b")
    d = _pos(depth_m, "profundidad d")
    t = _pos(throat_m, "garganta g")
    force_y = _dec(shear_force_n, "cortante Vy")
    moment_z = _dec(in_plane_moment_n_m, "momento en el plano Mz")
    allow = _pos(allowable_shear_pa, "admisible") if allowable_shear_pa is not None else None
    ctx = make_context()
    perimeter = ctx.multiply(2, ctx.add(b, d))
    b2 = ctx.multiply(b, b)
    d2 = ctx.multiply(d, d)
    j_line = ctx.add(
        ctx.add(ctx.divide(ctx.multiply(b2, b), 6), ctx.divide(ctx.multiply(d2, d), 6)),
        ctx.add(ctx.divide(ctx.multiply(b, d2), 2),
                ctx.divide(ctx.multiply(b2, d), 2)))
    # ∫(x²+y²)ds por segmento: horizontales b³/6 + b·d²/2; verticales d³/6 + b²·d/2.
    j_polar = ctx.multiply(t, j_line)
    tau_direct = ctx.divide(force_y, ctx.multiply(t, perimeter))
    hb = ctx.divide(b, 2)
    hd = ctx.divide(d, 2)
    best = None
    for sx in (1, -1):
        for sy in (1, -1):
            x_c = ctx.multiply(hb, sx)
            y_c = ctx.multiply(hd, sy)
            tau_tx = ctx.divide(ctx.minus(ctx.multiply(moment_z, y_c)), j_polar)
            tau_ty = ctx.add(ctx.divide(ctx.multiply(moment_z, x_c), j_polar), tau_direct)
            res = decimal_sqrt(ctx.add(ctx.multiply(tau_tx, tau_tx),
                                         ctx.multiply(tau_ty, tau_ty)))
            if best is None or res > best[0]:
                tau_tors = decimal_sqrt(ctx.add(
                    ctx.multiply(ctx.divide(ctx.multiply(moment_z, x_c), j_polar),
                                 ctx.divide(ctx.multiply(moment_z, x_c), j_polar)),
                    ctx.multiply(ctx.divide(ctx.multiply(moment_z, y_c), j_polar),
                                 ctx.divide(ctx.multiply(moment_z, y_c), j_polar))))
                best = (res, tau_tors, (x_c, y_c))
    max_shear, tau_tors_crit, crit = best
    util = ctx.divide(max_shear, allow) if allow is not None else None
    return WeldGroupResult(perimeter, j_polar, tau_direct, tau_tors_crit,
                           max_shear, crit, util)

@dataclass(frozen=True)
class WeldBendingResult:
    throat_area_m2: Decimal
    section_modulus_x_m3: Decimal
    section_modulus_y_m3: Decimal
    max_tensile_stress_pa: Decimal
    max_compressive_stress_pa: Decimal
    critical_point_m: tuple
    utilization: object  # Decimal si se da admisible; None en caso contrario

def weld_rectangular_group_bending(*, width_m: object, depth_m: object,
                                   throat_m: object, axial_tension_n: object = _D(0),
                                   bending_moment_x_n_m: object = _D(0),
                                   bending_moment_y_n_m: object = _D(0),
                                   allowable_tensile_pa: object = None) -> WeldBendingResult:
    """Grupo soldado rectangular cerrado bajo axil y flexión fuera del plano.

    Tensión normal en la garganta σ(x,y) = P/A_g + Mx·y/(g·Ix) + My·x/(g·Iy),
    con A_g = g·perímetro e Ix = g·∫y²ds, Iy = g·∫x²ds sobre los 4 cordones
    (b × d, garganta g como dato). Máximos en las esquinas (σ lineal).
    Declarado: sin cortante directo en el plano (úsese
    ``weld_rectangular_group``) ni concentración en esquinas; método de la
    línea de garganta (primeros principios), no tabla de código.
    """
    b = _pos(width_m, "ancho b")
    d = _pos(depth_m, "profundidad d")
    t = _pos(throat_m, "garganta g")
    force_p = _dec(axial_tension_n, "tracción axial")
    moment_x = _dec(bending_moment_x_n_m, "momento Mx")
    moment_y = _dec(bending_moment_y_n_m, "momento My")
    allow = _pos(allowable_tensile_pa, "admisible") if allowable_tensile_pa is not None else None
    ctx = make_context()
    perimeter = ctx.multiply(2, ctx.add(b, d))
    throat_area = ctx.multiply(t, perimeter)
    b2 = ctx.multiply(b, b)
    d2 = ctx.multiply(d, d)
    # ∫y²ds: horizontales 2·b·(d/2)² = b·d²/2; verticales 2·d³/12 = d³/6.
    i_line_x = ctx.add(ctx.divide(ctx.multiply(b, d2), 2),
                       ctx.divide(ctx.multiply(d2, d), 6))
    i_line_y = ctx.add(ctx.divide(ctx.multiply(d, b2), 2),
                       ctx.divide(ctx.multiply(b2, b), 6))
    i_x = ctx.multiply(t, i_line_x)
    i_y = ctx.multiply(t, i_line_y)
    sigma_axial = ctx.divide(force_p, throat_area)
    hb = ctx.divide(b, 2)
    hd = ctx.divide(d, 2)
    best_max = None
    best_min = None
    for sx in (1, -1):
        for sy in (1, -1):
            x_c = ctx.multiply(hb, sx)
            y_c = ctx.multiply(hd, sy)
            sigma = ctx.add(
                ctx.add(sigma_axial, ctx.divide(ctx.multiply(moment_x, y_c), i_x)),
                ctx.divide(ctx.multiply(moment_y, x_c), i_y))
            if best_max is None or sigma > best_max[0]:
                best_max = (sigma, (x_c, y_c))
            if best_min is None or sigma < best_min[0]:
                best_min = (sigma, (x_c, y_c))
    max_tension, crit = best_max
    min_stress = best_min[0]
    util = ctx.divide(max_tension, allow) if allow is not None else None
    sec_x = ctx.divide(i_x, hd)
    sec_y = ctx.divide(i_y, hb)
    return WeldBendingResult(throat_area, sec_x, sec_y, max_tension,
                             min_stress, crit, util)

@dataclass(frozen=True)
class BoltPryingFlexibleResult:
    bolt_force_n: Decimal
    prying_force_n: Decimal
    contact_active: bool
    bolt_elongation_m: Decimal
    edge_deflection_m: Decimal

def bolted_joint_prying_flexible(*, external_load_per_bolt_n: object,
                                 bolt_stiffness_n_m: object,
                                 flange_youngs_modulus_pa: object,
                                 flange_width_m: object, flange_thickness_m: object,
                                 load_arm_b_m: object, prying_arm_a_m: object,
                                 stem_rotational_stiffness_n_m_rad: object
                                 ) -> BoltPryingFlexibleResult:
    """Fuerza de tornillo con palanca y brida flexible (modelo de viga declarado).

    Semibrida como viga Euler-Bernoulli de dos tramos (raíz en el vástago →
    tornillo a distancia b → borde a distancia a más): muelle del tornillo
    k_b en el nudo 1, rigidez rotacional de la raíz k_θ en el nudo 0 (ambas
    como datos) y contacto unilateral en el borde (v ≥ 0, conjunto activo).
    Sin contacto el tornillo carga P; con contacto tiende al factor rígido
    (a+b)/a según rigideces. Declarado: sin precarga en este modelo (úsese
    ``preloaded_bolted_joint`` para el reparto Φ sin palanca)."""
    load_p = _nonneg(external_load_per_bolt_n, "carga exterior por tornillo")
    k_bolt = _pos(bolt_stiffness_n_m, "rigidez del tornillo")
    e_mod = _pos(flange_youngs_modulus_pa, "módulo de la brida")
    width = _pos(flange_width_m, "ancho de brida tributario")
    thick = _pos(flange_thickness_m, "espesor de brida")
    arm_b = _pos(load_arm_b_m, "brazo b (tornillo-carga)")
    arm_a = _pos(prying_arm_a_m, "brazo a (tornillo-borde)")
    k_root = _pos(stem_rotational_stiffness_n_m_rad, "rigidez rotacional de raíz")
    ctx = make_context()
    inertia = ctx.divide(ctx.multiply(width, ctx.multiply(ctx.multiply(thick, thick), thick)), 12)
    ei = ctx.multiply(e_mod, inertia)
    stiff = [[_D(0)] * 6 for _ in range(6)]

    def add_beam(n1, n2, length):
        l2 = ctx.multiply(length, length)
        l3 = ctx.multiply(l2, length)
        ke = [[ctx.divide(ctx.multiply(12, ei), l3), ctx.divide(ctx.multiply(6, ei), l2),
               ctx.divide(ctx.multiply(-12, ei), l3), ctx.divide(ctx.multiply(6, ei), l2)],
              [ctx.divide(ctx.multiply(6, ei), l2), ctx.divide(ctx.multiply(4, ei), length),
               ctx.divide(ctx.multiply(-6, ei), l2), ctx.divide(ctx.multiply(2, ei), length)],
              [ctx.divide(ctx.multiply(-12, ei), l3), ctx.divide(ctx.multiply(-6, ei), l2),
               ctx.divide(ctx.multiply(12, ei), l3), ctx.divide(ctx.multiply(-6, ei), l2)],
              [ctx.divide(ctx.multiply(6, ei), l2), ctx.divide(ctx.multiply(2, ei), length),
               ctx.divide(ctx.multiply(-6, ei), l2), ctx.divide(ctx.multiply(4, ei), length)]]
        dofs = [2 * n1, 2 * n1 + 1, 2 * n2, 2 * n2 + 1]
        for a in range(4):
            for b in range(4):
                stiff[dofs[a]][dofs[b]] = ctx.add(stiff[dofs[a]][dofs[b]], ke[a][b])

    add_beam(0, 1, arm_b)
    add_beam(1, 2, arm_a)
    stiff[2][2] = ctx.add(stiff[2][2], k_bolt)
    stiff[1][1] = ctx.add(stiff[1][1], k_root)
    rhs = [load_p, _D(0), _D(0), _D(0), _D(0), _D(0)]

    def solve_with(fixed):
        free = [d for d in range(6) if d not in fixed]
        sub = [[stiff[i][j] for j in free] for i in free]
        sol = _solve(sub, [rhs[i] for i in free], ctx)
        u = [_D(0)] * 6
        for dof, val in zip(free, sol):
            u[dof] = val
        return u

    u_free = solve_with(set())
    if u_free[4] >= 0:
        bolt_force = ctx.multiply(k_bolt, u_free[2])
        return BoltPryingFlexibleResult(bolt_force, _D(0), False,
                                        u_free[2], u_free[4])
    u = solve_with({4})
    bolt_force = ctx.multiply(k_bolt, u[2])
    prying = ctx.subtract(bolt_force, load_p)
    return BoltPryingFlexibleResult(bolt_force, prying, True, u[2], _D(0))

@dataclass(frozen=True)
class BoltPryingResult:
    external_forces_n: tuple
    bolt_forces_n: tuple
    prying_forces_n: tuple
    max_bolt_force_n: Decimal

def bolted_joint_prying(*, bolt_offsets_m: tuple, axial_force_n: object,
                        overturning_moment_n_m: object, prying_arm_a_m: object,
                        load_arm_b_m: object) -> BoltPryingResult:
    """Fuerza en tornillos con efecto palanca (prying) simplificado de placa rígida.

    Reparto rígido F_ext,i = F/n + M·y_i/Σy² (como ``bolted_joint_tension_group``);
    en el lado traccionado, el equilibrio de la placa hasta el contacto en el
    borde (a = distancia tornillo→borde, b = tornillo→línea de carga) amplifica
    el tornillo por (a+b)/a y la diferencia es la fuerza de palanca; en
    compresión no hay palanca. Declarado: placa rígida y contacto en el borde
    (sin flexibilidad de brida tipo Shigley ni precarga)."""
    if not bolt_offsets_m:
        raise _fail(ControlStatus.INVALID, "sin tornillos")
    ctx = make_context()
    arm_a = _pos(prying_arm_a_m, "brazo a (tornillo-borde)")
    arm_b = _nonneg(load_arm_b_m, "brazo b (tornillo-carga)")
    offs = [_dec(y, "offset del tornillo") for y in bolt_offsets_m]
    axial = _dec(axial_force_n, "carga axial")
    moment = _dec(overturning_moment_n_m, "momento de vuelco")
    sum_y2 = sum((ctx.multiply(y, y) for y in offs), _D(0))
    if moment != 0 and sum_y2 == 0:
        raise _fail(ControlStatus.INVALID, "momento con Σy² = 0")
    factor = ctx.divide(ctx.add(arm_a, arm_b), arm_a)
    externals = []
    bolt_forces = []
    prying = []
    for y in offs:
        f_ext = ctx.add(ctx.divide(axial, len(offs)),
                        ctx.divide(ctx.multiply(moment, y), sum_y2) if sum_y2 else _D(0))
        if f_ext > 0:
            f_bolt = ctx.multiply(f_ext, factor)
        else:
            f_bolt = f_ext
        externals.append(f_ext)
        bolt_forces.append(f_bolt)
        prying.append(ctx.subtract(f_bolt, f_ext))
    return BoltPryingResult(tuple(externals), tuple(bolt_forces),
                            tuple(prying), max(bolt_forces))

@dataclass(frozen=True)
class PreloadedJointResult:
    external_forces_n: tuple
    bolt_forces_total_n: tuple
    clamp_forces_n: tuple
    max_bolt_force_n: Decimal
    min_clamp_force_n: Decimal
    separated: bool
    proof_utilization: object  # Decimal si se da proof_force_n; None en caso contrario

def preloaded_bolted_joint(*, bolt_offsets_m: tuple, axial_force_n: object,
                           overturning_moment_n_m: object, stiffness_ratio: object,
                           preload_force_n: object = None,
                           tightening_torque_n_m: object = None,
                           nominal_diameter_m: object = None,
                           nut_factor_k: object = _D("0.2"),
                           proof_force_n: object = None) -> PreloadedJointResult:
    """Junta atornillada pretensada con tracción axial y momento de vuelco.

    Reparación rígida de placa (como ``bolted_joint_tension_group``) combinada
    con el reparto de rigideces de Shigley: con Φ = kb/(kb+km) como dato
    (0<Φ<1), la carga exterior por tornillo F_ext_i = F/n + M·y_i/Σy² eleva la
    fuerza en el tornillo a Fpre + Φ·F_ext_i y reduce el apriete a
    Fpre − (1−Φ)·F_ext_i; hay separación local si el apriete se anula.
    La precarga se da directa o vía par con ``bolt_preload`` (exactamente una
    ruta). Sin efecto palanca (prying) — declarado: Φ constante y placa rígida.
    """
    if not bolt_offsets_m:
        raise _fail(ControlStatus.INVALID, "sin tornillos")
    if (preload_force_n is None) == (tightening_torque_n_m is None):
        raise _fail(ControlStatus.INVALID, "dé exactamente uno: precarga o par de apriete")
    ctx = make_context()
    phi = _dec(stiffness_ratio, "factor Φ")
    if not (0 < phi < 1):
        raise _fail(ControlStatus.INVALID, "Φ debe estar en (0, 1)")
    if preload_force_n is not None:
        preload = _nonneg(preload_force_n, "precarga por tornillo")
    else:
        if nominal_diameter_m is None:
            raise _fail(ControlStatus.INVALID,
                        "diámetro nominal requerido para precarga por par")
        bp = bolt_preload(tightening_torque_n_m=tightening_torque_n_m,
                          nominal_diameter_m=nominal_diameter_m,
                          nut_factor_k=nut_factor_k)
        preload = bp.preload_n
    proof = _pos(proof_force_n, "carga de prueba del tornillo") \
        if proof_force_n is not None else None
    offs = [_dec(y, "offset del tornillo") for y in bolt_offsets_m]
    axial = _dec(axial_force_n, "carga axial")
    moment = _dec(overturning_moment_n_m, "momento de vuelco")
    sum_y2 = sum((ctx.multiply(y, y) for y in offs), _D(0))
    if moment != 0 and sum_y2 == 0:
        raise _fail(ControlStatus.INVALID, "momento con Σy² = 0")
    n_bolts = len(offs)
    one_minus_phi = ctx.subtract(1, phi)
    externals = []
    bolt_forces = []
    clamp_forces = []
    for y in offs:
        f_ext = ctx.add(ctx.divide(axial, n_bolts),
                        ctx.divide(ctx.multiply(moment, y), sum_y2) if sum_y2 else _D(0))
        externals.append(f_ext)
        bolt_forces.append(ctx.add(preload, ctx.multiply(phi, f_ext)))
        clamp_forces.append(ctx.subtract(preload, ctx.multiply(one_minus_phi, f_ext)))
    max_bolt = max(bolt_forces)
    min_clamp = min(clamp_forces)
    util = ctx.divide(max_bolt, proof) if proof is not None else None
    return PreloadedJointResult(tuple(externals), tuple(bolt_forces),
                                tuple(clamp_forces), max_bolt, min_clamp,
                                min_clamp <= 0, util)
