"""FEM estructural: barras, vigas, triangulos, cuadros, placa, porticos y celosias.

Capa 255: modulo extraido de advanced_orbit.py por tema (ver AGENTS.md, Module organization).
"""

from __future__ import annotations

from academic_core.domain.circuits.control.errors import ControlStatus
from academic_core.domain.circuits.math import decimal_sqrt, make_context
from dataclasses import dataclass
from decimal import Decimal
from .fem_solids import _solve_linear_float
from .orbit_common import _D, _dec, _fail, _norm, _pos, _solve, _vec3


@dataclass(frozen=True)
class FemBarResult:
    """Resultado FEM de barra axial 1D: desplazamientos nodales, fuerza y tensión por
    elemento, reacciones en apoyos. Unidades SI (m, N, Pa)."""
    displacements_m: tuple
    element_forces_n: tuple
    element_stresses_pa: tuple
    reactions_n: tuple

def fem_bar_analysis(*, elements: tuple, nodal_forces_n: tuple,
                     fixed_nodes: tuple = ()) -> FemBarResult:
    """FEM de barra axial de 1D (elementos entre nodos consecutivos 0..N).

    Cada elemento es (E_Pa, A_m2, L_m). ``nodal_forces_n`` tiene N+1 entradas (N =
    número de elementos); ``fixed_nodes`` son los nodos con desplazamiento nulo.
    Matriz de rigidez por ensamblaje (k = EA/L), resuelta en Decimal."""
    if not elements:
        raise _fail(ControlStatus.INVALID, "se necesita al menos un elemento")
    n_nodes = len(elements) + 1
    if len(nodal_forces_n) != n_nodes:
        raise _fail(ControlStatus.INVALID, "un valor de fuerza por nodo")
    ctx = make_context()
    elems = []
    for e_mod_raw, area_raw, len_raw in elements:
        elems.append((_pos(e_mod_raw, "E del elemento"), _pos(area_raw, "A del elemento"),
                      _pos(len_raw, "L del elemento")))
    forces = [_dec(f, "fuerza nodal") for f in nodal_forces_n]
    fixed = set()
    for node in fixed_nodes:
        if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes):
            raise _fail(ControlStatus.INVALID, f"nodo fijo fuera de rango: {node}")
        fixed.add(node)
    stiff = [[_D(0)] * n_nodes for _ in range(n_nodes)]
    for idx, (e_mod, area, length) in enumerate(elems):
        k = ctx.divide(ctx.multiply(e_mod, area), length)
        stiff[idx][idx] = ctx.add(stiff[idx][idx], k)
        stiff[idx + 1][idx + 1] = ctx.add(stiff[idx + 1][idx + 1], k)
        stiff[idx][idx + 1] = ctx.subtract(stiff[idx][idx + 1], k)
        stiff[idx + 1][idx] = ctx.subtract(stiff[idx + 1][idx], k)
    free = [i for i in range(n_nodes) if i not in fixed]
    disp = [_D(0)] * n_nodes
    if free:
        sub = [[stiff[i][j] for j in free] for i in free]
        rhs = [forces[i] for i in free]
        sol = _solve(sub, rhs, ctx)
        for node, val in zip(free, sol):
            disp[node] = val
    elem_forces = []
    elem_stresses = []
    for idx, (e_mod, area, length) in enumerate(elems):
        delta = ctx.subtract(disp[idx + 1], disp[idx])
        force = ctx.multiply(ctx.divide(ctx.multiply(e_mod, area), length), delta)
        elem_forces.append(force)
        elem_stresses.append(ctx.divide(force, area))
    reactions = []
    for node in range(n_nodes):
        reactions.append(ctx.subtract(
            sum((ctx.multiply(stiff[node][j], disp[j]) for j in range(n_nodes)), _D(0)),
            forces[node]))
    return FemBarResult(tuple(disp), tuple(elem_forces), tuple(elem_stresses),
                        tuple(reactions))

@dataclass(frozen=True)
class FemBeamResult:
    displacements_m: tuple
    rotations_rad: tuple
    element_end_moments_n_m: tuple
    reactions: tuple

