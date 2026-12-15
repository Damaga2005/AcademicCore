"""Determinacion orbital batch y secuencial desde medidas de rango.

Capa 255: modulo extraido de advanced_orbit.py por tema (ver AGENTS.md, Module organization).
"""

from __future__ import annotations

import math
from academic_core.domain.circuits.control.errors import ControlStatus
from academic_core.domain.circuits.math import decimal_atan2, decimal_cos, decimal_pi, decimal_sin, decimal_sqrt, make_context
from academic_core.domain.circuits.orbital.state_vector import propagate_state
from dataclasses import dataclass
from decimal import Decimal
from .collision_avoidance import _stm_fd
from .orbit_common import _D, _asin_dec, _dec, _dot, _fail, _invert_matrix, _norm, _pos, _solve, _sub, _vec3


@dataclass(frozen=True)
class OrbitDetermination:
    r_vec_m: tuple
    v_vec_m_s: tuple
    covariance: tuple
    rms_residual_m: Decimal
    iterations: int
    variance_estimate_m2: Decimal

def batch_orbit_determination(*, station_positions_m: tuple, measurement_times_s: tuple,
                              measured_ranges_m: tuple, initial_r_m: tuple,
                              initial_v_m_s: tuple, mu_m3_s2: object,
                              max_iterations: int = 20) -> OrbitDetermination:
    """Batch Gauss-Newton sobre el estado inicial (epoch t=0) desde rangos a estaciones
    fijas en el marco inercial (limitación declarada: sin rotación terrestre). Propaga
    dos cuerpos (Kepler universal) y jacobiano por diferencias finitas hacia adelante.
    La varianza se estima de los residuos si hay grados de libertad; si m=6, unitaria."""
    mu = _pos(mu_m3_s2, "mu")
    stations = [_vec3(s, "estación") for s in station_positions_m]
    times = [_dec(t, "tiempo de medida") for t in measurement_times_s]
    ranges = [_pos(r, "rango medido") for r in measured_ranges_m]
    if not (len(stations) == len(times) == len(ranges)):
        raise _fail(ControlStatus.INVALID, "una estación y un rango por medida")
    if len(times) < 6:
        raise _fail(ControlStatus.INVALID, "hacen falta ≥ 6 medidas para 6 incógnitas")
    if isinstance(max_iterations, bool) or not isinstance(max_iterations, int) \
            or max_iterations < 1:
        raise _fail(ControlStatus.INVALID, "max_iterations: entero ≥ 1")
    ctx = make_context()
    state = list(_vec3(initial_r_m, "r inicial")) + list(_vec3(initial_v_m_s, "v inicial"))
    steps_fd = [_D("0.5"), _D("0.5"), _D("0.5"),
                _D("0.0005"), _D("0.0005"), _D("0.0005")]

    def ranges_of(st):
        out = []
        for s, t in zip(stations, times):
            prop = propagate_state(tuple(st[:3]), tuple(st[3:]), t, mu)
            r_t = _vec3(prop.r_vec, "r(t)")
            out.append(_norm(ctx, _sub(ctx, r_t, s)))
        return out

    base_ranges = ranges_of(state)
    iterations = 0
    converged = False
    for it in range(1, max_iterations + 1):
        iterations = it
        res = [ctx.subtract(base_ranges[i], ranges[i]) for i in range(len(times))]
        jac = [[_D(0)] * 6 for _ in range(len(times))]
        for k in range(6):
            perturbed = list(state)
            perturbed[k] = ctx.add(perturbed[k], steps_fd[k])
            pr = ranges_of(perturbed)
            for i in range(len(times)):
                jac[i][k] = ctx.divide(ctx.subtract(pr[i], base_ranges[i]), steps_fd[k])
        ata = [[sum((ctx.multiply(jac[i][a], jac[i][bb]) for i in range(len(times))), _D(0))
                for bb in range(6)] for a in range(6)]
        atg = [sum((ctx.multiply(jac[i][a], res[i]) for i in range(len(times))), _D(0))
               for a in range(6)]
        delta = _solve([list(row) for row in ata], [ctx.minus(v) for v in atg], ctx)
        state = [ctx.add(state[i], delta[i]) for i in range(6)]
        base_ranges = ranges_of(state)
        if max(ctx.abs(v) for v in delta[:3]) < _D("1E-7") and \
                max(ctx.abs(v) for v in delta[3:]) < _D("1E-10"):
            converged = True
            break
    if not converged:
        raise _fail(ControlStatus.UNSUPPORTED, "batch OD sin convergencia")
    res = [ctx.subtract(base_ranges[i], ranges[i]) for i in range(len(times))]
    rss = sum((ctx.multiply(v, v) for v in res), _D(0))
    rms = decimal_sqrt(ctx.divide(rss, len(times)))
    jac = [[_D(0)] * 6 for _ in range(len(times))]
    for k in range(6):
        perturbed = list(state)
        perturbed[k] = ctx.add(perturbed[k], steps_fd[k])
        pr = ranges_of(perturbed)
        for i in range(len(times)):
            jac[i][k] = ctx.divide(ctx.subtract(pr[i], base_ranges[i]), steps_fd[k])
    ata = [[sum((ctx.multiply(jac[i][a], jac[i][bb]) for i in range(len(times))), _D(0))
            for bb in range(6)] for a in range(6)]
    cov_unit = _invert_matrix([list(row) for row in ata], ctx)
    dof = len(times) - 6
    variance = ctx.divide(rss, dof) if dof > 0 else _D(1)
    cov = tuple(tuple(ctx.multiply(variance, v) for v in row) for row in cov_unit)
    return OrbitDetermination(tuple(state[:3]), tuple(state[3:]), cov, rms,
                              iterations, variance)

