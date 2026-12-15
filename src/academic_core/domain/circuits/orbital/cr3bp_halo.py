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



def _fourier_basis(kind, tau, K=8):
    if kind == "c":
        vals = [math.cos(k * tau) for k in range(K + 1)]
        ders = [-k * math.sin(k * tau) for k in range(K + 1)]
    else:
        vals = [math.sin(k * tau) for k in range(1, K + 1)]
        ders = [k * math.cos(k * tau) for k in range(1, K + 1)]
    return vals, ders


_PARITY = ("c", "s", "c", "s", "c", "s")


def _basis_layout(K=8):
    slices = {}
    off = 0
    for c in range(6):
        n = K + 1 if _PARITY[c] == "c" else K
        slices[c] = slice(off, off + n)
        off += n
    return slices, off


def _eval_series(coeffs, slices, taus):
    out = []
    for tau in taus:
        row = []
        for c in range(6):
            vals, _ = _fourier_basis(_PARITY[c], tau)
            row.append(sum(v * k for v, k in zip(vals, coeffs[slices[c]])))
        out.append(row)
    return out


def _collocation_solve(rows, rhs, n_unknowns):
    """M\u00ednimos cuadrados v\u00eda ecuaciones normales con _solve_lin."""
    ata = [[0.0] * n_unknowns for _ in range(n_unknowns)]
    atb = [0.0] * n_unknowns
    for row, bv in zip(rows, rhs):
        for i in range(n_unknowns):
            if row[i] == 0.0:
                continue
            atb[i] += row[i] * bv
            ri = row[i]
            for j in range(i, n_unknowns):
                ata[i][j] += ri * row[j]
    for i in range(n_unknowns):
        for j in range(i):
            ata[i][j] = ata[j][i]
    return _solve_lin(ata, atb)


