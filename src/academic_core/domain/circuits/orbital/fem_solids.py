"""FEM de solidos: hexaedros, tetraedros, elementos de orden superior y axisimetrico.

Capa 255: modulo extraido de advanced_orbit.py por tema (ver AGENTS.md, Module organization).
"""

from __future__ import annotations

import math as _math_f
from academic_core.domain.circuits.control.errors import ControlStatus
from academic_core.domain.circuits.math import decimal_pi, decimal_sqrt, make_context
from dataclasses import dataclass
from decimal import Decimal
from .orbit_common import _D, _dec, _fail, _invert_matrix, _pos, _solve, _vec3


@dataclass(frozen=True)
class FemHexResult:
    displacements_m: tuple
    element_stresses_pa: tuple
    reactions_n: tuple

_HEX_CORNERS = [(-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1),
                (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)]

def fem_hex_plane(*, nodes: tuple, elements: tuple,
                  youngs_modulus_pa: object, poisson_ratio: object,
                  nodal_forces_n: tuple,
                  fixed_nodes: tuple = (),
                  fixed_dofs: tuple = ()) -> FemHexResult:
    """FEM 3D elástico con hexadros trilineales de 8 nodos (Gauss 2×2×2).

    Nodos en orden local (−1,−1,−1),(1,−1,−1),(1,1,−1),(−1,1,−1),(−1,−1,1),(1,−1,1),
    (1,1,1),(−1,1,1). Tensiones (σx,σy,σz,τxy,τyz,τzx) en el centroide del elemento.
    ISO elástico lineal; sin fuerzas de volumen (declarado)."""
    if not nodes or not elements:
        raise _fail(ControlStatus.INVALID, "sin nodos o sin elementos")
    e_mod = _pos(youngs_modulus_pa, "módulo de Young")
    nu = _dec(poisson_ratio, "coeficiente de Poisson")
    if not (-1 < nu < _D("0.5")):
        raise _fail(ControlStatus.INVALID, "ν debe estar en (−1, 0.5)")
    n_nodes = len(nodes)
    if len(nodal_forces_n) != n_nodes:
        raise _fail(ControlStatus.INVALID, "una fuerza por nodo")
    pts = []
    for p in nodes:
        v = tuple(_dec(x, "coordenada") for x in p)
        if len(v) != 3:
            raise _fail(ControlStatus.INVALID, "nodo: 3 coordenadas")
        pts.append(v)
    ctx = make_context()
    lam = ctx.divide(ctx.multiply(e_mod, nu), ctx.multiply(ctx.add(1, nu), ctx.subtract(1, ctx.multiply(2, nu))))
    mu_shear = ctx.divide(e_mod, ctx.multiply(2, ctx.add(1, nu)))
    diag_n = ctx.add(lam, ctx.multiply(2, mu_shear))
    dmat = [[diag_n if i == j else (lam if i < 3 and j < 3 else _D(0)) for j in range(6)]
            for i in range(6)]
    for i in range(3, 6):
        dmat[i][i] = mu_shear
    ndof = 3 * n_nodes
    stiff = [[_D(0)] * ndof for _ in range(ndof)]
    gauss = ctx.divide(1, decimal_sqrt(3))
    gauss_pts = [(sx, sy, sz) for sx in (-gauss, gauss) for sy in (-gauss, gauss)
                 for sz in (-gauss, gauss)]
    elem_data = []

    def b_at(xi, eta, zeta, coords):
        dn_dloc = [[_D(0)] * 3 for _ in range(8)]
        for k, (sx, sy, sz) in enumerate(_HEX_CORNERS):
            dn_dloc[k][0] = ctx.multiply(ctx.multiply(_D("0.125") * sx, ctx.add(1, ctx.multiply(sy, eta))),
                                         ctx.add(1, ctx.multiply(sz, zeta)))
            dn_dloc[k][1] = ctx.multiply(ctx.multiply(_D("0.125") * sy, ctx.add(1, ctx.multiply(sx, xi))),
                                         ctx.add(1, ctx.multiply(sz, zeta)))
            dn_dloc[k][2] = ctx.multiply(ctx.multiply(_D("0.125") * sz, ctx.add(1, ctx.multiply(sx, xi))),
                                         ctx.add(1, ctx.multiply(sy, eta)))
        jac = [[sum((ctx.multiply(dn_dloc[k][a], coords[k][b]) for k in range(8)), _D(0))
                for b in range(3)] for a in range(3)]
        det = ctx.subtract(ctx.subtract(
            ctx.multiply(jac[0][0], ctx.subtract(ctx.multiply(jac[1][1], jac[2][2]),
                                                 ctx.multiply(jac[1][2], jac[2][1]))),
            ctx.multiply(jac[0][1], ctx.subtract(ctx.multiply(jac[1][0], jac[2][2]),
                                                 ctx.multiply(jac[1][2], jac[2][0])))),
            ctx.multiply(jac[0][2], ctx.subtract(ctx.multiply(jac[1][0], jac[2][1]),
                                                 ctx.multiply(jac[1][1], jac[2][0]))))
        if det == 0:
            raise _fail(ControlStatus.INVALID, "elemento degenerado (Jacobiano 0)")
        inv = _invert_matrix([list(row) for row in jac], ctx)
        bmat = [[_D(0)] * 24 for _ in range(6)]
        for k in range(8):
            grad = [sum((ctx.multiply(inv[b][a], dn_dloc[k][a]) for a in range(3)), _D(0))
                    for b in range(3)]
            bmat[0][3 * k] = grad[0]
            bmat[1][3 * k + 1] = grad[1]
            bmat[2][3 * k + 2] = grad[2]
            bmat[3][3 * k] = grad[1]
            bmat[3][3 * k + 1] = grad[0]
            bmat[4][3 * k + 1] = grad[2]
            bmat[4][3 * k + 2] = grad[1]
            bmat[5][3 * k] = grad[2]
            bmat[5][3 * k + 2] = grad[0]
        return bmat, ctx.abs(det)

    for elem in elements:
        if len(elem) != 8:
            raise _fail(ControlStatus.INVALID, "elemento hexaédrico de 8 nodos")
        idx = []
        for node in elem:
            if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes):
                raise _fail(ControlStatus.INVALID, f"nodo de elemento fuera de rango: {node}")
            idx.append(node)
        coords = [pts[i] for i in idx]
        dofs = []
        for node in idx:
            dofs.extend([3 * node, 3 * node + 1, 3 * node + 2])
        ke = [[_D(0)] * 24 for _ in range(24)]
        for xi, eta, zeta in gauss_pts:
            bmat, detj = b_at(xi, eta, zeta, coords)
            for a in range(24):
                for bb in range(24):
                    acc = _D(0)
                    for i in range(6):
                        for j in range(6):
                            if dmat[i][j] != 0 and bmat[i][a] != 0 and bmat[j][bb] != 0:
                                acc = ctx.add(acc, ctx.multiply(ctx.multiply(bmat[i][a], dmat[i][j]),
                                                                bmat[j][bb]))
                    ke[a][bb] = ctx.add(ke[a][bb], ctx.multiply(detj, acc))
        for a in range(24):
            for bb in range(24):
                stiff[dofs[a]][dofs[bb]] = ctx.add(stiff[dofs[a]][dofs[bb]], ke[a][bb])
        elem_data.append((dofs, coords))
    rhs_all = []
    for fx_raw, fy_raw, fz_raw in nodal_forces_n:
        rhs_all.extend([_dec(fx_raw, "Fx"), _dec(fy_raw, "Fy"), _dec(fz_raw, "Fz")])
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
    stresses = []
    for dofs, coords in elem_data:
        bmat, _det = b_at(_D(0), _D(0), _D(0), coords)
        local = [disp[d] for d in dofs]
        strain = [sum((ctx.multiply(bmat[i][k], local[k]) for k in range(24)), _D(0))
                  for i in range(6)]
        stresses.append(tuple(
            sum((ctx.multiply(dmat[i][j], strain[j]) for j in range(6)), _D(0))
            for i in range(6)))
    reactions = tuple(
        ctx.subtract(sum((ctx.multiply(stiff[d][j], disp[j]) for j in range(ndof)), _D(0)),
                     rhs_all[d]) for d in range(ndof))
    disp_triples = tuple((disp[3 * i], disp[3 * i + 1], disp[3 * i + 2]) for i in range(n_nodes))
    return FemHexResult(disp_triples, tuple(stresses), reactions)