def fem_beam_analysis(*, elements: tuple, nodal_loads: tuple,
                      supports: tuple, extreme_fiber_m: object = None,
                      element_uniform_loads_n_m: tuple = ()) -> FemBeamResult:
    """FEM de viga de Euler-Bernoulli con cargas nodales.

    Elementos (E_Pa, I_m4, L_m) entre nodos consecutivos; ``nodal_loads`` son pares
    (Fy_N, M_N·m) por nodo (v positiva hacia arriba, θ = dv/dx, momento conjugado a θ);
    ``supports`` son pares (fix_v, fix_theta) booleanos por nodo. Sin carga distribuida
    (limitación declarada: usar mallas finas o cargas equivalentes del usuario)."""
    if not elements:
        raise _fail(ControlStatus.INVALID, "se necesita al menos un elemento")
    n_nodes = len(elements) + 1
    if len(nodal_loads) != n_nodes or len(supports) != n_nodes:
        raise _fail(ControlStatus.INVALID, "un apoyo y una carga por nodo")
    ctx = make_context()
    elems = [(_pos(e, "E"), _pos(i_m4, "I"), _pos(l, "L")) for e, i_m4, l in elements]
    loads = [(_dec(fy, "carga Fy"), _dec(m, "momento nodal")) for fy, m in nodal_loads]
    for fix_v, fix_t in supports:
        if not isinstance(fix_v, bool) or not isinstance(fix_t, bool):
            raise _fail(ControlStatus.INVALID, "apoyos: pares de booleanos (fix_v, fix_theta)")
    ndof = 2 * n_nodes
    stiff = [[_D(0)] * ndof for _ in range(ndof)]
    for idx, (e_mod, inertia, length) in enumerate(elems):
        b = 0
        dofs = (2 * idx, 2 * idx + 1, 2 * idx + 2, 2 * idx + 3)
        ei = ctx.multiply(e_mod, inertia)
        l2 = ctx.multiply(length, length)
        l3 = ctx.multiply(l2, length)
        ke = [[ctx.divide(ctx.multiply(12, ei), l3),
               ctx.divide(ctx.multiply(6, ei), l2),
               ctx.divide(ctx.multiply(-12, ei), l3),
               ctx.divide(ctx.multiply(6, ei), l2)],
              [ctx.divide(ctx.multiply(6, ei), l2),
               ctx.divide(ctx.multiply(4, ei), length),
               ctx.divide(ctx.multiply(-6, ei), l2),
               ctx.divide(ctx.multiply(2, ei), length)],
              [ctx.divide(ctx.multiply(-12, ei), l3),
               ctx.divide(ctx.multiply(-6, ei), l2),
               ctx.divide(ctx.multiply(12, ei), l3),
               ctx.divide(ctx.multiply(-6, ei), l2)],
              [ctx.divide(ctx.multiply(6, ei), l2),
               ctx.divide(ctx.multiply(2, ei), length),
               ctx.divide(ctx.multiply(-6, ei), l2),
               ctx.divide(ctx.multiply(4, ei), length)]]
        for a in range(4):
            for bb in range(4):
                stiff[dofs[a]][dofs[bb]] = ctx.add(stiff[dofs[a]][dofs[bb]], ke[a][bb])
    rhs_all = []
    for fy, m in loads:
        rhs_all.extend([fy, m])
    if element_uniform_loads_n_m:
        if len(element_uniform_loads_n_m) != len(elems):
            raise _fail(ControlStatus.INVALID, "una carga uniforme por elemento")
        for idx, q_raw in enumerate(element_uniform_loads_n_m):
            q_load = _dec(q_raw, "carga uniforme")
            length = elems[idx][2]
            f_eq = [ctx.divide(ctx.multiply(q_load, length), 2),
                    ctx.divide(ctx.multiply(q_load, ctx.multiply(length, length)), 12),
                    ctx.divide(ctx.multiply(q_load, length), 2),
                    ctx.minus(ctx.divide(ctx.multiply(q_load, ctx.multiply(length, length)), 12))]
            for a in range(4):
                rhs_all[2 * idx + a] = ctx.add(rhs_all[2 * idx + a], f_eq[a])
    fixed = set()
    for node, (fix_v, fix_t) in enumerate(supports):
        if fix_v:
            fixed.add(2 * node)
        if fix_t:
            fixed.add(2 * node + 1)
    free = [d for d in range(ndof) if d not in fixed]
    disp = [_D(0)] * ndof
    if free:
        sub = [[stiff[i][j] for j in free] for i in free]
        sol = _solve(sub, [rhs_all[i] for i in free], ctx)
        for dof, val in zip(free, sol):
            disp[dof] = val
    reactions = tuple(
        ctx.subtract(sum((ctx.multiply(stiff[d][j], disp[j]) for j in range(ndof)), _D(0)),
                     rhs_all[d]) for d in range(ndof))
    end_moments = []
    for idx, (e_mod, inertia, length) in enumerate(elems):
        dofs = (2 * idx, 2 * idx + 1, 2 * idx + 2, 2 * idx + 3)
        local = [disp[d] for d in dofs]
        ei = ctx.multiply(e_mod, inertia)
        l2 = ctx.multiply(length, length)
        l3 = ctx.multiply(l2, length)
        ke_row_start = [ctx.divide(ctx.multiply(6, ei), l2),
                        ctx.divide(ctx.multiply(4, ei), length),
                        ctx.divide(ctx.multiply(-6, ei), l2),
                        ctx.divide(ctx.multiply(2, ei), length)]
        ke_row_end = [ctx.divide(ctx.multiply(6, ei), l2),
                      ctx.divide(ctx.multiply(2, ei), length),
                      ctx.divide(ctx.multiply(-6, ei), l2),
                      ctx.divide(ctx.multiply(4, ei), length)]
        m_start = sum((ctx.multiply(ke_row_start[k], local[k]) for k in range(4)), _D(0))
        m_end = sum((ctx.multiply(ke_row_end[k], local[k]) for k in range(4)), _D(0))
        if element_uniform_loads_n_m:
            q_load = _dec(element_uniform_loads_n_m[idx], "carga uniforme")
            ql2_12 = ctx.divide(ctx.multiply(q_load, l2), 12)
            m_start = ctx.subtract(m_start, ql2_12)
            m_end = ctx.add(m_end, ql2_12)
        end_moments.append((m_start, m_end))
    return FemBeamResult(
        tuple(disp[0::2]), tuple(disp[1::2]), tuple(end_moments), reactions)

def beam_max_bending_stress_pa(result: FemBeamResult, *, extreme_fiber_m: object,
                               inertia_m4: object) -> Decimal:
    """Tensión flectora máxima en extremos de elemento: σ = |M|·c/I (con M de FEM)."""
    c_fiber = _pos(extreme_fiber_m, "fibra extrema c")
    inertia = _pos(inertia_m4, "inercia I")
    ctx = make_context()
    moments = [ctx.abs(m) for pair in result.element_end_moments_n_m for m in pair]
    if not moments:
        raise _fail(ControlStatus.INVALID, "sin momentos en el resultado")
    return ctx.divide(ctx.multiply(max(moments), c_fiber), inertia)

@dataclass(frozen=True)
class FemTriangleResult:
    displacements_m: tuple
    element_stresses_pa: tuple
    reactions_n: tuple