def _normal_form_guess(mu_f, l1_x, az):
    """Coeficientes de la forma normal pitchfork en la bifurcaci\u00f3n.

    Devuelve (x0, vy0, T) del guess de tercer orden en Az: planar de
    bifurcaci\u00f3n m\u00e1s correcciones S2 (cuadr\u00e1tica) y S3 (c\u00fabica) por
    colocaci\u00f3n de Fourier sobre la \u00f3rbita planar, con \u03c9_2 fijado por
    la solvabilidad vertical a tercer orden."""
    ax_bif, vy_bif, T_bif = _bifurcation_seed(mu_f, l1_x)
    wb = 2.0 * math.pi / T_bif
    x_bif = l1_x - ax_bif
    M = 64
    nsteps = 6400
    base_traj = _prop([x_bif, 0.0, 0.0, 0.0, vy_bif, 0.0], mu_f, T_bif,
                      n=nsteps, traj=True)[1]
    step_idx = [round(i * nsteps / M) for i in range(M)]
    S0 = [[float(v) for v in base_traj[i]] for i in step_idx]
    taus = [2.0 * math.pi * i / M for i in range(M)]
    pert_traj = _prop([x_bif, 0.0, 1e-7, 0.0, vy_bif, 0.0], mu_f, T_bif,
                      n=nsteps, traj=True)[1]
    S1 = [[(float(pert_traj[idx][c]) - float(base_traj[idx][c])) / 1e-7
           for c in range(6)] for idx in step_idx]
    scale = S1[0][2] or 1.0
    S1 = [[v / scale for v in row] for row in S1]
    # Jacobianos DF en las muestras (diferencias centrales)
    DF = []
    hj = 1e-7
    for s0 in S0:
        J = [[0.0] * 6 for _ in range(6)]
        for jj in range(6):
            sp = list(s0); sm = list(s0)
            sp[jj] += hj; sm[jj] -= hj
            fp = _deriv(sp, mu_f); fm = _deriv(sm, mu_f)
            for ii in range(6):
                J[ii][jj] = (fp[ii] - fm[ii]) / (2 * hj)
        DF.append(J)
    slices, NV = _basis_layout()
    basis_cache = {(m, c): _fourier_basis(_PARITY[c], taus[m])
                   for m in range(M) for c in range(6)}

    def build_L(extra_col=None):
        rows = []
        for m in range(M):
            for c in range(6):
                vals, ders = basis_cache[(m, c)]
                row = [0.0] * (NV + (1 if extra_col is not None else 0))
                sl = slices[c]
                for t_i, dv in enumerate(ders):
                    row[sl.start + t_i] += wb * dv
                for d in range(6):
                    bd, _ = basis_cache[(m, d)]
                    sd = slices[d]
                    coef = DF[m][c][d]
                    for t_i, bv in enumerate(bd):
                        row[sd.start + t_i] -= coef * bv
                if extra_col is not None:
                    row[NV] = extra_col[m][c]
                rows.append(row)
        grow = [0.0] * (NV + (1 if extra_col is not None else 0))
        for t_i in range(slices[2].start, slices[2].stop):
            grow[t_i] = 1.0
        rows.append([v * 1000.0 for v in grow])
        return rows

    def F_samples(Sarr):
        return [list(_deriv(list(s), mu_f)) for s in Sarr]

    F0 = F_samples(S0)

    def add_samples(A, B, scale=1.0):
        return [[A[m][c] + scale * B[m][c] for c in range(6)] for m in range(M)]

    def sub_samples(A, B):
        return [[A[m][c] - B[m][c] for c in range(6)] for m in range(M)]

    hf = 1e-4
    Fp = F_samples(add_samples(S0, S1, hf))
    Fm = F_samples(add_samples(S0, S1, -hf))
    Q2 = [[0.5 * (Fp[m][c] - 2 * F0[m][c] + Fm[m][c]) / hf ** 2
           for c in range(6)] for m in range(M)]
    rows2 = build_L()
    sol2 = _collocation_solve(rows2, [Q2[m][c] for m in range(M) for c in range(6)] + [0.0], NV)
    if sol2 is None:
        raise _fail(ControlStatus.UNSUPPORTED, "forma normal O2 sin soluci\u00f3n")
    S2 = _eval_series(sol2, slices, taus)
    # T\u00e9rmino c\u00fabico: D2F(S1,S2) por polarizaci\u00f3n + (1/6)D3F(S1,S1,S1) por FD
    hh = 1e-4
    def combine(A1, s1, A2, s2):
        return [[S0[m][c] + s1 * A1[m][c] + s2 * A2[m][c] for c in range(6)]
                for m in range(M)]
    fpp = F_samples(combine(S1, hh, S2, hh))
    fpm = F_samples(combine(S1, hh, S2, -hh))
    fmp = F_samples(combine(S1, -hh, S2, hh))
    fmm = F_samples(combine(S1, -hh, S2, -hh))
    Q3 = [[(fpp[m][c] - fpm[m][c] - fmp[m][c] + fmm[m][c]) / (4 * hh * hh)
           for c in range(6)] for m in range(M)]
    hh3 = 1e-3
    fp2 = F_samples(add_samples(S0, S1, 2 * hh3))
    fp1 = F_samples(add_samples(S0, S1, hh3))
    fm1 = F_samples(add_samples(S0, S1, -hh3))
    fm2 = F_samples(add_samples(S0, S1, -2 * hh3))
    for m in range(M):
        for c in range(6):
            Q3[m][c] += (fp2[m][c] - 2 * fp1[m][c] + 2 * fm1[m][c]
                         - fm2[m][c]) / (2 * hh3 ** 3) / 6.0
    # S1' respecto a tau por diferencias centradas sobre la rejilla
    dtau = 2.0 * math.pi / M
    S1p = [[(S1[(m + 1) % M][c] - S1[(m - 1) % M][c]) / (2 * dtau)
            for c in range(6)] for m in range(M)]
    rows3 = build_L(extra_col=S1p)
    sol3 = _collocation_solve(rows3, [Q3[m][c] for m in range(M) for c in range(6)] + [0.0], NV + 1)
    if sol3 is None:
        raise _fail(ControlStatus.UNSUPPORTED, "forma normal O3 sin soluci\u00f3n")
    w2 = sol3[NV]
    S3 = _eval_series(sol3[:NV], slices, taus)
    x0 = x_bif + az ** 2 * S2[0][0] + az ** 3 * S3[0][0]
    vy0 = vy_bif + az ** 2 * S2[0][4] + az ** 3 * S3[0][4]
    T = 2.0 * math.pi / (wb + w2 * az ** 2)
    return x0, vy0, T, float(w2)