@dataclass(frozen=True)
class FemTetResult:
    displacements_m: tuple
    element_stresses_pa: tuple
    reactions_n: tuple

def fem_tetrahedra_3d(*, nodes: tuple, elements: tuple,
                      youngs_modulus_pa: object, poisson_ratio: object,
                      nodal_forces_n: tuple,
                      fixed_nodes: tuple = (),
                      fixed_dofs: tuple = ()) -> FemTetResult:
    """FEM 3D con tetraedros lineales de 4 nodos (deformación constante).

    Integración exacta de 1 punto (B constante por elemento); tensiones
    (σx, σy, σz, τxy, τyz, τzx) en el centroide. Limitación declarada: tet4
    bloquea en flexión con mallas gruesas (desplazamientos por debajo de la
    solución de viga); sin fuerzas de volumen.
    """
    if not nodes or not elements:
        raise _fail(ControlStatus.INVALID, "sin nodos o sin elementos")
    e_mod = _pos(youngs_modulus_pa, "módulo de Young")
    nu = _dec(poisson_ratio, "coeficiente de Poisson")
    if not (-1 < nu < _D("0.5")):
        raise _fail(ControlStatus.INVALID, "ν debe estar en (−1, 0.5)")
    n_nodes = len(nodes)
    if len(nodal_forces_n) != n_nodes:
        raise _fail(ControlStatus.INVALID, "una fuerza por nodo")
    pts = [_vec3(p, "coordenadas de nodo") for p in nodes]
    ctx = make_context()
    lam = ctx.divide(ctx.multiply(e_mod, nu),
                     ctx.multiply(ctx.add(1, nu), ctx.subtract(1, ctx.multiply(2, nu))))
    mu_shear = ctx.divide(e_mod, ctx.multiply(2, ctx.add(1, nu)))
    diag_n = ctx.add(lam, ctx.multiply(2, mu_shear))
    dmat = [[diag_n if i == j else (lam if i < 3 and j < 3 else _D(0)) for j in range(6)]
            for i in range(6)]
    for i in range(3, 6):
        dmat[i][i] = mu_shear

    def cross3(a, b):
        return (ctx.subtract(ctx.multiply(a[1], b[2]), ctx.multiply(a[2], b[1])),
                ctx.subtract(ctx.multiply(a[2], b[0]), ctx.multiply(a[0], b[2])),
                ctx.subtract(ctx.multiply(a[0], b[1]), ctx.multiply(a[1], b[0])))

    ndof = 3 * n_nodes
    stiff = [[_D(0)] * ndof for _ in range(ndof)]
    elem_data = []
    for elem in elements:
        if len(elem) != 4:
            raise _fail(ControlStatus.INVALID, "elemento tetraédrico de 4 nodos")
        idx = []
        for node in elem:
            if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes):
                raise _fail(ControlStatus.INVALID, f"nodo de elemento fuera de rango: {node}")
            idx.append(node)
        coords = [pts[i] for i in idx]
        edges = [tuple(ctx.subtract(coords[k][axis], coords[0][axis]) for axis in range(3))
                 for k in (1, 2, 3)]
        c23 = cross3(edges[1], edges[2])
        det3 = sum((ctx.multiply(edges[0][k], c23[k]) for k in range(3)), _D(0))
        if det3 == 0:
            raise _fail(ControlStatus.INVALID, "tetraedro degenerado (volumen 0)")
        volume = ctx.divide(ctx.abs(det3), 6)
        tmat = [[_D(1), coords[k][0], coords[k][1], coords[k][2]] for k in range(4)]
        inv = _invert_matrix([list(row) for row in tmat], ctx)
        bmat = [[_D(0)] * 12 for _ in range(6)]
        for k in range(4):
            gx, gy, gz = inv[1][k], inv[2][k], inv[3][k]
            bmat[0][3 * k] = gx
            bmat[1][3 * k + 1] = gy
            bmat[2][3 * k + 2] = gz
            bmat[3][3 * k] = gy
            bmat[3][3 * k + 1] = gx
            bmat[4][3 * k + 1] = gz
            bmat[4][3 * k + 2] = gy
            bmat[5][3 * k] = gz
            bmat[5][3 * k + 2] = gx
        dofs = []
        for node in idx:
            dofs.extend([3 * node, 3 * node + 1, 3 * node + 2])
        ke = [[_D(0)] * 12 for _ in range(12)]
        for a in range(12):
            for bb in range(12):
                acc = _D(0)
                for i in range(6):
                    if bmat[i][a] == 0:
                        continue
                    for j in range(6):
                        if dmat[i][j] != 0 and bmat[j][bb] != 0:
                            acc = ctx.add(acc, ctx.multiply(
                                ctx.multiply(bmat[i][a], dmat[i][j]), bmat[j][bb]))
                ke[a][bb] = ctx.multiply(volume, acc)
        for a in range(12):
            for bb in range(12):
                if ke[a][bb] != 0:
                    stiff[dofs[a]][dofs[bb]] = ctx.add(stiff[dofs[a]][dofs[bb]], ke[a][bb])
        elem_data.append((dofs, bmat))
    rhs_all = []
    for fx_raw, fy_raw, fz_raw in nodal_forces_n:
        rhs_all.extend([_dec(fx_raw, "Fx"), _dec(fy_raw, "Fy"), _dec(fz_raw, "Fz")])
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
    stresses = []
    for dofs, bmat in elem_data:
        local = [disp[d] for d in dofs]
        strain = [sum((ctx.multiply(bmat[i][k], local[k]) for k in range(12)), _D(0))
                  for i in range(6)]
        stresses.append(tuple(
            sum((ctx.multiply(dmat[i][j], strain[j]) for j in range(6)), _D(0))
            for i in range(6)))
    reactions = tuple(
        ctx.subtract(sum((ctx.multiply(stiff[d][j], disp[j]) for j in range(ndof)), _D(0)),
                     rhs_all[d]) for d in range(ndof))
    disp_triples = tuple((disp[3 * i], disp[3 * i + 1], disp[3 * i + 2]) for i in range(n_nodes))
    return FemTetResult(disp_triples, tuple(stresses), reactions)