def fem_triangles_plane_stress(*, nodes: tuple, elements: tuple, thickness_m: object,
                               youngs_modulus_pa: object, poisson_ratio: object,
                               nodal_forces_n: tuple,
                               fixed_nodes: tuple = (),
                               fixed_dofs: tuple = ()) -> FemTriangleResult:
    """FEM 2D de tensiones planas con triángulos CST (3 nodos).

    ``nodes``: pares (x,y) en metros. ``elements``: ternas de índices de nodo.
    ``nodal_forces_n``: pares (Fx,Fy) por nodo. ``fixed_nodes``: nodos totalmente
    fijos. Material único (E, ν) para toda la malla. Tensión constante por elemento."""
    if not nodes or not elements:
        raise _fail(ControlStatus.INVALID, "sin nodos o sin elementos")
    thick = _pos(thickness_m, "espesor")
    e_mod = _pos(youngs_modulus_pa, "módulo de Young")
    nu = _dec(poisson_ratio, "coeficiente de Poisson")
    if not (-1 < nu < _D("0.5")):
        raise _fail(ControlStatus.INVALID, "ν debe estar en (−1, 0.5)")
    n_nodes = len(nodes)
    if len(nodal_forces_n) != n_nodes:
        raise _fail(ControlStatus.INVALID, "una fuerza por nodo")
    pts = [_vec2_dec(p) for p in nodes]
    ctx = make_context()
    denom = ctx.subtract(1, ctx.multiply(nu, nu))
    dmat = [[ctx.divide(e_mod, denom), ctx.divide(ctx.multiply(e_mod, nu), denom), _D(0)],
            [ctx.divide(ctx.multiply(e_mod, nu), denom), ctx.divide(e_mod, denom), _D(0)],
            [_D(0), _D(0), ctx.divide(ctx.multiply(e_mod, ctx.subtract(1, nu)), ctx.multiply(2, denom))]]
    ndof = 2 * n_nodes
    stiff = [[_D(0)] * ndof for _ in range(ndof)]
    elem_data = []
    for tri in elements:
        if len(tri) != 3:
            raise _fail(ControlStatus.INVALID, "elemento triangular de 3 nodos")
        idx = []
        for node in tri:
            if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes):
                raise _fail(ControlStatus.INVALID, f"nodo de elemento fuera de rango: {node}")
            idx.append(node)
        (x1, y1), (x2, y2), (x3, y3) = pts[idx[0]], pts[idx[1]], pts[idx[2]]
        two_a = ctx.subtract(ctx.add(ctx.multiply(x2, y3), ctx.add(ctx.multiply(x3, y1), ctx.multiply(x1, y2))),
                             ctx.add(ctx.multiply(x3, y2), ctx.add(ctx.multiply(x1, y3), ctx.multiply(x2, y1))))
        if two_a == 0:
            raise _fail(ControlStatus.INVALID, "elemento degenerado (área 0)")
        # b_i, c_i del CST: b1=y2-y3, b2=y3-y1, b3=y1-y2 (cíclico con x).
        b = (ctx.subtract(y2, y3), ctx.subtract(y3, y1), ctx.subtract(y1, y2))
        cvec = (ctx.subtract(x3, x2), ctx.subtract(x1, x3), ctx.subtract(x2, x1))
        area = ctx.divide(ctx.abs(two_a), 2)
        bmat = [[_D(0)] * 6 for _ in range(3)]
        for k in range(3):
            bmat[0][2 * k] = ctx.divide(b[k], two_a)
            bmat[1][2 * k + 1] = ctx.divide(cvec[k], two_a)
            bmat[2][2 * k] = ctx.divide(cvec[k], two_a)
            bmat[2][2 * k + 1] = ctx.divide(b[k], two_a)
        ke = [[_D(0)] * 6 for _ in range(6)]
        for a in range(6):
            for bb in range(6):
                acc = _D(0)
                for i in range(3):
                    for j in range(3):
                        acc = ctx.add(acc, ctx.multiply(ctx.multiply(bmat[i][a], dmat[i][j]),
                                                        bmat[j][bb]))
                ke[a][bb] = ctx.multiply(ctx.multiply(thick, area), acc)
        dofs = []
        for node in idx:
            dofs.extend([2 * node, 2 * node + 1])
        for a in range(6):
            for bb in range(6):
                stiff[dofs[a]][dofs[bb]] = ctx.add(stiff[dofs[a]][dofs[bb]], ke[a][bb])
        elem_data.append((idx, bmat, dofs))
    rhs_all = []
    for fx_raw, fy_raw in nodal_forces_n:
        rhs_all.extend([_dec(fx_raw, "Fx"), _dec(fy_raw, "Fy")])
    fixed = set()
    for node in fixed_nodes:
        if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes):
            raise _fail(ControlStatus.INVALID, f"nodo fijo fuera de rango: {node}")
        fixed.update([2 * node, 2 * node + 1])
    for node, dof in fixed_dofs:
        if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes) \
                or dof not in (0, 1):
            raise _fail(ControlStatus.INVALID, f"grado fijo fuera de rango: {(node, dof)}")
        fixed.add(2 * node + dof)
    free = [d for d in range(ndof) if d not in fixed]
    disp = [_D(0)] * ndof
    if free:
        sub = [[stiff[i][j] for j in free] for i in free]
        sol = _solve(sub, [rhs_all[i] for i in free], ctx)
        for dof, val in zip(free, sol):
            disp[dof] = val
    stresses = []
    for _idx, bmat, dofs in elem_data:
        local = [disp[d] for d in dofs]
        strain = [sum((ctx.multiply(bmat[i][k], local[k]) for k in range(6)), _D(0))
                  for i in range(3)]
        stress = [sum((ctx.multiply(dmat[i][j], strain[j]) for j in range(3)), _D(0))
                  for i in range(3)]
        stresses.append(tuple(stress))
    reactions = tuple(
        ctx.subtract(sum((ctx.multiply(stiff[d][j], disp[j]) for j in range(ndof)), _D(0)),
                     rhs_all[d]) for d in range(ndof))
    disp_pairs = tuple((disp[2 * i], disp[2 * i + 1]) for i in range(n_nodes))
    return FemTriangleResult(disp_pairs, tuple(stresses), reactions)

def _vec2_dec(value: object) -> tuple:
    v = tuple(_dec(x, "coordenada") for x in value)
    if len(v) != 2:
        raise _fail(ControlStatus.INVALID, "nodo: 2 coordenadas")
    return v

@dataclass(frozen=True)
class FemQuadResult:
    displacements_m: tuple
    element_stresses_pa: tuple
    reactions_n: tuple