def _gmst_rad(ctx, jd: Decimal) -> Decimal:
    from academic_core.domain.circuits.orbital.orbit_state import gmst_deg
    return ctx.multiply(gmst_deg(jd), ctx.divide(decimal_pi(), 180))

def _rot_z(ctx, vec: tuple, angle: Decimal) -> tuple:
    c, s = decimal_cos(angle), decimal_sin(angle)
    return (ctx.subtract(ctx.multiply(c, vec[0]), ctx.multiply(s, vec[1])),
            ctx.add(ctx.multiply(s, vec[0]), ctx.multiply(c, vec[1])), vec[2])

def _wrap_pi(ctx, x: Decimal) -> Decimal:
    twopi = ctx.multiply(2, decimal_pi())
    y = _mod_pos_lv(ctx, x)
    return ctx.subtract(y, twopi) if y > decimal_pi() else y

def _mod_pos_lv(ctx, x: Decimal) -> Decimal:
    from decimal import ROUND_FLOOR
    twopi = ctx.multiply(2, decimal_pi())
    q = ctx.divide(x, twopi).to_integral_value(rounding=ROUND_FLOOR)
    return ctx.subtract(x, ctx.multiply(q, twopi))

def batch_od_general(*, measurements: tuple, initial_r_m: tuple, initial_v_m_s: tuple,
                     epoch_jd: object, mu_m3_s2: object,
                     weights: tuple | None = None,
                     max_iterations: int = 25) -> OrbitDetermination:
    """Batch Gauss-Newton multimedida: cada medida es (kind, estación_ECF_m, t_s, valor)
    con kind en {'range','range_rate','azimuth','elevation'} (az/el esféricos declarados,
    ángulos en radianes). Estaciones rotantes con GMST (``orbit_state.gmst_deg``) desde
    el epoch JD. Pesos opcionales por medida (defecto 1 en unidades nativas)."""
    mu = _pos(mu_m3_s2, "mu")
    epoch = _dec(epoch_jd, "JD del epoch")
    if len(measurements) < 6:
        raise _fail(ControlStatus.INVALID, "≥ 6 medidas")
    if isinstance(max_iterations, bool) or not isinstance(max_iterations, int) \
            or max_iterations < 1:
        raise _fail(ControlStatus.INVALID, "max_iterations: entero ≥ 1")
    ctx = make_context()
    meas = []
    for kind, station_ecef, t_s, value in measurements:
        if kind not in ("range", "range_rate", "azimuth", "elevation"):
            raise _fail(ControlStatus.INVALID, f"tipo de medida desconocido: {kind}")
        meas.append((kind, _vec3(station_ecef, "estación"), _dec(t_s, "t"), _dec(value, "valor")))
    if weights is None:
        wts = [_D(1)] * len(meas)
    else:
        if len(weights) != len(meas):
            raise _fail(ControlStatus.INVALID, "un peso por medida")
        wts = [_pos(w, "peso") for w in weights]

    def modeled(st):
        out = []
        for kind, s_ecef, t_s, _val in meas:
            prop = propagate_state(tuple(st[:3]), tuple(st[3:]), t_s, mu)
            r_eci = _vec3(prop.r_vec, "r(t)")
            v_eci = _vec3(prop.v_vec, "v(t)")
            jd = ctx.add(epoch, ctx.divide(t_s, 86400))
            gmst = _gmst_rad(ctx, jd)
            s_eci = _rot_z(ctx, s_ecef, gmst)
            rel = _sub(ctx, r_eci, s_eci)
            rng = _norm(ctx, rel)
            if kind == "range":
                out.append(rng)
            elif kind == "range_rate":
                out.append(ctx.divide(_dot(ctx, rel, v_eci), rng))
            else:
                r_ecef = _rot_z(ctx, r_eci, ctx.minus(gmst))
                rel_ecef = _sub(ctx, r_ecef, s_ecef)
                from academic_core.domain.circuits.math import decimal_atan2 as _at2
                lat = _at2(s_ecef[2], decimal_sqrt(ctx.add(ctx.multiply(s_ecef[0], s_ecef[0]),
                                                           ctx.multiply(s_ecef[1], s_ecef[1]))))
                lon = _at2(s_ecef[1], s_ecef[0])
                slat, clat = decimal_sin(lat), decimal_cos(lat)
                slon, clon = decimal_sin(lon), decimal_cos(lon)
                east = (ctx.minus(slon), clon, _D(0))
                north = (ctx.multiply(ctx.minus(slat), clon),
                         ctx.multiply(ctx.minus(slat), slon), clat)
                up = (ctx.multiply(clat, clon), ctx.multiply(clat, slon), slat)
                ce = _dot(ctx, rel_ecef, east)
                cn = _dot(ctx, rel_ecef, north)
                cu = _dot(ctx, rel_ecef, up)
                if kind == "azimuth":
                    out.append(_mod_pos_lv(ctx, _at2(ce, cn)))
                else:
                    out.append(_asin_dec(ctx, ctx.divide(cu, rng)))
        return out

    def residuals_of(st):
        mod = modeled(st)
        res = []
        for (kind, _s, _t, val), mval, w in zip(meas, mod, wts):
            r_ = ctx.subtract(mval, val)
            if kind == "azimuth":
                r_ = _wrap_pi(ctx, r_)
            res.append(ctx.multiply(w, r_))
        return res

    def jac_of(st, base_res):
        steps_fd = [_D("0.5")] * 3 + [_D("0.0005")] * 3
        jac = [[_D(0)] * 6 for _ in meas]
        for k in range(6):
            pert = list(st)
            pert[k] = ctx.add(pert[k], steps_fd[k])
            pres = residuals_of(pert)
            for i in range(len(meas)):
                jac[i][k] = ctx.divide(ctx.subtract(pres[i], base_res[i]), steps_fd[k])
        return jac

    state = list(_vec3(initial_r_m, "r inicial")) + list(_vec3(initial_v_m_s, "v inicial"))
    converged = False
    iterations = 0
    for it in range(1, max_iterations + 1):
        iterations = it
        res = residuals_of(state)
        jac = jac_of(state, res)
        ata = [[sum((ctx.multiply(jac[i][a], jac[i][b]) for i in range(len(meas))), _D(0))
                for b in range(6)] for a in range(6)]
        atg = [sum((ctx.multiply(jac[i][a], res[i]) for i in range(len(meas))), _D(0))
               for a in range(6)]
        delta = _solve([list(row) for row in ata], [ctx.minus(v) for v in atg], ctx)
        state = [ctx.add(state[i], delta[i]) for i in range(6)]
        if max(ctx.abs(v) for v in delta[:3]) < _D("1E-7") and \
                max(ctx.abs(v) for v in delta[3:]) < _D("1E-10"):
            converged = True
            break
    if not converged:
        raise _fail(ControlStatus.UNSUPPORTED, "OD multimedida sin convergencia")
    res = residuals_of(state)
    jac = jac_of(state, res)
    ata = [[sum((ctx.multiply(jac[i][a], jac[i][b]) for i in range(len(meas))), _D(0))
            for b in range(6)] for a in range(6)]
    cov_unit = _invert_matrix([list(row) for row in ata], ctx)
    rss = sum((ctx.multiply(v, v) for v in res), _D(0))
    dof = len(meas) - 6
    variance = ctx.divide(rss, dof) if dof > 0 else _D(1)
    cov = tuple(tuple(ctx.multiply(variance, v) for v in row) for row in cov_unit)
    rms = decimal_sqrt(ctx.divide(rss, len(meas)))
    return OrbitDetermination(tuple(state[:3]), tuple(state[3:]), cov, rms,
                              iterations, variance)