@dataclass(frozen=True)
class FemHex20Result:
    displacements_m: tuple
    element_stresses_pa: tuple
    reactions_n: tuple

_HEX20_EDGES = [(0, 1), (1, 2), (2, 3), (3, 0), (4, 5), (5, 6),
                (6, 7), (7, 4), (0, 4), (1, 5), (2, 6), (3, 7)]

def _hex20_shape(xi, eta, zeta):
    """Funciones de forma serendípity de 20 nodos y derivadas locales."""
    shape = [0.0] * 20
    deriv = [[0.0, 0.0, 0.0] for _ in range(20)]
    for k, (sx, sy, sz) in enumerate(_HEX_CORNERS):
        s = xi * sx + eta * sy + zeta * sz
        fx = 1.0 + xi * sx
        fy = 1.0 + eta * sy
        fz = 1.0 + zeta * sz
        shape[k] = 0.125 * fx * fy * fz * (s - 2.0)
        deriv[k][0] = 0.125 * sx * fy * fz * (s + xi * sx - 1.0)
        deriv[k][1] = 0.125 * sy * fx * fz * (s + eta * sy - 1.0)
        deriv[k][2] = 0.125 * sz * fx * fy * (s + zeta * sz - 1.0)
    for e_idx, (n1, n2) in enumerate(_HEX20_EDGES):
        k = 8 + e_idx
        c1 = _HEX_CORNERS[n1]
        c2 = _HEX_CORNERS[n2]
        axis = next(a for a in range(3) if c1[a] != c2[a])
        signs = [c1[0], c1[1], c1[2]]
        if axis == 0:
            sy, sz = signs[1], signs[2]
            shape[k] = 0.25 * (1.0 - xi * xi) * (1.0 + eta * sy) * (1.0 + zeta * sz)
            deriv[k][0] = -0.5 * xi * (1.0 + eta * sy) * (1.0 + zeta * sz)
            deriv[k][1] = 0.25 * (1.0 - xi * xi) * sy * (1.0 + zeta * sz)
            deriv[k][2] = 0.25 * (1.0 - xi * xi) * (1.0 + eta * sy) * sz
        elif axis == 1:
            sx, sz = signs[0], signs[2]
            shape[k] = 0.25 * (1.0 + xi * sx) * (1.0 - eta * eta) * (1.0 + zeta * sz)
            deriv[k][0] = 0.25 * sx * (1.0 - eta * eta) * (1.0 + zeta * sz)
            deriv[k][1] = -0.5 * eta * (1.0 + xi * sx) * (1.0 + zeta * sz)
            deriv[k][2] = 0.25 * (1.0 + xi * sx) * (1.0 - eta * eta) * sz
        else:
            sx, sy = signs[0], signs[1]
            shape[k] = 0.25 * (1.0 + xi * sx) * (1.0 + eta * sy) * (1.0 - zeta * zeta)
            deriv[k][0] = 0.25 * sx * (1.0 + eta * sy) * (1.0 - zeta * zeta)
            deriv[k][1] = 0.25 * (1.0 + xi * sx) * sy * (1.0 - zeta * zeta)
            deriv[k][2] = -0.5 * zeta * (1.0 + xi * sx) * (1.0 + eta * sy)
    return shape, deriv