def fem_quads_plane_stress(*, nodes: tuple, elements: tuple, thickness_m: object,
                           youngs_modulus_pa: object, poisson_ratio: object,
                           nodal_forces_n: tuple,
                           fixed_nodes: tuple = (),
                           fixed_dofs: tuple = ()) -> FemQuadResult:
    """FEM 2D de tensiones planas con cuadriláteros Q4 bilineales (Gauss 2×2).

    Nodos y elementos en orden antihorario local (−1,−1),(1,−1),(1,1),(−1,1).
    Tensiones recuperadas en el centroide del elemento. Resto de convenciones como
    en ``fem_triangles_plane_stress``."""
    if not nodes or not elements:
        raise _fail(ControlStatus.INVALID, "sin nodos o sin elementos")
    thick = _pos(thickness_m, "espesor")
    e_mod = _pos(youngs_modulus_pa, "módulo de Young")
    nu = _dec(poisson_ratio, "coeficiente de Poisson")
    if not (-1 < nu < _D("0.5")):
        raise _fail(ControlStatus.INVALID, "ν debe estar en (−1, 0.5)")
    n_nodes = len(nodes)
    if len(nodal_forces_n) != n_nodes:
        raise _fail(ControlStatus.INVALID, "una fuerza por nodo")
    pts = [_vec2_dec(p) for p in nodes]
    ctx = make_context()
    denom = ctx.subtract(1, ctx.multiply(nu, nu))
    dmat = [[ctx.divide(e_mod, denom), ctx.divide(ctx.multiply(e_mod, nu), denom), _D(0)],
            [ctx.divide(ctx.multiply(e_mod, nu), denom), ctx.divide(e_mod, denom), _D(0)],
            [_D(0), _D(0), ctx.divide(ctx.multiply(e_mod, ctx.subtract(1, nu)), ctx.multiply(2, denom))]]
    ndof = 2 * n_nodes
    stiff = [[_D(0)] * ndof for _ in range(ndof)]
    gauss = ctx.divide(1, decimal_sqrt(3))
    gauss_pts = [(ctx.minus(gauss), ctx.minus(gauss)), (gauss, ctx.minus(gauss)),
                 (gauss, gauss), (ctx.minus(gauss), gauss)]
    corners = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    elem_data = []
    for quad in elements:
        if len(quad) != 4:
            raise _fail(ControlStatus.INVALID, "elemento cuadrilátero de 4 nodos")
        idx = []
        for node in quad:
            if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes):
                raise _fail(ControlStatus.INVALID, f"nodo de elemento fuera de rango: {node}")
            idx.append(node)
        coords = [pts[i] for i in idx]
        dofs = []
        for node in idx:
            dofs.extend([2 * node, 2 * node + 1])
        ke = [[_D(0)] * 8 for _ in range(8)]

        def b_at(xi, eta, coords=coords):
            dn_dxi, dn_deta = [], []
            for sx, sy in corners:
                dn_dxi.append(ctx.multiply(_D("0.25") * sx, ctx.add(1, ctx.multiply(sy, eta))))
                dn_deta.append(ctx.multiply(_D("0.25") * sy, ctx.add(1, ctx.multiply(sx, xi))))
            dx_dxi = sum((ctx.multiply(dn_dxi[k], coords[k][0]) for k in range(4)), _D(0))
            dy_dxi = sum((ctx.multiply(dn_dxi[k], coords[k][1]) for k in range(4)), _D(0))
            dx_deta = sum((ctx.multiply(dn_deta[k], coords[k][0]) for k in range(4)), _D(0))
            dy_deta = sum((ctx.multiply(dn_deta[k], coords[k][1]) for k in range(4)), _D(0))
            det = ctx.subtract(ctx.multiply(dx_dxi, dy_deta), ctx.multiply(dy_dxi, dx_deta))
            if det == 0:
                raise _fail(ControlStatus.INVALID, "elemento degenerado (Jacobiano 0)")
            bmat = [[_D(0)] * 8 for _ in range(3)]
            for k in range(4):
                dn_dx = ctx.divide(ctx.subtract(ctx.multiply(dy_deta, dn_dxi[k]),
                                                ctx.multiply(dy_dxi, dn_deta[k])), det)
                dn_dy = ctx.divide(ctx.subtract(ctx.multiply(dx_dxi, dn_deta[k]),
                                                ctx.multiply(dx_deta, dn_dxi[k])), det)
                bmat[0][2 * k] = dn_dx
                bmat[1][2 * k + 1] = dn_dy
                bmat[2][2 * k] = dn_dy
                bmat[2][2 * k + 1] = dn_dx
            return bmat, ctx.abs(det)

        for xi, eta in gauss_pts:
            bmat, detj = b_at(xi, eta, coords)
            for a in range(8):
                for bb in range(8):
                    acc = _D(0)
                    for i in range(3):
                        for j in range(3):
                            acc = ctx.add(acc, ctx.multiply(ctx.multiply(bmat[i][a], dmat[i][j]),
                                                            bmat[j][bb]))
                    ke[a][bb] = ctx.add(ke[a][bb], ctx.multiply(ctx.multiply(thick, detj), acc))
        for a in range(8):
            for bb in range(8):
                stiff[dofs[a]][dofs[bb]] = ctx.add(stiff[dofs[a]][dofs[bb]], ke[a][bb])
        elem_data.append((dofs, b_at, coords))
    rhs_all = []
    for fx_raw, fy_raw in nodal_forces_n:
        rhs_all.extend([_dec(fx_raw, "Fx"), _dec(fy_raw, "Fy")])
    fixed = set()
    for node in fixed_nodes:
        if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes):
            raise _fail(ControlStatus.INVALID, f"nodo fijo fuera de rango: {node}")
        fixed.update([2 * node, 2 * node + 1])
    for node, dof in fixed_dofs:
        if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes) \
                or dof not in (0, 1):
            raise _fail(ControlStatus.INVALID, f"grado fijo fuera de rango: {(node, dof)}")
        fixed.add(2 * node + dof)
    free = [d for d in range(ndof) if d not in fixed]
    disp = [_D(0)] * ndof
    if free:
        sub = [[stiff[i][j] for j in free] for i in free]
        sol = _solve(sub, [rhs_all[i] for i in free], ctx)
        for dof, val in zip(free, sol):
            disp[dof] = val
    stresses = []
    for dofs, b_at, coords in elem_data:
        bmat, _detj = b_at(_D(0), _D(0), coords)
        local = [disp[d] for d in dofs]
        strain = [sum((ctx.multiply(bmat[i][k], local[k]) for k in range(8)), _D(0))
                  for i in range(3)]
        stresses.append(tuple(
            sum((ctx.multiply(dmat[i][j], strain[j]) for j in range(3)), _D(0))
            for i in range(3)))
    reactions = tuple(
        ctx.subtract(sum((ctx.multiply(stiff[d][j], disp[j]) for j in range(ndof)), _D(0)),
                     rhs_all[d]) for d in range(ndof))
    disp_pairs = tuple((disp[2 * i], disp[2 * i + 1]) for i in range(n_nodes))
    return FemQuadResult(disp_pairs, tuple(stresses), reactions)

@dataclass(frozen=True)
class FemPlateResult:
    """Placa Mindlin: desplazamientos (w, φx, φy) por nodo, momentos (Mx, My, Mxy) en el
    centroide por elemento (N·m/m) y reacciones por GDL."""
    displacements: tuple
    element_moments_n_m_m: tuple
    reactions_n: tuple

