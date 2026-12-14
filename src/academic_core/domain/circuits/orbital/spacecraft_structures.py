"""Estructuras: modal FEM de vigas y despliegue de bisagra.

Capa 223: módulo extraído de spacecraft_systems.py por tema (ver AGENTS.md, «Module organization»).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from academic_core.domain.circuits.control.errors import ControlStatus
from .spacecraft_common import _f, _fail, _steps


@dataclass(frozen=True)
class FemModalResult:
    frequencies_hz: tuple
    angular_frequencies_rad_s: tuple
    free_dofs: int

def _chol_lower(mat):
    n = len(mat)
    low = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1):
            s = mat[i][j] - sum(low[i][k] * low[j][k] for k in range(j))
            if i == j:
                if s <= 0:
                    raise _fail(ControlStatus.UNSUPPORTED, "matriz de masa no definida positiva")
                low[i][j] = math.sqrt(s)
            else:
                low[i][j] = s / low[j][j]
    return low

def _solve_lower(low, rhs):
    n = len(low)
    y = [0.0] * n
    for i in range(n):
        y[i] = (rhs[i] - sum(low[i][k] * y[k] for k in range(i))) / low[i][i]
    return y

def _jacobi_eigenvalues(mat):
    n = len(mat)
    a = [row[:] for row in mat]
    for _ in range(100):
        off = math.sqrt(sum(a[i][j] ** 2 for i in range(n) for j in range(n) if i != j))
        if off < 1e-12 * (1.0 + max(abs(a[i][i]) for i in range(n))):
            break
        for p in range(n - 1):
            for q in range(p + 1, n):
                if a[p][q] == 0.0:
                    continue
                tau = (a[q][q] - a[p][p]) / (2.0 * a[p][q])
                t = (1.0 if tau >= 0 else -1.0) / (abs(tau) + math.sqrt(1.0 + tau * tau))
                c = 1.0 / math.sqrt(1.0 + t * t)
                s = t * c
                for k in range(n):
                    akp, akq = a[k][p], a[k][q]
                    a[k][p] = c * akp - s * akq
                    a[k][q] = s * akp + c * akq
                for k in range(n):
                    apk, aqk = a[p][k], a[q][k]
                    a[p][k] = c * apk - s * aqk
                    a[q][k] = s * apk + c * aqk
    return sorted(a[i][i] for i in range(n))

def fem_beam_modal_frequencies(*, elements: tuple, supports: tuple,
                               num_modes: int | None = None) -> FemModalResult:
    """Frecuencias propias de viga Euler-Bernoulli FEM (float declarado):
    elementos (E, I, ρA, L), apoyos (fix_v, fix_θ) por nodo, matriz de masa
    consistente y autovalores generalizados por Cholesky + Jacobi propios."""
    if not elements:
        raise _fail(ControlStatus.INVALID, "se necesita al menos un elemento")
    elems = []
    for e in elements:
        vals = tuple(_f(v, "elemento modal") for v in e)
        if len(vals) != 4 or any(v <= 0 for v in vals):
            raise _fail(ControlStatus.INVALID, "elementos (E, I, ρA, L) positivos")
        elems.append(vals)
    n_nodes = len(elems) + 1
    if len(supports) != n_nodes:
        raise _fail(ControlStatus.INVALID, "un apoyo por nodo")
    fixed = []
    for node, (fix_v, fix_t) in enumerate(supports):
        if not isinstance(fix_v, bool) or not isinstance(fix_t, bool):
            raise _fail(ControlStatus.INVALID, "apoyos: pares de booleanos (fix_v, fix_θ)")
        if fix_v:
            fixed.append(2 * node)
        if fix_t:
            fixed.append(2 * node + 1)
    ndof = 2 * n_nodes
    stiff = [[0.0] * ndof for _ in range(ndof)]
    mass = [[0.0] * ndof for _ in range(ndof)]
    for idx, (e_mod, inertia, rho_a, length) in enumerate(elems):
        b = 0.5 * length
        ei = e_mod * inertia
        ke = [[12 * ei / length ** 3, 6 * ei / length ** 2, -12 * ei / length ** 3, 6 * ei / length ** 2],
              [6 * ei / length ** 2, 4 * ei / length, -6 * ei / length ** 2, 2 * ei / length],
              [-12 * ei / length ** 3, -6 * ei / length ** 2, 12 * ei / length ** 3, -6 * ei / length ** 2],
              [6 * ei / length ** 2, 2 * ei / length, -6 * ei / length ** 2, 4 * ei / length]]
        c0 = rho_a * length / 420.0
        me = [[156, 22 * length, 54, -13 * length],
              [22 * length, 4 * length ** 2, 13 * length, -3 * length ** 2],
              [54, 13 * length, 156, -22 * length],
              [-13 * length, -3 * length ** 2, -22 * length, 4 * length ** 2]]
        dofs = (2 * idx, 2 * idx + 1, 2 * idx + 2, 2 * idx + 3)
        for a in range(4):
            for bb in range(4):
                stiff[dofs[a]][dofs[bb]] += ke[a][bb]
                mass[dofs[a]][dofs[bb]] += c0 * me[a][bb]
        _ = b
    free = [i for i in range(ndof) if i not in set(fixed)]
    if not free:
        raise _fail(ControlStatus.INVALID, "sin grados de libertad libres")
    nf = len(free)
    k_red = [[stiff[i][j] for j in free] for i in free]
    m_red = [[mass[i][j] for j in free] for i in free]
    low = _chol_lower(m_red)
    # A = L^{-1} K L^{-T}: columnas resolviendo L Y = K, filas con L^T.
    y_cols = [_solve_lower(low, [k_red[r][c] for r in range(nf)]) for c in range(nf)]
    y_mat = [[y_cols[c][r] for c in range(nf)] for r in range(nf)]
    # A = Y·L^{-T}: cada fila se resuelve con L (A^T = L^{-1}·Y^T).
    a_mat = [_solve_lower(low, y_mat[r]) for r in range(nf)]
    for i in range(nf):
        for j in range(i + 1, nf):
            v = 0.5 * (a_mat[i][j] + a_mat[j][i])
            a_mat[i][j] = a_mat[j][i] = v
    lambdas = _jacobi_eigenvalues(a_mat)
    omegas = tuple(math.sqrt(max(lam, 0.0)) for lam in lambdas)
    freqs = tuple(w / (2.0 * math.pi) for w in omegas)
    if num_modes is not None:
        if isinstance(num_modes, bool) or not isinstance(num_modes, int) or num_modes < 1:
            raise _fail(ControlStatus.INVALID, "num_modes: entero >= 1")
        omegas, freqs = omegas[:num_modes], freqs[:num_modes]
    return FemModalResult(freqs, omegas, nf)

@dataclass(frozen=True)
class HingeDeploymentResult:
    final_angle_rad: float
    final_rate_rad_s: float
    latched: bool
    steps: int

def hinge_deployment_simulation(*, moment_of_inertia_kg_m2: object,
                                spring_torque_n_m: object, damping_n_m_s_rad: object,
                                target_angle_rad: object, duration_s: object,
                                step_s: object, initial_angle_rad: object = 0,
                                initial_rate_rad_s: object = 0) -> HingeDeploymentResult:
    """Despliegue 1-GDL con muelle constante hacia el latch y amortiguador:
    I·θ¨ = τ_muelle·sign(θ_destino−θ) − c·θ˙, con topes [0, θ_destino] y latch
    al cruzar (sin rebote modelado: al latchear θ queda fijo)."""
    inertia = _f(moment_of_inertia_kg_m2, "inercia")
    if inertia <= 0:
        raise _fail(ControlStatus.INVALID, "inercia > 0")
    tau_s = _f(spring_torque_n_m, "par de muelle")
    damp = _f(damping_n_m_s_rad, "amortiguamiento")
    if tau_s < 0 or damp < 0:
        raise _fail(ControlStatus.INVALID, "par de muelle y amortiguamiento >= 0")
    target = _f(target_angle_rad, "ángulo destino")
    if target <= 0:
        raise _fail(ControlStatus.INVALID, "ángulo destino > 0")
    angle = _f(initial_angle_rad, "ángulo inicial")
    rate = _f(initial_rate_rad_s, "velocidad inicial")
    if not (0 <= angle <= target):
        raise _fail(ControlStatus.INVALID, "ángulo inicial fuera de [0, destino]")
    duration = _f(duration_s, "duración")
    step = _f(step_s, "paso")
    n_steps, h = _steps(duration, step, "bisagra")
    latched = angle >= target

    def deriv(a, r):
        if latched:
            return r, 0.0
        direction = 1.0 if target > a else (-1.0 if target < a else 0.0)
        return r, (tau_s * direction - damp * r) / inertia

    for _ in range(n_steps):
        if latched:
            break
        k1a, k1r = deriv(angle, rate)
        k2a, k2r = deriv(angle + 0.5 * h * k1a, rate + 0.5 * h * k1r)
        k3a, k3r = deriv(angle + 0.5 * h * k2a, rate + 0.5 * h * k2r)
        k4a, k4r = deriv(angle + h * k3a, rate + h * k3r)
        angle = angle + h * (k1a + 2 * k2a + 2 * k3a + k4a) / 6.0
        rate = rate + h * (k1r + 2 * k2r + 2 * k3r + k4r) / 6.0
        if angle >= target:
            angle, rate, latched = target, 0.0, True
        elif angle <= 0.0:
            angle, rate = 0.0, max(rate, 0.0)
    return HingeDeploymentResult(angle, rate, latched, n_steps)
