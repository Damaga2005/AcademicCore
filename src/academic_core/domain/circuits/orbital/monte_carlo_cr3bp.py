"""Propagacion Monte Carlo orbital y puntos/propagacion CR3BP.

Capa 255: modulo extraido de advanced_orbit.py por tema (ver AGENTS.md, Module organization).
"""

from __future__ import annotations

import math
from academic_core.domain.circuits.control.errors import ControlStatus
from dataclasses import dataclass
from decimal import Decimal
from .orbit_common import _D, _dec, _fail, _pos, _vec3


@dataclass(frozen=True)
class MonteCarloResult:
    position_mean_m: tuple
    position_std_m: tuple
    velocity_mean_m_s: tuple
    velocity_std_m_s: tuple
    radius_mean_m: Decimal
    radius_std_m: Decimal
    num_samples: int

def _cholesky6(cov):
    """Cholesky float 6×6; covarianza no definida positiva → UNSUPPORTED."""
    n = 6
    chol = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1):
            s = cov[i][j] - sum(chol[i][k] * chol[j][k] for k in range(j))
            if i == j:
                if s < -1e-9 * max(1.0, abs(cov[i][i])):
                    raise _fail(ControlStatus.UNSUPPORTED,
                                "la covarianza no es definida positiva")
                chol[i][j] = math.sqrt(max(s, 0.0))
            elif chol[j][j] > 0.0:
                chol[i][j] = s / chol[j][j]
            elif abs(s) > 1e-9 * max(1.0, abs(cov[i][i]), abs(cov[j][j])):
                raise _fail(ControlStatus.UNSUPPORTED,
                            "la covarianza no es definida positiva")
            else:
                chol[i][j] = 0.0
    return chol