def fem_plate_mindlin(*, nodes: tuple, elements: tuple, thickness_m: object,
                      youngs_modulus_pa: object, poisson_ratio: object,
                      nodal_loads: tuple, uniform_pressure_pa: object = 0,
                      shear_correction_factor: object = _D("0.8333333333333333"),
                      fixed_nodes: tuple = (),
                      fixed_dofs: tuple = ()) -> FemPlateResult:
    """Placa fina de Mindlin (Q4 bilineal, 3 GDL/nodo: w, φx, φy; u=−z·φx, v=−z·φy).

    Flexión con Gauss 2×2 y cortante transversal con integración reducida (1 punto)
    anti-bloqueo. Presión uniforme (positiva en +w) por cargas consistentes ∫N·q.
    Sin inercia ni cortante de membrana (placa pura, declarado)."""
    if not nodes or not elements:
        raise _fail(ControlStatus.INVALID, "sin nodos o sin elementos")
    thick = _pos(thickness_m, "espesor")
    e_mod = _pos(youngs_modulus_pa, "módulo de Young")
    nu = _dec(poisson_ratio, "coeficiente de Poisson")
    if not (-1 < nu < _D("0.5")):
        raise _fail(ControlStatus.INVALID, "ν debe estar en (−1, 0.5)")
    ks = _dec(shear_correction_factor, "factor de corrección a cortante")
    if not (0 < ks <= 1):
        raise _fail(ControlStatus.INVALID, "ks en (0, 1]")
    pressure = _dec(uniform_pressure_pa, "presión uniforme")
    n_nodes = len(nodes)
    if len(nodal_loads) != n_nodes:
        raise _fail(ControlStatus.INVALID, "una carga por nodo")
    pts = [_vec2_dec(p) for p in nodes]
    ctx = make_context()
    d_bend = ctx.divide(ctx.multiply(e_mod, ctx.power(thick, 3)),
                        ctx.multiply(12, ctx.subtract(1, ctx.multiply(nu, nu))))
    db = [[d_bend, ctx.multiply(d_bend, nu), _D(0)],
          [ctx.multiply(d_bend, nu), d_bend, _D(0)],
          [_D(0), _D(0), ctx.multiply(d_bend, ctx.divide(ctx.subtract(1, nu), 2))]]
    g_shear = ctx.divide(e_mod, ctx.multiply(2, ctx.add(1, nu)))
    dshear = ctx.multiply(ctx.multiply(ks, g_shear), thick)
    ndof = 3 * n_nodes
    stiff = [[_D(0)] * ndof for _ in range(ndof)]
    rhs_all = [_D(0)] * ndof
    for node, loads_triple in enumerate(nodal_loads):
        fz, mx, my = loads_triple
        rhs_all[3 * node] = ctx.add(rhs_all[3 * node], _dec(fz, "Fz nodal"))
        rhs_all[3 * node + 1] = ctx.add(rhs_all[3 * node + 1], _dec(mx, "Mx nodal"))
        rhs_all[3 * node + 2] = ctx.add(rhs_all[3 * node + 2], _dec(my, "My nodal"))
    gauss = ctx.divide(1, decimal_sqrt(3))
    gauss_pts = [(ctx.minus(gauss), ctx.minus(gauss)), (gauss, ctx.minus(gauss)),
                 (gauss, gauss), (ctx.minus(gauss), gauss)]
    corners = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    elem_data = []

    def mats_at(xi, eta, coords):
        nn, dn_dxi, dn_deta = [], [], []
        for sx, sy in corners:
            nn.append(ctx.multiply(_D("0.25"), ctx.multiply(ctx.add(1, ctx.multiply(sx, xi)),
                                                           ctx.add(1, ctx.multiply(sy, eta)))))
            dn_dxi.append(ctx.multiply(_D("0.25") * sx, ctx.add(1, ctx.multiply(sy, eta))))
            dn_deta.append(ctx.multiply(_D("0.25") * sy, ctx.add(1, ctx.multiply(sx, xi))))
        dx_dxi = sum((ctx.multiply(dn_dxi[k], coords[k][0]) for k in range(4)), _D(0))
        dy_dxi = sum((ctx.multiply(dn_dxi[k], coords[k][1]) for k in range(4)), _D(0))
        dx_deta = sum((ctx.multiply(dn_deta[k], coords[k][0]) for k in range(4)), _D(0))
        dy_deta = sum((ctx.multiply(dn_deta[k], coords[k][1]) for k in range(4)), _D(0))
        det = ctx.subtract(ctx.multiply(dx_dxi, dy_deta), ctx.multiply(dy_dxi, dx_deta))
        if det == 0:
            raise _fail(ControlStatus.INVALID, "elemento degenerado (Jacobiano 0)")
        dn_dx = [ctx.divide(ctx.subtract(ctx.multiply(dy_deta, dn_dxi[k]),
                                         ctx.multiply(dy_dxi, dn_deta[k])), det) for k in range(4)]
        dn_dy = [ctx.divide(ctx.subtract(ctx.multiply(dx_dxi, dn_deta[k]),
                                         ctx.multiply(dx_deta, dn_dxi[k])), det) for k in range(4)]
        bk = [[_D(0)] * 12 for _ in range(3)]
        bg = [[_D(0)] * 12 for _ in range(2)]
        for k in range(4):
            bk[0][3 * k + 1] = dn_dx[k]
            bk[1][3 * k + 2] = dn_dy[k]
            bk[2][3 * k + 1] = dn_dy[k]
            bk[2][3 * k + 2] = dn_dx[k]
            bg[0][3 * k] = dn_dx[k]
            bg[0][3 * k + 1] = ctx.minus(nn[k])
            bg[1][3 * k] = dn_dy[k]
            bg[1][3 * k + 2] = ctx.minus(nn[k])
        return bk, bg, ctx.abs(det), nn

    for elem in elements:
        if len(elem) != 4:
            raise _fail(ControlStatus.INVALID, "elemento de placa de 4 nodos")
        idx = []
        for node in elem:
            if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes):
                raise _fail(ControlStatus.INVALID, f"nodo de elemento fuera de rango: {node}")
            idx.append(node)
        coords = [pts[i] for i in idx]
        dofs = []
        for node in idx:
            dofs.extend([3 * node, 3 * node + 1, 3 * node + 2])
        ke = [[_D(0)] * 12 for _ in range(12)]
        for xi, eta in gauss_pts:
            bk, _bg, detj, _nn = mats_at(xi, eta, coords)
            for a in range(12):
                for bb in range(12):
                    acc = _D(0)
                    for i in range(3):
                        for j in range(3):
                            if bk[i][a] != 0 and bk[j][bb] != 0:
                                acc = ctx.add(acc, ctx.multiply(ctx.multiply(bk[i][a], db[i][j]),
                                                                bk[j][bb]))
                    ke[a][bb] = ctx.add(ke[a][bb], ctx.multiply(detj, acc))
        bk_c, bg_c, detj_c, nn_c = mats_at(_D(0), _D(0), coords)
        for a in range(12):
            for bb in range(12):
                acc = _D(0)
                for i in range(2):
                    acc = ctx.add(acc, ctx.multiply(ctx.multiply(bg_c[i][a], dshear), bg_c[i][bb]))
                ke[a][bb] = ctx.add(ke[a][bb], ctx.multiply(ctx.multiply(4, detj_c), acc))
        for a in range(12):
            for bb in range(12):
                stiff[dofs[a]][dofs[bb]] = ctx.add(stiff[dofs[a]][dofs[bb]], ke[a][bb])
        if pressure != 0:
            # ∫N_k dA por Gauss 2×2 (exacta para Q4 rectangular/afín).
            for node_local in range(4):
                acc = _D(0)
                for xi, eta in gauss_pts:
                    _bk, _bg, detj, nn = mats_at(xi, eta, coords)
                    acc = ctx.add(acc, ctx.multiply(detj, nn[node_local]))
                rhs_all[dofs[3 * node_local]] = ctx.add(
                    rhs_all[dofs[3 * node_local]], ctx.multiply(pressure, acc))
        elem_data.append((dofs, coords))
    fixed = set()
    for node in fixed_nodes:
        if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes):
            raise _fail(ControlStatus.INVALID, f"nodo fijo fuera de rango: {node}")
        fixed.update([3 * node, 3 * node + 1, 3 * node + 2])
    for node, dof in fixed_dofs:
        if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes) \
                or dof not in (0, 1, 2):
            raise _fail(ControlStatus.INVALID, f"grado fijo fuera de rango: {(node, dof)}")
        fixed.add(3 * node + dof)
    free = [d for d in range(ndof) if d not in fixed]
    disp = [_D(0)] * ndof
    if free:
        sub = [[stiff[i][j] for j in free] for i in free]
        sol = _solve(sub, [rhs_all[i] for i in free], ctx)
        for dof, val in zip(free, sol):
            disp[dof] = val
    moments = []
    for dofs, coords in elem_data:
        bk_c, _bg_c, _detj_c, _nn_c = mats_at(_D(0), _D(0), coords)
        local = [disp[d] for d in dofs]
        kappa = [sum((ctx.multiply(bk_c[i][k], local[k]) for k in range(12)), _D(0))
                 for i in range(3)]
        moments.append(tuple(
            sum((ctx.multiply(db[i][j], kappa[j]) for j in range(3)), _D(0)) for i in range(3)))
    reactions = tuple(
        ctx.subtract(sum((ctx.multiply(stiff[d][j], disp[j]) for j in range(ndof)), _D(0)),
                     rhs_all[d]) for d in range(ndof))
    disp_triples = tuple((disp[3 * i], disp[3 * i + 1], disp[3 * i + 2]) for i in range(n_nodes))
    return FemPlateResult(disp_triples, tuple(moments), reactions)