def _solve_linear_float(matrix, rhs):
    """Eliminación gaussiana con pivote parcial (float)."""
    n = len(rhs)
    aug = [list(matrix[i]) + [rhs[i]] for i in range(n)]
    scale = max((abs(aug[i][i]) for i in range(n)), default=0.0)
    if scale == 0.0:
        raise _fail(ControlStatus.UNSUPPORTED, "matriz singular (FEM hex20)")
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(aug[r][col]))
        if abs(aug[piv][col]) <= 1e-13 * scale:
            raise _fail(ControlStatus.UNSUPPORTED,
                        "matriz singular o mecanismo (FEM hex20): revisa apoyos")
        aug[col], aug[piv] = aug[piv], aug[col]
        pivot_row = aug[col]
        for r in range(col + 1, n):
            factor = aug[r][col] / pivot_row[col]
            if factor != 0.0:
                row_r = aug[r]
                for c in range(col, n + 1):
                    row_r[c] -= factor * pivot_row[c]
    sol = [0.0] * n
    for i in range(n - 1, -1, -1):
        acc = aug[i][n] - sum(aug[i][j] * sol[j] for j in range(i + 1, n))
        sol[i] = acc / aug[i][i]
    return sol

def fem_hex20_3d(*, nodes: tuple, elements: tuple,
                 youngs_modulus_pa: object, poisson_ratio: object,
                 nodal_forces_n: tuple,
                 fixed_nodes: tuple = (),
                 fixed_dofs: tuple = ()) -> FemHex20Result:
    """FEM 3D con hexaedros cuadráticos serendípity de 20 nodos (Gauss 3×3×3).

    Nodos y elementos en el orden documentado en la sección; entrada Decimal
    validada y cálculo en float (salida en Decimal). Tensiones
    (σx, σy, σz, τxy, τyz, τzx) en el centroide. Sin fuerzas de volumen
    (declarado); detJ ≤ 0 en algún punto de Gauss se rechaza.
    """
    if not nodes or not elements:
        raise _fail(ControlStatus.INVALID, "sin nodos o sin elementos")
    e_mod = float(_pos(youngs_modulus_pa, "módulo de Young"))
    nu = float(_dec(poisson_ratio, "coeficiente de Poisson"))
    if not (-1.0 < nu < 0.5):
        raise _fail(ControlStatus.INVALID, "ν debe estar en (−1, 0.5)")
    n_nodes = len(nodes)
    if len(nodal_forces_n) != n_nodes:
        raise _fail(ControlStatus.INVALID, "una fuerza por nodo")
    pts = []
    for p in nodes:
        v = tuple(float(_dec(x, "coordenada")) for x in p)
        if len(v) != 3:
            raise _fail(ControlStatus.INVALID, "nodo: 3 coordenadas")
        pts.append(v)
    lam = e_mod * nu / ((1.0 + nu) * (1.0 - 2.0 * nu))
    mu_s = e_mod / (2.0 * (1.0 + nu))
    diag_n = lam + 2.0 * mu_s
    gauss_1d = [(-_math_f.sqrt(0.6), 5.0 / 9.0), (0.0, 8.0 / 9.0),
                (_math_f.sqrt(0.6), 5.0 / 9.0)]
    ndof = 3 * n_nodes
    stiff = [[0.0] * ndof for _ in range(ndof)]
    elem_data = []

    def b_at(xi, eta, zeta, coords):
        _shape, dn_dloc = _hex20_shape(xi, eta, zeta)
        jac = [[sum(dn_dloc[k][a] * coords[k][b] for k in range(20))
                for b in range(3)] for a in range(3)]
        det = (jac[0][0] * (jac[1][1] * jac[2][2] - jac[1][2] * jac[2][1])
               - jac[0][1] * (jac[1][0] * jac[2][2] - jac[1][2] * jac[2][0])
               + jac[0][2] * (jac[1][0] * jac[2][1] - jac[1][1] * jac[2][0]))
        if det <= 0.0:
            raise _fail(ControlStatus.INVALID,
                        "elemento invertido o degenerado (detJ ≤ 0 en un punto de Gauss)")
        inv = [[0.0] * 3 for _ in range(3)]
        inv[0][0] = (jac[1][1] * jac[2][2] - jac[1][2] * jac[2][1]) / det
        inv[0][1] = (jac[0][2] * jac[2][1] - jac[0][1] * jac[2][2]) / det
        inv[0][2] = (jac[0][1] * jac[1][2] - jac[0][2] * jac[1][1]) / det
        inv[1][0] = (jac[1][2] * jac[2][0] - jac[1][0] * jac[2][2]) / det
        inv[1][1] = (jac[0][0] * jac[2][2] - jac[0][2] * jac[2][0]) / det
        inv[1][2] = (jac[0][2] * jac[1][0] - jac[0][0] * jac[1][2]) / det
        inv[2][0] = (jac[1][0] * jac[2][1] - jac[1][1] * jac[2][0]) / det
        inv[2][1] = (jac[0][1] * jac[2][0] - jac[0][0] * jac[2][1]) / det
        inv[2][2] = (jac[0][0] * jac[1][1] - jac[0][1] * jac[1][0]) / det
        bmat = [[0.0] * 60 for _ in range(6)]
        for k in range(20):
            gx = inv[0][0] * dn_dloc[k][0] + inv[0][1] * dn_dloc[k][1] + inv[0][2] * dn_dloc[k][2]
            gy = inv[1][0] * dn_dloc[k][0] + inv[1][1] * dn_dloc[k][1] + inv[1][2] * dn_dloc[k][2]
            gz = inv[2][0] * dn_dloc[k][0] + inv[2][1] * dn_dloc[k][1] + inv[2][2] * dn_dloc[k][2]
            bmat[0][3 * k] = gx
            bmat[1][3 * k + 1] = gy
            bmat[2][3 * k + 2] = gz
            bmat[3][3 * k] = gy
            bmat[3][3 * k + 1] = gx
            bmat[4][3 * k + 1] = gz
            bmat[4][3 * k + 2] = gy
            bmat[5][3 * k] = gz
            bmat[5][3 * k + 2] = gx
        return bmat, det

    for elem in elements:
        if len(elem) != 20:
            raise _fail(ControlStatus.INVALID, "elemento hexaédrico20 de 20 nodos")
        idx = []
        for node in elem:
            if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes):
                raise _fail(ControlStatus.INVALID, f"nodo de elemento fuera de rango: {node}")
            idx.append(node)
        coords = [pts[i] for i in idx]
        dofs = []
        for node in idx:
            dofs.extend([3 * node, 3 * node + 1, 3 * node + 2])
        ke = [[0.0] * 60 for _ in range(60)]
        for gx_, wx in gauss_1d:
            for gy_, wy in gauss_1d:
                for gz_, wz in gauss_1d:
                    bmat, detj = b_at(gx_, gy_, gz_, coords)
                    weight = wx * wy * wz * detj
                    db = [[0.0] * 60 for _ in range(6)]
                    for b in range(60):
                        db[0][b] = diag_n * bmat[0][b] + lam * (bmat[1][b] + bmat[2][b])
                        db[1][b] = lam * bmat[0][b] + diag_n * bmat[1][b] + lam * bmat[2][b]
                        db[2][b] = lam * (bmat[0][b] + bmat[1][b]) + diag_n * bmat[2][b]
                        db[3][b] = mu_s * bmat[3][b]
                        db[4][b] = mu_s * bmat[4][b]
                        db[5][b] = mu_s * bmat[5][b]
                    for a in range(60):
                        ke_a = ke[a]
                        for bb in range(60):
                            acc = 0.0
                            for i in range(6):
                                ba = bmat[i][a]
                                if ba != 0.0:
                                    acc += ba * db[i][bb]
                            ke_a[bb] += weight * acc
        for a in range(60):
            for bb in range(60):
                if ke[a][bb] != 0.0:
                    stiff[dofs[a]][dofs[bb]] += ke[a][bb]
        elem_data.append((dofs, coords))
    rhs_all = []
    for fx_raw, fy_raw, fz_raw in nodal_forces_n:
        rhs_all.extend([float(_dec(fx_raw, "Fx")), float(_dec(fy_raw, "Fy")),
                        float(_dec(fz_raw, "Fz"))])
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
    disp = [0.0] * ndof
    if free:
        sub = [[stiff[i][j] for j in free] for i in free]
        sol = _solve_linear_float(sub, [rhs_all[i] for i in free])
        for dof, val in zip(free, sol):
            disp[dof] = val
    stresses = []
    for dofs, coords in elem_data:
        bmat, _det = b_at(0.0, 0.0, 0.0, coords)
        local = [disp[d] for d in dofs]
        strain = [sum(bmat[i][k] * local[k] for k in range(60)) for i in range(6)]
        sig = [diag_n * strain[0] + lam * (strain[1] + strain[2]),
               lam * strain[0] + diag_n * strain[1] + lam * strain[2],
               lam * (strain[0] + strain[1]) + diag_n * strain[2],
               mu_s * strain[3], mu_s * strain[4], mu_s * strain[5]]
        stresses.append(tuple(_D(str(v)) for v in sig))
    reactions = tuple(
        _D(str(sum(stiff[d][j] * disp[j] for j in range(ndof)) - rhs_all[d]))
        for d in range(ndof))
    disp_triples = tuple(
        tuple(_D(str(disp[3 * i + k])) for k in range(3)) for i in range(n_nodes))
    return FemHex20Result(disp_triples, tuple(stresses), reactions)