def _cov6(value: object, label: str) -> tuple:
    try:
        rows = tuple(tuple(_dec(v, label) for v in row) for row in value)
    except TypeError:
        raise _fail(ControlStatus.INVALID, f"{label}: matriz 6x6")
    if len(rows) != 6 or any(len(row) != 6 for row in rows):
        raise _fail(ControlStatus.INVALID, f"{label}: matriz 6x6")
    ctx = make_context()
    for i in range(6):
        if rows[i][i] < 0:
            raise _fail(ControlStatus.INVALID, f"{label}: varianza diagonal negativa")
        for j in range(i + 1, 6):
            scale = ctx.add(ctx.add(_D(1), ctx.abs(rows[i][j])), ctx.abs(rows[j][i]))
            if ctx.abs(ctx.subtract(rows[i][j], rows[j][i])) > ctx.multiply(_D("1E-12"), scale):
                raise _fail(ControlStatus.INVALID, f"{label}: covarianza no simétrica")
    return rows

def _mat6_mul(ctx, a, b) -> list:
    return [[sum((ctx.multiply(a[i][k], b[k][j]) for k in range(6)), _D(0))
             for j in range(6)] for i in range(6)]

def _mat6_transpose(a) -> list:
    return [[a[j][i] for j in range(6)] for i in range(6)]