@dataclass(frozen=True)
class FemFrame3dResult:
    displacements: tuple  # por nodo: (ux, uy, uz, θx, θy, θz) en SI
    element_end_forces_local: tuple  # por elemento: 12 fuerzas locales (ni, nj)
    reactions: tuple  # plano, 6 por nodo

def fem_frame3d_analysis(*, nodes: tuple, elements: tuple, nodal_loads_n_m: tuple,
                         supports: tuple, reference_directions: tuple = ()) -> FemFrame3dResult:
    """FEM de pórtico espacial: vigas Euler-Bernoulli 3D con torsión.

    Nodos (x, y, z) en metros. Elementos (ni, nj, E, G, A, Iy, Iz, J): eje local
    x de ni a nj; ejes locales y, z por la dirección de referencia (por defecto
    la global Y, o la Z si el eje es paralelo a Y; ``reference_directions`` puede
    dar una por elemento o None). GDL por nodo (ux, uy, uz, θx, θy, θz) globales;
    cargas (Fx, Fy, Fz, Mx, My, Mz) y apoyos de 6 booleanos por nodo. Sin cargas
    distribuidas ni alabeo (declarado); J > 0 exigido (torsión de Saint-Venant).
    """
    if not nodes or not elements:
        raise _fail(ControlStatus.INVALID, "sin nodos o sin elementos")
    ctx = make_context()
    pts = [_vec3(p, "coordenadas de nodo") for p in nodes]
    n_nodes = len(pts)
    if len(nodal_loads_n_m) != n_nodes or len(supports) != n_nodes:
        raise _fail(ControlStatus.INVALID, "una carga y un apoyo por nodo")
    if reference_directions and len(reference_directions) != len(elements):
        raise _fail(ControlStatus.INVALID, "una dirección de referencia por elemento")

    def dot3(a, b):
        return sum((ctx.multiply(a[k], b[k]) for k in range(3)), _D(0))

    def cross3(a, b):
        return (ctx.subtract(ctx.multiply(a[1], b[2]), ctx.multiply(a[2], b[1])),
                ctx.subtract(ctx.multiply(a[2], b[0]), ctx.multiply(a[0], b[2])),
                ctx.subtract(ctx.multiply(a[0], b[1]), ctx.multiply(a[1], b[0])))

    def unit3(v):
        nrm = decimal_sqrt(dot3(v, v))
        return tuple(ctx.divide(v[k], nrm) for k in range(3))

    ndof = 6 * n_nodes
    stiff = [[_D(0)] * ndof for _ in range(ndof)]
    elem_data = []
    for ei, elem in enumerate(elements):
        if len(elem) != 8:
            raise _fail(ControlStatus.INVALID,
                        "elemento de pórtico: (ni, nj, E, G, A, Iy, Iz, J)")
        ni, nj, e_raw, g_raw, a_raw, iy_raw, iz_raw, j_raw = elem
        for nd in (ni, nj):
            if isinstance(nd, bool) or not isinstance(nd, int) or not (0 <= nd < n_nodes):
                raise _fail(ControlStatus.INVALID, f"nodo de elemento fuera de rango: {nd}")
        e_mod = _pos(e_raw, "E")
        g_mod = _pos(g_raw, "G")
        area = _pos(a_raw, "A")
        iy = _pos(iy_raw, "Iy")
        iz = _pos(iz_raw, "Iz")
        jt = _pos(j_raw, "J")
        axis = tuple(ctx.subtract(pts[nj][k], pts[ni][k]) for k in range(3))
        length = _norm(ctx, axis)
        if length == 0:
            raise _fail(ControlStatus.INVALID, "elemento de longitud nula")
        ex = tuple(ctx.divide(axis[k], length) for k in range(3))
        ref_raw = reference_directions[ei] if reference_directions else None
        if ref_raw is None:
            ref_y = (_D(0), _D(1), _D(0))
            ref = ref_y if ctx.abs(dot3(ex, ref_y)) < _D("0.9") else (_D(0), _D(0), _D(1))
        else:
            ref_vec = _vec3(ref_raw, "dirección de referencia")
            if _norm(ctx, ref_vec) == 0:
                raise _fail(ControlStatus.INVALID, "dirección de referencia nula")
            ref = unit3(ref_vec)
            if ctx.abs(dot3(ex, ref)) >= _D("0.999"):
                raise _fail(ControlStatus.INVALID,
                            "dirección de referencia paralela al eje del elemento")
        ez = unit3(cross3(ex, ref))
        ey = cross3(ez, ex)
        rot = [ex, ey, ez]
        # Rigidez local 12x12: axial, torsión y flexiones (Euler-Bernoulli).
        kl = [[_D(0)] * 12 for _ in range(12)]

        def add_block(idxs, mat):
            for a in range(4):
                for b in range(4):
                    kl[idxs[a]][idxs[b]] = ctx.add(kl[idxs[a]][idxs[b]], mat[a][b])

        def beam_block(ei_, sign):
            l2 = ctx.multiply(length, length)
            l3 = ctx.multiply(l2, length)
            a12 = ctx.divide(ctx.multiply(12, ei_), l3)
            a6 = ctx.divide(ctx.multiply(6, ei_), l2)
            a4 = ctx.divide(ctx.multiply(4, ei_), length)
            a2 = ctx.divide(ctx.multiply(2, ei_), length)
            return [[a12, ctx.multiply(sign, a6), ctx.minus(a12), ctx.multiply(sign, a6)],
                    [ctx.multiply(sign, a6), a4, ctx.minus(ctx.multiply(sign, a6)), a2],
                    [ctx.minus(a12), ctx.minus(ctx.multiply(sign, a6)), a12,
                     ctx.minus(ctx.multiply(sign, a6))],
                    [ctx.multiply(sign, a6), a2, ctx.minus(ctx.multiply(sign, a6)), a4]]

        add_block([1, 5, 7, 11], beam_block(ctx.multiply(e_mod, iz), _D(1)))
        add_block([2, 4, 8, 10], beam_block(ctx.multiply(e_mod, iy), _D(-1)))
        ea_l = ctx.divide(ctx.multiply(e_mod, area), length)
        gj_l = ctx.divide(ctx.multiply(g_mod, jt), length)
        for (ia, ib, val) in ((0, 0, ea_l), (0, 6, ctx.minus(ea_l)), (6, 0, ctx.minus(ea_l)),
                              (6, 6, ea_l), (3, 3, gj_l), (3, 9, ctx.minus(gj_l)),
                              (9, 3, ctx.minus(gj_l)), (9, 9, gj_l)):
            kl[ia][ib] = ctx.add(kl[ia][ib], val)
        # Transformación T = diag(R, R, R, R); kg = T^T · kl · T.
        tmat = [[_D(0)] * 12 for _ in range(12)]
        for blk in range(4):
            for i in range(3):
                for j in range(3):
                    tmat[3 * blk + i][3 * blk + j] = rot[i][j]
        tmp = [[sum((ctx.multiply(kl[i][k], tmat[k][j]) for k in range(12)), _D(0))
                for j in range(12)] for i in range(12)]
        kg = [[sum((ctx.multiply(tmat[k][i], tmp[k][j]) for k in range(12)), _D(0))
               for j in range(12)] for i in range(12)]
        dofs = list(range(6 * ni, 6 * ni + 6)) + list(range(6 * nj, 6 * nj + 6))
        for a in range(12):
            for b in range(12):
                if kg[a][b] != 0:
                    stiff[dofs[a]][dofs[b]] = ctx.add(stiff[dofs[a]][dofs[b]], kg[a][b])
        elem_data.append((dofs, kl, tmat))
    rhs_all = []
    for load in nodal_loads_n_m:
        if len(load) != 6:
            raise _fail(ControlStatus.INVALID, "carga nodal: 6 componentes")
        rhs_all.extend(_dec(v, "carga nodal") for v in load)
    fixed = set()
    for node, sup in enumerate(supports):
        if len(sup) != 6 or any(not isinstance(s, bool) for s in sup):
            raise _fail(ControlStatus.INVALID, "apoyo: 6 booleanos por nodo")
        for d, is_fixed in enumerate(sup):
            if is_fixed:
                fixed.add(6 * node + d)
    free = [d for d in range(ndof) if d not in fixed]
    disp = [_D(0)] * ndof
    if free:
        sub = [[stiff[i][j] for j in free] for i in free]
        sol = _solve(sub, [rhs_all[i] for i in free], ctx)
        for dof, val in zip(free, sol):
            disp[dof] = val
    end_forces = []
    for dofs, kl, tmat in elem_data:
        u_glob = [disp[d] for d in dofs]
        u_loc = [sum((ctx.multiply(tmat[i][k], u_glob[k]) for k in range(12)), _D(0))
                 for i in range(12)]
        end_forces.append(tuple(
            sum((ctx.multiply(kl[i][k], u_loc[k]) for k in range(12)), _D(0))
            for i in range(12)))
    reactions = tuple(
        ctx.subtract(sum((ctx.multiply(stiff[d][j], disp[j]) for j in range(ndof)), _D(0)),
                     rhs_all[d]) for d in range(ndof))
    disp_nodes = tuple(tuple(disp[6 * i + k] for k in range(6)) for i in range(n_nodes))
    return FemFrame3dResult(disp_nodes, tuple(end_forces), reactions)