def monte_carlo_orbital_propagation(*, nominal_r_m: tuple, nominal_v_m_s: tuple,
                                    covariance_6x6: tuple, mu_m3_s2: object,
                                    dt_s: object, num_samples: int,
                                    seed: int) -> MonteCarloResult:
    """Monte Carlo de propagación kepleriana dos-cuerpos con estado inicial gaussiano.

    Muestrea el estado inicial nominal + L·z (covarianza 6×6 dada, semilla
    determinista) y propaga cada muestra con RK4 de dos cuerpos (paso interno
    ≈30 s). Estadística poblacional (ddof=0) del estado final. En float
    (declarado): pensado para dispersiones de misión, no para efemérides."""
    import random as _random

    r0_nom = _vec3(nominal_r_m, "r nominal")
    v0_nom = _vec3(nominal_v_m_s, "v nominal")
    mu_v = _pos(mu_m3_s2, "mu")
    dt_v = _dec(dt_s, "dt")
    if isinstance(num_samples, bool) or not isinstance(num_samples, int) or num_samples < 1:
        raise _fail(ControlStatus.INVALID, "num_samples: entero >= 1")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise _fail(ControlStatus.INVALID, "seed: entero")
    if len(covariance_6x6) != 6 or any(len(row) != 6 for row in covariance_6x6):
        raise _fail(ControlStatus.INVALID, "covariance_6x6: matriz 6x6")
    cov = [[float(_dec(covariance_6x6[i][j], "covarianza")) for j in range(6)]
           for i in range(6)]
    chol = _cholesky6(cov)
    mu_f = float(mu_v)
    dt_f = float(dt_v)
    steps = max(50, math.ceil(abs(dt_f) / 30.0)) if dt_f != 0 else 1
    if num_samples * steps > 2000000:
        raise _fail(ControlStatus.UNSUPPORTED,
                    "trabajo excesivo (muestras × pasos): reduce muestras o dt")
    h_step = dt_f / steps
    rng = _random.Random(seed)
    finals_r = []
    finals_v = []
    radii = []

    def accel(rx, ry, rz):
        r2 = rx * rx + ry * ry + rz * rz
        inv_r3 = 1.0 / (r2 * math.sqrt(r2))
        return -mu_f * rx * inv_r3, -mu_f * ry * inv_r3, -mu_f * rz * inv_r3

    for _sample in range(num_samples):
        z = [rng.gauss(0.0, 1.0) for _ in range(6)]
        delta = [sum(chol[i][j] * z[j] for j in range(6)) for i in range(6)]
        state = [float(r0_nom[a]) + delta[a] for a in range(3)] \
            + [float(v0_nom[a]) + delta[3 + a] for a in range(3)]
        for _step in range(steps):
            def deriv(s):
                ax, ay, az = accel(s[0], s[1], s[2])
                return [s[3], s[4], s[5], ax, ay, az]

            k1 = deriv(state)
            s2 = [state[i] + 0.5 * h_step * k1[i] for i in range(6)]
            k2 = deriv(s2)
            s3 = [state[i] + 0.5 * h_step * k2[i] for i in range(6)]
            k3 = deriv(s3)
            s4 = [state[i] + h_step * k3[i] for i in range(6)]
            k4 = deriv(s4)
            state = [state[i] + h_step * (k1[i] + 2 * k2[i] + 2 * k3[i] + k4[i]) / 6.0
                     for i in range(6)]
        finals_r.append(state[:3])
        finals_v.append(state[3:])
        radii.append(math.sqrt(sum(x * x for x in state[:3])))

    def mean_std(values):
        mean = sum(values) / len(values)
        var = sum((v - mean) ** 2 for v in values) / len(values)
        return mean, math.sqrt(var)

    pos_mean, pos_std, vel_mean, vel_std = [], [], [], []
    for a in range(3):
        m_, s_ = mean_std([f[a] for f in finals_r])
        pos_mean.append(m_)
        pos_std.append(s_)
        m_, s_ = mean_std([f[a] for f in finals_v])
        vel_mean.append(m_)
        vel_std.append(s_)
    rad_mean, rad_std = mean_std(radii)
    return MonteCarloResult(
        tuple(_D(str(v)) for v in pos_mean), tuple(_D(str(v)) for v in pos_std),
        tuple(_D(str(v)) for v in vel_mean), tuple(_D(str(v)) for v in vel_std),
        _D(str(rad_mean)), _D(str(rad_std)), num_samples)

@dataclass(frozen=True)
class Cr3bpResult:
    final_state: tuple
    jacobi_initial: Decimal
    jacobi_final: Decimal

def _cr3bp_f(x, mu_f):
    d1 = max(abs(x + mu_f), 1e-12)
    d2 = max(abs(x - 1.0 + mu_f), 1e-12)
    return (x - (1.0 - mu_f) * (x + mu_f) / d1 ** 3
            - mu_f * (x - 1.0 + mu_f) / d2 ** 3)

def cr3bp_collinear_points(*, mu: object) -> tuple:
    """Puntos de Lagrange colineales L3 < L1 < L2 del CR3BP plano (unidades canónicas).

    Raíces de f(x) = x − (1−μ)(x+μ)/|x+μ|³ − μ(x−1+μ)/|x−1+μ|³ por barrido con
    bisección; μ ∈ (0, 0.5) exigido (orden de los primarios)."""
    mu_v = _pos(mu, "mu")
    mu_f = float(mu_v)
    if not (0.0 < mu_f < 0.5):
        raise _fail(ControlStatus.INVALID, "mu debe estar en (0, 0.5)")
    roots = []
    prev_x = -2.0
    prev_f = _cr3bp_f(prev_x, mu_f)
    steps = 4000
    for i in range(1, steps + 1):
        x = -2.0 + 4.0 * i / steps
        if abs(x + mu_f) < 1e-9 or abs(x - 1.0 + mu_f) < 1e-9:
            prev_x, prev_f = x, None
            continue
        fx = _cr3bp_f(x, mu_f)
        crosses_singularity = ((prev_x + mu_f) * (x + mu_f) < 0
                             or (prev_x - 1.0 + mu_f) * (x - 1.0 + mu_f) < 0)
        if prev_f is not None and fx == 0.0 and not crosses_singularity:
            roots.append(x)
        elif prev_f is not None and fx * prev_f < 0 and not crosses_singularity:
            lo, hi = prev_x, x
            flo = prev_f
            for _ in range(200):
                mid = 0.5 * (lo + hi)
                fm = _cr3bp_f(mid, mu_f)
                if flo * fm <= 0:
                    hi = mid
                else:
                    lo, flo = mid, fm
            roots.append(0.5 * (lo + hi))
        prev_x, prev_f = x, fx
    if len(roots) != 3:
        raise _fail(ControlStatus.UNSUPPORTED,
                    f"se esperaban 3 puntos colineales y se hallaron {len(roots)}")
    roots_sorted = sorted(roots)
    return tuple(_D(str(v)) for v in roots_sorted)