def cr3bp_halo_guess(*, mu: object, az: object) -> Cr3bpHaloGuess:
    """Guess de tercer orden en torno a la bifurcaci\u00f3n (forma normal
    pitchfork): IC = planar de bifurcaci\u00f3n + correcciones S2/S3 por
    colocaci\u00f3n de Fourier a lo largo de la \u00f3rbita planar, con \u03c9_2
    fijado por la solvabilidad vertical a tercer orden. NO es el
    desarrollo de Richardson de tercer orden en torno a L1 (intentado
    en la capa 269: cierra sobre la familia vertical porque a primer
    orden en L1 la respuesta planar a \u03c9_v es nula); esta es la
    expansi\u00f3n correcta alrededor del punto de bifurcaci\u00f3n.
    `residual_half_period` se mide propagando el guess: verificado
    1,0e-2 en Az=0,05 (18\u00d7 mejor que el guess lineal de la capa 268);
    en Az=0,15 el residuo sigue siendo grande (0,42) ---fuera del
    rango asint\u00f3tico, usar `cr3bp_halo_orbit`---."""
    mu_v = _pos(mu, "mu")
    mu_f = float(_dec(mu_v, "mu"))
    if not (0.0 < mu_f < 0.5):
        raise _fail(ControlStatus.INVALID, "mu debe estar en (0, 0.5)")
    az_f = float(_dec(az, "Az"))
    if not (0.0 < az_f <= 0.25):
        raise _fail(ControlStatus.INVALID, "Az en (0, 0.25]")
    l1_x = float(cr3bp_collinear_points(mu=mu_v)[1])
    x0, vy0, T, _w2 = _normal_form_guess(mu_f, l1_x, az_f)
    s = _prop([x0, 0.0, az_f, 0.0, vy0, 0.0], mu_f, T / 2)
    res = math.sqrt(s[1] ** 2 + s[3] ** 2 + s[5] ** 2)
    return Cr3bpHaloGuess(_D(str(x0)), _D(str(az_f)), _D(str(vy0)),
                          _D(str(T)), float(res))

# --- Guess Richardson biomodo (tercer orden, dos frecuencias) ---


def _poly_mul(A, B):
    out = {}
    for (i1, j1, k1), c1 in A.items():
        for (i2, j2, k2), c2 in B.items():
            if i1 + i2 + j1 + j2 + k1 + k2 > 3:
                continue
            key = (i1 + i2, j1 + j2, k1 + k2)
            out[key] = out.get(key, 0.0) + c1 * c2
    return out


def _poly_add(A, B, scale=1.0):
    out = dict(A)
    for k, v in B.items():
        out[k] = out.get(k, 0.0) + scale * v
    return out


def _taylor_F(mu_f, l1_x):
    """Polinomios de Taylor (grado<=3) de F en coords. desplazadas a L1."""
    d1 = l1_x + mu_f
    d2 = 1.0 - mu_f - l1_x
    XI = {(1, 0, 0): 1.0}
    ETA = {(0, 1, 0): 1.0}
    ZE = {(0, 0, 1): 1.0}
    ONE = {(0, 0, 0): 1.0}

    def series_inv32(d, sgn):
        u = {(1, 0, 0): sgn * 2.0 / d, (2, 0, 0): 1.0 / d ** 2,
             (0, 2, 0): 1.0 / d ** 2, (0, 0, 2): 1.0 / d ** 2}
        out = dict(ONE)
        term = dict(ONE)
        coeffs = [1.0, -1.5, 15.0 / 8.0, -35.0 / 16.0]
        for kk in range(1, 4):
            term = _poly_mul(term, u)
            out = _poly_add(out, term, coeffs[kk])
        return {k: v / d ** 3 for k, v in out.items()}

    P1 = series_inv32(d1, 1.0)
    P2 = series_inv32(d2, -1.0)
    t1 = _poly_mul(_poly_add(XI, {(0, 0, 0): d1}), P1)
    t2 = _poly_mul(_poly_add(XI, {(0, 0, 0): -d2}), P2)
    base = _poly_add({(0, 0, 0): l1_x}, XI)
    Fxi = _poly_add(base, _poly_add({k: -(1.0 - mu_f) * v for k, v in t1.items()},
                                    {k: -mu_f * v for k, v in t2.items()}))
    Feta = _poly_add(ETA, _poly_add(
        {k: -(1.0 - mu_f) * v for k, v in _poly_mul(ETA, P1).items()},
        {k: -mu_f * v for k, v in _poly_mul(ETA, P2).items()}))
    Fze = _poly_add(
        {k: -(1.0 - mu_f) * v for k, v in _poly_mul(ZE, P1).items()},
        {k: -mu_f * v for k, v in _poly_mul(ZE, P2).items()})
    return Fxi, Feta, Fze