def _sym6(ctx, a) -> list:
    return [[ctx.divide(ctx.add(a[i][j], a[j][i]), 2) for j in range(6)]
            for i in range(6)]

@dataclass(frozen=True)
class SequentialOdResult:
    r_vec_m: tuple
    v_vec_m_s: tuple
    covariance_6x6: tuple
    epoch_s: Decimal
    innovations_m: tuple
    predicted_ranges_m: tuple
    rms_innovation_m: Decimal
    updates: int

def sequential_range_orbit_determination(*, station_positions_m: tuple,
                                         measurement_times_s: tuple,
                                         measured_ranges_m: tuple,
                                         measurement_std_m: object,
                                         initial_r_m: tuple, initial_v_m_s: tuple,
                                         initial_covariance_6x6: tuple,
                                         mu_m3_s2: object,
                                         process_noise_covariance_6x6: tuple | None = None,
                                         initial_time_s: object = 0) -> SequentialOdResult:
    """Filtro secuencial EKF escalar de rangos a estaciones fijas inerciales.

    El estado inicial vale en ``initial_time_s`` y todas las medidas deben ser
    posteriores o simultáneas. Cada medida se procesa en orden cronológico:
    predicción Kepler con STM por diferencias finitas (y Q discreta si se da,
    solo cuando hay predicción) y actualización escalar de rango con forma de
    Joseph. La covarianza devuelta está en el epoch de la última medida; no
    modela sesgo de reloj, rotación de estaciones ni medidas no-rango.
    """
    mu = _pos(mu_m3_s2, "mu")
    t0 = _dec(initial_time_s, "tiempo inicial")
    stations = [_vec3(s, "estación") for s in station_positions_m]
    times = [_dec(t, "tiempo de medida") for t in measurement_times_s]
    ranges = [_pos(r, "rango medido") for r in measured_ranges_m]
    if not (len(stations) == len(times) == len(ranges)) or not times:
        raise _fail(ControlStatus.INVALID, "una estación y un rango por medida; al menos una medida")
    if isinstance(measurement_std_m, (tuple, list)):
        if len(measurement_std_m) != len(times):
            raise _fail(ControlStatus.INVALID, "una desviación de medida por rango")
        stds = [_pos(s, "desviación de medida") for s in measurement_std_m]
    else:
        stds = [_pos(measurement_std_m, "desviación de medida")] * len(times)
    if any(t < t0 for t in times):
        raise _fail(ControlStatus.INVALID, "las medidas no pueden preceder a initial_time_s")
    items = sorted(zip(times, stations, ranges, stds), key=lambda item: item[0])
    cov = [list(row) for row in _cov6(initial_covariance_6x6, "covarianza inicial")]
    if process_noise_covariance_6x6 is None or (
            isinstance(process_noise_covariance_6x6, (tuple, list))
            and len(process_noise_covariance_6x6) == 0):
        q_cov = [[_D(0)] * 6 for _ in range(6)]
    else:
        q_cov = [list(row) for row in _cov6(
            process_noise_covariance_6x6, "covarianza de proceso")]
    ctx = make_context()
    state = list(_vec3(initial_r_m, "r inicial")) + list(_vec3(initial_v_m_s, "v inicial"))
    current_t = t0
    innovations = []
    predicted_ranges = []
    for t_meas, station, z_range, std in items:
        dt = ctx.subtract(t_meas, current_t)
        if dt != 0:
            phi, prop = _stm_fd(tuple(state[:3]), tuple(state[3:]), dt, mu, ctx)
            state = list(prop.r_vec) + list(prop.v_vec)
            propagated = _mat6_mul(ctx, phi, _mat6_mul(ctx, cov, _mat6_transpose(phi)))
            cov = _sym6(ctx, [[ctx.add(propagated[i][j], q_cov[i][j])
                               for j in range(6)] for i in range(6)])
            current_t = t_meas
        rel = _sub(ctx, tuple(state[:3]), station)
        pred = _norm(ctx, rel)
        if pred == 0:
            raise _fail(ControlStatus.INVALID, "rango predicho nulo (satélite sobre la estación)")
        h_vec = [ctx.divide(rel[0], pred), ctx.divide(rel[1], pred),
                 ctx.divide(rel[2], pred), _D(0), _D(0), _D(0)]
        innov = ctx.subtract(z_range, pred)
        ph = [sum((ctx.multiply(cov[i][k], h_vec[k]) for k in range(6)), _D(0))
              for i in range(6)]
        var_r = ctx.multiply(std, std)
        s_var = ctx.add(sum((ctx.multiply(h_vec[i], ph[i]) for i in range(6)), _D(0)), var_r)
        if s_var <= 0:
            raise _fail(ControlStatus.UNSUPPORTED,
                        "varianza de innovación no positiva (covarianzas no definidas)")
        gain = [ctx.divide(v, s_var) for v in ph]
        state = [ctx.add(state[i], ctx.multiply(gain[i], innov)) for i in range(6)]
        a_mat = [[ctx.subtract(_D(1) if i == j else _D(0),
                                ctx.multiply(gain[i], h_vec[j]))
                  for j in range(6)] for i in range(6)]
        joseph = _mat6_mul(ctx, a_mat, _mat6_mul(ctx, cov, _mat6_transpose(a_mat)))
        cov = _sym6(ctx, [[ctx.add(joseph[i][j], ctx.multiply(var_r, ctx.multiply(gain[i], gain[j])))
                           for j in range(6)] for i in range(6)])
        innovations.append(innov)
        predicted_ranges.append(pred)
    rss = sum((ctx.multiply(v, v) for v in innovations), _D(0))
    rms = decimal_sqrt(ctx.divide(rss, len(innovations)))
    return SequentialOdResult(
        tuple(state[:3]), tuple(state[3:]),
        tuple(tuple(row) for row in cov), current_t,
        tuple(innovations), tuple(predicted_ranges), rms, len(items))