def cr3bp_propagate(*, state0: tuple, mu: object, duration_tu: object,
                    step_tu: object) -> Cr3bpResult:
    """Propaga el CR3BP plano (RK4 en float, unidades canónicas) y devuelve el
    estado final con la constante de Jacobi inicial/final (invariante)."""
    mu_v = _pos(mu, "mu")
    mu_f = float(mu_v)
    if not (0.0 < mu_f < 0.5):
        raise _fail(ControlStatus.INVALID, "mu debe estar en (0, 0.5)")
    if len(state0) != 4:
        raise _fail(ControlStatus.INVALID, "state0: (x, y, vx, vy)")
    state = [float(_dec(v, "estado CR3BP")) for v in state0]
    duration = float(_dec(duration_tu, "duración"))
    step = float(_pos(step_tu, "paso"))
    n_steps = int(math.ceil(abs(duration) / step)) if duration != 0 else 0
    if n_steps > 2000000:
        raise _fail(ControlStatus.UNSUPPORTED, "demasiados pasos CR3BP")

    def jacobi(s):
        r1 = math.hypot(s[0] + mu_f, s[1])
        r2 = math.hypot(s[0] - 1.0 + mu_f, s[1])
        return (s[0] ** 2 + s[1] ** 2 + 2.0 * (1.0 - mu_f) / r1
                + 2.0 * mu_f / r2 - (s[2] ** 2 + s[3] ** 2))

    def deriv(s):
        x, y, vx, vy = s
        r1sq = (x + mu_f) ** 2 + y * y
        r2sq = (x - 1.0 + mu_f) ** 2 + y * y
        r1 = math.sqrt(r1sq)
        r2 = math.sqrt(r2sq)
        ax = 2 * vy + x - (1.0 - mu_f) * (x + mu_f) / (r1sq * r1) \
            - mu_f * (x - 1.0 + mu_f) / (r2sq * r2)
        ay = -2 * vx + y - (1.0 - mu_f) * y / (r1sq * r1) - mu_f * y / (r2sq * r2)
        return [vx, vy, ax, ay]

    jacobi0 = jacobi(state)
    h_step = duration / n_steps if n_steps else 0.0
    for _ in range(n_steps):
        k1 = deriv(state)
        s2 = [state[i] + 0.5 * h_step * k1[i] for i in range(4)]
        k2 = deriv(s2)
        s3 = [state[i] + 0.5 * h_step * k2[i] for i in range(4)]
        k3 = deriv(s3)
        s4 = [state[i] + h_step * k3[i] for i in range(4)]
        k4 = deriv(s4)
        state = [state[i] + h_step * (k1[i] + 2 * k2[i] + 2 * k3[i] + k4[i]) / 6.0
                 for i in range(4)]
    return Cr3bpResult(tuple(_D(str(v)) for v in state),
                       _D(str(jacobi0)), _D(str(jacobi(state))))