def _sadd(A, B, scale=1.0):
    out = dict(A)
    for k, v in B.items():
        out[k] = out.get(k, 0.0) + scale * v
    return out


def _smul(A, B):
    out = {}
    for (n1, i1, j1), c1 in A.items():
        for (n2, i2, j2), c2 in B.items():
            if n1 + n2 > 3 or abs(i1 + i2) > 6 or abs(j1 + j2) > 6:
                continue
            key = (n1 + n2, i1 + i2, j1 + j2)
            out[key] = out.get(key, 0.0) + c1 * c2
    return out


def _seval_poly(P, X, Y, Z):
    out = {}
    for (i, j, k), c in P.items():
        term = {(0, 0, 0): complex(c)}
        for _ in range(i):
            term = _smul(term, X)
        for _ in range(j):
            term = _smul(term, Y)
        for _ in range(k):
            term = _smul(term, Z)
        out = _sadd(out, term)
    return out


def _deriv_t(S, wp0, wv0, wp2, wv2):
    out = {}
    for (n, i, j), v in S.items():
        out[(n, i, j)] = out.get((n, i, j), 0.0) + v * (1j * i * wp0 + 1j * j * wv0)
        if n + 2 <= 3:
            out[(n + 2, i, j)] = out.get((n + 2, i, j), 0.0) + v * (1j * i * wp2 + 1j * j * wv2)
    return out