def fem_beam_buckling_load_n(*, elements: tuple, supports: tuple) -> Decimal:
    """Carga crítica de pandeo elástico de una viga por elementos finitos.

    Autovalor mínimo de K·φ = λ·Kg·φ (λ = carga axial de compresión crítica)
    por iteración inversa en float, con la rigidez geométrica estándar de
    Euler-Bernoulli (Kg con compresión positiva). Elementos (E, I, L) y
    apoyos (fix_v, fix_θ) como en ``fem_beam_analysis``. Sin cortante ni
    imperfecciones (lineal; declarado)."""
    if not elements:
        raise _fail(ControlStatus.INVALID, "se necesita al menos un elemento")
    n_nodes = len(elements) + 1
    if len(supports) != n_nodes:
        raise _fail(ControlStatus.INVALID, "un apoyo por nodo")
    elems = [(float(_pos(e, "E")), float(_pos(i_m4, "I")), float(_pos(l, "L")))
             for e, i_m4, l in elements]
    for fix_v, fix_t in supports:
        if not isinstance(fix_v, bool) or not isinstance(fix_t, bool):
            raise _fail(ControlStatus.INVALID, "apoyos: pares de booleanos (fix_v, fix_theta)")
    ndof = 2 * n_nodes
    stiff = [[0.0] * ndof for _ in range(ndof)]
    geom = [[0.0] * ndof for _ in range(ndof)]
    for idx, (e_mod, inertia, length) in enumerate(elems):
        ei = e_mod * inertia
        l2 = length * length
        l3 = l2 * length
        ke = [[12 * ei / l3, 6 * ei / l2, -12 * ei / l3, 6 * ei / l2],
              [6 * ei / l2, 4 * ei / length, -6 * ei / l2, 2 * ei / length],
              [-12 * ei / l3, -6 * ei / l2, 12 * ei / l3, -6 * ei / l2],
              [6 * ei / l2, 2 * ei / length, -6 * ei / l2, 4 * ei / length]]
        # Kg con P=1 (compresión positiva): (1/(30L))·[[36,3L,-36,3L],...]
        kg = [[36.0, 3 * length, -36.0, 3 * length],
              [3 * length, 4 * l2, -3 * length, -l2],
              [-36.0, -3 * length, 36.0, -3 * length],
              [3 * length, -l2, -3 * length, 4 * l2]]
        dofs = (2 * idx, 2 * idx + 1, 2 * idx + 2, 2 * idx + 3)
        for a in range(4):
            for b in range(4):
                stiff[dofs[a]][dofs[b]] += ke[a][b]
                geom[dofs[a]][dofs[b]] += kg[a][b] / (30.0 * length)
    fixed = set()
    for node, (fix_v, fix_t) in enumerate(supports):
        if fix_v:
            fixed.add(2 * node)
        if fix_t:
            fixed.add(2 * node + 1)
    free = [d for d in range(ndof) if d not in fixed]
    if not free:
        raise _fail(ControlStatus.INVALID, "sin grados de libertad libres")
    kff = [[stiff[i][j] for j in free] for i in free]
    gff = [[geom[i][j] for j in free] for i in free]
    n_free = len(free)
    def _inverse_iteration(start):
        vec = list(start)
        lam_prev = None
        lam_local = None
        for _ in range(300):
            rhs = [sum(gff[i][j] * vec[j] for j in range(n_free)) for i in range(n_free)]
            if all(v == 0.0 for v in rhs):
                raise _fail(ControlStatus.UNSUPPORTED,
                            "rigidez geométrica nula en los grados libres")
            sol = _solve_linear_float([row[:] for row in kff], rhs)
            scale = max(abs(v) for v in sol)
            if scale == 0.0:
                raise _fail(ControlStatus.UNSUPPORTED, "iteración de pandeo degenerada")
            vec = [v / scale for v in sol]
            kv = sum(vec[i] * sum(kff[i][j] * vec[j] for j in range(n_free))
                     for i in range(n_free))
            gv = sum(vec[i] * sum(gff[i][j] * vec[j] for j in range(n_free))
                     for i in range(n_free))
            if gv == 0.0:
                raise _fail(ControlStatus.UNSUPPORTED,
                            "rigidez geométrica nula en los grados libres")
            lam_local = kv / gv
            if lam_prev is not None and abs(lam_local - lam_prev) <= \
                    1e-12 * max(1.0, abs(lam_local)):
                break
            lam_prev = lam_local
        return lam_local

    # Dos arranques (rampa y alternante): un arranque simétrico puede ser
    # ortogonal al modo fundamental (p. ej. SS con 1 elemento: 60EI/L² en vez
    # de 12EI/L²); se toma el menor autovalor positivo de ambos.
    candidates = []
    for start in ([float(i + 1) for i in range(n_free)],
                  [1.0 if i % 2 == 0 else -1.0 for i in range(n_free)]):
        cand = _inverse_iteration(start)
        if cand is not None and cand > 0:
            candidates.append(cand)
    if not candidates:
        raise _fail(ControlStatus.UNSUPPORTED, "sin modo de pandeo positivo")
    return _D(str(min(candidates)))

