"""Halo CR3BP por bifurcaci\u00f3n planar con Az fija (capa 266).

El kernel halo retirado en las rondas 28-30 fallaba porque el LM libre
colapsaba a la rama trivial (Az=0) cerca de la bifurcaci\u00f3n 1:1 de la
familia Lyapunov planar. Este m\u00f3dulo cambia el planteamiento:

1. Familia planar por continuaci\u00f3n en Ax (corrector de medio periodo
   con x0 clavado en L1-Ax), hasta localizar por bisecci\u00f3n el punto
   donde los autovalores verticales del monodromo dejan de ser
   complejos (fase vertical = 2\u03c0; para Tierra-Luna, Ax\u22480,01352).
2. Corrector halo con **Az (z0) fijada** como par\u00e1metro de
   continuaci\u00f3n: inc\u00f3gnitas (x0, vy0, T) e IC (x0,0,Az,0,vy0,0);
   condiciones (y,vx,vz)(T/2)=0. La rama trivial tiene Az=0, as\u00ed que
   fijar Az>0 la excluye por construcci\u00f3n. Continuaci\u00f3n en Az
   desde 0,002 con pasos adaptativos (al fallar, paso a la mitad).
3. Verificaci\u00f3n final: propagaci\u00f3n de periodo completo con paso
   fino; si la periodicidad no cierra a <1e-7 (unidades can\u00f3nicas),
   UNSUPPORTED —nunca se devuelve una \u00f3rbita no convergida.

Float como el resto del CR3BP del repo; \u03bc y Az entran como datos.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlStatus
from .monte_carlo_cr3bp import _D, cr3bp_collinear_points
from .spacecraft_common import _dec, _fail, _pos


@dataclass(frozen=True)
class Cr3bpHaloResult:
    x0: Decimal
    z0: Decimal
    vy0: Decimal
    period_tu: Decimal
    residual_half_period: float
    periodicity_residual: float
    jacobi: Decimal
    jacobi_drift: float
    x_amplitude: Decimal
    z_min: Decimal
    z_max: Decimal


def _deriv(s, mu):
    x, y, z, vx, vy, vz = s
    r1sq = (x + mu) ** 2 + y * y + z * z
    r2sq = (x - 1.0 + mu) ** 2 + y * y + z * z
    r1 = r1sq ** 1.5
    r2 = r2sq ** 1.5
    return (vx, vy, vz,
            2 * vy + x - (1 - mu) * (x + mu) / r1 - mu * (x - 1.0 + mu) / r2,
            -2 * vx + y - (1 - mu) * y / r1 - mu * y / r2,
            -(1 - mu) * z / r1 - mu * z / r2)


def _prop(s0, mu, T, n=3000, traj=False):
    s = list(s0)
    h = T / n
    out = [tuple(s)] if traj else None
    for _ in range(n):
        k1 = _deriv(s, mu)
        s2 = [s[i] + 0.5 * h * k1[i] for i in range(6)]
        k2 = _deriv(s2, mu)
        s3 = [s[i] + 0.5 * h * k2[i] for i in range(6)]
        k3 = _deriv(s3, mu)
        s4 = [s[i] + h * k3[i] for i in range(6)]
        k4 = _deriv(s4, mu)
        s = [s[i] + h * (k1[i] + 2 * k2[i] + 2 * k3[i] + k4[i]) / 6.0
             for i in range(6)]
        if traj:
            out.append(tuple(s))
    return (s, out) if traj else s


def _solve_lin(A, b):
    n = len(b)
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(M[r][col]))
        if abs(M[piv][col]) < 1e-300:
            return None
        M[col], M[piv] = M[piv], M[col]
        for r in range(n):
            if r != col and M[r][col] != 0.0:
                f = M[r][col] / M[col][col]
                for c in range(col, n + 1):
                    M[r][c] -= f * M[col][c]
    return [M[i][n] / M[i][i] for i in range(n)]


def _newton(fun, x0, bounds, iters=40):
    x = list(x0)
    f = fun(x)
    nrm = math.sqrt(sum(v * v for v in f))
    for _ in range(iters):
        if nrm < 1e-11:
            break
        J = [[0.0] * len(x) for _ in range(len(f))]
        for j in range(len(x)):
            dx = [0.0] * len(x)
            dx[j] = 1e-7 * max(1.0, abs(x[j]))
            fj = fun([x[i] + dx[i] for i in range(len(x))])
            for i in range(len(f)):
                J[i][j] = (fj[i] - f[i]) / dx[j]
        step = _solve_lin(J, [-v for v in f])
        if step is None:
            break
        lam = 1.0
        ok = False
        for _try in range(40):
            xn = [x[i] + lam * step[i] for i in range(len(x))]
            if not all(bounds[i][0] <= xn[i] <= bounds[i][1]
                       for i in range(len(xn))):
                lam *= 0.5
                continue
            fn = fun(xn)
            nn = math.sqrt(sum(v * v for v in fn))
            if nn < nrm:
                x, f, nrm = xn, fn, nn
                ok = True
                break
            lam *= 0.5
        if not ok:
            break
    return x, nrm


def _planar_solve(mu, l1_x, ax, seed):
    x0 = l1_x - ax

    def fun(p):
        vy, T = p
        s = _prop([x0, 0.0, 0.0, 0.0, vy, 0.0], mu, T / 2)
        return [s[1], s[3]]

    return _newton(fun, seed, [(-2.0, 2.0), (0.5, 10.0)])


def _vertical_imag(mu, ax, vy, T, l1_x):
    base = _prop([l1_x - ax, 0, 0, 0, vy, 0], mu, T)
    cols = []
    for dz, dvz in ((1e-6, 0.0), (0.0, 1e-6)):
        s = _prop([l1_x - ax, 0, dz, 0, vy, dvz], mu, T)
        cols.append(tuple((s[i] - base[i]) / 1e-6 for i in (2, 5)))
    b00, b10 = cols[0]
    b01, b11 = cols[1]
    tr = b00 + b11
    det = b00 * b11 - b01 * b10
    disc = tr * tr - 4.0 * det
    return math.sqrt(max(0.0, -disc)) / 2.0


def _halo_solve(mu, az, seed3):
    def fun(p):
        x0, vy, T = p
        s = _prop([x0, 0.0, az, 0.0, vy, 0.0], mu, T / 2)
        return [s[1], s[3], s[5]]

    return _newton(fun, seed3, [(0.5, 1.2), (-2.0, 2.0), (0.5, 10.0)])


def _jacobi(s, mu):
    x, y, z, vx, vy, vz = s
    r1 = math.sqrt((x + mu) ** 2 + y * y + z * z)
    r2 = math.sqrt((x - 1.0 + mu) ** 2 + y * y + z * z)
    return (x * x + y * y + z * z + 2.0 * (1 - mu) / r1 + 2.0 * mu / r2
            - (vx * vx + vy * vy + vz * vz))


def _bifurcation_seed(mu_f, l1_x):
    """Semilla planar en la bifurcaci\u00f3n 1:1: barrido en
    Ax=0,001, continuaci\u00f3n planar hasta Ax=0,02 y bisecci\u00f3n
    sobre la parte imaginaria vertical. Devuelve
    (ax_bif, vy_bif, T_bif); UNSUPPORTED si no se localiza."""
    seed = None
    for vg_i in range(1, 81):
        cand, res = _planar_solve(mu_f, l1_x, 0.001, [0.01 * vg_i, 2.7])
        if res < 1e-9:
            seed = cand
            break
    if seed is None:
        raise _fail(ControlStatus.UNSUPPORTED,
                    "sin semilla planar en Ax=0,001")
    prev_ax, prev_seed = 0.001, seed
    bracket = None
    ax = 0.002
    while ax <= 0.0201:
        sol, res = _planar_solve(mu_f, l1_x, ax, prev_seed)
        if res > 1e-9:
            break
        if _vertical_imag(mu_f, ax, sol[0], sol[1], l1_x) == 0.0:
            bracket = (prev_ax, ax, prev_seed, sol)
            break
        prev_ax, prev_seed = ax, sol
        ax += 0.001
    if bracket is None:
        raise _fail(ControlStatus.UNSUPPORTED,
                    "bifurcaci\u00f3n planar no localizada en Ax<=0,02")
    lo, hi, slo = bracket[0], bracket[1], list(bracket[2])
    for _ in range(12):
        mid = 0.5 * (lo + hi)
        sol, res = _planar_solve(mu_f, l1_x, mid, slo)
        if res > 1e-9:
            raise _fail(ControlStatus.UNSUPPORTED,
                        "continuaci\u00f3n planar rota en bisecci\u00f3n")
        if _vertical_imag(mu_f, mid, sol[0], sol[1], l1_x) > 1e-9:
            lo, slo = mid, list(sol)
        else:
            hi = mid
    ax_bif = 0.5 * (lo + hi)
    sol_bif, res_bif = _planar_solve(mu_f, l1_x, ax_bif, slo)
    if res_bif > 1e-9:
        raise _fail(ControlStatus.UNSUPPORTED,
                    "sin soluci\u00f3n planar en la bifurcaci\u00f3n")
    return ax_bif, sol_bif[0], sol_bif[1]

def cr3bp_halo_orbit(*, mu: object, az_target: object) -> Cr3bpHaloResult:
    """\u00d3rbita halo alrededor de L1 por continuaci\u00f3n con Az fijada.

    `mu` en (0, 0.5) y `az_target` en (0, 0,25] (amplitud z inicial en
    unidades can\u00f3nicas). Internamente: familia planar por continuaci\u00f3n
    en Ax hasta la bifurcaci\u00f3n 1:1 (bisecci\u00f3n sobre la parte imaginaria
    vertical), siembra con Az=0,002 y continuaci\u00f3n adaptativa en Az
    hasta el objetivo; verificaci\u00f3n de periodo completo al final.
    Si cualquier etapa no converge: UNSUPPORTED (nunca se devuelve una
    \u00f3rbita no corregida)."""
    mu_v = _pos(mu, "mu")
    mu_f = float(_dec(mu_v, "mu"))
    if not (0.0 < mu_f < 0.5):
        raise _fail(ControlStatus.INVALID, "mu debe estar en (0, 0.5)")
    az_t = float(_dec(az_target, "Az objetivo"))
    if not (0.0 < az_t <= 0.25):
        raise _fail(ControlStatus.INVALID, "Az objetivo en (0, 0.25]")
    l1_x = float(cr3bp_collinear_points(mu=mu_v)[1])
    ax_bif, vy_bif, T_bif = _bifurcation_seed(mu_f, l1_x)
    sol_bif = [vy_bif, T_bif]
    # Continuaci\u00f3n halo en Az con pasos adaptativos
    seed3 = [l1_x - ax_bif, sol_bif[0], sol_bif[1]]
    az = 0.0
    step_az = 0.002
    sol = None
    res_h = math.inf
    guard = 0
    while az < az_t and guard < 400:
        guard += 1
        nxt = min(az_t, az + step_az)
        cand, res_c = _halo_solve(mu_f, nxt, seed3)
        if res_c < 1e-9:
            az, sol, res_h, seed3 = nxt, cand, res_c, list(cand)
            step_az = min(0.02, step_az * 1.5)
        else:
            step_az *= 0.5
            if step_az < 1e-4:
                break
    if sol is None or az < az_t or res_h > 1e-9:
        raise _fail(ControlStatus.UNSUPPORTED,
                    "corrector halo sin convergencia en la continuaci\u00f3n en Az")
    x0, vy0, T = sol
    ic = [x0, 0.0, az_t, 0.0, vy0, 0.0]
    sf, traj = _prop(ic, mu_f, T, n=6000, traj=True)
    per_res = math.sqrt(sum((sf[i] - ic[i]) ** 2 for i in range(6)))
    if per_res > 1e-7:
        raise _fail(ControlStatus.UNSUPPORTED,
                    "periodicidad de periodo completo no verificada")
    jac0 = _jacobi(ic, mu_f)
    jac1 = _jacobi(sf, mu_f)
    xs = [s[0] for s in traj]
    zs = [s[2] for s in traj]
    return Cr3bpHaloResult(
        _D(str(x0)), _D(str(az_t)), _D(str(vy0)), _D(str(T)),
        float(res_h), float(per_res), _D(str(jac0)),
        float(abs(jac1 - jac0)),
        _D(str((max(xs) - min(xs)) / 2.0)),
        _D(str(min(zs))), _D(str(max(zs))))


@dataclass(frozen=True)
class Cr3bpHaloGuess:
    x0: Decimal
    z0: Decimal
    vy0: Decimal
    period_tu: Decimal
    residual_half_period: float


def cr3bp_halo_guess(*, mu: object, az: object) -> Cr3bpHaloGuess:
    """Guess de primer orden en la bifurcaci\u00f3n (modo lineal vertical):
    IC planar del punto de bifurcaci\u00f3n m\u00e1s (0,0,Az,0,0,0) y
    periodo planar. El autovector vertical en el cruce cumple
    vz/z\u22480 (verificado: 2e-8 para Tierra-Luna), coherente con el
    cruce perpendicular al plano xz. NO es el desarrollo de
    Richardson de tercer orden en torno a L1 (balance arm\u00f3nico a
    tercer orden no derivado aqu\u00ed): es el modo lineal de la
    bifurcaci\u00f3n, con residuo de medio periodo medido O(Az)
    (1,2e-2 en Az=0,01; 0,18 en Az=0,05). El corrector con Az fija
    converge desde este guess para Az\u22640,05 (verificado); para Az
    mayores usar `cr3bp_halo_orbit` (continuaci\u00f3n)."""
    mu_v = _pos(mu, "mu")
    mu_f = float(_dec(mu_v, "mu"))
    if not (0.0 < mu_f < 0.5):
        raise _fail(ControlStatus.INVALID, "mu debe estar en (0, 0.5)")
    az_f = float(_dec(az, "Az"))
    if not (0.0 < az_f <= 0.25):
        raise _fail(ControlStatus.INVALID, "Az en (0, 0.25]")
    l1_x = float(cr3bp_collinear_points(mu=mu_v)[1])
    ax_bif, vy_bif, T_bif = _bifurcation_seed(mu_f, l1_x)
    x0 = l1_x - ax_bif
    s = _prop([x0, 0.0, az_f, 0.0, vy_bif, 0.0], mu_f, T_bif / 2)
    res = math.sqrt(s[1] ** 2 + s[3] ** 2 + s[5] ** 2)
    return Cr3bpHaloGuess(_D(str(x0)), _D(str(az_f)), _D(str(vy_bif)),
                          _D(str(T_bif)), float(res))