def _richardson_coeffs(mu_f, l1_x, gamma):
    """Coeficientes biomodo a tercer orden para un gamma dado.

    Devuelve (params, wp2, wv2, wp0, wv0) con la normalizaci\u00f3n x1=-1
    (en s) y z1=gamma (en s)."""
    Fxi, Feta, Fze = _taylor_F(mu_f, l1_x)
    a_lin = Fxi.get((1, 0, 0), 0.0)
    b_lin = Feta.get((0, 1, 0), 0.0)
    c2z = -Fze.get((0, 0, 1), 0.0)
    disc = (a_lin + b_lin - 4.0) ** 2 - 4.0 * a_lin * b_lin
    wp0 = math.sqrt(max(0.0, (-(a_lin + b_lin - 4.0) + math.sqrt(max(0.0, disc))) / 2.0))
    wv0 = math.sqrt(c2z)

    def build(params):
        X, Y, Z = {}, {}, {}
        for (var, n, i, j), val in params.items():
            Dd = X if var == "x" else Y if var == "y" else Z
            if var == "y":
                if i == 0 and j == 0:
                    continue
                Dd[(n, i, j)] = Dd.get((n, i, j), 0.0) + val / (2j)
                Dd[(n, -i, -j)] = Dd.get((n, -i, -j), 0.0) - val / (2j)
            else:
                if i == 0 and j == 0:
                    Dd[(n, 0, 0)] = Dd.get((n, 0, 0), 0.0) + val
                else:
                    Dd[(n, i, j)] = Dd.get((n, i, j), 0.0) + val / 2
                    Dd[(n, -i, -j)] = Dd.get((n, -i, -j), 0.0) + val / 2
        return X, Y, Z

    def residuals(X, Y, Z, wp2, wv2):
        Xd = _deriv_t(X, wp0, wv0, wp2, wv2)
        Yd = _deriv_t(Y, wp0, wv0, wp2, wv2)
        Zd = _deriv_t(Z, wp0, wv0, wp2, wv2)
        Xdd = _deriv_t(Xd, wp0, wv0, wp2, wv2)
        Ydd = _deriv_t(Yd, wp0, wv0, wp2, wv2)
        Zdd = _deriv_t(Zd, wp0, wv0, wp2, wv2)
        Rx = _sadd(_sadd(Xdd, Yd, -2.0), _seval_poly(Fxi, X, Y, Z), -1.0)
        Ry = _sadd(_sadd(Ydd, Xd, 2.0), _seval_poly(Feta, X, Y, Z), -1.0)
        Rz = _sadd(Zdd, _seval_poly(Fze, X, Y, Z), -1.0)
        return Rx, Ry, Rz

    def eqs(Rx, Ry, Rz, n, targets):
        out = []
        for which, i, j, kind in targets:
            R = {"x": Rx, "y": Ry, "z": Rz}[which].get((n, i, j), 0.0)
            out.append(R.real * 2 if (i + j) > 0 and kind == "c"
                       else R.real if kind == "c" else -2 * R.imag)
        return out

    params = {("x", 1, 1, 0): -1.0, ("z", 1, 0, 1): gamma}

    def solve_ord(n, unk, targets, extra_freq=False):
        base = dict(params)

        def resid(vec):
            pp = dict(base)
            for spec, val in zip(unk, vec[:len(unk)]):
                pp[spec] = float(val)
            wp2v = vec[len(unk)] if extra_freq else 0.0
            wv2v = vec[len(unk) + 1] if extra_freq else 0.0
            X, Y, Z = build(pp)
            Rx, Ry, Rz = residuals(X, Y, Z, wp2v, wv2v)
            return eqs(Rx, Ry, Rz, n, targets)

        nv = len(unk) + (2 if extra_freq else 0)
        f0 = resid([0.0] * nv)
        J = [[0.0] * nv for _ in range(len(f0))]
        for jj in range(nv):
            xx = [0.0] * nv
            xx[jj] = 1e-7
            fj = resid(xx)
            for ii in range(len(f0)):
                J[ii][jj] = (fj[ii] - f0[ii]) / 1e-7
        if len(f0) == nv:
            sol = _solve_lin(J, [-v for v in f0])
        else:
            sol = _solve_lin([J[0]], [-f0[0]])
            if sol is not None:
                sol = sol + [0.0] * (nv - len(sol))
        if sol is None:
            raise _fail(ControlStatus.UNSUPPORTED,
                        "balance biomodo sin soluci\u00f3n")
        for spec, val in zip(unk, sol[:len(unk)]):
            params[spec] = float(val)
        return sol

    solve_ord(1, [("y", 1, 1, 0)], [("x", 1, 0, "c"), ("y", 1, 0, "s")])
    unk2 = [("x", 2, 0, 0), ("x", 2, 2, 0), ("x", 2, 1, 1), ("x", 2, 0, 2),
            ("y", 2, 2, 0), ("y", 2, 1, 1), ("y", 2, 0, 2),
            ("z", 2, 0, 0), ("z", 2, 2, 0), ("z", 2, 1, 1), ("z", 2, 0, 2)]
    tgt2 = [("x", 0, 0, "c"), ("x", 2, 0, "c"), ("x", 1, 1, "c"), ("x", 0, 2, "c"),
            ("y", 2, 0, "s"), ("y", 1, 1, "s"), ("y", 0, 2, "s"),
            ("z", 0, 0, "c"), ("z", 2, 0, "c"), ("z", 1, 1, "c"), ("z", 0, 2, "c")]
    solve_ord(2, unk2, tgt2)
    unk3 = [("x", 3, 3, 0), ("x", 3, 2, 1), ("x", 3, 1, 2), ("x", 3, 0, 3), ("x", 3, 0, 1),
            ("y", 3, 3, 0), ("y", 3, 2, 1), ("y", 3, 1, 2), ("y", 3, 0, 3), ("y", 3, 0, 1), ("y", 3, 1, 0),
            ("z", 3, 3, 0), ("z", 3, 2, 1), ("z", 3, 1, 2), ("z", 3, 0, 3), ("z", 3, 1, 0)]
    tgt3 = [("x", 3, 0, "c"), ("x", 2, 1, "c"), ("x", 1, 2, "c"), ("x", 0, 3, "c"), ("x", 0, 1, "c"), ("x", 1, 0, "c"),
            ("y", 3, 0, "s"), ("y", 2, 1, "s"), ("y", 1, 2, "s"), ("y", 0, 3, "s"), ("y", 0, 1, "s"), ("y", 1, 0, "s"),
            ("z", 3, 0, "c"), ("z", 2, 1, "c"), ("z", 1, 2, "c"), ("z", 0, 3, "c"), ("z", 0, 1, "c"), ("z", 1, 0, "c")]
    sol3 = solve_ord(3, unk3, tgt3, extra_freq=True)
    return params, float(sol3[-2]), float(sol3[-1]), wp0, wv0