@dataclass(frozen=True)
class FemTet10Result:
    displacements_m: tuple
    element_stresses_pa: tuple
    reactions_n: tuple

_TET10_EDGES = [(0, 1), (1, 2), (2, 0), (0, 3), (1, 3), (2, 3)]

def _tet10_shape(lam, grad_lam):
    """(N, gradientes cartesianos) en un punto con baricéntricas ``lam``."""
    shape = [0.0] * 10
    grads = [[0.0, 0.0, 0.0] for _ in range(10)]
    for i in range(4):
        shape[i] = lam[i] * (2.0 * lam[i] - 1.0)
        factor = 4.0 * lam[i] - 1.0
        for b in range(3):
            grads[i][b] = factor * grad_lam[i][b]
    for e_idx, (i, j) in enumerate(_TET10_EDGES):
        k = 4 + e_idx
        shape[k] = 4.0 * lam[i] * lam[j]
        for b in range(3):
            grads[k][b] = 4.0 * (lam[j] * grad_lam[i][b] + lam[i] * grad_lam[j][b])
    return shape, grads

def fem_tet10_3d(*, nodes: tuple, elements: tuple,
                 youngs_modulus_pa: object, poisson_ratio: object,
                 nodal_forces_n: tuple,
                 fixed_nodes: tuple = (),
                 fixed_dofs: tuple = ()) -> FemTet10Result:
    """FEM 3D con tetraedros cuadráticos de 10 nodos (Gauss 4 puntos).

    Nodos del elemento: 4 vértices y 6 puntos medios de arista en el orden
    de ``_TET10_EDGES``. Entrada Decimal validada, cálculo en float.
    Tensiones (σx, σy, σz, τxy, τyz, τzx) en el centroide; sin fuerzas de
    volumen (declarado). Voladizo con mallas razonables sin el locking
    volumétrico del tet4 (validado en tests frente a la solución de viga).
    """
    if not nodes or not elements:
        raise _fail(ControlStatus.INVALID, "sin nodos o sin elementos")
    e_mod = float(_pos(youngs_modulus_pa, "módulo de Young"))
    nu = float(_dec(poisson_ratio, "coeficiente de Poisson"))
    if not (-1.0 < nu < 0.5):
        raise _fail(ControlStatus.INVALID, "ν debe estar en (−1, 0.5)")
    n_nodes = len(nodes)
    if len(nodal_forces_n) != n_nodes:
        raise _fail(ControlStatus.INVALID, "una fuerza por nodo")
    pts = []
    for p in nodes:
        v = tuple(float(_dec(x, "coordenada")) for x in p)
        if len(v) != 3:
            raise _fail(ControlStatus.INVALID, "nodo: 3 coordenadas")
        pts.append(v)
    lam_c = e_mod * nu / ((1.0 + nu) * (1.0 - 2.0 * nu))
    mu_s = e_mod / (2.0 * (1.0 + nu))
    diag_n = lam_c + 2.0 * mu_s
    # Regla de 4 puntos (grado 3): permutaciones de (α, β, β, β), pesos 1/4.
    alpha = 0.5854101956241379
    beta = 0.1381965972936625
    gauss_lam = [(alpha, beta, beta, beta), (beta, alpha, beta, beta),
                 (beta, beta, alpha, beta), (beta, beta, beta, alpha)]
    ndof = 3 * n_nodes
    stiff = [[0.0] * ndof for _ in range(ndof)]
    elem_data = []
    for elem in elements:
        if len(elem) != 10:
            raise _fail(ControlStatus.INVALID, "elemento tetraédrico10 de 10 nodos")
        idx = []
        for node in elem:
            if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes):
                raise _fail(ControlStatus.INVALID, f"nodo de elemento fuera de rango: {node}")
            idx.append(node)
        coords = [pts[i] for i in idx]
        corners = coords[:4]
        edges = [tuple(corners[k][axis] - corners[0][axis] for axis in range(3))
                 for k in (1, 2, 3)]
        det3 = (edges[0][0] * (edges[1][1] * edges[2][2] - edges[1][2] * edges[2][1])
                - edges[0][1] * (edges[1][0] * edges[2][2] - edges[1][2] * edges[2][0])
                + edges[0][2] * (edges[1][0] * edges[2][1] - edges[1][1] * edges[2][0]))
        if det3 == 0.0:
            raise _fail(ControlStatus.INVALID, "tetraedro degenerado (volumen 0)")
        volume = abs(det3) / 6.0
        tmat = [[1.0, corners[k][0], corners[k][1], corners[k][2]] for k in range(4)]
        # Inversa 4x4 por eliminación (filas = nodos).
        aug = [row[:] + [1.0 if i == j else 0.0 for j in range(4)] for i, row in enumerate(tmat)]
        for col in range(4):
            piv = max(range(col, 4), key=lambda r: abs(aug[r][col]))
            if abs(aug[piv][col]) < 1e-300:
                raise _fail(ControlStatus.INVALID, "tetraedro degenerado (volumen 0)")
            aug[col], aug[piv] = aug[piv], aug[col]
            piv_val = aug[col][col]
            aug[col] = [v / piv_val for v in aug[col]]
            for r in range(4):
                if r != col and aug[r][col] != 0.0:
                    factor = aug[r][col]
                    aug[r] = [rv - factor * cv for rv, cv in zip(aug[r], aug[col])]
        inv = [row[4:] for row in aug]
        grad_lam = [(inv[1][k], inv[2][k], inv[3][k]) for k in range(4)]

        def b_at(lam_vals):
            _shape, grads = _tet10_shape(lam_vals, grad_lam)
            bmat = [[0.0] * 30 for _ in range(6)]
            for k in range(10):
                gx, gy, gz = grads[k]
                bmat[0][3 * k] = gx
                bmat[1][3 * k + 1] = gy
                bmat[2][3 * k + 2] = gz
                bmat[3][3 * k] = gy
                bmat[3][3 * k + 1] = gx
                bmat[4][3 * k + 1] = gz
                bmat[4][3 * k + 2] = gy
                bmat[5][3 * k] = gz
                bmat[5][3 * k + 2] = gx
            return bmat

        dofs = []
        for node in idx:
            dofs.extend([3 * node, 3 * node + 1, 3 * node + 2])
        ke = [[0.0] * 30 for _ in range(30)]
        weight_v = volume / 4.0
        for lam_vals in gauss_lam:
            bmat = b_at(lam_vals)
            db = [[0.0] * 30 for _ in range(6)]
            for b in range(30):
                db[0][b] = diag_n * bmat[0][b] + lam_c * (bmat[1][b] + bmat[2][b])
                db[1][b] = lam_c * bmat[0][b] + diag_n * bmat[1][b] + lam_c * bmat[2][b]
                db[2][b] = lam_c * (bmat[0][b] + bmat[1][b]) + diag_n * bmat[2][b]
                db[3][b] = mu_s * bmat[3][b]
                db[4][b] = mu_s * bmat[4][b]
                db[5][b] = mu_s * bmat[5][b]
            for a in range(30):
                ke_a = ke[a]
                for bb in range(30):
                    acc = 0.0
                    for i in range(6):
                        ba = bmat[i][a]
                        if ba != 0.0:
                            acc += ba * db[i][bb]
                    ke_a[bb] += weight_v * acc
        for a in range(30):
            for bb in range(30):
                if ke[a][bb] != 0.0:
                    stiff[dofs[a]][dofs[bb]] += ke[a][bb]
        elem_data.append((dofs, b_at((0.25, 0.25, 0.25, 0.25))))
    rhs_all = []
    for fx_raw, fy_raw, fz_raw in nodal_forces_n:
        rhs_all.extend([float(_dec(fx_raw, "Fx")), float(_dec(fy_raw, "Fy")),
                        float(_dec(fz_raw, "Fz"))])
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
    disp = [0.0] * ndof
    if free:
        sub = [[stiff[i][j] for j in free] for i in free]
        sol = _solve_linear_float(sub, [rhs_all[i] for i in free])
        for dof, val in zip(free, sol):
            disp[dof] = val
    stresses = []
    for dofs, bmat in elem_data:
        local = [disp[d] for d in dofs]
        strain = [sum(bmat[i][k] * local[k] for k in range(30)) for i in range(6)]
        sig = [diag_n * strain[0] + lam_c * (strain[1] + strain[2]),
               lam_c * strain[0] + diag_n * strain[1] + lam_c * strain[2],
               lam_c * (strain[0] + strain[1]) + diag_n * strain[2],
               mu_s * strain[3], mu_s * strain[4], mu_s * strain[5]]
        stresses.append(tuple(_D(str(v)) for v in sig))
    reactions = tuple(
        _D(str(sum(stiff[d][j] * disp[j] for j in range(ndof)) - rhs_all[d]))
        for d in range(ndof))
    disp_triples = tuple(
        tuple(_D(str(disp[3 * i + k])) for k in range(3)) for i in range(n_nodes))
    return FemTet10Result(disp_triples, tuple(stresses), reactions)