@dataclass(frozen=True)
class FemTruss3dResult:
    displacements_m: tuple
    element_axial_forces_n: tuple  # tracción positiva
    reactions: tuple  # plano, 3 por nodo

def fem_truss3d_analysis(*, nodes: tuple, elements: tuple, nodal_forces_n: tuple,
                         supports: tuple) -> FemTruss3dResult:
    """Cercha espacial de barras de dos fuerzas (rigidez axial EA/L rotada).

    Elementos (ni, nj, E, A); cargas (Fx, Fy, Fz) y apoyos de 3 booleanos por
    nodo; solo traslaciones (sin momentos en los nudos, declarado)."""
    if not nodes or not elements:
        raise _fail(ControlStatus.INVALID, "sin nodos o sin elementos")
    ctx = make_context()
    pts = [_vec3(p, "coordenadas de nodo") for p in nodes]
    n_nodes = len(pts)
    if len(nodal_forces_n) != n_nodes or len(supports) != n_nodes:
        raise _fail(ControlStatus.INVALID, "una carga y un apoyo por nodo")
    ndof = 3 * n_nodes
    stiff = [[_D(0)] * ndof for _ in range(ndof)]
    elem_data = []
    for elem in elements:
        if len(elem) != 4:
            raise _fail(ControlStatus.INVALID, "elemento de cercha: (ni, nj, E, A)")
        ni, nj, e_raw, a_raw = elem
        for nd in (ni, nj):
            if isinstance(nd, bool) or not isinstance(nd, int) or not (0 <= nd < n_nodes):
                raise _fail(ControlStatus.INVALID, f"nodo de elemento fuera de rango: {nd}")
        e_mod = _pos(e_raw, "E")
        area = _pos(a_raw, "A")
        dvec = tuple(ctx.subtract(pts[nj][k], pts[ni][k]) for k in range(3))
        length = _norm(ctx, dvec)
        if length == 0:
            raise _fail(ControlStatus.INVALID, "elemento de longitud nula")
        direction = tuple(ctx.divide(dvec[k], length) for k in range(3))
        k_axial = ctx.divide(ctx.multiply(e_mod, area), length)
        dofs = [3 * ni, 3 * ni + 1, 3 * ni + 2, 3 * nj, 3 * nj + 1, 3 * nj + 2]
        for a in range(3):
            for b in range(3):
                val = ctx.multiply(k_axial, ctx.multiply(direction[a], direction[b]))
                stiff[dofs[a]][dofs[b]] = ctx.add(stiff[dofs[a]][dofs[b]], val)
                stiff[dofs[a]][dofs[b + 3]] = ctx.subtract(stiff[dofs[a]][dofs[b + 3]], val)
                stiff[dofs[a + 3]][dofs[b]] = ctx.subtract(stiff[dofs[a + 3]][dofs[b]], val)
                stiff[dofs[a + 3]][dofs[b + 3]] = ctx.add(stiff[dofs[a + 3]][dofs[b + 3]], val)
        elem_data.append((ni, nj, k_axial, direction))
    rhs_all = []
    for load in nodal_forces_n:
        if len(load) != 3:
            raise _fail(ControlStatus.INVALID, "carga nodal: 3 componentes")
        rhs_all.extend(_dec(v, "carga nodal") for v in load)
    fixed = set()
    for node, sup in enumerate(supports):
        if len(sup) != 3 or any(not isinstance(s, bool) for s in sup):
            raise _fail(ControlStatus.INVALID, "apoyo: 3 booleanos por nodo")
        for d, is_fixed in enumerate(sup):
            if is_fixed:
                fixed.add(3 * node + d)
    free = [d for d in range(ndof) if d not in fixed]
    disp = [_D(0)] * ndof
    if free:
        sub = [[stiff[i][j] for j in free] for i in free]
        sol = _solve(sub, [rhs_all[i] for i in free], ctx)
        for dof, val in zip(free, sol):
            disp[dof] = val
    axial_forces = []
    for ni, nj, k_axial, direction in elem_data:
        elong = sum((ctx.multiply(ctx.subtract(disp[3 * nj + a], disp[3 * ni + a]),
                                   direction[a]) for a in range(3)), _D(0))
        axial_forces.append(ctx.multiply(k_axial, elong))
    reactions = tuple(
        ctx.subtract(sum((ctx.multiply(stiff[d][j], disp[j]) for j in range(ndof)), _D(0)),
                     rhs_all[d]) for d in range(ndof))
    disp_triples = tuple(tuple(disp[3 * i + k] for k in range(3)) for i in range(n_nodes))
    return FemTruss3dResult(disp_triples, tuple(axial_forces), reactions)