def cr3bp_richardson_guess(*, mu: object, az: object) -> Cr3bpHaloGuess:
    """Guess Richardson biomodo de tercer orden (dos frecuencias
    acopladas por la condici\u00f3n de resonancia \u03c9_p(s)=\u03c9_v(s)).

    Coeficientes derivados por balance arm\u00f3nico en torno a L1
    (normalizaci\u00f3n planar a_11=\u22121, raz\u00f3n \u03b3=z1/x1 libre barrida
    por secante hasta Az(s(\u03b3),\u03b3)=az objetivo; s fijado por la
    resonancia). Validez declarada: la serie solo alcanza
    Az\u22480,10 (la resonancia deja de tener soluci\u00f3n real m\u00e1s all\u00e1);
    para Az mayores usar `cr3bp_halo_orbit`. El residuo de medio
    periodo se mide y se devuelve (en Az=0,05: 8,3e-2, frente a
    0,18 del guess lineal de bifurcaci\u00f3n)."""
    mu_v = _pos(mu, "mu")
    mu_f = float(_dec(mu_v, "mu"))
    if not (0.0 < mu_f < 0.5):
        raise _fail(ControlStatus.INVALID, "mu debe estar en (0, 0.5)")
    az_f = float(_dec(az, "Az"))
    if not (0.0 < az_f <= 0.25):
        raise _fail(ControlStatus.INVALID, "Az en (0, 0.25]")
    l1_x = float(cr3bp_collinear_points(mu=mu_v)[1])

    def eval_gamma(gamma):
        pp, wp2, wv2, wp0, wv0 = _richardson_coeffs(mu_f, l1_x, gamma)
        den = wp2 - wv2
        if den == 0.0:
            return None
        s2v = (wv0 - wp0) / den
        if s2v <= 0:
            return None
        s = math.sqrt(s2v)
        az_s = sum((s ** n) * v for (var, n, i, j), v in pp.items() if var == "z")
        return az_s, s, pp, wp2, wv2, wp0, wv0

    gammas = [0.25 * k for k in range(1, 25)]
    vals = []
    for gm in gammas:
        r = eval_gamma(gm)
        if r is not None:
            vals.append((gm, r))
    if not vals or max(v[1][0] for v in vals) < az_f:
        raise _fail(ControlStatus.UNSUPPORTED,
                    "Az fuera del rango de la serie de Richardson (<=~0,10)")
    chosen = None
    for (g0, r0), (g1, r1) in zip(vals, vals[1:]):
        if r0[0] <= az_f <= r1[0] or r1[0] <= az_f <= r0[0]:
            lo, hi, rlo, rhi = g0, g1, r0, r1
            for _ in range(10):
                if rhi[0] == rlo[0]:
                    break
                gm = lo + (az_f - rlo[0]) * (hi - lo) / (rhi[0] - rlo[0])
                rm = eval_gamma(gm)
                if rm is None:
                    break
                if (rm[0] - az_f) * (rlo[0] - az_f) <= 0:
                    hi, rhi = gm, rm
                else:
                    lo, rlo = gm, rm
            chosen = rlo if abs(rlo[0] - az_f) <= abs(rhi[0] - az_f) else rhi
            break
    if chosen is None:
        raise _fail(ControlStatus.UNSUPPORTED,
                    "sin bracket de gamma para el Az objetivo")
    az_s, s, pp, wp2, wv2, wp0, wv0 = chosen
    w_lock = wp0 + wp2 * s * s
    xi0 = sum((s ** n) * v for (var, n, i, j), v in pp.items() if var == "x")
    vy0 = sum((s ** n) * v * (i * (wp0 + wp2 * s * s) + j * (wv0 + wv2 * s * s))
              for (var, n, i, j), v in pp.items() if var == "y")
    x0 = l1_x + xi0
    T = 2.0 * math.pi / w_lock
    st = _prop([x0, 0.0, az_s, 0.0, vy0, 0.0], mu_f, T / 2)
    res = math.sqrt(st[1] ** 2 + st[3] ** 2 + st[5] ** 2)
    return Cr3bpHaloGuess(_D(str(x0)), _D(str(az_s)), _D(str(vy0)),
                          _D(str(T)), float(res))