@dataclass(frozen=True)
class FemAxisymResult:
    displacements_m: tuple  # por nodo: (u_r, u_z)
    element_stresses_pa: tuple  # por elemento en el centroide: (σr, σz, σθ, τrz)
    reactions_n: tuple  # plano, 2 por nodo

def fem_axisymmetric_rz(*, nodes: tuple, elements: tuple,
                        youngs_modulus_pa: object, poisson_ratio: object,
                        nodal_forces_n: tuple,
                        fixed_nodes: tuple = (),
                        fixed_dofs: tuple = ()) -> FemAxisymResult:
    """FEM axisimétrico con cuadriláteros Q4 en el semiplano (r, z).

    Elementos de 4 nodos en orden horario (r1,z1),(r2,z1),(r2,z2),(r1,z2);
    deformación circunferencial εθ = u_r/r e integración con peso 2π·r
    (Gauss 2×2). Tensiones (σr, σz, σθ, τrz) en el centroide. Declarado:
    todos los radios deben ser > 0 (sin nodos en el eje: para sólidos con
    eje se emplaza el primer anillo en r>0 o se usa otro modelo); sin
    fuerzas de volumen ni presión como carga distribuida (el usuario da las
    fuerzas nodales equivalentes, p. ej. de presión interior)."""
    if not nodes or not elements:
        raise _fail(ControlStatus.INVALID, "sin nodos o sin elementos")
    e_mod = _pos(youngs_modulus_pa, "módulo de Young")
    nu = _dec(poisson_ratio, "coeficiente de Poisson")
    if not (-1 < nu < _D("0.5")):
        raise _fail(ControlStatus.INVALID, "ν debe estar en (−1, 0.5)")
    n_nodes = len(nodes)
    if len(nodal_forces_n) != n_nodes:
        raise _fail(ControlStatus.INVALID, "una fuerza por nodo")
    pts = []
    for p in nodes:
        v = tuple(_dec(x, "coordenada") for x in p)
        if len(v) != 2:
            raise _fail(ControlStatus.INVALID, "nodo: 2 coordenadas (r, z)")
        if v[0] <= 0:
            raise _fail(ControlStatus.INVALID,
                        "radio debe ser > 0 (sin nodos en el eje en este modelo)")
        pts.append(v)
    ctx = make_context()
    lam = ctx.divide(ctx.multiply(e_mod, nu),
                     ctx.multiply(ctx.add(1, nu), ctx.subtract(1, ctx.multiply(2, nu))))
    mu_s = ctx.divide(e_mod, ctx.multiply(2, ctx.add(1, nu)))
    diag_n = ctx.add(lam, ctx.multiply(2, mu_s))
    dmat = [[diag_n, lam, lam, _D(0)],
            [lam, diag_n, lam, _D(0)],
            [lam, lam, diag_n, _D(0)],
            [_D(0), _D(0), _D(0), mu_s]]
    gauss = ctx.divide(1, decimal_sqrt(3))
    gauss_pts = [(-gauss, -gauss), (gauss, -gauss), (gauss, gauss), (-gauss, gauss)]
    corners_loc = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    ndof = 2 * n_nodes
    stiff = [[_D(0)] * ndof for _ in range(ndof)]
    elem_data = []

    def b_at(xi, eta, coords):
        dn_dloc = [[ctx.multiply(_D("0.25") * sx, ctx.add(1, ctx.multiply(sy, eta))),
                    ctx.multiply(_D("0.25") * sy, ctx.add(1, ctx.multiply(sx, xi)))]
                   for (sx, sy) in corners_loc]
        shape = [ctx.multiply(_D("0.25"), ctx.multiply(ctx.add(1, ctx.multiply(sx, xi)),
                                                       ctx.add(1, ctx.multiply(sy, eta))))
                 for (sx, sy) in corners_loc]
        jac = [[sum((ctx.multiply(dn_dloc[k][a], coords[k][b]) for k in range(4)), _D(0))
                for b in range(2)] for a in range(2)]
        det = ctx.subtract(ctx.multiply(jac[0][0], jac[1][1]),
                           ctx.multiply(jac[0][1], jac[1][0]))
        if det <= 0:
            raise _fail(ControlStatus.INVALID,
                        "elemento invertido o degenerado (detJ ≤ 0)")
        inv = [[ctx.divide(jac[1][1], det), ctx.divide(ctx.minus(jac[0][1]), det)],
               [ctx.divide(ctx.minus(jac[1][0]), det), ctx.divide(jac[0][0], det)]]
        r_g = sum((ctx.multiply(shape[k], coords[k][0]) for k in range(4)), _D(0))
        bmat = [[_D(0)] * 8 for _ in range(4)]
        for k in range(4):
            gr = ctx.add(ctx.multiply(inv[0][0], dn_dloc[k][0]),
                         ctx.multiply(inv[0][1], dn_dloc[k][1]))
            gz = ctx.add(ctx.multiply(inv[1][0], dn_dloc[k][0]),
                         ctx.multiply(inv[1][1], dn_dloc[k][1]))
            bmat[0][2 * k] = gr
            bmat[1][2 * k + 1] = gz
            bmat[2][2 * k] = ctx.divide(shape[k], r_g)
            bmat[3][2 * k] = gz
            bmat[3][2 * k + 1] = gr
        return bmat, det, r_g

    for elem in elements:
        if len(elem) != 4:
            raise _fail(ControlStatus.INVALID, "elemento axisimétrico de 4 nodos")
        idx = []
        for node in elem:
            if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes):
                raise _fail(ControlStatus.INVALID, f"nodo de elemento fuera de rango: {node}")
            idx.append(node)
        coords = [pts[i] for i in idx]
        dofs = []
        for node in idx:
            dofs.extend([2 * node, 2 * node + 1])
        ke = [[_D(0)] * 8 for _ in range(8)]
        for xi, eta in gauss_pts:
            bmat, detj, r_g = b_at(xi, eta, coords)
            weight = ctx.multiply(ctx.multiply(2, decimal_pi()),
                                  ctx.multiply(r_g, detj))
            for a in range(8):
                for bb in range(8):
                    acc = _D(0)
                    for i in range(4):
                        for j in range(4):
                            if dmat[i][j] != 0 and bmat[i][a] != 0 and bmat[j][bb] != 0:
                                acc = ctx.add(acc, ctx.multiply(
                                    ctx.multiply(bmat[i][a], dmat[i][j]), bmat[j][bb]))
                    ke[a][bb] = ctx.add(ke[a][bb], ctx.multiply(weight, acc))
        for a in range(8):
            for bb in range(8):
                stiff[dofs[a]][dofs[bb]] = ctx.add(stiff[dofs[a]][dofs[bb]], ke[a][bb])
        elem_data.append((dofs, coords))
    rhs_all = []
    for fr_raw, fz_raw in nodal_forces_n:
        rhs_all.extend([_dec(fr_raw, "Fr"), _dec(fz_raw, "Fz")])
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
    for dofs, coords in elem_data:
        bmat, _det, _rg = b_at(_D(0), _D(0), coords)
        local = [disp[d] for d in dofs]
        strain = [sum((ctx.multiply(bmat[i][k], local[k]) for k in range(8)), _D(0))
                  for i in range(4)]
        stresses.append(tuple(
            sum((ctx.multiply(dmat[i][j], strain[j]) for j in range(4)), _D(0))
            for i in range(4)))
    reactions = tuple(
        ctx.subtract(sum((ctx.multiply(stiff[d][j], disp[j]) for j in range(ndof)), _D(0)),
                     rhs_all[d]) for d in range(ndof))
    disp_pairs = tuple((disp[2 * i], disp[2 * i + 1]) for i in range(n_nodes))
    return FemAxisymResult(disp_pairs, tuple(stresses), reactions)
